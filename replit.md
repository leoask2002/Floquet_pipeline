# Proof-Carrying Certification of Fault-Tolerant Floquet QEC Protocols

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

**Archival entry point:** `PROJECT_STATUS.md` is the single document tying everything together for
an external reader / archivist — status, results of record, repository map, SOTA comparison,
achievements vs. claims, limitations, a strict journal-referee assessment, and the author's
remaining action items. The deep audits are `AUDIT_soundness_and_gap.md` (soundness/gap map) and
`sota_novelty_audit.md` (SOTA/novelty matrix).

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
- `theta_toy_floquet.py` — SECOND target: genuinely time-dependent n=4 [[4,1,2]] Floquet code
  (closes R6). ISG changes across the period (rank profile [3,3,3,3,3,3]; 3rd check alternates
  `Z1Z2`↔`X2X3` measured alone → free record absorbed into `Zbar` via transport → `Θ`≠0, rank 1).
  RESULT (periods=1, n=4, L=5, N=68 faults, 8 records, 6 detectors): `Θ` is LOAD-BEARING —
  true (Θ-aware) distance = 1 < Θ-blind distance = 2, so dropping `Θ` OVER-certifies. Witness
  `e* = Mflip@t3,m0` (free `ZZII@L3` record): `Δe*=0`, `Λ_pauli e*=0`, `Λ_total e*=[0,1]`. Verifier
  ACCEPTS d=1, REJECTS d=2 (`DISTANCE_COUNTEREXAMPLE`). Closure: sealed terminal Pauli slot +
  realistic noisy readout (`ideal_readout=False`). Artifacts: `test_results/theta_toy_floquet.json`
  + `theta_toy_summary.csv`/`.txt`. Negative tests: `test_theta_negative.py` (5 tests).
- `drat_artifact.py` — exportable DRAT UNSAT proof for the bad-fault formula (closes R7; makes
  "proof-carrying" literal). Hand-rolled CNF: Tseitin XOR chains for `Δe=0`; parity vars
  `y_j ↔ R_B[j]·e` + `OR(y_j)` for `e∉B`; Sinz sequential at-most-(d−1) cardinality. cadical
  emits DRAT; `drat-trim -I` re-checks, gating on `s VERIFIED`. SAT models decoded + re-checked
  exactly over GF(2). `python drat_artifact.py` self-test cross-checks vs brute force on all demo
  targets. Negative tests: `test_drat_artifact.py` (5 tests).
- Tests: `test_floquet_spacetime.py` (4 phase tests) + `test_bacon_shor_negative.py` (6 soundness
  tests: corrupt Δ / benign / transport / logical-frame, and an unsealed-boundary weight-1 fault —
  all correctly rejected; baseline accepts).
- `test_results/bacon_shor_floquet.json` + `bacon_shor_summary.csv` + `bacon_shor_summary.txt` —
  committed certification bundle (full JSON record, naive-vs-quotient distance CSV, human-readable
  summary). Regenerate by running `python bacon_shor_floquet.py`.
- `run_all.py` — single-command runner: Phase 1–4 tests, Bacon–Shor negative/soundness tests, the
  Θ negative tests, the DRAT proof-carrying tests, the four pipeline demos, the depth-bearing
  Bacon–Shor example, the time-dependent Θ example, the DRAT cross-check self-test, and the
  publication figures; regenerates all artifacts and exits nonzero on any failure (doubles as CI).
  The two DRAT steps self-skip (reported OK) if cadical/drat-trim are not on PATH. Run with
  `python run_all.py`.
