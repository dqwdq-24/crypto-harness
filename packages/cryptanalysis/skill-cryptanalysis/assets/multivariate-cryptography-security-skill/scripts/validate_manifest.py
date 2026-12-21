#!/usr/bin/env python3
"""Validate an evidence-backed UOV assessment manifest (stdlib only).

Usage: python scripts/validate_manifest.py CASE/assessment_manifest.json [--final]
The hash index is CASE/evidence_hashes.json, a JSON object mapping safe CASE-relative
file paths to lowercase SHA-256 digests. A FINAL report cannot be declared complete
merely by setting status flags: every cited log must exist and match this index.
"""

import argparse
import hashlib
import json
import math
import re
import shlex
import sys
from datetime import datetime
from pathlib import Path, PurePosixPath

TRACKS = frozenset(("KEY_FORGERY", "SIGNATURE_FORGERY", "SECURITY_STRENGTH"))
ATTACKS = frozenset(("DIRECT_MQ_BOOLEANSOLVE", "MINRANK_KEY_RECOVERY",
                     "INTERSECTION_HIGHRANK", "HASH_CHALLENGE", "WEDGE_PRODUCT"))
RATINGS = frozenset(("Severe", "High", "Medium", "Low"))
FINDING_ID = re.compile(r"^(DESIGN|PROOF|CODE)-[0-9]{3,}$")
REPRO_SCOPES = frozenset(("FULL_PARAMETERS", "REDUCED_INSTANCE", "ESTIMATOR_REPRODUCTION",
                          "FORMAL_COUNTEREXAMPLE", "IMPLEMENTATION_HARNESS"))
KINDS = {"deterministic": 3, "stochastic": 30, "estimator": 2,
         "formal": 2, "side_channel": 5, "fuzzing": 3}
HEX = re.compile(r"^[a-fA-F0-9]{64}$")
PLACEHOLDER = re.compile(r"\b(?:TODO|FIXME|TBD|PLACEHOLDER|lorem\s+ipsum)\b|\.\.\.", re.I)


