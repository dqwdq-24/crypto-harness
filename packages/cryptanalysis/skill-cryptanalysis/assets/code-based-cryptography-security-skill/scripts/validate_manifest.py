#!/usr/bin/env python3
import argparse
import hashlib
import json
import re
import sys
from pathlib import PurePosixPath, Path

SEVERITIES = ["Low", "Medium", "High", "Severe"]
LEVELS = set(SEVERITIES + ["PENDING", "NOT_APPLICABLE"])
LEVEL_INDEX = {v: i for i, v in enumerate(SEVERITIES)}
COVERAGE = {"NOT_STARTED", "PARTIAL", "COMPLETE", "NOT_APPLICABLE"}
TRACK_STATES = {"NOT_STARTED", "PARTIAL", "COMPLETE", "NOT_APPLICABLE"}
TRACKS = ("KEY_RECOVERY", "SIGNATURE_FORGERY", "KEM_CCA", "KEX_AKE", "SECURITY_STRENGTH")
REQUIRED_TRACKS = {"signature": {"KEY_RECOVERY", "SIGNATURE_FORGERY", "SECURITY_STRENGTH"}, "kem": {"KEY_RECOVERY", "KEM_CCA", "SECURITY_STRENGTH"}, "kex": {"KEX_AKE", "SECURITY_STRENGTH"}}
CRITERIA = ("theoretical_security", "concrete_security", "side_channel", "forward_secrecy", "multi_key", "key_reuse")
SCOPES = {"FULL_PARAMETERS", "REDUCED_INSTANCE", "ESTIMATOR_REPRODUCTION", "FORMAL_COUNTEREXAMPLE", "IMPLEMENTATION_HARNESS"}
EVIDENCE_TYPES = {
    "FORMAL_PROOF", "COUNTEREXAMPLE", "SYMBOLIC_TRACE", "EXACT_COMPUTATION", "EXECUTABLE_TEST",
    "ESTIMATOR", "STATIC_ANALYSIS", "DYNAMIC_ANALYSIS", "FUZZING", "SIDE_CHANNEL_MEASUREMENT",
    "SOURCE_AUDIT", "MANUAL_ANALYSIS", "NOT_RUN"
}
ATTACK_OBJECTIVES = {
    "SIGNATURE_FORGERY", "SECURITY_STRENGTH", "KEY_RECOVERY", "KEM_CCA", "KEX_AKE", "SIDE_CHANNEL",
    "RANDOMNESS", "CANONICALITY", "CORRECTNESS", "PROOF_SOUNDNESS", "IMPLEMENTATION_SAFETY", "OTHER"
}
PREFIX = {"design": "DESIGN-", "proof": "PROOF-", "code": "CODE-"}
PLACEHOLDER_PATTERNS = (r"\bTODO\b", r"\bTBD\b", r"placeholder", r"not implemented", r"fill me")
STABILITY_STATUSES = {"NOT_RUN", "RUNNING", "UNSTABLE", "STABLE", "CONFIRMED"}
STABILITY_MODES = {"DETERMINISTIC", "STOCHASTIC", "ESTIMATOR", "SIDE_CHANNEL", "FUZZING", "FORMAL"}
MIN_STABILITY_RUNS = {"DETERMINISTIC": 3, "STOCHASTIC": 30, "ESTIMATOR": 2, "SIDE_CHANNEL": 5, "FUZZING": 3, "FORMAL": 2}
TOOL_CAPABILITY_STATUSES = {"NOT_APPLICABLE", "NOT_RUN", "INSTALLING", "BLOCKED", "AVAILABLE", "CONFIRMED"}
CAPABILITY_TOOL_RULES = {
    "coding_estimation": {"cryptographic-estimators"},
    "formal_computational": {"easycrypt", "cryptoverif"},
    "static_analysis": {"scan-build", "cppcheck", "semgrep"},
    "sanitizers": {"clang", "gcc"},
    "dynamic_analysis": {"valgrind"},
    "fuzzing": {"afl-fuzz", "clang"},
}



def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_evidence_paths(obj):
    found = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "evidence_files" and isinstance(v, list):
                found.extend(str(x) for x in v if str(x).strip())
            else:
                found.extend(collect_evidence_paths(v))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(collect_evidence_paths(item))
    return found


