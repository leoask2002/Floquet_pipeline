---
name: DRAT proof-carrying for the bad-fault formula
description: Non-obvious facts about emitting/checking DRAT UNSAT proofs (cadical + drat-trim) and how to write negative tests that actually fail.
---

# DRAT proof-carrying (bad-fault UNSAT certificate)

Context: the bad-fault distance obligation `¬∃ e: Δe=0 ∧ e∉B ∧ |e|<d` is encoded to CNF and
an exportable **DRAT** UNSAT proof is emitted by cadical and re-checked by drat-trim. Brute force
(GF(2) exhaustion) stays the authoritative decision; DRAT is an independent re-checkable witness.

## Toolchain facts
- `cadical --no-binary <cnf> <proof.drat>` emits a text DRAT proof. `drat-trim <cnf> <proof.drat> -I`
  re-checks; gate acceptance on the line `s VERIFIED`. The **`-I` flag is required** (otherwise
  drat-trim can complain about / mishandle the input).
- Tools live on PATH via nix (cadical 2.1.3, drat-trim). Always degrade gracefully to an
  `UNAVAILABLE`/warning path when absent — do not hard-fail CI on a missing toolchain.

## Writing negative tests that genuinely fail (this is the subtle part)
A DRAT proof is robust to many naive "corruptions" — these do NOT make drat-trim reject:
- **Appending a fresh literal / new clause** to the proof is often trivially RAT, so it still
  VERIFIES. Appending is not a valid corruption.
- **Dropping only the final empty clause** still VERIFIES — drat-trim back-derives the conflict.

Corruptions that DO cause `DRAT_NOT_VERIFIED` (use these in tests):
- **Strip a literal from an existing clause** (changes the clause so the RAT/RUP chain breaks).
- **Truncate the conflict tail** (drop the real conflict-deriving lines, not just the empty clause).
- **Supply a proof for the wrong distance** (e.g. a true-d=2 proof against a claimed d=3): the
  checker re-emits its OWN canonical CNF and the mismatched proof fails to verify, even though
  brute force still certifies the real distance. This is the key isolation test: it shows the DRAT
  gate is independent of the brute-force search.

## Checker design rule (trust model)
The checker must **re-emit its own canonical CNF** from the re-derived `Δ`/`R_B` and run drat-trim
against THAT — never trust a CNF shipped alongside the proof. Otherwise a generator could ship a
self-consistent (CNF, proof) pair for a weaker formula. The certificate carries only the proof text
(`π_d`); the formula is the checker's.

**Why:** "proof-carrying" only means something if the third-party-checkable object is checked
against the obligation the checker itself derives, not against the generator's claim of it.
