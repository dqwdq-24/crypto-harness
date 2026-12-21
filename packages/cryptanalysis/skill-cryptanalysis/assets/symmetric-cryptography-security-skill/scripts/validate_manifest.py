#!/usr/bin/env python3
"""Validate the minimum evidence contract before a report is delivered."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED_FINDING = (
    "id", "title", "severity", "status", "attack_route",
    "mathematical_description", "reproduction", "remediation",
)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--case-dir", required=True, type=Path)
    args = p.parse_args()
    case = args.case_dir.resolve()
    manifest_path = case / "assessment_manifest.json"
    if not manifest_path.is_file():
        print(f"ERROR: missing {manifest_path}")
        return 2
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: invalid manifest: {exc}")
        return 2
    errors: list[str] = []
    for key in ("schema_version", "case_id", "scope", "environment", "coverage", "findings", "overall_status"):
        if key not in manifest:
            errors.append(f"missing top-level field: {key}")
    for index, finding in enumerate(manifest.get("findings", [])):
        prefix = f"finding[{index}]"
        for key in REQUIRED_FINDING:
            if not finding.get(key):
                errors.append(f"{prefix}: missing {key}")
        severity = finding.get("severity")
        if severity not in {"Severe", "High", "Medium", "Low"}:
            errors.append(f"{prefix}: invalid severity {severity!r}")
        repro = finding.get("reproduction") or {}
        for key in ("files", "entry_command", "expected_result", "actual_result", "runs"):
            if not repro.get(key):
                errors.append(f"{prefix}: reproduction missing {key}")
        stability = repro.get("stability") or {}
        if not isinstance(stability, dict):
            errors.append(f"{prefix}: reproduction stability must be an object")
            stability = {}
        loop = stability.get("loop") or {}
        if not isinstance(loop, dict):
            errors.append(f"{prefix}: reproduction stability.loop must be an object")
            loop = {}
        for key in ("invariant", "controlled_variables", "stop_condition", "max_iterations", "iterations"):
            if not loop.get(key):
                errors.append(f"{prefix}: stability.loop missing {key}")
        max_iterations = loop.get("max_iterations")
        if not isinstance(max_iterations, int) or max_iterations < 1:
            errors.append(f"{prefix}: stability.loop.max_iterations must be a positive integer")
        iterations = loop.get("iterations")
        if not isinstance(iterations, list) or not iterations:
            errors.append(f"{prefix}: stability.loop.iterations must be a non-empty list")
        else:
            for run_index, iteration in enumerate(iterations):
                if not isinstance(iteration, dict):
                    errors.append(f"{prefix}: stability.loop.iterations[{run_index}] must be an object")
                    continue
                for key in ("iteration", "hypothesis", "observation", "decision"):
                    if not iteration.get(key):
                        errors.append(f"{prefix}: stability.loop.iterations[{run_index}] missing {key}")
                if not iteration.get("command"):
                    errors.append(f"{prefix}: stability.loop.iterations[{run_index}] missing command")
        if not finding.get("evidence"):
            errors.append(f"{prefix}: missing evidence paths")
    if errors:
        print("MANIFEST INVALID")
        print("\n".join(f"- {item}" for item in errors))
        return 1
    print(f"MANIFEST VALID: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
