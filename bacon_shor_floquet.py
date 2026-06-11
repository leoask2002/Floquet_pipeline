#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bacon_shor_floquet.py

First real certification target: the 3x3 Floquetified Bacon-Shor schedule.

Layout (qubit index q = 3*row + col, row,col in {0,1,2}):

        c0   c1   c2
    r0   0    1    2
    r1   3    4    5
    r2   6    7    8

Measurement-only Floquet schedule (alternating 2-body gauge layers):
    layer XX : all horizontal X-X pairs (within rows)
    layer ZZ : all vertical   Z-Z pairs (within columns)

Instantaneous stabilizer group alternates between
    S_even = < X-stabilizers (full column-pairs), all vertical ZZ >
    S_odd  = < Z-stabilizers (full row-pairs),    all horizontal XX >
each of rank n-k = 8, encoding k = 1 logical qubit.

We unroll R>=2 periods, prepend an ideal initial stabilizer group S_init and
append an ideal final stabilizer readout layer to close the time boundary.

Headline phenomenon: the naive kernel distance (min weight of any undetected
fault, ignoring logical effect) is SMALL because undetected-but-benign faults
exist, while the benign-quotient / detector-logical distance (the physically
meaningful one) equals the true code distance 3.
"""

from __future__ import annotations

import csv
import json
import os
from dataclasses import dataclass
from typing import Any, Optional

import numpy as np

from proof_carrying_floquet_full_pipeline import (
    GF2,
    GF2_DTYPE,
    SymplecticSpace,
    StabilizerSubspace,
    MeasurementLayer,
    LogicalFrame,
    FloquetProtocol,
    FloquetCertificate,
    FloquetVerifier,
    LinearFaultMaps,
    BenignSubspace,
    DistanceEngine,
)
from floquet_spacetime import (
    UnrolledSchedule,
    propagate_records,
    find_transport_witness_linear,
    build_spacetime_maps,
    SpacetimeMaps,
)


# =============================================================================
# Grid geometry
# =============================================================================

GRID = 3
N_QUBITS = GRID * GRID


def q1(r: int, c: int) -> int:
    """1-indexed qubit label for SymplecticSpace.pauli."""
    return GRID * r + c + 1


def horizontal_xx(space: SymplecticSpace) -> np.ndarray:
    """All horizontal X-X gauge generators (within rows)."""
    rows = []
    for r in range(GRID):
        for c in range(GRID - 1):
            rows.append(space.pauli(x=[q1(r, c), q1(r, c + 1)]))
    return np.vstack(rows).astype(GF2_DTYPE)


def vertical_zz(space: SymplecticSpace) -> np.ndarray:
    """All vertical Z-Z gauge generators (within columns)."""
    rows = []
    for c in range(GRID):
        for r in range(GRID - 1):
            rows.append(space.pauli(z=[q1(r, c), q1(r + 1, c)]))
    return np.vstack(rows).astype(GF2_DTYPE)


def x_stabilizers(space: SymplecticSpace) -> np.ndarray:
    """X on each adjacent column-pair (= product of horizontal XX between them)."""
    rows = []
    for c in range(GRID - 1):
        qubits = [q1(r, cc) for r in range(GRID) for cc in (c, c + 1)]
        rows.append(space.pauli(x=qubits))
    return np.vstack(rows).astype(GF2_DTYPE)


def z_stabilizers(space: SymplecticSpace) -> np.ndarray:
    """Z on each adjacent row-pair (= product of vertical ZZ between them)."""
    rows = []
    for r in range(GRID - 1):
        qubits = [q1(rr, c) for c in range(GRID) for rr in (r, r + 1)]
        rows.append(space.pauli(z=qubits))
    return np.vstack(rows).astype(GF2_DTYPE)


def logical_pair(space: SymplecticSpace) -> np.ndarray:
    """Logical frame (X-bar, Z-bar): X on column 0, Z on row 0."""
    xbar = space.pauli(x=[q1(r, 0) for r in range(GRID)])
    zbar = space.pauli(z=[q1(0, c) for c in range(GRID)])
    return np.vstack([xbar, zbar]).astype(GF2_DTYPE)


# =============================================================================
# Schedule assembly
# =============================================================================


@dataclass
class BaconShorBuild:
    space: SymplecticSpace
    schedule: UnrolledSchedule
    protocol: FloquetProtocol
    prop: Any
    logical_frames: list[LogicalFrame]
    transport: list[Any]
    maps: SpacetimeMaps
    k: int
    L: int


def _transport_forward(space, L_frame, S, M):
    """Compute rep frame F_{t+1}[i] = L[i] + c_i.S commuting with M."""
    reps = []
    for i in range(L_frame.shape[0]):
        ell = L_frame[i].reshape(1, -1)
        A = (S.generators @ space.J @ M.measurements.T) % 2
        b = (ell @ space.J @ M.measurements.T) % 2
        from floquet_spacetime import gf2_left_solve
        c = gf2_left_solve(A, b)
        if c is None:
            raise RuntimeError("forward transport: no commuting representative")
        rep = (ell ^ ((c @ S.generators) % 2)) % 2
        reps.append(rep.flatten())
    return np.vstack(reps).astype(GF2_DTYPE)


def build_bacon_shor(periods: int = 2, seal_boundary: bool = True) -> BaconShorBuild:
    """Build the 3x3 Floquetified Bacon-Shor certification target.

    If ``seal_boundary`` is False the final time boundary is left UNSOUND
    (Pauli faults allowed in the post-readout slot and a noisy final readout):
    this is used by the negative tests to confirm the checker catches the
    resulting weight-1 detector-invisible logical fault.
    """
    space = SymplecticSpace(N_QUBITS)
    k = 1

    XX = horizontal_xx(space)
    ZZ = vertical_zz(space)
    Xst = x_stabilizers(space)

    # Ideal initial stabilizer group: X-stabilizers + all vertical ZZ (rank 8).
    S_init = GF2.rowspace_basis(np.vstack([Xst, ZZ]), width=space.width)
    S0 = StabilizerSubspace(space, S_init, name="S0")
    assert S0.is_isotropic(), "S_init not isotropic"
    assert S0.rank == N_QUBITS - k, f"S_init rank {S0.rank} != {N_QUBITS - k}"

    # Base alternating layers, R periods: XX, ZZ, XX, ZZ, ...
    base_layers_raw = []
    for _ in range(periods):
        base_layers_raw.append(XX.copy())
        base_layers_raw.append(ZZ.copy())

    # Compute ISG of the base schedule to find S_final, then append ideal readout.
    base_protocol = FloquetProtocol(
        space=space,
        S0=S0,
        layers=[
            MeasurementLayer(space, M, name=f"M{t}", time_index=t)
            for t, M in enumerate(base_layers_raw)
        ],
        name="bacon_shor_base",
    )
    base_stabs = base_protocol.compute_stabilizers()
    S_final = base_stabs[-1]

    # Ideal final readout layer: measure all generators of S_final.
    layers_raw = base_layers_raw + [S_final.generators.copy()]

    # Build the protocol first so its MeasurementLayers canonicalise each layer
    # (rowspace_basis). The spacetime schedule MUST reuse these same canonical
    # measurement matrices: the trusted checker re-derives the maps from
    # protocol.layers, and building the schedule from the raw matrices would give
    # a different record basis (hence different detectors Delta) that fails the
    # schedule-recomputation check.
    protocol = FloquetProtocol(
        space=space,
        S0=S0,
        layers=[
            MeasurementLayer(space, M, name=f"M{t}", time_index=t)
            for t, M in enumerate(layers_raw)
        ],
        name="bacon_shor_floquet",
    )
    schedule = UnrolledSchedule(
        space=space,
        S_init=S0.generators,
        layers=[layer.measurements for layer in protocol.layers],
    )
    L = schedule.L

    # Canonical stabilizer sequence + record functionals (single source of truth).
    prop = propagate_records(schedule)
    stabs = prop.stabs
    assert len(stabs) == L + 1
    for t, S in enumerate(stabs):
        assert S.rank == N_QUBITS - k, f"S{t} rank {S.rank} != {N_QUBITS - k}"

    # Forward-transport logical frames using the SAME canonical stabs as prop.
    F0 = logical_pair(space)
    L0 = LogicalFrame(space, F0, k=k, name="L0")
    assert L0.is_valid_for(stabs[0]), "initial logical frame invalid"
    frames = [L0]
    for t in range(L):
        M = protocol.layers[t]
        F_next = _transport_forward(space, frames[t].frame, stabs[t], M)
        L_next = LogicalFrame(space, F_next, k=k, name=f"L{t+1}")
        assert L_next.is_valid_for(stabs[t + 1]), f"frame L{t+1} invalid"
        frames.append(L_next)

    # Transport witnesses consistent with the stored (reduced) frames.
    transport = []
    for t in range(L):
        W = find_transport_witness_linear(
            stabs[t], protocol.layers[t], stabs[t + 1], frames[t], frames[t + 1]
        )
        if W is None:
            raise RuntimeError(f"transport witness solve failed at layer {t}")
        transport.append(W)

    # Spacetime maps. Cap Pauli faults at slot L-1 (no post-readout slot) and use
    # an ideal (noiseless) final readout to keep the final time boundary sound.
    maps = build_spacetime_maps(
        schedule,
        frames,
        transport,
        k,
        max_pauli_slot=(L - 1) if seal_boundary else None,
        prop=prop,
        ideal_readout=seal_boundary,
    )

    return BaconShorBuild(
        space=space,
        schedule=schedule,
        protocol=protocol,
        prop=prop,
        logical_frames=frames,
        transport=transport,
        maps=maps,
        k=k,
        L=L,
    )


# =============================================================================
# Certificate assembly + run
# =============================================================================


def assemble_certificate(build: BaconShorBuild, claimed_distance: int = 3) -> FloquetCertificate:
    """Operative benign space B = B_max = ker(Delta) ∩ ker(Lambda).

    This is the intrinsic "undetected-but-harmless" space of the manuscript.
    B_stab (data-only stabilizer insertions) is a sound *structured witness*
    B_stab ⊆ B_max, but it cannot span the measurement-redundancy faults, so it
    is recorded separately rather than used as the operative benign space.
    """
    maps = build.maps
    lfm = LinearFaultMaps(Delta=maps.Delta, Lambda=maps.Lambda_total)
    benign = BenignSubspace(maps.B_max)
    return FloquetCertificate(
        protocol=build.protocol,
        k=build.k,
        logical_frames=build.logical_frames,
        transport_witnesses=build.transport,
        fault_model=None,
        maps=lfm,
        benign=benign,
        claimed_distance=claimed_distance,
        # Trust model: the checker re-derives Delta/Lambda from the schedule under
        # this declared boundary closure and requires equality (no trusted maps).
        spacetime_maps=True,
        max_pauli_slot=build.L - 1,
        ideal_readout=True,
        metadata={
            "target": "bacon_shor_3x3_floquet",
            "periods": (build.L - 1) // 2,
            "benign_space": "B_max = ker(Delta) ∩ ker(Lambda)",
            "structured_witness_rank_B_stab": int(GF2.rank(maps.B_stab)),
            "boundary_closure": {"max_pauli_slot": build.L - 1, "ideal_readout": True},
        },
    )


def _distance_rows(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Flatten the distance comparison into one row per metric for CSV export."""
    d = result["distances"]
    order = [
        ("naive_kernel", "naive_kernel"),
        ("detector_logical", "detector_logical"),
        ("benign_quotient_Bstab", "benign_quotient_Bstab"),
        ("benign_quotient_Bmax", "benign_quotient_Bmax"),
        ("bad_fault_under_claimed_Bmax", "bad_fault_under_claimed_Bmax"),
        ("z3_bad_fault_under_claimed_Bmax", "z3_bad_fault_under_claimed_Bmax"),
        ("bad_fault_under_claimed_Bstab", "bad_fault_under_claimed_Bstab"),
    ]
    rows: list[dict[str, Any]] = []
    for label, key in order:
        dr = d[key]
        rows.append({
            "metric": label,
            "distance": dr.get("distance"),
            "status": dr.get("status"),
            "checked_patterns": dr.get("checked_patterns"),
            "elapsed_sec": dr.get("elapsed_sec"),
        })
    return rows


