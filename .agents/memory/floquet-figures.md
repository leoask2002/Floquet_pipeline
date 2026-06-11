---
name: Floquet paper figures
description: Conventions + gotchas for figures/make_figures.py (live-derived, self-asserting) and wiring them into paper/main.tex.
---

# Floquet paper figures

The figures are an archival selling point: every figure is **live-derived from the
build APIs** (no hardcoded results) and **self-asserts** against the live maps so it
fails loudly rather than mislabel if the construction changes. Shared style lives in
`figures/floquet_style.py` (Wong palette: blue=benign, orange=harmful, green=checker).

## Rules (keep them, do not regress)
- **Never hardcode a label/number that exists at a source of truth.** The CI panel
  (`panel_ci`) imports `run_all.STEPS` for its step labels; witness annotations use the
  live witness dict fields (`record_layer`, `record_generator`), not literal strings.
  **Why:** a hardcoded label silently drifts when the build/suite changes — exactly the
  failure self-asserting figures exist to prevent.
- The only acceptable literals are witness *supports* that are self-asserted against the
  live Δ/Λ (undetected + correctly benign/harmful).

## Gotchas (each cost a round-trip)
- **Dual run mode.** `make_figures.py` runs both as a script (`python make_figures.py`
  from `figures/`) and as a package import (`from figures.make_figures import main`,
  via `run_all.py`). It must add BOTH the repo root AND its own dir to `sys.path`, else
  `from floquet_style import …` raises `ModuleNotFoundError` only under the package-import
  path (and run_all goes red while standalone stays green).
- **matplotlib mathtext.** Outside `$…$`, a backslash-escaped char renders literally:
  `"\\_"` shows a visible `\_`. Use a plain `_` in regular-text portions; only escape
  inside math mode.
- **REVTeX "float is stuck" warning is benign.** With `figure*[tp]` two-column floats all
  figures still place and the PDF is a stable 10 pages with no undefined refs. Do NOT
  re-attempt float-parameter preamble tweaks to silence it — that was tried and is
  counterproductive (adds pages, warning persists). Leave the preamble clean.
