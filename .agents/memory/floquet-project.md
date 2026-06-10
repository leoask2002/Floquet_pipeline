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
