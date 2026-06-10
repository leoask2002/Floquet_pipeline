#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Negative (soundness) tests for the Theta-load-bearing Floquet target.

These tests make the manuscript's R6 point operational: the record-dependent
logical term Theta is REQUIRED for soundness. A checker that drops Theta (uses
only the Pauli-pairing part Lambda_pauli of the logical map) classifies an
undetected free-record measflip as benign and OVER-CERTIFIES the distance; the
full checker, which tracks Theta, catches the fault and rejects the inflated
claim with the explicit Theta-routed witness.

Mirrors test_bacon_shor_negative.py in spirit: each test pins one soundness
obligation. A checker that accepts the inflated claim (or a Theta-blind checker
that we *pretend* is the real one) would be unsound.
"""

from __future__ import annotations

import numpy as np

from proof_carrying_floquet_full_pipeline import (
    GF2_DTYPE,
    FloquetVerifier,
    LinearFaultMaps,
    BenignSubspace,
    DistanceEngine,
)
from theta_toy_floquet import (
    build_theta_toy,
    assemble_certificate,
    blind_maps,
    find_theta_witness,
)


def _codes(report):
    return {issue["code"] for issue in report.to_dict()["issues"]}


def test_baseline_accepts_honest_claim():
    """The honest certificate (claimed distance = true distance 1) is accepted,
    and the checker actually verified the maps from the schedule."""
    build = build_theta_toy(periods=1)
    cert = assemble_certificate(build, claimed_distance=1)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert report.accepted, f"honest claim rejected: {_codes(report)}"
    assert report.results.get("maps_verified") is True, "maps not checker-verified"
    print("PASS baseline accepts honest claim (maps_verified=True)")


def test_theta_is_nonzero_and_load_bearing():
    """Theta is genuinely exercised: nonzero, and the true distance is STRICTLY
    below the Theta-blind distance."""
    build = build_theta_toy(periods=1)
    maps = build.maps
    assert maps.Theta.any(), "Theta is identically zero (example does not exercise it)"

    lfm_true = LinearFaultMaps(Delta=maps.Delta, Lambda=maps.Lambda_total)
    Lambda_pauli, _ = blind_maps(maps)
    lfm_blind = LinearFaultMaps(Delta=maps.Delta, Lambda=Lambda_pauli)

    d_true = DistanceEngine.detector_logical_distance(lfm_true).distance
    d_blind = DistanceEngine.detector_logical_distance(lfm_blind).distance
    assert d_true == 1, f"expected true distance 1, got {d_true}"
    assert d_blind == 2, f"expected Theta-blind distance 2, got {d_blind}"
    assert d_true < d_blind, "Theta is not load-bearing (true >= blind)"
    print(f"PASS Theta nonzero and load-bearing (d_true={d_true} < d_blind={d_blind})")


def test_theta_routed_witness_properties():
    """The witness e* is a single undetected measflip that is Pauli-benign but
    logically harmful only through Theta."""
    build = build_theta_toy(periods=1)
    maps = build.maps
    w = find_theta_witness(maps)
    k = build.k
    assert w["weight"] == 1, f"witness not weight 1: {w['weight']}"
    assert all(b == 0 for b in w["delta_syndrome"]), "witness is detected"
    assert w["lambda_pauli_effect"] == [0] * (2 * k), "witness not Pauli-benign"
    assert any(w["lambda_total_effect"]), "witness not logically harmful"
    print(f"PASS Theta-routed witness ok (e*={w['label']} on record "
          f"{w['record_generator']}@L{w['record_layer']}, Lambda_total={w['lambda_total_effect']})")


def test_true_checker_rejects_inflated_claim():
    """The full (Theta-aware) checker rejects the inflated distance claim d=2 with
    a DISTANCE_COUNTEREXAMPLE: the Theta-routed witness."""
    build = build_theta_toy(periods=1)
    cert = assemble_certificate(build, claimed_distance=2)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report.accepted, "inflated claim accepted by the full checker"
    assert "DISTANCE_COUNTEREXAMPLE" in _codes(report), _codes(report)
    bad = report.results["bad_fault_check"]
    assert bad["status"] == "FOUND" and bad["distance"] == 1, bad
    print("PASS full checker rejects inflated claim (DISTANCE_COUNTEREXAMPLE, weight 1)")


def test_theta_blind_checker_overcertifies():
    """The crux: a Theta-blind checker (Lambda_pauli, B_pauli) UNSOUNDLY certifies
    the inflated distance d=2, while the full checker (Lambda_total, B_max) refutes
    it with the same low-weight fault. Demonstrated at the DistanceEngine level so
    the contrast is exact (the verifier always tracks Theta, by construction)."""
    build = build_theta_toy(periods=1)
    maps = build.maps
    Lambda_pauli, B_pauli = blind_maps(maps)

    lfm_true = LinearFaultMaps(Delta=maps.Delta, Lambda=maps.Lambda_total)
    benign_true = BenignSubspace(maps.B_max)
    lfm_blind = LinearFaultMaps(Delta=maps.Delta, Lambda=Lambda_pauli)
    benign_blind = BenignSubspace(B_pauli)

    true_at_2 = DistanceEngine.bad_fault_for_claimed_distance(lfm_true, benign_true, 2)
    blind_at_2 = DistanceEngine.bad_fault_for_claimed_distance(lfm_blind, benign_blind, 2)

    assert true_at_2.status == "FOUND", f"full checker missed the fault: {true_at_2.status}"
    assert true_at_2.distance == 1, f"expected weight-1 witness, got {true_at_2.distance}"
    assert blind_at_2.status == "UNSAT_BY_EXHAUSTION", (
        f"Theta-blind checker did NOT over-certify: {blind_at_2.status}"
    )
    # The fault the full checker finds is exactly a Pauli-benign measflip.
    e = np.array(true_at_2.witness, dtype=GF2_DTYPE).reshape(1, -1)
    assert not ((Lambda_pauli @ e.T) % 2).any(), "counterexample is not Pauli-benign"
    assert ((maps.Lambda_total @ e.T) % 2).any(), "counterexample has no logical effect"
    print("PASS Theta-blind checker over-certifies d=2; full checker refutes it (weight 1)")


if __name__ == "__main__":
    test_baseline_accepts_honest_claim()
    test_theta_is_nonzero_and_load_bearing()
    test_theta_routed_witness_properties()
    test_true_checker_rejects_inflated_claim()
    test_theta_blind_checker_overcertifies()
    print("\nALL THETA NEGATIVE (SOUNDNESS) TESTS PASSED")
