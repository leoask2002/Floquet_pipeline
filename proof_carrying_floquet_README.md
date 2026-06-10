# Proof-Carrying Floquet Pipeline Scaffold

This package contains a single-file Python scaffold for the proposed manuscript
artifact:

**Proof-Carrying Synthesis of Fault-Tolerant Floquet Quantum Error-Correcting Protocols**

## Files

- `proof_carrying_floquet_full_pipeline.py`  
  Main script with GF(2) algebra, stabilizer/Floquet protocol classes,
  certificate verifier, distance engines, and built-in examples.

- `proof_carrying_floquet_requirements.txt`  
  Minimal and optional Python dependencies.

## Quick start

```bash
python proof_carrying_floquet_full_pipeline.py --demo all --out results
```

This runs exact demos and writes:

- `results/all_demo_results.json`
- `results/summary.csv`

## What it currently validates

1. Static `[[5,1,3]]` stabilizer-code reduction.
2. A noncommuting rank-preserving 3-qubit Floquet toy protocol.
3. A restricted 3-bit repetition detector-distance example.
4. A synthetic benign-quotient example showing:
   - naive kernel distance = 2,
   - benign quotient distance = 3,
   - detector logical distance = 3.

## Intended extension path

1. Replace brute-force distance checking with SAT/SMT + proof artifacts.
2. Add record-level detector construction (`D`) and fault-to-record map (`Omega`).
3. Add terminal Pauli/logical map construction (`Theta`, `Lambda`).
4. Add intrinsic Blackwell-Haah benign generator derivations.
5. Integrate Stim as an untrusted detector-model generator.
6. Add PyMatching/sparse blossom for Monte Carlo logical error-rate experiments.
7. Add Lean/Coq or LRAT/DRAT proof checking for strong proof-carrying claims.

## Trust boundary

The generator can be untrusted; the checker should verify the certificate. This is
the proof-carrying architecture:

```text
untrusted schedule/certificate generator + trusted certificate checker
```
