# Quality Gates

Do not label an end-to-end result verified until all applicable gates pass.

## Gate A: Source completeness

- All scheme algorithms/roles are extracted.
- Appendix/security-proof dependencies were read.
- Random samplers and distributions are explicit.
- Reject/abort/retry/failure paths are explicit.
- Source conflicts are recorded rather than silently resolved.

## Gate B: Security-model fidelity

- Target notion matches the paper's claim.
- Adversary capabilities and oracle access are explicit.
- ROM/QROM distinction is preserved.
- Failure probability is represented if nonzero.
- Query bounds and corruptions are represented when relevant.

## Gate C: Reduction soundness

- Every game hop has exactly one identified justification or a decomposed set of justifications.
- Reduction direction is correct.
- Reduction knows only information available in the hard-problem game.
- Oracle simulation is complete.
- Abort/failure probabilities appear in the final bound.
- Solver success assumptions match the hard-problem definition, or amplification is proved.

## Gate D: Tool/model fit

- Primary tool can express the final security model.
- Symbolic proofs are not presented as computational reductions.
- Classical proofs are not presented as QROM proofs.
- Imported theorems expose their hypotheses.

## Gate E: Execution evidence

- Tool actually ran.
- Version and command are recorded.
- Exit code/log is saved.
- Intended theorem/query completed.
- No admitted/skipped/unknown goals remain unless status is conditional/unknown.
- Deployment-aware discovery found the intended executable without relying on an interactive shell.
- The applicable bundled capability test passed, or the absence of a test is explicitly reported.
- Exact argv, working directory, exit code, start time, duration, tool version, environment ID, and remaining goals are recorded.

## Gate F: Reproducibility

- Formal source files are preserved.
- Logs are preserved.
- Manifest points to existing evidence.
- Source, formal-source, and log SHA-256 values match the declared files.
- Evidence paths resolve to ordinary files inside the case directory.
- Re-running after the last material edit produced the reported status.

## Gate G: Writing accuracy

- Paper claims, reconstructed logic, machine-checked claims, and assumptions are visibly separated.
- "Formally verified" is used only for verified obligations.
- Concrete estimator outputs are described as estimates, not proofs.
- Implementation security is not claimed unless refinement/implementation verification was actually done.

## Gate H: Claim-to-impact discipline

- Every material finding has an affected layer, issue class, exploitability level, impact, and repair/next obligation.
- Every material finding labels its evidence type; estimator output is never labeled as formal proof.
- Proof status is not used as a proxy for practical exploitability.
- Every counterexample names the exact proposition it refutes and does not overreach to unrelated construction claims.
- Algorithm totality is checked before correctness: zero, non-unit, malformed, failure, rejection, and retry branches are covered where applicable.
- `G0` matches the real algorithm; every game modification has an explicit equality, reduction, or distance bound.
- The terminal-game term remains in the final bound until exact zero or an explicit bound is proved.
- Distribution replacements preserve the correct carrier set and account for conditioning or rejection.
- Security-level agreement is reported separately from proof validity.
- The reader verdict states both the confirmed problem and what is not established.
- `paper_claim`, `formal_target`, and `finding` are distinct, and status applies only to the formal target.
- Final publication uses schema v3, `analysis_state: FINAL`, and passes `audit_manifest.py --mode final`.
