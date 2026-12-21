#!/usr/bin/env python3
"""Append a real source-derived tool execution record; never infer success from availability."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

CAPABILITIES = ('external_hash_security_analysis', 'formal_computational', 'static_analysis',
                'sanitizer', 'dynamic_analysis', 'fuzzing')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--capability', required=True, choices=CAPABILITIES)
    ap.add_argument('--tool-name', required=True)
    ap.add_argument('--version', required=True)
    ap.add_argument('--command', nargs='+', required=True, help='argv after --command; no shell')
    ap.add_argument('--workdir', required=True)
    ap.add_argument('--source-derived', action='store_true')
    ap.add_argument('--scheme-specific', action='store_true')
    ap.add_argument('--timeout', type=int, default=3600)
    args = ap.parse_args()
    manifest = Path(args.manifest).resolve(strict=True)
    case = manifest.parent
    workdir = Path(args.workdir).resolve(strict=True)
    if args.timeout <= 0 or not workdir.is_relative_to(case):
        ap.error('timeout must be positive and workdir must be inside the case')
    if args.capability == 'external_hash_security_analysis' and any(x in args.tool_name.lower() for x in ('isd', 'lattice', 'manual', 'self-written', 'generic')):
        ap.error('ISD, lattice, generic or self-written tools cannot satisfy external hash security analysis')
    folder = case / 'evidence' / ('design' if args.capability == 'external_hash_security_analysis' else
                                   'proof' if args.capability == 'formal_computational' else 'code')
    folder.mkdir(parents=True, exist_ok=True)
    records = json.loads(manifest.read_text(encoding='utf-8'))
    index = len(records.get('tool_execution', []))
    log = folder / f'tool-{index:04d}.log'
    if log.exists() or log.is_symlink():
        ap.error('tool log exists; do not overwrite evidence')
    try:
        run = subprocess.run(args.command, cwd=workdir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, timeout=args.timeout)
        code, output = run.returncode, run.stdout
    except subprocess.TimeoutExpired as exc:
        code, output = 124, (exc.stdout or b'') + b'\nHASH_PQ_TOOL_TIMEOUT\n'
    except OSError as exc:
        code, output = 127, str(exc).encode()
    log.write_bytes(output)
    record = {'capability': args.capability, 'tool_name': args.tool_name, 'version': args.version,
              'command': args.command, 'workdir': str(workdir.relative_to(case)),
              'exit_code': code, 'status': 'CONFIRMED' if code == 0 and args.source_derived and args.scheme_specific else 'PENDING',
              'source_derived': args.source_derived, 'scheme_specific': args.scheme_specific,
              'timestamp': datetime.now(timezone.utc).isoformat(),
              'evidence_files': [log.relative_to(case).as_posix()]}
    records.setdefault('tool_execution', []).append(record)
    manifest.write_text(json.dumps(records, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(log)
    if code:
        raise SystemExit(code)


if __name__ == '__main__':
    main()
