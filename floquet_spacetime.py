#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
floquet_spacetime.py

Intrinsic spacetime construction for the proof-carrying Floquet pipeline.

This module is the mathematical core that the original scaffold left as a TODO:
it CONSTRUCTS, directly from a finite measurement schedule, the objects that were
previously hand-supplied:

    Omega : faults  -> measurement records        (fault-to-record map)
    D     : records -> detector events            (detector definitions)
    Delta = D . Omega : faults -> detector events
    Lambda_total : faults -> logical effect (residual Pauli pairing + Theta term)
    B_stab : intrinsic benign subspace (stabilizer insertions)

Everything is exact over GF(2) in the binary symplectic representation. The
construction reuses the trusted primitives in proof_carrying_floquet_full_pipeline.py
(GF2 algebra, SymplecticSpace, stabilizer updates, transport witnesses).

KEY CORRECTNESS POINTS (flagged by architecture review):

  * Time-boundary closure. The schedule must be unrolled with an ideal initial
    stabilizer group S_init and an ideal final logical readout. Otherwise late
    faults are undetected-but-harmful and certification is unsound.

  * Theta term. The logical readout depends on measurement records through the
    logical-frame transport, not only on the residual Pauli. Omitting Theta
    silently misclassifies harmful measurement-flip faults as benign. Theta is
    derived here from the transport witnesses (C_t, Q_t) and the record
    functionals rho_t.

  * Y is its own fault column (weight 1). Encoding Y = X+Z would inflate its
    weight to 2 and over-certify distance.

  * GF(2) sign neglect is safe: Delta and Lambda measure record/logical FLIPS
    relative to the fault-free reference run, so measurement signs drop out.

  * Benign soundness, not completeness. The checker only needs
        B_stab subseteq ker(Delta) ∩ ker(Lambda_total).
    A smaller B is conservative (it never over-claims distance). B_max =
    ker(Delta) ∩ ker(Lambda_total) is computed as a cross-check / the largest
    defensible benign space.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np

from proof_carrying_floquet_full_pipeline import (
    GF2,
    GF2_DTYPE,
    SymplecticSpace,
    StabilizerSubspace,
    MeasurementLayer,
    LogicalFrame,
    TransportWitness,
    update_stabilizer,
)


# =============================================================================
# GF(2) linear solvers (efficient; replace brute-force membership in core paths)
# =============================================================================


def gf2_linsolve(M: np.ndarray, B: np.ndarray) -> Optional[np.ndarray]:
    """Solve M @ Y = B over GF(2).

    Args:
        M: (p, r) matrix.
        B: (p, m) matrix (each column an independent right-hand side).

    Returns:
        Y of shape (r, m) with M @ Y == B (mod 2), or None if any column has no
        solution. Free variables are set to 0 (a particular solution).
    """
    M = GF2.arr(M)
    B = GF2.arr(B)
    if M.size == 0:
        # No constraints: M is (p, r) with p rows all zero or r==0.
        p = M.shape[0] if M.ndim == 2 else 0
        r = M.shape[1] if M.ndim == 2 else 0
        if B.size == 0:
            return np.zeros((r, 0), dtype=GF2_DTYPE)
        # Solvable iff B is all zero.
        if np.any(B % 2 != 0):
            return None
        return np.zeros((r, B.shape[1]), dtype=GF2_DTYPE)

    p, r = M.shape
    m = B.shape[1] if B.ndim == 2 else 1
    B = B.reshape(p, m)

    aug = np.concatenate([M.copy() % 2, B.copy() % 2], axis=1).astype(GF2_DTYPE)
    pivot_cols: list[int] = []
    pivot_rows: list[int] = []
    row = 0
    for col in range(r):
        piv = None
        for i in range(row, p):
            if aug[i, col]:
                piv = i
                break
        if piv is None:
            continue
        if piv != row:
            aug[[row, piv]] = aug[[piv, row]]
        for i in range(p):
            if i != row and aug[i, col]:
                aug[i] ^= aug[row]
        pivot_cols.append(col)
        pivot_rows.append(row)
        row += 1
        if row == p:
            break

    # Consistency: any row with all-zero M-part but nonzero B-part is contradictory.
    for i in range(p):
        if not aug[i, :r].any() and aug[i, r:].any():
            return None

    Y = np.zeros((r, m), dtype=GF2_DTYPE)
    for pc, pr in zip(pivot_cols, pivot_rows):
        Y[pc, :] = aug[pr, r:]
    return Y