def write_csv_summary(result: dict[str, Any], csv_path: str) -> None:
    """Write the naive-vs-quotient distance comparison as a one-row-per-metric CSV."""
    rows = _distance_rows(result)
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["metric", "distance", "status", "checked_patterns", "elapsed_sec"]
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def render_summary(result: dict[str, Any]) -> str:
    """Render a short human-readable summary of the certification result."""
    s = result["summary"]
    d = result["distances"]
    v = result["verifier"]
    lines: list[str] = []
    lines.append("=" * 70)
    lines.append("3x3 Floquetified Bacon-Shor: proof-carrying certification summary")
    lines.append("=" * 70)
    lines.append(f"target            : {result['target']}")
    lines.append(
        f"geometry          : n={s['n']} qubits, L={s['L']} layers, "
        f"{s['N_faults']} spacetime faults, {s['n_records']} records"
    )
    lines.append(
        f"detectors         : {s['n_detectors']} (rank Delta = {s['rank_Delta']}), "
        f"rank Lambda = {s['rank_Lambda']}"
    )
    lines.append(
        f"benign subspaces  : rank(B_stab)={s['rank_B_stab']}, "
        f"rank(B_max)={s['rank_B_max']}, B_stab==B_max: {s['B_stab_eq_B_max']}"
    )
    lines.append(f"ISG rank profile  : {s['rank_profile']}  (k = n - rank)")
    lines.append("-" * 70)
    lines.append("Distance comparison (the central phenomenon):")
    lines.append(f"  naive kernel distance      dist(ker Delta)      = {_fmt(d['naive_kernel'])}")
    lines.append(f"  detector-logical distance                       = {_fmt(d['detector_logical'])}")
    lines.append(
        f"  benign quotient (B_stab)   dist(ker Delta / B_stab) = "
        f"{_fmt(d['benign_quotient_Bstab'])}  [structured witness; incomplete]"
    )
    lines.append(
        f"  benign quotient (B_max)    dist(ker Delta / B_max)  = "
        f"{_fmt(d['benign_quotient_Bmax'])}  [operative benign space]"
    )
    naive_d = d["naive_kernel"].get("distance")
    quot_d = d["benign_quotient_Bmax"].get("distance")
    sep = "STRICT (<)" if (naive_d is not None and quot_d is not None and naive_d < quot_d) else "NOT strict"
    lines.append(
        f"  => naive ({naive_d}) vs benign-quotient ({quot_d}): {sep} separation"
    )
    lines.append("-" * 70)
    lines.append("Low-weight bad-fault search below claimed distance:")
    lines.append(f"  brute force (B_max) = {_fmt(d['bad_fault_under_claimed_Bmax'])}")
    lines.append(f"  z3        (B_max)   = {_fmt(d['z3_bad_fault_under_claimed_Bmax'])}")
    drat = v.get("results", {}).get("bad_fault_drat")
    if drat is not None:
        lines.append(
            f"  DRAT proof pi_d     = {drat.get('status')} "
            f"(re-emitted CNF re-checked by drat-trim)"
        )
    else:
        lines.append("  DRAT proof pi_d     = not attached (cadical/drat-trim absent)")
    lines.append("-" * 70)
    lines.append(f"VERIFIER accepted : {v['accepted']}")
    for issue in v["issues"]:
        lines.append(f"  [{issue['severity']}] {issue['code']}: {issue['message']}")
    lines.append("=" * 70)
    lines.append("Reproduce: python bacon_shor_floquet.py")
    return "\n".join(lines) + "\n"


