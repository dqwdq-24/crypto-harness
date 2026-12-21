#!/usr/bin/env python3
"""Canonical tool identifiers shared by discovery and manifest auditing."""

TOOL_SPECS = {
    "easycrypt": {"group": "formal_verifier", "candidates": ["easycrypt"], "version_args": ["--help"], "version_pattern": None},
    "cryptoverif": {"group": "formal_verifier", "candidates": ["cryptoverif"], "version_args": ["-help"], "version_pattern": r"Cryptoverif\s+([0-9]+(?:\.[0-9]+)*)"},
    "proverif": {"group": "formal_verifier", "candidates": ["proverif"], "version_args": ["-help"], "version_pattern": r"Proverif\s+([0-9]+(?:\.[0-9]+)*)"},
    "tamarin": {"group": "formal_verifier", "candidates": ["tamarin-prover"], "version_args": ["--version"], "version_pattern": r"Tamarin version\s+([^\r\n]+)"},
    "isabelle": {"group": "formal_verifier", "candidates": ["isabelle"], "version_args": ["version"], "version_pattern": r"(Isabelle[^\s]+)"},
    "qrhl": {"group": "formal_verifier", "candidates": ["qrhl", "qrhl-tool"], "version_args": ["--help"], "version_pattern": None},
    "rocq": {"group": "formal_verifier", "candidates": ["rocq", "coqc"], "version_args": ["-v"], "version_pattern": r"version\s+([^\r\n]+)"},
    "sage": {"group": "concrete_estimation", "candidates": ["sage"], "version_args": ["--version"], "version_pattern": r"(?:SageMath version\s+)?([0-9]+(?:\.[0-9]+)*)"},
    "python": {"group": "execution_support", "candidates": ["python3", "python"], "version_args": ["--version"], "version_pattern": r"Python\s+([^\s]+)"},
    "git": {"group": "provenance_support", "candidates": ["git"], "version_args": ["--version"], "version_pattern": r"git version\s+([^\s]+)"},
    "maude": {"group": "solver_backend", "candidates": ["maude"], "version_args": ["--version"], "version_pattern": r"Maude\s+([^\s]+)"},
    "alt-ergo": {"group": "solver_backend", "candidates": ["alt-ergo"], "version_args": ["--version"], "version_pattern": r"v?([0-9]+(?:\.[0-9]+)*)"},
    "why3": {"group": "solver_backend", "candidates": ["why3"], "version_args": ["--version"], "version_pattern": r"Why3 platform, version\s+([^\s]+)"},
}

MANUAL_TOOL_IDS = {
    "manual-analysis",
    "source-audit",
    "exact-arithmetic",
    "lattice-estimator",
    "dfr-estimator",
}

CANONICAL_TOOL_IDS = set(TOOL_SPECS) | MANUAL_TOOL_IDS
