#!/usr/bin/env python3
"""Repeat a source-specific command and retain each complete run record."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shlex
import subprocess
import sys
import time

FLOORS = {'deterministic': 3, 'stochastic': 30, 'estimator': 2,
          'formal': 2, 'side_channel': 5, 'fuzzing': 3}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--command', required=True, help='argv string (no shell interpretation)')
    ap.add_argument('--workdir', required=True)
    ap.add_argument('--runs', required=True, type=int)
    ap.add_argument('--kind', required=True, choices=sorted(FLOORS))
    ap.add_argument('--expect', required=True, help='Literal success marker expected in combined output')
    ap.add_argument('--exit-code', type=int, default=0)
    ap.add_argument('--seed-base', type=int, default=1000)
    ap.add_argument('--timeout', type=int, default=3600)
    ap.add_argument('--output-dir', required=True)
    args = ap.parse_args()
    if args.runs < FLOORS[args.kind] or args.timeout <= 0 or not args.expect:
        ap.error(f'--runs must be >= {FLOORS[args.kind]}, timeout and expectation required')
    if args.seed_base < 0 or args.seed_base + args.runs > 4294967295:
        ap.error('seed range must fit PYTHONHASHSEED [0, 4294967295]')
    argv = shlex.split(args.command)
    if not argv:
        ap.error('command may not be empty')
    workdir = Path(args.workdir).resolve(strict=True)
    if not workdir.is_dir():
        ap.error('workdir is not a directory')
    out = Path(args.output_dir).resolve()
    case = next((p for p in (out, *out.parents) if (p / 'assessment_manifest.json').is_file()), None)
    if case is None or not out.is_relative_to(case / 'evidence'):
        ap.error('output-dir must be within evidence/ of an initialized case')
    if out.exists():
        ap.error('output-dir already exists; never overwrite evidence')
    out.mkdir(parents=True)
    env_fingerprint = {'python': sys.version.split()[0], 'platform': platform.platform(),
                       'executable': sys.executable, 'workdir': str(workdir)}
    records = []
    for i in range(args.runs):
        seed = args.seed_base + i
        env = os.environ.copy()
        env.update({'MULTIVARIATE_SEED': str(seed), 'MULTIVARIATE_RUN_INDEX': str(i),
                    'UOV_SEED': str(seed), 'UOV_RUN_INDEX': str(i), 'PYTHONHASHSEED': str(seed)})
        started = datetime.now(timezone.utc).isoformat()
        t0 = time.monotonic()
        try:
            proc = subprocess.run(argv, cwd=workdir, env=env, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=args.timeout, stdin=subprocess.DEVNULL)
            output, exit_code = proc.stdout, proc.returncode
        except subprocess.TimeoutExpired as exc:
            output = (exc.stdout or b'') + b'\nMULTIVARIATE_RUN_TIMEOUT\n'
            exit_code = 124
        except OSError as exc:
            output = f'MULTIVARIATE_EXECUTION_ERROR: {exc}\n'.encode('utf-8', errors='replace')
            exit_code = 127
        duration = time.monotonic() - t0
        log = out / f'run-{i:04d}.log'
        log.write_bytes(output)
        relative = log.relative_to(case).as_posix()
        digest = hashlib.sha256(output).hexdigest()
        success = exit_code == args.exit_code and args.expect.encode() in output
        records.append({'run_id': f'run-{i:04d}', 'timestamp': started, 'command': args.command,
                        'exit_code': exit_code, 'duration_seconds': duration, 'seed': seed,
                        'environment': env_fingerprint, 'output_log': relative,
                        'output_sha256': digest, 'evidence': [relative],
                        'outcome': 'PASS' if success else 'FAIL'})
    summary = {'kind': args.kind, 'expected_marker': args.expect, 'expected_exit_code': args.exit_code,
               'run_count': len(records), 'successes': sum(r['outcome'] == 'PASS' for r in records),
               'failures': sum(r['outcome'] != 'PASS' for r in records),
               'environment': env_fingerprint, 'run_records': records}
    result = out / 'summary.json'
    result.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(result)
    print(f"{summary['successes']}/{summary['run_count']} runs passed; this is not a security conclusion")
    if summary['failures']:
        sys.exit(1)


if __name__ == '__main__':
    main()