def write_summary(result: dict[str, Any], summary_path: str) -> None:
    with open(summary_path, "w") as f:
        f.write(render_summary(result))


def run(periods: int = 2, claimed_distance: int = 3, json_path: Optional[str] = None) -> dict[str, Any]:
    build = build_bacon_shor(periods=periods)
    maps = build.maps
    fm = maps.fault_model

    lfm = LinearFaultMaps(Delta=maps.Delta, Lambda=maps.Lambda_total)
    benign_stab = BenignSubspace(maps.B_stab)
    benign_max = BenignSubspace(maps.B_max)

    # Distance metrics.
    naive = DistanceEngine.naive_kernel_distance(lfm)
    det_log = DistanceEngine.detector_logical_distance(lfm)
    quot_stab = DistanceEngine.benign_quotient_distance(lfm, benign_stab)
    quot_max = DistanceEngine.benign_quotient_distance(lfm, benign_max)
    # Operative benign space is B_max; B_stab is reported as a structured witness.
    bad = DistanceEngine.bad_fault_for_claimed_distance(lfm, benign_max, claimed_distance)
    bad_z3 = DistanceEngine.bad_fault_z3_optional(lfm, benign_max, claimed_distance)
    bad_stab = DistanceEngine.bad_fault_for_claimed_distance(lfm, benign_stab, claimed_distance)

    # Verifier on the full certificate. Make the certificate proof-carrying: when
    # the cadical/drat-trim toolchain is present, generate an exportable DRAT UNSAT
    # proof pi_d for the bad-fault formula and attach it, so the trusted checker
    # re-emits its own CNF and re-verifies the refutation (recording
    # UNSAT_DRAT_VERIFIED). The proof is an independent re-checkable witness, not a
    # replacement for the authoritative brute-force/z3 decision.
    cert = assemble_certificate(build, claimed_distance=claimed_distance)
    from drat_artifact import tools_available, generate_drat_proof
    pi_d_proof: Optional[str] = None
    if tools_available():
        gen = generate_drat_proof(lfm, benign_max, claimed_distance)
        if gen["status"] == "UNSAT" and gen["proof_drat"]:
            pi_d_proof = gen["proof_drat"]
            cert.pi_d = pi_d_proof
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)

    summary = maps.summary()
    summary["B_stab_eq_B_max"] = bool(
        GF2.same_rowspace(maps.B_stab, maps.B_max)
    ) if (maps.B_stab.size and maps.B_max.size) else (maps.B_stab.size == maps.B_max.size)

    result = {
        "target": "bacon_shor_3x3_floquet",
        "summary": summary,
        "distances": {
            "naive_kernel": naive.to_dict(),
            "detector_logical": det_log.to_dict(),
            "benign_quotient_Bstab": quot_stab.to_dict(),
            "benign_quotient_Bmax": quot_max.to_dict(),
            "bad_fault_under_claimed_Bmax": bad.to_dict(),
            "z3_bad_fault_under_claimed_Bmax": bad_z3.to_dict(),
            "bad_fault_under_claimed_Bstab": bad_stab.to_dict(),
        },
        "verifier": report.to_dict(),
    }

    if json_path:
        with open(json_path, "w") as f:
            json.dump(result, f, indent=2)
        # Archive the exportable DRAT refutation next to the JSON so the
        # proof-carrying claim is reproducible by an external re-checker
        # (drat-trim -I <cnf> <proof>). Absent the toolchain no proof is written.
        if pi_d_proof is not None:
            drat_path = os.path.splitext(json_path)[0] + "_bad_fault.drat"
            with open(drat_path, "w") as f:
                f.write(pi_d_proof)

    return result