def gf2_left_solve(A: np.ndarray, V: np.ndarray) -> Optional[np.ndarray]:
    """Solve X @ A = V over GF(2), returning X with one row per row of V.

    Equivalent to solving A^T @ X^T = V^T. Returns None if any row of V is not in
    the row space of A.
    """
    A = GF2.arr(A)
    V = GF2.arr(V)
    if V.ndim == 1:
        V = V.reshape(1, -1)
    Xt = gf2_linsolve(A.T, V.T)
    if Xt is None:
        return None
    return Xt.T.astype(GF2_DTYPE)


def find_transport_witness_linear(
    S: "StabilizerSubspace",
    M: "MeasurementLayer",
    S_next: "StabilizerSubspace",
    L: "LogicalFrame",
    L_next: "LogicalFrame",
) -> Optional["TransportWitness"]:
    """Linear (Gaussian-elimination) transport witness solver.

    Replaces the exponential brute-force search. Solves, per logical row i:
        (1) c_i : (L[i] + c_i.S) commutes with M   ->  c_i (S J M^T) = L[i] J M^T
        (2) q_i : L_next[i] = (L[i] + c_i.S) + q_i.S_next
    Returns None if either system is unsolvable (invalid frames).
    """
    space = S.space
    Sg = S.generators
    Sng = S_next.generators
    Mg = M.measurements
    C_rows: list[np.ndarray] = []
    Q_rows: list[np.ndarray] = []
    for i in range(2 * L.k):
        ell = L.frame[i].reshape(1, -1)
        ell_next = L_next.frame[i].reshape(1, -1)
        A = (Sg @ space.J @ Mg.T) % 2
        b = (ell @ space.J @ Mg.T) % 2
        c = gf2_left_solve(A, b)
        if c is None:
            return None
        c = c.reshape(1, Sg.shape[0]) if Sg.shape[0] else np.zeros((1, 0), dtype=GF2_DTYPE)
        rep = (ell ^ ((c @ Sg) % 2)) % 2 if Sg.shape[0] else ell.copy()
        rhs = (ell_next ^ rep) % 2
        if Sng.shape[0]:
            q = gf2_left_solve(Sng, rhs)
            if q is None:
                return None
            q = q.reshape(1, Sng.shape[0])
        else:
            if rhs.any():
                return None
            q = np.zeros((1, 0), dtype=GF2_DTYPE)
        C_rows.append(c.flatten())
        Q_rows.append(q.flatten())

    C = np.vstack(C_rows).astype(GF2_DTYPE) if C_rows else np.zeros((0, Sg.shape[0]), dtype=GF2_DTYPE)
    Q = np.vstack(Q_rows).astype(GF2_DTYPE) if Q_rows else np.zeros((0, Sng.shape[0]), dtype=GF2_DTYPE)
    return TransportWitness(C=C, Q=Q, time_index=M.time_index)


# =============================================================================
# Schedule description (unrolled, with explicit measured generators)
# =============================================================================


@dataclass
class UnrolledSchedule:
    """A finite, unrolled Pauli-measurement schedule.

    Attributes:
        space: symplectic space V_n.
        S_init: row basis of the ideal initial stabilizer group S_0.
        layers: list of measured-generator matrices; layers[t] has one ROW per
            physical measurement at layer t (each row is one record). Rows need
            not be independent (a dependency yields a spatial detector).
    """

    space: SymplecticSpace
    S_init: np.ndarray
    layers: list[np.ndarray]

    def __post_init__(self) -> None:
        self.S_init = GF2.rowspace_basis(self.S_init, width=self.space.width)
        self.layers = [GF2.arr(L, width=self.space.width) for L in self.layers]

    @property
    def n(self) -> int:
        return self.space.n

    @property
    def L(self) -> int:
        return len(self.layers)


# =============================================================================
# Spacetime fault model
# =============================================================================

_PAULI_KINDS = ("X", "Y", "Z")


