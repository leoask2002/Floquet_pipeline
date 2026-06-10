#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for the intrinsic spacetime construction (Phases 1-4)."""

from __future__ import annotations

import numpy as np

from proof_carrying_floquet_full_pipeline import (
    GF2,
    GF2_DTYPE,
    SymplecticSpace,
    make_three_qubit_floquet_toy,
)
from floquet_spacetime import (
    UnrolledSchedule,
    SpacetimeFaultModel,
    propagate_records,
    build_omega,
    build_delta,
    build_spacetime_maps,
)


def _col(maps_or_fm, key):
    return maps_or_fm.pauli_index[key]


def test_phase1_omega_repetition():
    """Phase 1: Omega reproduces known anticommutation record flips."""
    space = SymplecticSpace(3)
    S_init = np.vstack([space.pauli(z=[1, 2]), space.pauli(z=[2, 3])])
    layer = np.vstack([space.pauli(z=[1, 2]), space.pauli(z=[2, 3])])
    sched = UnrolledSchedule(space=space, S_init=S_init, layers=[layer])
    fm = SpacetimeFaultModel(sched)
    Omega = build_omega(sched, fm)

    # X1@t0 anticommutes with Z1Z2 (record 0) only.
    assert list(Omega[:, fm.pauli_index[(0, 0, "X")]]) == [1, 0]
    # X2@t0 anticommutes with both.
    assert list(Omega[:, fm.pauli_index[(0, 1, "X")]]) == [1, 1]
    # X3@t0 anticommutes with Z2Z3 (record 1) only.
    assert list(Omega[:, fm.pauli_index[(0, 2, "X")]]) == [0, 1]
    # Z faults commute with Z stabilizers -> no flips.
    assert list(Omega[:, fm.pauli_index[(0, 0, "Z")]]) == [0, 0]
    print("PASS phase1 omega repetition")


def test_phase2_delta_reproduces_handbuilt():
    """Phase 2: Delta reproduces the hand-built repetition detector map."""
    space = SymplecticSpace(3)
    S_init = np.vstack([space.pauli(z=[1, 2]), space.pauli(z=[2, 3])])
    layer = np.vstack([space.pauli(z=[1, 2]), space.pauli(z=[2, 3])])
    sched = UnrolledSchedule(space=space, S_init=S_init, layers=[layer])
    fm = SpacetimeFaultModel(sched)
    prop = propagate_records(sched)
    Omega = build_omega(sched, fm)
    Delta = build_delta(prop.detectors, Omega)

    cols = [fm.pauli_index[(0, q, "X")] for q in range(3)]
    sub = Delta[:, cols]
    expected = np.array([[1, 1, 0], [0, 1, 1]], dtype=GF2_DTYPE)
    # Detector rows are a canonical basis; compare as row spaces of the submatrix
    # together with the identity detector structure.
    assert sub.shape == (2, 3), f"unexpected detector count: {sub.shape}"
    assert GF2.same_rowspace(sub, expected), f"Delta submatrix=\n{sub}"
    print("PASS phase2 delta reproduces hand-built")


def test_phase3_lambda_logical_vs_stabilizer():
    """Phase 3: logical insertion flips Lambda; stabilizer insertion does not."""
    cert, _ = make_three_qubit_floquet_toy()
    space = cert.protocol.space
    S_init = cert.protocol.S0.generators
    layers = [L.measurements for L in cert.protocol.layers]
    sched = UnrolledSchedule(space=space, S_init=S_init, layers=layers)
    maps = build_spacetime_maps(
        sched, cert.logical_frames, cert.transport_witnesses, cert.k
    )
    fm = maps.fault_model
    L = sched.L  # final slot index

    # Insert logical X = X1X2X3 at final slot -> nonzero logical effect, undetected.
    e_logical = np.zeros(fm.N, dtype=GF2_DTYPE)
    for q in range(3):
        e_logical[fm.pauli_index[(L, q, "X")]] = 1
    lam = (maps.Lambda_total @ e_logical) % 2
    det = (maps.Delta @ e_logical) % 2
    assert lam.any(), "logical insertion should have nonzero logical effect"
    assert not det.any(), "logical operator should be undetected"

    # Insert stabilizer Z1Z2 (in S_final) at final slot -> benign (Lambda=0, Delta=0).
    e_stab = np.zeros(fm.N, dtype=GF2_DTYPE)
    e_stab[fm.pauli_index[(L, 0, "Z")]] = 1
    e_stab[fm.pauli_index[(L, 1, "Z")]] = 1
    lam2 = (maps.Lambda_total @ e_stab) % 2
    det2 = (maps.Delta @ e_stab) % 2
    assert not lam2.any(), "stabilizer insertion should have no logical effect"
    assert not det2.any(), "stabilizer insertion should be undetected"
    print("PASS phase3 lambda logical vs stabilizer")


def test_phase4_benign_soundness():
    """Phase 4: B_stab subseteq ker(Delta) ∩ ker(Lambda) (the key self-test)."""
    cert, _ = make_three_qubit_floquet_toy()
    space = cert.protocol.space
    S_init = cert.protocol.S0.generators
    layers = [L.measurements for L in cert.protocol.layers]
    sched = UnrolledSchedule(space=space, S_init=S_init, layers=layers)
    maps = build_spacetime_maps(
        sched, cert.logical_frames, cert.transport_witnesses, cert.k
    )

    assert GF2.rank(maps.B_stab) > 0, "B_stab should be nonempty"
    # Delta . B_stab^T = 0
    if maps.Delta.size:
        prod = (maps.Delta @ maps.B_stab.T) % 2
        assert not prod.any(), "some benign generator is DETECTED by Delta"
    # Lambda . B_stab^T = 0
    prodL = (maps.Lambda_total @ maps.B_stab.T) % 2
    assert not prodL.any(), "some benign generator has nonzero logical effect"

    # B_stab subseteq B_max
    for row in maps.B_stab:
        assert GF2.in_rowspace(row.reshape(1, -1), maps.B_max), "B_stab not in B_max"
    print("PASS phase4 benign soundness (B_stab subseteq ker Delta ∩ ker Lambda)")


if __name__ == "__main__":
    test_phase1_omega_repetition()
    test_phase2_delta_reproduces_handbuilt()
    test_phase3_lambda_logical_vs_stabilizer()
    test_phase4_benign_soundness()
    print("\nALL PHASE 1-4 TESTS PASSED")