def _fmt(dr: dict) -> str:
    d = dr.get("distance")
    s = dr.get("status")
    return f"{d} ({s})"


if __name__ == "__main__":
    os.makedirs("test_results", exist_ok=True)
    res = run(periods=2, claimed_distance=3, json_path="test_results/bacon_shor_floquet.json")
    write_csv_summary(res, "test_results/bacon_shor_summary.csv")
    write_summary(res, "test_results/bacon_shor_summary.txt")
    s = res["summary"]
    print("=" * 70)
    print("3x3 Floquetified Bacon-Shor certification")
    print("=" * 70)
    print(f"n={s['n']}  L={s['L']}  N_faults={s['N_faults']}  records={s['n_records']}")
    print(f"detectors={s['n_detectors']} (rank {s['rank_Delta']})  "
          f"rank(Lambda)={s['rank_Lambda']}")
    print(f"rank(B_stab)={s['rank_B_stab']}  rank(B_max)={s['rank_B_max']}  "
          f"B_stab==B_max: {s['B_stab_eq_B_max']}")
    print(f"ISG rank profile: {s['rank_profile']}")
    print("-" * 70)
    d = res["distances"]
    print(f"naive_kernel_distance        = {_fmt(d['naive_kernel'])}")
    print(f"detector_logical_distance    = {_fmt(d['detector_logical'])}")
    print(f"benign_quotient (B_stab)     = {_fmt(d['benign_quotient_Bstab'])}  "
          f"[structured witness; incomplete by construction]")
    print(f"benign_quotient (B_max)      = {_fmt(d['benign_quotient_Bmax'])}  "
          f"[operative benign space]")
    print(f"bad_fault < 3, B_max (brute) = {_fmt(d['bad_fault_under_claimed_Bmax'])}")
    print(f"bad_fault < 3, B_max (z3)    = {_fmt(d['z3_bad_fault_under_claimed_Bmax'])}")
    print(f"bad_fault < 3, B_stab (brute)= {_fmt(d['bad_fault_under_claimed_Bstab'])}  "
          f"[expected SAT: witness incomplete]")
    print("-" * 70)
    print(f"VERIFIER accepted: {res['verifier']['accepted']}")
    for issue in res["verifier"]["issues"]:
        print(f"  [{issue['severity']}] {issue['code']}: {issue['message']}")
    print("=" * 70)
