#!/usr/bin/env python3
import argparse
import json
import re
from pathlib import Path, PurePosixPath


def safe_rel_path(value: str) -> PurePosixPath:
    p = PurePosixPath(value)
    if not value or p.is_absolute() or ".." in p.parts:
        raise ValueError(f"unsafe reproduction file path: {value!r}")
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("manifest")
    ap.add_argument("--case-dir", required=True)
    args = ap.parse_args()

    manifest_path = Path(args.manifest).resolve()
    case = Path(args.case_dir).resolve()
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    written = []

    for kind in ("design", "proof", "code"):
        for finding in data.get("findings", {}).get(kind, []):
            fid = str(finding.get("id", ""))
            if not re.fullmatch(r"(?:DESIGN|PROOF|CODE)-\d{3,}", fid):
                raise SystemExit(f"invalid finding id for materialization: {fid!r}")
            repro = finding.get("reproduction") or {}
            files = repro.get("files") or []
            if not files:
                continue
            root = case / "repro" / fid
            root.mkdir(parents=True, exist_ok=True)
            for item in files:
                rel = safe_rel_path(str(item.get("path", "")))
                content = item.get("content")
                if not isinstance(content, str):
                    raise SystemExit(f"{fid}: reproduction content for {rel} must be string")
                target = root.joinpath(*rel.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
                written.append(str(target))
    print("\n".join(written))


if __name__ == "__main__":
    main()