@dataclass
class SpacetimeFaultModel:
    """Enumerates spacetime fault mechanisms for an unrolled schedule.

    Mechanisms:
      * Single-qubit Pauli P in {X, Y, Z} inserted at slot t in {0..L}
        (slot t = just before layer t; slot L = after the final layer).
        A Pauli inserted at slot t persists to the end and is registered by every
        later measurement it anticommutes with.
      * One measurement-outcome flip per physical measurement (per record).
    """

    schedule: UnrolledSchedule
    max_pauli_slot: Optional[int] = None  # cap on Pauli-insertion slot (default L)
    ideal_readout: bool = False  # if True, final layer's records carry no measflip faults
    # filled in __post_init__
    pauli_index: dict = field(default_factory=dict)   # (slot, qubit, P) -> column
    labels: list = field(default_factory=list)
    pauli_rows: list = field(default_factory=list)     # 1x2n Pauli for pauli faults; None for measflip
    pauli_slot: list = field(default_factory=list)      # slot for pauli faults; None for measflip
    measflip_record: list = field(default_factory=list) # record index for measflip faults; None otherwise

    def __post_init__(self) -> None:
        space = self.schedule.space
        L = self.schedule.L
        n = self.schedule.n

        self.pauli_index = {}
        self.labels = []
        self.pauli_rows = []
        self.pauli_slot = []
        self.measflip_record = []

        # Pauli faults: slots 0..top, qubits 0..n-1, P in {X,Y,Z}.
        top = L if self.max_pauli_slot is None else self.max_pauli_slot
        for slot in range(top + 1):
            for q in range(n):
                for P in _PAULI_KINDS:
                    if P == "X":
                        row = space.pauli(x=[q + 1])
                    elif P == "Z":
                        row = space.pauli(z=[q + 1])
                    else:  # Y
                        row = space.pauli(x=[q + 1], z=[q + 1])
                    self.pauli_index[(slot, q, P)] = len(self.labels)
                    self.labels.append(f"{P}{q+1}@t{slot}")
                    self.pauli_rows.append(row.reshape(1, -1))
                    self.pauli_slot.append(slot)
                    self.measflip_record.append(None)

        # Measurement-flip faults: one per record.
        # Record indexing must match build_record_index().
        rec_base = self.n_pauli
        ridx = 0
        last_layer = len(self.schedule.layers) - 1
        for t, layer in enumerate(self.schedule.layers):
            g = layer.shape[0]
            for j in range(g):
                if not (self.ideal_readout and t == last_layer):
                    self.labels.append(f"Mflip@t{t},m{j}")
                    self.pauli_rows.append(None)
                    self.pauli_slot.append(None)
                    self.measflip_record.append(ridx)
                ridx += 1
        self._n_records = ridx
        self._rec_base = rec_base

    @property
    def n_pauli(self) -> int:
        return len(self.pauli_index)

    @property
    def N(self) -> int:
        return len(self.labels)

    @property
    def n_records(self) -> int:
        return self._n_records


# =============================================================================
# Record index helpers
# =============================================================================


def build_record_index(schedule: UnrolledSchedule):
    """Return (record_layer, record_row, layer_base).

    record_layer[r] = layer index of record r.
    record_row[r]   = 1x2n Pauli row of the measured generator for record r.
    layer_base[t]   = first record index of layer t.
    """
    record_layer: list[int] = []
    record_row: list[np.ndarray] = []
    layer_base: list[int] = []
    idx = 0
    for t, layer in enumerate(schedule.layers):
        layer_base.append(idx)
        for j in range(layer.shape[0]):
            record_layer.append(t)
            record_row.append(layer[j].reshape(1, -1))
            idx += 1
    return record_layer, record_row, layer_base


# =============================================================================
# Augmented stabilizer propagation -> record functionals rho_t and detectors D
# =============================================================================


@dataclass
class PropagationResult:
    stabs: list[StabilizerSubspace]       # canonical stabilizer sequence S_0..S_L
    rho: list[np.ndarray]                  # rho[t]: (rank(S_t) x R) record functionals
    detectors: np.ndarray                  # D: (num_detectors x R) over record space
    n_records: int