def validate_evidence_integrity(data, manifest_path, errors, final):
    if not final:
        return
    base = manifest_path.parent.resolve()
    integrity = data.get("evidence_integrity", {})
    if not isinstance(integrity, dict):
        err(errors, "evidence_integrity must be object")
        return
    if integrity.get("hash_algorithm") != "SHA-256":
        err(errors, "evidence_integrity.hash_algorithm must be SHA-256")
    rel_manifest = integrity.get("hash_manifest")
    if not safe_repro_path(rel_manifest):
        err(errors, "evidence_integrity.hash_manifest must be a safe relative path")
        return
    hash_path = base / str(rel_manifest)
    if not hash_path.is_file():
        err(errors, f"evidence hash manifest does not exist: {rel_manifest}")
        return
    try:
        hashes = json.loads(hash_path.read_text(encoding="utf-8"))
    except Exception as e:
        err(errors, f"cannot parse evidence hash manifest: {e}")
        return
    if not isinstance(hashes, dict):
        err(errors, "evidence hash manifest must contain an object mapping paths to SHA-256")
        return
    allowed_roots = {"logs", "evidence", "formal"}
    for rel in sorted(set(collect_evidence_paths(data))):
        if not safe_repro_path(rel):
            err(errors, f"evidence path must be safe and relative: {rel!r}")
            continue
        pp = PurePosixPath(rel)
        if not pp.parts or pp.parts[0] not in allowed_roots:
            err(errors, f"evidence path must be under logs/, evidence/, or formal/: {rel}")
            continue
        fp = base / rel
        if not fp.is_file():
            err(errors, f"referenced evidence file does not exist: {rel}")
            continue
        expected = hashes.get(rel)
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
            err(errors, f"evidence hash missing or invalid for: {rel}")
            continue
        actual = sha256_file(fp)
        if actual.lower() != expected.lower():
            err(errors, f"evidence hash mismatch for: {rel}")

def bilingual_text(value):
    return isinstance(value, dict) and all(str(value.get(k, "")).strip() for k in ("zh", "en"))


def err(errors, msg):
    errors.append(msg)


def is_signature(algo):
    return "signature" in str(algo.get("category", "")).lower() or "签名" in str(algo.get("category", ""))


def validate_tool(tool, where, errors, final):
    if not isinstance(tool, dict):
        err(errors, f"{where}: tool entry must be object")
        return
    if not tool.get("name"):
        err(errors, f"{where}: tool.name is required")
    ran = bool(tool.get("ran"))
    if ran:
        for k in ("version", "command", "result"):
            if not str(tool.get(k, "")).strip():
                err(errors, f"{where}: executed tool requires {k}")
        if final and not tool.get("evidence_files"):
            err(errors, f"{where}: executed tool requires evidence_files in final mode")


def safe_repro_path(value):
    try:
        p = PurePosixPath(str(value))
        return bool(str(value)) and not p.is_absolute() and ".." not in p.parts
    except Exception:
        return False


def validate_reproduction(repro, where, errors, final):
    if not isinstance(repro, dict):
        err(errors, f"{where}: reproduction object is required")
        return
    scope = repro.get("scope")
    if scope not in SCOPES:
        err(errors, f"{where}: reproduction.scope must be one of {sorted(SCOPES)}")
    files = repro.get("files")
    if not isinstance(files, list) or not files:
        err(errors, f"{where}: reproduction.files must contain at least one source file")
        files = []
    file_paths = set()
    for i, item in enumerate(files):
        fw = f"{where}.files[{i}]"
        if not isinstance(item, dict):
            err(errors, f"{fw}: must be object")
            continue
        path = item.get("path")
        if not safe_repro_path(path):
            err(errors, f"{fw}: unsafe or empty path")
        else:
            file_paths.add(str(path))
        if not str(item.get("language", "")).strip():
            err(errors, f"{fw}: language is required")
        content = item.get("content")
        if not isinstance(content, str) or not content.strip():
            err(errors, f"{fw}: complete source content is required")
        elif final:
            for pat in PLACEHOLDER_PATTERNS:
                if re.search(pat, content, flags=re.I):
                    err(errors, f"{fw}: placeholder-like content is not allowed in final mode ({pat})")
    entry = str(repro.get("entry_file", ""))
    if not entry or entry not in file_paths:
        err(errors, f"{where}: entry_file must match one reproduction file path")
    for k in ("command", "working_directory"):
        if not str(repro.get(k, "")).strip():
            err(errors, f"{where}: {k} is required")
    for k in ("expected_result", "actual_result"):
        if final and not bilingual_text(repro.get(k)):
            err(errors, f"{where}: {k} must contain non-empty zh and en values in final mode")
    if final:
        if repro.get("ran") is not True:
            err(errors, f"{where}: reproduction.ran must be true in final mode")
        if "exit_code" not in repro or not isinstance(repro.get("exit_code"), int):
            err(errors, f"{where}: integer exit_code is required in final mode")
        if not repro.get("evidence_files"):
            err(errors, f"{where}: reproduction.evidence_files is required in final mode")
    if repro.get("limitations") and final and not bilingual_text(repro.get("limitations")):
        err(errors, f"{where}: limitations must contain zh and en in final mode")



