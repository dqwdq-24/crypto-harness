#!/usr/bin/env python3
"""Audit case provenance, evidence, and cross-field security-claim semantics."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

from tool_registry import CANONICAL_TOOL_IDS

STATUSES = {"VERIFIED", "VERIFIED_CONDITIONAL", "FAILED", "UNKNOWN", "UNRUN", "PAPER_GAP", "MODEL_MISMATCH"}
RUN_STATUSES = {"VERIFIED", "VERIFIED_CONDITIONAL", "FAILED", "UNKNOWN"}
BLOCKING_STATUSES = {"FAILED", "UNKNOWN", "UNRUN", "PAPER_GAP", "MODEL_MISMATCH"}
AFFECTED_LAYERS = {"PROOF", "ALGORITHM_SPEC", "CONSTRUCTION", "IMPLEMENTATION", "PARAMETERS", "EXTERNAL_THEOREM"}
EXPLOITABILITY = {"NOT_APPLICABLE", "NOT_ESTABLISHED", "PLAUSIBLE", "DEMONSTRATED"}
EVIDENCE_TYPES = {"FORMAL_PROOF", "COUNTEREXAMPLE", "SYMBOLIC_TRACE", "EXACT_COMPUTATION", "EXECUTABLE_TEST", "ESTIMATOR", "SOURCE_AUDIT", "MANUAL_ANALYSIS", "NOT_RUN"}
ISSUE_CLASSES = {"NONE", "INVALID_REDUCTION", "COUNTEREXAMPLE", "MISSING_TERMINAL_TERM", "DOMAIN_MISMATCH", "PARTIAL_FUNCTION", "SOURCE_CONFLICT", "MODEL_MISMATCH", "UNMET_THEOREM_PRECONDITION", "ESTIMATOR_ONLY", "IMPLEMENTATION_BUG", "MISSING_ASSUMPTION", "MISSING_LEMMA", "UNSUPPORTED_THEORY", "TIMEOUT", "RESOURCE_FAILURE", "SOURCE_AMBIGUITY", "OTHER"}
CRITICALITIES = {"CRITICAL", "SUPPORTING", "INFORMATIONAL"}
VERDICTS = {"SUPPORTED", "PARTIALLY_SUPPORTED", "UNSUPPORTED", "UNKNOWN"}
ALGORITHM_VERDICTS = {"NO_DEFECT_ESTABLISHED", "DEFECT_ESTABLISHED", "UNKNOWN"}
CONSTRUCTION_VERDICTS = {"NO_BREAK_ESTABLISHED", "BREAK_ESTABLISHED", "UNKNOWN"}
IMPLEMENTATION_VERDICTS = {"NOT_ASSESSED", "NO_EXPLOIT_ESTABLISHED", "EXPLOIT_DEMONSTRATED", "UNKNOWN"}
REACHABILITY = {"REAL_EXECUTION", "MODEL_ONLY", "UNKNOWN"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:T[^\s]+)?$")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest")
    parser.add_argument("--mode", choices=["auto", "migration", "final"], default="auto")
    parser.add_argument("--strict-readable", action="store_true", help="deprecated alias for --mode final")
    return parser.parse_args()


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_file(root, rel, errors, where):
    if not isinstance(rel, str) or not rel:
        errors.append(where + " must be a non-empty relative path")
        return None
    candidate = Path(rel)
    if candidate.is_absolute() or ".." in candidate.parts:
        errors.append(where + " escapes the case root: " + rel)
        return None
    target = (root / candidate).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        errors.append(where + " resolves outside the case root: " + rel)
        return None
    if not target.is_file():
        errors.append(where + " file missing: " + rel)
        return None
    return target


def validate_hash(value, errors, where):
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value.lower()):
        errors.append(where + " must be a lowercase SHA-256 hex digest")


def validate_legacy(data, root, errors, warnings):
    warnings.append("legacy schema: migration audit only; final publication requires schema_version 3")
    obligations = data.get("obligations")
    if not isinstance(obligations, list):
        errors.append("obligations must be a list")
        return
    seen = set()
    for index, item in enumerate(obligations):
        where = "obligations[%d]" % index
        if not isinstance(item, dict):
            errors.append(where + " must be an object")
            continue
        oid = item.get("id")
        if not oid or oid in seen:
            errors.append(where + " missing or duplicate id")
        seen.add(oid)
        if item.get("status") not in STATUSES:
            errors.append(where + " invalid status")
        if not item.get("claim") or not item.get("source"):
            errors.append(where + " requires claim and source")
        for field in ("formal_files", "logs"):
            for offset, rel in enumerate(item.get(field) or []):
                safe_file(root, rel, errors, "%s.%s[%d]" % (where, field, offset))


def validate_sources(data, root, errors):
    documents = data.get("source_documents")
    if not isinstance(documents, list) or not documents:
        errors.append("source_documents must be a non-empty list in final mode")
        return set()
    ids = set()
    for index, doc in enumerate(documents):
        where = "source_documents[%d]" % index
        if not isinstance(doc, dict):
            errors.append(where + " must be an object")
            continue
        doc_id = doc.get("id")
        if not doc_id or doc_id in ids:
            errors.append(where + " missing or duplicate id")
        else:
            ids.add(doc_id)
        target = safe_file(root, doc.get("path"), errors, where + ".path")
        validate_hash(doc.get("sha256"), errors, where + ".sha256")
        if target and isinstance(doc.get("sha256"), str) and SHA256_RE.fullmatch(doc["sha256"].lower()):
            if sha256(target) != doc["sha256"].lower():
                errors.append(where + " SHA-256 mismatch")
        if not doc.get("role"):
            errors.append(where + " missing role")
        if not isinstance(doc.get("acquired_at"), str) or not DATE_RE.match(doc["acquired_at"]):
            errors.append(where + " acquired_at must use ISO date/time format")
    return ids


def validate_path_list(item, field, root, errors, where):
    values = item.get(field)
    if not isinstance(values, list):
        errors.append(where + "." + field + " must be a list")
        return []
    for index, rel in enumerate(values):
        safe_file(root, rel, errors, "%s.%s[%d]" % (where, field, index))
    return values


def validate_hash_map(mapping, paths, root, errors, where):
    if not isinstance(mapping, dict):
        errors.append(where + " must be an object keyed by artifact path")
        return
    if set(mapping) != set(paths):
        errors.append(where + " keys must exactly match declared artifact paths")
    for rel, expected in mapping.items():
        validate_hash(expected, errors, where + "." + rel)
        target = safe_file(root, rel, errors, where + "." + rel + ".path")
        if target and isinstance(expected, str) and SHA256_RE.fullmatch(expected.lower()) and sha256(target) != expected.lower():
            errors.append(where + " hash mismatch for " + rel)


def validate_run(item, formal_files, logs, root, errors, where):
    run = item.get("run")
    if not isinstance(run, dict):
        errors.append(where + " requires run metadata")
        return
    argv = run.get("argv")
    if not isinstance(argv, list) or not argv or not all(isinstance(arg, str) and arg for arg in argv):
        errors.append(where + ".run.argv must be a non-empty string list")
    cwd = run.get("cwd")
    if cwd not in (".", ""):
        path = Path(cwd) if isinstance(cwd, str) else Path("/")
        if path.is_absolute() or ".." in path.parts:
            errors.append(where + ".run.cwd must stay inside the case root")
    if not isinstance(run.get("exit_code"), int):
        errors.append(where + ".run.exit_code must be an integer")
    if not isinstance(run.get("elapsed_seconds"), (int, float)) or run.get("elapsed_seconds", -1) < 0:
        errors.append(where + ".run.elapsed_seconds must be non-negative")
    if not isinstance(run.get("started_at"), str) or not DATE_RE.match(run["started_at"]):
        errors.append(where + ".run.started_at must use ISO date/time format")
    for field in ("tool_version", "environment_id", "result_summary"):
        if not run.get(field):
            errors.append(where + ".run missing " + field)
    if not isinstance(run.get("remaining_obligations"), list):
        errors.append(where + ".run.remaining_obligations must be a list")
    validate_hash_map(run.get("input_sha256"), formal_files, root, errors, where + ".run.input_sha256")
    validate_hash_map(run.get("log_sha256"), logs, root, errors, where + ".run.log_sha256")


def validate_cross_fields(item, errors, where):
    status = item.get("status")
    evidence_type = item.get("evidence_type")
    layer = item.get("affected_layer")
    exploitability = item.get("exploitability")
    issue_class = item.get("issue_class")
    if status == "UNRUN" and evidence_type != "NOT_RUN":
        errors.append(where + " UNRUN requires evidence_type NOT_RUN")
    if status != "UNRUN" and evidence_type == "NOT_RUN":
        errors.append(where + " NOT_RUN evidence is only valid with UNRUN")
    if status == "FAILED" and evidence_type not in {"COUNTEREXAMPLE", "SYMBOLIC_TRACE", "EXACT_COMPUTATION", "EXECUTABLE_TEST"}:
        errors.append(where + " FAILED requires refuting evidence")
    if status in {"PAPER_GAP", "MODEL_MISMATCH"} and evidence_type not in {"SOURCE_AUDIT", "MANUAL_ANALYSIS"}:
        errors.append(where + " gap/mismatch status requires source or manual audit evidence")
    if evidence_type == "ESTIMATOR" and layer != "PARAMETERS":
        errors.append(where + " ESTIMATOR evidence requires PARAMETERS layer")
    if exploitability == "DEMONSTRATED":
        if layer not in {"CONSTRUCTION", "IMPLEMENTATION"}:
            errors.append(where + " DEMONSTRATED requires CONSTRUCTION or IMPLEMENTATION layer")
        if evidence_type not in {"FORMAL_PROOF", "COUNTEREXAMPLE", "SYMBOLIC_TRACE", "EXACT_COMPUTATION", "EXECUTABLE_TEST"}:
            errors.append(where + " DEMONSTRATED lacks exploit-capable evidence")
    if issue_class == "NONE" and status in BLOCKING_STATUSES:
        errors.append(where + " blocking status cannot use issue_class NONE")
    if issue_class == "OTHER" and not item.get("issue_class_detail"):
        errors.append(where + " OTHER issue_class requires issue_class_detail")


def validate_counterexample(item, errors, where):
    if item.get("status") != "FAILED":
        return
    scope = item.get("counterexample_scope")
    if not isinstance(scope, dict):
        errors.append(where + " FAILED requires counterexample_scope")
        return
    for field in ("refutes", "source_mapping", "blocks", "does_not_establish"):
        if not scope.get(field):
            errors.append(where + ".counterexample_scope missing " + field)
    if scope.get("reachability") not in REACHABILITY:
        errors.append(where + ".counterexample_scope invalid reachability")


def validate_v3(data, root, errors):
    if data.get("analysis_state") != "FINAL":
        errors.append("analysis_state must be FINAL for publication audit")
    if not data.get("case_name"):
        errors.append("case_name is required")
    document_ids = validate_sources(data, root, errors)
    obligations = data.get("obligations")
    if not isinstance(obligations, list) or not obligations:
        errors.append("obligations must be a non-empty list in final mode")
        return
    seen = set()
    critical_blockers = set()
    for index, item in enumerate(obligations):
        where = "obligations[%d]" % index
        if not isinstance(item, dict):
            errors.append(where + " must be an object")
            continue
        oid = item.get("id")
        if not oid or oid in seen:
            errors.append(where + " missing or duplicate id")
        else:
            seen.add(oid)
        for field in ("paper_claim", "formal_target", "finding", "impact", "repair"):
            if not item.get(field):
                errors.append(where + " missing " + field)
        status = item.get("status")
        if status not in STATUSES:
            errors.append(where + " invalid status")
        criticality = item.get("criticality")
        if criticality not in CRITICALITIES:
            errors.append(where + " invalid criticality")
        elif criticality == "CRITICAL" and status in BLOCKING_STATUSES:
            critical_blockers.add(oid)
        if item.get("affected_layer") not in AFFECTED_LAYERS:
            errors.append(where + " invalid affected_layer")
        if item.get("exploitability") not in EXPLOITABILITY:
            errors.append(where + " invalid exploitability")
        if item.get("evidence_type") not in EVIDENCE_TYPES:
            errors.append(where + " invalid evidence_type")
        if item.get("issue_class") not in ISSUE_CLASSES:
            errors.append(where + " invalid issue_class")
        tool_id = item.get("tool_id")
        if status in RUN_STATUSES and tool_id not in CANONICAL_TOOL_IDS:
            errors.append(where + " requires a canonical tool_id")
        source = item.get("source")
        if not isinstance(source, dict):
            errors.append(where + " source must be an object")
        else:
            refs = source.get("document_ids")
            if not isinstance(refs, list) or not refs or any(ref not in document_ids for ref in refs):
                errors.append(where + " source.document_ids must reference declared documents")
            if not isinstance(source.get("locations"), list) or not source.get("locations"):
                errors.append(where + " source.locations must be non-empty")
        formal_files = validate_path_list(item, "formal_files", root, errors, where)
        logs = validate_path_list(item, "logs", root, errors, where)
        if status in RUN_STATUSES:
            if not formal_files or not logs:
                errors.append(where + " executed status requires formal_files and logs")
            validate_run(item, formal_files, logs, root, errors, where)
        validate_cross_fields(item, errors, where)
        validate_counterexample(item, errors, where)
    summary = data.get("reader_summary")
    if not isinstance(summary, dict):
        errors.append("reader_summary must be an object")
        return
    if summary.get("overall_verdict") not in VERDICTS or summary.get("paper_claim_support") not in VERDICTS:
        errors.append("reader_summary verdict fields are invalid")
    if summary.get("algorithm_spec_verdict") not in ALGORITHM_VERDICTS:
        errors.append("reader_summary.algorithm_spec_verdict is invalid")
    if summary.get("construction_verdict") not in CONSTRUCTION_VERDICTS:
        errors.append("reader_summary.construction_verdict is invalid")
    if summary.get("implementation_verdict") not in IMPLEMENTATION_VERDICTS:
        errors.append("reader_summary.implementation_verdict is invalid")
    if not summary.get("overall_assessment"):
        errors.append("reader_summary.overall_assessment is required")
    blockers = summary.get("blocking_obligations")
    if not isinstance(blockers, list) or set(blockers) != critical_blockers:
        errors.append("reader_summary.blocking_obligations must exactly match critical failed/gap/mismatch obligations")
    if critical_blockers and summary.get("overall_verdict") == "SUPPORTED":
        errors.append("overall verdict cannot be SUPPORTED while critical blockers exist")
    if not isinstance(summary.get("security_levels"), list):
        errors.append("reader_summary.security_levels must be a list")


def main():
    args = parse_args()
    path = Path(args.manifest).resolve()
    if not path.is_file():
        print("ERROR: manifest not found: " + str(path), file=sys.stderr)
        return 1
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print("ERROR: invalid JSON: " + str(exc), file=sys.stderr)
        return 1
    schema_version = data.get("schema_version", 1)
    mode = "final" if args.strict_readable else args.mode
    if mode == "auto":
        mode = "final" if schema_version >= 3 else "migration"
    errors = []
    warnings = []
    if mode == "final":
        if schema_version != 3:
            errors.append("final mode requires schema_version 3")
        else:
            validate_v3(data, path.parent, errors)
    else:
        validate_legacy(data, path.parent, errors, warnings)
    for warning in warnings:
        print("WARN: " + warning)
    if errors:
        for error in errors:
            print("ERROR: " + error, file=sys.stderr)
        return 1
    print("OK: %s audit passed for %d obligations" % (mode, len(data.get("obligations") or [])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
