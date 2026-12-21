#!/usr/bin/env python3
"""Initialize a project-local hash-based signature assessment; preserve existing cases."""
import argparse
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re


def digest(path):
    h = hashlib.sha256()
    if path.is_file():
        with path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1048576), b''):
                h.update(chunk)
    elif path.is_dir():
        for item in sorted(path.rglob('*')):
            if item.is_symlink():
                raise ValueError(f'source contains symlink: {item}')
            if item.is_file():
                h.update(item.relative_to(path).as_posix().encode() + b'\0')
                h.update(bytes.fromhex(digest(item)))
    else:
        raise FileNotFoundError(path)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', required=True, help='Specification or package to assess')
    ap.add_argument('--project-root', default=os.environ.get('HASH_PQ_PROJECT_ROOT', '.'))
    ap.add_argument('--case-dir', help='Explicit project-local case directory')
    ap.add_argument('--algorithm-name', help='Source-verified scheme name (required for rendering; otherwise edit manifest after human verification)')
    args = ap.parse_args()
    project = Path(args.project_root).resolve(strict=True)
    source = Path(args.source).expanduser().resolve(strict=True)
    if not source.is_file() and not source.is_dir():
        ap.error('source must be a regular file or directory')
    if args.algorithm_name is not None and (not args.algorithm_name.strip() or any(c in args.algorithm_name for c in '\r\n')):
        ap.error('--algorithm-name must be nonempty, single-line and source-verified')
    slug = re.sub(r'[^a-zA-Z0-9._-]+', '-', source.stem).strip('.-')[:70] or 'source'
    case = (Path(args.case_dir) if args.case_dir else project / '.hash-pq' / 'cases' / slug)
    if not case.is_absolute():
        case = project / case
    case = case.resolve()
    if not case.is_relative_to(project):
        ap.error('case directory must be inside project root')
    if case.exists():
        ap.error(f'case already exists: {case}; preserve previous evidence')
    source_hash = digest(source)
    case.mkdir(parents=True)
    for folder in ('sources', 'logs', 'evidence/design', 'evidence/proof', 'evidence/code', 'evidence/stability', 'evidence/tooling', 'formal', 'repro', 'tools'):
        (case / folder).mkdir(parents=True)
    data = {
        'schema_version': 1, 'assessment_state': 'IN_PROGRESS', 'assessment_date': date.today().isoformat(),
        'algorithm': {'category': 'SIGNATURE', 'family': 'Hash-based', 'name': args.algorithm_name or '',
                      'math_basis': 'Hash-based', 'source_anchors': [], 'name_verified': False},
        'external_hash_security_tool': {'name': '', 'version': ''},
        'priority_tracks': {'KEY_FORGERY': [], 'SIGNATURE_FORGERY': [], 'SECURITY_STRENGTH': []},
        'tool_execution': [], 'campaigns': [], 'review': {'source_faithfulness_signed_off': False},
        'sources': [{'path': str(source), 'kind': 'directory-tree' if source.is_dir() else 'file', 'sha256': source_hash}],
        'parameter_sets': [], 'evidence_hashes': 'evidence_hashes.json', 'findings': [],
        'scope': {'design': True, 'proof': False, 'code': False},
        'proof': {'claimed': False, 'obligations': []},
        'code': {'supplied': False, 'fuzzing': []},
        'ratings': {'design': 'PENDING', 'proof': 'NOT_APPLICABLE', 'code': 'NOT_APPLICABLE', 'overall': 'PENDING'},
        'conclusion': {'zh': '', 'en': ''}
    }
    (case / 'assessment_manifest.json').write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    for filename, title in (
        ('source_map.md', 'Source inventory and exact anchors'),
        ('hash_decomposition.md', 'Hash-based signature decomposition per parameter set'),
        ('algorithm_spec.md', 'Source-derived signing key generation, signing, and verification'),
        ('attack_surface.md', 'Attack hypotheses and dependency graph'),
        ('security_model.md', 'Target security games and adversary access'),
        ('reduction_graph.md', 'Named theorem, hybrids, assumptions and losses'),
        ('formalization_plan.md', 'Source-derived scheme-specific proof obligations'),
    ):
        (case / filename).write_text(f'# {title}\n\nAssessment pending; do not present as evidence.\n', encoding='utf-8')
    print(case)


if __name__ == '__main__':
    main()
