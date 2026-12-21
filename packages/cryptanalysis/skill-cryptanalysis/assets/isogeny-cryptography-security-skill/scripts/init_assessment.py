#!/usr/bin/env python3
"""Initialize a source-bound, project-local isogeny assessment (not a completed audit)."""
import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re

FAMILIES = ('SIDH-SIKE', 'CSIDH', 'SQIsign', 'OTHER')
CATEGORIES = ('KEM', 'PKE', 'SIGNATURE')
TRACKS = {'KEM': ('KEY_RECOVERY', 'CIPHERTEXT_ATTACK', 'SECURITY_STRENGTH'),
          'PKE': ('KEY_RECOVERY', 'CIPHERTEXT_ATTACK', 'SECURITY_STRENGTH'),
          'SIGNATURE': ('KEY_FORGERY', 'SIGNATURE_FORGERY', 'SECURITY_STRENGTH')}


def source_hash(path):
    """Hash file bytes or a sorted directory tree, rejecting symlinks."""
    if path.is_symlink():
        raise ValueError(f'source is a symlink: {path}')
    h = hashlib.sha256()
    if path.is_file():
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                h.update(block)
    elif path.is_dir():
        for item in sorted(path.rglob('*')):
            if item.is_symlink():
                raise ValueError(f'source contains a symlink: {item}')
            if item.is_file():
                h.update(item.relative_to(path).as_posix().encode() + b'\0')
                h.update(bytes.fromhex(source_hash(item)))
    else:
        raise ValueError('source must be a regular file or directory')
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', required=True)
    p.add_argument('--name', required=True, help='Name from target specification, not an attacker-controlled path')
    p.add_argument('--family', required=True, choices=FAMILIES)
    p.add_argument('--category', required=True, choices=CATEGORIES)
    p.add_argument('--project-root', default=os.environ.get('ISOGENY_PROJECT_ROOT', '.'))
    p.add_argument('--case-dir')
    a = p.parse_args()
    if a.family == 'SQIsign' and a.category != 'SIGNATURE':
        p.error('SQIsign requires SIGNATURE; use OTHER for a different construction')
    if a.family == 'SIDH-SIKE' and a.category == 'SIGNATURE':
        p.error('SIDH-SIKE signature is unsupported; use OTHER with a sourced profile')
    root = Path(a.project_root).resolve(strict=True)
    raw = Path(a.source)
    if raw.is_symlink():
        p.error('source symlinks are unsupported')
    source = raw.resolve(strict=True)
    try:
        digest = source_hash(source)
    except ValueError as exc:
        p.error(str(exc))
    slug = re.sub(r'[^\w.-]+', '-', a.name, flags=re.UNICODE).strip('.-')[:64]
    if not slug or slug in ('.', '..'):
        p.error('algorithm name cannot yield an empty safe case identifier')
    case = (root / (a.case_dir or f'.isogeny/cases/{slug}')).resolve()
    if not case.is_relative_to(root):
        p.error('case directory must remain inside project root')
    if case.exists():
        p.error(f'case already exists: {case}; preserve earlier evidence')
    case.mkdir(parents=True)
    for sub in ('evidence/design', 'evidence/proof', 'evidence/code', 'evidence/tooling',
                'evidence/stability', 'repro', 'formal', 'logs'):
        (case / sub).mkdir(parents=True)
    manifest = {
        'schema_version': 1, 'assessment_state': 'IN_PROGRESS',
        'assessment_date': date.today().isoformat(),
        'algorithm': {'name': a.name, 'family': a.family, 'category': a.category,
                      'math_basis': 'Isogeny-based', 'version': '', 'source_anchors': [],
                      'security_notions': []},
        'sources': [{'path': str(source), 'sha256': digest}], 'parameter_sets': [],
        'scope': {'design': True, 'proof': False, 'code': False},
        'proof': {'claimed': False}, 'code': {'supplied': False},
        'coverage': {key: 'NOT_STARTED' for key in ('design', 'proof', 'code')},
        'priority_tracks': {track: [] for track in TRACKS[a.category]},
        'campaigns': [], 'tool_execution': [], 'findings': [],
        'ratings': {'design': 'PENDING', 'proof': 'NOT_APPLICABLE',
                    'code': 'NOT_APPLICABLE', 'overall': 'PENDING'},
        'review': {'source_faithfulness_signed_off': False},
        'conclusion': {'zh': '', 'en': ''},
    }
    (case / 'assessment_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for filename in ('source_map.md', 'isogeny_decomposition.md', 'attack_surface.md',
                     'algorithm_spec.md', 'security_model.md', 'reduction_graph.md', 'formalization_plan.md'):
        (case / filename).write_text('# ' + filename.removesuffix('.md') + '\n\n待评估 / Pending.\n', encoding='utf-8')
    print(case)


if __name__ == '__main__':
    main()
