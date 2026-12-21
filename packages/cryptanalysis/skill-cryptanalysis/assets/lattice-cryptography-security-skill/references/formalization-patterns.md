# Formalization Patterns

## 1. Source-to-model mapping

Create a mapping table before formal code:

| Paper object | Normalized object | Formal object | Source location | Notes |
|---|---|---|---|---|
| public parameter | pp | parameter/constant | page/line | exact domain |
| random variable | r | sampler | page/line | distribution and independence |
| algorithm | Enc | procedure/module | page/line | inputs/outputs |
| security game | IND-CPA | experiment | page/line | oracle access |
| hard problem | RLWE | assumption game | page/line | search/decision |

Every nontrivial helper definition must map back to one or more source objects.

## 2. Scheme normalization

Normalize a non-interactive scheme to a tuple such as:

- Setup/Parameters
- KeyGen
- Enc/Dec or Sign/Verify or Encap/Decap
- Correctness experiment
- Security experiment
- Hard-problem experiment(s)
- Reduction(s)

For an interactive protocol, normalize per role:

- initial state;
- received message pattern;
- state update;
- randomness;
- sent message;
- event/log action;
- acceptance/rejection state.

Do not remove retries, rejection sampling, implicit rejection, failure symbols, or aborts.

Before correctness equations, prove or explicitly assume algorithm totality. Inverses and divisions require unit/nonzero preconditions; decoders and indices require range conditions. Model undefined source behavior as a finding, not as an arbitrary verifier-friendly value.

## 3. Game-hopping pattern

For games G0 ... Gn, formalize for every adjacent pair:

1. a syntactic/semantic description of the only intended change;
2. a reduction or statistical-distance lemma;
3. an explicit bound:

`|Pr[Gi wins] - Pr[Gi+1 wins]| <= loss_i`.

Then compose:

`Adv_target <= sum(loss_i) + terminal_advantage`.

If the final game gives perfect hiding, prove equality or exact probability rather than weakening it to negligibility.

Do not delete `terminal_advantage` merely because prose calls it negligible. For concrete bounds, retain its quantified value. Check that `G0` is the real experiment and that no intermediate game silently repairs source pseudocode.

## 3a. Distribution-domain pattern

For every distribution replacement, state the carrier set and operation. Distinguish additive rings from multiplicative groups and unit groups. If sampling is conditioned on invertibility, include the rejection probability and normalization factor. Deterministic post-processing contracts statistical distance but does not imply equality unless separately proved.

## 4. Reduction direction pattern

Write every hardness theorem in operational form:

`SolverForTarget -> SolverForBase`.

Then state the consequence:

`hard(Base) => hard(Target)`.

Reject prose that reverses these arrows.

## 5. Probability-strength pattern

Record the solver promise exactly:

- exact recovery;
- success probability 1 - negl;
- non-negligible advantage over guessing;
- distinguishing advantage;
- statistical closeness.

If a theorem consumes overwhelming success but the hard-problem definition forbids only non-negligible advantage, require a proved amplification theorem before using the theorem as a full hardness reduction.

## 6. Random oracle and QROM pattern

Record for each hash/oracle:
- domain and codomain;
- whether it is an ideal random oracle;
- classical or quantum query access;
- programming/reprogramming points;
- extraction assumptions;
- query bounds.

A classical ROM proof cannot be relabeled QROM by changing a heading.

## 7. Failure-probability pattern

Model decryption/signature failure as an event whenever the final theorem depends on correctness. Record:

`delta = Pr[failure]`.

Track how delta enters the final advantage. If a cited transform requires perfect correctness but the scheme has nonzero failure, verify the exact transform theorem and its allowed failure model.

## 8. Symbolic protocol pattern

When using Tamarin/ProVerif, explicitly state which computational primitives are idealized. Typical objects:
- long-term keys;
- ephemeral keys;
- encryption/decryption equations;
- signatures/verification equations;
- hashes as constructors/functions;
- events for authentication correspondence;
- adversary network control.

Never encode a lattice assumption as a magical symbolic fact and then claim the lattice reduction was verified.

## 9. Formal code generation discipline

Before writing syntax for a tool:
1. identify installed version;
2. inspect local examples or official documentation if syntax is uncertain;
3. generate the smallest compiling skeleton;
4. add definitions incrementally;
5. prove local lemmas before the final theorem;
6. save every run log.

Avoid large one-shot formalizations that make source/model mismatches hard to isolate.

## 10. Publication writing pattern

The final writing module should use this order:

1. Security objective and model.
2. Hardness assumptions and their exact role.
3. Formalized construction and source correspondence.
4. Reduction/game sequence.
5. Tool choice and machine-checked obligations.
6. Result status and remaining assumptions.
7. Limitations: unverified algebra, concrete estimation, model gap, implementation gap.

Use phrases such as:
- "machine-checked under the declared assumptions" for `VERIFIED`;
- "machine-checked conditionally on ..." for `VERIFIED_CONDITIONAL`;
- "not machine-checked in this study" for `UNRUN`;
- "the paper does not provide enough information to formalize ..." for `PAPER_GAP`.
