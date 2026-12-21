# Three priority tracks / 三优先轨攻击清单

Per exact version **and** parameter set, list hypotheses, applicable or excluded with reasons, source anchor, adversary resources, output predicate, experiments (including negative runs) and residual work. An attack on a relation, a proof protocol or a concrete signing implementation may have different games and scopes; never turn one into another without an explicit reduction or accepted target signature.

## 1. `KEY_FORGERY` — target-key signing capability

- Target instance `pk` is fixed by honest key generation; specify whether recovery means exact witness, equivalent witness `R(pk,w')`, or a reusable equivalent signing capability. Verify signing oracle and public input restrictions.
- Evaluate **actual** relation-solving paths: symmetric-circuit/key recovery where that is the relation; decoding where justified; polynomial system solving only for a source-backed polynomial relation; structural weaknesses, biased key generation and alternative witnesses. A relation witness for a random/chosen instance is not recovery against the target distribution.
- Examine leakage of shares, preprocessing, random tapes, seed-tree nodes, correlated views, repeated signing randomness, resets/abort, faults or side channels. Transcript extraction requires its precise independent challenge/view conditions; an isolated valid opening does not yield a witness. Distinguish implementation key exposure from design-level extraction.
- Include full-size witness verification or an independently checked target-key signing capability for a demonstrated result. A toy solver, arbitrary registered public key, simulator access or partial witness is not enough.

## 2. `SIGNATURE_FORGERY` — target verifier and claimed game

- **EUF-CMA:** generate a signature on a message absent from signing queries and show the untouched verifier accepts under the fixed target public key. **SUF-CMA:** only if claimed, test an unreturned signature/message pair, including a different signature on an already signed message if game permits. Record exact oracle history and exclusion conditions.
- Test commitment equivocation/collisions, hidden-view consistency, incorrectly checked gate outputs and overlap, challenge bias/nonuniform parsing, repeated/malleable commitments, wrong number/order of opened rounds, transcript truncation, noncanonical encodings and verifier disagreement.
- Test Fiat–Shamir binding of message, context/domain, key, parameter set, commitments, first-round messages and abort flags; seed-tree path authentication, seed reuse across domains, leaf reconstruction, random-tape separation, salt/repetition reuse and selective abort/rejection sampling bias.
- Distinguish honest signer failure, denial of service, invalid signature accepted under malformed or attacker-chosen key, one transcript passing a local checker and actual EUF/SUF success. Record each query and untouched acceptance trace; severity follows demonstrated scope and cost.

## 3. `SECURITY_STRENGTH` — comparable attack paths

For every applicable path give lower-level target, input distribution, success event, work and memory unit, query budget, classical/quantum access model and verified tool inputs. Consider relation attacks, proof soundness/knowledge error with concrete challenge distribution, commitment/hash binding and hiding where needed, FS/ROM/QROM and multi-target effects, implementation faults where attacker model permits. Compare only after converting costs under explicitly justified assumptions. There is **no** universal MPCitH rounds-to-bits equation. Numeric claims derived from source-author tables alone, synthetic scripts or an unrelated estimator remain unconfirmed.

Three attack classes are not three report categories: describe design weaknesses as `DESIGN-*`, failures of a stated theorem/reduction as `PROOF-*`, and actual implementation defects as `CODE-*`. A missing proof step can be `PROOF-*` with a narrow evidentiary conclusion, but not a demonstrated forgery. A weak design assumption may need both a proof discussion and a design finding, each with distinct claims and anchors.
