# UOV decomposition worksheet (complete before attacks)

**Source first.** Attach a file/page/line anchor to every scheme-specific parameter, equation or claim. Version the target; a generic UOV identity is background, not evidence that the supplied variant implements it. For each parameter set fill this worksheet separately:

| Item | Record with source anchor |
|---|---|
| Field | `GF(q)`; prime-power decomposition; basis and irreducible polynomial for extension, field packing and canonical encodings |
| Dimensions | vinegar `v`, oil `o`, `n`, output count `m` (usually `m=o`, VERIFY from source), subset of active equations, degree |
| Hidden structure | partition of secret coordinates, allowed quadratic vinegar-vinegar/vinegar-oil/linear/constant terms; absent oil-oil quadratic terms in central map (VERIFY variant) |
| Secret/public relations | source-defined central `F`, affine/linear `S,T` if present and map orientation; `P=T∘F∘S` is an **illustration**, not necessarily the source formula; full coefficient storage/seed expansion |
| Signing | exact hash-to-field target and salt/domain, apply inverse output map if present, uniformly sample vinegar if required, solve `o×o` oil linear system if source uses it, handle singularity and retry/abort, output/invert secret coordinate map |
| Verification | actual parser/rejection/canonicality and literal acceptance equation, randomized/deterministic transcript and scope |
| Security model | EUF-CMA or SUF-CMA, target-key model, oracle budgets, salts/query counts, ROM/QROM, key and verification validity preconditions |
| Parameter claim | exact claimed classical/quantum bits + operation model, source-derived parameter estimator, normative/reference code differences |

**Algebraic check:** for fixed vinegar, write `F_i(v,o)=c_i(v)+Σ_j A_ij(v)o_j` *only if* no oil-oil terms are actually present; derive `A(v)` from the source, its field, and target transformation. Show how `det A(v)=0` is handled and whether retries leak timing. Explain which algebraic attack targets `P`, which targets the secret subspace, and which targets a transcript. `P(x)=H(M,salt,context)` alone is a verifier target, not an automatic forgery method.

Make two dependency graphs: (1) `secret map/affine maps + field + parameters → public coefficients → target-key structural attack`, (2) `M/context/salt + signing coins → field target + oil system → signature encoding → parser + public verification`. Every attack hypothesis names its graph edge, objective and attacker control. Distinguish core UOV from lifted/field-embedded/seed-compressed variants; record extra variables and equations in the *actual* coefficient system.