def validate_stability(stability, where, errors, final):
    if not isinstance(stability, dict):
        err(errors, f"{where}: stability object is required")
        return
    status = stability.get("status")
    mode = stability.get("mode")
    if status not in STABILITY_STATUSES:
        err(errors, f"{where}: status must be one of {sorted(STABILITY_STATUSES)}")
    if mode not in STABILITY_MODES:
        err(errors, f"{where}: mode must be one of {sorted(STABILITY_MODES)}")
        mode = None
    required = stability.get("required_runs")
    completed = stability.get("completed_runs")
    if not isinstance(required, int) or required < 1:
        err(errors, f"{where}: required_runs must be a positive integer")
        required = 0
    if not isinstance(completed, int) or completed < 0:
        err(errors, f"{where}: completed_runs must be a non-negative integer")
        completed = 0
    if mode and isinstance(required, int) and required < MIN_STABILITY_RUNS[mode]:
        err(errors, f"{where}: required_runs must be >= {MIN_STABILITY_RUNS[mode]} for {mode}")
    successes = stability.get("successes")
    failures = stability.get("failures")
    rate = stability.get("success_rate")
    if not isinstance(successes, int) or successes < 0:
        err(errors, f"{where}: successes must be a non-negative integer")
    if not isinstance(failures, int) or failures < 0:
        err(errors, f"{where}: failures must be a non-negative integer")
    if isinstance(successes, int) and isinstance(failures, int) and successes + failures != completed:
        err(errors, f"{where}: successes + failures must equal completed_runs")
    if not isinstance(rate, (int, float)) or not 0.0 <= float(rate) <= 1.0:
        err(errors, f"{where}: success_rate must be in [0,1]")
    records = stability.get("run_records")
    if not isinstance(records, list):
        err(errors, f"{where}: run_records must be a list")
        records = []
    if completed and len(records) < completed:
        err(errors, f"{where}: run_records must contain every completed run")
    for i, rec in enumerate(records):
        rw = f"{where}.run_records[{i}]"
        if not isinstance(rec, dict):
            err(errors, f"{rw}: must be object")
            continue
        for k in ("run_id", "command", "exit_code", "success", "runtime_seconds"):
            if k not in rec:
                err(errors, f"{rw}: {k} is required")
        if final and not rec.get("evidence_files"):
            err(errors, f"{rw}: evidence_files required in final mode")
    if final:
        if status != "CONFIRMED":
            err(errors, f"{where}: status must be CONFIRMED in final mode")
        if completed < required:
            err(errors, f"{where}: completed_runs must be >= required_runs in final mode")
        if mode in {"STOCHASTIC", "SIDE_CHANNEL", "FUZZING"}:
            seeds = stability.get("independent_seeds")
            if not isinstance(seeds, int) or seeds < required:
                err(errors, f"{where}: independent_seeds must be >= required_runs for {mode}")
        if mode in {"DETERMINISTIC", "ESTIMATOR", "FORMAL"} and stability.get("deterministic_output_consistent") is not True:
            err(errors, f"{where}: deterministic_output_consistent must be true for {mode}")
        if not isinstance(stability.get("environment_fingerprint"), dict) or not stability.get("environment_fingerprint"):
            err(errors, f"{where}: environment_fingerprint is required in final mode")
        if not stability.get("evidence_files"):
            err(errors, f"{where}: stability evidence_files is required in final mode")
        for k in ("seed_strategy", "acceptance_criterion", "summary"):
            if not bilingual_text(stability.get(k)):
                err(errors, f"{where}: {k} must contain non-empty zh and en values in final mode")


def validate_cross_validation(cv, where, errors, final, severity):
    required = final and severity in {"Severe", "High"}
    if not cv:
        if required:
            err(errors, f"{where}: independent cross_validation is required for Severe/High findings")
        return
    if not isinstance(cv, dict):
        err(errors, f"{where}: cross_validation must be object")
        return
    if cv.get("status") not in {"PENDING", "CONFIRMED", "FAILED"}:
        err(errors, f"{where}: status must be PENDING/CONFIRMED/FAILED")
    if final and required:
        if cv.get("status") != "CONFIRMED":
            err(errors, f"{where}: status must be CONFIRMED for Severe/High findings")
        if cv.get("independent_from_primary") is not True:
            err(errors, f"{where}: independent_from_primary must be true")
        for k in ("method", "result"):
            if not bilingual_text(cv.get(k)):
                err(errors, f"{where}: {k} must contain non-empty zh and en values")
        if not cv.get("evidence_files"):
            err(errors, f"{where}: evidence_files required")

