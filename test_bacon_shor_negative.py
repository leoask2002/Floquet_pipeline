#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Negative (soundness) tests for the Bacon-Shor certificate checker.

Each test corrupts exactly one part of an otherwise-valid certificate (or the
construction) and asserts the trusted checker REJECTS with the expected code.
A checker that accepts any of these would be unsound.
"""

from __future__ import annotations

import copy

import numpy as np

from proof_carrying_floquet_full_pipeline import (
    GF2,
    GF2_DTYPE,
    FloquetVerifier,
    LinearFaultMaps,
    BenignSubspace,
    DistanceEngine,
)
from bacon_shor_floquet import build_bacon_shor, assemble_certificate


def _codes(report):
    return {issue["code"] for issue in report.to_dict()["issues"]}


def test_baseline_accepts():
    """Sanity: the untouched certificate is accepted."""
    build = build_bacon_shor(periods=2)
    cert = assemble_certificate(build, claimed_distance=3)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert report.accepted, f"baseline rejected: {_codes(report)}"
    print("PASS baseline accepts")


def test_corrupt_delta_rejected():
    """Flipping a Delta entry breaks benign soundness (Delta . B^T != 0)."""
    build = build_bacon_shor(periods=2)
    cert = assemble_certificate(build, claimed_distance=3)
    Delta = cert.maps.Delta.copy()
    # Flip a single bit in a column that B actually uses, forcing Delta.B^T != 0.
    B = cert.benign.B
    col = int(np.flatnonzero(B[0])[0])
    Delta[0, col] ^= 1
    cert.maps = LinearFaultMaps(Delta=Delta, Lambda=cert.maps.Lambda)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report.accepted, "corrupt Delta accepted"
    assert "BENIGN_DETECTED" in _codes(report), _codes(report)
    print("PASS corrupt Delta rejected (BENIGN_DETECTED)")


def test_corrupt_benign_nonbenign_generator_rejected():
    """Adding a detected (non-benign) generator to B must be rejected."""
    build = build_bacon_shor(periods=2)
    maps = build.maps
    # A genuine logical fault: undetected but with nonzero logical effect.
    e_log = DistanceEngine.detector_logical_distance(
        LinearFaultMaps(Delta=maps.Delta, Lambda=maps.Lambda_total)
    )
    witness = np.array(e_log.witness, dtype=GF2_DTYPE).reshape(1, -1)
    assert not ((maps.Delta @ witness.T) % 2).any(), "witness should be undetected"
    assert ((maps.Lambda_total @ witness.T) % 2).any(), "witness should be logical"
    B_bad = np.vstack([maps.B_max, witness])
    cert = assemble_certificate(build, claimed_distance=3)
    cert.benign = BenignSubspace(B_bad)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report.accepted, "non-benign B accepted"
    assert "BENIGN_LOGICAL" in _codes(report), _codes(report)
    print("PASS corrupt benign (non-benign generator) rejected (BENIGN_LOGICAL)")


def test_corrupt_transport_witness_rejected():
    """Corrupting a transport witness breaks the transport equality."""
    build = build_bacon_shor(periods=2)
    cert = assemble_certificate(build, claimed_distance=3)
    cert.transport_witnesses = copy.deepcopy(cert.transport_witnesses)
    W = cert.transport_witnesses[0]
    Q = GF2.arr(W.Q).copy()
    Q[0, 0] ^= 1
    W.Q = Q
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report.accepted, "corrupt transport witness accepted"
    codes = _codes(report)
    assert ("TRANSPORT_EQUALITY" in codes) or ("TRANSPORT_COMMUTATION" in codes), codes
    print("PASS corrupt transport witness rejected (TRANSPORT_*)")


def test_corrupt_logical_frame_rejected():
    """Corrupting a logical frame makes it invalid for its stabilizer slice."""
    build = build_bacon_shor(periods=2)
    cert = assemble_certificate(build, claimed_distance=3)
    cert.logical_frames = copy.deepcopy(cert.logical_frames)
    frame = cert.logical_frames[0].frame
    frame[0, :] = frame[1, :]  # X-bar := Z-bar destroys the symplectic pairing
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report.accepted, "corrupt logical frame accepted"
    assert "INVALID_LOGICAL_FRAME" in _codes(report), _codes(report)
    print("PASS corrupt logical frame rejected (INVALID_LOGICAL_FRAME)")


def test_unsealed_boundary_weight1_fault_rejected():
    """Without the time-boundary cap a weight-1 undetected logical fault exists;
    the checker must reject the d=3 claim with a distance counterexample."""
    build = build_bacon_shor(periods=2, seal_boundary=False)
    maps = build.maps
    lfm = LinearFaultMaps(Delta=maps.Delta, Lambda=maps.Lambda_total)
    naive = DistanceEngine.naive_kernel_distance(lfm)
    det_log = DistanceEngine.detector_logical_distance(lfm)
    assert det_log.distance == 1, f"expected weight-1 boundary fault, got {det_log.distance}"
    cert = assemble_certificate(build, claimed_distance=3)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report.accepted, "unsealed boundary accepted at d=3"
    assert "DISTANCE_COUNTEREXAMPLE" in _codes(report), _codes(report)
    print(f"PASS unsealed boundary rejected (naive={naive.distance}, "
          f"det_log={det_log.distance}, DISTANCE_COUNTEREXAMPLE)")


if __name__ == "__main__":
    test_baseline_accepts()
    test_corrupt_delta_rejected()
    test_corrupt_benign_nonbenign_generator_rejected()
    test_corrupt_transport_witness_rejected()
    test_corrupt_logical_frame_rejected()
    test_unsealed_boundary_weight1_fault_rejected()
    print("\nALL NEGATIVE (SOUNDNESS) TESTS PASSED")
