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
    FloquetCertificate,
    FloquetProtocol,
    FloquetVerifier,
    LinearFaultMaps,
    BenignSubspace,
    DistanceEngine,
    MeasurementLayer,
)
from floquet_spacetime import (
    build_spacetime_maps,
    propagate_records,
    find_transport_witness_linear,
    UnrolledSchedule,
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


def test_fabricated_maps_rejected_by_recomputation():
    """Trust model: fabricated maps are caught by schedule re-derivation.

    A generator fabricates Lambda = 0 (claiming NO fault has any logical effect)
    together with a matching benign space B = ker(Delta). This is internally
    consistent: Delta.B^T = 0, Lambda.B^T = 0, and no undetected fault lies
    outside B, so every map-relative check passes and a checker that TRUSTS the
    supplied maps accepts it (falsely certifying unbounded distance). The trusted
    checker re-derives Lambda from the schedule and rejects the mismatch.
    """
    build = build_bacon_shor(periods=2)
    maps = build.maps
    Lambda_fake = np.zeros_like(maps.Lambda_total)
    B_fake = GF2.nullspace(maps.Delta)  # ker(Delta): Delta . B_fake^T = 0
    cert = assemble_certificate(build, claimed_distance=3)
    cert.maps = LinearFaultMaps(Delta=maps.Delta.copy(), Lambda=Lambda_fake)
    cert.benign = BenignSubspace(B_fake)

    # A checker that trusts the supplied maps is fooled.
    cert.spacetime_maps = False
    report_trusting = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert report_trusting.accepted, (
        "fabricated maps should slip past a map-trusting checker: "
        f"{_codes(report_trusting)}"
    )

    # The trusted checker re-derives Lambda from the schedule and rejects.
    cert.spacetime_maps = True
    report_trusted = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report_trusted.accepted, "fabricated maps accepted by trusted checker"
    assert "LAMBDA_NOT_DERIVED_FROM_SCHEDULE" in _codes(report_trusted), _codes(report_trusted)
    print("PASS fabricated maps rejected by recomputation (LAMBDA_NOT_DERIVED_FROM_SCHEDULE)")


def test_truncated_pauli_slot_closure_rejected():
    """Trust model: an unsound DECLARED closure is rejected even with honest maps.

    A generator declares max_pauli_slot=0 (excluding almost all spacetime Pauli
    faults) and HONESTLY builds Delta/Lambda/B under that truncated fault model.
    The supplied maps therefore exactly match the checker's re-derivation under the
    declared closure, so the equality check alone would pass and certify an inflated
    distance. The checker independently validates the closure and rejects it.
    """
    build = build_bacon_shor(periods=2)
    fake = build_spacetime_maps(
        build.schedule, build.logical_frames, build.transport, build.k,
        max_pauli_slot=0, ideal_readout=True,
    )
    cert = FloquetCertificate(
        protocol=build.protocol,
        k=build.k,
        logical_frames=build.logical_frames,
        transport_witnesses=build.transport,
        fault_model=None,
        maps=LinearFaultMaps(Delta=fake.Delta, Lambda=fake.Lambda_total),
        benign=BenignSubspace(fake.B_max),
        claimed_distance=3,
        spacetime_maps=True,
        max_pauli_slot=0,
        ideal_readout=True,
    )
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report.accepted, "truncated-closure certificate was accepted"
    assert "CLOSURE_PAULI_SLOT_UNSOUND" in _codes(report), _codes(report)
    print("PASS truncated Pauli-slot closure rejected (CLOSURE_PAULI_SLOT_UNSOUND)")


def test_partial_ideal_readout_closure_rejected():
    """Trust model: a falsely-declared ideal readout is rejected with honest maps.

    The final readout layer is shrunk to a strict subset of the pre-readout ISG
    (drop one generator). That dropped generator is redundant, so the ISG sequence
    is unchanged: the layer stays isotropic, the rank profile and logical frames
    remain valid, and maps/transport rebuilt honestly under ideal_readout=True
    match the checker's re-derivation. But declaring those incomplete readout
    records noiseless is UNSOUND (a fault flipping the unread stabilizer escapes),
    so the checker validates the readout structurally and rejects it. This isolates
    the CLOSURE_READOUT_NOT_IDEAL branch (all other obligations pass).
    """
    build = build_bacon_shor(periods=2)
    space = build.space
    full_layers = [layer.measurements for layer in build.protocol.layers]
    partial_final = full_layers[-1][:-1]  # drop one ISG generator (still isotropic)
    new_layers = full_layers[:-1] + [partial_final]

    protocol = FloquetProtocol(
        space=space,
        S0=build.protocol.S0,
        layers=[
            MeasurementLayer(space, M, name=f"M{t}", time_index=t)
            for t, M in enumerate(new_layers)
        ],
        name="bacon_shor_partial_readout",
    )
    schedule = UnrolledSchedule(
        space=space,
        S_init=protocol.S0.generators,
        layers=[layer.measurements for layer in protocol.layers],
    )
    prop = propagate_records(schedule)
    stabs = prop.stabs
    frames = build.logical_frames  # still valid: the ISG sequence is unchanged
    transport = []
    for t in range(schedule.L):
        W = find_transport_witness_linear(
            stabs[t], protocol.layers[t], stabs[t + 1], frames[t], frames[t + 1]
        )
        assert W is not None, f"transport solve failed at layer {t}"
        transport.append(W)

    maps = build_spacetime_maps(
        schedule, frames, transport, build.k,
        max_pauli_slot=schedule.L - 1, ideal_readout=True, prop=prop,
    )
    cert = FloquetCertificate(
        protocol=protocol,
        k=build.k,
        logical_frames=frames,
        transport_witnesses=transport,
        fault_model=None,
        maps=LinearFaultMaps(Delta=maps.Delta, Lambda=maps.Lambda_total),
        benign=BenignSubspace(maps.B_max),
        claimed_distance=3,
        spacetime_maps=True,
        max_pauli_slot=schedule.L - 1,
        ideal_readout=True,
    )
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report.accepted, "partial-readout certificate was accepted"
    assert "CLOSURE_READOUT_NOT_IDEAL" in _codes(report), _codes(report)
    # The map re-derivation itself must still agree (only the closure is unsound).
    assert "DELTA_NOT_DERIVED_FROM_SCHEDULE" not in _codes(report), _codes(report)
    assert "LAMBDA_NOT_DERIVED_FROM_SCHEDULE" not in _codes(report), _codes(report)
    print("PASS partial ideal readout rejected (CLOSURE_READOUT_NOT_IDEAL)")


if __name__ == "__main__":
    test_baseline_accepts()
    test_corrupt_delta_rejected()
    test_corrupt_benign_nonbenign_generator_rejected()
    test_corrupt_transport_witness_rejected()
    test_corrupt_logical_frame_rejected()
    test_unsealed_boundary_weight1_fault_rejected()
    test_fabricated_maps_rejected_by_recomputation()
    test_truncated_pauli_slot_closure_rejected()
    test_partial_ideal_readout_closure_rejected()
    print("\nALL NEGATIVE (SOUNDNESS) TESTS PASSED")
