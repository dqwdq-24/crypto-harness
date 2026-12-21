#!/usr/bin/env python3
"""Snapshot SHA-256 for regular case-local evidence; no symlink traversal."""
import argparse
import os
from pathlib import Path
from _common import digest, write_json


def collect(case: Path) -> dict[str, str]:
    result = {}
    for folder in ("evidence", "repro", "formal", "logs"):
        base = case / folder
        if base.is_symlink():
            raise ValueError(f"symlink evidence root: {base}")
        if not base.exists():
            continue
        if not base.is_dir():
            raise ValueError(f"evidence root is not a directory: {base}")
        for root, dirs, files in os.walk(base, followlinks=False):
            if any((Path(root) / d).is_symlink() for d in dirs):
                raise ValueError(f"symlink directory in evidence: {root}")
            dirs[:] = sorted(dirs)
            for name in sorted(files):
                path = Path(root) / name
                if path.is_symlink() or not path.is_file():
                    raise ValueError(f"unsafe evidence file: {path}")
                result[path.relative_to(case).as_posix()] = digest(path)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case", type=Path)
    args = ap.parse_args()
    case = args.case.resolve(strict=True)
    if not (case / "assessment_manifest.json").is_file():
        ap.error("case has no assessment_manifest.json")
    try:
        entries = collect(case)
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    write_json(case / "evidence_hashes.json", {"algorithm": "SHA-256", "files": entries})
    print(f"Hashed {len(entries)} case evidence files")


if __name__ == "__main__":
    main()
