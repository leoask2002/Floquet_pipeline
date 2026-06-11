---
name: Floquet artifact build & reproduction gotchas
description: Non-obvious build/repro facts for the proof-carrying Floquet QEC artifact — committed-results path, TeX install, and the fault-model weight convention.
---

# Committed demo results live in `results/`, NOT the script default
- `proof_carrying_floquet_full_pipeline.py` argparse defaults its output dir to
  `floquet_pipeline_results/`, but the **git-tracked canonical bundle is `results/`**, written only
  by `run_all.py` (which calls `run_all_demos(Path("results"))`).
- **Consequence:** running the pipeline script directly does NOT update the committed `results/`; it
  silently creates an untracked `floquet_pipeline_results/`. After changing any demo, regenerate via
  `python run_all.py` (or `run_all_demos(Path("results"))`) or the committed artifacts go stale.
- **Why:** a stale committed `results/summary.csv` is exactly what an external reviewer sees first;
  it must reflect the current code. `floquet_pipeline_results/` is gitignored as scratch.

# TeX: texliveFull has revtex4-2 + prxquantum; texliveMedium does NOT
- Install via package-management `installSystemDependencies(["texliveFull"])` (persists in
  `replit.nix`). `texliveMedium` gives `pdflatex` but **lacks `revtex4-2.cls`** (and the
  `prxquantum` substyle), so the manuscript won't build under it.
- Build sequence: `cd paper && pdflatex main && bibtex main && pdflatex main && pdflatex main`.
  The only bibtex warning (`jnrlst dependency not reversed`) is a benign RevTeX cosmetic.
- Commit `paper/main.pdf` (+ `main.bbl` for arXiv); gitignore `.aux/.log/.blg/.out/mainNotes.bib`.

# Fault-model coordinate convention: enumerate the 3n single-qubit Paulis {X_i,Y_i,Z_i}
- A static-code demo must enumerate faults as the **3n single-qubit Paulis** (X_i, Y_i, Z_i per
  qubit) — exactly the generating set in the static-reduction proposition. The benign space `B` is
  then the **P-preimage of rowspace(S)** (left-nullspace of `[P;S]` projected onto fault coords),
  NOT just `S.generators`, because the fault→Pauli map is non-injective (Y_i = X_i+Z_i in symplectic
  coords, so {X_i,Y_i,Z_i} together apply identity → that kernel must be benign).
- **Why:** "weight" in the bad-fault search is Hamming weight in the fault coordinate basis. Only the
  3n basis makes the *minimum* coordinate weight realizing a Pauli equal its physical weight. A 2n
  basis (X_i, Z_i only) charges Y_i a spurious weight 2 and can over-count for Y-rich logicals (it
  coincidentally matches for [[5,1,3]] but does not literally instantiate the proposition).
- Enumerating each *full multi-qubit* Pauli as one elementary fault is the opposite error: it
  collapses every logical to coordinate-weight 1 and spuriously reports d=1. This (coordinate-vs-
  physical weight) was the root cause of the [[5,1,3]] `five_qubit_static` demo failing — a
  coordinate-convention bug, not a theory/soundness bug.
