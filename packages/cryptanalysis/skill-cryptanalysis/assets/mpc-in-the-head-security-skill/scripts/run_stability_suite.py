#!/usr/bin/env python3
"""Repeat an AUTHORIZED local command; marker/exit never proves a cryptographic game."""
import argparse
import os
import secrets
import shlex
import subprocess
import time
from pathlib import Path
from _common import MIN_RUNS, digest, write_json


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--command", required=True, help="command argv quoted for shlex (no shell expansion)")
    ap.add_argument("--workdir", required=True, type=Path)
    ap.add_argument("--output-dir", required=True, type=Path)
    ap.add_argument("--kind", choices=MIN_RUNS, required=True)
    ap.add_argument("--runs", type=int, required=True)
    ap.add_argument("--expect", default=None, help="diagnostic string only; NOT success predicate")
    ap.add_argument("--timeout", type=int, default=300)
    args = ap.parse_args()
    cwd = args.workdir.resolve(strict=True)
    dest = args.output_dir.resolve(strict=False)
    if not cwd.is_dir() or not dest.is_relative_to(cwd) or dest.exists() or args.runs < MIN_RUNS[args.kind]:
        ap.error("output must be a new directory below workdir; runs below required minimum")
    if args.timeout <= 0:
        ap.error("positive timeout required")
    argv = shlex.split(args.command)
    if not argv:
        ap.error("nonempty command required")
    dest.mkdir(parents=True)
    results = []
    for i in range(args.runs):
        seed = secrets.token_hex(16)
        actual = [word.replace("{seed}", seed) for word in argv]
        env = {**os.environ, "MPCITH_RUN_SEED": seed}
        start = time.monotonic()
        try:
            completed = subprocess.run(actual, cwd=cwd, env=env, capture_output=True,
                                       timeout=args.timeout, check=False)
            output = completed.stdout + b"\n[stderr]\n" + completed.stderr
            status = completed.returncode
        except subprocess.TimeoutExpired as exc:
            output = (exc.stdout or b"") + b"\n[TIMEOUT]\n" + (exc.stderr or b"")
            status = "TIMEOUT"
        logfile = dest / f"run-{i + 1:03}.log"
        logfile.write_bytes(output)
        results.append({"index": i + 1, "seed": seed, "argv": actual, "exit_code": status,
                        "marker_seen_diagnostic_only": args.expect.encode() in output if args.expect else None,
                        "elapsed_seconds": round(time.monotonic() - start, 6),
                        "log": logfile.relative_to(cwd).as_posix(), "sha256": digest(logfile)})
    write_json(dest / "stability.json", {"kind": args.kind, "command": argv,
                                          "warning": "exit/marker is not target-game validation",
                                          "records": results})
    print(dest / "stability.json")


if __name__ == "__main__":
    main()
