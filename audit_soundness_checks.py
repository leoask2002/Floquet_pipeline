#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_soundness_checks.py  (Task: Soundness & Gap Audit)

INDEPENDENT, add-only verification harness for the proof-carrying Floquet
pipeline. This file does NOT modify any core source or the existing test files;
it re-derives the obligations the trusted checker relies on and confirms the
checker enforces *exactly* the soundness obligation
        ker(Delta) ∩ W_{<d}  ⊆  B
and nothing weaker or stronger.

It is organized as the audit's evidence base. Each check prints PASS / FAIL,
and the four architecture-review "key correctness points" are each confirmed or
refuted with an executable witness:

    (1) Time-boundary closure   (both closures are load-bearing)
    (2) Theta record-dependence (omitting it misclassifies harmful faults)
    (3) Y is its own weight-1 column (not X+Z)
    (4) GF(2) sign neglect is safe (maps are linear; no affine/sign term)

Plus independent positive obligations (benign soundness, detector reproduction,
logical-vs-stabilizer insertion, distance tightness) and TWO must-reject
negative certificates (over-claimed distance; non-benign fault inserted into B).

A final section *documents* (does not fix) the known trust-model gap: the checker
currently trusts the generator-supplied Delta/Lambda/B instead of re-deriving
them from the schedule. That gap is exhibited as an executable artifact.