class Validator:
    def __init__(self, manifest_path, final):
        self.path = Path(manifest_path)
        self.case = self.path.parent.resolve()
        self.final = final
        self.errors = []
        self.hashes = {}
        self.checked = set()
        self.source_roots = []
        self.source_code_files = []
        self.current_finding_id = None

    def error(self, location, message):
        self.errors.append(f"{location}: {message}")

    def obj(self, value, location, required=False):
        if not isinstance(value, dict):
            if required or value is not None:
                self.error(location, "expected object")
            return {}
        if required and not value:
            self.error(location, "must not be empty")
        return value

    def array(self, value, location, required=False):
        if not isinstance(value, list):
            if required or value is not None:
                self.error(location, "expected array")
            return []
        if required and not value:
            self.error(location, "must not be empty")
        return value

    def text(self, value, location, required=False):
        if not isinstance(value, str) or (required and not value.strip()):
            if required or value is not None:
                self.error(location, "expected nonblank string" if required else "expected string")
            return ""
        if required and PLACEHOLDER.search(value):
            self.error(location, "placeholder text is not evidence")
        return value

    def boolean(self, value, location, required=False):
        if not isinstance(value, bool) and (required or value is not None):
            self.error(location, "expected boolean")
        return value if isinstance(value, bool) else None

    def integer(self, value, location, required=False, minimum=None):
        if type(value) is not int:
            if required or value is not None:
                self.error(location, "expected integer")
            return None
        if minimum is not None and value < minimum:
            self.error(location, f"must be >= {minimum}")
        return value

    def number(self, value, location, required=False, minimum=None):
        if type(value) not in (int, float) or not math.isfinite(value):
            if required or value is not None:
                self.error(location, "expected finite number")
            return None
        if minimum is not None and value < minimum:
            self.error(location, f"must be >= {minimum}")
        return value

    def safe_path(self, value, location):
        path = self.text(value, location, True)
        if not path or "\\" in path or "\x00" in path or re.match(r"^[A-Za-z]:", path):
            self.error(location, "invalid relative path")
            return None
        parts = PurePosixPath(path).parts
        if path.startswith("/") or any(part in ("", ".", "..") for part in path.split("/")) or not parts:
            self.error(location, "unsafe path (absolute or traversal)")
            return None
        target = self.case.joinpath(*parts)
        if not target.resolve().is_relative_to(self.case):
            self.error(location, "symlink escapes CASE")
            return None
        return target

    def evidence(self, value, location):
        target = self.safe_path(value, location)
        if target is None:
            return
        key = value
        digest = self.hashes.get(key)
        if not isinstance(digest, str) or not HEX.fullmatch(digest):
            self.error(location, "missing/invalid SHA-256 in evidence_hashes.json")
            return
        if not target.is_file():
            self.error(location, "evidence file missing")
            return
        if self.final and target.stat().st_size == 0:
            self.error(location, "blank evidence is not proof of execution")
            return
        if key not in self.checked:
            try:
                h = hashlib.sha256()
                with target.open("rb") as handle:
                    for block in iter(lambda: handle.read(1024 * 1024), b""):
                        h.update(block)
                if h.hexdigest() != digest.lower():
                    self.error(location, "actual file SHA-256 mismatch")
                self.checked.add(key)
            except OSError as exc:
                self.error(location, f"cannot read evidence: {exc}")

    def evidence_list(self, value, location, required=False):
        for n, item in enumerate(self.array(value, location, required)):
            self.evidence(item, f"{location}[{n}]")

    def anchor(self, value, location, required=False):
        a = self.obj(value, location, required)
        if not a:
            return
        for key in ("source_file", "locator", "claim"):
            self.text(a.get(key), f"{location}.{key}", required)
        source_file = a.get("source_file")
        if required and isinstance(source_file, str):
            matches = False
            for root in self.source_roots:
                if root.is_file() and source_file in (str(root), root.name):
                    matches = True
                elif root.is_dir() and source_file and not Path(source_file).is_absolute():
                    candidate = root / source_file
                    if candidate.resolve().is_relative_to(root.resolve()) and candidate.is_file() and not candidate.is_symlink():
                        matches = True
            if not matches:
                self.error(location + ".source_file", "source anchor must resolve to inventoried source file")

    def run_records(self, value, location, required=False, kind=None):
        records = self.array(value, location, required)
        if required and kind in KINDS and len(records) < KINDS[kind]:
            self.error(location, f"{kind} requires >= {KINDS[kind]} actual runs")
        ids, logs, seeds = set(), set(), set()
        for i, item in enumerate(records):
            p = f"{location}[{i}]"
            r = self.obj(item, p, True)
            if not r:
                continue
            run_id = self.text(r.get("run_id"), p + ".run_id", required)
            if run_id in ids:
                self.error(p, "duplicate run_id")
            ids.add(run_id)
            stamp = self.text(r.get("timestamp"), p + ".timestamp", required)
            if stamp:
                try:
                    if datetime.fromisoformat(stamp.replace("Z", "+00:00")).tzinfo is None:
                        raise ValueError("timezone required")
                except ValueError:
                    self.error(p + ".timestamp", "expected timezone-aware ISO-8601 timestamp")
            self.text(r.get("command"), p + ".command", required)
            exit_code = self.integer(r.get("exit_code"), p + ".exit_code", required)
            if required and exit_code != 0:
                self.error(p + ".exit_code", "successful evidence must have exit_code 0")
            self.number(r.get("duration_seconds"), p + ".duration_seconds", required, 0)
            seed = r.get("seed")
            if type(seed) not in (int, str) or (isinstance(seed, str) and not seed.strip()):
                if required or seed is not None:
                    self.error(p + ".seed", "expected recorded integer/nonblank string seed (use 'none' when N/A)")
            if kind in ("stochastic", "fuzzing") and type(seed) in (int, str):
                seed_key = (type(seed).__name__, seed)
                if seed_key in seeds:
                    self.error(p + ".seed", f"{kind} runs require distinct seeds")
                seeds.add(seed_key)
            env = self.obj(r.get("environment"), p + ".environment", required)
            if required and not env:
                self.error(p + ".environment", "record concrete tool/runtime environment")
            for key, val in env.items():
                self.text(key, p + ".environment.key", True)
                self.text(val, p + f".environment.{key}", True)
            outcome = self.text(r.get("outcome"), p + ".outcome", required)
            if required and outcome != "PASS":
                self.error(p + ".outcome", "expected PASS")
            log = r.get("output_log")
            if isinstance(log, str):
                if log in logs:
                    self.error(p + ".output_log", "runs require distinct output logs")
                logs.add(log)
            if required or log is not None:
                self.evidence(log, p + ".output_log")
            digest = self.text(r.get("output_sha256"), p + ".output_sha256", required)
            if digest and (not HEX.fullmatch(digest) or self.hashes.get(log if isinstance(log, str) else "", "").lower() != digest.lower()):
                self.error(p + ".output_sha256", "must equal actual indexed output_log SHA-256")
            self.evidence_list(r.get("evidence"), p + ".evidence", required)
        return records

    def campaign(self, value, location, required=False):
        c = self.obj(value, location, required)
        if not c:
            return
        kind = self.text(c.get("kind"), location + ".kind", required)
        if required and kind not in KINDS:
            self.error(location + ".kind", "unknown campaign kind")
        status = self.text(c.get("status"), location + ".status", required)
        if required and status != "COMPLETE":
            self.error(location + ".status", "FINAL requires COMPLETE")
        stability = self.obj(c.get("stability"), location + ".stability", required)
        if stability:
            flag = self.boolean(stability.get("confirmed"), location + ".stability.confirmed", required)
            if required and flag is not True:
                self.error(location + ".stability.confirmed", "FINAL requires confirmed true")
        self.evidence_list(c.get("evidence"), location + ".evidence", required)
        self.run_records(c.get("run_records"), location + ".run_records", required, kind)

    @staticmethod
    def is_prime(n):
        """Deterministic Miller-Rabin for n < 2**64."""
        if n < 2:
            return False
        for small in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
            if n % small == 0:
                return n == small
        d, s = n - 1, 0
        while d % 2 == 0:
            d //= 2
            s += 1
        for base in (2, 325, 9375, 28178, 450775, 9780504, 1795265022):
            a = base % n
            if a == 0:
                continue
            x = pow(a, d, n)
            if x in (1, n - 1):
                continue
            for _ in range(s - 1):
                x = x * x % n
                if x == n - 1:
                    break
            else:
                return False
        return True

    def prime_power(self, value, location):
        q = self.integer(value, location, True, 2)
        if q is None or q < 2:
            return None
        if q >= 2 ** 64:
            self.error(location, "field_q >= 2**64 cannot be proven prime-power by this validator")
            return None
        if self.is_prime(q):
            return 1
        for degree in range(2, q.bit_length()):
            lo, hi = 2, 1 << ((q.bit_length() + degree - 1) // degree)
            while lo <= hi:
                base = (lo + hi) // 2
                power = base ** degree
                if power == q:
                    if self.is_prime(base):
                        return degree
                    break
                if power < q:
                    lo = base + 1
                else:
                    hi = base - 1
        self.error(location, "field_q must be a prime power")
        return None

    @staticmethod
    def source_digest(path):
        """Same file/tree digest convention as init_assessment.py."""
        if path.is_symlink():
            raise ValueError("source symlink refused")
        digest = hashlib.sha256()
        if path.is_file():
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
        elif path.is_dir():
            for item in sorted(path.rglob("*")):
                if item.is_symlink():
                    raise ValueError(f"source tree contains symlink: {item}")
                if item.is_file():
                    digest.update(item.relative_to(path).as_posix().encode() + b"\0")
                    digest.update(bytes.fromhex(Validator.source_digest(item)))
        else:
            raise ValueError("source file/directory missing")
        return digest.hexdigest()

    def sources(self, value):
        seen = set()
        for i, row in enumerate(self.array(value, "sources", self.final)):
            location = f"sources[{i}]"
            source = self.obj(row, location, True)
            path = self.text(source.get("path"), location + ".path", self.final)
            declared_kind = self.text(source.get("kind"), location + ".kind", self.final)
            digest = self.text(source.get("sha256"), location + ".sha256", self.final)
            if not path:
                continue
            target = Path(path).expanduser()
            if not target.is_absolute():
                target = self.case / target
            if str(target) in seen:
                self.error(location + ".path", "duplicate source")
            seen.add(str(target))
            if self.final and declared_kind not in ("file", "directory-tree"):
                self.error(location + ".kind", "expected file or directory-tree")
            if not HEX.fullmatch(digest):
                self.error(location + ".sha256", "expected SHA-256 hex digest")
            try:
                observed_kind = "file" if target.is_file() else "directory-tree" if target.is_dir() else None
                if declared_kind and declared_kind != observed_kind:
                    self.error(location + ".kind", "does not match actual source kind")
                actual = self.source_digest(target)
                if digest.lower() != actual:
                    self.error(location + ".sha256", "actual source SHA-256 mismatch")
                elif observed_kind is not None:
                    self.source_roots.append(target.resolve())
                    candidates = [target] if target.is_file() else target.rglob("*")
                    self.source_code_files.extend(str(item) for item in candidates if item.is_file() and
                                                  item.suffix.lower() in (".c", ".h", ".cc", ".cpp", ".hpp", ".rs", ".py", ".sage", ".m"))
            except (OSError, ValueError) as exc:
                self.error(location + ".path", f"cannot verify source: {exc}")

    def strength(self, value, location, target=None):
        s = self.obj(value, location, self.final)
        if not s:
            return
        catalog = self.array(s.get("attack_catalog"), location + ".attack_catalog", self.final)
        names = set()
        for i, name in enumerate(catalog):
            self.text(name, f"{location}.attack_catalog[{i}]", True)
            if name in names:
                self.error(location + ".attack_catalog", "duplicate attack")
            if isinstance(name, str):
                names.add(name)
        mandatory = ATTACKS
        if isinstance(target, dict) and type(target.get("field_q")) is int and target["field_q"] % 2:
            mandatory = ATTACKS | {"SYMMETRIC_ALGEBRA_ODD_CHARACTERISTIC"}
        if self.final and not mandatory.issubset(names):
            self.error(location + ".attack_catalog", f"missing mandatory attacks: {sorted(mandatory - names)}")
        tools = self.array(s.get("external_tools"), location + ".external_tools", self.final)
        tool_names = {item.get("name") for item in tools if isinstance(item, dict) and isinstance(item.get("name"), str)}
        tool_logs = {item.get("output_log") for item in tools if isinstance(item, dict) and isinstance(item.get("output_log"), str)}
        executables = {"SageMath": "sage", "Magma": "magma", "PROVIDER_ESTIMATOR": None, "SELF_AUTHORED_ESTIMATOR": None}
        attacks = self.array(s.get("attacks"), location + ".attacks", self.final)
        seen, attack_logs, applicable_families = set(), set(), set()
        for i, item in enumerate(attacks):
            p = f"{location}.attacks[{i}]"
            a = self.obj(item, p, True)
            name = self.text(a.get("name"), p + ".name", self.final)
            if name in seen:
                self.error(p + ".name", "duplicate attack")
            seen.add(name)
            applicable = self.boolean(a.get("applicable"), p + ".applicable", self.final)
            self.anchor(a.get("source_anchor"), p + ".source_anchor", self.final)
            if applicable is True:
                if isinstance(name, str):
                    applicable_families.add(name)
                self.campaign(a.get("campaign"), p + ".campaign", self.final)
                family = self.text(a.get("attack_family"), p + ".attack_family", self.final)
                if self.final and family != name:
                    self.error(p + ".attack_family", "must identify exact independently tested attack family")
                tool_ref = self.text(a.get("external_tool_ref"), p + ".external_tool_ref", self.final)
                if self.final and tool_ref not in tool_names:
                    self.error(p + ".external_tool_ref", "must reference an actually executed external tool")
                tool = next((t for t in tools if isinstance(t, dict) and t.get("name") == tool_ref), {})
                try:
                    required_argv = shlex.split(tool.get("command", ""))
                except (ValueError, TypeError):
                    required_argv = []
                campaign = a.get("campaign")
                if isinstance(campaign, dict):
                    for j, run in enumerate(self.array(campaign.get("run_records"), p + ".campaign.run_records")):
                        if not isinstance(run, dict):
                            continue
                        run_path = f"{p}.campaign.run_records[{j}]"
                        log = run.get("output_log")
                        if isinstance(log, str):
                            if log in attack_logs:
                                self.error(run_path + ".output_log", "attack families must use independent executed logs")
                            attack_logs.add(log)
                        try:
                            argv = shlex.split(run.get("command", ""))
                        except (ValueError, TypeError):
                            argv = []
                        if self.final and (not required_argv or argv[:len(required_argv)] != required_argv):
                            self.error(run_path + ".command", "must execute referenced external tool command")
                        inputs = self.obj(run.get("input_parameters"), run_path + ".input_parameters", self.final)
                        for field in ("q", "v", "o"):
                            if self.final and (type(inputs.get(field)) is not int or
                                               inputs[field] != (tool.get("input_parameters") if isinstance(tool.get("input_parameters"), dict) else {}).get(field)):
                                self.error(run_path + ".input_parameters." + field, "must match referenced pinned tool input")
            elif applicable is False:
                self.text(a.get("exclusion_reason"), p + ".exclusion_reason", self.final)
                self.evidence_list(a.get("exclusion_evidence"), p + ".exclusion_evidence", self.final)
        if self.final and "DIRECT_MQ_BOOLEANSOLVE" not in applicable_families:
            self.error(location + ".attacks", "DIRECT_MQ_BOOLEANSOLVE must be applicable and executed for UOV; at least one attack family must be applicable")
        if self.final and names - seen:
            self.error(location + ".attacks", f"unaccounted attacks: {sorted(names - seen)}")
        if self.final and seen - names:
            self.error(location + ".attack_catalog", f"attacks omitted from catalog: {sorted(seen - names)}")
        tools = self.array(s.get("external_tools"), location + ".external_tools", self.final)
        for i, item in enumerate(tools):
            p = f"{location}.external_tools[{i}]"
            t = self.obj(item, p, True)
            name = self.text(t.get("name"), p + ".name", self.final)
            if self.final and name not in ("SageMath", "Magma", "PROVIDER_ESTIMATOR", "SELF_AUTHORED_ESTIMATOR"):
                self.error(p + ".name", "requires executed SageMath, Magma, scheme-provider estimator or SELF_AUTHORED_ESTIMATOR")
            for key in ("pin", "version", "command", "cost_model"):
                self.text(t.get(key), p + "." + key, self.final)
            pin = t.get("pin")
            if self.final and isinstance(pin, str) and pin.strip().lower() in ("latest", "main", "master", "head", "unversioned", "unknown"):
                self.error(p + ".pin", "unversioned tool is not pinned")
            if self.final and name == "PROVIDER_ESTIMATOR":
                self.anchor(t.get("provider_source_anchor"), p + ".provider_source_anchor", True)
            script = t.get("input_script")
            if self.final:
                self.evidence(script, p + ".input_script")
            try:
                declared = shlex.split(t.get("command", ""))
            except (ValueError, TypeError):
                declared = []
            expected_executable = executables.get(name)
            if self.final and (not declared or (expected_executable and Path(declared[0]).name.lower() != expected_executable)
                               or not isinstance(script, str) or script not in declared):
                self.error(p + ".command", "declared executable must invoke hashed input_script")
            parameters = self.obj(t.get("input_parameters"), p + ".input_parameters", self.final)
            if self.final and not parameters:
                self.error(p + ".input_parameters", "must record actual input parameters")
            for key in ("q", "v", "o"):
                observed = self.integer(parameters.get(key), p + ".input_parameters." + key, self.final)
                expected = target.get("field_q" if key == "q" else key) if isinstance(target, dict) else None
                if self.final and (type(expected) is not int or observed != expected):
                    self.error(p + ".input_parameters." + key, "must equal target parameter set")
            log = t.get("output_log")
            if self.final or log is not None:
                self.evidence(log, p + ".output_log")
            digest = self.text(t.get("output_sha256"), p + ".output_sha256", self.final)
            if digest and (not HEX.fullmatch(digest) or self.hashes.get(log if isinstance(log, str) else "", "").lower() != digest.lower()):
                self.error(p + ".output_sha256", "must equal indexed output_log SHA-256")
            self.complexity(t.get("complexity_check"), p + ".complexity_check")
            executed = self.run_records(t.get("run_records"), p + ".run_records", self.final, "estimator")
            if self.final and log not in [r.get("output_log") for r in executed if isinstance(r, dict)]:
                self.error(p + ".output_log", "declared output must be produced by an executed external-tool run")
            for j, record in enumerate(executed):
                if not isinstance(record, dict):
                    continue
                run_path = f"{p}.run_records[{j}]"
                try:
                    argv = shlex.split(record.get("command", ""))
                except (ValueError, TypeError):
                    argv = []
                if self.final and (not declared or argv[:len(declared)] != declared):
                    self.error(run_path + ".command", "actual run must invoke declared external executable/input script")
                run_inputs = self.obj(record.get("input_parameters"), run_path + ".input_parameters", self.final)
                for field in ("q", "v", "o"):
                    if self.final and (type(run_inputs.get(field)) is not int or run_inputs[field] != parameters.get(field)):
                        self.error(run_path + ".input_parameters." + field, "must match pinned estimator inputs")
        for mode in ("classical", "quantum"):
            p = location + "." + mode
            result = self.obj(s.get(mode), p, self.final)
            if not result:
                continue
            self.text(result.get("cost_model"), p + ".cost_model", self.final)
            self.number(result.get("estimate_bits"), p + ".estimate_bits", self.final, 0)
            self.evidence_list(result.get("evidence"), p + ".evidence", self.final)
            model_log = result.get("tool_output_log")
            if self.final:
                self.evidence(model_log, p + ".tool_output_log")
                if not isinstance(model_log, str) or model_log not in tool_logs or model_log not in self.array(result.get("evidence"), p + ".evidence"):
                    self.error(p + ".tool_output_log", "must be cited executed external tool output")
            if self.final and isinstance(model_log, str):
                log_path = self.safe_path(model_log, p + ".tool_output_log")
                if log_path is not None and log_path.is_file():
                    try:
                        output = log_path.read_text(encoding="utf-8")
                        try:
                            measured_output = json.loads(output)
                        except json.JSONDecodeError:
                            measured_output = json.loads(output.strip().splitlines()[-1])
                        if not isinstance(measured_output, dict):
                            raise ValueError("external output must be a JSON object")
                        for field in ("q", "v", "o"):
                            expected = target.get("field_q" if field == "q" else field) if isinstance(target, dict) else None
                            if type(measured_output.get(field)) is not int or measured_output[field] != expected:
                                self.error(p + ".tool_output_log", f"external JSON {field} differs from target")
                        measured_mode = measured_output.get(mode)
                        if not isinstance(measured_mode, dict):
                            self.error(p + ".tool_output_log", f"external JSON missing {mode} model")
                        else:
                            if type(measured_mode.get("cost_bits")) not in (int, float) or not math.isfinite(measured_mode["cost_bits"]) or measured_mode["cost_bits"] != result.get("estimate_bits"):
                                self.error(p + ".estimate_bits", f"does not match external JSON {mode}.cost_bits")
                            if measured_mode.get("model") != result.get("cost_model"):
                                self.error(p + ".cost_model", f"does not match external JSON {mode}.model")
                        family_costs = measured_output.get("attack_costs")
                        if not isinstance(family_costs, dict):
                            self.error(p + ".tool_output_log", "external JSON requires attack_costs per applicable family")
                        else:
                            applicable = [a.get("name") for a in attacks if isinstance(a, dict) and a.get("applicable") is True]
                            observed_costs = []
                            for family in applicable:
                                family_result = family_costs.get(family)
                                cost = family_result.get(mode) if isinstance(family_result, dict) else None
                                if type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0:
                                    self.error(p + ".tool_output_log", f"external JSON missing finite {mode} cost for applicable {family}")
                                else:
                                    observed_costs.append(cost)
                            if self.final and not observed_costs:
                                self.error(p + ".tool_output_log", "requires at least one applicable attack with numeric family cost")
                            if observed_costs and type(result.get("estimate_bits")) in (int, float) and result["estimate_bits"] > min(observed_costs):
                                self.error(p + ".estimate_bits", "must not exceed cheapest applicable attack in external JSON")
                    except (OSError, UnicodeError, ValueError, IndexError) as exc:
                        self.error(p + ".tool_output_log", f"external output requires parseable last-line JSON q/v/o and classical/quantum costs: {exc}")
            self.complexity(result.get("complexity_check"), p + ".complexity_check")
            check = result.get("complexity_check")
            if self.final and isinstance(check, dict):
                bits = result.get("estimate_bits")
                measured = self.number(check.get("result_bits"), p + ".complexity_check.result_bits", True, 0)
                expression = check.get("expression")
                if type(bits) in (int, float) and measured != bits:
                    self.error(p + ".complexity_check.result_bits", "must match stated mode estimate_bits")
                if type(bits) in (int, float) and isinstance(expression, str):
                    matched = re.search(r"=\s*(\d+(?:\.\d+)?)\s*$", expression)
                    if matched is None or float(matched.group(1)) != bits:
                        self.error(p + ".complexity_check.expression", "explicit calculated result must match estimate_bits")

    def complexity(self, value, location):
        c = self.obj(value, location, self.final)
        if not c:
            return
        self.text(c.get("expression"), location + ".expression", self.final)
        verified = self.boolean(c.get("verified"), location + ".verified", self.final)
        if self.final and verified is not True:
            self.error(location + ".verified", "complexity must have been independently checked")
        self.evidence_list(c.get("evidence"), location + ".evidence", self.final)

    def parameter(self, value, location):
        p = self.obj(value, location, True)
        if not p:
            return ""
        id_ = self.text(p.get("id"), location + ".id", self.final)
        degree = None
        if p.get("field_q") is not None:
            degree = self.prime_power(p["field_q"], location + ".field_q")
        elif self.final:
            self.error(location + ".field_q", "required")
        v = self.integer(p.get("v"), location + ".v", self.final, 1)
        o = self.integer(p.get("o"), location + ".o", self.final, 1)
        if v is not None and o is not None and v <= o:
            self.error(location, "requires v > o > 0")
        field = self.obj(p.get("extension_field"), location + ".extension_field", self.final)
        if field:
            declared_degree = self.integer(field.get("degree"), location + ".extension_field.degree", self.final, 1)
            if degree is not None and declared_degree is not None and degree != declared_degree:
                self.error(location + ".extension_field.degree", "must match prime-power exponent of field_q")
            self.text(field.get("definition"), location + ".extension_field.definition", self.final)
        claims = self.array(p.get("public_claims"), location + ".public_claims", self.final)
        for i, item in enumerate(claims):
            q = f"{location}.public_claims[{i}]"
            claim = self.obj(item, q, True)
            self.text(claim.get("claim"), q + ".claim", self.final)
            self.anchor(claim.get("source_anchor"), q + ".source_anchor", self.final)
        sources = self.array(p.get("data_sources"), location + ".data_sources", self.final)
        for i, item in enumerate(sources):
            self.anchor(item, f"{location}.data_sources[{i}]", self.final)
        tracks = self.array(p.get("priority_tracks"), location + ".priority_tracks", self.final)
        seen, track_logs = set(), set()
        for i, item in enumerate(tracks):
            q = f"{location}.priority_tracks[{i}]"
            track = self.obj(item, q, True)
            name = self.text(track.get("track"), q + ".track", self.final)
            if name in seen:
                self.error(q + ".track", "duplicate priority track")
            seen.add(name)
            if self.final and name not in TRACKS:
                self.error(q + ".track", "unknown priority track")
            objective = self.text(track.get("objective"), q + ".objective", self.final)
            if self.final and objective != name:
                self.error(q + ".objective", "must explicitly name exact track objective")
            parameter_id = self.text(track.get("parameter_id"), q + ".parameter_id", self.final)
            if self.final and parameter_id != id_:
                self.error(q + ".parameter_id", "must match target parameter set")
            if name in ("KEY_FORGERY", "SIGNATURE_FORGERY"):
                self.anchor(track.get("verifier_source_anchor"), q + ".verifier_source_anchor", self.final)
                self.evidence_list(track.get("verifier_evidence"), q + ".verifier_evidence", self.final)
                self.evidence_list(track.get("freshness_evidence"), q + ".freshness_evidence", self.final)
            campaigns = self.array(track.get("campaigns"), q + ".campaigns", self.final)
            for j, campaign in enumerate(campaigns):
                self.campaign(campaign, f"{q}.campaigns[{j}]", self.final)
                if isinstance(campaign, dict):
                    for k, record in enumerate(self.array(campaign.get("run_records"), f"{q}.campaigns[{j}].run_records")):
                        log = record.get("output_log") if isinstance(record, dict) else None
                        if isinstance(log, str):
                            if log in track_logs:
                                self.error(f"{q}.campaigns[{j}].run_records[{k}].output_log", "priority tracks must have independent logs")
                            track_logs.add(log)
            status = self.text(track.get("status"), q + ".status", self.final)
            if self.final and status != "COMPLETE":
                self.error(q + ".status", "FINAL requires COMPLETE")
        if self.final and seen != TRACKS:
            self.error(location + ".priority_tracks", f"requires exactly {sorted(TRACKS)}")
        self.strength(p.get("security_strength"), location + ".security_strength", p)
        return id_

    def reproduction(self, value, location):
        r = self.obj(value, location, self.final)
        if not r:
            return
        files = self.array(r.get("files"), location + ".files", self.final)
        names = set()
        for i, item in enumerate(files):
            p = f"{location}.files[{i}]"
            f = self.obj(item, p, True)
            name = f.get("path")
            self.safe_path(name, p + ".path")
            if isinstance(name, str):
                if name in names:
                    self.error(p + ".path", "duplicate reproduction filename")
                names.add(name)
            content = self.text(f.get("content"), p + ".content", self.final)
            if self.final and (not content.strip() or PLACEHOLDER.search(content) or len(content.strip()) < 16):
                self.error(p + ".content", "actual executable reproduction source required, no placeholders")
            if self.final and isinstance(name, str) and isinstance(self.current_finding_id, str) and FINDING_ID.fullmatch(self.current_finding_id):
                materialized = "repro/" + self.current_finding_id + "/" + name
                self.evidence(materialized, p + ".materialized")
                target = self.safe_path(materialized, p + ".materialized")
                if target is not None and target.is_file():
                    try:
                        if target.read_text(encoding="utf-8") != content:
                            self.error(p + ".content", "materialized reproduction content does not match manifest")
                    except (OSError, UnicodeError) as exc:
                        self.error(p + ".content", f"cannot read materialized reproduction: {exc}")
        entry = self.text(r.get("entry_file"), location + ".entry_file", self.final)
        if self.final and entry not in names:
            self.error(location + ".entry_file", "must match a provided reproduction file")
        command = self.text(r.get("command"), location + ".command", self.final)
        if self.final and entry and entry not in command:
            self.error(location + ".command", "must invoke entry_file")
        scope = self.text(r.get("scope"), location + ".scope", self.final)
        if self.final and scope not in REPRO_SCOPES:
            self.error(location + ".scope", f"expected one of {sorted(REPRO_SCOPES)}")
        for key in ("expected", "actual"):
            self.bilingual(r.get(key), location + "." + key, self.final)
        self.evidence_list(r.get("evidence"), location + ".evidence", self.final)

    def bilingual(self, value, location, required=False):
        texts = self.obj(value, location, required)
        if texts:
            for language in ("zh", "en"):
                self.text(texts.get(language), location + "." + language, required)

    def finding(self, value, location):
        f = self.obj(value, location, True)
        category = self.text(f.get("category"), location + ".category", self.final)
        if self.final and category not in ("DESIGN", "PROOF", "CODE"):
            self.error(location + ".category", "expected DESIGN/PROOF/CODE")
        finding_id = self.text(f.get("id"), location + ".id", self.final)
        if self.final and (not FINDING_ID.fullmatch(finding_id) or not finding_id.startswith(category + "-")):
            self.error(location + ".id", "expected category-matching DESIGN/PROOF/CODE-NNN id")
        self.anchor(f.get("source_anchor"), location + ".source_anchor", self.final)
        severity = self.text(f.get("severity"), location + ".severity", self.final)
        if self.final and severity not in RATINGS:
            self.error(location + ".severity", "expected Severe/High/Medium/Low")
        for key in ("title", "description"):
            self.bilingual(f.get(key), location + "." + key, self.final)
        if "limitations" in f:
            self.bilingual(f.get("limitations"), location + ".limitations", True)
        # Presentation fields are optional, but when supplied they must not
        # bypass the bilingual and evidence discipline of mandatory findings.
        for key in ("problem_type", "detection_result", "security_impact",
                    "fix_recommendation", "security_property", "affects_original_conclusion"):
            if key in f:
                self.bilingual(f[key], location + "." + key, True)
        if "attack_objective" in f:
            self.text(f["attack_objective"], location + ".attack_objective", True)
        if "tools" in f:
            for i, tool in enumerate(self.array(f["tools"], location + ".tools", True)):
                p = f"{location}.tools[{i}]"
                t = self.obj(tool, p, True)
                for key in ("name", "version", "command"):
                    self.text(t.get(key), p + "." + key, self.final)
                for key in ("type", "target", "result"):
                    if key in t:
                        self.bilingual(t[key], p + "." + key, True)
                self.evidence_list(t.get("evidence_files"), p + ".evidence_files", self.final)
        if "location" in f:
            p = location + ".location"
            code_location = self.obj(f["location"], p, True)
            for key in ("file", "function"):
                if key in code_location:
                    self.text(code_location[key], p + "." + key, True)
            for key in ("start_line", "end_line"):
                if key in code_location:
                    self.integer(code_location[key], p + "." + key, True, 1)
        self.current_finding_id = finding_id
        self.reproduction(f.get("reproduction"), location + ".reproduction")
        self.current_finding_id = None
        stability = self.obj(f.get("stability"), location + ".stability", self.final)
        if stability:
            confirmed = self.boolean(stability.get("confirmed"), location + ".stability.confirmed", self.final)
            if self.final and confirmed is not True:
                self.error(location + ".stability.confirmed", "FINAL requires confirmed true")
            kind = self.text(stability.get("kind"), location + ".stability.kind", self.final)
            if self.final and kind not in KINDS:
                self.error(location + ".stability.kind", "unknown stability kind")
            runs = self.run_records(stability.get("run_records"), location + ".stability.run_records", self.final, kind)
            repro = f.get("reproduction")
            if self.final and isinstance(repro, dict):
                entry, command = repro.get("entry_file"), repro.get("command")
                if isinstance(entry, str) and isinstance(command, str) and not any(
                    isinstance(run, dict) and isinstance(run.get("command"), str) and
                    entry in run["command"] and command in run["command"] for run in runs):
                    self.error(location + ".stability.run_records", "at least one executed stability command must invoke reproduction.command and entry_file")
        if severity in ("High", "Severe"):
            x = self.obj(f.get("cross_validation"), location + ".cross_validation", self.final)
            if x:
                independent = self.boolean(x.get("independent"), location + ".cross_validation.independent", self.final)
                if self.final and independent is not True:
                    self.error(location + ".cross_validation.independent", "High/Severe requires independent cross-validation")
                self.text(x.get("method"), location + ".cross_validation.method", self.final)
                checker = x.get("checker_file")
                if self.final:
                    self.evidence(checker, location + ".cross_validation.checker_file")
                    if not isinstance(checker, str) or Path(checker).suffix.lower() not in (".py", ".sage", ".sh", ".ec", ".m", ".v", ".smt2"):
                        self.error(location + ".cross_validation.checker_file", "must identify independent hashed executable checker")
                self.evidence_list(x.get("evidence"), location + ".cross_validation.evidence", self.final)
                independent_runs = self.run_records(x.get("run_records"), location + ".cross_validation.run_records", self.final)
                primary_runs = self.array(stability.get("run_records"), location + ".stability.run_records")
                primary_logs = {run.get("output_log") for run in primary_runs
                                if isinstance(run, dict) and isinstance(run.get("output_log"), str)}
                primary_invocations = set()
                for run in primary_runs:
                    if isinstance(run, dict) and isinstance(run.get("command"), str):
                        try:
                            primary_invocations.add(tuple(shlex.split(run["command"])[:2]))
                        except ValueError:
                            pass
                for j, record in enumerate(independent_runs):
                    if not isinstance(record, dict):
                        continue
                    rp = f"{location}.cross_validation.run_records[{j}]"
                    if isinstance(record.get("output_log"), str) and record["output_log"] in primary_logs:
                        self.error(rp, "cross-validation must use independent output logs")
                    try:
                        argv = shlex.split(record.get("command", ""))
                    except (TypeError, ValueError):
                        argv = []
                    if self.final and (not isinstance(checker, str) or checker not in argv or tuple(argv[:2]) in primary_invocations):
                        self.error(rp + ".command", "must run hashed checker via executable/script distinct from primary reproduction")

    def proof(self, value, in_scope):
        p = self.obj(value, "proof", self.final and in_scope)
        if not p:
            return
        claimed = self.boolean(p.get("claimed"), "proof.claimed", self.final)
        if claimed and not in_scope:
            self.error("proof", "claimed proof cannot be out of scope")
        obligations = self.array(p.get("obligations"), "proof.obligations", self.final and claimed)
        for i, item in enumerate(obligations):
            path = f"proof.obligations[{i}]"
            o = self.obj(item, path, True)
            self.anchor(o.get("source_anchor"), path + ".source_anchor", self.final and claimed)
            self.text(o.get("scheme_specific_obligation"), path + ".scheme_specific_obligation", self.final and claimed)
            method = self.text(o.get("method"), path + ".method", self.final and claimed)
            obligation_type = self.text(o.get("obligation_type"), path + ".obligation_type", self.final and claimed)
            allowed = {"GAME_BASED": {"EasyCrypt": ("easycrypt", ".ec"),
                                      "CryptoVerif": ("cryptoverif", ".cv")},
                       "ALGEBRAIC": {"SageMath": ("sage", ".sage"), "Magma": ("magma", ".m"),
                                     "Coq": ("coqc", ".v"), "Lean": ("lean", ".lean"),
                                     "Isabelle": ("isabelle", ".thy"),
                                     "Z3": ("z3", ".smt2"), "cvc5": ("cvc5", ".smt2")}}
            executable, suffix = allowed.get(obligation_type, {}).get(method, (None, None))
            if self.final and claimed and executable is None:
                self.error(path + ".method", "game-based proof needs EasyCrypt/CryptoVerif; algebraic needs a specified formal tool")
            artifact = o.get("formal_artifact")
            if self.final and claimed:
                target = self.safe_path(artifact, path + ".formal_artifact")
                if target is not None and (not str(artifact).startswith("formal/") or
                                           (suffix and not str(artifact).endswith(suffix))):
                    self.error(path + ".formal_artifact", "formal/ artifact extension must match declared proof tool")
                self.evidence(artifact, path + ".formal_artifact")
            status = self.text(o.get("status"), path + ".status", self.final and claimed)
            if self.final and claimed and status != "COMPLETE":
                self.error(path + ".status", "unexecuted proof obligation must be PENDING, not FINAL")
            self.evidence_list(o.get("evidence"), path + ".evidence", self.final and claimed)
            proof_runs = self.run_records(o.get("execution_records"), path + ".execution_records", self.final and claimed, "formal")
            if self.final and claimed:
                for j, record in enumerate(proof_runs):
                    if not isinstance(record, dict):
                        continue
                    command = record.get("command")
                    try:
                        argv = shlex.split(command) if isinstance(command, str) else []
                    except ValueError:
                        argv = []
                    if not argv or not executable or Path(argv[0]).name.lower() != executable.lower() or artifact not in argv:
                        self.error(f"{path}.execution_records[{j}].command", "must directly execute declared formal tool and hashed formal artifact")

    def code(self, value, in_scope):
        c = self.obj(value, "code", self.final and in_scope)
        if not c:
            return
        supplied = self.boolean(c.get("supplied"), "code.supplied", self.final)
        if supplied and not in_scope:
            self.error("code", "supplied code cannot be out of scope")
        if supplied:
            approved = {"build_kat": ("make", "cmake", "ninja", "meson", "cargo", "cc", "gcc", "clang"),
                        "static": ("clang-tidy", "cppcheck", "semgrep", "codeql", "bandit", "scan-build"),
                        "sanitizer": ("ASan", "UBSan", "MSan", "TSan"),
                        "dynamic": ("valgrind", "ASan", "UBSan", "MSan", "TSan")}
            for key, tools in approved.items():
                path = "code." + key
                self.campaign(c.get(key), path, self.final)
                item = c.get(key)
                if not isinstance(item, dict):
                    continue
                if self.final and item.get("kind") != "deterministic":
                    self.error(path + ".kind", "requires deterministic repeated campaign")
                tool = self.text(item.get("tool"), path + ".tool", self.final)
                if self.final and tool not in tools:
                    self.error(path + ".tool", f"requires dedicated external tool: {tools}")
                self.anchor(item.get("source_anchor"), path + ".source_anchor", self.final)
                binary = None
                if key == "sanitizer":
                    flags = self.text(item.get("build_flags"), path + ".build_flags", self.final)
                    expected_flag = {"ASan": "address", "UBSan": "undefined", "MSan": "memory", "TSan": "thread"}.get(tool)
                    if self.final and (not expected_flag or "-fsanitize=" + expected_flag not in flags):
                        self.error(path + ".build_flags", "must include matching executed sanitizer build flags")
                    build_command = self.text(item.get("build_command"), path + ".build_command", self.final)
                    if self.final and (not expected_flag or "-fsanitize=" + expected_flag not in build_command or
                                       not re.search(r"(^|\s)(?:clang|gcc|cc)(?:\s|$)", build_command)):
                        self.error(path + ".build_command", "must compile instrumented binary with matching sanitizer flags")
                    binary = item.get("instrumented_binary")
                    if self.final:
                        self.evidence(binary, path + ".instrumented_binary")
                        if isinstance(binary, str) and binary not in build_command:
                            self.error(path + ".build_command", "must output hashed instrumented binary")
                for i, record in enumerate(self.array(item.get("run_records"), path + ".run_records")):
                    if not isinstance(record, dict):
                        continue
                    command = str(record.get("command", "")).lower()
                    if not self.final:
                        continue
                    if key == "sanitizer":
                        if not isinstance(binary, str) or binary not in command:
                            self.error(f"{path}.run_records[{i}].command", "must execute hashed instrumented binary")
                    elif tool and tool.lower() not in command:
                        self.error(f"{path}.run_records[{i}].command", "must invoke declared dedicated tool")
            fuzz = self.array(c.get("fuzzing"), "code.fuzzing", self.final)
            if self.final and len(fuzz) < 3:
                self.error("code.fuzzing", "requires >=3 executed fuzzing campaigns")
            campaign_ids, corpora, logs, seeds = set(), set(), set(), set()
            for i, item in enumerate(fuzz):
                path = f"code.fuzzing[{i}]"
                self.campaign(item, path, self.final)
                if not isinstance(item, dict):
                    continue
                if self.final and item.get("kind") != "fuzzing":
                    self.error(path + ".kind", "fuzzing campaign requires fuzzing kind")
                for key, seen in (("campaign_id", campaign_ids), ("corpus", corpora)):
                    text = self.text(item.get(key), path + "." + key, self.final)
                    if text and text in seen:
                        self.error(path + "." + key, "fuzzing campaigns must be independent")
                    seen.add(text)
                self.evidence(item.get("corpus_evidence"), path + ".corpus_evidence") if self.final else None
                tool = self.text(item.get("tool"), path + ".tool", self.final)
                if self.final and tool not in ("libFuzzer", "AFL++", "Honggfuzz", "Jazzer", "Atheris"):
                    self.error(path + ".tool", "requires an identified fuzzer")
                if self.final and tool == "libFuzzer":
                    flags = self.text(item.get("build_flags"), path + ".build_flags", True)
                    build_command = self.text(item.get("build_command"), path + ".build_command", True)
                    if "-fsanitize=fuzzer" not in flags or "-fsanitize=fuzzer" not in build_command:
                        self.error(path + ".build_flags", "libFuzzer must build instrumented target with -fsanitize=fuzzer")
                    binary = item.get("instrumented_binary")
                    self.evidence(binary, path + ".instrumented_binary")
                    if not isinstance(binary, str) or binary not in build_command:
                        self.error(path + ".build_command", "must output hashed fuzz binary")
                for j, record in enumerate(self.array(item.get("run_records"), path + ".run_records")):
                    if not isinstance(record, dict):
                        continue
                    log, seed = record.get("output_log"), record.get("seed")
                    if isinstance(log, str):
                        if log in logs:
                            self.error(f"{path}.run_records[{j}].output_log", "fuzz campaigns require distinct logs")
                        logs.add(log)
                    if type(seed) in (str, int):
                        if (type(seed).__name__, seed) in seeds:
                            self.error(f"{path}.run_records[{j}].seed", "fuzz campaigns require distinct seeds")
                        seeds.add((type(seed).__name__, seed))
                    try:
                        argv = shlex.split(record.get("command", ""))
                    except (ValueError, TypeError):
                        argv = []
                    names = {"AFL++": "afl-fuzz", "Honggfuzz": "honggfuzz",
                             "Jazzer": "jazzer", "Atheris": "atheris"}
                    if self.final and tool == "libFuzzer":
                        binary = item.get("instrumented_binary")
                        if not argv or not isinstance(binary, str) or Path(argv[0]).name != Path(binary).name:
                            self.error(f"{path}.run_records[{j}].command", "libFuzzer must invoke its hashed instrumented target")
                    elif self.final and tool in names and (not argv or Path(argv[0]).name != names[tool]):
                        self.error(f"{path}.run_records[{j}].command", "must invoke declared fuzzer executable")

    def validate(self, root):
        m = self.obj(root, "$", True)
        if not m:
            return
        state = self.text(m.get("assessment_state"), "assessment_state", self.final)
        if self.final and state != "FINAL":
            self.error("assessment_state", "--final requires FINAL")
        version = self.integer(m.get("schema_version"), "schema_version", self.final)
        if self.final and version != 1:
            self.error("schema_version", "FINAL requires 1")
        self.sources(m.get("sources"))
        algorithm = self.obj(m.get("algorithm"), "algorithm", self.final)
        if algorithm:
            family = self.text(algorithm.get("family"), "algorithm.family", self.final)
            if self.final and family != "UOV":
                self.error("algorithm.family", "FINAL requires UOV")
            self.text(algorithm.get("name"), "algorithm.name", self.final)
            anchors = self.array(algorithm.get("source_anchors"), "algorithm.source_anchors", self.final)
            for i, a in enumerate(anchors):
                self.anchor(a, f"algorithm.source_anchors[{i}]", self.final)
        parameters = self.array(m.get("parameter_sets"), "parameter_sets", self.final)
        ids = set()
        for i, p in enumerate(parameters):
            name = self.parameter(p, f"parameter_sets[{i}]")
            if name in ids:
                self.error(f"parameter_sets[{i}].id", "duplicate parameter id")
            ids.add(name)
        findings = self.array(m.get("findings"), "findings")
        finding_ids = set()
        for i, finding in enumerate(findings):
            self.finding(finding, f"findings[{i}]")
            if isinstance(finding, dict) and isinstance(finding.get("id"), str):
                if finding["id"] in finding_ids:
                    self.error(f"findings[{i}].id", "duplicate finding id")
                finding_ids.add(finding["id"])
        self.bilingual(m.get("conclusion"), "conclusion", self.final)
        scope = self.obj(m.get("scope"), "scope", self.final)
        for key in ("design", "proof", "code"):
            self.boolean(scope.get(key), "scope." + key, self.final)
        if self.final and scope.get("design") is not True:
            self.error("scope.design", "UOV design assessment must be in scope")
        if self.final and self.source_code_files and scope.get("code") is False:
            exclusion = self.obj(m.get("code_scope_exclusion"), "code_scope_exclusion", True)
            self.text(exclusion.get("reason"), "code_scope_exclusion.reason", True)
            self.anchor(exclusion.get("source_anchor"), "code_scope_exclusion.source_anchor", True)
            self.evidence_list(exclusion.get("evidence"), "code_scope_exclusion.evidence", True)
            if not exclusion:
                self.error("scope.code", f"source includes {len(self.source_code_files)} apparent code file(s); cannot mark code N/A without supported exclusion")
        self.proof(m.get("proof"), scope.get("proof") is True)
        self.code(m.get("code"), scope.get("code") is True)
        ratings = self.obj(m.get("ratings"), "ratings", self.final)
        for key in ("design", "proof", "code", "overall"):
            rating = self.text(ratings.get(key), "ratings." + key, self.final)
            if not self.final:
                continue
            if key == "overall" or scope.get(key) is True:
                if rating not in RATINGS:
                    self.error("ratings." + key, f"in-scope FINAL requires one of {sorted(RATINGS)}; otherwise PENDING")
            elif scope.get(key) is False and rating != "NOT_APPLICABLE":
                self.error("ratings." + key, "out of scope requires NOT_APPLICABLE")
        if self.final:
            rank = {"Low": 1, "Medium": 2, "High": 3, "Severe": 4}
            overall_rank = rank.get(ratings.get("overall"), 0)
            for dimension in ("design", "proof", "code"):
                dimension_rank = rank.get(ratings.get(dimension), 0)
                if dimension_rank > overall_rank:
                    self.error("ratings.overall", f"cannot underrate {dimension} assessment")
            for item in findings:
                if not isinstance(item, dict):
                    continue
                dimension = str(item.get("category", "")).lower()
                severity_rank = rank.get(item.get("severity"), 0)
                if dimension in ("design", "proof", "code") and severity_rank > rank.get(ratings.get(dimension), 0):
                    self.error("ratings." + dimension, "must reflect most severe confirmed finding")
        if scope.get("proof") is True and not self.obj(m.get("proof"), "proof").get("claimed") and self.final:
            self.error("proof.claimed", "in-scope proof must be substantiated; otherwise PENDING")
        if scope.get("code") is True and not self.obj(m.get("code"), "code").get("supplied") and self.final:
            self.error("code.supplied", "in-scope code must have executable assessment; otherwise PENDING")

    def load_hashes(self):
        index = self.case / "evidence_hashes.json"
        try:
            if index.is_symlink() or not index.is_file():
                raise ValueError("hash index missing or symlink")
            data = json.loads(index.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("hash index must be a path->sha256 object")
            self.hashes = data
            for path, digest in data.items():
                target = self.safe_path(path, f"evidence_hashes.json[{path!r}]")
                if not isinstance(digest, str) or not HEX.fullmatch(digest):
                    self.error(f"evidence_hashes.json[{path!r}]", "invalid SHA-256")
                    self.hashes[path] = ""
                if target is not None and not target.is_file():
                    self.error(f"evidence_hashes.json[{path!r}]", "indexed evidence file missing")
        except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
            self.error("evidence_hashes.json", str(exc))


# Schema v1 above is intentionally unchanged: its UOV FINAL checks are a legacy
# contract, not a default profile for unrelated multivariate constructions.
V2_FAMILIES = frozenset(("RAINBOW", "MAYO", "HFE", "GEMSS", "OTHER_MULTIVARIATE"))
V2_PRIMITIVES = frozenset(("SIGNATURE", "KEM", "PKE"))
V2_FAMILY_PRIMITIVES = {
    "RAINBOW": frozenset(("SIGNATURE",)),
    "MAYO": frozenset(("SIGNATURE",)),
    "GEMSS": frozenset(("SIGNATURE",)),
    "HFE": V2_PRIMITIVES,
    "OTHER_MULTIVARIATE": V2_PRIMITIVES,
}
V2_TRACKS = {
    "SIGNATURE": frozenset(("KEY_FORGERY", "SIGNATURE_FORGERY", "SECURITY_STRENGTH")),
    "KEM": frozenset(("KEY_RECOVERY", "KEM_CHALLENGE", "SECURITY_STRENGTH")),
    "PKE": frozenset(("KEY_RECOVERY", "PKE_CHALLENGE", "SECURITY_STRENGTH")),
}
V2_GAME_TYPES = {
    "SIGNATURE": frozenset(("EUF_CMA", "SUF_CMA", "KEY_RECOVERY")),
    "KEM": frozenset(("IND_CPA_KEM", "IND_CCA_KEM", "KEY_RECOVERY")),
    "PKE": frozenset(("IND_CPA_PKE", "IND_CCA_PKE", "KEY_RECOVERY")),
}
V2_ATTACKS = {
    "SIGNATURE": frozenset(("DIRECT_MQ_BOOLEANSOLVE", "STRUCTURAL_KEY_RECOVERY", "HASH_CHALLENGE")),
    "KEM": frozenset(("DIRECT_MQ_BOOLEANSOLVE", "STRUCTURAL_KEY_RECOVERY", "CIPHERTEXT_CHALLENGE")),
    "PKE": frozenset(("DIRECT_MQ_BOOLEANSOLVE", "STRUCTURAL_KEY_RECOVERY", "CIPHERTEXT_CHALLENGE")),
}
V2_FAMILY_ATTACK = {"RAINBOW": "LAYERED_OIL_SPACE", "MAYO": "MAYO_PARAMETER_STRUCTURE",
                    "HFE": "HFE_HIDDEN_POLYNOMIAL", "GEMSS": "HFE_HIDDEN_POLYNOMIAL"}


class MultivariateValidator(Validator):
    """Version 2: source-bound family/primitive profiles; no UOV gate reuse."""

    def __init__(self, manifest_path, final):
        super().__init__(manifest_path, final)
        self.family = ""
        self.primitive = ""
        self.profile = {}

    def game(self, value, location, track):
        game = self.obj(value, location, self.final)
        if not game:
            return
        kind = self.text(game.get("type"), location + ".type", self.final)
        if self.final and kind not in V2_GAME_TYPES.get(self.primitive, frozenset()):
            self.error(location + ".type", "game type does not match assessed primitive")
        if self.final and track in ("KEY_RECOVERY", "KEY_FORGERY") and kind != "KEY_RECOVERY":
            self.error(location + ".type", "target-key track requires KEY_RECOVERY game")
        if self.final and track == "SIGNATURE_FORGERY" and kind not in ("EUF_CMA", "SUF_CMA"):
            self.error(location + ".type", "signature challenge requires EUF_CMA or SUF_CMA")
        if self.final and track == "KEM_CHALLENGE" and kind not in ("IND_CPA_KEM", "IND_CCA_KEM"):
            self.error(location + ".type", "KEM challenge needs an IND_CPA_KEM/IND_CCA_KEM game")
        if self.final and track == "PKE_CHALLENGE" and kind not in ("IND_CPA_PKE", "IND_CCA_PKE"):
            self.error(location + ".type", "PKE challenge needs an IND_CPA_PKE/IND_CCA_PKE game")
        self.text(game.get("oracle"), location + ".oracle", self.final)
        self.text(game.get("challenge_binding"), location + ".challenge_binding", self.final)
        self.anchor(game.get("source_anchor"), location + ".source_anchor", self.final)
        self.evidence_list(game.get("evidence"), location + ".evidence", self.final)

    def parameter(self, value, location):
        p = self.obj(value, location, True)
        if not p:
            return ""
        id_ = self.text(p.get("id"), location + ".id", self.final)
        degree = self.prime_power(p.get("field_q"), location + ".field_q") if self.final or p.get("field_q") is not None else None
        n = self.integer(p.get("variables"), location + ".variables", self.final, 1)
        m = self.integer(p.get("equations"), location + ".equations", self.final, 1)
        field = self.obj(p.get("extension_field"), location + ".extension_field", self.final)
        if field:
            d = self.integer(field.get("degree"), location + ".extension_field.degree", self.final, 1)
            if degree is not None and d is not None and d != degree:
                self.error(location + ".extension_field.degree", "must match field_q prime-power exponent")
            self.text(field.get("definition"), location + ".extension_field.definition", self.final)
        structure = self.obj(p.get("structure_profile"), location + ".structure_profile", self.final)
        if structure:
            self.text(structure.get("name"), location + ".structure_profile.name", self.final)
            self.anchor(structure.get("source_anchor"), location + ".structure_profile.source_anchor", self.final)
            if "parameters" in structure:
                parameters = self.obj(structure["parameters"], location + ".structure_profile.parameters", self.final)
                for name, item in parameters.items():
                    pp = location + ".structure_profile.parameters." + str(name)
                    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", name):
                        self.error(pp, "parameter name must be a stable identifier")
                    row = self.obj(item, pp, self.final)
                    scalar = row.get("value")
                    if (type(scalar) not in (str, int, float, bool) or
                            isinstance(scalar, str) and (not scalar.strip() or PLACEHOLDER.search(scalar)) or
                            isinstance(scalar, float) and not math.isfinite(scalar)):
                        self.error(pp + ".value", "requires finite JSON scalar, not blank/placeholder")
                    self.anchor(row.get("source_anchor"), pp + ".source_anchor", self.final)
        for i, claim in enumerate(self.array(p.get("public_claims"), location + ".public_claims", self.final)):
            cp = f"{location}.public_claims[{i}]"
            c = self.obj(claim, cp, True)
            self.text(c.get("claim"), cp + ".claim", self.final)
            self.anchor(c.get("source_anchor"), cp + ".source_anchor", self.final)
        for i, item in enumerate(self.array(p.get("data_sources"), location + ".data_sources", self.final)):
            self.anchor(item, f"{location}.data_sources[{i}]", self.final)
        tracks = self.array(p.get("priority_tracks"), location + ".priority_tracks", self.final)
        seen, logs = set(), set()
        expected = V2_TRACKS.get(self.primitive, frozenset())
        for i, entry in enumerate(tracks):
            q = f"{location}.priority_tracks[{i}]"
            t = self.obj(entry, q, True)
            name = self.text(t.get("track"), q + ".track", self.final)
            if name in seen:
                self.error(q + ".track", "duplicate priority track")
            seen.add(name)
            if self.final and name not in expected:
                self.error(q + ".track", "track is not valid for this primitive")
            if self.final and self.text(t.get("objective"), q + ".objective", True) != name:
                self.error(q + ".objective", "must identify exact track objective")
            if self.final and self.text(t.get("parameter_id"), q + ".parameter_id", True) != id_:
                self.error(q + ".parameter_id", "must match target parameter set")
            self.game(t.get("game"), q + ".game", name)
            if name in ("KEY_FORGERY", "SIGNATURE_FORGERY"):
                self.anchor(t.get("verifier_source_anchor"), q + ".verifier_source_anchor", self.final)
                self.evidence_list(t.get("verifier_evidence"), q + ".verifier_evidence", self.final)
                self.evidence_list(t.get("freshness_evidence"), q + ".freshness_evidence", self.final)
            if name in ("KEY_RECOVERY", "KEM_CHALLENGE", "PKE_CHALLENGE"):
                self.anchor(t.get("challenge_source_anchor"), q + ".challenge_source_anchor", self.final)
                self.evidence_list(t.get("challenge_evidence"), q + ".challenge_evidence", self.final)
            for j, campaign in enumerate(self.array(t.get("campaigns"), q + ".campaigns", self.final)):
                cp = f"{q}.campaigns[{j}]"
                self.campaign(campaign, cp, self.final)
                if isinstance(campaign, dict):
                    for k, run in enumerate(self.array(campaign.get("run_records"), cp + ".run_records")):
                        if isinstance(run, dict) and isinstance(run.get("output_log"), str):
                            log = run["output_log"]
                            if log in logs:
                                self.error(f"{cp}.run_records[{k}].output_log", "priority tracks require independent logs")
                            logs.add(log)
            if self.final and t.get("status") != "COMPLETE":
                self.error(q + ".status", "FINAL requires COMPLETE")
        if self.final and seen != expected:
            self.error(location + ".priority_tracks", f"requires exactly {sorted(expected)}")
        self.strength(p.get("security_strength"), location + ".security_strength", p)
        return id_

    @staticmethod
    def expected_structure(target):
        structure = target.get("structure_profile") if isinstance(target, dict) else None
        parameters = structure.get("parameters") if isinstance(structure, dict) else None
        if not isinstance(parameters, dict):
            return None
        return {key: item.get("value") if isinstance(item, dict) else None
                for key, item in parameters.items()}

    def check_structure_input(self, value, location, target):
        expected = self.expected_structure(target)
        if expected is None:
            if self.final and value is not None:
                self.error(location, "structure parameters require source-anchored parameter definitions")
            return
        supplied = self.obj(value, location, self.final)
        if self.final and (set(supplied) != set(expected) or any(
                type(supplied.get(key)) is not type(reference) or supplied.get(key) != reference
                for key, reference in expected.items())):
            self.error(location, "must reproduce every source-anchored structure parameter exactly")

    def v2_inputs(self, value, location, target):
        inputs = self.obj(value, location, self.final)
        expected = {"q": target.get("field_q"), "n": target.get("variables"),
                    "m": target.get("equations"), "family": self.family,
                    "primitive": self.primitive, "parameter_id": target.get("id")}
        for key, observed in expected.items():
            if key in ("q", "n", "m"):
                actual = self.integer(inputs.get(key), location + "." + key, self.final, 1)
                if self.final and (type(observed) is not int or actual != observed):
                    self.error(location + "." + key, "must equal target parameter set")
            else:
                actual = self.text(inputs.get(key), location + "." + key, self.final)
                if self.final and actual != observed:
                    self.error(location + "." + key, "must match source-bound family/primitive/parameter_id")
        self.check_structure_input(inputs.get("structure_parameters"),
                                   location + ".structure_parameters", target)
        return inputs

    def strength(self, value, location, target=None):
        s = self.obj(value, location, self.final)
        if not s:
            return
        target = target if isinstance(target, dict) else {}
        catalog = self.array(s.get("attack_catalog"), location + ".attack_catalog", self.final)
        names = set()
        for i, item in enumerate(catalog):
            name = self.text(item, f"{location}.attack_catalog[{i}]", self.final)
            if name in names:
                self.error(location + ".attack_catalog", "duplicate attack")
            names.add(name)
        required = set(V2_ATTACKS.get(self.primitive, ()))
        family_attack = V2_FAMILY_ATTACK.get(self.family)
        if family_attack:
            required.add(family_attack)
        if self.family == "OTHER_MULTIVARIATE":
            extra = self.array(self.profile.get("family_attack_catalog"),
                               "algorithm.profile.family_attack_catalog", self.final)
            for i, row in enumerate(extra):
                loc = f"algorithm.profile.family_attack_catalog[{i}]"
                item = self.obj(row, loc, True)
                name = self.text(item.get("name"), loc + ".name", self.final)
                self.anchor(item.get("source_anchor"), loc + ".source_anchor", self.final)
                if self.final and (name in V2_ATTACKS.get(self.primitive, ()) or name in V2_FAMILY_ATTACK.values()):
                    self.error(loc + ".name", "must name an additional scheme-specific attack")
                required.add(name)
        if self.final and not required.issubset(names):
            self.error(location + ".attack_catalog", f"missing mandatory attacks: {sorted(required - names)}")
        tools = self.array(s.get("external_tools"), location + ".external_tools", self.final)
        tool_names = {t.get("name") for t in tools if isinstance(t, dict) and isinstance(t.get("name"), str)}
        tool_logs = {t.get("output_log") for t in tools if isinstance(t, dict) and isinstance(t.get("output_log"), str)}
        seen, independent_logs, applicable = set(), set(), set()
        for i, entry in enumerate(self.array(s.get("attacks"), location + ".attacks", self.final)):
            ap = f"{location}.attacks[{i}]"
            attack = self.obj(entry, ap, True)
            name = self.text(attack.get("name"), ap + ".name", self.final)
            if name in seen:
                self.error(ap + ".name", "duplicate attack")
            seen.add(name)
            flag = self.boolean(attack.get("applicable"), ap + ".applicable", self.final)
            self.anchor(attack.get("source_anchor"), ap + ".source_anchor", self.final)
            if flag is False:
                self.text(attack.get("exclusion_reason"), ap + ".exclusion_reason", self.final)
                self.evidence_list(attack.get("exclusion_evidence"), ap + ".exclusion_evidence", self.final)
            elif flag is True:
                applicable.add(name)
                if self.final and self.text(attack.get("attack_family"), ap + ".attack_family", True) != name:
                    self.error(ap + ".attack_family", "must identify exact independently tested family")
                ref = self.text(attack.get("external_tool_ref"), ap + ".external_tool_ref", self.final)
                if self.final and ref not in tool_names:
                    self.error(ap + ".external_tool_ref", "must reference executed external tool")
                tool = next((t for t in tools if isinstance(t, dict) and t.get("name") == ref), {})
                try:
                    prefix = shlex.split(tool.get("command", ""))
                except (TypeError, ValueError):
                    prefix = []
                campaign = attack.get("campaign")
                self.campaign(campaign, ap + ".campaign", self.final)
                if isinstance(campaign, dict):
                    for j, run in enumerate(self.array(campaign.get("run_records"), ap + ".campaign.run_records")):
                        if not isinstance(run, dict):
                            continue
                        rp = f"{ap}.campaign.run_records[{j}]"
                        log = run.get("output_log")
                        if isinstance(log, str):
                            if log in independent_logs:
                                self.error(rp + ".output_log", "attack families require independent executed logs")
                            independent_logs.add(log)
                        try:
                            argv = shlex.split(run.get("command", ""))
                        except (TypeError, ValueError):
                            argv = []
                        if self.final and (not prefix or argv[:len(prefix)] != prefix):
                            self.error(rp + ".command", "must execute referenced external tool command")
                        actual = self.v2_inputs(run.get("input_parameters"), rp + ".input_parameters", target)
                        expected_inputs = tool.get("input_parameters") if isinstance(tool.get("input_parameters"), dict) else {}
                        if self.final and any(actual.get(k) != expected_inputs.get(k) for k in
                                              ("q", "n", "m", "family", "primitive", "parameter_id", "structure_parameters")):
                            self.error(rp + ".input_parameters", "must match pinned tool input")
        if self.final and not applicable:
            self.error(location + ".attacks", "at least one source-applicable attack must have a separately executed external-tool campaign")
        if self.final and names != seen:
            self.error(location + ".attacks", f"attack catalog and attack entries differ: {sorted(names ^ seen)}")
        for i, entry in enumerate(tools):
            tp = f"{location}.external_tools[{i}]"
            tool = self.obj(entry, tp, True)
            name = self.text(tool.get("name"), tp + ".name", self.final)
            if self.final and name not in ("SageMath", "Magma", "PROVIDER_ESTIMATOR", "SELF_AUTHORED_ESTIMATOR"):
                self.error(tp + ".name", "requires actually executed SageMath, Magma, scheme-provider estimator or SELF_AUTHORED_ESTIMATOR")
            for key in ("pin", "version", "command", "cost_model"):
                self.text(tool.get(key), tp + "." + key, self.final)
            pin = tool.get("pin")
            if self.final and isinstance(pin, str) and pin.strip().lower() in (
                    "latest", "main", "master", "head", "unversioned", "unknown"):
                self.error(tp + ".pin", "unversioned tool is not pinned")
            if self.final and name == "PROVIDER_ESTIMATOR":
                self.anchor(tool.get("provider_source_anchor"), tp + ".provider_source_anchor", True)
            script = tool.get("input_script")
            if self.final:
                self.evidence(script, tp + ".input_script")
            try:
                argv = shlex.split(tool.get("command", ""))
            except (TypeError, ValueError):
                argv = []
            executable = {"SageMath": "sage", "Magma": "magma", "PROVIDER_ESTIMATOR": None}.get(name)
            if self.final and (not argv or (executable and Path(argv[0]).name.lower() != executable)
                               or not isinstance(script, str) or script not in argv):
                self.error(tp + ".command", "declared executable must invoke hashed input_script")
            inputs = self.v2_inputs(tool.get("input_parameters"), tp + ".input_parameters", target)
            log = tool.get("output_log")
            if self.final or log is not None:
                self.evidence(log, tp + ".output_log")
            digest = self.text(tool.get("output_sha256"), tp + ".output_sha256", self.final)
            if digest and (not HEX.fullmatch(digest) or
                           self.hashes.get(log if isinstance(log, str) else "", "").lower() != digest.lower()):
                self.error(tp + ".output_sha256", "must equal indexed output_log SHA-256")
            self.complexity(tool.get("complexity_check"), tp + ".complexity_check")
            runs = self.run_records(tool.get("run_records"), tp + ".run_records", self.final, "estimator")
            if self.final and log not in [r.get("output_log") for r in runs if isinstance(r, dict)]:
                self.error(tp + ".output_log", "declared output must be produced by executed tool")
            for j, run in enumerate(runs):
                if not isinstance(run, dict):
                    continue
                rp = f"{tp}.run_records[{j}]"
                try:
                    executed_argv = shlex.split(run.get("command", ""))
                except (TypeError, ValueError):
                    executed_argv = []
                if self.final and (not argv or executed_argv[:len(argv)] != argv):
                    self.error(rp + ".command", "actual run must invoke declared external executable/input script")
                actual = self.v2_inputs(run.get("input_parameters"), rp + ".input_parameters", target)
                if self.final and any(actual.get(k) != inputs.get(k) for k in
                                      ("q", "n", "m", "family", "primitive", "parameter_id", "structure_parameters")):
                    self.error(rp + ".input_parameters", "must match pinned estimator input")
        for mode in ("classical", "quantum"):
            mp = location + "." + mode
            result = self.obj(s.get(mode), mp, self.final)
            if not result:
                continue
            self.text(result.get("cost_model"), mp + ".cost_model", self.final)
            bits = self.number(result.get("estimate_bits"), mp + ".estimate_bits", self.final, 0)
            self.evidence_list(result.get("evidence"), mp + ".evidence", self.final)
            log = result.get("tool_output_log")
            if self.final:
                self.evidence(log, mp + ".tool_output_log")
                if not isinstance(log, str) or log not in tool_logs or log not in self.array(result.get("evidence"), mp + ".evidence"):
                    self.error(mp + ".tool_output_log", "must cite executed external tool output")
            if self.final and isinstance(log, str):
                path = self.safe_path(log, mp + ".tool_output_log")
                if path is not None and path.is_file():
                    try:
                        output = path.read_text(encoding="utf-8")
                        try:
                            measured = json.loads(output)
                        except json.JSONDecodeError:
                            measured = json.loads(output.strip().splitlines()[-1])
                        if not isinstance(measured, dict):
                            raise ValueError("external output must be a JSON object")
                        expected = {"q": target.get("field_q"), "n": target.get("variables"),
                                    "m": target.get("equations"), "family": self.family,
                                    "primitive": self.primitive, "parameter_id": target.get("id")}
                        for key, val in expected.items():
                            if (type(measured.get(key)) is not int if key in ("q", "n", "m") else
                                    not isinstance(measured.get(key), str)) or measured.get(key) != val:
                                self.error(mp + ".tool_output_log", f"external JSON {key} differs from target")
                        self.check_structure_input(measured.get("structure_parameters"),
                                                   mp + ".tool_output_log.structure_parameters", target)
                        observed_mode = measured.get(mode)
                        if not isinstance(observed_mode, dict):
                            self.error(mp + ".tool_output_log", f"external JSON missing {mode} model")
                        else:
                            cost = observed_mode.get("cost_bits")
                            if type(cost) not in (int, float) or not math.isfinite(cost) or cost != bits:
                                self.error(mp + ".estimate_bits", f"does not match external JSON {mode}.cost_bits")
                            if observed_mode.get("model") != result.get("cost_model"):
                                self.error(mp + ".cost_model", f"does not match external JSON {mode}.model")
                        costs = measured.get("attack_costs")
                        if not isinstance(costs, dict):
                            self.error(mp + ".tool_output_log", "external JSON requires per-family attack_costs")
                        else:
                            observed_costs = []
                            for family in applicable:
                                cost_entry = costs.get(family)
                                cost = cost_entry.get(mode) if isinstance(cost_entry, dict) else None
                                if type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0:
                                    self.error(mp + ".tool_output_log", f"missing finite {mode} cost for {family}")
                                else:
                                    observed_costs.append(cost)
                            if self.final and not observed_costs:
                                self.error(mp + ".tool_output_log", "requires applicable attack with numeric cost")
                            if observed_costs and bits is not None and bits > min(observed_costs):
                                self.error(mp + ".estimate_bits", "must not exceed cheapest applicable attack")
                    except (OSError, UnicodeError, ValueError, IndexError) as exc:
                        self.error(mp + ".tool_output_log", f"external output requires parseable last-line JSON: {exc}")
            self.complexity(result.get("complexity_check"), mp + ".complexity_check")
            check = result.get("complexity_check")
            if self.final and isinstance(check, dict):
                measured_bits = self.number(check.get("result_bits"), mp + ".complexity_check.result_bits", True, 0)
                expression = check.get("expression")
                if bits is not None and measured_bits != bits:
                    self.error(mp + ".complexity_check.result_bits", "must match mode estimate_bits")
                if bits is not None and isinstance(expression, str):
                    found = re.search(r"=\s*(\d+(?:\.\d+)?)\s*$", expression)
                    if found is None or float(found.group(1)) != bits:
                        self.error(mp + ".complexity_check.expression", "explicit result must match estimate_bits")

    def validate(self, root):
        m = self.obj(root, "$", True)
        if not m:
            return
        if self.final and self.text(m.get("assessment_state"), "assessment_state", True) != "FINAL":
            self.error("assessment_state", "--final requires FINAL")
        if self.final and self.integer(m.get("schema_version"), "schema_version", True) != 2:
            self.error("schema_version", "version 2 required")
        self.sources(m.get("sources"))
        algorithm = self.obj(m.get("algorithm"), "algorithm", self.final)
        self.family = self.text(algorithm.get("family"), "algorithm.family", self.final)
        self.primitive = self.text(algorithm.get("primitive"), "algorithm.primitive", self.final)
        if self.final and self.family not in V2_FAMILIES:
            self.error("algorithm.family", "unknown/unsupported family cannot be FINAL; UOV requires legacy v1")
        if self.final and self.primitive not in V2_PRIMITIVES:
            self.error("algorithm.primitive", "unknown/unsupported primitive cannot be FINAL")
        if self.final and self.primitive not in V2_FAMILY_PRIMITIVES.get(self.family, frozenset()):
            self.error("algorithm.primitive", "primitive is not supported by the selected family profile")
        self.text(algorithm.get("name"), "algorithm.name", self.final)
        for i, row in enumerate(self.array(algorithm.get("source_anchors"), "algorithm.source_anchors", self.final)):
            self.anchor(row, f"algorithm.source_anchors[{i}]", self.final)
        self.profile = self.obj(algorithm.get("profile"), "algorithm.profile", self.final)
        for key, expected in (("family", self.family), ("primitive", self.primitive)):
            observed = self.text(self.profile.get(key), "algorithm.profile." + key, self.final)
            if self.final and observed != expected:
                self.error("algorithm.profile." + key, "must bind source-backed profile to algorithm")
        self.text(self.profile.get("scheme"), "algorithm.profile.scheme", self.final)
        self.anchor(self.profile.get("source_anchor"), "algorithm.profile.source_anchor", self.final)
        if self.final and self.family == "OTHER_MULTIVARIATE":
            invariant = self.obj(self.profile.get("structure_invariant"),
                                 "algorithm.profile.structure_invariant", True)
            self.text(invariant.get("claim"), "algorithm.profile.structure_invariant.claim", True)
            self.anchor(invariant.get("source_anchor"),
                        "algorithm.profile.structure_invariant.source_anchor", True)
            self.array(self.profile.get("family_attack_catalog"),
                       "algorithm.profile.family_attack_catalog", True)
        parameters = self.array(m.get("parameter_sets"), "parameter_sets", self.final)
        ids = set()
        for i, p in enumerate(parameters):
            name = self.parameter(p, f"parameter_sets[{i}]")
            if name in ids:
                self.error(f"parameter_sets[{i}].id", "duplicate parameter id")
            ids.add(name)
        findings = self.array(m.get("findings"), "findings")
        finding_ids = set()
        for i, item in enumerate(findings):
            self.finding(item, f"findings[{i}]")
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                if item["id"] in finding_ids:
                    self.error(f"findings[{i}].id", "duplicate finding id")
                finding_ids.add(item["id"])
        self.bilingual(m.get("conclusion"), "conclusion", self.final)
        scope = self.obj(m.get("scope"), "scope", self.final)
        for key in ("design", "proof", "code"):
            self.boolean(scope.get(key), "scope." + key, self.final)
        if self.final and scope.get("design") is not True:
            self.error("scope.design", "design coverage required for FINAL")
        if self.final and self.source_code_files and scope.get("code") is False:
            exclusion = self.obj(m.get("code_scope_exclusion"), "code_scope_exclusion", True)
            self.text(exclusion.get("reason"), "code_scope_exclusion.reason", True)
            self.anchor(exclusion.get("source_anchor"), "code_scope_exclusion.source_anchor", True)
            self.evidence_list(exclusion.get("evidence"), "code_scope_exclusion.evidence", True)
            if not exclusion:
                self.error("scope.code", "source includes apparent code; supported exclusion required")
        self.proof(m.get("proof"), scope.get("proof") is True)
        self.code(m.get("code"), scope.get("code") is True)
        ratings = self.obj(m.get("ratings"), "ratings", self.final)
        for key in ("design", "proof", "code", "overall"):
            rating = self.text(ratings.get(key), "ratings." + key, self.final)
            if self.final:
                if key == "overall" or scope.get(key) is True:
                    if rating not in RATINGS:
                        self.error("ratings." + key, "in-scope FINAL requires assessed severity; else PENDING")
                elif scope.get(key) is False and rating != "NOT_APPLICABLE":
                    self.error("ratings." + key, "out of scope requires NOT_APPLICABLE")
        if self.final:
            rank = {"Low": 1, "Medium": 2, "High": 3, "Severe": 4}
            for key in ("design", "proof", "code"):
                if rank.get(ratings.get(key), 0) > rank.get(ratings.get("overall"), 0):
                    self.error("ratings.overall", f"cannot underrate {key} assessment")
            for item in findings:
                if not isinstance(item, dict):
                    continue
                dimension = str(item.get("category", "")).lower()
                if dimension in ("design", "proof", "code") and rank.get(item.get("severity"), 0) > rank.get(ratings.get(dimension), 0):
                    self.error("ratings." + dimension, "must reflect most severe confirmed finding")
            if scope.get("proof") is True and not self.obj(m.get("proof"), "proof").get("claimed"):
                self.error("proof.claimed", "in-scope proof requires actual evidence; otherwise PENDING")
            if scope.get("code") is True and not self.obj(m.get("code"), "code").get("supplied"):
                self.error("code.supplied", "in-scope code requires actual evidence; otherwise PENDING")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", help="CASE/assessment_manifest.json")
    parser.add_argument("--final", action="store_true", help="enforce evidence-backed FINAL completeness")
    args = parser.parse_args(argv)
    try:
        data = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"INVALID: cannot read JSON manifest: {exc}", file=sys.stderr)
        return 1
    version = data.get("schema_version") if isinstance(data, dict) else None
    if version == 2 and type(version) is int:
        validator = MultivariateValidator(args.manifest, args.final)
    else:
        validator = Validator(args.manifest, args.final)
    if args.final or (validator.case / "evidence_hashes.json").exists():
        validator.load_hashes()
    validator.validate(data)
    if validator.errors:
        for issue in validator.errors:
            print("ERROR " + issue, file=sys.stderr)
        print(f"INVALID ({len(validator.errors)} error(s))", file=sys.stderr)
        return 1
    print("VALID FINAL (structural/evidence checks only; human cryptographic source-faithfulness review required)"
          if args.final else "VALID IN_PROGRESS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
