#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
theta_toy_floquet.py

Second certification target: a MINIMAL genuinely time-dependent Floquet protocol
whose record-dependent logical term Theta is *load-bearing* for soundness.

Purpose (manuscript R6): the Bacon-Shor target has Theta = 0, so it cannot
exercise the record-dependent branch of the logical map. This target is a
deliberate COUNTEREXAMPLE protocol that does: a single undetected measurement-
outcome flip on a *free* record is logically harmful ONLY through Theta. A
Theta-blind checker (Lambda restricted to its Pauli-pairing part) classifies the
fault as benign and OVER-CERTIFIES the distance; the full checker catches it.

Construction (n=4, k=1):
    Code  C = <XXXX, ZZZZ, Z1Z2>,  logical Xbar = X1X2, Zbar = Z1Z3.
    One period (4 layers), then a closing full-check layer:
        L0 = {XXXX, ZZZZ}      (global syndrome refresh)
        L1 = {X2X3}            (free check, measured ALONE)
        L2 = {XXXX, ZZZZ}
        L3 = {Z1Z2}            (free check, measured ALONE)
        L4 = {XXXX, ZZZZ}      (closing refresh; seals boundary Pauli windows)
    The third stabilizer alternates Z1Z2 <-> X2X3 (they anticommute), so the ISG
    is genuinely time dependent: S0 -> S2 = <XXXX,ZZZZ,X2X3> -> back to S0.

Why Theta is load-bearing here:
  * Each free check is measured alone, so its outcome record is *free* (in the
    support of no detector): a single measflip on it is undetected (Delta e = 0).
  * A measflip carries NO Pauli, so its Pauli-pairing logical effect is identically
    zero (Lambda_pauli e = 0): a Theta-blind checker sees it as benign.
  * The Zbar readout is reconstructed from the free Z1Z2 outcome via transport, so
    the fault flips Zbar through Theta (Lambda_total e != 0): it is truly harmful.
  * Every single Pauli anticommutes with XXXX or ZZZZ and is caught by a full-check
    layer, so the Pauli-only (Theta-blind) distance is 2 while the true distance is 1.

