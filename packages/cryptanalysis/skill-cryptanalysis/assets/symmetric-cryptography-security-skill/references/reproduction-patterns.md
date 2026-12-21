# Reproduction and stability

Each finding directory contains:

```text
finding-001/
  README.md                 # route, equations, scope, expected/actual result
  reproduce.sh              # exact container entry command
  src/                      # harness or patch against supplied source
  input/                    # non-secret vectors or redacted fixtures
  expected.json
  actual.json
  runs/                     # one subdirectory per run; never overwrite
  evidence.json
```

`evidence.json` records source/binary/config hashes, container image digest, tool versions, seed, command, start/end time, exit code, stdout/stderr hashes, and the evidence paths. Keep secret values out of logs; use a stable keyed digest or redacted fixture when possible.

Repeat deterministic reproductions at least three times. For randomized tests, record independent seeds and trial counts and state the confidence calculation or why no statistical claim is made. A reproduction is confirmed only when the expected security-relevant condition occurs on every required deterministic run or meets the predeclared stochastic criterion. A `Severe`/`High` result needs a second implementation, checker, or independent method. If it disagrees, report the contradiction and set the finding `NOT_ESTABLISHED` until resolved.

## Loop reasoning for stability

Stability is established by an explicit, bounded loop rather than by repeating a command
without analysis. Define these values before running:

- `invariant`: the security-relevant condition that must remain true;
- `controlled_variables`: inputs, seeds, compiler flags, CPU dispatch, or other values that may change;
- `stop_condition`: the deterministic or stochastic rule that permits `CONFIRMED`;
- `max_iterations`: the upper bound after which the result is `UNSTABLE`, `NOT_ESTABLISHED`, or `BLOCKED`.

Each iteration gets its own directory and records:

```json
{
  "iteration": 1,
  "hypothesis": "same input and build should preserve the observed condition",
  "command": "./reproduce.sh",
  "input_hashes": {"fixture": "...", "binary": "..."},
  "observation": "...",
  "delta_from_previous": "baseline",
  "decision": "continue|confirm|investigate|stop_unstable"
}
```

The next iteration must be selected from the recorded observation. When results disagree,
change one controlled variable at a time and preserve both the failed run and the revised
hypothesis. Do not expose or rely on hidden chain-of-thought; concise hypotheses, observed
facts, and decisions are the auditable loop record. A loop that reaches its bound, oscillates,
or cannot explain a contradiction cannot produce a stable finding.

Mathematical descriptions must define symbols, domains, equations, oracle observations, and the implication from the observed condition to confidentiality/integrity/key-recovery impact. Remediation must name the invariant, code/configuration location, and a regression test. Do not call a crash, timing difference, or reduced-instance solution a cryptographic break without the missing link.
