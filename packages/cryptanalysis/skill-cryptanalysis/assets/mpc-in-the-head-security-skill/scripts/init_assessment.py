#!/usr/bin/env python3
"""Create a project-local DRAFT MPC-in-the-Head signature assessment case."""
import argparse
import hashlib
import os
from pathlib import Path
from _common import FAMILIES, TRACKS, digest, safe_name, write_json


def inventory(source: Path) -> list[dict]:
    source = source.resolve(strict=True)
    if source.is_file():
        files = [source]
    elif source.is_dir():
        files = []
        for root, dirs, names in os.walk(source, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not (Path(root) / d).is_symlink())
            files.extend(Path(root) / n for n in sorted(names) if (Path(root) / n).is_file()
                         and not (Path(root) / n).is_symlink())
    else:
        raise ValueError("source must be a file or directory")
    if not files or len(files) > 5000:
        raise ValueError("source has no regular files, or exceeds 5000 files")
    return [{"path": str(p), "sha256": digest(p), "anchor": ""} for p in files]


def template(name: str, family: str, sources: list[dict]) -> dict:
    return {
        "schema_version": 1, "assessment_state": "DRAFT",
        "algorithm": {"name": name, "family": family, "category": "SIGNATURE", "version": "",
                      "claimed_game": "EUF-CMA", "proof_claimed": False,
                      "has_implementation": False, "parameter_sets": []},
        "sources": sources, "priority_tracks": {}, "tools": [],
        "findings": {"design": [], "proof": [], "code": []},
        "coverage": {"design": "PENDING", "proof": "PENDING", "code": "PENDING"},
        "review": {"human_signed_off": False, "reviewer": "", "reviewed_at": "",
                   "scope": "", "source_faithfulness": False, "game_predicates_verified": False,
                   "target_key_provenance_verified": False, "untouched_verifier_verified": False,
                   "estimator_independence_verified": False},
        "notes": {"zh": "尚未对具体方案执行安全评估。", "en": "No scheme-specific assessment has been run."}
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project-root", type=Path, default=Path.cwd())
    ap.add_argument("--source", type=Path, help="authorized versioned target specification/code")
    ap.add_argument("--name", default="", help="exact source-verified algorithm name")
    ap.add_argument("--family", choices=FAMILIES, default="OTHER")
    args = ap.parse_args()
    root = args.project_root.resolve(strict=True)
    sources = inventory(args.source) if args.source else []
    tag = hashlib.sha256((args.name + "|" + (str(args.source.resolve()) if args.source else ""))
                         .encode()).hexdigest()[:10]
    case = root / ".mpc-in-head" / "cases" / f"{safe_name(args.name) or 'unidentified-mpcith'}-{tag}"
    if case.exists():
        ap.error(f"case already exists: {case}; use it rather than replacing evidence")
    case.mkdir(parents=True)
    for folder in ("evidence/design", "evidence/proof", "evidence/code", "evidence/tooling",
                   "evidence/stability", "repro", "formal", "logs"):
        (case / folder).mkdir(parents=True)
    stubs = {
        "source_map.md": "Source versions, file SHA-256, page/section/line anchors and parameter correspondence.",
        "mpcith_decomposition.md": "Relation/witness, parties/views/tapes, commitment/opening, rounds, FS/challenge, verifier equation and encodings per parameter set.",
        "algorithm_spec.md": "Exact keygen/sign/verify and accepted signature encoding.",
        "attack_surface.md": "Source-justified attack hypotheses, applicability and exclusions.",
        "security_model.md": "Target public key, signing oracle, EUF-CMA/SUF-CMA freshness and quantum-access model.",
        "reduction_graph.md": "Scheme-specific theorem, games, assumptions, soundness/knowledge error and losses.",
        "formalization_plan.md": "Source-derived formal obligations and tools, or reason not claimed."
    }
    for filename, hint in stubs.items():
        (case / filename).write_text(f"# {filename}\n\nDRAFT / 待来源核对。{hint}\n", encoding="utf-8")
    write_json(case / "assessment_manifest.json", template(args.name, args.family, sources))
    print(case)


if __name__ == "__main__":
    main()
