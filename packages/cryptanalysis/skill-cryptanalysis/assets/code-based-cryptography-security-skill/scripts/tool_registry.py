#!/usr/bin/env python3
"""Tools and capabilities for code-based security assessment."""

PINNED_ESTIMATOR_VERSION = "2.1.1"

TOOL_SPECS = {
    "cryptographic-estimators": {"group": "coding_estimator", "capabilities": ["coding_estimation"], "candidates": [], "python_module": "cryptographic_estimators", "distribution": "cryptographic-estimators", "install": {"kind": "pip", "packages": [f"cryptographic-estimators=={PINNED_ESTIMATOR_VERSION}"]}},
    "sage": {"group": "coding_analysis", "capabilities": ["coding_arithmetic"], "candidates": ["sage"], "version_args": ["--version"]},
    "easycrypt": {"group": "formal_verifier", "capabilities": ["formal_computational"], "candidates": ["easycrypt"], "version_args": ["--help"]},
    "cryptoverif": {"group": "formal_verifier", "capabilities": ["formal_computational"], "candidates": ["cryptoverif"], "version_args": ["-help"]},
    "proverif": {"group": "formal_verifier", "capabilities": ["formal_symbolic"], "candidates": ["proverif"], "version_args": ["-help"]},
    "tamarin": {"group": "formal_verifier", "capabilities": ["formal_symbolic"], "candidates": ["tamarin-prover"], "version_args": ["--version"]},
    "cppcheck": {"group": "static_analysis", "capabilities": ["static_analysis"], "candidates": ["cppcheck"], "version_args": ["--version"]},
    "scan-build": {"group": "static_analysis", "capabilities": ["static_analysis"], "candidates": ["scan-build"], "version_args": ["--version"]},
    "semgrep": {"group": "static_analysis", "capabilities": ["static_analysis"], "candidates": ["semgrep"], "version_args": ["--version"]},
    "valgrind": {"group": "dynamic_analysis", "capabilities": ["dynamic_analysis"], "candidates": ["valgrind"], "version_args": ["--version"]},
    "afl-fuzz": {"group": "fuzzing", "capabilities": ["fuzzing"], "candidates": ["afl-fuzz"], "version_args": ["-h"]},
    "clang": {"group": "compiler", "capabilities": ["sanitizers", "fuzzing"], "candidates": ["clang"], "version_args": ["--version"]},
    "gcc": {"group": "compiler", "capabilities": ["sanitizers"], "candidates": ["gcc"], "version_args": ["--version"]},
    "python": {"group": "support", "capabilities": ["execution_support"], "candidates": ["python3", "python"], "version_args": ["--version"]},
    "git": {"group": "support", "capabilities": ["provenance_support"], "candidates": ["git"], "version_args": ["--version"]},
    "make": {"group": "build", "capabilities": ["build"], "candidates": ["make"], "version_args": ["--version"]},
}

CAPABILITY_REQUIREMENTS = {
    profile: {
        "coding_estimation": {"required": True, "one_of": ["cryptographic-estimators"], "note": "External estimator must execute on source-derived parameters."},
        "formal_computational": {"required_if_proof_claimed": True, "one_of": ["easycrypt", "cryptoverif"]},
        "static_analysis": {"required_if_code": True, "one_of": ["semgrep", "cppcheck", "scan-build"]},
        "dynamic_analysis": {"required_if_code": True, "one_of": ["valgrind"]},
        "sanitizers": {"required_if_code": True, "one_of": ["clang", "gcc"]},
        "fuzzing": {"required_if_code": True, "one_of": ["clang", "afl-fuzz"]},
    } for profile in ("code-signature", "code-kem", "code-kex")
}

MANUAL_TOOL_IDS = {"manual-analysis", "source-audit", "exact-arithmetic", "scheme-parameter-script", "custom-estimator"}
CANONICAL_TOOL_IDS = set(TOOL_SPECS) | MANUAL_TOOL_IDS
