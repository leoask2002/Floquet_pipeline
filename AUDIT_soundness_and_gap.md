# Soundness & Gap Audit

**Scope.** This is the rigor gate before scaling. It audits the soundness theorem and the
intrinsic spacetime construction, confirms the trusted checker enforces *exactly* the obligation
it claims, exhibits the result with independent verification scripts, and produces a gap map
separating prototype-blocking gaps from future work.

**Add-only.** This task adds two new files — `audit_soundness_checks.py` (independent harness)
and this report — and does **not** modify `proof_carrying_floquet_full_pipeline.py`,
`floquet_spacetime.py`, or the existing test files. Any fixes implied below are scoped to the
prototype task.

**Reproduce.** `python audit_soundness_checks.py` (21/21 checks pass). Cross-checks:
`python test_floquet_spacetime.py`, `python test_bacon_shor_negative.py`,
`python bacon_shor_floquet.py`.

---

## 1. The soundness theorem vs. what the verifier enforces

### 1.1 The theorem (transcript Category D, Theorem D.10)

Given a valid certificate (Definition D.1), with `Δ` the fault→detector map and `Λ` the
fault→logical map, both **assumed correct after verification** (Assumption D.4), and `B = ⟨B⟩`
the certified benign subspace:

```
  ker(Δ) ∩ W_{<d} ⊆ B      ⟹      d_cert := min{|e| : Δe = 0, e ∉ B} ≥ d
                            and    d_det  := min{|e| : Δe = 0, Λe ≠ 0} ≥ d
```

**Proof core (chain of lemmas), each judged against the code:**

| Lemma | Statement | Enforced by the checker? |
|---|---|---|
| D.2 | `S_t` isotropic, rank `n−k` ⟹ k logical qubits preserved | **Yes** — `is_isotropic()` + `RANK_PROFILE_INVALID` (pipeline §7). |
| D.3 | Valid logical frame ⟹ symplectic basis of `S_t^⊥/S_t` | **Yes** — `INVALID_LOGICAL_FRAME` via `L.is_valid_for(S)`. |
| D.4/D.5 | Transport witnesses ⟹ canonical logical transport; period action `A ∈ Sp(2k)` | **Partial** — `TRANSPORT_COMMUTATION`/`TRANSPORT_EQUALITY` enforced; `A` only checked **if supplied** (`A_SHAPE`, `A_NOT_SYMPLECTIC`, `PERIOD_ACTION_MISMATCH`). Bacon-Shor supplies no `A`. |
| D.7 | `ΔB^T = 0 ∧ ΛB^T = 0` ⟹ `B ⊆ ker Δ ∩ ker Λ` (benign harmless) | **Yes** — `BENIGN_DETECTED`, `BENIGN_LOGICAL`. |
| D.8 | `BR_B^T=0 ∧ rank(R_B)=N−rank(B)` ⟹ `ker R_B = B` | **Yes** — `RB_INVALID` via `validate_parity_check()`. |
| D.9 | UNSAT of `(|e|<d ∧ Δe=0 ∧ R_B e ≠ 0)` ⟹ `ker Δ ∩ W_{<d} ⊆ B` | **Yes** — `bad_fault_for_claimed_distance` brute force (+ optional z3); `DISTANCE_COUNTEREXAMPLE` on any witness. |
| D.12 | correction up to `⌊(d−1)/2⌋` by min-weight decoding | **Not implemented** (no decoder object); it is a mathematical corollary of D.10, not a separate checker obligation. |

### 1.2 Does the checker prove *exactly* the obligation — no weaker, no stronger?

**Confirmed.** The verifier's distance gate is `bad_fault_for_claimed_distance(maps, benign, d)`,
which searches for `e` with `|e| ≤ d−1`, `Δe = 0`, `e ∉ B`, and accepts iff none exists. This is
**literally** the contrapositive of `ker Δ ∩ W_{<d} ⊆ B` — the exact statement of Lemma D.9.

The harness independently confirms tightness on Bacon-Shor (`audit_obligation_is_exact`):

