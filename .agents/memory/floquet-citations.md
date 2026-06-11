---
name: Floquet project — verified prior-art citations
description: arXiv IDs/authors for the SOTA the novelty claim is positioned against (verified June 2026).
---

# Verified prior art (for attribution in the manuscript)

Confirmed against arXiv during the SOTA & Novelty audit. Use these exact attributions; the
project's novelty must NOT overlap rows marked NOT-NOVEL in `sota_novelty_audit.md`.

- **Blackwell–Haah**, "The code distance of Floquet codes," arXiv:2510.05549 (2025). *Closest prior
  art* — owns the Floquet distance definition (min-weight undetectable non-benign spacetime error;
  benign = binary subspace generalizing stabilizers). Claim NO novelty on the definition.
- **Hastings–Haah**, dynamically generated logical qubits / honeycomb code, arXiv:2107.02194 (2021).
  Owns the Floquet code family.
- **Fu–Gottesman**, "Error Correction in Dynamical Codes," arXiv:2403.04163 (Quantum 2025). Owns
  dynamical-code distance / syndrome accessibility / bounded inference framing.
- **Derks, Townsend-Teague, Burchards, Eisert**, "Designing fault-tolerant circuits using detector
  error models," arXiv:2407.13826 (Quantum 9:1905, 2025). Owns the DEM (Δ/Λ) circuit-level language.
- **Gidney, Stim**, arXiv:2103.02202 (2021). Untrusted DEM generator in our architecture.
- **Higgott–Gidney, sparse blossom / PyMatching**, arXiv:2303.15933 (2023). MWPM decoding —
  orthogonal to exact distance certification.
- **Lean-QEC**, "End-to-End Formalization of Quantum Error Correction," arXiv:2605.16523 (2026).
  Sharpest comparison — SAT-backed machine-checked distance certs for STATIC stabilizer codes;
  motivates the "trust gap." Our delta = lifting this to the spacetime quotient ker Δ / B.
- **Veri-QEC**, "Efficient Formal Verification of Quantum Error Correcting Programs," arXiv:2504.07732.
- **Rodatz–Poór–Kissinger**, "Fault Tolerance by Construction," arXiv:2506.17181 (2025). Adjacent —
  ZX/rewrite "by construction" vs. our algebraic proof-carrying certificate. MUST be contrasted.
  (NB: third author is Boldizsár **Poór**, NOT Peham — easy to misattribute; first arXiv = 2025.)

**Headline contribution (defensible):** proof-carrying bridge — lift SAT-backed machine-checked
distance certification from static S⊥/S (Lean-QEC) to the Floquet spacetime quotient ker Δ / B
(Blackwell–Haah distance), with a checker that re-derives Δ,Λ,B from the schedule. Novelty is the
integration, NOT the distance, the fault model, or the decoder.
