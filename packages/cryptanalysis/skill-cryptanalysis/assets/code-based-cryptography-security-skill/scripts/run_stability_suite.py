#!/usr/bin/env python3
import argparse
import hashlib
import json
import os
import platform
import re
import statistics
import subprocess
import time
from pathlib import Path

MODES = {"DETERMINISTIC", "STOCHASTIC", "ESTIMATOR", "SIDE_CHANNEL", "FUZZING", "FORMAL"}


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint():
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "machine": platform.machine(),
        "processor": platform.processor(),
    }


def main():
    ap = argparse.ArgumentParser(description="Run a reproduction command repeatedly and record stability evidence.")
    ap.add_argument("--command", required=True)
    ap.add_argument("--workdir", default=".")
    ap.add_argument("--runs", type=int, required=True)
    ap.add_argument("--mode", choices=sorted(MODES), required=True)
    ap.add_argument("--seed-base", type=int, default=1)
    ap.add_argument("--success-regex")
    ap.add_argument("--min-success-rate", type=float, default=1.0)
    ap.add_argument("--timeout", type=float, default=0.0)
    ap.add_argument("--allow-output-variance", action="store_true")
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--case-dir")
    args = ap.parse_args()

    if args.runs < 1:
        raise SystemExit("--runs must be >= 1")
    if not 0.0 <= args.min_success_rate <= 1.0:
        raise SystemExit("--min-success-rate must be in [0,1]")

    out = Path(args.output_dir).resolve()
    case_root = Path(args.case_dir).resolve() if args.case_dir else None

    def evidence_path(path):
        path = Path(path).resolve()
        if case_root is not None:
            try:
                return path.relative_to(case_root).as_posix()
            except ValueError:
                pass
        return str(path)
    out.mkdir(parents=True, exist_ok=True)
    wd = Path(args.workdir).resolve()
    if not wd.exists():
        raise SystemExit(f"workdir does not exist: {wd}")

    success_re = re.compile(args.success_regex) if args.success_regex else None
    records = []
    runtimes = []

    for i in range(args.runs):
        seed = args.seed_base + i
        env = os.environ.copy()
        env["CODEBASED_RUN_INDEX"] = str(i)
        env["CODEBASED_SEED"] = str(seed)
        start = time.perf_counter()
        timed_out = False
        try:
            p = subprocess.run(
                args.command,
                cwd=str(wd),
                env=env,
                shell=True,
                executable="/bin/bash",
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=args.timeout if args.timeout > 0 else None,
            )
            rc = int(p.returncode)
            stdout = p.stdout
            stderr = p.stderr
        except subprocess.TimeoutExpired as e:
            timed_out = True
            rc = 124
            stdout = e.stdout or b""
            stderr = e.stderr or b""
        elapsed = time.perf_counter() - start
        runtimes.append(elapsed)

        run_dir = out / f"run-{i:04d}"
        run_dir.mkdir(parents=True, exist_ok=True)
        stdout_path = run_dir / "stdout.txt"
        stderr_path = run_dir / "stderr.txt"
        stdout_path.write_bytes(stdout)
        stderr_path.write_bytes(stderr)

        text = stdout.decode("utf-8", errors="replace") + "\n" + stderr.decode("utf-8", errors="replace")
        success = (rc == 0) and (bool(success_re.search(text)) if success_re else True)
        records.append({
            "run_id": f"run-{i:04d}",
            "seed": seed,
            "command": args.command,
            "exit_code": rc,
            "success": success,
            "timed_out": timed_out,
            "runtime_seconds": elapsed,
            "stdout_sha256": sha256_bytes(stdout),
            "stderr_sha256": sha256_bytes(stderr),
            "evidence_files": [evidence_path(stdout_path), evidence_path(stderr_path)],
        })

    successes = sum(1 for r in records if r["success"])
    failures = len(records) - successes
    rate = successes / len(records)
    stdout_hashes = {r["stdout_sha256"] for r in records if r["success"]}
    stderr_hashes = {r["stderr_sha256"] for r in records if r["success"]}
    deterministic_consistent = len(stdout_hashes) <= 1 and len(stderr_hashes) <= 1

    if args.mode in {"DETERMINISTIC", "ESTIMATOR", "FORMAL"} and not args.allow_output_variance:
        confirmed = rate >= args.min_success_rate and deterministic_consistent
    else:
        confirmed = rate >= args.min_success_rate

    result = {
        "status": "CONFIRMED" if confirmed else "UNSTABLE",
        "mode": args.mode,
        "required_runs": args.runs,
        "completed_runs": len(records),
        "independent_seeds": len({r["seed"] for r in records}),
        "successes": successes,
        "failures": failures,
        "success_rate": rate,
        "mean_runtime_seconds": statistics.fmean(runtimes),
        "stddev_runtime_seconds": statistics.pstdev(runtimes) if len(runtimes) > 1 else 0.0,
        "min_runtime_seconds": min(runtimes),
        "max_runtime_seconds": max(runtimes),
        "deterministic_output_consistent": deterministic_consistent,
        "environment_fingerprint": fingerprint(),
        "acceptance_parameters": {
            "success_regex": args.success_regex,
            "min_success_rate": args.min_success_rate,
            "timeout_seconds": args.timeout,
            "allow_output_variance": args.allow_output_variance
        },
        "run_records": records,
    }
    path = out / "stability_result.json"
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(path)
    return 0 if confirmed else 2


if __name__ == "__main__":
    raise SystemExit(main())