def propagate_records(schedule: UnrolledSchedule) -> PropagationResult:
    """Forward pass building record functionals and detector definitions.

    Augmented rows [pauli | rec] mean: stabilizer element `pauli` has eigenvalue
    equal to (fixed init sign) XOR parity(records in `rec`). Init-pinned rows have
    rec = 0. A newly measured generator gets rec = its own record unit vector.

    Detectors are emitted whenever a measured generator is already determined
    (its Pauli is a combination of currently-known augmented stabilizers): the
    detector is (predicted record functional) XOR (the new record unit).
    """
    space = schedule.space
    width = space.width
    record_layer, record_row, layer_base = build_record_index(schedule)
    R = len(record_layer)

    # Canonical stabilizer sequence (matches transport-witness conventions).
    S0 = StabilizerSubspace(space, schedule.S_init, name="S0")
    stabs: list[StabilizerSubspace] = [S0]
    rho: list[np.ndarray] = [np.zeros((S0.rank, R), dtype=GF2_DTYPE)]
    detector_rows: list[np.ndarray] = []

    # Augmented basis for current stabilizer group: pauli part + rec part.
    cur_pauli = S0.generators.copy()
    cur_rec = np.zeros((S0.rank, R), dtype=GF2_DTYPE)

    for t, layer in enumerate(schedule.layers):
        M = GF2.rowspace_basis(layer, width=width)  # Pauli span of the layer
        meas_rows = layer  # individual measured generators (one record each)

        # ---- 1. Survivors: S_t ∩ M^perp, carrying record functionals. ----
        if cur_pauli.shape[0] == 0 or M.shape[0] == 0:
            surv_pauli = cur_pauli.copy()
            surv_rec = cur_rec.copy()
        else:
            constraint = (cur_pauli @ space.J @ M.T) % 2  # (rows x |M|)
            Csurv = GF2.left_nullspace(constraint)         # combos commuting with M
            if Csurv.size == 0:
                surv_pauli = np.zeros((0, width), dtype=GF2_DTYPE)
                surv_rec = np.zeros((0, R), dtype=GF2_DTYPE)
            else:
                surv_pauli = (Csurv @ cur_pauli) % 2
                surv_rec = (Csurv @ cur_rec) % 2

        # ---- 2. Process measured generators: detectors + augment. ----
        aug_pauli = surv_pauli.astype(GF2_DTYPE)
        aug_rec = surv_rec.astype(GF2_DTYPE)
        for j in range(meas_rows.shape[0]):
            m = meas_rows[j].reshape(1, -1).astype(GF2_DTYPE)
            rec_unit = np.zeros((1, R), dtype=GF2_DTYPE)
            rec_unit[0, layer_base[t] + j] = 1

            if aug_pauli.shape[0] > 0:
                c = gf2_left_solve(aug_pauli, m)
            else:
                c = None
            if c is not None:
                # Predetermined -> detector.
                r_pred = (c @ aug_rec) % 2
                det = (r_pred ^ rec_unit).astype(GF2_DTYPE)
                if det.any():
                    detector_rows.append(det.flatten())
                # do not add a redundant row
            else:
                aug_pauli = np.vstack([aug_pauli, m]).astype(GF2_DTYPE)
                aug_rec = np.vstack([aug_rec, rec_unit]).astype(GF2_DTYPE)

        # ---- 3. Canonicalize augmented basis to match update_stabilizer. ----
        ML = MeasurementLayer(space, M, name=f"M{t}", time_index=t)
        S_next = update_stabilizer(stabs[t], ML, name=f"S{t+1}")
        # Express each canonical generator in the augmented basis to get rho.
        if S_next.rank == 0:
            rho_next = np.zeros((0, R), dtype=GF2_DTYPE)
        else:
            coeffs = gf2_left_solve(aug_pauli, S_next.generators)
            if coeffs is None:
                raise RuntimeError(
                    f"Canonical S{t+1} not in span of augmented basis (layer {t})."
                )
            rho_next = (coeffs @ aug_rec) % 2

        stabs.append(S_next)
        rho.append(rho_next.astype(GF2_DTYPE))
        cur_pauli = S_next.generators.copy()
        cur_rec = rho_next.astype(GF2_DTYPE)

    if detector_rows:
        D = GF2.rowspace_basis(np.vstack(detector_rows), width=R)
    else:
        D = np.zeros((0, R), dtype=GF2_DTYPE)

    return PropagationResult(stabs=stabs, rho=rho, detectors=D, n_records=R)


