# Hash-based signature decomposition

Use the **exact target edition and parameter set** throughout. XMSS (including XMSS^MT where specified), LMS/HSS, SPHINCS+, and standardized SLH-DSA are distinct constructions; never transfer an equation, security claim, address encoding, or parameter value between them by name alone. These signatures do not rest on lattice/SIS/LWE assumptions. Inventory the public specification, exact code revision, test vectors, deployment profile, and every source anchor before evaluating a target.

| Layer | Facts to extract, with specification section/page and implementation line |
|---|---|
| Interface and encoding | KeyGen/Sign/Verify, public-key root and seed(s), private seeds and state, message/context/prehash input, signature layout and parser lengths; canonical integer, byte, index, tree, and parameter identifiers. Distinguish pure and prehash SLH-DSA interfaces and any nonstandard application prehash. |
| Primitive calls | Each PRF, message digest, chain function, tree/tweakable hash, masks, XOF, and randomizer: precise construction, digest/output lengths, input order, domain tag/address, and keyed vs unkeyed use. Record the claimed property for each role rather than calling everything a generic collision-resistant hash. |
| One-time and few-time layer | XMSS/SPHINCS+/SLH-DSA WOTS+: base-`w` digits and checksum, per-chain secret generation, direction/step count, public-key compression and exposed signature-chain values. LMS uses **LM-OTS**, with its own checksum/chains, identifiers and encoding; do not call it WOTS+. SPHINCS+/SLH-DSA FORS: selected leaf indices, revealed secret values, authentication paths, tree roots and public-key compression; distinguish its few-time exposure model from WOTS+ one-time signing. |
| Merkle layer | Leaf derivation and compression, ordered left/right child hashing, authentication path and root reconstruction, tree height, index-to-leaf mapping, cross-layer root signing, and top public root. XMSS/HSS stateful leaf consumption and subordinate trees differ from stateless hypertree selection. |
| Randomness and address | Signature randomizer/optrand, deterministic or hedged mode when defined, message digest to indices, address type, layer/tree/leaf, chain/step and hash/tree height/index, seed and key scope; byte widths and serialization. Check nonce/seed reuse and address collisions, including truncation/wraparound and cross-protocol use. |
| Stateful lifecycle | XMSS and LMS/HSS private key state (next unused leaf and all subordinate state), maximum signatures, atomic durable update, locking, rollback/backup/cloning and crash recovery. Define whether state is committed before releasing a signature; do not assume an API guarantees atomicity. |
| Threat/game | Exact EUF-CMA or other source-stated notion, classical or quantum random-oracle/model assumptions, number of signatures, public keys and hash queries, adversary interface, success probability and claimed security level. |

Two canonical traces (fill in scheme-specific calls, not generic replacements):

```text
stateful: (seed, unused index/state) -> LM-OTS or WOTS+ signature at index
          -> leaf + ordered authentication path -> certified root
          -> durable next-state transition; verifier reconstructs target public root
stateless: (secret seeds, public seeds, M, randomizer) -> message digest
           -> FORS secret leaves + paths -> FORS root/public key
           -> WOTS+ signatures and paths at hypertree layers -> public root
```

For each potentially forged signature record the **target public key**, target message, exact verification algorithm and encoding, all signing-query transcripts, and whether the message was previously signed. For key compromise distinguish recovery of the original secret seed/state, an equivalent signer for the *same untouched target public key*, and a limited ability to sign one or several messages. Generating a fresh key pair or replaying an authorized signature is not a target-key break. Successful root reconstruction on toy parameters proves only the reduced example.

Primary background pointers and version policy: [sources.md](<sources.md>). Attack objectives: [attack-checklist.md](<attack-checklist.md>).
