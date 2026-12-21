#!/usr/bin/env python3
"""Write a hashed, reproducible source inventory under case evidence/."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as fp:
        for chunk in iter(lambda: fp.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source')
    ap.add_argument('--case-dir', required=True)
    args = ap.parse_args()
    case = Path(args.case_dir).resolve(strict=True)
    if not (case / 'assessment_manifest.json').is_file():
        ap.error('case directory must contain assessment_manifest.json')
    source = Path(args.source).resolve(strict=True)
    candidates = [source] if source.is_file() else sorted(source.rglob('*'))
    rows = []
    for path in candidates:
        if path.is_symlink():
            raise ValueError(f'source inventory refuses symlink: {path}')
        if path.is_file():
            rows.append({'path': str(path.relative_to(source)) if source.is_dir() else path.name,
                         'size_bytes': path.stat().st_size, 'sha256': sha(path)})
    target = case / 'evidence/design/source_inventory.json'
    if not target.parent.resolve().is_relative_to(case):
        raise ValueError('inventory destination escapes case through symlink')
    if target.exists() or target.is_symlink():
        raise ValueError('source inventory already exists; preserve original source snapshot')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({'source': str(source), 'files': rows}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(target)


if __name__ == '__main__':
    main()
