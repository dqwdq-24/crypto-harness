#!/usr/bin/env python3
import argparse
import hashlib
import json
import shutil
from datetime import date
from pathlib import Path

from runtime_paths import default_case_dir, resolve_project_root


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_hash(path: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(p for p in path.rglob("*") if p.is_file()):
        rel = f.relative_to(path).as_posix().encode()
        h.update(rel + b"\0")
        h.update(bytes.fromhex(sha256_file(f)))
    return h.hexdigest()


def source_record(path: Path):
    if path.is_file():
        digest, kind = sha256_file(path), "file"
    elif path.is_dir():
        digest, kind = tree_hash(path), "directory-tree"
    else:
        raise FileNotFoundError(path)
    return {"id": "source-1", "path": str(path.resolve()), "kind": kind, "sha256": digest, "role": "algorithm-package"}


def track_template():
    return {
        "state": "NOT_STARTED",
        "assessed_parameter_sets": [],
        "summary": {"zh": "", "en": ""},
        "evidence_files": [],
        "campaigns": []
    }


def manifest_template(source=None, category=""):
    return {
        "schema_version": 5,
        "assessment_state": "IN_PROGRESS",
        "assessment_date": date.today().isoformat(),
        "algorithm": {
            "id": "CODEBASED-001",
            "name": "",
            "category": category,
            "math_basis": "Code-based",
            "version": "",
            "parameter_sets": [],
            "code_version": "",
            "commit_id": "",
            "proof_claimed": False,
            "has_implementation": False
        },
        "sources": [source] if source else [],
        "coverage": {
            "design": {"state": "NOT_STARTED", "notes": {"zh": "", "en": ""}},
            "proof": {"state": "NOT_STARTED", "notes": {"zh": "", "en": ""}},
            "code": {"state": "NOT_STARTED", "notes": {"zh": "", "en": ""}}
        },
        "evidence_integrity": {"hash_algorithm": "SHA-256", "hash_manifest": "evidence_hashes.json"},
        "code_profile": {
            "construction_family": "",
            "assumptions": [],
            "parameter_profiles": []
        },
        "quality_gates": {
            "stability_required": True,
            "severe_high_cross_validation_required": True,
            "evidence_hashing_required": True,
            "tool_execution_required": True,
            "prepared_tool_inventory_required": True,
            "external_coding_estimator_required": True,
            "scheme_specific_formal_verification_required": True,
            "code_assessment_tools_required": True,
            "minimum_runs": {
                "DETERMINISTIC": 3,
                "STOCHASTIC": 30,
                "ESTIMATOR": 2,
                "SIDE_CHANNEL": 5,
                "FUZZING": 3,
                "FORMAL": 2
            }
        },
        "tool_execution": {
            "policy": "PREPARED_TOOLS_REQUIRED",
            "runtime_scope": "SANDBOX_PROJECT_LOCAL",
            "installation": {
                "status": "NOT_RUN",
                "evidence_files": []
            },
            "capabilities": {
                "coding_estimation": {"required": True, "status": "NOT_RUN", "runs": []},
                "formal_computational": {"required": False, "status": "NOT_APPLICABLE", "runs": []},
                "static_analysis": {"required": False, "status": "NOT_APPLICABLE", "runs": []},
                "sanitizers": {"required": False, "status": "NOT_APPLICABLE", "runs": []},
                "dynamic_analysis": {"required": False, "status": "NOT_APPLICABLE", "runs": []},
                "fuzzing": {"required": False, "status": "NOT_APPLICABLE", "runs": []}
            }
        },
        "priority_tracks": {
            "KEY_RECOVERY": track_template(),
            "SIGNATURE_FORGERY": track_template(),
            "KEM_CCA": track_template(),
            "KEX_AKE": track_template(),
            "SECURITY_STRENGTH": track_template()
        },
        "criteria": {key: {"status": "PENDING", "conclusion": {"zh": "", "en": ""}, "evidence_files": [], "source_anchors": []} for key in ("theoretical_security", "concrete_security", "side_channel", "forward_secrecy", "multi_key", "key_reuse")},
        "criteria_source": {"title": "公钥密码算法评估准则", "section": "1 算法安全性", "sha256": "ec250be61b5db6019d07a1c139a82ecaf59187c76d2d1a997cd39e6fd2cc0ed5"},
        "query_bound": {"maximum_queries": "2^80", "applies_to": ["signing", "decapsulation"], "model_notes": {"zh": "", "en": ""}},
        "findings": {"design": [], "proof": [], "code": []},
        "ratings": {
            "design": {"level": "PENDING", "basis": {"zh": "", "en": ""}},
            "proof": {"level": "PENDING", "basis": {"zh": "", "en": ""}},
            "code": {"level": "PENDING", "basis": {"zh": "", "en": ""}},
            "overall": {"level": "PENDING", "basis": {"zh": "", "en": ""}}
        },
        "tool_summary": [],
        "conclusion": {"main_issues": [], "main_tools": [], "summary": {"zh": "", "en": ""}}
    }


def write_stub(path: Path, title: str, body: str):
    if not path.exists():
        path.write_text(f"# {title}\n\n{body}\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case_dir", nargs="?", help="case directory; defaults under <project>/.codebased/cases/")
    ap.add_argument("--source")
    ap.add_argument("--category", choices=["Signature", "KEM", "KEX"], help="algorithm function when known")
    ap.add_argument("--project-root")
    ap.add_argument("--copy-source", action="store_true")
    args = ap.parse_args()

    project = resolve_project_root(args.project_root)
    if args.case_dir:
        raw_case = Path(args.case_dir).expanduser()
        case = (raw_case if raw_case.is_absolute() else project / raw_case).resolve()
    else:
        case = default_case_dir(args.source, project)
    case.mkdir(parents=True, exist_ok=True)
    for d in ["sources", "logs", "evidence/design", "evidence/proof", "evidence/code", "evidence/stability", "formal", "repro"]:
        (case / d).mkdir(parents=True, exist_ok=True)

    src_rec = None
    if args.source:
        raw_src = Path(args.source).expanduser()
        src = (raw_src if raw_src.is_absolute() else project / raw_src).resolve()
        src_rec = source_record(src)
        if args.copy_source:
            dst = case / "sources" / src.name
            if dst.exists():
                raise SystemExit(f"destination already exists: {dst}")
            shutil.copytree(src, dst) if src.is_dir() else shutil.copy2(src, dst)
            src_rec["original_path"] = src_rec["path"]
            src_rec["path"] = str(dst.relative_to(case))

    manifest = case / "assessment_manifest.json"
    if manifest.exists():
        raise SystemExit(f"manifest already exists: {manifest}")
    manifest.write_text(json.dumps(manifest_template(src_rec, args.category or ""), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    write_stub(case / "source_map.md", "Source Map", "List specifications, implementations, parameter files, KATs/tests, security claims, and source locations.")
    write_stub(case / "algorithm_spec.md", "Algorithm Specification Reconstruction", "Reconstruct key generation, signing/verification or KEM/PKE algorithms, distributions, branches, bounds, failures, encodings and randomness dependencies.")
    write_stub(case / "code_decomposition.md", "Code Decomposition", "For every parameter set, record the code family, field, n, k, weight/rank, public and secret relations, decoding and failure events, verifier or decapsulator equation, and source-variable mapping.")
    write_stub(case / "attack_surface.md", "Attack Surface", "Map inputs -> sampled secrets/randomness -> code relations -> transcript/signature/ciphertext -> acceptance constraints -> assumptions. Attach target-appropriate attack hypotheses and concrete-strength estimates.")
    write_stub(case / "security_model.md", "Security Model", "Record target properties such as EUF-CMA/SUF-CMA, attacker capabilities, oracle/model assumptions, key-registration model, failure terms and query limits.")
    write_stub(case / "reduction_graph.md", "Reduction Graph", "Map target theorem -> games/hybrids -> reductions -> assumptions/lemmas -> external theorems.")
    write_stub(case / "formalization_plan.md", "Formalization Plan", "For each critical proof obligation, record source claim, formal target, selected tool, assumptions, model and acceptance criterion.")
    print(str(case))


if __name__ == "__main__":
    main()