def validate_finding(kind, finding, idx, errors, final):
    where = f"findings.{kind}[{idx}]"
    if not isinstance(finding, dict):
        err(errors, f"{where}: finding must be object")
        return
    fid = str(finding.get("id", ""))
    if not re.fullmatch(re.escape(PREFIX[kind]) + r"\d{3,}", fid):
        err(errors, f"{where}: invalid id {fid!r}")
    for k in ("name", "description", "detection_result", "security_impact", "severity", "attack_objective"):
        if not finding.get(k):
            err(errors, f"{where}: {k} is required")
    if finding.get("attack_objective") not in ATTACK_OBJECTIVES:
        err(errors, f"{where}: invalid attack_objective {finding.get('attack_objective')!r}")
    if final:
        for k in ("name", "description", "detection_result", "security_impact"):
            if not bilingual_text(finding.get(k)):
                err(errors, f"{where}: {k} must contain non-empty zh and en values in final mode")
        if finding.get("fix_recommendation") and not bilingual_text(finding.get("fix_recommendation")):
            err(errors, f"{where}: fix_recommendation must contain zh and en values in final mode")
    if finding.get("severity") not in SEVERITIES:
        err(errors, f"{where}: severity must be Severe/High/Medium/Low")
    et = finding.get("evidence_type")
    if et and et not in EVIDENCE_TYPES:
        err(errors, f"{where}: invalid evidence_type {et!r}")
    if final and not et:
        err(errors, f"{where}: evidence_type is required in final mode")
    tools = finding.get("tools", [])
    if not isinstance(tools, list):
        err(errors, f"{where}: tools must be list")
    else:
        for j, tool in enumerate(tools):
            validate_tool(tool, f"{where}.tools[{j}]", errors, final)
    if kind == "proof" and final:
        if not finding.get("security_property"):
            err(errors, f"{where}: security_property is required")
        if not finding.get("affects_original_conclusion"):
            err(errors, f"{where}: affects_original_conclusion is required")
    if kind == "code" and final:
        loc = finding.get("location", {})
        if not isinstance(loc, dict) or not loc.get("file"):
            err(errors, f"{where}: code finding requires location.file")
    validate_reproduction(finding.get("reproduction"), f"{where}.reproduction", errors, final)
    validate_stability(finding.get("stability"), f"{where}.stability", errors, final)
    validate_cross_validation(finding.get("cross_validation"), f"{where}.cross_validation", errors, final, finding.get("severity"))


def max_severity(findings):
    vals = [f.get("severity") for f in findings if isinstance(f, dict) and f.get("severity") in LEVEL_INDEX]
    return max(vals, key=LEVEL_INDEX.get) if vals else None



def validate_campaign(campaign, where, errors, final, params):
    if not isinstance(campaign, dict):
        err(errors, f"{where}: campaign must be object")
        return
    pset = str(campaign.get("parameter_set", ""))
    if not pset:
        err(errors, f"{where}: parameter_set is required")
    elif params and pset not in params:
        err(errors, f"{where}: parameter_set {pset!r} is not declared by algorithm")
    mode = campaign.get("mode")
    if mode not in STABILITY_MODES:
        err(errors, f"{where}: mode must be one of {sorted(STABILITY_MODES)}")
        return
    required = campaign.get("required_runs")
    completed = campaign.get("completed_runs")
    if not isinstance(required, int) or required < MIN_STABILITY_RUNS[mode]:
        err(errors, f"{where}: required_runs must be >= {MIN_STABILITY_RUNS[mode]} for {mode}")
        required = 0
    if not isinstance(completed, int) or completed < 0:
        err(errors, f"{where}: completed_runs must be a non-negative integer")
        completed = 0
    if final:
        if campaign.get("status") != "CONFIRMED":
            err(errors, f"{where}: status must be CONFIRMED in final mode")
        if completed < required:
            err(errors, f"{where}: completed_runs must be >= required_runs")
        if mode in {"STOCHASTIC", "SIDE_CHANNEL", "FUZZING"}:
            seeds = campaign.get("independent_seeds")
            if not isinstance(seeds, int) or seeds < required:
                err(errors, f"{where}: independent_seeds must be >= required_runs for {mode}")
        if not bilingual_text(campaign.get("summary")):
            err(errors, f"{where}: summary must be bilingual in final mode")
        if not campaign.get("evidence_files"):
            err(errors, f"{where}: evidence_files required in final mode")