- **Not weaker:** an independent exhaustive search finds **no** undetected non-benign fault of
  weight `< 3` (matches the verifier's `UNSAT_BY_EXHAUSTION`).
- **Not stronger:** an undetected non-benign fault of weight **exactly 3** exists
  (`detector_logical_distance = 3`), so the checker does **not** silently over-claim `d > 3`.

### 1.3 The gap between the *proved* statement and the *claimed* one

The theorem is sound **only relative to Assumption D.4** — that the supplied `Δ` and `Λ` are the
true maps. The transcript states the checker must "either recompute them or verify proof objects
for them."

> **Status: this gap is now CLOSED in the core checker.** When a certificate sets
> `spacetime_maps = True`, `FloquetVerifier` independently recomputes `Δ, Θ, Λ` from
> `cert.protocol` + frames + transport (via `build_spacetime_maps`) under the certificate's
> declared boundary closure and requires *exact* GF(2) equality, failing
> `DELTA_NOT_DERIVED_FROM_SCHEDULE` / `LAMBDA_NOT_DERIVED_FROM_SCHEDULE` otherwise. The closure
> fields (`max_pauli_slot`, `ideal_readout`) are themselves validated against the schedule
> (`CLOSURE_PAULI_SLOT_UNSOUND`, `CLOSURE_READOUT_NOT_IDEAL`), since a closure that *shrinks* the
> fault model could inflate distance. The harness confirms the closed behavior
> (`audit_documented_trust_gap`): the fabricated `Δ = 0`, `Λ = 0`, `B = full space` certificate on
> the genuine Bacon-Shor protocol — which a map-trusting checker would **accept** — is now
> **REJECTED** with `DELTA_/LAMBDA_NOT_DERIVED_FROM_SCHEDULE` and `maps_verified = False`.
> *(This audit originally flagged the gap as open and prototype-blocking; it was subsequently
> closed in the core checker, and this report and the harness are updated to the closed state.)*
> Caveat: gating on `spacetime_maps` is generator-controlled, so an accept must be read via
> `results["maps_verified"]`, not a bare `accepted = True` (static `FaultModel` demos with no
> spacetime builder still accept with a `MAPS_TAKEN_ON_TRUST` warning).

A secondary semantic gap: with the operative `B = B_max = ker Δ ∩ ker Λ`, the obligation
`ΛB^T = 0` is **tautological**, so `benign_quotient(B_max) ≡ detector_logical_distance` by
construction. This is non-circular (all real work is in the *intrinsic derivation* of `Λ_total`
incl. `Θ`, and in the separate low-weight UNSAT) but **must be stated plainly** in the
manuscript, or a reviewer will read the benign check as circular.

---

## 2. The intrinsic spacetime construction

Each object is judged correct or flagged. Independent re-derivations live in
`audit_soundness_checks.py`.

| Object | Definition (code) | Verdict |
|---|---|---|
| `Ω` (fault→record) | record `r` flips under Pauli fault `f` iff `f` anticommutes with the measured generator of `r` and `record_layer[r] ≥ slot(f)`; measflip faults flip their own record | **Correct.** Independently re-derived from anticommutation (triple loop over `λ`) and found bit-for-bit equal to `build_omega()` (`audit_detector_reproduction`). |
| `D` (record→detector) | a measured generator already determined by known augmented stabilizers emits a detector `= predicted record functional XOR new record unit` | **Correct.** Reproduces the hand-built repetition-code detector map (phase-2 test); detectors annihilate stabilizer-insertion faults (`Δ·B_stab^T = 0`). |
| `Δ = D·Ω` | matrix product over GF(2) | **Correct.** Independently reproduced (`audit_detector_reproduction`). |
| `Θ` (record-dependence of logical readout) | `Θ[i] = Σ_t (C_t[i]·ρ_t + Q_t[i]·ρ_{t+1})` | **Correct, but not exercised by the headline target.** See §3.2 — `Θ ≡ 0` on Bacon-Shor; nonzero and material on the 3-qubit toy. |
| `Λ_total` | residual-Pauli pairing `λ(L_final, P(e))` plus `Θ·Ω` | **Correct.** Equals pauli-only `Λ` on Bacon-Shor (because `Θ=0`); differs on the toy by 9 columns. |
| `B_stab` | span of "insert `s ∈ S_t` at slot `t`" data-only faults | **Correct but structurally incomplete.** `B_stab ⊆ B_max` (rank 40 ⊆ 141); cannot span measurement-redundancy ("measflip-gauge") faults, so its quotient under-counts (2, not 3). |
| `B_max = ker Δ ∩ ker Λ` | nullspace intersection | **Correct** as the largest defensible benign space; this is the operative `B`. |

---

## 3. The four flagged correctness points

Each is **confirmed** or **refuted** with reasoning and an executable witness.

### 3.1 (1) Time-boundary closure — **CONFIRMED, and shown load-bearing**

The schedule must be unrolled with an ideal initial `S_init` **and** an ideal final readout, plus
a cap forbidding Pauli faults in the post-readout slot (`max_pauli_slot = L−1`, `ideal_readout`).
Two closures are independently necessary:

- Without an ideal final readout, a data error just before readout is masked by a measflip → a
  spurious weight-2 logical fault.
- Without the post-readout Pauli cap, a post-readout logical Pauli is undetected (no future
  detectors) and harmful → a spurious weight-1 fault.

`audit_time_boundary_closure` shows: unsealed → `detector_logical_distance = 1`; sealed →
`= 3`; and the verifier **rejects** the unsealed `d=3` claim with `DISTANCE_COUNTEREXAMPLE`
(also covered by the existing `test_bacon_shor_negative.py`). **The certified distance is
therefore conditional on ideal time-boundary closure** and must be scoped that way.

### 3.2 (2) The Θ term — **CONFIRMED correct; FLAGGED as not exercised by Bacon-Shor**

The logical readout depends on measurement records through the transport, not only on the residual
Pauli. Omitting `Θ` would misclassify harmful measflip faults as benign. The implementation
derives `Θ` from the transport witnesses `(C_t, Q_t)` and record functionals `ρ_t`, which is the
correct formula.

**Finding:** on the Bacon-Shor target `Θ ≡ 0` (rank 0), so `Λ_total` equals the pauli-only `Λ`
and the Θ path is **not exercised** by the headline example. On the 3-qubit toy `Θ` has rank 1,
`Θ·Ω ≠ 0`, and `Λ_total` differs from the pauli-only `Λ` on **9 fault columns** — i.e. dropping
`Θ` there *would* be unsound. The Θ implementation is thus correct and demonstrably load-bearing,
but **the flagship demonstration does not test it.** Recommended future work: a worked example
whose certified distance actually depends on `Θ` (prototype/examples task).

### 3.3 (3) Y is its own weight-1 column — **CONFIRMED**

`SpacetimeFaultModel` enumerates `X, Y, Z` each as a distinct weight-1 column.
`audit_y_is_own_column` confirms the three columns are distinct and `sig(Y) = sig(X) XOR sig(Z)`
in `Ω`, while `Y` occupies a single column of Hamming weight 1 — so distance counting cannot
inflate a single `Y` to weight 2 (which would over-certify distance).

### 3.4 (4) GF(2) sign neglect is safe — **CONFIRMED**

`Δ` and `Λ` measure record/logical **flips** relative to the fault-free reference run, so
measurement signs drop and the maps are **linear** (not affine). `audit_linearity` confirms
`Δ(0)=0`, `Λ(0)=0`, and additivity `f(a⊕b)=f(a)⊕f(b)` over 64 random pairs — the property the
flip-vector arithmetic of the soundness proof relies on.

---

## 4. Gap map (Categories A–H and certificate fields)

`FloquetCert_S = (n, T, k, S_t, M_t, L_t, Γ, A, w, η_t, D, Δ, Λ, F, B, R_B, d, π_d)`

### 4.1 Categories

| Cat | Element | Status | What is left / extra needed |
|---|---|---|---|
| A | Binary-symplectic foundation, stabilizer update `S' = (S∩M^⊥)+M` | **Implemented** | — (verified isotropy/rank). |
| B | Logical-frame transport `S_t^⊥/S_t ≅ S_{t+1}^⊥/S_{t+1}` | **Implemented** | — (linear transport-witness solver). |
| C | Certificate object (fields below) | **Partial** | Bounded-inference `η_t`, period action `A` (optional); UNSAT artifact `π_d` now emitted/verified (DRAT, §E). |
| D | Soundness theorem + checker | **Implemented** | Assumption D.4 now enforced (checker re-derives `Δ/Λ` and validates closure fields, §1.3); decoder corollary D.12 not realized. |
| E | SAT/SMT encoding + **proof artifacts** | **Implemented** | z3 SAT/UNSAT works; **exportable DRAT UNSAT artifact** now emitted (`drat_artifact.py`) and independently re-checked by `drat-trim` against the checker's re-emitted CNF (`UNSAT_DRAT_VERIFIED`). Lean deferred. |
| F | Checker / **synthesis** | **Partial** | Checker complete; **no enumeration / CEGIS synthesis loop**. |
| G | Worked examples | **Partial** | Bacon-Shor (nontrivial) + negative schedule + Θ-material n=4 [[4,1,2]] example (`theta_toy_floquet.py`, true d=1 < Θ-blind d=2) done; **static-stabilizer reduction `ker Δ/B → S^⊥/S` still missing**. |
| H | Prototype implementation | **Implemented** | Runs small examples end-to-end; not scaled. |

### 4.2 Certificate fields

| Field | Meaning | Status |
|---|---|---|
| `n, T, k` | qubits, period, logical count | **Implemented** (rank profile enforces `k`). |
| `S_t` | instantaneous stabilizers | **Implemented** (isotropy + rank checked). |
| `M_t` | measurement layers | **Implemented** (isotropy checked). |
| `L_t` | logical frames | **Implemented** (`is_valid_for`). |
| `Γ` (`C_t,Q_t`) | transport witnesses | **Implemented** (commutation + equality). |
| `A` | period logical action | **Partial** (checked only if supplied; not supplied for Bacon-Shor). |
| `w` | fault weight function | **Partial** (Hamming only; weighted version deferred). |
| `η_t` | bounded-inference witnesses | **Missing** (Lemma D.6 not checked; assumed by Blackwell–Haah link). |
| `D, Δ, Λ` | detector/logical maps | **Implemented and re-derived** (checker recomputes & checks equality when `spacetime_maps=True`, §1.3). |
| `F` | finite fault model | **Implemented** (`SpacetimeFaultModel`). |
| `B, R_B` | benign subspace + parity check | **Implemented** (`validate_parity_check`). |
| `d` | claimed distance | **Implemented**. |
| `π_d` | UNSAT proof artifact | **Implemented** (DRAT text in `FloquetCertificate.pi_d`; checker re-emits its own CNF and re-runs `drat-trim`, gating on `s VERIFIED`). |

---

## 5. Prototype-blocking gaps vs. future work

**Resolved since the original audit (was prototype-blocking):**

0. **Trust-model re-derivation (Assumption D.4) — CLOSED.** The checker now recomputes
   `Ω, Δ, Θ, Λ` from `cert.protocol` + frames + transport (when `spacetime_maps=True`), requires
   exact GF(2) equality, and validates `max_pauli_slot` / `ideal_readout` as checked fields. The
   headline "untrusted generator + trusted checker" claim is now honored for spacetime
   certificates. (§1.3; `audit_documented_trust_gap`.)

**Still to address before claiming the prototype:**

1. **State the `B = B_max` tautology explicitly** and locate the real content in the intrinsic
   `Λ_total` derivation + the low-weight UNSAT, so the benign check does not read as circular.
   (§1.3.)
2. **Scope the distance as conditional on ideal time-boundary closure.** (§3.1.)

**Resolved since the original audit (was future work):**

- **Machine-checkable UNSAT artifact `π_d` — CLOSED (Category E).** `drat_artifact.py` emits an
  exportable DRAT UNSAT certificate for the bad-fault CNF; the checker re-emits its own canonical CNF
  and re-runs `drat-trim`, gating on `s VERIFIED`. Negative tests in `test_drat_artifact.py`. Lean
  remains future work.
- **A worked example that actually exercises `Θ` — CLOSED (Category G).** The n=4 [[4,1,2]]
  `theta_toy_floquet.py` target has time-dependent `S_t`, `Θ`≠0 and load-bearing (true d=1 < Θ-blind
  d=2). Negative tests in `test_theta_negative.py`.

**Legitimate future work (not prototype-blocking):**

- Lean (or other proof-assistant) certificate for the bad-fault obligation, beyond DRAT — Category E.
- A static-stabilizer reduction example `ker Δ/B → S^⊥/S` — Category G.
- Bounded-inference witnesses `η_t` (Lemma D.6) for the Blackwell–Haah completeness link, and
  supplying/checking the period action `A` for Bacon-Shor — Categories C/D.
- Synthesis / CEGIS loop and weighted fault model `w` — Categories F / certificate `w`.
- Decoder-corollary realization (D.12) and completeness vs. Blackwell–Haah `B = B_BH` (D.15/D.17).

> Note on overlap: SOTA/novelty positioning and the end-to-end prototype/results are owned by the
> two sibling tasks; this report only flags the gaps, it does not implement them.

---

## 6. Bottom line

The construction (`Ω, D, Δ, Θ, Λ_total, B_stab, B_max`) is **mathematically correct** and the
checker enforces **exactly** `ker Δ ∩ W_{<d} ⊆ B`. The headline phenomenon holds and is tight:
`naive_kernel = 2 < benign_quotient(B_max) = detector_logical = 3`, UNSAT below 3 by brute force
and z3, verifier ACCEPTS. The four flagged correctness points are all confirmed, with two honest
caveats: the **Θ term is correct but unexercised by Bacon-Shor**, and the certified distance is
**conditional on ideal time-boundary closure**. The trust-model gap that this audit originally
flagged as blocking — the checker trusting the supplied `Δ/Λ/B` — has since been **closed**: the
checker now re-derives the maps from the schedule and validates the closure fields, and the
harness confirms a fabricated certificate is rejected. The remaining items (state the `B = B_max`
tautology plainly; scope the distance to ideal time-boundary closure) are documentation/scoping,
not soundness holes.
