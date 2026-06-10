# Proof-Carrying Synthesis of Fault-Tolerant Floquet QEC Protocols

## Project overview
Research artifact for a manuscript on **proof-carrying certification (and, optionally, synthesis)
of finite Floquet quantum error-correcting protocols**.

Central mathematical move: replace the static stabilizer quotient `S^perp / S` with the
**Floquet spacetime quotient `ker(Delta) / B`**, where:
- `Delta` : fault patterns -> detector events (detector error model, linear over GF(2))
- `B`     : certified *benign* spacetime-fault subspace (undetected-but-harmless faults)

Central certificate condition (the soundness obligation the checker proves):
```
ker(Delta) ∩ W_{<d} ⊆ B      i.e.   no e with |e| < d, Delta·e = 0, e ∉ B
```

Trust model: **untrusted generator + trusted checker**. A generator (heuristics, SAT/SMT,
Stim, ML, or manual) proposes a schedule + certificate; a small trusted checker verifies exact
GF(2) obligations (stabilizer updates, logical-frame transport, benign soundness, UNSAT of the
low-weight bad-fault formula).

## Current state
- `proof_carrying_floquet_full_pipeline.py` — core scaffold (~1800 lines): GF(2) algebra,
  binary-symplectic Pauli, stabilizer/measurement-layer updates `S' = (S ∩ M^perp) + M`,
  logical-frame transport witnesses, fault/detector/logical maps, benign subspace, brute-force
  (+ optional z3) distance engines, `FloquetCertificate` + `FloquetVerifier`.
- `floquet_spacetime.py` — intrinsic spacetime construction: builds `Omega` (anticommutation
  record-flips), `Delta = D·Omega` (detector error model), `Lambda_total` (residual logical
  pairing incl. `Theta` record-dependence), `B_stab` (data-only stabilizer insertions),
  `B_max = ker(Delta) ∩ ker(Lambda)`. Supports `max_pauli_slot` + `ideal_readout` boundary
  closures and linear (Gaussian) transport witnesses.
- `bacon_shor_floquet.py` — FIRST certification target: 3×3 Floquetified Bacon–Shor.
  RESULT (periods=2, n=9, L=5, N=159 faults, 32 records, 16 detectors):
  `naive_kernel = 2 < benign_quotient(B_max) = detector_logical = 3`; low-weight bad-fault is
  UNSAT by brute force AND z3; verifier ACCEPTS at claimed_distance=3. `B_stab` (rank 40) ⊆
  `B_max` (rank 141) reported as a sound-but-incomplete structured witness.
- Tests: `test_floquet_spacetime.py` (4 phase tests) + `test_bacon_shor_negative.py` (6 soundness
  tests: corrupt Δ / benign / transport / logical-frame, and an unsealed-boundary weight-1 fault —
  all correctly rejected; baseline accepts).
- `test_results/bacon_shor_floquet.json` — committed certification artifact (regenerate by running
  `python bacon_shor_floquet.py`).
- `proof_carrying_floquet_README.md`, `proof_carrying_floquet_requirements.txt`.
- `attached_assets/Pasted-...txt` — full design transcript (Categories A–G, certificate object,
  soundness theorem, SOTA references). Authoritative source of project intent.

## Known open item (trust model)
- `FloquetVerifier` currently trusts the generator-supplied `Delta`/`Lambda`/`B`; it does NOT yet
  re-derive them from the schedule. To fully honour "untrusted generator + trusted checker," the
  checker must recompute the intrinsic maps from `cert.protocol`+frames+transport and require
  equality, and record `max_pauli_slot`/`ideal_readout` as checked fields. See
  `.agents/memory/floquet-project.md`. The current artifact is still correct because the same
  trusted in-process code both builds and certifies.

## Key references (literature basis)
Hastings–Haah (dynamically generated logical qubits); Blackwell–Haah (Floquet code distance via
non-benign undetectable spacetime errors — closest prior art); Fu–Gottesman (dynamical-code
distance / syndrome accessibility); Derks et al. (detector error models); Gidney (Stim);
Higgott–Gidney (sparse blossom / PyMatching); Lean-QEC / Veri-QEC / VOQC (machine-checked QEC).

## Environment notes
- Python present with `numpy` (2.4.x) and `z3-solver` installed (both used). `stim`, `pymatching`,
  `python-sat` are DEFERRED (not installed) per locked scope. Use package-management tooling to add.
- No workflow configured (these are batch scripts, not a server). Run targets directly, e.g.
  `python bacon_shor_floquet.py`, `python test_floquet_spacetime.py`, `python test_bacon_shor_negative.py`.

## User preferences
- Wants compact-but-fully-rigorous mathematics; no more detail than needed, no omissions.
- Wants to review the plan / map first and give feedback before implementation proceeds.
- (Add more as they are learned.)