def validate_priority_tracks(data, errors, final):
    algo = data.get("algorithm", {}) if isinstance(data.get("algorithm"), dict) else {}
    params = {str(x) for x in algo.get("parameter_sets", []) if str(x).strip()}
    tracks = data.get("priority_tracks", {})
    if not isinstance(tracks, dict):
        err(errors, "priority_tracks must be object")
        return
    for name in TRACKS:
        rec = tracks.get(name)
        if not isinstance(rec, dict):
            err(errors, f"priority_tracks.{name} is required")
            continue
        state = rec.get("state")
        if state not in TRACK_STATES:
            err(errors, f"priority_tracks.{name}.state must be one of {sorted(TRACK_STATES)}")
        covered = {str(x) for x in rec.get("assessed_parameter_sets", [])}
        if final and state == "COMPLETE":
            missing = params - covered
            if missing:
                err(errors, f"priority_tracks.{name}: missing parameter sets {sorted(missing)}")
            if not bilingual_text(rec.get("summary")):
                err(errors, f"priority_tracks.{name}.summary must be bilingual in final mode")
            if not rec.get("evidence_files"):
                err(errors, f"priority_tracks.{name}.evidence_files required in final mode")
            campaigns = rec.get("campaigns")
            if not isinstance(campaigns, list) or not campaigns:
                err(errors, f"priority_tracks.{name}.campaigns required in final mode")
                campaigns = []
            campaign_params = set()
            for i, campaign in enumerate(campaigns):
                validate_campaign(campaign, f"priority_tracks.{name}.campaigns[{i}]", errors, final, params)
                if isinstance(campaign, dict) and campaign.get("status") == "CONFIRMED":
                    campaign_params.add(str(campaign.get("parameter_set", "")))
            missing_campaigns = params - campaign_params
            if missing_campaigns:
                err(errors, f"priority_tracks.{name}: missing confirmed campaigns for parameter sets {sorted(missing_campaigns)}")
    if final:
        if data.get("algorithm", {}).get("math_basis", "").lower() != "code-based":
            err(errors, "algorithm.math_basis must be Code-based for this skill in final mode")
        category = str(algo.get("category", "")).lower()
        needed = REQUIRED_TRACKS.get(category)
        if not needed:
            err(errors, "algorithm.category must be Signature, KEM, or KEX")
        else:
            for name in TRACKS:
                required_state = "COMPLETE" if name in needed else "NOT_APPLICABLE"
                if tracks.get(name, {}).get("state") != required_state:
                    err(errors, f"priority_tracks.{name}.state must be {required_state} for {category}")


def validate_criteria(data, errors, final):
    criteria_source = data.get("criteria_source")
    if not isinstance(criteria_source, dict) or criteria_source.get("sha256") != "ec250be61b5db6019d07a1c139a82ecaf59187c76d2d1a997cd39e6fd2cc0ed5":
        err(errors, "criteria_source must identify the reviewed PDF by SHA-256")
    criteria = data.get("criteria")
    if not isinstance(criteria, dict):
        err(errors, "criteria must be object")
        return
    for key in CRITERIA:
        rec = criteria.get(key)
        if not isinstance(rec, dict):
            err(errors, f"criteria.{key} must be object")
            continue
        status = rec.get("status")
        if status not in {"PENDING", "COMPLETE", "NOT_APPLICABLE"}:
            err(errors, f"criteria.{key}.status must be PENDING/COMPLETE/NOT_APPLICABLE")
        if final:
            if status == "PENDING":
                err(errors, f"criteria.{key} cannot be PENDING in final mode")
            if key in {"theoretical_security", "concrete_security"} and status != "COMPLETE":
                err(errors, f"criteria.{key} must be COMPLETE in final mode")
            if key == "forward_secrecy" and str(data.get("algorithm", {}).get("category", "")).lower() == "kex" and status != "COMPLETE":
                err(errors, "criteria.forward_secrecy must be assessed for KEX")
            if not bilingual_text(rec.get("conclusion")):
                err(errors, f"criteria.{key}.conclusion must be bilingual in final mode")
            if status == "COMPLETE" and (not rec.get("evidence_files") or not rec.get("source_anchors")):
                err(errors, f"criteria.{key} needs evidence_files and source_anchors in final mode")
            if status == "NOT_APPLICABLE" and not bilingual_text(rec.get("reason")):
                err(errors, f"criteria.{key}.reason must justify NOT_APPLICABLE")
    qb = data.get("query_bound")
    if not isinstance(qb, dict):
        err(errors, "query_bound must be object")
    elif final and (qb.get("maximum_queries") != "2^80" or not bilingual_text(qb.get("model_notes"))):
        err(errors, "query_bound must record the PDF's 2^80 ceiling and bilingual model notes")


