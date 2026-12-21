#!/usr/bin/env python3
"""Convert a legacy manifest into a schema-v3 review draft without upgrading claims."""

import argparse
import hashlib
import json
from pathlib import Path

from tool_registry import CANONICAL_TOOL_IDS


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tool_id(value):
    text = str(value or "").lower()
    for candidate in sorted(CANONICAL_TOOL_IDS, key=len, reverse=True):
        if candidate in text:
            return candidate
    if "python" in text:
        return "python"
    return None


def evidence_type(item):
    status = item.get("status")
    tool = str(item.get("tool") or "").lower()
    if status == "UNRUN":
        return "NOT_RUN"
    if "estimator" in tool or "sage" in tool:
        return "ESTIMATOR"
    if status == "FAILED":
        return "COUNTEREXAMPLE"
    if status in {"PAPER_GAP", "MODEL_MISMATCH"}:
        return "SOURCE_AUDIT"
    return "FORMAL_PROOF"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("legacy_manifest")
    parser.add_argument("output_manifest")
    args = parser.parse_args()
    source_path = Path(args.legacy_manifest).resolve()
    output_path = Path(args.output_manifest).resolve()
    root = source_path.parent
    old = json.loads(source_path.read_text(encoding="utf-8"))
    documents = []
    for index, value in enumerate(old.get("source_documents") or []):
        rel = value if isinstance(value, str) else value.get("path")
        target = root / rel
        documents.append({
            "id": "source-%d" % (index + 1), "path": rel,
            "sha256": digest(target) if target.is_file() else "0" * 64,
            "role": "legacy source; review required", "acquired_at": "1970-01-01",
            "origin": "migrated from schema %s" % old.get("schema_version", 1)
        })
    document_ids = [item["id"] for item in documents]
    obligations = []
    for old_item in old.get("obligations") or []:
        claim = old_item.get("claim") or "Legacy claim missing"
        status = old_item.get("status", "UNKNOWN")
        migrated = {
            "id": old_item.get("id"), "paper_claim": claim, "formal_target": claim,
            "finding": old_item.get("evidence") or old_item.get("notes") or "Migration review required.",
            "source": {"document_ids": document_ids, "locations": [str(old_item.get("source") or "legacy location missing")]},
            "criticality": "SUPPORTING", "tool_id": tool_id(old_item.get("tool")), "status": status,
            "assumptions": old_item.get("assumptions") or [], "formal_files": old_item.get("formal_files") or [],
            "logs": old_item.get("logs") or [], "evidence_type": evidence_type(old_item),
            "affected_layer": "PARAMETERS" if evidence_type(old_item) == "ESTIMATOR" else "PROOF",
            "issue_class": "OTHER", "issue_class_detail": "Migrated from legacy schema; classification requires review.",
            "exploitability": "NOT_APPLICABLE", "impact": old_item.get("notes") or "Impact requires review.",
            "repair": "Review claim polarity, classification, source mapping, run metadata, and hashes before final audit."
        }
        if status == "FAILED":
            migrated["counterexample_scope"] = {"refutes": "Review required", "source_mapping": "Review required", "blocks": "Review required", "does_not_establish": "Review required", "reachability": "UNKNOWN"}
        obligations.append(migrated)
    data = {
        "schema_version": 3, "analysis_state": "IN_PROGRESS", "case_name": old.get("case_name", "legacy-case"),
        "source_documents": documents,
        "reader_summary": {"overall_verdict": "UNKNOWN", "overall_assessment": "Migrated draft; no final verdict.", "paper_claim_support": "UNKNOWN", "algorithm_spec_verdict": "UNKNOWN", "construction_verdict": "UNKNOWN", "implementation_verdict": "NOT_ASSESSED", "blocking_obligations": [], "security_levels": []},
        "obligations": obligations
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(str(output_path))


if __name__ == "__main__":
    main()