Headline: true distance d_with_Theta = 1  <  d_Theta_blind = 2.
"""

from __future__ import annotations

import csv
import json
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
    build_record_index,
    find_transport_witness_linear,
    kernel_intersection,
    build_spacetime_maps,
    SpacetimeMaps,
)


N_QUBITS = 4
K_LOGICAL = 1


# =============================================================================
# Operators
# =============================================================================


def _ops(space: SymplecticSpace) -> dict[str, np.ndarray]:
    def P(x=(), z=()):
        return space.pauli(x=list(x), z=list(z))

    return {
        "XXXX": P(x=[1, 2, 3, 4]),
        "ZZZZ": P(z=[1, 2, 3, 4]),
        "Z1Z2": P(z=[1, 2]),
        "X2X3": P(x=[2, 3]),
        "X1X2": P(x=[1, 2]),
        "Z1Z3": P(z=[1, 3]),
        "Z2Z3": P(z=[2, 3]),
    }


def _layer_mats(op: dict[str, np.ndarray], periods: int) -> list[np.ndarray]:
    La = np.vstack([op["XXXX"], op["ZZZZ"]]).astype(GF2_DTYPE)  # full-check layer
    Lb = op["X2X3"].reshape(1, -1).astype(GF2_DTYPE)            # free check (alone)
    Ld = op["Z1Z2"].reshape(1, -1).astype(GF2_DTYPE)            # free check (alone)
    period = [La, Lb, La, Ld]
    return (period * periods) + [La]  # close on a full-check layer to seal Pauli windows


# =============================================================================
# Schedule assembly (mirrors bacon_shor_floquet.BaconShorBuild)
# =============================================================================


@dataclass
class ThetaToyBuild:
    space: SymplecticSpace
    schedule: UnrolledSchedule
    protocol: FloquetProtocol
    prop: Any
    logical_frames: list[LogicalFrame]
    transport: list[Any]
    maps: SpacetimeMaps
    k: int
    L: int


def build_theta_toy(periods: int = 1, seal_boundary: bool = True) -> ThetaToyBuild:
    """Build the Theta-load-bearing toy certification target.

    Boundary closure. We always seal the post-readout *Pauli* slot
    (``max_pauli_slot = L-1``; sound, it only removes never-measured terminal
    Paulis) but keep a REALISTIC noisy final measurement layer
    (``ideal_readout = False``). The terminal logical readout therefore genuinely
    depends, through the record-dependent term Theta, on the most recent noisy
    free record -- which is exactly the phenomenon this target exercises. An
    idealized noiseless full-ISG readout would instead detect that fault, at the
    cost of an extra round; the manuscript point is that certifying the realistic
    noisy-readout distance REQUIRES tracking Theta.

    ``seal_boundary=False`` additionally drops the Pauli-slot seal (allowing
    never-measured terminal Paulis) and is only used by soundness stress tests.
    """
    space = SymplecticSpace(N_QUBITS)
    k = K_LOGICAL
    op = _ops(space)

    # Ideal initial stabilizer group S0 = <XXXX, ZZZZ, Z1Z2> (rank n - k = 3).
    S_init = GF2.rowspace_basis(
        np.vstack([op["XXXX"], op["ZZZZ"], op["Z1Z2"]]), width=space.width
    )
    S0 = StabilizerSubspace(space, S_init, name="S0")
    assert S0.is_isotropic(), "S_init not isotropic"
    assert S0.rank == N_QUBITS - k, f"S_init rank {S0.rank} != {N_QUBITS - k}"

    # Build the protocol so its MeasurementLayers canonicalise each layer; the
    # spacetime schedule reuses these canonical matrices (single source of truth
    # for the trusted checker's map recomputation).
    layers_raw = _layer_mats(op, periods)
    protocol = FloquetProtocol(
        space=space,
        S0=S0,
        layers=[
            MeasurementLayer(space, M, name=f"M{t}", time_index=t)
            for t, M in enumerate(layers_raw)
        ],
        name="theta_toy_floquet",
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

    # Declare logical frames by ISG type. Xbar = X1X2 throughout. For Zbar we use
    # Z1Z3 at S0-type slots (where Z1Z2 in S_t) and Z2Z3 at S2-type slots (where
    # X2X3 in S_t). The two Zbar reps differ by Z1Z2: switching BACK to Z1Z3 after
    # a free Z1Z2 measurement forces the transport to absorb that *free* record into
    # the declared readout (Theta != 0). This is the physically generic case: a real
    # Floquet logical observable is a product of dynamically-measured outcomes.
    def _in_rowspace(v: np.ndarray, S: StabilizerSubspace) -> bool:
        G = S.generators
        base = GF2.rank(G)
        return GF2.rank(np.vstack([G, v.reshape(1, -1)])) == base

    frames = []
    for t, S in enumerate(stabs):
        s2_type = _in_rowspace(op["X2X3"], S)
        zbar = op["Z2Z3"] if s2_type else op["Z1Z3"]
        F = np.vstack([op["X1X2"], zbar]).astype(GF2_DTYPE)
        Lf = LogicalFrame(space, F, k=k, name=f"L{t}")
        assert Lf.is_valid_for(S), f"declared logical frame invalid at slot {t}"
        frames.append(Lf)

    # Linear transport witnesses consistent with the stored frames.
    transport = []
    for t in range(L):
        W = find_transport_witness_linear(
            stabs[t], protocol.layers[t], stabs[t + 1], frames[t], frames[t + 1]
        )
        if W is None:
            raise RuntimeError(f"transport witness solve failed at layer {t}")
        transport.append(W)

    maps = build_spacetime_maps(
        schedule,
        frames,
        transport,
        k,
        max_pauli_slot=(L - 1) if seal_boundary else None,
        prop=prop,
        ideal_readout=False,  # realistic noisy final readout; see docstring
    )

    return ThetaToyBuild(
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
# Theta-blind maps and the load-bearing witness
# =============================================================================


def blind_maps(maps: SpacetimeMaps) -> tuple[np.ndarray, np.ndarray]:
    """Return (Lambda_pauli, B_pauli) for the Theta-BLIND checker.

    Lambda_pauli = Lambda_total XOR (Theta @ Omega): the residual Pauli-pairing
    logical map with the record-dependent Theta branch removed.
    B_pauli      = ker(Delta) ∩ ker(Lambda_pauli): the benign space such a checker
    would (unsoundly) certify against.
    """
    TO = (GF2.arr(maps.Theta) @ GF2.arr(maps.Omega)) % 2 if maps.Theta.size else np.zeros_like(maps.Lambda_total)
    Lambda_pauli = (maps.Lambda_total ^ TO).astype(GF2_DTYPE)
    B_pauli = kernel_intersection(maps.Delta, Lambda_pauli, maps.fault_model.N)
    return Lambda_pauli, B_pauli


def find_theta_witness(maps: SpacetimeMaps) -> dict[str, Any]:
    """Find an explicit minimal witness e* that is Theta-routed-harmful.

    Conditions: |e*| = 1 (a single measflip), Delta e* = 0 (undetected),
    Lambda_pauli e* = 0 (Theta-blind: benign), Lambda_total e* != 0 (harmful).
    Returns a dict describing the witness; raises if none exists (fail loudly).
    """
    fm = maps.fault_model
    Lambda_pauli, _ = blind_maps(maps)
    rl, rr, _ = build_record_index(maps.schedule)
    for col in range(fm.N):
        if fm.measflip_record[col] is None:
            continue  # only measflips can be Pauli-benign yet logically nonzero
        if maps.Delta.size and maps.Delta[:, col].any():
            continue  # detected
        if Lambda_pauli[:, col].any():
            continue  # Pauli-harmful (shouldn't happen for a measflip)
        if not maps.Lambda_total[:, col].any():
            continue  # logically trivial
        rec = fm.measflip_record[col]
        e = np.zeros(fm.N, dtype=GF2_DTYPE)
        e[col] = 1
        return {
            "column": int(col),
            "label": fm.labels[col],
            "weight": 1,
            "record_index": int(rec),
            "record_layer": int(rl[rec]),
            "record_generator": maps.schedule.space.vector_to_pauli_string(
                rr[rec].reshape(1, -1)
            ),
            "bitstring": GF2.to_bitstring(e),
            "delta_syndrome": [int(b) for b in (maps.Delta @ e % 2)] if maps.Delta.size else [],
            "lambda_pauli_effect": [int(b) for b in (Lambda_pauli @ e % 2)],
            "lambda_total_effect": [int(b) for b in (maps.Lambda_total @ e % 2)],
        }
    raise RuntimeError(
        "No Theta-routed weight-1 witness found: construction is not Theta-load-bearing."
    )


# =============================================================================
# Certificate assembly (true checker; operative benign space B_max)
# =============================================================================


def assemble_certificate(build: ThetaToyBuild, claimed_distance: int = 1) -> FloquetCertificate:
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
        spacetime_maps=True,
        max_pauli_slot=build.L - 1,
        ideal_readout=False,
        metadata={
            "target": "theta_toy_floquet",
            "periods": (build.L - 1) // 4,
            "benign_space": "B_max = ker(Delta) ∩ ker(Lambda_total)",
            "boundary_closure": {"max_pauli_slot": build.L - 1, "ideal_readout": False},
            "boundary_note": (
                "terminal Pauli slot sealed (max_pauli_slot=L-1); final measurement "
                "layer kept noisy (realistic) so the terminal logical readout depends "
                "on a free record via Theta"
            ),
            "phenomenon": "Theta load-bearing: true distance < Theta-blind distance",
        },
    )


# =============================================================================
# Run + artifacts
# =============================================================================


def run(
    periods: int = 1,
    claimed_distance: int = 1,
    json_path: Optional[str] = None,
) -> dict[str, Any]:
    build = build_theta_toy(periods=periods)
    maps = build.maps
    Lambda_pauli, B_pauli = blind_maps(maps)

    # True (Theta-aware) checker.
    lfm_true = LinearFaultMaps(Delta=maps.Delta, Lambda=maps.Lambda_total)
    benign_true = BenignSubspace(maps.B_max)
    # Theta-blind checker.
    lfm_blind = LinearFaultMaps(Delta=maps.Delta, Lambda=Lambda_pauli)
    benign_blind = BenignSubspace(B_pauli)

    witness = find_theta_witness(maps)
    inflated = claimed_distance + 1  # the distance a Theta-blind checker over-certifies

    distances = {
        # --- true checker (with Theta) ---
        "true_naive_kernel": DistanceEngine.naive_kernel_distance(lfm_true).to_dict(),
        "true_detector_logical": DistanceEngine.detector_logical_distance(lfm_true).to_dict(),
        "true_benign_quotient_Bmax": DistanceEngine.benign_quotient_distance(lfm_true, benign_true).to_dict(),
        # honest claim (true distance) is certified ...
        "true_bad_fault_at_claimed": DistanceEngine.bad_fault_for_claimed_distance(
            lfm_true, benign_true, claimed_distance
        ).to_dict(),
        # ... but the inflated claim is refuted by the Theta-routed witness:
        "true_bad_fault_at_inflated": DistanceEngine.bad_fault_for_claimed_distance(
            lfm_true, benign_true, inflated
        ).to_dict(),
        # --- Theta-blind checker (Pauli-only Lambda) ---
        "blind_detector_logical": DistanceEngine.detector_logical_distance(lfm_blind).to_dict(),
        # Theta-blind checker UNSOUNDLY certifies the inflated claim:
        "blind_bad_fault_at_inflated": DistanceEngine.bad_fault_for_claimed_distance(
            lfm_blind, benign_blind, inflated
        ).to_dict(),
    }

    true_d = distances["true_detector_logical"].get("distance")
    blind_d = distances["blind_detector_logical"].get("distance")

    # Verifier on the honest certificate (claimed = true distance): must ACCEPT.
    cert_ok = assemble_certificate(build, claimed_distance=claimed_distance)
    report_ok = FloquetVerifier().verify(cert_ok, exhaustive_distance=True)
    # Verifier on the inflated certificate (claimed = true + 1): must REJECT
    # (DISTANCE_COUNTEREXAMPLE) via the Theta-routed witness.
    cert_bad = assemble_certificate(build, claimed_distance=inflated)
    report_bad = FloquetVerifier().verify(cert_bad, exhaustive_distance=True)

    summary = maps.summary()
    summary["rank_Lambda_pauli"] = GF2.rank(Lambda_pauli)
    summary["rank_B_pauli"] = GF2.rank(B_pauli)
    summary["theta_nonzero"] = bool(maps.Theta.any())

    result = {
        "target": "theta_toy_floquet",
        "summary": summary,
        "true_distance": true_d,
        "theta_blind_distance": blind_d,
        "theta_load_bearing": bool(true_d is not None and blind_d is not None and true_d < blind_d),
        "witness": witness,
        "distances": distances,
        "verifier_honest_claim": {
            "claimed_distance": claimed_distance,
            "report": report_ok.to_dict(),
        },
        "verifier_inflated_claim": {
            "claimed_distance": inflated,
            "report": report_bad.to_dict(),
        },
    }

    # Self-assertions: fail loudly if the construction stops being load-bearing.
    assert result["theta_load_bearing"], "Theta is not load-bearing (true >= blind distance)"
    assert witness["lambda_pauli_effect"] == [0] * (2 * build.k), "witness not Pauli-benign"
    assert any(witness["lambda_total_effect"]), "witness not logically harmful"
    assert all(b == 0 for b in witness["delta_syndrome"]), "witness not undetected"
    assert report_ok.accepted, "verifier rejected the honest claim"
    assert not report_bad.accepted, "verifier accepted the inflated claim"

    if json_path:
        with open(json_path, "w") as f:
            json.dump(result, f, indent=2)
    return result


def write_csv_summary(result: dict[str, Any], csv_path: str) -> None:
    """One row per distance metric (true vs Theta-blind)."""
    order = [
        "true_naive_kernel",
        "true_detector_logical",
        "true_benign_quotient_Bmax",
        "true_bad_fault_at_claimed",
        "true_bad_fault_at_inflated",
        "blind_detector_logical",
        "blind_bad_fault_at_inflated",
    ]
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=["metric", "distance", "status", "checked_patterns", "elapsed_sec"]
        )
        w.writeheader()
        for key in order:
            dr = result["distances"][key]
            w.writerow({
                "metric": key,
                "distance": dr.get("distance"),
                "status": dr.get("status"),
                "checked_patterns": dr.get("checked_patterns"),
                "elapsed_sec": dr.get("elapsed_sec"),
            })


def render_summary(result: dict[str, Any]) -> str:
    s = result["summary"]
    w = result["witness"]
    lines: list[str] = []
    lines.append("=" * 72)
    lines.append("Theta-load-bearing Floquet toy: proof-carrying certification summary")
    lines.append("=" * 72)
    lines.append(f"target            : {result['target']}")
    lines.append(
        f"geometry          : n={s['n']} qubits, L={s['L']} layers, "
        f"{s['N_faults']} spacetime faults, {s['n_records']} records"
    )
    lines.append(
        f"detectors         : {s['n_detectors']} (rank Delta = {s['rank_Delta']}); "
        f"rank Lambda_total = {s['rank_Lambda']}, rank Lambda_pauli = {s['rank_Lambda_pauli']}"
    )
    lines.append(f"Theta nonzero     : {s['theta_nonzero']}   (record-dependent logical branch present)")
    lines.append(f"ISG rank profile  : {s['rank_profile']}  (k = n - rank; time-dependent)")
    lines.append("-" * 72)
    lines.append("Central phenomenon (Theta is load-bearing for soundness):")
    lines.append(f"  true distance (with Theta)        d_with_Theta  = {result['true_distance']}")
    lines.append(f"  Theta-blind distance (Pauli-only) d_Theta_blind = {result['theta_blind_distance']}")
    sep = "STRICT (<)" if result["theta_load_bearing"] else "NOT strict"
    lines.append(f"  => {sep} separation: omitting Theta OVER-CERTIFIES the distance.")
    lines.append("-" * 72)
    lines.append("Explicit Theta-routed witness e* (a single undetected measflip):")
    lines.append(f"  fault            : {w['label']}  (|e*| = {w['weight']})")
    lines.append(f"  flips record     : #{w['record_index']} = {w['record_generator']} @ layer L{w['record_layer']}")
    lines.append(f"  Delta e*         : {w['delta_syndrome']}        (undetected)")
    lines.append(f"  Lambda_pauli e*  : {w['lambda_pauli_effect']}        (Theta-blind: benign)")
    lines.append(f"  Lambda_total e*  : {w['lambda_total_effect']}        (truly harmful -> via Theta)")
    lines.append("-" * 72)
    vo = result["verifier_honest_claim"]
    vb = result["verifier_inflated_claim"]
    lines.append(f"VERIFIER (honest claim d={vo['claimed_distance']})   accepted : {vo['report']['accepted']}")
    lines.append(f"VERIFIER (inflated claim d={vb['claimed_distance']}) accepted : {vb['report']['accepted']}  (must be False)")
    for issue in vb["report"]["issues"]:
        lines.append(f"  [{issue['severity']}] {issue['code']}: {issue['message']}")
    lines.append("=" * 72)
    lines.append("Reproduce: python theta_toy_floquet.py")
    return "\n".join(lines) + "\n"


def write_summary(result: dict[str, Any], summary_path: str) -> None:
    with open(summary_path, "w") as f:
        f.write(render_summary(result))


if __name__ == "__main__":
    import os

    os.makedirs("test_results", exist_ok=True)
    res = run(periods=1, claimed_distance=1, json_path="test_results/theta_toy_floquet.json")
    write_csv_summary(res, "test_results/theta_toy_summary.csv")
    write_summary(res, "test_results/theta_toy_summary.txt")
    print(render_summary(res), end="")
