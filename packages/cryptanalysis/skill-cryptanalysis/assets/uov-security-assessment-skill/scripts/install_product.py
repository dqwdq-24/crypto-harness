#!/usr/bin/env python3
"""Install identical skill package project-locally for a native Agent Skills host."""
import argparse
import hashlib
from pathlib import Path
import shutil


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project-root', required=True)
    ap.add_argument('--product', required=True, choices=['agents', 'codex', 'opencode'])
    args = ap.parse_args()
    root = Path(args.project_root).resolve(strict=True)
    skill = Path(__file__).resolve().parent.parent
    base = {'agents': '.agents', 'codex': '.codex', 'opencode': '.opencode'}[args.product]
    target = root / base / 'skills' / skill.name
    if not target.parent.resolve().is_relative_to(root):
        ap.error('installation path escapes project through symlink')
    if target.exists() or target.is_symlink():
        ap.error(f'destination already exists; refusing to replace: {target}')
    if target.resolve().is_relative_to(skill):
        ap.error('cannot install inside source skill')
    def skip(folder, names):
        return [name for name in names if name == '__pycache__' or name.endswith('.pyc')]
    shutil.copytree(skill, target, symlinks=False, ignore=skip)
    if not (target / 'SKILL.md').is_file():
        raise RuntimeError('installation incomplete: SKILL.md missing')
    digest = hashlib.sha256((target / 'SKILL.md').read_bytes()).hexdigest()
    print(f'{target}\nSKILL.md sha256={digest}')


if __name__ == '__main__':
    main()
