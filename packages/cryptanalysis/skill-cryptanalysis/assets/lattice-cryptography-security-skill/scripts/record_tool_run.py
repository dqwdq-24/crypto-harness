#!/usr/bin/env python3
"""Record a scheme-specific external-tool execution in assessment_manifest.json.

This script does not run the tool. It records an execution that has already been
performed and for which evidence files exist. Final validation independently
checks the capability/tool pairing and requires source-derived, scheme-specific
runs for every required capability.
"""
import argparse
import json
from pathlib import Path
from tool_registry import TOOL_SPECS

CAPABILITIES = {
    "lattice_estimation",
    "lattice_reduction",
    "formal_computational",
    "static_analysis",
    "sanitizers",
    "dynamic_analysis",
    "fuzzing",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--capability", required=True, choices=sorted(CAPABILITIES))
    ap.add_argument("--tool-id", required=True, choices=sorted(TOOL_SPECS))
    ap.add_argument("--version", required=True)
    ap.add_argument("--command", required=True)
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--exit-code", type=int, required=True)
    ap.add_argument("--evidence", action="append", required=True)
    ap.add_argument("--result-zh", required=True)
    ap.add_argument("--result-en", required=True)
    ap.add_argument("--scheme-specific", action="store_true")
    ap.add_argument("--source-derived", action="store_true")
    ap.add_argument("--not-ran", action="store_true")
    args = ap.parse_args()

    spec = TOOL_SPECS[args.tool_id]
    if args.capability not in spec.get("capabilities", []):
        raise SystemExit(f"tool {args.tool_id} does not provide capability {args.capability}")

    path = Path(args.manifest).resolve()
    data = json.loads(path.read_text(encoding="utf-8"))
    tx = data.setdefault("tool_execution", {})
    caps = tx.setdefault("capabilities", {})
    cap = caps.setdefault(args.capability, {"required": True, "status": "NOT_RUN", "runs": []})
    runs = cap.setdefault("runs", [])
    run = {
        "tool_id": args.tool_id,
        "version": args.version,
        "command": args.command,
        "working_directory": args.workdir,
        "exit_code": args.exit_code,
        "ran": not args.not_ran,
        "scheme_specific": bool(args.scheme_specific),
        "source_derived_input": bool(args.source_derived),
        "result": {"zh": args.result_zh, "en": args.result_en},
        "evidence_files": list(args.evidence),
    }
    runs.append(run)
    if run["ran"] and run["scheme_specific"] and run["source_derived_input"] and run["evidence_files"]:
        cap["status"] = "CONFIRMED"
    elif cap.get("status") not in {"CONFIRMED", "BLOCKED"}:
        cap["status"] = "AVAILABLE"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"recorded {args.capability} via {args.tool_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
