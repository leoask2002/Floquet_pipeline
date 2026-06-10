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
- `proof_carrying_floquet_full_pipeline.py` — single-file scaffold (~1800 lines): GF(2) algebra,
  binary-symplectic Pauli, stabilizer/measurement-layer updates `S' = (S ∩ M^perp) + M`,
  logical-frame transport witnesses, fault/detector/logical maps, benign subspace, brute-force
  (+ optional z3) distance engines, certificate dataclass + verifier, 4 demos, JSON/CSV output.
- `proof_carrying_floquet_README.md`, `proof_carrying_floquet_requirements.txt`
- `test_results/` — committed demo output (4 demos, all as expected).
- `attached_assets/Pasted-...txt` — full design transcript (Categories A–G, certificate object,
  soundness theorem, SOTA references). Authoritative source of project intent.

## Key references (literature basis)
Hastings–Haah (dynamically generated logical qubits); Blackwell–Haah (Floquet code distance via
non-benign undetectable spacetime errors — closest prior art); Fu–Gottesman (dynamical-code
distance / syndrome accessibility); Derks et al. (detector error models); Gidney (Stim);
Higgott–Gidney (sparse blossom / PyMatching); Lean-QEC / Veri-QEC / VOQC (machine-checked QEC).

## Environment notes
- Python 3.11 present. `numpy` is NOT installed yet (required). Optional: `z3-solver`, `stim`,
  `pymatching`, `python-sat`. Use the package-management tooling to install.
- No workflow configured yet (this is a batch script, not a server).

## User preferences
- Wants compact-but-fully-rigorous mathematics; no more detail than needed, no omissions.
- Wants to review the plan / map first and give feedback before implementation proceeds.
- (Add more as they are learned.)
