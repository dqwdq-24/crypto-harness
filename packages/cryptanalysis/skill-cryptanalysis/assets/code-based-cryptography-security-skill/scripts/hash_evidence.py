#!/usr/bin/env python3
import argparse
import hashlib
import json
from pathlib import Path

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case_dir")
    ap.add_argument("--output")
    args = ap.parse_args()
    root = Path(args.case_dir).resolve()
    records = {}
    for sub in ["logs", "evidence", "formal"]:
        base = root / sub
        if base.exists():
            for p in sorted(x for x in base.rglob("*") if x.is_file()):
                records[p.relative_to(root).as_posix()] = sha256(p)
    text = json.dumps(records, indent=2, ensure_ascii=False) + "\n"
    out = Path(args.output) if args.output else root / "evidence_hashes.json"
    out.write_text(text, encoding="utf-8")
    print(out)

if __name__ == "__main__":
    main()
