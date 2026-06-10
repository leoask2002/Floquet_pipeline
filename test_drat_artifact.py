#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the DRAT proof-carrying bad-fault artifact (closes R7).

Covers the proof-carrying trust split (untrusted generator emits pi_d, trusted
checker re-emits its OWN canonical CNF and re-verifies pi_d with drat-trim):

  * honest pi_d at the true distance re-verifies -> certificate accepted;
  * a CORRUPTED DRAT is rejected (DRAT_NOT_VERIFIED);
  * a TRUNCATED DRAT is rejected (DRAT_NOT_VERIFIED);
  * a proof for the WRONG distance is rejected even when the distance CLAIM is
    itself true (isolates the proof from the brute-force search);
  * at a distance the code does NOT have, the formula is SAT: no UNSAT proof
    exists and the SAT model decodes to a real bad fault -> DISTANCE_COUNTEREXAMPLE.

Skips cleanly (printing SKIP) if cadical/drat-trim are not on PATH.
"""

from __future__ import annotations

import sys

import numpy as np

from proof_carrying_floquet_full_pipeline import (
    BenignSubspace,
    FloquetVerifier,
    LinearFaultMaps,
)
from drat_artifact import (
    generate_drat_proof,
    prove_distance_from_maps,
    tools_available,
)
from bacon_shor_floquet import build_bacon_shor, assemble_certificate


def _codes(report):
    return {issue["code"] for issue in report.to_dict()["issues"]}


def _bacon_maps(build):
    return LinearFaultMaps(Delta=build.maps.Delta, Lambda=build.maps.Lambda_total), BenignSubspace(build.maps.B_max)


def test_honest_pi_d_accepted():
    """The true-distance certificate carrying a real DRAT proof is accepted and
    the proof re-verifies under the checker's canonical CNF."""
    build = build_bacon_shor(periods=2)
    maps, benign = _bacon_maps(build)
    gen = generate_drat_proof(maps, benign, 3)
    assert gen["status"] == "UNSAT", gen["status"]
    cert = assemble_certificate(build, claimed_distance=3)
    cert.pi_d = gen["proof_drat"]
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert report.accepted, f"honest pi_d rejected: {_codes(report)}"
    assert report.results["bad_fault_drat"]["status"] == "UNSAT_DRAT_VERIFIED", report.results["bad_fault_drat"]
    print("PASS honest pi_d accepted (UNSAT_DRAT_VERIFIED)")


def test_corrupted_drat_rejected():
    """Tampering with a clause in the DRAT proof must break drat-trim verification.

    We STRENGTHEN a derived clause by deleting its first literal: a smaller clause
    is harder to derive, so it is no longer RUP/RAT at its point of addition. (A
    fresh-variable *insertion* would be trivially RAT and would NOT break the
    proof, so corruption must remove information, not add it.)
    """
    build = build_bacon_shor(periods=2)
    maps, benign = _bacon_maps(build)
    gen = generate_drat_proof(maps, benign, 3)
    lines = gen["proof_drat"].splitlines()
    mutated = False
    for i, ln in enumerate(lines):
        toks = ln.split()
        # a clause-addition line: not a comment, not a deletion ('d ...'), >= 2 lits
        if toks and not ln.startswith("c") and toks[0] != "d" and len(toks) >= 3:
            lines[i] = " ".join(toks[1:])  # drop the first literal (keep trailing 0)
            mutated = True
            break
    assert mutated, "no clause-addition line found to corrupt"
    corrupted = "\n".join(lines) + "\n"
    cert = assemble_certificate(build, claimed_distance=3)
    cert.pi_d = corrupted
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report.accepted, "corrupted DRAT accepted"
    assert "DRAT_NOT_VERIFIED" in _codes(report), _codes(report)
    print("PASS corrupted DRAT rejected (DRAT_NOT_VERIFIED)")


def test_truncated_drat_rejected():
    """Dropping the refutation's whole tail (the conflict-deriving clauses) must
    break verification. (Removing only the final empty clause does NOT suffice:
    drat-trim back-derives the conflict from the remaining unit clauses, so the
    truncation must remove the derivation itself.)"""
    build = build_bacon_shor(periods=2)
    maps, benign = _bacon_maps(build)
    gen = generate_drat_proof(maps, benign, 3)
    lines = gen["proof_drat"].splitlines()
    truncated = "\n".join(lines[: max(1, len(lines) // 2)]) + "\n"
    cert = assemble_certificate(build, claimed_distance=3)
    cert.pi_d = truncated
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report.accepted, "truncated DRAT accepted"
    assert "DRAT_NOT_VERIFIED" in _codes(report), _codes(report)
    print("PASS truncated DRAT rejected (DRAT_NOT_VERIFIED)")


def test_wrong_distance_proof_rejected():
    """A proof for d=2 attached to a (genuinely true) d=3 claim must be rejected.

    The distance claim d=3 is correct (brute force certifies UNSAT_BY_EXHAUSTION),
    so this isolates the DRAT check: the supplied proof refutes the d=2 formula,
    not the checker's d=3 CNF (different Sinz counter), so it must not verify.
    """
    build = build_bacon_shor(periods=2)
    maps, benign = _bacon_maps(build)
    gen2 = generate_drat_proof(maps, benign, 2)
    assert gen2["status"] == "UNSAT", gen2["status"]
    cert = assemble_certificate(build, claimed_distance=3)
    cert.pi_d = gen2["proof_drat"]  # proof for the WRONG distance
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    # The brute-force distance claim itself is sound...
    assert report.results["bad_fault_check"]["status"] == "UNSAT_BY_EXHAUSTION"
    # ...but the mismatched proof is rejected.
    assert not report.accepted, "wrong-distance proof accepted"
    assert "DRAT_NOT_VERIFIED" in _codes(report), _codes(report)
    print("PASS wrong-distance proof rejected (DRAT_NOT_VERIFIED, claim itself sound)")


def test_overclaim_sat_counterexample():
    """At d=4 the Bacon-Shor bad-fault formula is SAT: no UNSAT proof exists and
    the SAT model decodes to a real weight-3 bad fault -> DISTANCE_COUNTEREXAMPLE."""
    build = build_bacon_shor(periods=2)
    maps, benign = _bacon_maps(build)
    gen = generate_drat_proof(maps, benign, 4)
    assert gen["status"] == "SAT", gen["status"]
    e = gen["witness"]
    assert e is not None
    assert not ((maps.Delta @ e) % 2).any(), "SAT witness is detected"
    assert ((benign.R_B @ e) % 2).any(), "SAT witness is benign"
    assert int(e.sum()) <= 3, "SAT witness exceeds weight 3"
    # An honest generator cannot ship pi_d here; the checker still rejects d=4.
    cert = assemble_certificate(build, claimed_distance=4)
    report = FloquetVerifier().verify(cert, exhaustive_distance=True)
    assert not report.accepted, "overclaim d=4 accepted"
    assert "DISTANCE_COUNTEREXAMPLE" in _codes(report), _codes(report)
    print(f"PASS overclaim d=4 -> SAT counterexample (weight {int(e.sum())}, DISTANCE_COUNTEREXAMPLE)")


def main() -> int:
    if not tools_available():
        print("SKIP test_drat_artifact: cadical/drat-trim not on PATH")
        return 0
    test_honest_pi_d_accepted()
    test_corrupted_drat_rejected()
    test_truncated_drat_rejected()
    test_wrong_distance_proof_rejected()
    test_overclaim_sat_counterexample()
    print("\nALL DRAT ARTIFACT TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
