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
python figures/make_figures.py      # seven paper figures (PDF + PNG) + two console panels (PNG)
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
- `figures/make_figures.py` — the seven paper figures plus two rendered console panels, all derived
  live from the certificate maps and self-asserting (no hardcoded results; the build fails loudly if
  a number changes). `figures/floquet_style.py` is the shared style module (palette, fonts, helpers).

## Manuscript (`paper/`)

- `paper/main.tex` — full PRX Quantum manuscript (REVTeX 4.2): rigorous prose, the soundness
  theorem with its lemma-chain proof, the `B_max` agreement-with-Blackwell-Haah proposition, the
  static-reduction proposition, the two boundary closures, a verifier-complexity subsection with
  real CNF sizes, related work / positioning, and scope. Author / affiliation / acknowledgments are
  bracketed placeholders to be filled by the author.
- `paper/refs.bib` — 16 references with verified author lists and arXiv/journal identifiers.
- `paper/notes.md` — section→source map, numbers of record, and the compile note.
- The seven figures are wired in: Figs. 1–4 from the Bacon-Shor certificate, plus the schedule/ISG
  figure, the Theta-load-bearing figure, and the static-reduction figure.
- COMPILE: TeX Live (REVTeX 4.2) is installed; `main.tex` compiles to the committed `paper/main.pdf`.
  Rebuild with `cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main`.

## Visual gallery

All figures are derived live from the certificate maps and self-assert against the live
`Delta`/`Lambda` at build time — they fail loudly rather than mislabel if the build changes.
Regenerate with `python figures/make_figures.py`.

**Worked example — Floquetified Bacon-Shor (the tightness payoff, `Theta = 0`):**

![Distance witnesses on the 3x3 grid](figures/fig1_propagation.png)
*Fig. 1 — the two distance witnesses: a weight-2 benign gauge pair (in `B_max`, harmless) vs. the
weight-3 logical X̄ (first harmful undetected fault).*

![Spacetime weight spectrum](figures/fig2_spectrum.png)
*Fig. 2 — undetected faults per weight, split benign vs. harmful via `Lambda·e`. Benign begin at
w=2; the first harmful is at w=3 = the certified distance.*

![Filtration and map structure](figures/fig4_structure.png)
*Fig. 4 — spy plots of `Delta` (16×159) and `Lambda` (2×159) and the filtration
`F2^159 ⊃ ker Delta (143) ⊃ B_max (141)`, quotient dimension 2.*

**Time-dependent `[[4,1,2]]` toy — `Theta` is load-bearing:**

![Theta is load-bearing](figures/fig5_theta.png)
*Fig. 5 — a free record at `t3` (`ZZII` measured alone) routes into the logical frame (`Theta ≠ 0`).
The witness is undetected and Pauli-benign yet logically harmful, so the `Theta`-aware distance is 1
while the `Theta`-blind analysis over-certifies to 2.*

**Both schedules and the static limit:**

![Floquet schedule and ISG evolution](figures/fig6_schedule.png)
*Fig. 6 — measurement schedule and instantaneous-stabilizer rank over one period. Bacon-Shor pins
every record (`Theta = 0`); the toy leaves a free record (`Theta ≠ 0`).*

![Static reduction on the perfect code](figures/fig7_static.png)
*Fig. 7 — on the `[[5,1,3]]` code the filtration collapses: `ker Delta / B ≅ S⊥/S` (dimension 2 = 2k)
and the certified distance equals the static code distance `d(S) = 3`.*

**The trust model:**

![Untrusted generator, trusted checker](figures/fig3_pipeline.png)
*Fig. 3 — the untrusted-generator / trusted-checker certificate flow.*

![Trusted-checker ACCEPT](figures/panel_verify.png)
*The trusted checker re-derives the maps from the schedule, runs the bad-fault search, and
re-verifies the DRAT proof before accepting `d = 3` on Bacon-Shor.*

![Full suite + CI](figures/panel_ci.png)
*`python run_all.py` — the full test suite, soundness audit, demos, worked examples, DRAT
cross-check, and figure regeneration, all green.*

## Committed artifacts

- `results/all_demo_results.json`, `results/summary.csv` — the four demos.
- `test_results/bacon_shor_floquet.json` (+ `bacon_shor_summary.csv` / `.txt`) — Bacon-Shor bundle.
- `test_results/theta_toy_floquet.json` (+ `theta_toy_summary.csv` / `.txt`) — Theta-toy bundle.
- `figures/fig1_propagation`, `fig2_spectrum`, `fig3_pipeline`, `fig4_structure`, `fig5_theta`,
  `fig6_schedule`, `fig7_static` (PDF + PNG), plus `panel_ci`, `panel_verify` (PNG only).

## Dependencies

Python: `numpy`, `z3-solver`, `matplotlib` (figures only). DRAT tooling `cadical` + `drat-trim`
are SYSTEM tools on PATH (not pip); the DRAT step self-skips if absent. `stim` / `pymatching` /
`python-sat` are deferred future-work extensions (not installed, not required). See
`proof_carrying_floquet_requirements.txt`.
