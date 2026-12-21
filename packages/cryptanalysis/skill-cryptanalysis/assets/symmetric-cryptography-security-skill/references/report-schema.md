# Manifest and report contract

Create one `assessment_manifest.json` and derive both language reports from it. User-facing text fields are bilingual objects: `{ "zh": "...", "en": "..." }`.

Use [assessment-report-template.md](assessment-report-template.md) as the Markdown
layout. It starts with algorithm basic information and then uses exactly four
chapters: design/theoretical security, mode/protocol/key lifecycle, implementation/
engineering security, and evidence/findings/remediation. The Chinese and English
reports must keep the same fields and chapter numbering.

Minimum top-level fields:

```json
{
  "schema_version": 1,
  "case_id": "...",
  "subject": {"primitive": "AES", "mode": "GCM", "implementation": "..."},
  "scope": {"sources": [], "threat_model": {}, "out_of_scope": []},
  "environment": {"image_digest": "...", "tools": [], "commands": []},
  "coverage": [{"dimension": "mode", "status": "EXECUTED", "evidence": []}],
  "findings": [],
  "limitations": [],
  "overall_status": "PENDING"
}
```

Each finding must contain: `id`, `title`, `severity`, `status`, `affected_scope`, `claim_type`, `attack_route`, `mathematical_description`, `expected_impact`, `reproduction` (files, entry command, expected result, actual result, runs, stability), `evidence`, `independent_validation`, `remediation`, and `residual_risk`. Use `claim_type` values `DESIGN`, `MODE`, `IMPLEMENTATION`, `DEPLOYMENT`, or `PROOF`.

The Markdown report must show the reproduction entry command and complete executable
source (or the exact saved source path when the code is too long), followed by expected
and actual output, file hashes, exit code, and evidence paths. Its stability record must
also include a bounded `stability.loop` record with the invariant, controlled variables,
stop condition, maximum iterations, and per-iteration hypothesis/observation/decision.
A tool name or pseudocode alone is not a reproduction.

The required loop shape is:

```json
{
  "stability": {
    "status": "CONFIRMED",
    "loop": {
      "invariant": "security-relevant condition",
      "controlled_variables": ["seed", "input_hash"],
      "stop_condition": "three matching clean deterministic runs",
      "max_iterations": 5,
      "iterations": [
        {
          "iteration": 1,
          "hypothesis": "...",
          "command": "...",
          "observation": "...",
          "decision": "continue"
        }
      ]
    }
  }
}
```

Reports must state what was actually run, the exact parameter set, cost metric, assumptions, limitations, and untested surfaces. State “no finding established” only for a covered dimension with executed evidence; use “not established” or “blocked” where coverage is incomplete. Never convert a missing tool, failed build, or absent source into a clean result.
