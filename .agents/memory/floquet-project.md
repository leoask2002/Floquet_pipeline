---
name: Floquet proof-carrying project — strategic framing
description: Where the project intent lives and how to position novelty vs prior art.
---

# Proof-Carrying Synthesis of Fault-Tolerant Floquet QEC Protocols

## Where intent is defined
The authoritative design discussion (Categories A–G, the `FloquetCert` certificate tuple, the
soundness theorem D.x, SOTA survey) lives in the attached transcript file under
`attached_assets/` — NOT in the code. The code is a scaffold that implements only part of it.

## Novelty positioning (decision-shaping)
**Rule:** The contribution to claim is the *proof-carrying architecture* — an untrusted
generator + a small trusted checker that emits a machine-checkable certificate that
`ker(Delta) ∩ W_{<d} ⊆ B` — plus making the **benign quotient `ker(Delta)/B`** an explicitly
certified object, and (optionally) CEGIS synthesis of schedules whose certificates pass.

**Why:** Blackwell–Haah already *define* Floquet code distance via minimum-weight undetectable
*non-benign* spacetime errors, and Fu–Gottesman already formalize dynamical-code distance. So a
paper that merely re-states "Floquet distance = min non-benign undetectable weight" has no
delta. The defensible delta is: (1) a *certificate object* + *trusted checker* with UNSAT proof
artifacts (DRAT/LRAT, eventually Lean), (2) demonstrating the quotient matters on real codes
(naive `ker Delta` is too pessimistic vs `ker Delta / B`), (3) reproducible artifact.

**How to apply:** Whenever scoping experiments or theorems, ask "does this strengthen the
checker/certificate/quotient story, or does it just re-derive a known distance?" Prefer the
former. The benign subspace `B` must be *derived intrinsically* (Blackwell–Haah generators),
not hand-supplied, or the soundness claim is circular.

## Operative benign space: use B_max, not B_stab
**Rule:** The certificate's operative benign space is `B_max = ker(Delta) ∩ ker(Lambda)` (the
"undetected-but-harmless" space). `B_stab` (data-only stabilizer insertions) is reported only as
a sound-but-incomplete *structured witness* (`B_stab ⊆ B_max`).

**Why:** `B_stab` is *structurally* incapable of spanning measurement-redundancy ("measflip-gauge")
faults, so its quotient distance under-counts (gave 2, not the true 3). `B_max` is the manuscript's
actual benign definition. Under `B = B_max`, `benign_quotient(B_max) ≡ detector_logical_distance`
by construction, so the verifier's `B ⊆ ker Δ ∩ ker Λ` obligation is tautological and ALL the real
work lives in (a) the intrinsic derivation of `Lambda_total` incl. the `Theta` record-dependence and
(b) the separate low-weight bad-fault UNSAT (brute + z3). This is non-circular but must be stated
plainly in the writeup.

**How to apply:** Headline result = `naive_kernel (2) < benign_quotient(B_max) = detector_logical (3)`.
Report `B_stab`'s incompleteness as a finding, not a bug.

## Time-boundary soundness needs TWO closures
**Rule:** A finite memory experiment is only sound with (1) an *ideal/noiseless* final readout
(readout records carry no measurement-flip faults) and (2) a cap forbidding Pauli faults in the
post-readout slot (`max_pauli_slot = L-1`).

**Why:** Without (1), a data error just before readout flips a readout record and gets masked by a
measflip → spurious weight-2 logical fault. Without (2), a post-readout logical Pauli is undetected
(no future detectors) and harmful → spurious weight-1 fault. Removing either closure is detected by
the negative test (weight-1 `DISTANCE_COUNTEREXAMPLE`). The certified distance is therefore
*conditional on ideal time-boundary closure* — scope it that way.

## Trust-model gap CLOSED (checker re-derives maps from schedule)
**Rule:** A certificate that sets `spacetime_maps=True` triggers the checker to independently
recompute Δ, Θ, Λ from `cert.protocol` + frames + transport (via `build_spacetime_maps`) under the
certificate's declared boundary closure (`max_pauli_slot`, `ideal_readout` are now *checked*
fields) and require *exact* GF(2) equality (fails `DELTA_/LAMBDA_NOT_DERIVED_FROM_SCHEDULE`).
Recomputation is GATED on `spacetime_maps` so static `FaultModel`-based demos (no spacetime builder)
stay valid. Only Δ/Λ need recomputing — frames/transport are already validated and the schedule
(`cert.protocol`) is the trusted input; `B` need not be recomputed.