# =============================================================================
# Omega (fault -> record), Delta = D . Omega
# =============================================================================


def build_omega(schedule: UnrolledSchedule, fm: SpacetimeFaultModel) -> np.ndarray:
    """Return Omega: (R x N) fault-to-record map over GF(2)."""
    space = schedule.space
    record_layer, record_row, _ = build_record_index(schedule)
    R = len(record_layer)
    N = fm.N
    Omega = np.zeros((R, N), dtype=GF2_DTYPE)

    for col in range(N):
        prow = fm.pauli_rows[col]
        if prow is not None:
            slot = fm.pauli_slot[col]
            for r in range(R):
                if record_layer[r] >= slot:
                    if space.lambda_pair(prow, record_row[r]) == 1:
                        Omega[r, col] = 1
        else:
            r = fm.measflip_record[col]
            Omega[r, col] = 1
    return Omega


def build_delta(D: np.ndarray, Omega: np.ndarray) -> np.ndarray:
    """Delta = D @ Omega over GF(2): (num_detectors x N)."""
    D = GF2.arr(D)
    Omega = GF2.arr(Omega)
    if D.size == 0:
        return np.zeros((0, Omega.shape[1]), dtype=GF2_DTYPE)
    return (D @ Omega) % 2


# =============================================================================
# Lambda_total (residual Pauli pairing + Theta record-dependence)
# =============================================================================


def build_theta(
    schedule: UnrolledSchedule,
    prop: PropagationResult,
    logical_frames: list[LogicalFrame],
    transport: list[TransportWitness],
    k: int,
) -> np.ndarray:
    """Theta: (2k x R). Record-dependence of the logical readout via transport.

    Theta[i] = sum_t [ C_t[i] @ rho_t  +  Q_t[i] @ rho_{t+1} ].
    """
    R = prop.n_records
    Theta = np.zeros((2 * k, R), dtype=GF2_DTYPE)
    for t, W in enumerate(transport):
        C = GF2.arr(W.C)
        Q = GF2.arr(W.Q)
        rho_t = prop.rho[t]
        rho_tp1 = prop.rho[t + 1]
        for i in range(2 * k):
            if C.shape[0] > i and rho_t.shape[0] > 0 and C.shape[1] == rho_t.shape[0]:
                Theta[i] ^= (C[i].reshape(1, -1) @ rho_t % 2).flatten()
            if Q.shape[0] > i and rho_tp1.shape[0] > 0 and Q.shape[1] == rho_tp1.shape[0]:
                Theta[i] ^= (Q[i].reshape(1, -1) @ rho_tp1 % 2).flatten()
    return Theta


def build_lambda_total(
    schedule: UnrolledSchedule,
    fm: SpacetimeFaultModel,
    Omega: np.ndarray,
    Theta: np.ndarray,
    L_final: LogicalFrame,
    k: int,
) -> np.ndarray:
    """Lambda_total: (2k x N).

    Lambda_total[i] = lambda(L_final[i], P(e)) + Theta[i] . Omega(e).
    """
    space = schedule.space
    N = fm.N
    Lam = np.zeros((2 * k, N), dtype=GF2_DTYPE)

    # Residual Pauli pairing part.
    for col in range(N):
        prow = fm.pauli_rows[col]
        if prow is None:
            continue
        for i in range(2 * k):
            Lam[i, col] ^= space.lambda_pair(L_final.frame[i].reshape(1, -1), prow)

    # Theta . Omega part.
    Theta = GF2.arr(Theta)
    if Theta.size and Omega.size:
        Lam ^= (Theta @ Omega) % 2

    return Lam.astype(GF2_DTYPE)


# =============================================================================
# Intrinsic benign subspace B_stab and B_max
# =============================================================================


