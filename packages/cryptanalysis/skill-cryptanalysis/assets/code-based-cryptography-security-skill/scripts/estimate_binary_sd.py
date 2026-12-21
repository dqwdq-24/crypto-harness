#!/usr/bin/env python3
"""Run pinned CryptographicEstimators on one binary syndrome-decoding instance.

This is a generic-attack component, not a complete scheme security estimate.
The assessor must derive inputs from the submitted source and add applicable
structural, failure, multi-target, and proof-specific attack families.
"""
import argparse
import importlib.metadata
import json
import math

from cryptographic_estimators import SDEstimator
from cryptographic_estimators.SDEstimator import SDAlgorithms
from tool_registry import PINNED_ESTIMATOR_VERSION

PINNED_VERSION = PINNED_ESTIMATOR_VERSION


def finite_or_none(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def main():
    parser = argparse.ArgumentParser(description="Estimate generic binary syndrome-decoding attack costs")
    parser.add_argument("--n", type=int, required=True)
    parser.add_argument("--k", type=int, required=True)
    parser.add_argument("--w", type=int, required=True)
    parser.add_argument("--parameter-set", required=True)
    parser.add_argument("--source-anchor", required=True)
    parser.add_argument("--memory-bound-log2", type=float)
    parser.add_argument("--include-algorithms", help="Comma-separated estimator algorithms; use to bound large-parameter runs and report partial coverage")
    parser.add_argument("--workfactor-accuracy", type=int, default=1, help="Estimator optimization accuracy (default: 1)")
    args = parser.parse_args()
    if not (0 < args.k < args.n and 0 <= args.w <= args.n):
        parser.error("require 0 < k < n and 0 <= w <= n")
    version = importlib.metadata.version("cryptographic-estimators")
    if version != PINNED_VERSION:
        parser.error(f"cryptographic-estimators {PINNED_VERSION} required; found {version}")
    # BaseAlgorithm compares memory complexity and memory_bound in log2 units.
    memory_bound = math.inf if args.memory_bound_log2 is None else args.memory_bound_log2
    names = [name.strip() for name in args.include_algorithms.split(",")] if args.include_algorithms else None
    available = {name: getattr(SDAlgorithms, name) for name in
                 ("BallCollision", "BJMMdw", "BJMMpdw", "BJMM", "BJMMplus", "BothMay", "Dumer", "MayOzerov", "Prange", "Stern")}
    if names is not None and (not names or any(name not in available for name in names)):
        parser.error(f"--include-algorithms must use names from {sorted(available)}")
    if args.workfactor_accuracy < 1:
        parser.error("--workfactor-accuracy must be positive")
    excluded = [cls for name, cls in available.items() if names is not None and name not in names]
    estimator = SDEstimator(args.n, args.k, args.w, memory_bound=memory_bound,
                            excluded_algorithms=excluded, workfactor_accuracy=args.workfactor_accuracy)
    attacks = []
    for algorithm in estimator.algorithms():
        quantum = None
        quantum_note = None
        try:
            quantum = finite_or_none(algorithm.quantum_time_complexity())
        except NotImplementedError:
            quantum_note = "unsupported by this estimator version"
        attacks.append({
            "algorithm": type(algorithm).__name__,
            "classical_time_log2": finite_or_none(algorithm.time_complexity()),
            "classical_memory_log2": finite_or_none(algorithm.memory_complexity()),
            "quantum_time_log2": quantum,
            "quantum_note": quantum_note,
        })
    valid = [row for row in attacks if row["classical_time_log2"] is not None]
    minimum = min(valid, key=lambda row: row["classical_time_log2"]) if valid else None
    result = {
        "tool": "cryptographic-estimators",
        "version": version,
        "scope": "generic binary syndrome-decoding attacks only",
        "parameter_set": args.parameter_set,
        "source_anchor": args.source_anchor,
        "n": args.n, "k": args.k, "w": args.w,
        "memory_bound_log2": args.memory_bound_log2,
        "evaluated_algorithms": names if names is not None else sorted(available),
        "partial_algorithm_coverage": names is not None and set(names) != set(available),
        "workfactor_accuracy": args.workfactor_accuracy,
        "cost_model": "CryptographicEstimators 2.1.1 default bit-complexity settings; log2 time and memory, memory bound supplied in log2 units",
        "attacks": attacks,
        "minimum_classical": minimum,
        "limitations": "Does not evaluate code structure, failures, multi-target/query effects, or unimplemented quantum attacks",
    }
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