- `figures/make_figures.py` — paper figures, derived LIVE from the Bacon–Shor certificate maps
  (distances/dims/spectrum computed at runtime; the two witness supports `[0,3]`/`[0,9,18]` are the only
  literals and are self-asserted against the live Δ/Λ — undetected + correctly benign/harmful — so the
  figures fail loudly rather than mislabel if the build changes), written as vector PDF + PNG into
  `figures/`: (1) `fig1_propagation` the two
  distance witnesses on the 3×3 grid (weight-2 benign gauge pair vs weight-3 logical X̄); (2)
  `fig2_spectrum` the spacetime weight spectrum (undetected faults per weight, benign vs harmful —
  benign begin at w=2, harmful first at w=3); (3) `fig3_pipeline` the untrusted-generator/trusted-
  checker certificate flow; (4) `fig4_structure` spy plots of Δ (16×159) & Λ (2×159) + the filtration
  𝔽₂¹⁵⁹ ⊃ kerΔ(143) ⊃ B_max(141), quotient=2. Run with `python figures/make_figures.py`. The
  benign/harmful split uses `Λ·e` (an undetected e is benign iff Λ·e=0, since B_max=kerΔ∩kerΛ).
- `proof_carrying_floquet_README.md`, `proof_carrying_floquet_requirements.txt`.
- `attached_assets/Pasted-...txt` — full design transcript (Categories A–G, certificate object,
  soundness theorem, SOTA references). Authoritative source of project intent.

## Trust model (closed)
- `FloquetVerifier` now honours "untrusted generator + trusted checker": when a certificate sets
  `spacetime_maps=True`, the checker re-derives `Delta`/`Lambda` (incl. `Theta`) from
  `cert.protocol` + frames + transport via `build_spacetime_maps` under the certificate's declared
  boundary closure and requires *exact* GF(2) equality, failing `DELTA_NOT_DERIVED_FROM_SCHEDULE` /
  `LAMBDA_NOT_DERIVED_FROM_SCHEDULE` on mismatch. The Bacon–Shor certificate sets these fields.
- The declared closure fields are themselves UNTRUSTED and validated against the schedule (a closure
  that *shrinks* the fault model could certify an inflated distance even with self-consistent maps):
  `max_pauli_slot < L-1` is rejected (`CLOSURE_PAULI_SLOT_UNSOUND`; `None`/≥`L-1` only add faults so
  are safe), and `ideal_readout=True` requires the final layer's rowspace to contain the pre-readout
  ISG else `CLOSURE_READOUT_NOT_IDEAL`.
- Recomputation is gated on `spacetime_maps` so the static `FaultModel`-based demos (which do not use
  the spacetime builder) are unaffected. The report records `results["maps_verified"]`; when maps are
  supplied WITHOUT `spacetime_maps=True` the checker emits warning `MAPS_TAKEN_ON_TRUST` and sets
  `maps_verified=False`, so a trusting-accept is never mistaken for a checker-verified one.
- Negative tests: `test_fabricated_maps_rejected_by_recomputation` (self-consistent fabricated
  `Lambda=0` + `B=ker(Delta)`: accepted when map-trusting, rejected `LAMBDA_NOT_DERIVED_FROM_SCHEDULE`
  when trusted) and `test_truncated_pauli_slot_closure_rejected` (honest maps under a truncated
  `max_pauli_slot=0` closure: rejected `CLOSURE_PAULI_SLOT_UNSOUND`).
- SINGLE-SOURCE-OF-TRUTH requirement: the schedule that builds the maps must use the *canonicalised*
  `protocol.layers[t].measurements` (not raw matrices), since `MeasurementLayer` re-bases each layer
  and detectors are record-basis-dependent. (Side effect: canonicalisation forbids redundant
  measurement rows per layer; moot for Bacon–Shor where all layers are independent.)
- CAVEAT: a certificate with `claimed_distance=None` runs NO distance check, and `accepted=True`
  then carries no distance claim — read `results["maps_verified"]` and the presence of a
  `bad_fault_check` result, not bare `accepted`, before treating an accept as a certified distance.
- PROOF-CARRYING (π_d): a certificate may carry an exportable DRAT UNSAT proof in
  `FloquetCertificate.pi_d`. After the (authoritative) brute-force bad-fault search, the checker
  re-emits its OWN canonical CNF from the re-derived `Δ`/`R_B` and re-runs `drat-trim`:
  `UNSAT_DRAT_VERIFIED` on success, `DRAT_NOT_VERIFIED` on any mismatch/corruption, and warning
  `DRAT_UNAVAILABLE` if cadical/drat-trim are absent (brute force still certifies). The DRAT proof
  is an independent re-checkable witness, NOT a replacement for the brute-force/z3 decision.

