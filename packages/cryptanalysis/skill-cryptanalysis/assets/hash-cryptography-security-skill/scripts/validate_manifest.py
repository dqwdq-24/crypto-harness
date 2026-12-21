#!/usr/bin/env python3
"""Validate hash-based signature case data; --final enforces hashed evidence gates."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

TRACKS = ('KEY_FORGERY', 'SIGNATURE_FORGERY', 'SECURITY_STRENGTH')
CAPABILITIES = ('external_hash_security_analysis', 'formal_computational', 'static_analysis',
                'sanitizer', 'dynamic_analysis', 'fuzzing')
FLOORS = {'deterministic': 3, 'stochastic': 30, 'estimator': 2,
          'formal': 2, 'side_channel': 5, 'fuzzing': 3}
RATINGS = {'Severe', 'High', 'Medium', 'Low', 'PENDING', 'NOT_APPLICABLE'}


def checked_file(case, name):
    if not isinstance(name, str) or not name or '\\' in name:
        raise ValueError(f'unsafe evidence path: {name!r}')
    path = PurePosixPath(name)
    if path.is_absolute() or any(p in ('.', '..') for p in path.parts):
        raise ValueError(f'unsafe evidence path: {name!r}')
    target = case.joinpath(*path.parts)
    if not target.resolve().is_relative_to(case.resolve()) or not target.is_file():
        raise ValueError(f'missing/escaping evidence: {name!r}')
    return target


def bilingual(value):
    return isinstance(value, dict) and all(isinstance(value.get(k), str) and value[k].strip() for k in ('zh', 'en'))


def safe_name(name):
    """Reject ambiguous paths, controls, and Markdown heading injection in titles."""
    return (isinstance(name, str) and bool(name.strip()) and name == name.strip()
            and name not in ('.', '..') and not any(c in name for c in '/\\\r\n\x00')
            and not any(ord(c) < 32 or ord(c) == 127 for c in name))


def validate(data, case, final=False):
    errors = []
    def require(ok, message):
        if not ok:
            errors.append(message)
    alg = data.get('algorithm', {})
    require(alg.get('category') == 'SIGNATURE', 'algorithm.category must be SIGNATURE')
    require(alg.get('math_basis') == 'Hash-based', 'math_basis must be Hash-based')
    require(alg.get('family') == 'Hash-based', 'algorithm.family must be Hash-based')
    if alg.get('name'):
        require(safe_name(alg['name']), 'algorithm.name must be safe, single-line and nonempty')
    if final:
        require(safe_name(alg.get('name')), 'algorithm.name required for final assessment')
        require(alg.get('name_verified') is True, 'human verification of algorithm.name required')
    require(data.get('schema_version', 0) >= 1, 'schema_version missing')
    tracks = data.get('priority_tracks', {})
    require(isinstance(tracks, dict) and set(tracks) == set(TRACKS), 'three hash-signature priority tracks required')
    require(isinstance(data.get('parameter_sets'), list), 'parameter_sets must be a list')
    require(isinstance(data.get('findings'), list), 'findings must be a list')
    require(isinstance(data.get('campaigns'), list), 'campaigns must be a list')
    ids = set()
    for finding in data.get('findings', []):
        if not isinstance(finding, dict):
            errors.append('finding must be object')
            continue
        fid = finding.get('id', '')
        require(isinstance(fid, str) and bool(re.fullmatch(r'(DESIGN|PROOF|CODE)-[0-9]{3,}', fid)) and fid not in ids, f'invalid/duplicate finding {fid}')
        ids.add(fid)
        require(finding.get('attack_objective') in TRACKS or fid.startswith(('PROOF-', 'CODE-')), f'{fid}: invalid attack objective')
        for field in ('description', 'detection_result', 'security_impact', 'fix_recommendation'):
            require(bilingual(finding.get(field)), f'{fid}: missing bilingual {field}')
        require(finding.get('severity') in RATINGS - {'NOT_APPLICABLE'}, f'{fid}: invalid severity')
        repro = finding.get('reproduction', {})
        files = repro.get('files', [])
        if not isinstance(files, list):
            files = []
        require(bool(files) and all(isinstance(f, dict) and isinstance(f.get('content'), str) and f['content'].strip() for f in files), f'{fid}: missing reproduction source')
        require(repro.get('scope') in ('FULL_PARAMETERS', 'REDUCED_INSTANCE', 'ESTIMATOR_REPRODUCTION', 'FORMAL_COUNTEREXAMPLE', 'IMPLEMENTATION_HARNESS'), f'{fid}: reproduction scope')
        require(bool(repro.get('command')) and bool(repro.get('entry_file')) and bool(repro.get('working_directory')), f'{fid}: reproduction entry/command/workdir')
        for field in ('expected_result', 'actual_result'):
            require(bilingual(repro.get(field)), f'{fid}: missing bilingual {field}')
        require(bool(repro.get('evidence_files')), f'{fid}: missing evidence')
        if final:
            require(finding.get('stability', {}).get('status') == 'CONFIRMED', f'{fid}: stability unconfirmed')
            stability = finding.get('stability', {})
            kind = stability.get('kind')
            rows = stability.get('run_records', [])
            require(kind in FLOORS and len(rows) >= FLOORS.get(kind, 10**9) and all(r.get('outcome') == 'PASS' for r in rows), f'{fid}: insufficient stability repetitions')
            for row in rows:
                require(isinstance(row.get('seed'), int) and isinstance(row.get('exit_code'), int) and bool(row.get('command')) and isinstance(row.get('duration_seconds'), (int, float)) and bool(row.get('environment')), f'{fid}: incomplete stability record')
                try:
                    evidence = checked_file(case, row.get('output_log'))
                    require(hashlib.sha256(evidence.read_bytes()).hexdigest() == row.get('output_sha256'), f'{fid}: stability log hash mismatch')
                except ValueError as exc:
                    errors.append(str(exc))
            entry = repro.get('entry_file')
            matches = [f for f in files if isinstance(f, dict) and f.get('path') == entry]
            require(len(matches) == 1, f'{fid}: entry file missing from reproduction sources')
            for source in files:
                if not isinstance(source, dict) or not isinstance(source.get('path'), str):
                    errors.append(f'{fid}: reproduction path invalid')
                    continue
                try:
                    materialized = checked_file(case, 'repro/' + str(fid) + '/' + source['path'])
                    require(materialized.read_text(encoding='utf-8') == source['content'], f'{fid}: reproduction differs from manifest')
                except (ValueError, KeyError) as exc:
                    errors.append(str(exc))
            require(bool(finding.get('source_anchors')), f'{fid}: missing source anchors')
            if finding.get('severity') in ('Severe', 'High'):
                require(finding.get('cross_validation', {}).get('status') == 'CONFIRMED', f'{fid}: independent confirmation required')
    if final:
        require(bool(data.get('parameter_sets')), 'no source-derived parameter sets')
        # `review.source_faithfulness_signed_off` is an optional record; it is NOT a FINAL gate.
        require(bilingual(data.get('conclusion')), 'bilingual final conclusion required')
        ratings = data.get('ratings', {})
        require(all(r in RATINGS - {'PENDING'} for r in ratings.values()) and ratings.get('overall') in RATINGS - {'PENDING', 'NOT_APPLICABLE'}, 'final ratings cannot be PENDING')
        scope = data.get('scope', {})
        for dimension, supplied in (('proof', data.get('proof', {}).get('claimed')),
                                    ('code', data.get('code', {}).get('supplied'))):
            require(bool(scope.get(dimension)) == bool(supplied), f'{dimension}: scope mismatches supplied evidence')
            require(ratings.get(dimension) in (RATINGS - {'PENDING', 'NOT_APPLICABLE'} if supplied else {'NOT_APPLICABLE'}), f'{dimension}: invalid final rating')
        require(scope.get('design') is True and ratings.get('design') in RATINGS - {'PENDING', 'NOT_APPLICABLE'}, 'design scope/rating required')
        for param in data.get('parameter_sets', []):
            name = param.get('name')
            require(bool(name), 'parameter set name required')
            for track in TRACKS:
                matches = [c for c in data.get('campaigns', []) if c.get('parameter_set') == name and c.get('track') == track and c.get('status') == 'CONFIRMED']
                require(bool(matches), f'{name}/{track}: confirmed campaign missing')
        for campaign in data.get('campaigns', []):
            require(campaign.get('track') in TRACKS, 'campaign: invalid hash-signature track')
            require(bilingual(campaign.get('detection_result')), 'campaign: bilingual detection_result required')
            require(campaign.get('outcome') in ('DEMONSTRATED', 'PLAUSIBLE', 'NOT_ESTABLISHED'), 'campaign: explicit outcome required')
            if campaign.get('track') == 'SIGNATURE_FORGERY':
                require(campaign.get('security_game') in ('EUF-CMA', 'SUF-CMA', 'STATE_EXHAUSTION', 'STATE_REUSE', 'FAULT_FORGERY'), 'signature campaign: specify forgery game or state misuse')
            st = campaign.get('stability', {})
            kind = st.get('kind')
            records = st.get('run_records', [])
            require(kind in FLOORS and len(records) >= FLOORS.get(kind, 10**9) and all(r.get('outcome') == 'PASS' for r in records), 'campaign: insufficient repeated runs')
            require(bool(campaign.get('evidence_files')), 'campaign: missing evidence')
            for record in records:
                require(isinstance(record.get('exit_code'), int) and isinstance(record.get('seed'), int) and
                        isinstance(record.get('duration_seconds'), (int, float)) and bool(record.get('command')) and
                        bool(record.get('environment')) and bool(record.get('output_sha256')),
                        'campaign run: command/seed/exit/duration/environment/hash missing')
                try:
                    log = checked_file(case, record.get('output_log'))
                    require(hashlib.sha256(log.read_bytes()).hexdigest() == record.get('output_sha256'), 'campaign run: output hash mismatch')
                except ValueError as exc:
                    errors.append(str(exc))
        pin = data.get('external_hash_security_tool', {})
        require(isinstance(pin, dict) and isinstance(pin.get('name'), str) and bool(pin.get('name', '').strip())
                and isinstance(pin.get('version'), str) and bool(pin.get('version', '').strip())
                and not re.search(r'latest|unversioned|unknown', pin.get('version', ''), re.I),
                'external hash security-analysis tool name and pinned version required')
        required = ['external_hash_security_analysis']
        if data.get('proof', {}).get('claimed'):
            required.append('formal_computational')
        if data.get('code', {}).get('supplied'):
            required += ['static_analysis', 'sanitizer', 'dynamic_analysis', 'fuzzing']
        for cap in required:
            runs = [r for r in data.get('tool_execution', []) if r.get('capability') == cap and r.get('status') == 'CONFIRMED' and r.get('scheme_specific') is True and r.get('source_derived') is True and r.get('evidence_files')]
            require(bool(runs), f'{cap}: source-derived scheme-specific execution required (availability is not execution)')
            require(any(r.get('exit_code') == 0 and r.get('version') and r.get('command') for r in runs), f'{cap}: successful versioned executable run required')
            if cap == 'external_hash_security_analysis':
                require(any(r.get('tool_name') == pin.get('name') and r.get('version') == pin.get('version')
                            and not re.search(r'isd|lattice|self.written|manual|generic', r['tool_name'], re.I)
                            and r.get('command') and r.get('scheme_specific') is True for r in runs),
                        'external version-pinned scheme-specific hash security-analysis execution required; ISD/lattice/generic tools forbidden')
        install = case / 'evidence/tooling/installation.json'
        require(install.is_file(), 'project-local tool installation/availability record missing')
        if install.is_file():
            installation = json.loads(install.read_text(encoding='utf-8'))
            require(any(t.get('name') == pin.get('name') and t.get('status') == 'AVAILABLE'
                        and t.get('pinned_version') == pin.get('version') for t in installation.get('tools', [])),
                    'external hash analysis tool must be project-local inventoried at pinned version')
        hashes_file = case / 'evidence_hashes.json'
        require(hashes_file.is_file(), 'evidence_hashes.json missing')
        hashes = json.loads(hashes_file.read_text()) if hashes_file.is_file() else {}
        references = []
        for item in data.get('findings', []):
            references.extend(item.get('reproduction', {}).get('evidence_files', []))
            references.extend(row.get('output_log') for row in item.get('stability', {}).get('run_records', []))
        for item in data.get('campaigns', []) + data.get('tool_execution', []):
            references.extend(item.get('evidence_files', []))
        for item in data.get('campaigns', []):
            references.extend(row.get('output_log') for row in item.get('stability', {}).get('run_records', []))
        for name in references:
            try:
                target = checked_file(case, name)
                require(hashes.get(name) == hashlib.sha256(target.read_bytes()).hexdigest(), f'evidence digest mismatch: {name}')
            except ValueError as exc:
                errors.append(str(exc))
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('manifest')
    ap.add_argument('--final', action='store_true')
    args = ap.parse_args()
    manifest = Path(args.manifest).resolve(strict=True)
    errors = validate(json.loads(manifest.read_text(encoding='utf-8')), manifest.parent, args.final)
    if errors:
        ap.exit(1, '\n'.join('ERROR: ' + error for error in errors) + '\n')
    print('VALID FINAL' if args.final else 'VALID DRAFT (not a security conclusion)')


if __name__ == '__main__':
    main()