def validate_code_profiles(data, errors, final):
    if not final:
        return
    algorithm = data.get("algorithm", {})
    expected = {str(x) for x in algorithm.get("parameter_sets", [])}
    code_profile = data.get("code_profile", {})
    profiles = code_profile.get("parameter_profiles", []) if isinstance(code_profile, dict) else []
    if not isinstance(profiles, list):
        err(errors, "code_profile.parameter_profiles must be a list")
        return
    names = set()
    for index, profile in enumerate(profiles):
        where = f"code_profile.parameter_profiles[{index}]"
        if not isinstance(profile, dict):
            err(errors, f"{where} must be an object")
            continue
        name = str(profile.get("name", ""))
        names.add(name)
        if not name or not profile.get("source_anchor"):
            err(errors, f"{where} needs name and source_anchor")
        for key in ("field", "n", "k"):
            if not profile.get(key):
                err(errors, f"{where}.{key} is required")
        if not any(profile.get(key) is not None for key in ("weight", "rank_weight", "error_model")):
            err(errors, f"{where} needs weight, rank_weight, or error_model")
        if not profile.get("attack_costs"):
            err(errors, f"{where}.attack_costs needs applicable attack-family results")
        strength = profile.get("security_strength", {})
        for model in ("classical", "quantum"):
            rec = strength.get(model, {}) if isinstance(strength, dict) else {}
            for key in ("claimed_bits", "reproduced_bits", "margin_bits"):
                value = rec.get(key)
                if not isinstance(value, (int, float)) or isinstance(value, bool):
                    err(errors, f"{where}.security_strength.{model}.{key} must be numeric")
            if all(isinstance(rec.get(key), (int, float)) for key in ("claimed_bits", "reproduced_bits", "margin_bits")):
                if abs(rec["reproduced_bits"] - rec["claimed_bits"] - rec["margin_bits"]) > 0.01:
                    err(errors, f"{where}.security_strength.{model}.margin_bits must equal reproduced minus claimed")
            if not rec.get("minimum_attack") or not rec.get("cost_model") or not rec.get("evidence_files"):
                err(errors, f"{where}.security_strength.{model} needs minimum_attack, cost_model and evidence_files")
    if names != expected:
        err(errors, f"code_profile.parameter_profiles names {sorted(names)} must match algorithm.parameter_sets {sorted(expected)}")