def build_benign_stab(
    schedule: UnrolledSchedule,
    prop: PropagationResult,
    fm: SpacetimeFaultModel,
) -> np.ndarray:
    """B_stab: span of "insert stabilizer element s of S_t at slot t" faults.

    Returns row basis over the fault space (rows x N).
    """
    space = schedule.space
    n = schedule.n
    N = fm.N
    top = fm.max_pauli_slot if fm.max_pauli_slot is not None else schedule.L
    rows: list[np.ndarray] = []
    for t in range(min(len(prop.stabs), top + 1)):
        S = prop.stabs[t]
        for g in S.generators:
            g = g.reshape(1, -1)
            e = np.zeros(N, dtype=GF2_DTYPE)
            for q in range(n):
                x = int(g[0, q])
                z = int(g[0, n + q])
                if x and z:
                    e[fm.pauli_index[(t, q, "Y")]] ^= 1
                elif x:
                    e[fm.pauli_index[(t, q, "X")]] ^= 1
                elif z:
                    e[fm.pauli_index[(t, q, "Z")]] ^= 1
            rows.append(e)
    if not rows:
        return np.zeros((0, N), dtype=GF2_DTYPE)
    return GF2.rowspace_basis(np.vstack(rows), width=N)


def kernel_intersection(Delta: np.ndarray, Lambda: np.ndarray, N: int) -> np.ndarray:
    """B_max = ker(Delta) ∩ ker(Lambda) as a row basis over GF(2)^N."""
    Delta = GF2.arr(Delta, width=N)
    Lambda = GF2.arr(Lambda, width=N)
    stacked = np.vstack([
        Delta if Delta.size else np.zeros((0, N), dtype=GF2_DTYPE),
        Lambda if Lambda.size else np.zeros((0, N), dtype=GF2_DTYPE),
    ]).astype(GF2_DTYPE)
    if stacked.shape[0] == 0:
        return GF2.eye(N)
    return GF2.nullspace(stacked)


# =============================================================================
# End-to-end builder
# =============================================================================


@dataclass
class SpacetimeMaps:
    schedule: UnrolledSchedule
    fault_model: SpacetimeFaultModel
    prop: PropagationResult
    Omega: np.ndarray
    Delta: np.ndarray
    Theta: np.ndarray
    Lambda_total: np.ndarray
    B_stab: np.ndarray
    B_max: np.ndarray
    k: int

    def summary(self) -> dict[str, Any]:
        return {
            "n": self.schedule.n,
            "L": self.schedule.L,
            "N_faults": self.fault_model.N,
            "n_records": self.prop.n_records,
            "n_detectors": int(self.Delta.shape[0]),
            "rank_Delta": GF2.rank(self.Delta),
            "rank_Lambda": GF2.rank(self.Lambda_total),
            "rank_B_stab": GF2.rank(self.B_stab),
            "rank_B_max": GF2.rank(self.B_max),
            "rank_profile": [S.rank for S in self.prop.stabs],
        }


def build_spacetime_maps(
    schedule: UnrolledSchedule,
    logical_frames: list[LogicalFrame],
    transport: list[TransportWitness],
    k: int,
    max_pauli_slot: Optional[int] = None,
    prop: Optional[PropagationResult] = None,
    ideal_readout: bool = False,
) -> SpacetimeMaps:
    """Build all intrinsic maps for an unrolled schedule + logical data."""
    fm = SpacetimeFaultModel(schedule, max_pauli_slot=max_pauli_slot, ideal_readout=ideal_readout)
    if prop is None:
        prop = propagate_records(schedule)
    Omega = build_omega(schedule, fm)
    Delta = build_delta(prop.detectors, Omega)
    Theta = build_theta(schedule, prop, logical_frames, transport, k)
    L_final = logical_frames[-1]
    Lambda_total = build_lambda_total(schedule, fm, Omega, Theta, L_final, k)
    B_stab = build_benign_stab(schedule, prop, fm)
    B_max = kernel_intersection(Delta, Lambda_total, fm.N)
    return SpacetimeMaps(
        schedule=schedule,
        fault_model=fm,
        prop=prop,
        Omega=Omega,
        Delta=Delta,
        Theta=Theta,
        Lambda_total=Lambda_total,
        B_stab=B_stab,
        B_max=B_max,
        k=k,
    )
