#!/usr/bin/env python3
"""Create a tamper-evident case skeleton for a symmetric-crypto assessment."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    source = args.input.resolve()
    case = args.output.resolve()
    if not source.exists():
        p.error(f"input does not exist: {source}")
    if case.exists() and any(case.iterdir()):
        p.error(f"output must be new or empty: {case}")
    case.mkdir(parents=True, exist_ok=True)
    for name in ("evidence", "findings", "logs", "reproductions"):
        (case / name).mkdir()
    source_record = {
        "path": str(source),
        "sha256": sha256(source) if source.is_file() else None,
        "kind": "file" if source.is_file() else "directory",
    }
    if source.is_dir():
        files = []
        for item in sorted(x for x in source.rglob("*") if x.is_file()):
            files.append({"path": str(item.relative_to(source)), "sha256": sha256(item)})
        source_record["files"] = files
    manifest = {
        "schema_version": 1,
        "case_id": case.name,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "subject": {},
        "scope": {"sources": [source_record], "threat_model": {}, "out_of_scope": []},
        "environment": {
            "host_platform": platform.platform(),
            "python": platform.python_version(),
            "docker_check": "PENDING",
            "tools": [],
            "commands": [],
        },
        "coverage": [],
        "findings": [],
        "limitations": [],
        "overall_status": "PENDING",
    }
    (case / "assessment_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (case / "source_map.md").write_text("# Source map\n\nRecord the construction, source locations, parameters, and build inputs here.\n", encoding="utf-8")
    (case / "construction_map.md").write_text("# Construction map\n\nRecord equations, domains, nonce rules, limits, and security claims here.\n", encoding="utf-8")
    print(case)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