def validate_tool_execution(data, errors, final):
    tx = data.get("tool_execution")
    if not isinstance(tx, dict):
        err(errors, "tool_execution object is required")
        return
    if tx.get("policy") != "PREPARED_TOOLS_REQUIRED":
        err(errors, "tool_execution.policy must be PREPARED_TOOLS_REQUIRED")
    installation = tx.get("installation")
    if not isinstance(installation, dict):
        err(errors, "tool_execution.installation object is required")
        installation = {}
    if installation.get("status") not in TOOL_CAPABILITY_STATUSES:
        err(errors, "tool_execution.installation.status is invalid")
    if final:
        if installation.get("status") != "CONFIRMED":
            err(errors, "tool_execution.installation.status must be CONFIRMED in final mode; check the prepared tools with ensure_security_tools.py --no-install")
        if not installation.get("evidence_files"):
            err(errors, "tool_execution.installation.evidence_files required in final mode")

    algo = data.get("algorithm", {}) if isinstance(data.get("algorithm"), dict) else {}
    inferred_required = {
        "coding_estimation": True,
        "formal_computational": bool(algo.get("proof_claimed")),
        "static_analysis": bool(algo.get("has_implementation")),
        "sanitizers": bool(algo.get("has_implementation")),
        "dynamic_analysis": bool(algo.get("has_implementation")),
        "fuzzing": bool(algo.get("has_implementation")),
    }
    caps = tx.get("capabilities")
    if not isinstance(caps, dict):
        err(errors, "tool_execution.capabilities must be object")
        caps = {}
    for cap, allowed_tools in CAPABILITY_TOOL_RULES.items():
        rec = caps.get(cap)
        if not isinstance(rec, dict):
            err(errors, f"tool_execution.capabilities.{cap} is required")
            continue
        required = inferred_required[cap]
        if bool(rec.get("required")) != required:
            err(errors, f"tool_execution.capabilities.{cap}.required must be {required} based on algorithm metadata")
        status = rec.get("status")
        if status not in TOOL_CAPABILITY_STATUSES:
            err(errors, f"tool_execution.capabilities.{cap}.status is invalid")
        runs = rec.get("runs")
        if not isinstance(runs, list):
            err(errors, f"tool_execution.capabilities.{cap}.runs must be a list")
            runs = []
        valid_source_runs = 0
        for i, run in enumerate(runs):
            where = f"tool_execution.capabilities.{cap}.runs[{i}]"
            if not isinstance(run, dict):
                err(errors, f"{where}: run must be object")
                continue
            tid = str(run.get("tool_id", ""))
            if not tid:
                err(errors, f"{where}: tool_id is required")
            elif tid not in allowed_tools:
                err(errors, f"{where}: tool_id {tid!r} does not satisfy capability {cap}; allowed={sorted(allowed_tools)}")
            for key in ("version", "command", "working_directory", "exit_code", "ran", "scheme_specific", "source_derived_input", "evidence_files"):
                if key not in run:
                    err(errors, f"{where}: {key} is required")
            if final and not bilingual_text(run.get("result")):
                err(errors, f"{where}: result must contain non-empty zh and en values in final mode")
            if run.get("ran") is True and run.get("scheme_specific") is True and run.get("source_derived_input") is True and run.get("evidence_files"):
                valid_source_runs += 1
            cmd = str(run.get("command", "")).lower()
            if cap == "sanitizers" and valid_source_runs and "-fsanitize" not in cmd:
                err(errors, f"{where}: sanitizer capability requires an actual -fsanitize build/run command")
            if cap == "fuzzing" and tid == "clang" and run.get("ran") is True and "fuzzer" not in cmd:
                err(errors, f"{where}: clang satisfies fuzzing only when libFuzzer/-fsanitize=fuzzer is actually used")
        if final and required:
            if status != "CONFIRMED":
                err(errors, f"tool_execution.capabilities.{cap}.status must be CONFIRMED in final mode")
            if valid_source_runs < 1:
                err(errors, f"tool_execution.capabilities.{cap} requires at least one scheme-specific, source-derived executed run with evidence")
        if final and not required and status not in {"NOT_APPLICABLE", "CONFIRMED"}:
            err(errors, f"tool_execution.capabilities.{cap}.status should be NOT_APPLICABLE when the capability is not required")

    # Strong finding-level gates prevent a custom script from masquerading as an external tool.
    findings = data.get("findings", {}) if isinstance(data.get("findings"), dict) else {}
    if final:
        for i, f in enumerate(findings.get("design", []) or []):
            if isinstance(f, dict) and f.get("attack_objective") == "SECURITY_STRENGTH":
                tools = f.get("tools", []) or []
                if not any(isinstance(t, dict) and t.get("ran") is True and t.get("tool_id") in ("cryptographic-estimators", "SELF_AUTHORED_ESTIMATOR") for t in tools):
                    err(errors, f"findings.design[{i}]: SECURITY_STRENGTH finding must cite an executed coding estimator or a self-authored estimator (tool_id SELF_AUTHORED_ESTIMATOR, ran true)")
        if algo.get("proof_claimed"):
            for i, f in enumerate(findings.get("proof", []) or []):
                tools = f.get("tools", []) or []
                if not any(isinstance(t, dict) and t.get("ran") is True and t.get("tool_id") in {"easycrypt", "cryptoverif"} for t in tools):
                    err(errors, f"findings.proof[{i}]: proof finding requires an executed scheme-specific EasyCrypt or CryptoVerif check")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    path = Path(args.manifest)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"ERROR: cannot parse JSON: {e}", file=sys.stderr)
        return 1

    errors, warnings = [], []
    if data.get("schema_version") != 5:
        err(errors, "schema_version must be 5")
    if data.get("assessment_state") not in {"IN_PROGRESS", "FINAL"}:
        err(errors, "assessment_state must be IN_PROGRESS or FINAL")


    qg = data.get("quality_gates", {})
    if not isinstance(qg, dict):
        err(errors, "quality_gates must be object")
    elif args.final:
        if qg.get("stability_required") is not True:
            err(errors, "quality_gates.stability_required must be true in final mode")
        if qg.get("severe_high_cross_validation_required") is not True:
            err(errors, "quality_gates.severe_high_cross_validation_required must be true in final mode")
        if qg.get("evidence_hashing_required") is not True:
            err(errors, "quality_gates.evidence_hashing_required must be true in final mode")
        for gate in ("tool_execution_required", "prepared_tool_inventory_required", "external_coding_estimator_required", "scheme_specific_formal_verification_required", "code_assessment_tools_required"):
            if qg.get(gate) is not True:
                err(errors, f"quality_gates.{gate} must be true in final mode")
        mins = qg.get("minimum_runs", {})
        for mode, floor in MIN_STABILITY_RUNS.items():
            if not isinstance(mins.get(mode), int) or mins.get(mode) < floor:
                err(errors, f"quality_gates.minimum_runs.{mode} must be >= {floor}")

    algo = data.get("algorithm", {})
    if not isinstance(algo, dict):
        err(errors, "algorithm must be object")
        algo = {}
    if args.final:
        for k in ("id", "name", "category", "math_basis"):
            if not str(algo.get(k, "")).strip():
                err(errors, f"algorithm.{k} is required in final mode")
        if not algo.get("parameter_sets"):
            err(errors, "algorithm.parameter_sets must not be empty in final mode")
        if not data.get("sources"):
            err(errors, "sources must not be empty in final mode")
        lp = data.get("code_profile", {})
        if not isinstance(lp, dict) or not str(lp.get("construction_family", "")).strip():
            err(errors, "code_profile.construction_family is required in final mode")
        if not lp.get("parameter_profiles"):
            err(errors, "code_profile.parameter_profiles is required in final mode")

    validate_tool_execution(data, errors, args.final)
    validate_priority_tracks(data, errors, args.final)
    validate_criteria(data, errors, args.final)
    validate_code_profiles(data, errors, args.final)

    coverage = data.get("coverage", {})
    findings = data.get("findings", {})
    ratings = data.get("ratings", {})
    if not isinstance(findings, dict):
        err(errors, "findings must be object")
        findings = {}

    dimension_levels = []
    active_dimensions = 0
    for kind in ("design", "proof", "code"):
        cov = coverage.get(kind, {}) if isinstance(coverage, dict) else {}
        state = cov.get("state") if isinstance(cov, dict) else None
        if state not in COVERAGE:
            err(errors, f"coverage.{kind}.state must be one of {sorted(COVERAGE)}")
        arr = findings.get(kind, [])
        if not isinstance(arr, list):
            err(errors, f"findings.{kind} must be list")
            arr = []
        ids = set()
        for i, finding in enumerate(arr):
            validate_finding(kind, finding, i, errors, args.final)
            fid = finding.get("id") if isinstance(finding, dict) else None
            if fid in ids:
                err(errors, f"findings.{kind}: duplicate id {fid}")
            ids.add(fid)

        rating = ratings.get(kind, {}) if isinstance(ratings, dict) else {}
        level = rating.get("level") if isinstance(rating, dict) else None
        if level not in LEVELS:
            err(errors, f"ratings.{kind}.level must be Severe/High/Medium/Low/PENDING/NOT_APPLICABLE")
        if state == "NOT_APPLICABLE":
            allowed = (kind == "proof" and not algo.get("proof_claimed")) or (kind == "code" and not algo.get("has_implementation"))
            if not allowed or arr or level != "NOT_APPLICABLE":
                err(errors, f"coverage.{kind}=NOT_APPLICABLE requires no claim/code, no findings, and matching rating")
        elif state == "COMPLETE":
            active_dimensions += 1
            if level == "PENDING":
                err(errors, f"ratings.{kind}.level cannot be PENDING when coverage is COMPLETE")
            observed = max_severity(arr) or "Low"
            if level in LEVEL_INDEX and LEVEL_INDEX[level] < LEVEL_INDEX[observed]:
                err(errors, f"ratings.{kind}.level {level} is lower than strongest finding {observed}")
            if level in LEVEL_INDEX:
                dimension_levels.append(level)
        else:
            active_dimensions += 1
            if level != "PENDING":
                warnings.append(f"ratings.{kind}.level should be PENDING while coverage is {state}")
        if args.final and state not in {"COMPLETE", "NOT_APPLICABLE"}:
            err(errors, f"coverage.{kind}.state must be COMPLETE or justified NOT_APPLICABLE in final mode")

    overall = ratings.get("overall", {}) if isinstance(ratings, dict) else {}
    overall_level = overall.get("level") if isinstance(overall, dict) else None
    if overall_level not in LEVELS:
        err(errors, "ratings.overall.level must be Severe/High/Medium/Low/PENDING")
    if len(dimension_levels) == active_dimensions:
        strongest = max(dimension_levels, key=LEVEL_INDEX.get)
        if overall_level == "PENDING":
            err(errors, "ratings.overall.level cannot be PENDING when all dimensions are complete")
        elif overall_level in LEVEL_INDEX and LEVEL_INDEX[overall_level] < LEVEL_INDEX[strongest]:
            err(errors, f"overall level {overall_level} cannot be lower than strongest dimension {strongest}")
    elif overall_level != "PENDING":
        warnings.append("ratings.overall.level should be PENDING until all dimensions are complete")

    if args.final:
        validate_evidence_integrity(data, path, errors, args.final)
        if data.get("assessment_state") != "FINAL":
            err(errors, "assessment_state must be FINAL in final mode")
        conclusion = data.get("conclusion", {})
        if not isinstance(conclusion, dict) or not bilingual_text(conclusion.get("summary")):
            err(errors, "conclusion.summary must contain non-empty zh and en values in final mode")

    for w in warnings:
        print("WARNING: " + w, file=sys.stderr)
    if errors:
        for e in errors:
            print("ERROR: " + e, file=sys.stderr)
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
