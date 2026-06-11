# Manuscript notes — Proof-Carrying Floquet QEC (PRX Quantum)

Companion to `paper/main.tex`. The `.tex` is **complete**: full rigorous prose, the
Soundness Theorem + lemma-chain proof, the `B_max` agreement proposition, the
static-reduction proposition, the verifier-complexity subsection, related work, and
scope are all written; there are **no** `\stub`/`\TODO` macros. The only remaining
author-supplied fields are the bracketed author / affiliation / acknowledgments.
This file is the source-of-truth map for every number/table and the compile caveat.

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
- Structurally checked here: balanced environments/braces, every `\ref`→`\label`
  resolves, every `\cite`→bib key resolves, all four figures present.

## Section → source map

| Section | Draws on | Status |
|---|---|---|
| Abstract, Intro | contribution + non-claims (attribution boundary) | prose complete |
| §II Setting | `floquet_spacetime.py` (ISG update, transport) | complete |
| §III Construction (Ω, Δ, Λ/Θ, B) | `floquet_spacetime.py` | complete; Prop. B_max proved |
| §IV Certificate + soundness | checker obligations (lemma table), closures | Thm + proof; Prop. static reduction |
| §V Pipeline (trust, CNF, DRAT, complexity) | `drat_artifact.py`; checker | complete; real CNF sizes |
| §VI.A Bacon–Shor | `test_results/bacon_shor_summary.txt` / `.json` | complete |
| §VI.B Θ-toy | `test_results/theta_toy_summary.txt` / `.json` | complete |
| §VII Related/novelty | positioning vs. prior art | Table II + pre-emptive prose |
| §VIII Scope/limits | scope decisions | complete |
| Data availability | repo file list + `run_all.py` | complete |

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

**Bad-fault CNF sizes (verifier-complexity subsection):** Bacon–Shor d=3 (N=159, m=16,
rank R_B=18) → **1449 variables, 4677 clauses**. Θ-toy d=2 over-claim (N=68, m=6,
rank R_B=8) → **459 variables, 1491 clauses**. CNF size is O(N(m+d)): m Tseitin XOR
chains for Δe=0, rank(R_B) parity vars + one OR for e∉B, Sinz at-most-(d-1) counter.

## Citations (`refs.bib`) — verified

All 16 entries have real author lists and arXiv/journal identifiers confirmed against
source. Notable corrections from the earlier draft: Blackwell = **Keller** Blackwell;
Fu = **Esther Xiaozhen** Fu; Derks et al. = Derks, Townsend-Teague, Burchards, Eisert
(Quantum 9:1905, 2025); Lean-QEC real title "End-to-End Formalization of Quantum Error
Correction" (Ehatamm et al., 2605.16523); Veri-QEC = Huang, Zhou, Fang, Zhao, Ying
(PLDI 2025, doi 10.1145/3729293); FT-by-Construction third author = **Boldizsár Poór**
(not Peham), Rodatz–Poór–Kissinger (2506.17181). Fu–Gottesman dated 2024 (arXiv v1).

## Open (non-blocking) items deferred from the artifact

Period action `A` and bounded-inference witnesses `η_t` are checked only when supplied
(not exercised by the two examples); decoder corollary D.12 is a mathematical corollary,
not a realized object; a coded static-reduction example (Prop. static reduction is
proved) is future work; honeycomb / scaling deferred. All are stated in §VIII.
