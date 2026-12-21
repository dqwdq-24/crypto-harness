#!/usr/bin/env python3
"""Execute independent repetitions and retain each run, including failures."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import time


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--command', required=True, help='Exact command; shell operators are unsupported')
    p.add_argument('--workdir', type=Path, required=True)
    p.add_argument('--output-dir', type=Path, required=True)
    p.add_argument('--runs', type=int, required=True)
    p.add_argument('--seed-base', type=int, default=1000)
    p.add_argument('--expect', default='')
    a = p.parse_args()
    if not 1 <= a.runs <= 10000:
        p.error('runs must be between 1 and 10000')
    args = shlex.split(a.command)
    if not args:
        p.error('empty command')
    workdir = a.workdir.resolve(strict=True)
    output = a.output_dir.resolve()
    if output.exists() and any(output.iterdir()):
        p.error('output directory already contains evidence; do not overwrite')
    output.mkdir(parents=True, exist_ok=True)
    records = []
    for i in range(a.runs):
        seed = a.seed_base + i
        started = time.perf_counter()
        try:
            run = subprocess.run(args, cwd=workdir, env={**os.environ, 'ISOGENY_SEED': str(seed)},
                                 text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
            code, stdout, stderr = run.returncode, run.stdout, run.stderr
        except subprocess.TimeoutExpired as exc:
            code, stdout, stderr = 124, str(exc.stdout or ''), str(exc.stderr or 'timeout')
        raw = (stdout + '\n--- stderr ---\n' + stderr).encode('utf-8')
        evidence = output / f'run-{i:04d}.log'
        evidence.write_bytes(raw)
        records.append({'seed': seed, 'command': a.command, 'exit_code': code,
                        'runtime_seconds': round(time.perf_counter() - started, 6),
                        'sha256': hashlib.sha256(raw).hexdigest(), 'evidence_file': evidence.name,
                        'success': code == 0 and a.expect in stdout})
    summary = {'runs': len(records), 'successes': sum(r['success'] for r in records),
               'status': 'CONFIRMED' if all(r['success'] for r in records) else 'UNSTABLE',
               'records': records}
    (output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(output / 'summary.json')
    if summary['status'] != 'CONFIRMED':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
