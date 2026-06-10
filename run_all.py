#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_all.py

Single-command runner for the proof-carrying Floquet artifact.

It executes, in order:

  1. Phase 1-4 unit tests for the intrinsic spacetime construction
     (test_floquet_spacetime.py).
  2. Negative / soundness tests for the Bacon-Shor certificate checker
     (test_bacon_shor_negative.py).
  3. The four built-in pipeline demos (proof_carrying_floquet_full_pipeline.py),
     writing results/all_demo_results.json and results/summary.csv.
  4. The depth-bearing worked example: the 3x3 Floquetified Bacon-Shor schedule
     (bacon_shor_floquet.py), writing the committed results bundle
     test_results/bacon_shor_floquet.json (+ .csv + .txt summary).
  5. The publication figures (figures/make_figures.py), regenerating the four
     paper PDFs/PNGs into figures/ from the same certificate data.

Usage:
    python run_all.py

Exit code is nonzero if any step fails, so this doubles as CI.
"""

from __future__ import annotations

import os
import traceback
from pathlib import Path


def _banner(title: str) -> None:
    print("\n" + "#" * 72)
    print(f"# {title}")
    print("#" * 72)


def _run_step(title: str, fn) -> bool:
    _banner(title)
    try:
        fn()
        print(f"\n[OK] {title}")
        return True
    except Exception:  # noqa: BLE001 - report and continue to next step
        print(f"\n[FAIL] {title}")
        traceback.print_exc()
        return False


def step_phase_tests() -> None:
    import test_floquet_spacetime as t

    t.test_phase1_omega_repetition()
    t.test_phase2_delta_reproduces_handbuilt()
    t.test_phase3_lambda_logical_vs_stabilizer()
    t.test_phase4_benign_soundness()


def step_negative_tests() -> None:
    import test_bacon_shor_negative as t

    t.test_baseline_accepts()
    t.test_corrupt_delta_rejected()
    t.test_corrupt_benign_nonbenign_generator_rejected()
    t.test_corrupt_transport_witness_rejected()
    t.test_corrupt_logical_frame_rejected()
    t.test_unsealed_boundary_weight1_fault_rejected()


def step_pipeline_demos() -> None:
    from proof_carrying_floquet_full_pipeline import run_all_demos

    results = run_all_demos(Path("results"))
    for name, data in results["demos"].items():
        verdict = data.get("verification", {}).get("accepted")
        print(f"  demo {name}: accepted={verdict}")
    print("  wrote results/all_demo_results.json, results/summary.csv")


def step_bacon_shor() -> None:
    from bacon_shor_floquet import (
        run as run_bacon_shor,
        write_csv_summary,
        write_summary,
        render_summary,
    )

    os.makedirs("test_results", exist_ok=True)
    res = run_bacon_shor(
        periods=2,
        claimed_distance=3,
        json_path="test_results/bacon_shor_floquet.json",
    )
    write_csv_summary(res, "test_results/bacon_shor_summary.csv")
    write_summary(res, "test_results/bacon_shor_summary.txt")
    print(render_summary(res))
    print(
        "  wrote test_results/bacon_shor_floquet.json, "
        "test_results/bacon_shor_summary.csv, test_results/bacon_shor_summary.txt"
    )

    # Hard assertions: this example must demonstrate the central phenomenon.
    d = res["distances"]
    naive = d["naive_kernel"]["distance"]
    quot = d["benign_quotient_Bmax"]["distance"]
    assert naive is not None and quot is not None and naive < quot, (
        f"expected strict naive < benign-quotient separation, got {naive} vs {quot}"
    )
    assert res["verifier"]["accepted"], "Bacon-Shor certificate was rejected"
    assert d["bad_fault_under_claimed_Bmax"]["status"] == "UNSAT_BY_EXHAUSTION", (
        "low-weight bad-fault search did not exhaust"
    )


def step_figures() -> None:
    from figures.make_figures import main as make_figures

    rc = make_figures()
    if rc != 0:
        raise RuntimeError(f"make_figures returned nonzero exit code {rc}")
    expected = [
        "fig1_propagation", "fig2_spectrum", "fig3_pipeline", "fig4_structure",
    ]
    for name in expected:
        for ext in ("pdf", "png"):
            path = Path("figures") / f"{name}.{ext}"
            if not path.exists():
                raise FileNotFoundError(f"expected figure missing: {path}")


def main() -> int:
    steps = [
        ("Phase 1-4 intrinsic-construction tests", step_phase_tests),
        ("Negative / soundness tests (Bacon-Shor checker)", step_negative_tests),
        ("Pipeline demos (four built-in examples)", step_pipeline_demos),
        ("Depth-bearing worked example: 3x3 Floquet Bacon-Shor", step_bacon_shor),
        ("Publication figures (four paper PDFs/PNGs)", step_figures),
    ]
    results = [(title, _run_step(title, fn)) for title, fn in steps]

    _banner("SUMMARY")
    all_ok = True
    for title, ok in results:
        print(f"  [{'OK' if ok else 'FAIL'}] {title}")
        all_ok = all_ok and ok
    print("\n" + ("ALL STEPS PASSED" if all_ok else "SOME STEPS FAILED"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
