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
  3. Theta negative / soundness tests for the time-dependent worked example
     (test_theta_negative.py).
  4. DRAT proof-carrying tests for the bad-fault UNSAT certificate
     (test_drat_artifact.py) -- skipped with a notice if cadical/drat-trim
     are not on PATH.
  4b. The independent soundness audit harness (audit_soundness_checks.py):
     21 checks that re-derive the spacetime maps and confirm the checker
     enforces exactly ker(Delta) cap W_{<d} subseteq B.
  5. The four built-in pipeline demos (proof_carrying_floquet_full_pipeline.py),
     writing results/all_demo_results.json and results/summary.csv.
  6. The depth-bearing worked example: the 3x3 Floquetified Bacon-Shor schedule
     (bacon_shor_floquet.py), writing the committed results bundle
     test_results/bacon_shor_floquet.json (+ .csv + .txt summary).
  7. The time-dependent (Theta) worked example: the n=4 [[4,1,2]] Floquet target
     (theta_toy_floquet.py), writing test_results/theta_toy_floquet.json
     (+ .csv + .txt summary).
  8. The DRAT cross-check self-test (drat_artifact.py): SAT/UNSAT decisions
     cross-checked vs brute force with drat-trim VERIFIED -- skipped with a
     notice if cadical/drat-trim are not on PATH.
  9. The publication figures (figures/make_figures.py), regenerating the seven
     paper PDFs/PNGs plus the two console panels into figures/ from the same
     certificate data.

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


def step_theta_negative() -> None:
    import test_theta_negative as t

    t.test_baseline_accepts_honest_claim()
    t.test_theta_is_nonzero_and_load_bearing()
    t.test_theta_routed_witness_properties()
    t.test_true_checker_rejects_inflated_claim()
    t.test_theta_blind_checker_overcertifies()


def step_drat_tests() -> None:
    from drat_artifact import tools_available

    if not tools_available():
        print("  [SKIP] cadical/drat-trim not on PATH; DRAT proof-carrying "
              "tests skipped (brute force remains authoritative)")
        return
    import test_drat_artifact as t

    t.test_honest_pi_d_accepted()
    t.test_corrupted_drat_rejected()
    t.test_truncated_drat_rejected()
    t.test_wrong_distance_proof_rejected()
    t.test_overclaim_sat_counterexample()
    print("  all 5 DRAT proof-carrying tests passed")


def step_audit_soundness() -> None:
    from audit_soundness_checks import main as audit_main

    rc = audit_main()
    if rc != 0:
        raise RuntimeError(
            f"audit_soundness_checks reported failures (exit code {rc})"
        )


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


def step_theta_example() -> None:
    from theta_toy_floquet import (
        run as run_theta,
        write_csv_summary,
        write_summary,
        render_summary,
    )

    os.makedirs("test_results", exist_ok=True)
    res = run_theta(
        periods=1,
        claimed_distance=1,
        json_path="test_results/theta_toy_floquet.json",
    )
    write_csv_summary(res, "test_results/theta_toy_summary.csv")
    write_summary(res, "test_results/theta_toy_summary.txt")
    print(render_summary(res))
    print(
        "  wrote test_results/theta_toy_floquet.json, "
        "test_results/theta_toy_summary.csv, test_results/theta_toy_summary.txt"
    )

    # Hard assertions: this example must exercise Theta end-to-end.
    assert res["summary"].get("theta_nonzero"), "Theta is zero (not time-dependent)"
    assert res["theta_load_bearing"], (
        f"Theta not load-bearing: true={res['true_distance']} "
        f"blind={res['theta_blind_distance']}"
    )
    assert res["verifier_honest_claim"]["report"]["accepted"], (
        "verifier rejected the honest Theta claim"
    )
    assert not res["verifier_inflated_claim"]["report"]["accepted"], (
        "verifier accepted the Theta-blind inflated claim"
    )


def step_drat_crosscheck() -> None:
    from drat_artifact import tools_available, main as drat_main

    if not tools_available():
        print("  [SKIP] cadical/drat-trim not on PATH; DRAT cross-check "
              "skipped (brute force remains authoritative)")
        return
    rc = drat_main()
    if rc != 0:
        raise RuntimeError(f"drat_artifact cross-check returned nonzero exit code {rc}")


def step_figures() -> None:
    from figures.make_figures import main as make_figures

    rc = make_figures()
    if rc != 0:
        raise RuntimeError(f"make_figures returned nonzero exit code {rc}")
    # Vector PDF + PNG figures (paper) ...
    figures = [
        "fig1_propagation", "fig2_spectrum", "fig3_pipeline", "fig4_structure",
        "fig5_theta", "fig6_schedule", "fig7_static",
    ]
    for name in figures:
        for ext in ("pdf", "png"):
            path = Path("figures") / f"{name}.{ext}"
            if not path.exists():
                raise FileNotFoundError(f"expected figure missing: {path}")
    # ... plus the rendered repo-only console panels (PNG only).
    for name in ("panel_ci", "panel_verify"):
        path = Path("figures") / f"{name}.png"
        if not path.exists():
            raise FileNotFoundError(f"expected panel missing: {path}")


# Single source of truth for the ordered step list: main() runs it, and
# figures/make_figures.py:panel_ci imports STEPS so the rendered CI panel can
# never drift from the actual suite.
STEPS = [
    ("Phase 1-4 intrinsic-construction tests", step_phase_tests),
    ("Negative / soundness tests (Bacon-Shor checker)", step_negative_tests),
    ("Theta negative / soundness tests (time-dependent example)", step_theta_negative),
    ("DRAT proof-carrying tests (bad-fault UNSAT certificate)", step_drat_tests),
    ("Independent soundness audit harness (21 checks)", step_audit_soundness),
    ("Pipeline demos (four built-in examples)", step_pipeline_demos),
    ("Depth-bearing worked example: 3x3 Floquet Bacon-Shor", step_bacon_shor),
    ("Time-dependent (Theta) worked example: n=4 [[4,1,2]]", step_theta_example),
    ("DRAT cross-check self-test (vs brute force, drat-trim VERIFIED)", step_drat_crosscheck),
    ("Publication figures (seven paper PDFs/PNGs + two console panels)", step_figures),
]


def main() -> int:
    results = [(title, _run_step(title, fn)) for title, fn in STEPS]

    _banner("SUMMARY")
    all_ok = True
    for title, ok in results:
        print(f"  [{'OK' if ok else 'FAIL'}] {title}")
        all_ok = all_ok and ok
    print("\n" + ("ALL STEPS PASSED" if all_ok else "SOME STEPS FAILED"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
