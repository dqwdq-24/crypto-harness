# Output Schema v3

## Publication rule

Use schema version 3 for every new case. Treat versions 1 and 2 as migration-only records. Before publishing a conclusion, set `analysis_state` to `FINAL` and run:

`python scripts/audit_manifest.py --mode final CASE/verification_manifest.json`

Final mode rejects missing source hashes, unfinished summaries, cross-field contradictions, evidence outside the case directory, and incomplete execution metadata.

To begin a legacy migration without changing historical verdicts, run `scripts/migrate_manifest.py OLD.json NEW.v3-draft.json`. The output remains `IN_PROGRESS` and must be reviewed before final audit.

## Workspace layout

    case/
      sources/
      algorithm_spec.md
      security_model.md
      reduction_graph.md
      formalization_plan.md
      formal/
      logs/
      verification_manifest.json
      security_verification_report.md
      paper_security_section.md

## Source documents

Record each source as an object with:

- `id`: stable local identifier;
- `path`: case-relative path;
- `sha256`: exact file digest;
- `role`: primary paper, appendix, reference implementation, external theorem, or supplementary material;
- `acquired_at`: ISO date/time;
- optional `origin`: source URL, repository, or author-provided location.

Run `scripts/hash_case_artifacts.py` after declaring paths and after every material file change.

## Obligation semantics

Keep three text fields separate:

- `paper_claim`: what the source actually claims;
- `formal_target`: the exact proposition encoded or tested;
- `finding`: what the collected evidence establishes.

The `status` field always applies to `formal_target`. Never write a negated reviewer finding in `formal_target` and then mark it `FAILED` when the evidence supports that negation.

Each obligation also requires:

- source document IDs and locations;
- criticality: `CRITICAL`, `SUPPORTING`, or `INFORMATIONAL`;
- canonical `tool_id` from `scripts/tool_registry.py`;
- status, assumptions, evidence type, affected layer, issue class, exploitability, impact, and repair;
- formal source and log paths;
- run metadata for `VERIFIED`, `VERIFIED_CONDITIONAL`, `FAILED`, and `UNKNOWN`.

## Required run metadata

Executed obligations require:

- exact argv list and case-relative working directory;
- exit code, ISO start time, and elapsed seconds;
- tool version and environment identifier;
- result summary and remaining obligations;
- SHA-256 maps covering every declared formal source and log.

Parser or process success is not enough. The result summary must identify the intended theorem or query and any remaining goals.

## Counterexample scope

Every `FAILED` obligation requires `counterexample_scope` with:

- `refutes`: exact proposition refuted;
- `source_mapping`: smallest paper claim represented;
- `blocks`: dependent theorem or game hop;
- `does_not_establish`: broader claim not proved by the counterexample;
- `reachability`: `REAL_EXECUTION`, `MODEL_ONLY`, or `UNKNOWN`.

## Reader summary

Use structured verdicts rather than global booleans:

- overall and paper-claim verdict: `SUPPORTED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`, or `UNKNOWN`;
- algorithm specification: no defect established, defect established, or unknown;
- construction: no break established, break established, or unknown;
- implementation: not assessed, no exploit established, exploit demonstrated, or unknown;
- `blocking_obligations`: exactly the critical failed, unknown, unrun, paper-gap, and model-mismatch obligation IDs;
- `security_levels`: structured claimed and reproduced values, estimator/model, and difference.

## Issue classes

Use the controlled list enforced by `audit_manifest.py`. Use `OTHER` only with `issue_class_detail`. Do not invent spelling variants.

## Report order

1. Reader verdict in the user's language.
2. Confirmed findings table.
3. What the evidence does not establish.
4. Reconstructed algorithm and security model.
5. Reduction and game audit.
6. Machine results and counterexample scope.
7. Concrete-security estimates, clearly separated from proof.
8. Final assurance boundary.

Define specialist terms at first use. Preserve exact technical terms in the detailed sections.

## Machine-readable schema

The structural contract is in `references/verification-manifest.schema.json`. The Python auditor adds semantic checks that JSON Schema alone cannot express, including status/evidence compatibility, path containment, digest verification, and summary consistency.
