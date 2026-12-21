#!/usr/bin/env python3
"""Create a version-unverified DRAFT case in the active project."""
import argparse
import hashlib
import os
from pathlib import Path
from _common import ROUTES, digest, safe_name, write_json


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
        raise ValueError("source must be file or directory")
    if not files or len(files) > 5000:
        raise ValueError("source has no regular files or exceeds 5000 files")
    return [{"path": str(p), "sha256": digest(p), "anchor": "", "kind": ""} for p in files]


def template(name: str, route: str, sources: list[dict]) -> dict:
    return {"schema_version": 1, "assessment_state": "DRAFT",
            "algorithm": {"name": name, "version": "", "route": route, "family": "",
                          "claimed_games": [], "security_goals": [], "parameter_sets": [],
                          "proof_claimed": False, "has_implementation": False,
                          "proof_absence_reason": "", "implementation_absence_reason": "",
                          "hybrid_components": [], "combiner": ""},
            "sources": sources, "priority_tracks": {}, "correctness_dfr": {}, "tools": [],
            "findings": {"design": [], "proof": [], "code": []},
            "coverage": {"design": "PENDING", "proof": "PENDING", "code": "PENDING"},
            "review": {"human_signed_off": False, "reviewer": "", "reviewed_at": "",
                       "scope": "", "source_faithfulness": False, "game_predicates_verified": False,
                       "target_provenance_verified": False, "oracle_restrictions_verified": False,
                       "estimator_independence_verified": False, "hybrid_composition_verified": False,
                       "proof_absence_verified": False, "implementation_absence_verified": False},
            "notes": {"zh": "尚无具体、版本化方案的安全评测结论。",
                      "en": "No security conclusion for a concrete versioned construction."}}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project-root", type=Path, default=Path.cwd())
    ap.add_argument("--source", type=Path)
    ap.add_argument("--name", default="")
    ap.add_argument("--route", choices=ROUTES, default="KEM")
    args = ap.parse_args()
    root = args.project_root.resolve(strict=True)
    try:
        sources = inventory(args.source) if args.source else []
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    tag = hashlib.sha256((args.name + "|" + args.route + "|" +
                          (str(args.source.resolve()) if args.source else "")).encode()).hexdigest()[:10]
    cases_root = root / ".pq-key-exchange" / "cases"
    if any(parent.is_symlink() for parent in (cases_root.parent, cases_root)):
        ap.error("symlinked case directory is not allowed")
    case = cases_root / f"{safe_name(args.name) or 'unidentified-pqke'}-{tag}"
    if case.exists() or case.is_symlink():
        ap.error(f"case already exists: {case}; never replace existing evidence")
    case.mkdir(parents=True)
    for folder in ("evidence/design", "evidence/proof", "evidence/code", "evidence/tooling",
                   "evidence/stability", "repro", "formal", "logs"):
        (case / folder).mkdir(parents=True)
    stubs = {
        "source_map.md": "Map exact spec/code/proof versions, parameter sets and hashes to sections/lines.",
        "key_exchange_decomposition.md": "Source-derived KeyGen/Encaps/Decaps or role/session flows, rejection, KDF, transcript and combiner equations.",
        "algorithm_spec.md": "Exact message encodings, accept and fail paths, roles and state.",
        "security_model.md": "KEM IND-CPA/CCA rules OR AKE Test/Reveal/Corrupt/partnering/freshness; explicitly split goals.",
        "attack_surface.md": "Applicable/excluded relation-specific, decapsulation, protocol and implementation attacks.",
        "reduction_graph.md": "Actual theorems, assumptions, game hops, reduction losses and composition.",
        "formalization_plan.md": "Exact scheme-specific proof obligations, or reason not applicable."
    }
    for filename, hint in stubs.items():
        (case / filename).write_text(f"# {filename}\n\nDRAFT / 待核实。{hint}\n", encoding="utf-8")
    write_json(case / "assessment_manifest.json", template(args.name, args.route, sources))
    print(case)


if __name__ == "__main__":
    main()
