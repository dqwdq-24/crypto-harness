#!/usr/bin/env python3
"""Validate isogeny case structure; --final is a gate, never a cryptanalytic proof."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from init_assessment import CATEGORIES, FAMILIES, TRACKS

RATINGS = {'Severe', 'High', 'Medium', 'Low'}
KINDS = {'DESIGN', 'PROOF', 'CODE'}


def bilingual(value):
    return isinstance(value, dict) and all(isinstance(value.get(lang), str) and value[lang].strip() for lang in ('zh', 'en'))


def within(case, value):
    if not isinstance(value, str) or not value or Path(value).is_absolute() or '..' in Path(value).parts:
        return None
    path = case / value
    return path if path.resolve().is_relative_to(case.resolve()) else None


def validate(data, case, final=False):
    errors = []
    alg = data.get('algorithm', {})
    category, family = alg.get('category'), alg.get('family')
    if category not in CATEGORIES or family not in FAMILIES or not isinstance(alg.get('name'), str) or not alg['name'].strip():
        errors.append('algorithm requires a named, supported family and category')
        return errors
    if (family == 'SQIsign' and category != 'SIGNATURE') or (family == 'SIDH-SIKE' and category == 'SIGNATURE'):
        errors.append('family/category mismatch')
    expected = set(TRACKS[category])
    if set(data.get('priority_tracks', {})) != expected:
        errors.append('priority_tracks must exactly match category-specific tracks')
    if not isinstance(data.get('findings'), list):
        errors.append('findings must be a list')
        return errors
    ids = set()
    for f in data['findings']:
        fid = f.get('id', '')
        if not re.fullmatch(r'(DESIGN|PROOF|CODE)-[0-9]{3,}', fid) or fid in ids:
            errors.append(f'invalid or duplicate finding id: {fid}')
        ids.add(fid)
        if f.get('severity') not in RATINGS:
            errors.append(f'{fid}: invalid severity')
        for key in ('name', 'description', 'detection_result', 'security_impact', 'fix_recommendation'):
            if not bilingual(f.get(key)):
                errors.append(f'{fid}: {key} requires zh/en')
        reproduction = f.get('reproduction', {})
        files = reproduction.get('files', [])
        if not isinstance(files, list) or not files:
            errors.append(f'{fid}: reproduction source required')
            files = []
        for file in files:
            target = within(case / 'repro' / fid, file.get('path'))
            if target is None or not file.get('content'):
                errors.append(f'{fid}: unsafe or empty reproduction source')
            elif final and (not target.is_file() or target.read_text(encoding='utf-8') != file['content']):
                errors.append(f'{fid}: reproduction not materialized or differs from manifest')
        if not reproduction.get('entry_file') or reproduction.get('entry_file') not in [file.get('path') for file in files]:
            errors.append(f'{fid}: entry_file must name reproduction source')
        if not reproduction.get('command') or not bilingual(reproduction.get('expected_result')) or not bilingual(reproduction.get('actual_result')):
            errors.append(f'{fid}: command and bilingual expected/actual results required')
        for path in reproduction.get('evidence_files', []):
            target = within(case, path)
            if target is None or (final and not target.is_file()):
                errors.append(f'{fid}: missing/unsafe evidence {path}')
        if final:
            stability = f.get('stability', {})
            needed = 30 if stability.get('mode') == 'STOCHASTIC' else 2 if stability.get('mode') in ('ESTIMATOR', 'FORMAL') else 5 if stability.get('mode') == 'SIDE_CHANNEL' else 3
            if stability.get('status') != 'CONFIRMED' or stability.get('runs', 0) < needed:
                errors.append(f'{fid}: insufficient confirmed independent repetitions')
            if f.get('severity') in ('Severe', 'High') and f.get('cross_validation', {}).get('status') != 'CONFIRMED':
                errors.append(f'{fid}: independent cross-validation required')
            if not f.get('source_anchors'):
                errors.append(f'{fid}: source anchors required')
    if not final:
        return errors
    if data.get('assessment_state') != 'FINAL':
        errors.append('final state required')
    # `review.source_faithfulness_signed_off` is an optional record; it is NOT a FINAL gate.
    params = data.get('parameter_sets', [])
    if not params or any(not p.get('name') for p in params):
        errors.append('source-derived named parameter sets required')
    if not alg.get('version') or not alg.get('source_anchors'):
        errors.append('algorithm version and source anchors required')
    for item in data.get('sources', []):
        source = Path(item.get('path', ''))
        if not source.exists() or not item.get('sha256'):
            errors.append('missing source/hash')
        # Source tree hashes are captured at intake; their original tree can be separately audited.
    for p in params:
        for track in expected:
            campaigns = [c for c in data.get('campaigns', []) if c.get('track') == track and c.get('parameter_set') == p['name']]
            if not any(c.get('status') == 'CONFIRMED' and c.get('evidence_files') and c.get('command') and
                       c.get('source_anchors') and c.get('stability', {}).get('status') == 'CONFIRMED' and
                       c.get('stability', {}).get('runs', 0) >= (30 if c.get('stability', {}).get('mode') == 'STOCHASTIC' else 2 if c.get('stability', {}).get('mode') in ('ESTIMATOR', 'FORMAL') else 3)
                       for c in campaigns):
                errors.append(f'{p["name"]}/{track}: confirmed evidenced campaign required')
    capabilities = {t.get('capability') for t in data.get('tool_execution', []) if t.get('status') == 'CONFIRMED' and
                    t.get('command') and t.get('version') and t.get('source_anchors') and t.get('evidence_files')}
    if not capabilities & {'external_isogeny_attack_estimator', 'self_authored_attack_estimator'}:
        errors.append('executed source-derived isogeny attack estimator capability required (external or self-authored)')
    if data.get('proof', {}).get('claimed') and not data.get('scope', {}).get('proof'):
        errors.append('claimed proof cannot be excluded from scope')
    if data.get('code', {}).get('supplied') and not data.get('scope', {}).get('code'):
        errors.append('supplied implementation cannot be excluded from scope')
    if data.get('scope', {}).get('proof'):
        if 'formal_computational' not in capabilities:
            errors.append('scheme-specific formal_computational execution required')
    if data.get('scope', {}).get('code'):
        for cap in ('static_analysis', 'sanitizer', 'dynamic_analysis', 'fuzzing'):
            if cap not in capabilities:
                errors.append(f'{cap}: executed implementation capability required')
        if sum(t.get('capability') == 'fuzzing' and t.get('status') == 'CONFIRMED' for t in data.get('tool_execution', [])) < 3:
            errors.append('three independent fuzzing campaigns required')
    for dimension in ('design', 'proof', 'code'):
        if data.get('scope', {}).get(dimension) and data.get('coverage', {}).get(dimension) != 'COMPLETE':
            errors.append(f'{dimension}: incomplete coverage')
    for kind in ('design', 'proof', 'code', 'overall'):
        scope = data.get('scope', {}).get(kind, True)
        if data.get('ratings', {}).get(kind) not in (RATINGS if scope else {'NOT_APPLICABLE'}):
            errors.append(f'{kind}: invalid final rating')
    if not bilingual(data.get('conclusion')):
        errors.append('bilingual final conclusion required')
    # Every cited file must be case-contained and SHA-256 pinned in evidence_hashes.json.
    hash_file = case / 'evidence_hashes.json'
    if not hash_file.is_file():
        errors.append('missing evidence_hashes.json')
    else:
        try:
            hashes = json.loads(hash_file.read_text(encoding='utf-8'))
            for item in data.get('tool_execution', []) + data.get('campaigns', []):
                for path in item.get('evidence_files', []):
                    target = within(case, path)
                    if target is None or not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != hashes.get(path):
                        errors.append(f'unhashed or altered evidence: {path}')
            for f in data['findings']:
                for path in f.get('reproduction', {}).get('evidence_files', []):
                    target = within(case, path)
                    if target is None or not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != hashes.get(path):
                        errors.append(f'unhashed or altered finding evidence: {path}')
        except (ValueError, OSError) as exc:
            errors.append(f'invalid evidence hashes: {exc}')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--final', action='store_true')
    args = parser.parse_args()
    data = json.loads(args.manifest.read_text(encoding='utf-8'))
    errors = validate(data, args.manifest.resolve().parent, args.final)
    for error in errors:
        print('ERROR:', error, file=__import__('sys').stderr)
    if errors:
        raise SystemExit(1)
    print('Structural validation passed' + (' (final gate only; human review still required)' if args.final else ' (draft)'))


if __name__ == '__main__':
    main()
