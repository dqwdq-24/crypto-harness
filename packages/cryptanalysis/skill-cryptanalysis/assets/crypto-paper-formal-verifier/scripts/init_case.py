#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
from textwrap import dedent

FILES = {
    "algorithm_spec.md": dedent("""\
        # Algorithm Specification

        ## Source map
        ## Notation and domains
        ## Public parameters
        ## Algorithms or roles
        ## Randomness and distributions
        ## Totality audit
        Check zero, non-unit, malformed, rejection, retry, and failure branches before correctness.
        ## Correctness equations
        ## Source conflicts and ambiguities
        ## Normalized pseudocode
        """),
    "security_model.md": dedent("""\
        # Security Model

        ## Target notions
        ## Model and oracle access
        ## Adversary capabilities
        ## Win conditions and advantages
        ## Correctness and failure terms
        ## Hardness assumptions
        ## External theorems
        ## Added modeling choices
        """),
    "reduction_graph.md": dedent("""\
        # Reduction Graph

        ## Real experiment G0
        ## Game transitions and explicit loss terms
        ## Terminal-game advantage
        ## Distribution-domain checks
        ## Assumptions and external theorems
        """),
    "formalization_plan.md": dedent("""\
        # Formalization Plan

        | Obligation | Paper claim | Formal target | Tool | Inputs/assumptions | Needed lemmas | Acceptance criterion |
        |---|---|---|---|---|---|---|
        """),
    "security_verification_report.md": dedent("""\
        # Security Verification Report

        ## Reader verdict
        State what is confirmed, what is not established, whether a construction or implementation break is demonstrated, and whether claimed concrete security levels reproduce.

        ## Confirmed findings
        | Location | Paper claim | Finding | Evidence type | Affected layer | Exploitability | Practical impact | Repair/next obligation |
        |---|---|---|---|---|---|---|---|---|

        ## What this does not prove
        ## 1. Construction recovered from the paper
        ## 2. Security claims and assumptions
        ## 3. Reduction audit
        ## 4. Formalization and tools
        ## 5. Machine-verification results
        ## 6. Failed, unknown, or unrun obligations
        ## 7. Concrete-security evidence
        ## 8. Final assurance boundary
        """),
    "paper_security_section.md": dedent("""\
        # Security Analysis

        ## Security model
        ## Assumptions
        ## Machine-checked theorem chain
        ## Concrete-security evidence
        ## Limitations and assurance boundary
        """),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("case_dir")
    parser.add_argument("--name", default="formal-security-case")
    args = parser.parse_args()
    root = Path(args.case_dir)
    root.mkdir(parents=True, exist_ok=True)
    for directory in ("sources", "formal", "logs"):
        (root / directory).mkdir(exist_ok=True)
    for name, content in FILES.items():
        path = root / name
        if not path.exists():
            path.write_text(content, encoding="utf-8")
    manifest = root / "verification_manifest.json"
    if not manifest.exists():
        manifest.write_text(json.dumps({
            "schema_version": 3,
            "analysis_state": "IN_PROGRESS",
            "case_name": args.name,
            "source_documents": [],
            "reader_summary": {
                "overall_verdict": "UNKNOWN",
                "overall_assessment": "Analysis in progress; no final verdict yet.",
                "paper_claim_support": "UNKNOWN",
                "algorithm_spec_verdict": "UNKNOWN",
                "construction_verdict": "UNKNOWN",
                "implementation_verdict": "NOT_ASSESSED",
                "blocking_obligations": [],
                "security_levels": []
            },
            "obligations": []
        }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(str(root.resolve()))


if __name__ == "__main__":
    main()
