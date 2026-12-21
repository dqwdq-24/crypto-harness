#!/usr/bin/env python3
"""Canonical sandbox-local tool/capability/install registry."""

TOOL_SPECS = {
    "easycrypt": {"group": "formal_verifier", "capabilities": ["formal_computational"], "candidates": ["easycrypt"], "version_args": ["--help"], "install": {"kind": "opam", "package": "easycrypt", "switch": "formal", "pin": "https://github.com/EasyCrypt/easycrypt.git", "post": [["easycrypt", "why3config"]]}},
    "cryptoverif": {"group": "formal_verifier", "capabilities": ["formal_computational"], "candidates": ["cryptoverif"], "version_args": ["-help"], "install": {"kind": "opam", "package": "cryptoverif.2.13", "switch": "formal"}},
    "proverif": {"group": "formal_verifier", "capabilities": ["formal_symbolic"], "candidates": ["proverif"], "version_args": ["-help"], "install": {"kind": "opam", "package": "proverif.2.05", "switch": "formal"}},
    "tamarin": {"group": "formal_verifier", "capabilities": ["formal_symbolic"], "candidates": ["tamarin-prover"], "version_args": ["--version"], "install": {"kind": "sandbox_source", "source": "https://github.com/tamarin-prover/tamarin-prover.git"}},
    "isabelle": {"group": "formal_verifier", "capabilities": ["formal_theorem"], "candidates": ["isabelle"], "version_args": ["version"]},
    "qrhl": {"group": "formal_verifier", "capabilities": ["formal_quantum"], "candidates": ["qrhl", "qrhl-tool"], "version_args": ["--help"]},
    "rocq": {"group": "formal_verifier", "capabilities": ["formal_theorem"], "candidates": ["rocq", "coqc"], "version_args": ["-v"], "install": {"kind": "opam", "package": "rocq-prover", "switch": "formal", "repo": ["rocq-released", "https://rocq-prover.org/opam/released"]}},
    "sage": {"group": "lattice_analysis", "capabilities": ["lattice_arithmetic"], "candidates": ["sage"], "version_args": ["--version"], "install": {"kind": "sandbox_conda", "packages": ["sagemath"]}},
    "fplll": {"group": "lattice_analysis", "capabilities": ["lattice_reduction"], "candidates": ["fplll"], "version_args": ["--help"], "install": {"kind": "sandbox_conda", "packages": ["fplll"]}},
    "fpylll": {"group": "lattice_analysis", "capabilities": ["lattice_reduction"], "candidates": [], "python_module": "fpylll", "install": {"kind": "sandbox_conda", "packages": ["fpylll"]}},
    "lattice-estimator": {"group": "lattice_estimator", "capabilities": ["lattice_estimation"], "candidates": ["lattice-estimator"], "version_args": ["--version"], "install": {"kind": "git_sage_wrapper", "repo": "https://github.com/malb/lattice-estimator.git", "ref": "main"}},
    "cppcheck": {"group": "static_analysis", "capabilities": ["static_analysis"], "candidates": ["cppcheck"], "version_args": ["--version"], "install": {"kind": "sandbox_conda", "packages": ["cppcheck"]}},
    "scan-build": {"group": "static_analysis", "capabilities": ["static_analysis"], "candidates": ["scan-build"], "version_args": ["--version"], "install": {"kind": "sandbox_conda", "packages": ["clang-tools"]}},
    "semgrep": {"group": "static_analysis", "capabilities": ["static_analysis"], "candidates": ["semgrep"], "version_args": ["--version"], "install": {"kind": "pip", "packages": ["semgrep"]}},
    "valgrind": {"group": "dynamic_analysis", "capabilities": ["dynamic_analysis"], "candidates": ["valgrind"], "version_args": ["--version"], "install": {"kind": "sandbox_conda", "packages": ["valgrind"]}},
    "afl-fuzz": {"group": "fuzzing", "capabilities": ["fuzzing"], "candidates": ["afl-fuzz"], "version_args": ["-h"], "install": {"kind": "sandbox_source", "repo": "https://github.com/AFLplusplus/AFLplusplus.git", "ref": "stable"}},
    "clang": {"group": "compiler", "capabilities": ["sanitizers", "fuzzing"], "candidates": ["clang"], "version_args": ["--version"], "install": {"kind": "sandbox_conda", "packages": ["clang", "clang-tools"]}},
    "gcc": {"group": "compiler", "capabilities": ["sanitizers"], "candidates": ["gcc"], "version_args": ["--version"]},
    "objdump": {"group": "binary_analysis", "capabilities": ["binary_analysis"], "candidates": ["llvm-objdump", "objdump"], "version_args": ["--version"]},
    "python": {"group": "support", "capabilities": ["execution_support"], "candidates": ["python3", "python"], "version_args": ["--version"]},
    "git": {"group": "support", "capabilities": ["provenance_support"], "candidates": ["git"], "version_args": ["--version"]},
    "make": {"group": "build", "capabilities": ["build"], "candidates": ["make"], "version_args": ["--version"]},
    "cmake": {"group": "build", "capabilities": ["build"], "candidates": ["cmake"], "version_args": ["--version"]},
}

CAPABILITY_REQUIREMENTS = {
    "lattice-signature": {
        "lattice_estimation": {"required": True, "one_of": ["lattice-estimator"], "note": "Public external estimator; self-written estimators are cross-checks only."},
        "lattice_reduction": {"required": True, "one_of": ["fpylll", "fplll"], "note": "Reduced-instance/attack-model experiments."},
        "formal_computational": {"required_if_proof_claimed": True, "one_of": ["easycrypt", "cryptoverif"], "note": "Scheme-specific computational proof obligation, not a smoke test."},
        "static_analysis": {"required_if_code": True, "one_of": ["semgrep", "cppcheck", "scan-build"]},
        "dynamic_analysis": {"required_if_code": True, "one_of": ["valgrind"], "note": "Sanitizers are additionally required and may be supplied by clang/gcc."},
        "sanitizers": {"required_if_code": True, "one_of": ["clang", "gcc"]},
        "fuzzing": {"required_if_code": True, "one_of": ["clang", "afl-fuzz"], "note": "clang satisfies availability only when libFuzzer is actually used in the campaign."},
    }
}

MANUAL_TOOL_IDS = {"manual-analysis", "source-audit", "exact-arithmetic", "scheme-parameter-script", "custom-estimator"}
CANONICAL_TOOL_IDS = set(TOOL_SPECS) | MANUAL_TOOL_IDS
