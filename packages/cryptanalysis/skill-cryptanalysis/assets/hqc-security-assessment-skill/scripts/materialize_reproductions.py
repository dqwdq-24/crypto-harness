#!/usr/bin/env python3
"""Materialize manifest-embedded reproductions without unsafe writes."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re


def safe(root, name):
    if not isinstance(name, str) or not name or '\\' in name:
        raise ValueError(f'unsafe path: {name!r}')
    p = PurePosixPath(name)
    if p.is_absolute() or any(part in ('..', '.') for part in p.parts) or not p.parts:
        raise ValueError(f'unsafe path: {name!r}')
    target = root.joinpath(*p.parts)
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError(f'escaping symlink path: {name!r}')
    return target


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('manifest')
    args = ap.parse_args()
    manifest = Path(args.manifest).resolve(strict=True)
    case = manifest.parent
    data = json.loads(manifest.read_text(encoding='utf-8'))
    seen = set()
    for item in data.get('findings', []):
        fid = item.get('id', '')
        if not isinstance(fid, str) or not re.fullmatch(r'(DESIGN|PROOF|CODE)-[0-9]{3,}', fid) or fid in seen:
            raise ValueError(f'invalid or duplicate finding id: {fid!r}')
        seen.add(fid)
        root = safe(case / 'repro', fid)
        files = item.get('reproduction', {}).get('files', [])
        for source in files:
            target = safe(root, source.get('path'))
            content = source.get('content')
            if not isinstance(content, str) or not content.strip():
                raise ValueError(f'missing source content: {target}')
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.is_symlink():
                raise ValueError(f'symlink reproduction target: {target}')
            target.write_text(content, encoding='utf-8')
            print(target)


if __name__ == '__main__':
    main()
