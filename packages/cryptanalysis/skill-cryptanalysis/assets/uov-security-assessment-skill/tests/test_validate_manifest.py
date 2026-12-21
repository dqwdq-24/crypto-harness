"""Regression tests for the standalone stdlib-only UOV manifest CLI."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_manifest.py"
ANCHOR = {"source_file": "source-spec.txt", "locator": "section 4.2", "claim": "UOV parameters and attacks"}


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.case = Path(self.tmp.name)
        self.hashes = {}
        self.counter = 0
        self.source = self.case / "source-spec.txt"
        self.source.write_text("UOV source specification v1\n", encoding="utf-8")
        script = self.case / "tools" / "attack.sage"
        script.parent.mkdir()
        script.write_text("print('estimated UOV work factor')\n", encoding="utf-8")
        self.hashes["tools/attack.sage"] = hashlib.sha256(script.read_bytes()).hexdigest()
        self.manifest = self.make_manifest()

    def evidence(self):
        self.counter += 1
        name = f"logs/run-{self.counter:04d}.txt"
        target = self.case / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"Execution {self.counter}: verified log\n", encoding="utf-8")
        self.hashes[name] = hashlib.sha256(target.read_bytes()).hexdigest()
        return name

    def make_run(self, seed=1):
        log = self.evidence()
        return {"run_id": f"run-{self.counter}", "timestamp": "2025-01-02T03:04:05Z",
                "command": "python3 run_assessment.py --seed " + str(seed), "exit_code": 0,
                "duration_seconds": 0.5, "seed": seed,
                "environment": {"python": "3.11.9", "host": "test-machine"},
                "output_log": log, "output_sha256": self.hashes[log], "evidence": [log],
                "outcome": "PASS"}

    def campaign(self):
        records = [self.make_run(seed=i) for i in range(3)]
        return {"kind": "deterministic", "status": "COMPLETE", "stability": {"confirmed": True},
                "evidence": [record["output_log"] for record in records], "run_records": records}

    def priority_track(self, track):
        result = {"track": track, "objective": track, "parameter_id": "uov-test",
                  "status": "COMPLETE", "campaigns": [self.campaign()]}
        if track in ("KEY_FORGERY", "SIGNATURE_FORGERY"):
            result["verifier_source_anchor"] = ANCHOR
            result["verifier_evidence"] = [self.evidence()]
            result["freshness_evidence"] = [self.evidence()]
        return result

    def make_manifest(self):
        tools_run = self.make_run()
        tools_run["command"] = "sage tools/attack.sage --seed 1"
        tools_run["input_parameters"] = {"q": 256, "v": 112, "o": 44}
        second_tool_run = self.make_run(seed=2)
        second_tool_run["command"] = "sage tools/attack.sage --seed 2"
        second_tool_run["input_parameters"] = {"q": 256, "v": 112, "o": 44}
        attacks = []
        names = ["DIRECT_MQ_BOOLEANSOLVE", "MINRANK_KEY_RECOVERY",
                 "INTERSECTION_HIGHRANK", "HASH_CHALLENGE", "WEDGE_PRODUCT"]
        tool_log = self.case / tools_run["output_log"]
        output = {"q": 256, "v": 112, "o": 44,
                  "classical": {"cost_bits": 128, "model": "field operations in distinct classical/quantum model"},
                  "quantum": {"cost_bits": 64, "model": "field operations in distinct classical/quantum model"},
                  "attack_costs": {name: {"classical": 128, "quantum": 64} for name in names}}
        tool_log.write_text("Execution completed: SageMath estimation\n" + json.dumps(output) + "\n", encoding="utf-8")
        self.hashes[tools_run["output_log"]] = hashlib.sha256(tool_log.read_bytes()).hexdigest()
        tools_run["output_sha256"] = self.hashes[tools_run["output_log"]]
        for name in names:
            item = self.campaign()
            for record in item["run_records"]:
                record["command"] = "sage tools/attack.sage --seed " + str(record["seed"])
                record["input_parameters"] = {"q": 256, "v": 112, "o": 44}
            attacks.append({"name": name, "applicable": True, "source_anchor": ANCHOR,
                            "attack_family": name, "external_tool_ref": "SageMath", "campaign": item})
        return {"schema_version": 1, "assessment_state": "FINAL",
                "sources": [{"path": str(self.source), "kind": "file",
                             "sha256": hashlib.sha256(self.source.read_bytes()).hexdigest()}],
                "conclusion": {"zh": "评估完成", "en": "Assessment complete"},
                "algorithm": {"family": "UOV", "name": "Example-UOV",
                              "source_anchors": [ANCHOR]},
                "parameter_sets": [{"id": "uov-test", "field_q": 256, "v": 112, "o": 44,
                                    "extension_field": {"degree": 8,
                                                        "definition": "GF(2)[x]/(x^8+x^4+x^3+x+1)"},
                                    "public_claims": [{"claim": "128-bit classical", "source_anchor": ANCHOR}],
                                    "data_sources": [ANCHOR],
                                    "priority_tracks": [self.priority_track(track)
                                                        for track in ("KEY_FORGERY", "SIGNATURE_FORGERY",
                                                                      "SECURITY_STRENGTH")],
                                    "security_strength": {"attack_catalog": names, "attacks": attacks,
                                                          "external_tools": [{"name": "SageMath",
                                                                              "pin": "docker.io/sagemath@sha256:8a1",
                                                                              "version": "10.4",
                                                                              "command": "sage tools/attack.sage",
                                                                              "input_script": "tools/attack.sage",
                                                                              "input_parameters": {"q": 256, "v": 112, "o": 44},
                                                                              "output_log": tools_run["output_log"],
                                                                              "output_sha256": tools_run["output_sha256"],
                                                                              "cost_model": "field operations",
                                                                              "complexity_check": self.check(),
                                                                              "run_records": [tools_run, second_tool_run]}],
                                                          "classical": self.model(128, tools_run["output_log"]),
                                                          "quantum": self.model(64, tools_run["output_log"])}}],
                "findings": [], "scope": {"design": True, "proof": False, "code": False},
                "proof": {"claimed": False, "obligations": []}, "code": {"supplied": False},
                "ratings": {"design": "Low", "proof": "NOT_APPLICABLE",
                            "code": "NOT_APPLICABLE", "overall": "Low"}}

    def check(self, bits=128):
        return {"expression": f"log2(2^{bits}) = {bits}", "result_bits": bits,
                "verified": True, "evidence": [self.evidence()]}

    def model(self, bits, tool_log):
        return {"cost_model": "field operations in distinct classical/quantum model",
                "estimate_bits": bits, "complexity_check": self.check(bits),
                "tool_output_log": tool_log, "evidence": [self.evidence(), tool_log]}

    def invoke(self, final=True):
        if getattr(self, "materialize", True):
            for finding in self.manifest.get("findings", []):
                finding_id = finding.get("id") if isinstance(finding, dict) else None
                if not isinstance(finding_id, str):
                    continue
                reproduction = finding.get("reproduction", {})
                if not isinstance(reproduction, dict):
                    continue
                for source in reproduction.get("files", []):
                    if not isinstance(source, dict) or not isinstance(source.get("path"), str):
                        continue
                    name = "repro/" + finding_id + "/" + source["path"]
                    target = self.case / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(source.get("content", ""), encoding="utf-8")
                    self.hashes[name] = hashlib.sha256(target.read_bytes()).hexdigest()
        path = self.case / "assessment_manifest.json"
        path.write_text(json.dumps(self.manifest), encoding="utf-8")
        (self.case / "evidence_hashes.json").write_text(json.dumps(self.hashes), encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), str(path)] + (["--final"] if final else []),
                              capture_output=True, text=True, check=False)

    def test_valid_final(self):
        response = self.invoke()
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertIn("VALID FINAL", response.stdout)

    def test_in_progress_partial(self):
        self.manifest = {"schema_version": 1, "parameter_sets": [{"id": "draft"}],
                         "ratings": {"overall": "PENDING"}}
        response = self.invoke(final=False)
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertNotEqual(self.invoke(final=True).returncode, 0)

    def test_final_rejects_blank_and_missing_evidence(self):
        self.manifest["algorithm"]["name"] = "  "
        self.manifest["parameter_sets"][0]["priority_tracks"][0]["campaigns"][0]["evidence"] = ["logs/missing.txt"]
        response = self.invoke()
        self.assertNotEqual(response.returncode, 0)
        self.assertIn("algorithm.name", response.stderr)
        self.assertIn("missing/invalid SHA-256", response.stderr)

    def test_claimed_proof_needs_executed_scheme_specific_obligation(self):
        self.manifest["scope"]["proof"] = True
        self.manifest["proof"]["claimed"] = True
        self.manifest["ratings"]["proof"] = "PENDING"
        response = self.invoke()
        self.assertNotEqual(response.returncode, 0)
        self.assertIn("proof.obligations", response.stderr)
        self.assertIn("ratings.proof", response.stderr)
        self.manifest["ratings"]["proof"] = "Low"
        artifact = self.case / "formal" / "uov_model.sage"
        artifact.parent.mkdir(parents=True)
        artifact.write_text("assert 2**8 == 256\n", encoding="utf-8")
        self.hashes["formal/uov_model.sage"] = hashlib.sha256(artifact.read_bytes()).hexdigest()
        formal_runs = [self.make_run(seed=1), self.make_run(seed=2)]
        for record in formal_runs:
            record["command"] = "sage formal/uov_model.sage"
        self.manifest["proof"]["obligations"] = [{"source_anchor": ANCHOR, "scheme_specific_obligation": "Extract forgery to MQ solver",
                                                     "obligation_type": "ALGEBRAIC", "method": "SageMath",
                                                     "formal_artifact": "formal/uov_model.sage", "status": "COMPLETE",
                                                     "execution_records": formal_runs, "evidence": [self.evidence()]}]
        self.assertEqual(self.invoke().returncode, 0)
        formal_runs[0]["command"] = "python3 formal/uov_model.sage"
        self.assertIn("directly execute declared formal tool", self.invoke().stderr)

    def test_supplied_code_needs_all_campaigns(self):
        self.manifest["scope"]["code"] = True
        self.manifest["code"]["supplied"] = True
        self.manifest["ratings"]["code"] = "Low"
        response = self.invoke()
        self.assertNotEqual(response.returncode, 0)
        self.assertIn("code.fuzzing", response.stderr)
        tools = {"build_kat": "make", "static": "cppcheck", "sanitizer": "ASan", "dynamic": "valgrind"}
        for key, tool in tools.items():
            item = self.campaign()
            item.update({"tool": tool, "source_anchor": ANCHOR})
            if key == "sanitizer":
                item["build_flags"] = "-fsanitize=address"
                item["instrumented_binary"] = self.evidence()
                item["build_command"] = "clang -fsanitize=address source.c -o " + item["instrumented_binary"]
            for record in item["run_records"]:
                record["command"] = (item["instrumented_binary"] if key == "sanitizer" else tool + " source.c")
            self.manifest["code"][key] = item
        fuzzing = []
        for i in range(3):
            item = self.campaign()
            item.update({"kind": "fuzzing", "tool": "AFL++", "campaign_id": f"fuzz-{i}",
                         "corpus": f"corpus-{i}", "corpus_evidence": self.evidence()})
            for j, record in enumerate(item["run_records"]):
                record["seed"] = i * 3 + j
                record["command"] = "afl-fuzz -i corpus -o output"
            fuzzing.append(item)
        self.manifest["code"]["fuzzing"] = fuzzing
        self.assertEqual(self.invoke().returncode, 0)
        self.manifest["code"]["fuzzing"][2] = self.manifest["code"]["fuzzing"][0]
        self.assertIn("fuzzing campaigns must be independent", self.invoke().stderr)

    def test_unsafe_evidence_path_and_symlink_escape(self):
        campaign = self.manifest["parameter_sets"][0]["priority_tracks"][0]["campaigns"][0]
        campaign["evidence"] = ["../outside.txt"]
        self.assertIn("unsafe path", self.invoke().stderr)
        outside = Path(self.tmp.name).parent / (Path(self.tmp.name).name + "-outside")
        outside.write_text("outside", encoding="utf-8")
        self.addCleanup(outside.unlink)
        (self.case / "escape.txt").symlink_to(outside)
        campaign["evidence"] = ["escape.txt"]
        self.hashes["escape.txt"] = hashlib.sha256(outside.read_bytes()).hexdigest()
        self.assertIn("symlink escapes CASE", self.invoke().stderr)

    def test_actual_sha_checked(self):
        self.assertEqual(self.invoke().returncode, 0)
        (self.case / "logs/run-0001.txt").write_text("TAMPERED", encoding="utf-8")
        self.assertIn("actual file SHA-256 mismatch", self.invoke().stderr)

    def test_unstable_and_high_severity_findings(self):
        reproduction = {"files": [{"path": "repro.py", "content": "print('repeatable forgery demonstration')\n"}],
                        "entry_file": "repro.py", "command": "python3 repro.py", "scope": "REDUCED_INSTANCE",
                        "expected": {"zh": "应拒绝签名", "en": "signature rejected"}, "actual": {"zh": "签名接受", "en": "signature accepted"}, "evidence": [self.evidence()]}
        finding = {"id": "DESIGN-001", "source_anchor": ANCHOR,
                   "category": "DESIGN", "severity": "High", "title": {"en": "Forgery", "zh": "伪造"},
                   "description": {"en": "Reproducible security failure", "zh": "可复现的安全失败"},
                   "reproduction": reproduction,
                   "stability": {"confirmed": False, "kind": "deterministic", "run_records": [self.make_run()]}}
        self.manifest["findings"] = [finding]
        self.manifest["ratings"]["design"] = "High"
        self.manifest["ratings"]["overall"] = "High"
        response = self.invoke()
        self.assertNotEqual(response.returncode, 0)
        self.assertIn("requires >= 3 actual runs", response.stderr)
        self.assertIn("cross_validation", response.stderr)
        finding["stability"]["confirmed"] = True
        finding["stability"]["run_records"] += [self.make_run(seed=i) for i in (2, 3)]
        for record in finding["stability"]["run_records"]:
            record["command"] = "python3 repro.py --seed " + str(record["seed"])
        checker = self.case / "formal" / "independent_checker.py"
        checker.parent.mkdir(exist_ok=True)
        checker.write_text("assert 2 + 2 == 4\n", encoding="utf-8")
        self.hashes["formal/independent_checker.py"] = hashlib.sha256(checker.read_bytes()).hexdigest()
        independent_run = self.make_run()
        independent_run["command"] = "python3 formal/independent_checker.py"
        finding["cross_validation"] = {"independent": True, "method": "second independent implementation",
                                        "checker_file": "formal/independent_checker.py",
                                        "evidence": [self.evidence()], "run_records": [independent_run]}
        self.assertEqual(self.invoke().returncode, 0)
        finding["cross_validation"]["run_records"][0] = finding["stability"]["run_records"][0]
        self.assertIn("independent output logs", self.invoke().stderr)
        finding["cross_validation"]["run_records"][0] = self.make_run()
        finding["cross_validation"]["run_records"][0]["command"] = "python3 formal/independent_checker.py"
        finding["reproduction"]["files"][0]["content"] = "TODO: implement attack"
        self.assertIn("placeholder", self.invoke().stderr)

    def test_stochastic_distinct_seeds_and_runs(self):
        self.manifest["findings"] = [{"id": "DESIGN-002", "source_anchor": ANCHOR, "category": "DESIGN", "severity": "Low",
                                      "title": {"zh": "失败", "en": "Failure"},
                                      "description": {"zh": "攻击可复现", "en": "Reproducible attack"},
                                      "reproduction": {"files": [{"path": "repro.py", "content": "print('attack demonstration')\n"}],
                                                       "entry_file": "repro.py", "command": "python3 repro.py",
                                                       "scope": "REDUCED_INSTANCE", "expected": {"zh": "拒绝", "en": "rejected"}, "actual": {"zh": "接受", "en": "accepted"},
                                                       "evidence": [self.evidence()]},
                                      "stability": {"confirmed": True, "kind": "stochastic",
                                                    "run_records": [self.make_run(seed=i) for i in range(29)]}}]
        self.assertIn("requires >= 30 actual runs", self.invoke().stderr)
        self.manifest["findings"][0]["stability"]["run_records"].append(self.make_run(seed=28))
        self.assertIn("distinct seeds", self.invoke().stderr)
        self.manifest["findings"][0]["stability"]["run_records"][-1]["seed"] = 29
        self.manifest["findings"][0]["stability"]["run_records"][0]["command"] = "python3 repro.py --seed 0"
        self.assertEqual(self.invoke().returncode, 0)

    def test_missing_attack_or_external_tool_fails(self):
        strength = self.manifest["parameter_sets"][0]["security_strength"]
        strength["attacks"].pop()
        strength["external_tools"] = []
        response = self.invoke()
        self.assertIn("unaccounted attacks", response.stderr)
        self.assertIn("external_tools", response.stderr)

    def test_direct_mq_cannot_be_excluded_or_all_attacks_excluded(self):
        attacks = self.manifest["parameter_sets"][0]["security_strength"]["attacks"]
        attacks[0] = {"name": "DIRECT_MQ_BOOLEANSOLVE", "applicable": False,
                      "source_anchor": ANCHOR, "exclusion_reason": "claimed impossibility",
                      "exclusion_evidence": [self.evidence()]}
        self.assertIn("DIRECT_MQ_BOOLEANSOLVE must be applicable and executed", self.invoke().stderr)
        for i, attack in enumerate(attacks):
            attacks[i] = {"name": attack["name"], "applicable": False,
                          "source_anchor": ANCHOR, "exclusion_reason": "claimed impossibility",
                          "exclusion_evidence": [self.evidence()]}
        response = self.invoke()
        self.assertIn("DIRECT_MQ_BOOLEANSOLVE must be applicable and executed", response.stderr)
        self.assertIn("at least one applicable attack with numeric family cost", response.stderr)

    def test_invalid_non_prime_power_field_q(self):
        self.manifest["parameter_sets"][0]["field_q"] = 12
        self.assertIn("prime power", self.invoke().stderr)
        self.manifest["parameter_sets"][0]["field_q"] = 257
        self.assertIn("must match prime-power exponent", self.invoke().stderr)

    def test_external_self_written_only_and_missing_attack_exclusion(self):
        strength = self.manifest["parameter_sets"][0]["security_strength"]
        strength["external_tools"][0]["name"] = "custom-python-estimator"
        self.assertIn("requires executed SageMath", self.invoke().stderr)
        strength["external_tools"][0]["name"] = "SageMath"
        strength["attacks"][2] = {"name": "INTERSECTION_HIGHRANK", "applicable": False,
                                   "source_anchor": ANCHOR, "exclusion_reason": "not applicable"}
        self.assertIn("exclusion_evidence", self.invoke().stderr)
        strength["attacks"][2]["exclusion_evidence"] = [self.evidence()]
        self.assertEqual(self.invoke().returncode, 0)

    def test_claimed_proof_or_code_cannot_be_out_of_scope(self):
        self.manifest["proof"]["claimed"] = True
        self.manifest["code"]["supplied"] = True
        response = self.invoke()
        self.assertIn("claimed proof cannot be out of scope", response.stderr)
        self.assertIn("supplied code cannot be out of scope", response.stderr)

    def test_malformed_json_values_never_traceback(self):
        self.manifest["parameter_sets"][0]["security_strength"]["external_tools"][0]["output_log"] = []
        self.manifest["parameter_sets"][0]["priority_tracks"][0]["campaigns"][0]["run_records"][0]["output_log"] = []
        self.manifest["findings"] = [{"id": "DESIGN-002", "source_anchor": ANCHOR, "category": "DESIGN", "severity": "Low",
                                      "reproduction": {"files": [{"path": ["bad"], "content": "bad"}]}}]
        response = self.invoke()
        self.assertNotEqual(response.returncode, 0)
        self.assertNotIn("Traceback", response.stderr)

    def test_final_state_conclusion_and_title_case_ratings(self):
        self.manifest.pop("assessment_state")
        self.manifest.pop("conclusion")
        self.manifest["ratings"]["overall"] = "LOW"
        response = self.invoke()
        self.assertIn("assessment_state", response.stderr)
        self.assertIn("conclusion", response.stderr)
        self.assertIn("ratings.overall", response.stderr)

    def test_sources_inventory_and_tool_parameters_bind_target(self):
        self.manifest.pop("sources")
        self.assertIn("sources", self.invoke().stderr)
        self.manifest["sources"] = [{"path": str(self.source), "kind": "file", "sha256": "0" * 64}]
        self.assertIn("actual source SHA-256 mismatch", self.invoke().stderr)
        self.manifest["sources"][0]["sha256"] = hashlib.sha256(self.source.read_bytes()).hexdigest()
        parameters = self.manifest["parameter_sets"][0]["security_strength"]["external_tools"][0]["input_parameters"]
        parameters["o"] = 1234
        self.assertIn("must equal target parameter set", self.invoke().stderr)
        parameters["o"] = 44
        self.assertEqual(self.invoke().returncode, 0)

    def test_directory_tree_inventory_matches_initializer(self):
        directory = self.case / "original-source"
        directory.mkdir()
        (directory / "source-spec.txt").write_text("source tree", encoding="utf-8")
        content_digest = hashlib.sha256((directory / "source-spec.txt").read_bytes()).digest()
        tree_digest = hashlib.sha256(b"source-spec.txt\0" + content_digest).hexdigest()
        self.manifest["sources"] = [{"path": str(directory), "kind": "directory-tree", "sha256": tree_digest}]
        self.assertEqual(self.invoke().returncode, 0)
        (directory / "source-spec.txt").write_text("tampered", encoding="utf-8")
        self.assertIn("actual source SHA-256 mismatch", self.invoke().stderr)

    def test_campaign_kind_and_minimum_real_repetitions(self):
        campaign = self.manifest["parameter_sets"][0]["priority_tracks"][0]["campaigns"][0]
        campaign["run_records"].pop()
        self.assertIn("requires >= 3 actual runs", self.invoke().stderr)
        campaign["kind"] = "fuzzing"
        self.assertIn("requires >= 3 actual runs", self.invoke().stderr)

    def test_finding_id_category_scope_bilingual_and_uniqueness(self):
        finding = {"id": "CODE-001", "category": "DESIGN", "source_anchor": ANCHOR,
                   "severity": "Low", "title": {"zh": "问题", "en": "Issue"},
                   "description": {"zh": "测试", "en": "Test"},
                   "reproduction": {"files": [{"path": "run.py", "content": "print('reproduction test')\n"}],
                                    "entry_file": "run.py", "command": "python3 run.py",
                                    "scope": "CUSTOM_SCOPE", "expected": "failure",
                                    "actual": {"zh": "失败", "en": "failure"}, "evidence": [self.evidence()]},
                   "stability": {"kind": "deterministic", "confirmed": True,
                                 "run_records": [self.make_run(seed=i) for i in range(3)]}}
        self.manifest["findings"] = [finding, dict(finding)]
        response = self.invoke()
        for required in ("category-matching", "duplicate finding id", "reproduction.scope", "expected"):
            self.assertIn(required, response.stderr)

    def test_optional_report_fields_require_bilingual_text_and_hashed_tool_evidence(self):
        evidence = self.evidence()
        runs = [self.make_run(seed=i) for i in range(3)]
        for record in runs:
            record["command"] = "python3 run.py --seed " + str(record["seed"])
        finding = {"id": "DESIGN-001", "category": "DESIGN", "source_anchor": ANCHOR,
                   "severity": "Low", "title": {"zh": "问题", "en": "Issue"},
                   "description": {"zh": "测试", "en": "Test"},
                   "detection_result": "claimed result",
                   "tools": [{"name": "SageMath", "version": "10.4", "command": "sage tools/attack.sage",
                              "result": {"zh": "已运行", "en": "Executed"},
                              "evidence_files": ["logs/not-hashed.txt"]}],
                   "reproduction": {"files": [{"path": "run.py", "content": "print('reproduction test')\n"}],
                                    "entry_file": "run.py", "command": "python3 run.py",
                                    "scope": "ESTIMATOR_REPRODUCTION",
                                    "expected": {"zh": "预期", "en": "Expected"},
                                    "actual": {"zh": "结果", "en": "Result"}, "evidence": [evidence]},
                   "stability": {"kind": "deterministic", "confirmed": True, "run_records": runs}}
        self.manifest["findings"] = [finding]
        result = self.invoke()
        self.assertIn("findings[0].detection_result", result.stderr)
        self.assertIn("findings[0].tools[0].evidence_files", result.stderr)
        finding["detection_result"] = {"zh": "已确认", "en": "Confirmed"}
        finding["tools"][0]["evidence_files"] = [evidence]
        self.assertEqual(self.invoke().returncode, 0)

    def test_odd_characteristic_requires_separate_symmetric_attack(self):
        parameter = self.manifest["parameter_sets"][0]
        parameter["field_q"] = 3
        parameter["extension_field"] = {"degree": 1, "definition": "GF(3)"}
        parameter["security_strength"]["external_tools"][0]["input_parameters"]["q"] = 3
        for record in parameter["security_strength"]["external_tools"][0]["run_records"]:
            record["input_parameters"]["q"] = 3
        for attack in parameter["security_strength"]["attacks"]:
            for record in attack["campaign"]["run_records"]:
                record["input_parameters"]["q"] = 3
        tool = parameter["security_strength"]["external_tools"][0]
        tool_log = self.case / tool["output_log"]
        output = json.loads(tool_log.read_text(encoding="utf-8").strip().splitlines()[-1])
        output["q"] = 3
        tool_log.write_text(json.dumps(output), encoding="utf-8")
        self.hashes[tool["output_log"]] = hashlib.sha256(tool_log.read_bytes()).hexdigest()
        tool["output_sha256"] = self.hashes[tool["output_log"]]
        tool["run_records"][0]["output_sha256"] = tool["output_sha256"]
        self.assertIn("SYMMETRIC_ALGEBRA_ODD_CHARACTERISTIC", self.invoke().stderr)
        strength = parameter["security_strength"]
        strength["attack_catalog"].append("SYMMETRIC_ALGEBRA_ODD_CHARACTERISTIC")
        strength["attacks"].append({"name": "SYMMETRIC_ALGEBRA_ODD_CHARACTERISTIC",
                                    "applicable": False, "source_anchor": ANCHOR,
                                    "exclusion_reason": "documented structural precondition absent",
                                    "exclusion_evidence": [self.evidence()]})
        self.assertEqual(self.invoke().returncode, 0)

    def test_fake_sage_run_and_attack_family_reuse_rejected(self):
        strength = self.manifest["parameter_sets"][0]["security_strength"]
        strength["external_tools"][0]["run_records"][0]["command"] = "python3 fake_sage.py"
        self.assertIn("actual run must invoke declared", self.invoke().stderr)
        strength["external_tools"][0]["run_records"][0]["command"] = "sage tools/attack.sage --seed 1"
        strength["attacks"][0]["campaign"]["run_records"][0]["command"] = "python3 fake_sage.py"
        self.assertIn("must execute referenced external tool command", self.invoke().stderr)
        strength["attacks"][0]["campaign"]["run_records"][0]["command"] = "sage tools/attack.sage --seed 0"
        strength["attacks"][1]["campaign"] = strength["attacks"][0]["campaign"]
        self.assertIn("attack families must use independent executed logs", self.invoke().stderr)

    def test_rating_aggregation_and_findings_floor(self):
        self.manifest["ratings"]["design"] = "Severe"
        self.assertIn("cannot underrate design", self.invoke().stderr)
        self.manifest["ratings"]["overall"] = "Severe"
        self.assertEqual(self.invoke().returncode, 0)

    def test_priority_objective_and_reused_logs_rejected(self):
        tracks = self.manifest["parameter_sets"][0]["priority_tracks"]
        tracks[0]["objective"] = "SECURITY_STRENGTH"
        self.assertIn("must explicitly name exact track objective", self.invoke().stderr)
        tracks[0]["objective"] = tracks[0]["track"]
        tracks[1]["campaigns"] = tracks[0]["campaigns"]
        self.assertIn("priority tracks must have independent logs", self.invoke().stderr)

    def test_code_detected_in_source_cannot_be_hidden(self):
        code = self.case / "scheme.c"
        code.write_text("int uov_sign(void) { return 0; }\n", encoding="utf-8")
        self.manifest["sources"].append({"path": str(code), "kind": "file",
                                         "sha256": hashlib.sha256(code.read_bytes()).hexdigest()})
        self.assertIn("source includes 1 apparent code file", self.invoke().stderr)

    def test_materialized_reproduction_must_match_embedded_content(self):
        finding = {"id": "DESIGN-007", "category": "DESIGN", "source_anchor": ANCHOR,
                   "severity": "Low", "title": {"zh": "复现", "en": "Reproduction"},
                   "description": {"zh": "复现差异", "en": "Mismatched source"},
                   "reproduction": {"files": [{"path": "example.py", "content": "print('real attack demonstration')\n"}],
                                    "entry_file": "example.py", "command": "python3 example.py",
                                    "scope": "REDUCED_INSTANCE", "expected": {"zh": "失败", "en": "Fail"},
                                    "actual": {"zh": "成功", "en": "Succeed"}, "evidence": [self.evidence()]},
                   "stability": {"kind": "deterministic", "confirmed": True,
                                 "run_records": [self.make_run(seed=i) for i in range(3)]}}
        finding["stability"]["run_records"][0]["command"] = "python3 example.py"
        self.manifest["findings"] = [finding]
        self.assertEqual(self.invoke().returncode, 0)
        target = self.case / "repro" / "DESIGN-007" / "example.py"
        target.write_text("print('tampered attack demonstration')\n", encoding="utf-8")
        self.materialize = False
        self.hashes["repro/DESIGN-007/example.py"] = hashlib.sha256(target.read_bytes()).hexdigest()
        self.assertIn("materialized reproduction content does not match", self.invoke().stderr)

    def test_self_consistent_inflated_bits_rejected_by_external_output(self):
        mode = self.manifest["parameter_sets"][0]["security_strength"]["classical"]
        mode["estimate_bits"] = 99999
        mode["complexity_check"]["result_bits"] = 99999
        mode["complexity_check"]["expression"] = "log2(2^99999) = 99999"
        self.assertIn("does not match external JSON classical.cost_bits", self.invoke().stderr)

    def test_reported_bits_cannot_exceed_cheapest_family(self):
        strength = self.manifest["parameter_sets"][0]["security_strength"]
        tool = strength["external_tools"][0]
        log = self.case / tool["output_log"]
        output = json.loads(log.read_text(encoding="utf-8").strip().splitlines()[-1])
        output["attack_costs"]["DIRECT_MQ_BOOLEANSOLVE"]["classical"] = 80
        log.write_text(json.dumps(output), encoding="utf-8")
        self.hashes[tool["output_log"]] = hashlib.sha256(log.read_bytes()).hexdigest()
        tool["output_sha256"] = self.hashes[tool["output_log"]]
        tool["run_records"][0]["output_sha256"] = tool["output_sha256"]
        self.assertIn("must not exceed cheapest applicable attack", self.invoke().stderr)

    def test_external_output_must_have_numeric_model_and_pinned_inputs(self):
        tool = self.manifest["parameter_sets"][0]["security_strength"]["external_tools"][0]
        log = self.case / tool["output_log"]
        log.write_text("Execution 1: verified log\n", encoding="utf-8")
        self.hashes[tool["output_log"]] = hashlib.sha256(log.read_bytes()).hexdigest()
        tool["output_sha256"] = self.hashes[tool["output_log"]]
        tool["run_records"][0]["output_sha256"] = tool["output_sha256"]
        self.assertIn("external output requires parseable last-line JSON", self.invoke().stderr)
        output = {"q": 3, "v": 112, "o": 44,
                  "classical": {"cost_bits": 128, "model": "field operations in distinct classical/quantum model"},
                  "quantum": {"cost_bits": 64, "model": "field operations in distinct classical/quantum model"}}
        log.write_text(json.dumps(output), encoding="utf-8")
        self.hashes[tool["output_log"]] = hashlib.sha256(log.read_bytes()).hexdigest()
        tool["output_sha256"] = self.hashes[tool["output_log"]]
        tool["run_records"][0]["output_sha256"] = tool["output_sha256"]
        self.assertIn("external JSON q differs from target", self.invoke().stderr)

    def test_bits_cannot_exceed_expression_or_measured_result(self):
        mode = self.manifest["parameter_sets"][0]["security_strength"]["classical"]
        mode["estimate_bits"] = 99999
        response = self.invoke()
        self.assertIn("must match stated mode estimate_bits", response.stderr)
        self.assertIn("explicit calculated result must match estimate_bits", response.stderr)

    def test_real_run_fields_and_wedge_product_are_required(self):
        self.manifest["parameter_sets"][0]["security_strength"]["attacks"].pop()
        self.manifest["parameter_sets"][0]["security_strength"]["attack_catalog"].pop()
        response = self.invoke()
        self.assertIn("WEDGE_PRODUCT", response.stderr)
        record = self.manifest["parameter_sets"][0]["priority_tracks"][0]["campaigns"][0]["run_records"][0]
        del record["environment"]
        record["exit_code"] = 1
        response = self.invoke()
        self.assertIn("environment", response.stderr)
        self.assertIn("exit_code 0", response.stderr)


if __name__ == "__main__":
    unittest.main()