**Why:** Otherwise an adversarial generator supplies fabricated Δ/Λ (e.g. Λ=0) with a matching
`B=ker(Δ)` and passes every map-relative check on a low-distance schedule. Covered by
`test_fabricated_maps_rejected_by_recomputation` (accepted when map-trusting, rejected when trusted).

**Closure fields are ALSO untrusted.** Re-deriving Δ/Λ is not enough: the generator-declared
boundary closure (`max_pauli_slot`, `ideal_readout`) can SHRINK the fault model so honest maps under
that shrunk model certify an inflated distance. The checker must validate the closure against the
schedule: reject `max_pauli_slot < L-1` (`CLOSURE_PAULI_SLOT_UNSOUND` — None/≥L-1 only ADD faults so
are safe; <L-1 drops real faults), and require the final layer's rowspace ⊇ pre-readout ISG when
`ideal_readout=True` (`CLOSURE_READOUT_NOT_IDEAL`). Soundness asymmetry: a closure that enlarges the
fault set can only LOWER distance (safe); one that shrinks it can INFLATE distance (must reject).
Covered by `test_truncated_pauli_slot_closure_rejected`.

**Verified-vs-trusted signal.** Gating on `spacetime_maps` is itself generator-controlled, so an
accept must say WHICH it is: the report sets `results["maps_verified"]`, and when maps are supplied
without `spacetime_maps=True` it warns `MAPS_TAKEN_ON_TRUST` (warning, not failure — static demos
still accept). Never read a bare `accepted=True` as "maps verified"; check `maps_verified`.

**How to apply (pitfall):** The maps and the checker's recomputation MUST share ONE source of
truth for the measurement matrices. `MeasurementLayer.__post_init__` canonicalises each layer via
`rowspace_basis`, and detectors are *record-basis-dependent* — so build the spacetime schedule from
`protocol.layers[t].measurements` (canonical), NOT from the raw matrices. Building from raw matrices
gives a different record basis → different Δ rowspace → spurious `DELTA_NOT_DERIVED_FROM_SCHEDULE`.

## Theta is unexercised by Bacon-Shor (exercised by the 3-qubit toy)
**Rule:** On the 3x3 Bacon-Shor target `Theta == 0` (rank 0), so `Lambda_total` equals the
pure residual-Pauli `Lambda` and the Theta record-dependence path is NOT exercised there. The
`make_three_qubit_floquet_toy` example DOES exercise it (Theta rank 1, `Theta·Omega != 0`,
`Lambda_total` differs from pauli-only on ~9 fault columns).

**Why:** The flagged "Theta term" correctness point is implemented and correct, but the flagship
demonstration gives no empirical evidence it works — a reviewer asking "where does Theta matter?"
has only the toy. A worked example whose certified distance depends on Theta is needed for
credibility.

**How to apply:** When building examples, don't cite Bacon-Shor as Theta evidence; use the toy or
construct a Theta-material schedule.

## Keep point-in-time audit docs consistent with later closures
**Rule:** `sota_novelty_audit.md` and `AUDIT_soundness_and_gap.md` are written at a moment in time and
flag open risks (R1–R7). When later work CLOSES one, reconcile that doc too — a dated status banner up
top plus an inline `[CLOSED]`/`[DONE]` on the specific risk and any matrix rows/verdicts that asserted
it was open.

**Why:** `PROJECT_STATUS.md` §0 asserts "every document is current and consistent"; a stale audit that
still calls a closed gap "the existential risk" directly contradicts it, and a careful referee (or the
architect review) catches the contradiction immediately. Happened with R1 (trust-model) after it was
closed: the SOTA audit still read "today it trusts them" / "pending".

**How to apply:** After closing any flagged gap, grep the audit docs for that risk ID and for the
phrasing that framed it as open, and update all of it — not just the headline section.

## Soundness obligation is enforced EXACTLY (audited)
**Rule:** The verifier's `bad_fault_for_claimed_distance` is literally the contrapositive of
`ker Delta ∩ W_{<d} ⊆ B` (Lemma D.9). On Bacon-Shor it is tight: no bad fault of weight <3 AND a
bad fault of weight exactly 3 exists, so the checker is neither weaker nor stronger than claimed.
Independent harness: `audit_soundness_checks.py` (21 checks). Report: `AUDIT_soundness_and_gap.md`.
