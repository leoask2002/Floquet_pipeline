# Proof-Carrying Certification of Fault-Tolerant Floquet QEC Protocols

Research artifact for the manuscript

**Proof-Carrying Certification of Fault-Tolerant Floquet Quantum Error-Correcting Protocols**.

Central move: replace the static stabilizer quotient `S^perp / S` with the **Floquet
spacetime quotient `ker(Delta) / B`**, where `Delta` is the detector error model
(fault patterns -> detector events, linear over GF(2)) and `B` is a certified *benign*
spacetime-fault subspace. Trust model: **untrusted generator + trusted checker** — a
generator proposes a schedule + certificate (including an exportable DRAT UNSAT proof);
a small trusted checker re-derives the maps from the schedule and verifies exact GF(2)
obligations. The certificate condition is

```
ker(Delta) ∩ W_{<d} ⊆ B      i.e.   no e with |e| < d, Delta·e = 0, e ∉ B
```

> **New here?** Start with [`PROJECT_STATUS.md`](PROJECT_STATUS.md) — the single archival entry
> point: full status, results of record, repository map, SOTA comparison, achievements vs. claims,
> limitations, a strict journal-referee assessment, and the author's remaining action items.

## Quick start

One command runs the full test suite + the independent soundness audit, all demos and
worked examples, the DRAT cross-check, and regenerates every committed artifact and
figure (also doubles as CI; exits nonzero on any failure):

```bash
python run_all.py
```

Run pieces individually:

```bash
python proof_carrying_floquet_full_pipeline.py --demo all --out results  # four built-in demos
python bacon_shor_floquet.py        # depth-bearing 3x3 Floquet Bacon-Shor (tightness: 2 < 3)
python theta_toy_floquet.py         # time-dependent [[4,1,2]] (Theta load-bearing: 1 < 2)
python drat_artifact.py             # DRAT bad-fault proof self-test (vs brute force)
python audit_soundness_checks.py    # independent soundness audit harness (21 checks)
python figures/make_figures.py      # the four paper figures (PDF + PNG)
```

Tests:

```bash
python test_floquet_spacetime.py     # Phase 1-4 intrinsic-construction tests
python test_bacon_shor_negative.py   # Bacon-Shor negative / soundness tests
python test_theta_negative.py        # Theta time-dependent negative tests
python test_drat_artifact.py         # DRAT proof-carrying tests
```

## Source files

- `proof_carrying_floquet_full_pipeline.py` — core scaffold: GF(2) algebra, binary-symplectic
  Pauli, stabilizer/measurement-layer updates `S' = (S ∩ M^perp) + M`, logical-frame transport,
  fault/detector/logical maps, benign subspace, brute-force (+ optional z3) distance engines,
  `FloquetCertificate` + `FloquetVerifier`.
- `floquet_spacetime.py` — intrinsic spacetime construction: `Omega` (record-flips), `Delta = D·Omega`,
  `Lambda_total` (residual logical pairing incl. the record-dependent `Theta` term),
  `B_stab` (structured stabilizer insertions) and `B_max = ker(Delta) ∩ ker(Lambda)`, with
  `max_pauli_slot` / `ideal_readout` boundary closures and linear transport witnesses.
- `bacon_shor_floquet.py` — first target: 3x3 Floquetified Bacon-Shor. Naive kernel distance
  `2` < benign-quotient distance `3`; bad fault below weight 3 is UNSAT (brute force + z3);
  verifier accepts at distance 3. Here `Theta ≡ 0`.
- `theta_toy_floquet.py` — second target: genuinely time-dependent `[[4,1,2]]` Floquet code where
  `Theta` is **load-bearing**: the true (Theta-aware) distance is `1`, the Theta-blind distance is
  `2`, so dropping `Theta` over-certifies. Verifier accepts d=1, rejects d=2.
- `drat_artifact.py` — exportable DRAT UNSAT proof for the bad-fault formula (Tseitin XOR chains for
  `Delta e = 0`, parity vars + OR for `e ∉ B`, Sinz at-most-(d-1) cardinality). cadical emits DRAT;
  `drat-trim -I` re-checks (gates on `s VERIFIED`). SAT models are decoded + re-checked over GF(2).
  Degrades gracefully (reports UNAVAILABLE) if cadical/drat-trim are not on PATH.
- `audit_soundness_checks.py` — independent soundness audit harness (21 checks) that re-derives the
  spacetime maps and confirms the checker enforces exactly `ker(Delta) ∩ W_{<d} ⊆ B`.
- `run_all.py` — single-command runner / CI.
- `figures/make_figures.py` — the four paper figures, derived live from the Bacon-Shor certificate maps.

## Manuscript (`paper/`)

- `paper/main.tex` — full PRX Quantum manuscript (REVTeX 4.2): rigorous prose, the soundness
  theorem with its lemma-chain proof, the `B_max` agreement-with-Blackwell-Haah proposition, the
  static-reduction proposition, the two boundary closures, a verifier-complexity subsection with
  real CNF sizes, related work / positioning, and scope. Author / affiliation / acknowledgments are
  bracketed placeholders to be filled by the author.
- `paper/refs.bib` — 16 references with verified author lists and arXiv/journal identifiers.
- `paper/notes.md` — section→source map, numbers of record, and the compile caveat.
- COMPILE CAVEAT: no TeX toolchain is installed here; `main.tex` ships uncompiled. Where revtex4-2
  exists: `cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main`.

## Committed artifacts

- `results/all_demo_results.json`, `results/summary.csv` — the four demos.
- `test_results/bacon_shor_floquet.json` (+ `bacon_shor_summary.csv` / `.txt`) — Bacon-Shor bundle.
- `test_results/theta_toy_floquet.json` (+ `theta_toy_summary.csv` / `.txt`) — Theta-toy bundle.
- `figures/fig1_propagation`, `fig2_spectrum`, `fig3_pipeline`, `fig4_structure` (PDF + PNG).

## Dependencies

Python: `numpy`, `z3-solver`, `matplotlib` (figures only). DRAT tooling `cadical` + `drat-trim`
are SYSTEM tools on PATH (not pip); the DRAT step self-skips if absent. `stim` / `pymatching` /
`python-sat` are deferred future-work extensions (not installed, not required). See
`proof_carrying_floquet_requirements.txt`.
