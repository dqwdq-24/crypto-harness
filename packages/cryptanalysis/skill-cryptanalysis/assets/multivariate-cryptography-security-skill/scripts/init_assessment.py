#!/usr/bin/env python3
"""Initialize a project-local multivariate PQC assessment; preserve previous cases."""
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
    ap.add_argument('--project-root', default=os.environ.get('MULTIVARIATE_PROJECT_ROOT', '.'))
    ap.add_argument('--family', required=True, choices=('UOV', 'RAINBOW', 'MAYO', 'HFE', 'GEMSS', 'OTHER_MULTIVARIATE'))
    ap.add_argument('--primitive', required=True, choices=('SIGNATURE', 'KEM', 'PKE'))
    ap.add_argument('--algorithm-name', required=True, help='Exact source-backed algorithm name for report filenames')
    ap.add_argument('--scheme', help='Variant/construction name; required for OTHER_MULTIVARIATE')
    ap.add_argument('--case-dir', help='Explicit project-local case directory')
    args = ap.parse_args()
    if not args.algorithm_name.strip():
        ap.error('--algorithm-name cannot be blank')
    if args.family == 'OTHER_MULTIVARIATE' and not (args.scheme or '').strip():
        ap.error('OTHER_MULTIVARIATE requires --scheme identifying the actual construction')
    if args.family == 'UOV' and args.primitive != 'SIGNATURE':
        ap.error('legacy UOV profile supports SIGNATURE only')
    if args.family in ('RAINBOW', 'MAYO', 'GEMSS') and args.primitive != 'SIGNATURE':
        ap.error('this family profile currently supports SIGNATURE only')
    project = Path(args.project_root).resolve(strict=True)
    source = Path(args.source).expanduser().resolve(strict=True)
    if not source.is_file() and not source.is_dir():
        ap.error('source must be a regular file or directory')
    slug = re.sub(r'[^a-zA-Z0-9._-]+', '-', args.algorithm_name).strip('.-')[:70] or hashlib.sha256(args.algorithm_name.encode()).hexdigest()[:12]
    case = (Path(args.case_dir) if args.case_dir else project / '.multivariate' / 'cases' / slug)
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
        'schema_version': 1 if args.family == 'UOV' else 2,
        'assessment_state': 'IN_PROGRESS', 'assessment_date': date.today().isoformat(),
        'algorithm': {'family': args.family, 'primitive': args.primitive, 'name': args.algorithm_name,
                      'profile': {'family': args.family, 'primitive': args.primitive,
                                  'scheme': args.scheme or args.family, 'structure_invariant': '',
                                  'source_anchor': {}}, 'source_anchors': []},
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
        ('scheme_decomposition.md', 'Source-derived family- and primitive-specific decomposition per parameter set'),
        ('attack_surface.md', 'Attack hypotheses and dependency graph'),
        ('security_model.md', 'Target security games and adversary access'),
        ('reduction_graph.md', 'Named theorem, hybrids, assumptions and losses'),
        ('formalization_plan.md', 'Source-derived scheme-specific proof obligations'),
    ):
        (case / filename).write_text(f'# {title}\n\nAssessment pending; do not present as evidence.\n', encoding='utf-8')
    print(case)


if __name__ == '__main__':
    main()