## Manuscript (paper/)
- `paper/main.tex` — COMPLETE PRX Quantum manuscript (REVTeX 4.2 `aps,prxquantum,reprint`): full
  rigorous prose with NO `\stub`/`\TODO` macros (removed). Contains the Soundness Theorem with its
  lemma-chain proof (D.2–D.9 grounded in actual checker rejection codes), Prop. `B_max` agreement
  with Blackwell–Haah (largest admissibly-benign space; conservative `B'⊆B_max` under-counts;
  identity with the BH benign space → certified distance = BH Floquet distance restricted to F),
  Prop. static reduction (`ker Δ/B_max ≅ S^perp/S`, `d_cert = d(S)`), the two validated boundary
  closures, a verifier-complexity subsection with REAL CNF sizes (Bacon–Shor d=3 → 1449 vars/4677
  clauses; Θ-toy d=2 → 459/1491), related-work positioning (pre-empts the obvious objections), and
  scope/limitations/future. The 4 figures + 3 tables are wired. ONLY author/affiliation/
  acknowledgments are bracketed placeholders for the author to fill. `paper/refs.bib` — 16 refs with
  verified author lists + arXiv/journal IDs. `paper/notes.md` — section→source map, numbers of
  record, compile caveat.
- COMPILE STATUS: TeX Live full is installed (REVTeX 4.2 with `aps,prxquantum`); `main.tex` COMPILES
  cleanly to a 9-page `paper/main.pdf` (no undefined references, no errors). Also structurally
  sanity-checked (balanced envs/braces, all `\ref`→`\label`, all figures present, all `\cite`→bib
  key). Rebuild: `cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main`. The
  committed PDF is the archival build; LaTeX intermediates (`.aux/.log/.blg/.out/mainNotes.bib`) are
  gitignored.

## Key references (literature basis)
Hastings–Haah (dynamically generated logical qubits); Blackwell–Haah (Floquet code distance via
non-benign undetectable spacetime errors — closest prior art); Fu–Gottesman (dynamical-code
distance / syndrome accessibility); Derks et al. (detector error models); Gidney (Stim);
Higgott–Gidney (sparse blossom / PyMatching); Lean-QEC / Veri-QEC / VOQC (machine-checked QEC).

## Environment notes
- Python present with `numpy` (2.4.x), `z3-solver`, and `matplotlib` (3.10.x, for `figures/`) installed.
  `stim`, `pymatching`, `python-sat` are DEFERRED (not installed) per locked scope. uv-managed
  (pyproject.toml + uv.lock); use package-management tooling (`uv add ...`) to add more.
- SAT/DRAT toolchain on PATH: `cadical` (2.1.3, emits DRAT) + `drat-trim` (re-checks, `-I` flag),
  installed via nix package-management. `drat_artifact.py` degrades gracefully (`UNAVAILABLE`) if
  absent. The committed Bacon–Shor bundle is generated WITH these tools present, so its bad-fault
  UNSAT carries an archived `UNSAT_DRAT_VERIFIED` proof (`test_results/bacon_shor_floquet_bad_fault.drat`).
- TeX toolchain: TeX Live full installed via nix package-management (pdflatex + REVTeX 4.2);
  `paper/main.tex` compiles to the committed `paper/main.pdf`.
- No workflow configured (these are batch scripts, not a server). Run targets directly, e.g.
  `python bacon_shor_floquet.py`, `python theta_toy_floquet.py`, `python drat_artifact.py`,
  `python test_floquet_spacetime.py`, `python test_bacon_shor_negative.py`,
  `python test_theta_negative.py`, `python test_drat_artifact.py`, or `python run_all.py` (all).

## User preferences
- Wants compact-but-fully-rigorous mathematics; no more detail than needed, no omissions.
- Wants to review the plan / map first and give feedback before implementation proceeds.
- (Add more as they are learned.)
