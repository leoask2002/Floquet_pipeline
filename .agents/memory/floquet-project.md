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

## KNOWN trust-model gap (checker trusts supplied maps)
**Rule:** `FloquetVerifier` currently takes `cert.maps` (Δ, Λ) and `cert.benign` on trust; it checks
everything *relative to* those supplied maps. To honour "untrusted generator + trusted checker," the
checker must independently recompute Ω, Δ, Θ, Λ from `cert.protocol` + frames + transport (via
`build_spacetime_maps`) and require equality, and record the boundary conventions
(`max_pauli_slot`, `ideal_readout`) as *checked* certificate fields.

**Why:** Otherwise an adversarial generator can supply fabricated Δ/Λ (e.g. Δ=identity) with a
matching `B` and pass every check on a distance-1 schedule. In the current artifact the same trusted
in-process code both builds and certifies, so results are correct — but that silently enlarges the
trusted base and is not enforced by the checker.

**How to apply:** Before claiming the trust model in the manuscript, close this gap and add a
negative test feeding a fabricated-but-self-consistent Δ/Λ/B certificate.
