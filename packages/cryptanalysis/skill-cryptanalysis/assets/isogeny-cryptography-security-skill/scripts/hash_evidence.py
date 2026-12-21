#!/usr/bin/env python3
"""Pin case-local evidence bytes to SHA-256; do not overwrite individual logs."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('case', type=Path)
    a = p.parse_args()
    case = a.case.resolve(strict=True)
    hashes = {}
    for area in ('evidence', 'formal', 'logs', 'repro'):
        for path in sorted((case / area).rglob('*')):
            if path.is_symlink():
                p.error(f'cannot hash symlink: {path}')
            if path.is_file():
                hashes[path.relative_to(case).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    output = case / 'evidence_hashes.json'
    output.write_text(json.dumps(hashes, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(output)


if __name__ == '__main__':
    main()
