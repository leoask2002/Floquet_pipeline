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

One command runs everything (tests + demos + the depth-bearing worked example)
and regenerates all committed artifacts:

```bash
python run_all.py
```

To run pieces individually:

```bash
python proof_carrying_floquet_full_pipeline.py --demo all --out results  # four demos
python bacon_shor_floquet.py            # depth-bearing 3x3 Floquet Bacon-Shor example
python test_floquet_spacetime.py        # Phase 1-4 intrinsic-construction tests
python test_bacon_shor_negative.py      # negative / soundness tests
```

## Committed artifacts

- `results/all_demo_results.json`, `results/summary.csv` — the four demos.
- `test_results/bacon_shor_floquet.json` — full record for the depth-bearing example.
- `test_results/bacon_shor_summary.csv` — naive-vs-quotient distance comparison.
- `test_results/bacon_shor_summary.txt` — short human-readable summary.

## What it currently validates

1. Static `[[5,1,3]]` stabilizer-code reduction.
2. A noncommuting rank-preserving 3-qubit Floquet toy protocol.
3. A restricted 3-bit repetition detector-distance example.
4. A synthetic benign-quotient example showing:
   - naive kernel distance = 2,
   - benign quotient distance = 3,
   - detector logical distance = 3.
5. **Depth-bearing worked example** — the 3x3 Floquetified Bacon-Shor schedule
   (2 periods, L=5 layers, ideal time-boundary closure). Δ, Λ, and B are built
   *intrinsically* from the schedule via `floquet_spacetime.build_spacetime_maps`
   and fed to the trusted checker, which accepts at claimed distance 3. The naive
   kernel distance `dist(ker Δ) = 2` is strictly below the benign-quotient
   distance `dist(ker Δ / B_max) = 3`, and no bad fault of weight < 3 exists
   (UNSAT by brute force and by z3).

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