Run:  python audit_soundness_checks.py
"""

from __future__ import annotations

import itertools

import numpy as np

from proof_carrying_floquet_full_pipeline import (
    GF2,
    GF2_DTYPE,
    FloquetVerifier,
    LinearFaultMaps,
    BenignSubspace,
    DistanceEngine,
)
from proof_carrying_floquet_full_pipeline import make_three_qubit_floquet_toy
from floquet_spacetime import (
    build_record_index,
    build_omega,
    UnrolledSchedule,
    build_spacetime_maps,
)
from bacon_shor_floquet import build_bacon_shor, assemble_certificate


# ---------------------------------------------------------------------------
# Tiny test harness (independent of pytest / the existing test files).
# ---------------------------------------------------------------------------

_RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    _RESULTS.append((name, bool(ok), detail))
    tag = "PASS" if ok else "FAIL"
    line = f"[{tag}] {name}"
    if detail:
        line += f"  --  {detail}"
    print(line)


def _codes(report) -> set[str]:
    return {issue["code"] for issue in report.to_dict()["issues"]}


# ---------------------------------------------------------------------------
# Shared build (the sealed, sound certificate target).
# ---------------------------------------------------------------------------

BUILD = build_bacon_shor(periods=2, seal_boundary=True)
MAPS = BUILD.maps
FM = MAPS.fault_model
LFM = LinearFaultMaps(Delta=MAPS.Delta, Lambda=MAPS.Lambda_total)
N = FM.N
CLAIMED_D = 3


# ===========================================================================
# A. GF(2) sign neglect is safe  ==>  Delta and Lambda are LINEAR (no affine
#    term). If a measurement sign leaked in, the maps would be affine and the
#    flip-vector arithmetic of the soundness proof would break.
# ===========================================================================

def audit_linearity() -> None:
    rng = np.random.default_rng(0)
    Delta = MAPS.Delta
    Lam = MAPS.Lambda_total
    # Linear => maps(0) = 0.
    zero = np.zeros(N, dtype=GF2_DTYPE)
    ok0 = (not ((Delta @ zero) % 2).any()) and (not ((Lam @ zero) % 2).any())
    # Linear => maps(a XOR b) = maps(a) XOR maps(b) for random a, b.
    ok_add = True
    for _ in range(64):
        a = rng.integers(0, 2, size=N).astype(GF2_DTYPE)
        b = rng.integers(0, 2, size=N).astype(GF2_DTYPE)
        ab = (a ^ b)
        da = ((Delta @ ab) % 2)
        db = ((Delta @ a) % 2) ^ ((Delta @ b) % 2)
        la = ((Lam @ ab) % 2)
        lb = ((Lam @ a) % 2) ^ ((Lam @ b) % 2)
        if np.any(da != db) or np.any(la != lb):
            ok_add = False
            break
    check("(4) GF(2) sign neglect safe: Delta, Lambda are linear (f(0)=0, additive)",
          ok0 and ok_add)


# ===========================================================================
# B. Y is its own weight-1 fault column (NOT X+Z).
#    Confirm: a Y column exists for every (slot,qubit); its record signature
#    equals (X xor Z) of the same slot/qubit BUT it occupies a single column
#    of weight 1, so distance counting cannot inflate Y to weight 2.
# ===========================================================================

def audit_y_is_own_column() -> None:
    Omega = MAPS.Omega
    ok = True
    n = BUILD.schedule.n
    top = FM.max_pauli_slot if FM.max_pauli_slot is not None else BUILD.schedule.L
    for slot in range(top + 1):
        for q in range(n):
            iy = FM.pauli_index[(slot, q, "Y")]
            ix = FM.pauli_index[(slot, q, "X")]
            iz = FM.pauli_index[(slot, q, "Z")]
            # Distinct columns (weight-1 each), and Y's record sig = X xor Z.
            if len({ix, iy, iz}) != 3:
                ok = False
                break
            if np.any(Omega[:, iy] != (Omega[:, ix] ^ Omega[:, iz])):
                ok = False
                break
        if not ok:
            break
    # A single Y insertion is weight 1, so a benign-quotient witness using Y is
    # not penalized as weight 2.
    check("(3) Y has its own weight-1 column; sig(Y)=sig(X) xor sig(Z)", ok)


# ===========================================================================
# C. Detector reproduction: independently RE-DERIVE Omega from anticommutation
#    and confirm it equals build_omega(); confirm Delta = D . Omega; confirm
#    stabilizer-insertion faults are genuinely undetected.
# ===========================================================================

def audit_detector_reproduction() -> None:
    sched = BUILD.schedule
    space = sched.space
    record_layer, record_row, _ = build_record_index(sched)
    R = len(record_layer)
    Omega_ref = np.zeros((R, N), dtype=GF2_DTYPE)
    for col in range(N):
        prow = FM.pauli_rows[col]
        if prow is not None:
            slot = FM.pauli_slot[col]
            for r in range(R):
                if record_layer[r] >= slot:
                    if space.lambda_pair(prow, record_row[r]) == 1:
                        Omega_ref[r, col] = 1
        else:
            Omega_ref[FM.measflip_record[col], col] = 1
    same_omega = np.array_equal(Omega_ref, MAPS.Omega)
    check("Omega re-derived from anticommutation matches build_omega()", same_omega)

    Delta_ref = ((MAPS.prop.detectors @ Omega_ref) % 2) if MAPS.prop.detectors.size \
        else np.zeros((0, N), dtype=GF2_DTYPE)
    check("Delta = D . Omega reproduced independently",
          np.array_equal(Delta_ref, MAPS.Delta))

    # Stabilizer insertions are detector-invisible.
    undetected = (not ((MAPS.Delta @ MAPS.B_stab.T) % 2).any()) if MAPS.B_stab.size else True
    check("stabilizer-insertion faults (B_stab) are undetected by Delta", undetected)


# ===========================================================================
# D. Theta materiality: the logical readout genuinely depends on records.
#    Build the "naive" Lambda WITHOUT Theta (residual-Pauli pairing only) and
#    show it differs from Lambda_total, AND exhibit a measurement-flip fault
#    that Theta reclassifies (naive says harmless, Lambda_total says harmful or
#    vice versa). Omitting Theta would be unsound.
# ===========================================================================

def _pauli_only_lambda(space, fm, L_final, k, n_cols) -> np.ndarray:
    """Residual-Pauli pairing only (the Theta record-dependence dropped)."""
    Lam = np.zeros((2 * k, n_cols), dtype=GF2_DTYPE)
    for col in range(n_cols):
        prow = fm.pauli_rows[col]
        if prow is None:
            continue
        for i in range(2 * k):
            Lam[i, col] ^= space.lambda_pair(L_final.frame[i].reshape(1, -1), prow)
    return Lam


def audit_theta_materiality() -> None:
    # FINDING on the headline target: Theta is identically ZERO on Bacon-Shor,
    # so the Theta path is correct but NOT exercised here. We confirm that and
    # then demonstrate on the 3-qubit toy that the Theta term IS load-bearing,
    # so the implementation is exercised somewhere (positive evidence).
    space = BUILD.schedule.space
    Lam_pauli_bs = _pauli_only_lambda(space, FM, BUILD.logical_frames[-1], BUILD.k, N)
    bs_theta_zero = not MAPS.Theta.any()
    bs_lambda_same = np.array_equal(Lam_pauli_bs, MAPS.Lambda_total)
    check("(2) Bacon-Shor: Theta == 0 (term correct but NOT exercised here)",
          bs_theta_zero and bs_lambda_same,
          detail="logical readout has no record-dependence on this target")

    # 3-qubit toy: Theta nonzero AND material (Lambda_total != pauli-only).
    cert, _ = make_three_qubit_floquet_toy()
    tsp = cert.protocol.space
    tsched = UnrolledSchedule(
        space=tsp,
        S_init=cert.protocol.S0.generators,
        layers=[L.measurements for L in cert.protocol.layers],
    )
    tmaps = build_spacetime_maps(
        tsched, cert.logical_frames, cert.transport_witnesses, cert.k
    )
    tN = tmaps.fault_model.N
    Lam_pauli_toy = _pauli_only_lambda(
        tsp, tmaps.fault_model, cert.logical_frames[-1], cert.k, tN
    )
    theta_nonzero = bool(tmaps.Theta.any())
    material = not np.array_equal(Lam_pauli_toy, tmaps.Lambda_total)
    diff = int(np.count_nonzero(np.any(Lam_pauli_toy ^ tmaps.Lambda_total, axis=0)))
    check("(2) 3-qubit toy: Theta nonzero AND material (omitting it is unsound)",
          theta_nonzero and material,
          detail=f"{diff} fault columns reclassified by the Theta term")


# ===========================================================================
# E. Benign soundness obligation:  B_stab ⊆ ker(Delta) ∩ ker(Lambda) ⊆ B_max.
# ===========================================================================

def audit_benign_soundness() -> None:
    detok = (not ((MAPS.Delta @ MAPS.B_stab.T) % 2).any()) if MAPS.Delta.size else True
    logok = not ((MAPS.Lambda_total @ MAPS.B_stab.T) % 2).any()
    in_bmax = all(GF2.in_rowspace(r.reshape(1, -1), MAPS.B_max) for r in MAPS.B_stab)
    check("benign soundness: Delta . B_stab^T = 0", detok)
    check("benign soundness: Lambda . B_stab^T = 0", logok)
    check("structured witness: B_stab ⊆ B_max", in_bmax)


# ===========================================================================
# F. Logical-vs-stabilizer insertion (the qualitative separation).
# ===========================================================================

def audit_logical_vs_stabilizer() -> None:
    n = BUILD.schedule.n
    Lslot = BUILD.schedule.L - 1  # last Pauli-insertable slot under the seal
    # Logical X-bar = X on column 0 (qubits 0,3,6) inserted at the last slot.
    e_log = np.zeros(N, dtype=GF2_DTYPE)
    for q in (0, 3, 6):
        e_log[FM.pauli_index[(Lslot, q, "X")]] = 1
    det = ((MAPS.Delta @ e_log) % 2)
    lam = ((MAPS.Lambda_total @ e_log) % 2)
    check("logical insertion: undetected AND nonzero logical effect",
          (not det.any()) and lam.any())

    # Stabilizer Z1Z2 (vertical ZZ on qubits 0,3) at the same slot -> benign.
    e_stab = np.zeros(N, dtype=GF2_DTYPE)
    e_stab[FM.pauli_index[(Lslot, 0, "Z")]] = 1
    e_stab[FM.pauli_index[(Lslot, 3, "Z")]] = 1
    det2 = ((MAPS.Delta @ e_stab) % 2)
    lam2 = ((MAPS.Lambda_total @ e_stab) % 2)
    check("stabilizer insertion: undetected AND zero logical effect",
          (not det2.any()) and (not lam2.any()))


# ===========================================================================
# G. The checker enforces EXACTLY ker(Delta) ∩ W_{<d} ⊆ B.
#    (i)  independent brute force over |e| <= d-1 finds NO undetected non-benign
#         fault  (matches the verifier UNSAT, i.e. not weaker);
#    (ii) d is TIGHT: an undetected non-benign fault of weight exactly d EXISTS
#         (so the checker does not silently over-claim, i.e. not stronger).
# ===========================================================================

def audit_obligation_is_exact() -> None:
    benign = BenignSubspace(MAPS.B_max)

    def bad(e: np.ndarray) -> bool:
        return (not ((MAPS.Delta @ e) % 2).any()) and not benign.contains(e.reshape(1, -1))

    # (i) No bad fault of weight < d (independent exhaustive search).
    found_below = None
    for w in range(1, CLAIMED_D):
        for comb in itertools.combinations(range(N), w):
            e = np.zeros(N, dtype=GF2_DTYPE)
            e[list(comb)] = 1
            if bad(e):
                found_below = (w, comb)
                break
        if found_below:
            break
    check(f"obligation not weaker: NO undetected non-benign fault of weight < {CLAIMED_D}",
          found_below is None, detail=f"counterexample={found_below}")

    # (ii) A bad fault of weight exactly d exists (distance is tight at d).
    det_log = DistanceEngine.detector_logical_distance(LFM)
    check(f"obligation not stronger: tight bad fault of weight = {CLAIMED_D} exists",
          det_log.distance == CLAIMED_D, detail=f"detector_logical_distance={det_log.distance}")

    # Cross-check that the trusted verifier agrees (UNSAT at d, certificate ok).
    cert = assemble_certificate(BUILD, claimed_distance=CLAIMED_D)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    bad_check = report.results.get("bad_fault_check", {})
    check("verifier agrees: bad-fault formula UNSAT_BY_EXHAUSTION at d=3 and ACCEPTS",
          report.accepted and bad_check.get("status") == "UNSAT_BY_EXHAUSTION")


# ===========================================================================
# H. NEGATIVE certificate #1 (must reject): OVER-CLAIMED distance d=4.
#    A weight-3 undetected non-benign fault exists, so |e| < 4 is satisfiable;
#    the checker MUST reject with DISTANCE_COUNTEREXAMPLE.
# ===========================================================================

def audit_negative_overclaimed_distance() -> None:
    cert = assemble_certificate(BUILD, claimed_distance=4)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    codes = _codes(report)
    check("NEGATIVE: over-claimed distance d=4 is REJECTED (DISTANCE_COUNTEREXAMPLE)",
          (not report.accepted) and ("DISTANCE_COUNTEREXAMPLE" in codes),
          detail=f"codes={sorted(codes)}")


# ===========================================================================
# I. NEGATIVE certificate #2 (must reject): a genuinely non-benign (undetected
#    but logically nonzero) fault is inserted into B. The checker MUST reject.
# ===========================================================================

def audit_negative_nonbenign_in_B() -> None:
    e_log = DistanceEngine.detector_logical_distance(LFM)
    witness = np.array(e_log.witness, dtype=GF2_DTYPE).reshape(1, -1)
    # Sanity: it is undetected but logically nonzero (truly non-benign).
    undetected = not ((MAPS.Delta @ witness.T) % 2).any()
    logical = ((MAPS.Lambda_total @ witness.T) % 2).any()
    B_bad = np.vstack([MAPS.B_max, witness])
    cert = assemble_certificate(BUILD, claimed_distance=CLAIMED_D)
    cert.benign = BenignSubspace(B_bad)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    codes = _codes(report)
    check("NEGATIVE: non-benign fault placed in B is REJECTED (BENIGN_LOGICAL)",
          undetected and logical and (not report.accepted) and ("BENIGN_LOGICAL" in codes),
          detail=f"codes={sorted(codes)}")


# ===========================================================================
# J. TRUST-MODEL GAP NOW CLOSED: the checker re-derives Delta/Lambda from the
#    schedule (gated on cert.spacetime_maps) and requires exact GF(2) equality.
#    We feed a fabricated, self-consistent (Delta=0, Lambda=0, B=full)
#    certificate on the SAME protocol and confirm the checker now REJECTS it
#    with DELTA_/LAMBDA_NOT_DERIVED_FROM_SCHEDULE. (The audit originally flagged
#    this as an OPEN gap; it was subsequently closed in the core checker, and
#    this check is updated to assert the closed behavior.)
# ===========================================================================

def audit_documented_trust_gap() -> None:
    # Fabricated maps over the same fault dimension N: nothing is ever detected
    # and nothing ever has a logical effect, with B = everything. A map-trusting
    # checker would ACCEPT this for any claimed d (B=full makes every fault
    # benign); the re-deriving checker recomputes Delta/Lambda from the schedule
    # and rejects the fabrication. d=3 only keeps any brute force fast.
    Delta0 = np.zeros((0, N), dtype=GF2_DTYPE)
    Lam0 = np.zeros((2 * BUILD.k, N), dtype=GF2_DTYPE)
    fake_maps = LinearFaultMaps(Delta=Delta0, Lambda=Lam0)
    B_full = GF2.eye(N)
    cert = assemble_certificate(BUILD, claimed_distance=3)
    cert.maps = fake_maps
    cert.benign = BenignSubspace(B_full)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    codes = {getattr(i, "code", i) for i in report.issues}
    rejected_for_rederivation = (
        not report.accepted
        and report.results.get("maps_verified") is False
        and "DELTA_NOT_DERIVED_FROM_SCHEDULE" in codes
        and "LAMBDA_NOT_DERIVED_FROM_SCHEDULE" in codes
    )
    check("GAP CLOSED: checker re-derives maps and REJECTS fabricated Delta=0/B=full",
          rejected_for_rederivation,
          detail="rejected with DELTA_/LAMBDA_NOT_DERIVED_FROM_SCHEDULE; maps_verified=False")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    print("=" * 72)
    print("SOUNDNESS & GAP AUDIT  --  independent verification harness")
    print("target: 3x3 Floquetified Bacon-Shor (periods=2, sealed boundary)")
    print(f"n={BUILD.schedule.n}  L={BUILD.schedule.L}  N_faults={N}  "
          f"records={MAPS.prop.n_records}  claimed_d={CLAIMED_D}")
    print("=" * 72)

    print("\n-- Four flagged correctness points ----------------------------------")
    audit_linearity()           # (4)
    audit_y_is_own_column()     # (3)
    audit_theta_materiality()   # (2)
    # (1) time-boundary closure is exercised by the negative section below and by
    #     the existing test_bacon_shor_negative.py (unsealed -> weight-1 reject).

    print("\n-- Positive obligations the checker relies on -----------------------")
    audit_detector_reproduction()
    audit_benign_soundness()
    audit_logical_vs_stabilizer()

    print("\n-- Checker enforces EXACTLY ker(Delta) ∩ W_{<d} ⊆ B ----------------")
    audit_obligation_is_exact()

    print("\n-- (1) Time-boundary closure is load-bearing ------------------------")
    audit_time_boundary_closure()

    print("\n-- Must-reject negative certificates --------------------------------")
    audit_negative_overclaimed_distance()
    audit_negative_nonbenign_in_B()

    print("\n-- Trust model: gap closed (checker re-derives maps) ----------------")
    audit_documented_trust_gap()

    print("\n" + "=" * 72)
    n_pass = sum(1 for _, ok, _ in _RESULTS if ok)
    n_fail = len(_RESULTS) - n_pass
    print(f"SUMMARY: {n_pass} passed, {n_fail} failed, {len(_RESULTS)} total")
    print("=" * 72)
    return 1 if n_fail else 0


# ===========================================================================
# (1) Time-boundary closure: removing the seal creates a weight-1 undetected
#     harmful fault; with the seal the distance is 3. Both closures matter.
# ===========================================================================

def audit_time_boundary_closure() -> None:
    unsealed = build_bacon_shor(periods=2, seal_boundary=False)
    umaps = unsealed.maps
    ulfm = LinearFaultMaps(Delta=umaps.Delta, Lambda=umaps.Lambda_total)
    det_log_unsealed = DistanceEngine.detector_logical_distance(ulfm)
    det_log_sealed = DistanceEngine.detector_logical_distance(LFM)
    check("(1) unsealed boundary -> weight-1 undetected harmful fault appears",
          det_log_unsealed.distance == 1,
          detail=f"unsealed det_log={det_log_unsealed.distance}")
    check("(1) sealed boundary -> distance restored to 3",
          det_log_sealed.distance == 3,
          detail=f"sealed det_log={det_log_sealed.distance}")
    # And the verifier rejects the unsealed d=3 claim.
    cert = assemble_certificate(unsealed, claimed_distance=3)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    check("(1) verifier REJECTS unsealed d=3 claim (DISTANCE_COUNTEREXAMPLE)",
          (not report.accepted) and ("DISTANCE_COUNTEREXAMPLE" in _codes(report)))


if __name__ == "__main__":
    raise SystemExit(main())
