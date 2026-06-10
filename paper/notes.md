# Manuscript notes — Proof-Carrying Floquet QEC (PRX Quantum)

Companion to `paper/main.tex`. The `.tex` is a **skeleton**: structure, equations,
tables, and figures are wired; narrative prose is **stubbed** (`\stub{...}` markers).
This file is the section-by-section fill-in plan, the source-of-truth map for every
number/table, and the compile caveat.

## Build / compile caveat

- **No TeX toolchain is installed in this environment** (`pdflatex`, `tlmgr` absent),
  so `main.tex` is shipped **uncompiled**. It targets **REVTeX 4.2**
  (`aps,prxquantum,reprint`).
- To compile where a TeX distribution with `revtex4-2` is available:
  ```
  cd paper
  pdflatex main && bibtex main && pdflatex main && pdflatex main
  ```
- Figures are pulled from `../figures/` via `\graphicspath`. For an arXiv/submission
  build, copy `figures/fig{1,2,3,4}_*.pdf` into `paper/figures/`.
- Editorial macros `\stub{...}` (gray) and `\TODO{...}` (red) must be removed before
  submission (delete the two `\newcommand` lines and resolve every marker).

## Section → source map

| Section | Draws on | Status |
|---|---|---|
| Abstract, Intro | `sota_novelty_audit.md` §0, §7 (contribution + non-claims) | prose stub |
| §II Setting | `AUDIT` Cat. A/B; `floquet_spacetime.py` (ISG update, transport) | prose stub, eq. wired |
| §III Construction (Ω, Δ, Λ/Θ, B) | `AUDIT` §2 (object table); `floquet_spacetime.py` | prose stub, eqs. wired |
| §IV Certificate + soundness | `AUDIT` §1.1 (lemma table), §1.3 (B_max tautology), §3.1 (closures) | Table I wired |
| §V Pipeline (trust, CNF, DRAT) | `drat_artifact.py`; `proof_carrying_floquet_full_pipeline.py` checker | Fig. 3 wired |
| §VI.A Bacon–Shor | `test_results/bacon_shor_summary.txt` / `.json` | Table III + Figs 1,2,4 wired |
| §VI.B Θ-toy | `test_results/theta_toy_summary.txt` / `.json` | Table III wired |
| §VII Related/novelty | `sota_novelty_audit.md` §2, §3, §5 | Table II wired |
| §VIII Scope/limits | `AUDIT` §5; `sota` §6 | prose stub |
| Data availability | repo file list + `run_all.py` | prose stub |

## Numbers of record (cite these, do not invent)

**Bacon–Shor (`test_results/bacon_shor_summary.txt`):** n=9, L=5, N=159 faults, 32
records, 16 detectors (rank Δ=16), rank Λ=2; rank(B_stab)=40, rank(B_max)=141;
ISG rank profile [8,8,8,8,8,8] (k=1). naive ker Δ = **2**; detector-logical = **3**;
benign quotient(B_stab) = 2 (incomplete); benign quotient(B_max) = **3**. UNSAT below
3 by brute force, z3, and DRAT. Filtration F₂¹⁵⁹ ⊃ ker Δ (143) ⊃ B_max (141),
quotient dim 2. Verifier accepts d=3.

**Θ-toy (`test_results/theta_toy_summary.txt`):** [[4,1,2]], n=4, L=5, N=68 faults, 8
records, 6 detectors (rank Δ=6); rank Λ_total=2, rank Λ_pauli=2; Θ nonzero (rank 1);
ISG rank profile [3,3,3,3,3,3] (time-dependent). true distance (with Θ) = **1**;
Θ-blind distance = **2** (over-certifies). Witness e* = Mflip@t3,m0 (flips record #5,
ZZII@L3): Δe*=0, Λ_pauli e*=[0,0], Λ_total e*=[0,1]. Verifier accepts d=1, rejects d=2
(DISTANCE_COUNTEREXAMPLE).

## Bib items to verify before submission (`refs.bib`)

- **Author names marked `(TODO)`**: Blackwell–Haah, Fu–Gottesman, Derks et al.,
  Rodatz–Peham–Kissinger, Lean-QEC, Veri-QEC — fill full author lists from arXiv.
- **Forward-dated arXiv IDs** taken verbatim from `sota_novelty_audit.md`:
  Lean-QEC `2605.16523` (2026) and the FT-by-Construction / Blackwell–Haah 2025–2026
  entries — confirm IDs, venues, and years at submission time.
- DOIs filled only where confidently known (Hastings–Haah, Stim, Bacon).

## Prose fill-in priorities (highest first)

1. **Intro contribution + non-claims** — the paper lives or dies on positioning
   (`sota` R2/R3/R4/R5). Lead with the integration delta, not the distance defn.
2. **§IV.B B_max tautology paragraph** — state plainly or a reviewer reads the
   benign check as circular; locate the real content in the Λ/Θ derivation + UNSAT.
3. **§V.C DRAT** — this is what makes "proof-carrying" literal (closes R7).
4. **§VI.B Θ example** — the load-bearing time-dependent example (closes R6).
5. **§IV.C closures + §VIII scope** — distance is conditional; say it, don't bury it.

## Open (non-blocking) items deferred from the artifact

Period action `A` and bounded-inference witnesses `η_t` are not checked for
Bacon–Shor; decoder corollary D.12 not realized; completeness vs. Blackwell–Haah
`B_BH` open; not scaled. All are listed in §VIII and in `AUDIT_soundness_and_gap.md` §5.
