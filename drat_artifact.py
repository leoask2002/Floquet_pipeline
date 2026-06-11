#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Trusted CNF encoder + exportable DRAT UNSAT proof for the bad-fault formula.

This module makes the "proof-carrying" claim honest (closes audit item R7): the
soundness obligation behind a claimed distance d is the UNSATISFIABILITY of the
*bad-fault formula*

    exists e in GF(2)^N :   Delta e = 0   AND   e notin B   AND   |e| <= d-1 ,

i.e. "there is a low-weight, detector-invisible, non-benign spacetime fault".
If this formula is UNSAT, then every fault of weight < d is either detected or
benign, so the benign-quotient distance is >= d.

A SAT solver (cadical) can EMIT a DRAT refutation when the formula is UNSAT; an
independent checker (drat-trim) re-verifies that refutation clause-by-clause.
The pair {CNF, DRAT} is a transferable certificate: anyone can re-check it
without trusting cadical, this code, or the generator.

Encoding (all auxiliary variables are definitional Tseitin extensions, so the
encoding is equisatisfiable with the formula above):

  * Delta e = 0          : one even-parity (XOR = 0) constraint per detector row,
                           encoded as a chain of binary XOR gates.
  * e notin B            : with R_B a parity-check matrix for B (ker R_B = B),
                           e notin B  <=>  R_B e != 0  <=>  OR_j (R_B[j] . e = 1).
                           Each y_j <=> parity(R_B[j] . e) is a Tseitin XOR gate;
                           a single clause OR_j y_j forbids e in B.
  * |e| <= d-1           : Sinz (2005) sequential-counter at-most-k encoding,
                           NOT the quadratic binomial encoding.

