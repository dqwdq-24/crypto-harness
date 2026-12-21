#!/usr/bin/env python3
"""Index immutable case evidence by SHA-256; refuse symlink traversal."""
import argparse
import hashlib
import json
from pathlib import Path


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('case_dir')
    args = ap.parse_args()
    root = Path(args.case_dir).resolve(strict=True)
    hashes = {}
    for folder in ('logs', 'evidence', 'formal', 'repro', 'tools'):
        base = root / folder
        if base.is_symlink() or not base.resolve().is_relative_to(root):
            raise ValueError(f'evidence folder escapes case: {base}')
        if not base.exists():
            continue
        for path in sorted(base.rglob('*')):
            if path.is_symlink():
                raise ValueError(f'evidence symlink forbidden: {path}')
            if path.is_file():
                hashes[path.relative_to(root).as_posix()] = sha256(path)
    target = root / 'evidence_hashes.json'
    if target.is_symlink():
        raise ValueError('hash manifest symlink forbidden')
    target.write_text(json.dumps(hashes, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(target)


if __name__ == '__main__':
    main()