Trust posture: this file is part of the TRUSTED checker only insofar as it
*emits* the CNF; correctness is delegated to drat-trim, which is gated on the
literal string "s VERIFIED" (drat-trim's exit code is unreliable). The generator
never supplies the CNF or the variable ordering; the checker re-derives both.

No third-party SAT Python bindings are used (python-sat stays deferred); the
DIMACS CNF is hand-emitted and cadical/drat-trim are invoked as subprocesses.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import numpy as np

from proof_carrying_floquet_full_pipeline import (
    GF2,
    GF2_DTYPE,
    BenignSubspace,
    DistanceEngine,
    LinearFaultMaps,
)

CADICAL = "cadical"
DRAT_TRIM = "drat-trim"


# =============================================================================
# Minimal DIMACS CNF builder with Tseitin / Sinz gadgets
# =============================================================================


class CNF:
    """A growable CNF over 1-indexed boolean variables (DIMACS convention)."""

    def __init__(self, n_primary: int) -> None:
        # Variables 1..n_primary are the primary fault bits e_0..e_{N-1}.
        self.n_primary = n_primary
        self.nvars = n_primary
        self.clauses: list[list[int]] = []

    # -- variable / clause allocation ------------------------------------------
    def new_var(self) -> int:
        self.nvars += 1
        return self.nvars

    def add(self, clause: list[int]) -> None:
        self.clauses.append(list(clause))

    # -- Tseitin XOR-chain: assert XOR(lits) == rhs (rhs in {0,1}) --------------
    def add_xor_eq(self, lits: list[int], rhs: int) -> None:
        lits = list(lits)
        if not lits:
            if rhs == 1:
                self.add([])  # empty clause => UNSAT (0 cannot have odd parity)
            return
        if len(lits) == 1:
            v = lits[0]
            self.add([v] if rhs == 1 else [-v])
            return
        acc = lits[0]
        for nxt in lits[1:-1]:
            g = self.new_var()  # g <=> acc XOR nxt
            self.add([-acc, -nxt, -g])
            self.add([acc, nxt, -g])
            self.add([acc, -nxt, g])
            self.add([-acc, nxt, g])
            acc = g
        last = lits[-1]
        if rhs == 0:  # acc XOR last = 0  <=>  acc == last
            self.add([-acc, last])
            self.add([acc, -last])
        else:  # acc XOR last = 1  <=>  acc != last
            self.add([acc, last])
            self.add([-acc, -last])

    # -- Sinz sequential-counter at-most-k -------------------------------------
    def add_at_most_k(self, xs: list[int], k: int) -> None:
        n = len(xs)
        if k <= 0:
            for x in xs:
                self.add([-x])  # at most 0 => all false
            return
        if n <= k:
            return  # trivially satisfiable
        s = [[self.new_var() for _ in range(k)] for _ in range(n)]
        self.add([-xs[0], s[0][0]])
        for j in range(1, k):
            self.add([-s[0][j]])
        for i in range(1, n):
            self.add([-xs[i], s[i][0]])
            self.add([-s[i - 1][0], s[i][0]])
            for j in range(1, k):
                self.add([-xs[i], -s[i - 1][j - 1], s[i][j]])
                self.add([-s[i - 1][j], s[i][j]])
            self.add([-xs[i], -s[i - 1][k - 1]])

    # -- serialisation ---------------------------------------------------------
    def to_dimacs(self) -> str:
        lines = [f"p cnf {self.nvars} {len(self.clauses)}"]
        for cl in self.clauses:
            lines.append(" ".join(str(x) for x in cl) + " 0")
        return "\n".join(lines) + "\n"


# =============================================================================
# Bad-fault formula encoder
# =============================================================================


def encode_bad_fault(Delta: np.ndarray, R_B: np.ndarray, d: int, N: int) -> tuple[CNF, list[int]]:
    """Build CNF for { Delta e = 0, R_B e != 0, |e| <= d-1 }.

    Returns (cnf, e_vars) where e_vars[i] is the DIMACS variable for fault bit i.
    Variable ordering is CANONICAL: e_0..e_{N-1} are variables 1..N, then aux
    vars are allocated in a fixed traversal order (detectors, then R_B rows, then
    the Sinz counter). This determinism is what lets the checker re-emit a
    byte-identical CNF in A2.
    """
    Delta = GF2.arr(Delta) if Delta.size else np.zeros((0, N), dtype=GF2_DTYPE)
    R_B = GF2.arr(R_B) if R_B.size else np.zeros((0, N), dtype=GF2_DTYPE)
    cnf = CNF(N)
    e_vars = list(range(1, N + 1))

    # (1) Delta e = 0 : even parity per detector row.
    for row in Delta:
        support = [e_vars[i] for i in range(N) if row[i]]
        if support:
            cnf.add_xor_eq(support, 0)

    # (2) e notin B : OR_j y_j, y_j <=> parity(R_B[j] . e).
    y_vars: list[int] = []
    for row in R_B:
        support = [e_vars[i] for i in range(N) if row[i]]
        if not support:
            continue  # all-zero row imposes nothing
        y = cnf.new_var()
        cnf.add_xor_eq(support + [y], 0)  # forces y = parity(support)
        y_vars.append(y)
    if y_vars:
        cnf.add(y_vars)  # at least one parity bit is 1  =>  e notin B
    else:
        cnf.add([])  # B is the full space: no non-benign vector exists => UNSAT

    # (3) |e| <= d - 1.
    cnf.add_at_most_k(e_vars, d - 1)

    return cnf, e_vars


# =============================================================================
# Solver / checker subprocess drivers
# =============================================================================


def _require_tools() -> None:
    for tool in (CADICAL, DRAT_TRIM):
        if shutil.which(tool) is None:
            raise RuntimeError(
                f"required tool '{tool}' not found on PATH; install via package management"
            )


def _parse_model(stdout: str) -> set[int]:
    """Parse cadical 'v' lines into the set of true (positive) variables."""
    true_vars: set[int] = set()
    for line in stdout.splitlines():
        if line.startswith("v "):
            for tok in line[2:].split():
                lit = int(tok)
                if lit == 0:
                    continue
                if lit > 0:
                    true_vars.add(lit)
    return true_vars


def run_cadical(cnf_path: Path, proof_path: Optional[Path]) -> tuple[str, Optional[set[int]]]:
    """Run cadical. Returns ("SAT", true_vars) or ("UNSAT", None)."""
    args = [CADICAL, str(cnf_path)]
    if proof_path is not None:
        args += [str(proof_path), "--no-binary"]  # ASCII DRAT for drat-trim -I
    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode == 10:
        return "SAT", _parse_model(proc.stdout)
    if proc.returncode == 20:
        return "UNSAT", None
    raise RuntimeError(
        f"cadical returned unexpected code {proc.returncode}\n{proc.stdout[-800:]}\n{proc.stderr[-400:]}"
    )


def verify_drat(cnf_path: Path, proof_path: Path) -> bool:
    """Re-check a DRAT refutation with drat-trim. Gate on 's VERIFIED' literal."""
    proc = subprocess.run(
        [DRAT_TRIM, str(cnf_path), str(proof_path), "-I"],
        capture_output=True,
        text=True,
    )
    return "s VERIFIED" in proc.stdout


# =============================================================================
# Public API: prove the bad-fault formula UNSAT (or exhibit a SAT counterexample)
# =============================================================================


@dataclass
class DratResult:
    """Outcome of attempting the bad-fault proof for a claimed distance d."""

    d: int
    status: str  # "UNSAT_VERIFIED" | "UNSAT_UNVERIFIED" | "SAT"
    verified: bool
    witness: Optional[np.ndarray] = None
    weight: Optional[int] = None
    n_vars: int = 0
    n_clauses: int = 0
    elapsed_sec: float = 0.0
    cnf_path: Optional[str] = None
    drat_path: Optional[str] = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        out = {
            "d": self.d,
            "status": self.status,
            "verified": self.verified,
            "weight": self.weight,
            "n_vars": self.n_vars,
            "n_clauses": self.n_clauses,
            "elapsed_sec": self.elapsed_sec,
            "cnf_path": self.cnf_path,
            "drat_path": self.drat_path,
            "details": self.details,
        }
        if self.witness is not None:
            out["witness"] = GF2.to_bitstring(self.witness)
        return out


def prove_bad_fault(
    Delta: np.ndarray,
    R_B: np.ndarray,
    N: int,
    d: int,
    workdir: Optional[Path] = None,
    keep: bool = False,
) -> DratResult:
    """Encode and solve the bad-fault formula for claimed distance d.

    UNSAT  => the formula has a drat-trim-VERIFIED refutation (proof-carrying).
    SAT    => a low-weight bad fault exists; the decoded witness is re-checked
              against the EXACT GF(2) conditions (Delta e = 0, R_B e != 0,
              |e| <= d-1) so the SAT model is never trusted on the solver's word.
    """
    _require_tools()
    start = time.time()

    cnf, e_vars = encode_bad_fault(Delta, R_B, d, N)

    own_dir = workdir is None
    base = Path(workdir) if workdir is not None else Path(tempfile.mkdtemp(prefix="drat_"))
    base.mkdir(parents=True, exist_ok=True)
    cnf_path = base / f"bad_fault_d{d}.cnf"
    drat_path = base / f"bad_fault_d{d}.drat"
    cnf_path.write_text(cnf.to_dimacs())

    try:
        status, true_vars = run_cadical(cnf_path, drat_path)

        if status == "UNSAT":
            verified = verify_drat(cnf_path, drat_path)
            return DratResult(
                d=d,
                status="UNSAT_VERIFIED" if verified else "UNSAT_UNVERIFIED",
                verified=verified,
                n_vars=cnf.nvars,
                n_clauses=len(cnf.clauses),
                elapsed_sec=time.time() - start,
                cnf_path=str(cnf_path) if keep else None,
                drat_path=str(drat_path) if keep else None,
            )

        # SAT: decode and independently re-check the witness over GF(2).
        assert true_vars is not None
        e = np.zeros(N, dtype=GF2_DTYPE)
        for i in range(N):
            if e_vars[i] in true_vars:
                e[i] = 1
        Delta_arr = GF2.arr(Delta) if Delta.size else np.zeros((0, N), dtype=GF2_DTYPE)
        R_B_arr = GF2.arr(R_B) if R_B.size else np.zeros((0, N), dtype=GF2_DTYPE)
        undetected = not (Delta_arr.size and ((Delta_arr @ e) % 2).any())
        nonbenign = bool(R_B_arr.size and ((R_B_arr @ e) % 2).any())
        weight = GF2.hamming_weight(e)
        ok = undetected and nonbenign and (weight <= d - 1)
        if not ok:
            raise RuntimeError(
                f"cadical SAT model fails exact GF(2) re-check (d={d}): "
                f"undetected={undetected} nonbenign={nonbenign} weight={weight}"
            )
        return DratResult(
            d=d,
            status="SAT",
            verified=True,  # witness re-checked exactly over GF(2)
            witness=e,
            weight=weight,
            n_vars=cnf.nvars,
            n_clauses=len(cnf.clauses),
            elapsed_sec=time.time() - start,
            cnf_path=str(cnf_path) if keep else None,
            drat_path=str(drat_path) if keep else None,
            details={"undetected": undetected, "nonbenign": nonbenign},
        )
    finally:
        if own_dir and not keep:
            shutil.rmtree(base, ignore_errors=True)


def prove_distance_from_maps(
    maps: LinearFaultMaps,
    benign: BenignSubspace,
    d: int,
    workdir: Optional[Path] = None,
    keep: bool = False,
) -> DratResult:
    """Convenience wrapper: pull Delta and R_B straight from the certificate maps."""
    return prove_bad_fault(maps.Delta, benign.R_B, maps.N, d, workdir=workdir, keep=keep)


# =============================================================================
# Proof-carrying split: UNTRUSTED generator emits pi_d, TRUSTED checker re-checks
# =============================================================================


def tools_available() -> bool:
    return shutil.which(CADICAL) is not None and shutil.which(DRAT_TRIM) is not None


def generate_drat_proof(maps: LinearFaultMaps, benign: BenignSubspace, d: int) -> dict[str, Any]:
    """GENERATOR side (untrusted): solve the bad-fault formula for distance d.

    If UNSAT, return the DRAT refutation text as the proof artifact pi_d; if SAT,
    return the decoded counterexample fault (no refutation exists). This is the
    expensive step the proof-carrying model pushes onto the untrusted generator.
    """
    _require_tools()
    cnf, e_vars = encode_bad_fault(maps.Delta, benign.R_B, d, maps.N)
    base = Path(tempfile.mkdtemp(prefix="dratgen_"))
    try:
        cnf_path = base / "f.cnf"
        drat_path = base / "f.drat"
        cnf_path.write_text(cnf.to_dimacs())
        status, true_vars = run_cadical(cnf_path, drat_path)
        if status == "UNSAT":
            return {"status": "UNSAT", "proof_drat": drat_path.read_text(), "witness": None}
        assert true_vars is not None
        e = np.zeros(maps.N, dtype=GF2_DTYPE)
        for i in range(maps.N):
            if e_vars[i] in true_vars:
                e[i] = 1
        return {"status": "SAT", "proof_drat": None, "witness": e}
    finally:
        shutil.rmtree(base, ignore_errors=True)


def verify_bad_fault_proof(
    maps: LinearFaultMaps, benign: BenignSubspace, d: int, proof_drat: str
) -> DratResult:
    """CHECKER side (trusted): re-emit the CNF from the checker's OWN Delta/R_B
    (canonical ordering) and re-check the supplied DRAT with drat-trim.

    The generator's CNF is NEVER trusted: only the proof text is consumed, and it
    is checked against the formula the checker reconstructs. A proof for a
    different formula (e.g. a different claimed distance, hence a different Sinz
    counter) will not verify.
    """
    _require_tools()
    start = time.time()
    cnf, _ = encode_bad_fault(maps.Delta, benign.R_B, d, maps.N)
    base = Path(tempfile.mkdtemp(prefix="dratchk_"))
    try:
        cnf_path = base / "f.cnf"
        drat_path = base / "f.drat"
        cnf_path.write_text(cnf.to_dimacs())
        drat_path.write_text(proof_drat)
        verified = verify_drat(cnf_path, drat_path)
        return DratResult(
            d=d,
            status="UNSAT_DRAT_VERIFIED" if verified else "DRAT_NOT_VERIFIED",
            verified=verified,
            n_vars=cnf.nvars,
            n_clauses=len(cnf.clauses),
            elapsed_sec=time.time() - start,
        )
    finally:
        shutil.rmtree(base, ignore_errors=True)


def bad_fault_drat(
    maps: LinearFaultMaps,
    benign: BenignSubspace,
    d: int,
    proof_drat: Optional[str] = None,
) -> DratResult:
    """Engine entry point. With a supplied pi_d, re-check it (proof-carrying); with
    none, self-solve. Degrades to status UNAVAILABLE if the toolchain is absent."""
    if not tools_available():
        return DratResult(d=d, status="UNAVAILABLE", verified=False,
                          details={"reason": "cadical/drat-trim not on PATH"})
    if proof_drat is not None:
        return verify_bad_fault_proof(maps, benign, d, proof_drat)
    return prove_distance_from_maps(maps, benign, d)


# =============================================================================
# Cross-check against the brute-force engine (acceptance harness)
# =============================================================================


def cross_check(name: str, maps: LinearFaultMaps, benign: BenignSubspace, d_values: list[int]) -> bool:
    """Assert the DRAT encoder agrees with the brute-force bad-fault search.

    For each d: brute UNSAT_BY_EXHAUSTION  <=>  DRAT UNSAT_VERIFIED, and brute
    FOUND  <=>  DRAT SAT (both witnesses are independently valid bad faults).
    Returns True on full agreement; prints a per-d PASS line.
    """
    all_ok = True
    for d in d_values:
        brute = DistanceEngine.bad_fault_for_claimed_distance(maps, benign, d)
        drat = prove_distance_from_maps(maps, benign, d)
        if brute.status == "UNSAT_BY_EXHAUSTION":
            ok = drat.status == "UNSAT_VERIFIED"
            verdict = "UNSAT (drat-trim VERIFIED)"
        elif brute.status == "FOUND":
            ok = drat.status == "SAT" and drat.witness is not None
            verdict = f"SAT (witness weight {drat.weight}, brute min {brute.distance})"
        else:
            ok = False
            verdict = f"UNEXPECTED brute status {brute.status}"
        all_ok = all_ok and ok
        flag = "PASS" if ok else "FAIL"
        print(f"  [{flag}] {name} d={d}: brute={brute.status:18s} drat={drat.status:16s} -> {verdict}")
    return all_ok


def _demo_maps() -> list[tuple[str, LinearFaultMaps, BenignSubspace, list[int]]]:
    """Collect (name, maps, benign, d_values) tuples for Bacon-Shor, the Theta
    toy (full + Theta-blind), and the four pipeline demos."""
    from proof_carrying_floquet_full_pipeline import (
        make_five_qubit_static_example,
        make_repetition_detector_example,
        make_benign_quotient_comparison_example,
    )

    cases: list[tuple[str, LinearFaultMaps, BenignSubspace, list[int]]] = []

    # Real spacetime target: Bacon-Shor (true distance 3).
    from bacon_shor_floquet import build_bacon_shor

    bs = build_bacon_shor(periods=2)
    bs_maps = LinearFaultMaps(Delta=bs.maps.Delta, Lambda=bs.maps.Lambda_total)
    cases.append(("bacon_shor", bs_maps, BenignSubspace(bs.maps.B_max), [1, 2, 3, 4]))

    # Theta toy: full (sound) and Theta-blind (over-certifying) checkers.
    from theta_toy_floquet import build_theta_toy, blind_maps

    tt = build_theta_toy(periods=1)
    tt_full = LinearFaultMaps(Delta=tt.maps.Delta, Lambda=tt.maps.Lambda_total)
    cases.append(("theta_toy_full", tt_full, BenignSubspace(tt.maps.B_max), [1, 2, 3]))
    Lambda_pauli, B_pauli = blind_maps(tt.maps)
    tt_blind = LinearFaultMaps(Delta=tt.maps.Delta, Lambda=Lambda_pauli)
    cases.append(("theta_toy_blind", tt_blind, BenignSubspace(B_pauli), [1, 2, 3]))

    # Pipeline demos.
    cert5, _ = make_five_qubit_static_example()
    # [[5,1,3]]: bad-fault formula is UNSAT for d in {1,2,3} (no undetectable
    # non-benign Pauli of weight < 3) and SAT at d=4 (a weight-3 logical), so the
    # cross-check exercises both branches and confirms the static distance is 3.
    cases.append(("five_qubit_static", cert5.maps, cert5.benign, [1, 2, 3, 4]))
    certrep, _ = make_repetition_detector_example(claimed_distance=3)
    cases.append(("repetition_detector", certrep.maps, certrep.benign, [1, 2, 3, 4]))
    mapsb, benignb, _ = make_benign_quotient_comparison_example(claimed_distance=3)
    cases.append(("benign_quotient_comparison", mapsb, benignb, [1, 2, 3, 4]))

    return cases


def main() -> int:
    _require_tools()
    print("=" * 72)
    print("DRAT bad-fault encoder: cross-check vs brute force + drat-trim VERIFIED")
    print("=" * 72)
    all_ok = True
    for name, maps, benign, d_values in _demo_maps():
        ok = cross_check(name, maps, benign, d_values)
        all_ok = all_ok and ok

    # Explicit acceptance: Bacon-Shor d=4 SAT model decodes to a real bad fault.
    from bacon_shor_floquet import build_bacon_shor

    bs = build_bacon_shor(periods=2)
    bs_maps = LinearFaultMaps(Delta=bs.maps.Delta, Lambda=bs.maps.Lambda_total)
    sat = prove_distance_from_maps(bs_maps, BenignSubspace(bs.maps.B_max), 4)
    decode_ok = (
        sat.status == "SAT"
        and sat.witness is not None
        and not ((bs.maps.Delta @ sat.witness) % 2).any()
        and ((BenignSubspace(bs.maps.B_max).R_B @ sat.witness) % 2).any()
        and sat.weight is not None
        and sat.weight <= 3
    )
    print(f"\n  [{'PASS' if decode_ok else 'FAIL'}] bacon_shor d=4 SAT model decodes to a "
          f"real bad fault (weight {sat.weight}, exact GF(2) re-check)")
    all_ok = all_ok and decode_ok

    print("=" * 72)
    if all_ok:
        print("ALL DRAT CROSS-CHECKS PASSED")
        return 0
    print("DRAT CROSS-CHECKS FAILED")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
