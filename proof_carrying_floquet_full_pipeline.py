#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
proof_carrying_floquet_full_pipeline.py

A systems-architect scaffold for proof-carrying certification and synthesis of
finite Floquet quantum error-correcting protocols.

===============================================================================
WHAT THIS FILE IS
===============================================================================

This script is an end-to-end research-code skeleton. It is intentionally verbose
and heavily documented. It is designed to help a researcher, engineer, or AI agent
implement the full pipeline proposed in the manuscript direction:

    "Proof-Carrying Synthesis of Fault-Tolerant Floquet Quantum
     Error-Correcting Protocols"

The core mathematical replacement is:

    static stabilizer quotient        S^perp / S
    Floquet spacetime quotient        ker(Delta) / B

where:
    Delta : fault patterns -> detector events
    B     : certified benign spacetime-fault subspace

The central certificate condition is:

    ker(Delta) ∩ W_{<d} ⊆ B

equivalently:

    there is no e such that |e| < d, Delta e = 0, and e not in B.

This file includes:

  1. Exact GF(2) linear algebra.
  2. Binary symplectic Pauli operators.
  3. Stabilizer subspaces and measurement-layer updates.
  4. Logical-frame validation and transport witness checking.
  5. Fault models, detector maps, logical maps, benign subspaces.
  6. Distance engines:
       - brute force exact search for small models,
       - optional z3-solver backend if installed,
       - interface placeholder for python-sat / DRAT / LRAT proof artifacts.
  7. Certificate dataclasses and a verifier.
  8. Worked examples:
       - static [[5,1,3]] stabilizer code reduction,
       - a noncommuting rank-preserving 3-qubit Floquet toy protocol,
       - a repetition-code detector-distance sanity check,
       - a benign-quotient comparison showing naive kernel distance differs from
         quotient distance.
  9. CLI entry points for demos and JSON/CSV result output.
 10. Implementation notes and extension points for Stim, PyMatching, SAT solvers,
     formal proof assistants, and full circuit-level detector construction.

===============================================================================
RELATION TO LITERATURE
===============================================================================

This file does not claim that the theory is already published. It implements the
proposed framework in a way that is explicitly designed to connect existing
literature streams:

  * Stabilizer codes and binary symplectic representation:
      - D. Gottesman, "Stabilizer Codes and Quantum Error Correction",
        arXiv:quant-ph/9705052.
      - Calderbank, Rains, Shor, Sloane, "Quantum Error Correction and
        Orthogonal Geometry", arXiv:quant-ph/9605005.

  * Dynamical/Floquet codes:
      - M. B. Hastings and J. Haah, "Dynamically Generated Logical Qubits",
        Quantum 5, 564 (2021), arXiv:2107.02194.
      - K. Blackwell and J. Haah, "The code distance of Floquet codes",
        arXiv:2510.05549.
        This is the key reference for benign spacetime errors and the distance
        of Floquet codes as the minimum weight of undetectable non-benign
        spacetime Pauli errors.

  * Detector error models and circuit-level fault tolerance:
      - P. J. H. S. Derks et al., "Designing fault-tolerant circuits using
        detector error models", arXiv:2407.13826.
      - C. Gidney, "Stim: a fast stabilizer circuit simulator",
        Quantum 5, 497 (2021), arXiv:2103.02202.

  * Decoding / matching infrastructure:
      - O. Higgott and C. Gidney, "Sparse Blossom: correcting a million errors
        per core second with minimum-weight matching", arXiv:2303.15933.
      - PyMatching documentation.

  * Automated QEC circuit/schedule design:
      - AlphaSyndrome, arXiv:2601.12509.
      - PropHunt, arXiv:2601.17580.
      - Auto-Stabilizer-Check, arXiv:2603.21499.

  * Formal / proof-carrying QEC:
      - VOQC, arXiv:1912.02250.
      - Veri-QEC, arXiv:2504.07732.
      - Lean-QEC, arXiv:2605.16523.

===============================================================================
TRUST MODEL
===============================================================================

The intended trust boundary is:

    untrusted schedule/certificate generator + trusted certificate checker

The generator may use heuristics, SAT/SMT, machine learning, Stim, PyMatching,
or manual construction. The checker should verify exact algebraic obligations:
stabilizer updates, logical-frame transport, benign-subspace soundness, and
UNSAT of low-weight bad-fault formulas.

This file includes a standalone exact checker for small examples. For larger
experiments, plug in:
    - z3-solver or python-sat for the bad-fault formula,
    - DRAT/LRAT/PB proof checking for UNSAT artifacts,
    - Stim for detector-error-model candidate generation,
    - PyMatching/sparse blossom for decoding experiments,
    - Lean/Coq for formalized proof checking.

===============================================================================
LIMITATIONS
===============================================================================

This scaffold certifies finite Pauli fault models. It does not automatically
prove a threshold theorem, handle arbitrary CPTP noise, solve universal synthesis
efficiently, or prove asymptotic code-family distance. Those require additional
mathematics and experiments.

Use this script as the systems blueprint for the paper artifact.

===============================================================================
"""

from __future__ import annotations

import argparse
import dataclasses
from dataclasses import dataclass, field
import itertools
import json
import math
import os
from pathlib import Path
import sys
import time
from typing import Any, Callable, Iterable, Iterator, Optional, Sequence

try:
    import numpy as np
except Exception as exc:  # pragma: no cover
    raise RuntimeError(
        "This script requires numpy. Install with: pip install numpy"
    ) from exc


GF2_DTYPE = np.uint8


# =============================================================================
# Section 1. Optional dependencies and environment report
# =============================================================================


def optional_import(module_name: str) -> tuple[bool, Any]:
    """Try importing an optional module.

    Returns:
        (available, module_or_none)
    """
    try:
        module = __import__(module_name)
        return True, module
    except Exception:
        return False, None


def environment_report() -> dict[str, Any]:
    """Return a JSON-serializable environment report."""
    avail = {}
    for name in ["z3", "stim", "pymatching", "pysat"]:
        ok, mod = optional_import(name)
        version = None
        if ok:
            version = getattr(mod, "__version__", None)
        avail[name] = {"available": ok, "version": version}
    return {
        "python": sys.version,
        "numpy": np.__version__,
        "optional_dependencies": avail,
    }


# =============================================================================
# Section 2. GF(2) linear algebra
# =============================================================================


class GF2:
    """Exact GF(2) matrix utilities.

    All matrices are represented as numpy arrays with dtype uint8 and entries
    reduced modulo 2. Row vectors are used throughout.

    This is the trusted arithmetic core. For formal verification, every method
    in this class is a candidate for reimplementation in Lean/Coq or a small
    independently audited checker.
    """

    @staticmethod
    def arr(A: Any, width: Optional[int] = None) -> np.ndarray:
        """Convert input into a GF(2) matrix.

        If A is empty and width is provided, returns shape (0,width).
        """
        if A is None:
            if width is None:
                return np.zeros((0, 0), dtype=GF2_DTYPE)
            return np.zeros((0, width), dtype=GF2_DTYPE)
        A = np.array(A, dtype=GF2_DTYPE) % 2
        if A.size == 0:
            if width is not None:
                return np.zeros((0, width), dtype=GF2_DTYPE)
            if A.ndim == 1:
                return np.zeros((0, 0), dtype=GF2_DTYPE)
            return A.reshape(0, A.shape[-1] if A.ndim > 1 else 0)
        if A.ndim == 1:
            A = A.reshape(1, -1)
        return A

    @staticmethod
    def zeros(rows: int, cols: int) -> np.ndarray:
        return np.zeros((rows, cols), dtype=GF2_DTYPE)

    @staticmethod
    def eye(n: int) -> np.ndarray:
        return np.eye(n, dtype=GF2_DTYPE)

    @staticmethod
    def add(A: np.ndarray, B: np.ndarray) -> np.ndarray:
        return (GF2.arr(A) ^ GF2.arr(B)).astype(GF2_DTYPE)

    @staticmethod
    def matmul(A: np.ndarray, B: np.ndarray) -> np.ndarray:
        return (GF2.arr(A) @ GF2.arr(B) % 2).astype(GF2_DTYPE)

    @staticmethod
    def rref(A: np.ndarray) -> tuple[np.ndarray, list[int]]:
        """Reduced row echelon form over GF(2).

        Returns:
            (R, pivots) where R is row-reduced and pivots is the list of pivot
            columns.
        """
        A = GF2.arr(A).copy()
        if A.size == 0:
            return A, []
        m, n = A.shape
        pivots: list[int] = []
        r = 0
        for c in range(n):
            pivot = None
            for i in range(r, m):
                if A[i, c]:
                    pivot = i
                    break
            if pivot is None:
                continue
            if pivot != r:
                A[[r, pivot]] = A[[pivot, r]]
            for i in range(m):
                if i != r and A[i, c]:
                    A[i] ^= A[r]
            pivots.append(c)
            r += 1
            if r == m:
                break
        return A, pivots

    @staticmethod
    def rank(A: np.ndarray) -> int:
        A = GF2.arr(A)
        if A.size == 0:
            return 0
        return len(GF2.rref(A)[1])

    @staticmethod
    def rowspace_basis(A: np.ndarray, width: Optional[int] = None) -> np.ndarray:
        A = GF2.arr(A, width=width)
        if A.size == 0:
            if width is None:
                width = A.shape[1] if A.ndim == 2 else 0
            return np.zeros((0, width), dtype=GF2_DTYPE)
        R, _ = GF2.rref(A)
        rows = [row for row in R if row.any()]
        if not rows:
            return np.zeros((0, A.shape[1]), dtype=GF2_DTYPE)
        return np.vstack(rows).astype(GF2_DTYPE)

    @staticmethod
    def same_rowspace(A: np.ndarray, B: np.ndarray) -> bool:
        A = GF2.rowspace_basis(A)
        B = GF2.rowspace_basis(B)
        if A.shape[1] != B.shape[1]:
            return False
        return (
            GF2.rank(A) == GF2.rank(B)
            and GF2.rank(np.vstack([A, B])) == GF2.rank(A)
        )

    @staticmethod
    def in_rowspace(v: np.ndarray, A: np.ndarray) -> bool:
        v = GF2.arr(v)
        if v.shape[0] != 1:
            raise ValueError("v must be one row vector")
        A = GF2.rowspace_basis(A, width=v.shape[1])
        return GF2.rank(np.vstack([A, v])) == GF2.rank(A)

    @staticmethod
    def nullspace(A: np.ndarray) -> np.ndarray:
        """Return row basis for x satisfying A x^T = 0.

        Args:
            A: m x n matrix.

        Returns:
            B: r x n matrix whose row span is ker(A).
        """
        A = GF2.arr(A)
        if A.size == 0:
            # No constraints on width n, if n known from A.
            n = A.shape[1] if A.ndim == 2 else 0
            return GF2.eye(n)
        m, n = A.shape
        R, pivots_list = GF2.rref(A)
        pivots = set(pivots_list)
        free_cols = [j for j in range(n) if j not in pivots]

        pivot_to_row: dict[int, int] = {}
        rr = 0
        for c in range(n):
            if c in pivots:
                pivot_to_row[c] = rr
                rr += 1

        basis = []
        for free in free_cols:
            x = np.zeros(n, dtype=GF2_DTYPE)
            x[free] = 1
            for pc, row_idx in pivot_to_row.items():
                s = 0
                for j in free_cols:
                    if R[row_idx, j] and x[j]:
                        s ^= 1
                x[pc] = s
            basis.append(x)

        if not basis:
            return np.zeros((0, n), dtype=GF2_DTYPE)
        return np.vstack(basis).astype(GF2_DTYPE)

    @staticmethod
    def left_nullspace(A: np.ndarray) -> np.ndarray:
        """Return row basis for row vectors x satisfying x A = 0."""
        A = GF2.arr(A)
        return GF2.nullspace(A.T)

    @staticmethod
    def orthogonal_complement_standard(A: np.ndarray, width: Optional[int] = None) -> np.ndarray:
        """Standard dot-product orthogonal complement of row(A)."""
        A = GF2.arr(A, width=width)
        return GF2.nullspace(A)

    @staticmethod
    def parity_check_for_rowspace(B: np.ndarray, width: Optional[int] = None) -> np.ndarray:
        """Return R such that ker(R) = row(B).

        Uses standard dot product. If B is b x N, R is (N-rank(B)) x N.
        """
        B = GF2.rowspace_basis(B, width=width)
        if B.shape[1] == 0:
            return np.zeros((0, 0), dtype=GF2_DTYPE)
        # R rows span the standard orthogonal complement of row(B).
        R = GF2.nullspace(B)
        return GF2.rowspace_basis(R, width=B.shape[1])

    @staticmethod
    def solve_membership_coeffs(v: np.ndarray, B: np.ndarray) -> Optional[np.ndarray]:
        """Find c such that c B = v, or return None.

        Brute-force fallback for small row count. Useful for demo/debug.
        Large implementations should use linear solves over GF(2).
        """
        v = GF2.arr(v)
        if v.shape[0] != 1:
            raise ValueError("v must have shape (1,n)")
        B = GF2.rowspace_basis(B, width=v.shape[1])
        r = B.shape[0]
        for bits in itertools.product([0, 1], repeat=r):
            c = np.array(bits, dtype=GF2_DTYPE).reshape(1, r)
            if np.array_equal(GF2.matmul(c, B), v):
                return c
        return None

    @staticmethod
    def enumerate_vectors(n: int, max_weight: Optional[int] = None, nonzero: bool = False) -> Iterator[np.ndarray]:
        """Enumerate GF(2)^n vectors, optionally weight bounded."""
        if max_weight is None:
            for bits in itertools.product([0, 1], repeat=n):
                if nonzero and not any(bits):
                    continue
                yield np.array(bits, dtype=GF2_DTYPE)
        else:
            start = 1 if nonzero else 0
            for w in range(start, max_weight + 1):
                for comb in itertools.combinations(range(n), w):
                    v = np.zeros(n, dtype=GF2_DTYPE)
                    v[list(comb)] = 1
                    yield v

    @staticmethod
    def hamming_weight(v: np.ndarray) -> int:
        return int(np.array(v, dtype=GF2_DTYPE).sum())

    @staticmethod
    def to_bitstring(v: np.ndarray) -> str:
        return "".join(str(int(x)) for x in np.array(v, dtype=GF2_DTYPE).flatten())

    @staticmethod
    def matrix_to_jsonable(A: np.ndarray) -> list[list[int]]:
        A = GF2.arr(A)
        return [[int(x) for x in row] for row in A.tolist()]


# =============================================================================
# Section 3. Pauli and symplectic structures
# =============================================================================


@dataclass(frozen=True)
class SymplecticSpace:
    """Binary symplectic vector space V_n = F_2^{2n}."""

    n: int

    @property
    def width(self) -> int:
        return 2 * self.n

    @property
    def J(self) -> np.ndarray:
        I = np.eye(self.n, dtype=GF2_DTYPE)
        Z = np.zeros((self.n, self.n), dtype=GF2_DTYPE)
        return np.block([[Z, I], [I, Z]]).astype(GF2_DTYPE)

    def lambda_pair(self, p: np.ndarray, q: np.ndarray) -> int:
        p = GF2.arr(p, width=self.width)
        q = GF2.arr(q, width=self.width)
        if p.shape[0] != 1 or q.shape[0] != 1:
            raise ValueError("lambda_pair expects single row vectors")
        return int((p @ self.J @ q.T)[0, 0] % 2)

    def symp_product_matrix(self, A: np.ndarray, B: np.ndarray) -> np.ndarray:
        A = GF2.arr(A, width=self.width)
        B = GF2.arr(B, width=self.width)
        return (A @ self.J @ B.T % 2).astype(GF2_DTYPE)

    def is_isotropic(self, A: np.ndarray) -> bool:
        A = GF2.rowspace_basis(A, width=self.width)
        return np.all(self.symp_product_matrix(A, A) == 0)

    def symplectic_orthogonal(self, A: np.ndarray) -> np.ndarray:
        A = GF2.rowspace_basis(A, width=self.width)
        # v in A^perp iff v J A^T = 0, i.e. (A J^T) v^T = 0; J=J^T.
        constraints = (A @ self.J) % 2
        return GF2.nullspace(constraints)

    def pauli(self, x: Sequence[int] = (), z: Sequence[int] = ()) -> np.ndarray:
        """Construct row vector from 1-indexed X and Z supports."""
        v = np.zeros(self.width, dtype=GF2_DTYPE)
        for i in x:
            if i < 1 or i > self.n:
                raise ValueError(f"X index {i} out of range 1..{self.n}")
            v[i - 1] ^= 1
        for i in z:
            if i < 1 or i > self.n:
                raise ValueError(f"Z index {i} out of range 1..{self.n}")
            v[self.n + i - 1] ^= 1
        return v.reshape(1, self.width)

    def parse_pauli_string(self, s: str) -> np.ndarray:
        """Parse strings like 'XZZXI', 'IYZX' into binary Pauli row."""
        if len(s) != self.n:
            raise ValueError(f"Pauli string length {len(s)} != n={self.n}")
        xs: list[int] = []
        zs: list[int] = []
        for idx, ch in enumerate(s.upper(), start=1):
            if ch == "I":
                continue
            if ch == "X":
                xs.append(idx)
            elif ch == "Z":
                zs.append(idx)
            elif ch == "Y":
                xs.append(idx)
                zs.append(idx)
            else:
                raise ValueError(f"Invalid Pauli char {ch!r}")
        return self.pauli(xs, zs)

    def pauli_weight(self, v: np.ndarray) -> int:
        v = GF2.arr(v, width=self.width)
        if v.shape[0] != 1:
            raise ValueError("pauli_weight expects one row")
        flat = v.flatten()
        return sum(1 for i in range(self.n) if flat[i] or flat[self.n + i])

    def vector_to_pauli_string(self, v: np.ndarray) -> str:
        v = GF2.arr(v, width=self.width)
        if v.shape[0] != 1:
            raise ValueError("vector_to_pauli_string expects one row")
        flat = v.flatten()
        chars = []
        for i in range(self.n):
            x = int(flat[i])
            z = int(flat[self.n + i])
            if x == 0 and z == 0:
                chars.append("I")
            elif x == 1 and z == 0:
                chars.append("X")
            elif x == 0 and z == 1:
                chars.append("Z")
            else:
                chars.append("Y")
        return "".join(chars)


# =============================================================================
# Section 4. Stabilizer subspaces, measurement updates, logical frames
# =============================================================================


@dataclass
class StabilizerSubspace:
    """An isotropic stabilizer subspace represented by a row-basis matrix."""

    space: SymplecticSpace
    generators: np.ndarray
    name: str = "S"

    def __post_init__(self) -> None:
        self.generators = GF2.rowspace_basis(self.generators, width=self.space.width)

    @property
    def rank(self) -> int:
        return GF2.rank(self.generators)

    def is_isotropic(self) -> bool:
        return self.space.is_isotropic(self.generators)

    def orthogonal(self) -> np.ndarray:
        return self.space.symplectic_orthogonal(self.generators)

    def contains(self, v: np.ndarray) -> bool:
        return GF2.in_rowspace(GF2.arr(v, width=self.space.width), self.generators)

    def same_as(self, other: "StabilizerSubspace") -> bool:
        return self.space.n == other.space.n and GF2.same_rowspace(self.generators, other.generators)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "rank": self.rank,
            "generators": GF2.matrix_to_jsonable(self.generators),
            "paulis": [self.space.vector_to_pauli_string(row.reshape(1, -1)) for row in self.generators],
        }


@dataclass
class MeasurementLayer:
    """A commuting Pauli measurement layer represented by an isotropic subspace."""

    space: SymplecticSpace
    measurements: np.ndarray
    name: str = "M"
    time_index: int = 0

    def __post_init__(self) -> None:
        self.measurements = GF2.rowspace_basis(self.measurements, width=self.space.width)

    @property
    def rank(self) -> int:
        return GF2.rank(self.measurements)

    def is_isotropic(self) -> bool:
        return self.space.is_isotropic(self.measurements)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "time_index": self.time_index,
            "rank": self.rank,
            "measurements": GF2.matrix_to_jsonable(self.measurements),
            "paulis": [self.space.vector_to_pauli_string(row.reshape(1, -1)) for row in self.measurements],
        }


@dataclass
class LogicalFrame:
    """Logical Pauli frame L_t.

    The row order is pairwise:
        X_1, Z_1, X_2, Z_2, ..., X_k, Z_k.

    Therefore J_k is block diagonal with 2x2 blocks [[0,1],[1,0]].
    """

    space: SymplecticSpace
    frame: np.ndarray
    k: int
    name: str = "L"

    def __post_init__(self) -> None:
        self.frame = GF2.rowspace_basis(self.frame, width=self.space.width)
        if self.frame.shape[0] != 2 * self.k:
            raise ValueError(
                f"LogicalFrame needs {2*self.k} independent rows; got {self.frame.shape[0]}"
            )

    @property
    def Jk(self) -> np.ndarray:
        J = np.zeros((2 * self.k, 2 * self.k), dtype=GF2_DTYPE)
        for i in range(self.k):
            J[2 * i, 2 * i + 1] = 1
            J[2 * i + 1, 2 * i] = 1
        return J

    def symplectic_matrix(self) -> np.ndarray:
        return self.space.symp_product_matrix(self.frame, self.frame)

    def is_valid_for(self, S: StabilizerSubspace) -> bool:
        cond_comm = np.all(self.space.symp_product_matrix(self.frame, S.generators) == 0)
        cond_ind = GF2.rank(np.vstack([S.generators, self.frame])) == S.rank + 2 * self.k
        cond_symp = np.array_equal(self.symplectic_matrix(), self.Jk)
        return bool(cond_comm and cond_ind and cond_symp)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "k": self.k,
            "frame": GF2.matrix_to_jsonable(self.frame),
            "paulis": [self.space.vector_to_pauli_string(row.reshape(1, -1)) for row in self.frame],
        }


def intersection_with_symplectic_orthogonal(S: np.ndarray, M: np.ndarray, space: SymplecticSpace) -> np.ndarray:
    """Compute row(S) ∩ row(M)^perp."""
    S = GF2.rowspace_basis(S, width=space.width)
    M = GF2.rowspace_basis(M, width=space.width)
    if S.shape[0] == 0 or M.shape[0] == 0:
        return S.copy()
    # a S in M^perp iff a S J M^T = 0.
    constraints_for_a = (S @ space.J @ M.T) % 2
    coeffs = GF2.left_nullspace(constraints_for_a)
    return GF2.rowspace_basis((coeffs @ S) % 2, width=space.width)


def update_stabilizer(S: StabilizerSubspace, M: MeasurementLayer, name: str = "S_next") -> StabilizerSubspace:
    """Apply S^+ = (S ∩ M^perp) + M."""
    inter = intersection_with_symplectic_orthogonal(S.generators, M.measurements, S.space)
    next_generators = GF2.rowspace_basis(
        np.vstack([inter, M.measurements]),
        width=S.space.width,
    )
    return StabilizerSubspace(S.space, next_generators, name=name)


@dataclass
class TransportWitness:
    """Witness for logical-frame transport through one measurement layer.

    It certifies:
        (L_t + C_t S_t) commutes with M_t
        L_{t+1} = L_t + C_t S_t + Q_t S_{t+1}
    """

    C: np.ndarray
    Q: np.ndarray
    time_index: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "time_index": self.time_index,
            "C": GF2.matrix_to_jsonable(self.C),
            "Q": GF2.matrix_to_jsonable(self.Q),
        }


def find_transport_witness_bruteforce(
    S: StabilizerSubspace,
    M: MeasurementLayer,
    S_next: StabilizerSubspace,
    L: LogicalFrame,
    L_next: LogicalFrame,
) -> Optional[TransportWitness]:
    """Find a transport witness by brute force.

    This is intended only for small examples. A production system should solve the
    witness equations by Gaussian elimination.
    """
    space = S.space
    C_rows = []
    Q_rows = []
    for i in range(2 * L.k):
        found = None
        ell = L.frame[i]
        ell_next = L_next.frame[i]
        for c_bits in itertools.product([0, 1], repeat=S.rank):
            c = np.array(c_bits, dtype=GF2_DTYPE).reshape(1, S.rank)
            rep = (ell.reshape(1, -1) ^ GF2.matmul(c, S.generators))
            if not np.all(space.symp_product_matrix(rep, M.measurements) == 0):
                continue
            diff = ell_next.reshape(1, -1) ^ rep
            for q_bits in itertools.product([0, 1], repeat=S_next.rank):
                q = np.array(q_bits, dtype=GF2_DTYPE).reshape(1, S_next.rank)
                if np.array_equal(GF2.matmul(q, S_next.generators), diff):
                    found = (c.flatten(), q.flatten())
                    break
            if found is not None:
                break
        if found is None:
            return None
        C_rows.append(found[0])
        Q_rows.append(found[1])
    return TransportWitness(
        C=np.vstack(C_rows).astype(GF2_DTYPE),
        Q=np.vstack(Q_rows).astype(GF2_DTYPE),
        time_index=M.time_index,
    )


@dataclass
class FloquetProtocol:
    """A period-T Pauli measurement protocol with claimed stabilizers/frames."""

    space: SymplecticSpace
    S0: StabilizerSubspace
    layers: list[MeasurementLayer]
    stabilizers: list[StabilizerSubspace] = field(default_factory=list)
    logical_frames: list[LogicalFrame] = field(default_factory=list)
    transport_witnesses: list[TransportWitness] = field(default_factory=list)
    name: str = "protocol"

    def compute_stabilizers(self) -> list[StabilizerSubspace]:
        stabs = [self.S0]
        current = self.S0
        for t, layer in enumerate(self.layers):
            current = update_stabilizer(current, layer, name=f"S{t+1}")
            stabs.append(current)
        self.stabilizers = stabs
        return stabs

    @property
    def T(self) -> int:
        return len(self.layers)

    @property
    def n(self) -> int:
        return self.space.n

    def is_closed_periodic(self) -> bool:
        if not self.stabilizers:
            self.compute_stabilizers()
        return self.stabilizers[-1].same_as(self.stabilizers[0])

    def rank_profile(self) -> list[int]:
        if not self.stabilizers:
            self.compute_stabilizers()
        return [S.rank for S in self.stabilizers]

    def to_dict(self) -> dict[str, Any]:
        if not self.stabilizers:
            self.compute_stabilizers()
        return {
            "name": self.name,
            "n": self.n,
            "T": self.T,
            "S0": self.S0.to_dict(),
            "layers": [M.to_dict() for M in self.layers],
            "stabilizers": [S.to_dict() for S in self.stabilizers],
            "closed_periodic": self.is_closed_periodic(),
            "rank_profile": self.rank_profile(),
            "logical_frames": [L.to_dict() for L in self.logical_frames],
            "transport_witnesses": [W.to_dict() for W in self.transport_witnesses],
        }


# =============================================================================
# Section 5. Fault models, detector maps, logical maps, benign subspaces
# =============================================================================


@dataclass(frozen=True)
class ElementaryFault:
    """Elementary spacetime fault mechanism.

    This is intentionally abstract. In a full circuit-level implementation, one
    can extend this with:
      - circuit location,
      - Pauli before/after a gate,
      - measurement flip event,
      - probability,
      - physical qubits,
      - time index,
      - Stim target or DEM instruction link.
    """

    label: str
    time_index: int = 0
    pauli: Optional[np.ndarray] = None
    measurement_flip_index: Optional[int] = None
    weight: float = 1.0

    def to_dict(self, space: Optional[SymplecticSpace] = None) -> dict[str, Any]:
        d = dataclasses.asdict(self)
        if self.pauli is not None:
            d["pauli_bits"] = GF2.matrix_to_jsonable(GF2.arr(self.pauli))
            if space is not None:
                d["pauli_string"] = space.vector_to_pauli_string(GF2.arr(self.pauli))
        d.pop("pauli", None)
        return d


@dataclass
class FaultModel:
    faults: list[ElementaryFault]

    @property
    def N(self) -> int:
        return len(self.faults)

    def weights(self) -> np.ndarray:
        return np.array([f.weight for f in self.faults], dtype=float)

    def to_dict(self, space: Optional[SymplecticSpace] = None) -> dict[str, Any]:
        return {
            "N": self.N,
            "faults": [f.to_dict(space=space) for f in self.faults],
        }


@dataclass
class LinearFaultMaps:
    """Detector and logical maps for a finite fault model."""

    Delta: np.ndarray  # m_det x N
    Lambda: np.ndarray  # 2k x N
    detector_labels: list[str] = field(default_factory=list)
    logical_labels: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.Delta = GF2.arr(self.Delta)
        self.Lambda = GF2.arr(self.Lambda)
        if self.Delta.shape[1] != self.Lambda.shape[1]:
            raise ValueError("Delta and Lambda must have same number of columns N")

    @property
    def N(self) -> int:
        return self.Delta.shape[1]

    @property
    def m_det(self) -> int:
        return self.Delta.shape[0]

    @property
    def logical_dim(self) -> int:
        return self.Lambda.shape[0]

    def detector_syndrome(self, e: np.ndarray) -> np.ndarray:
        e = GF2.arr(e)
        if e.shape[0] == 1:
            e_col = e.T
        else:
            e_col = e.reshape(-1, 1)
        return (self.Delta @ e_col % 2).flatten()

    def logical_effect(self, e: np.ndarray) -> np.ndarray:
        e = GF2.arr(e)
        if e.shape[0] == 1:
            e_col = e.T
        else:
            e_col = e.reshape(-1, 1)
        return (self.Lambda @ e_col % 2).flatten()

    def to_dict(self) -> dict[str, Any]:
        return {
            "Delta": GF2.matrix_to_jsonable(self.Delta),
            "Lambda": GF2.matrix_to_jsonable(self.Lambda),
            "detector_labels": self.detector_labels,
            "logical_labels": self.logical_labels,
        }


@dataclass
class BenignSubspace:
    """Certified benign spacetime-fault subspace B."""

    B: np.ndarray  # rows generate benign subspace
    R_B: Optional[np.ndarray] = None  # parity-check matrix for B

    def __post_init__(self) -> None:
        self.B = GF2.rowspace_basis(self.B)
        if self.R_B is None:
            self.R_B = GF2.parity_check_for_rowspace(self.B, width=self.B.shape[1])
        else:
            self.R_B = GF2.rowspace_basis(self.R_B, width=self.B.shape[1])

    @property
    def N(self) -> int:
        return self.B.shape[1] if self.B.ndim == 2 else 0

    @property
    def rank(self) -> int:
        return GF2.rank(self.B)

    def contains(self, e: np.ndarray) -> bool:
        e = GF2.arr(e, width=self.N)
        if e.shape[0] != 1:
            e = e.reshape(1, -1)
        return np.all((self.R_B @ e.T) % 2 == 0)

    def validate_parity_check(self) -> bool:
        if self.R_B is None:
            return False
        cond1 = np.all((self.B @ self.R_B.T) % 2 == 0)
        cond2 = GF2.rank(self.R_B) == self.N - GF2.rank(self.B)
        return bool(cond1 and cond2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "B": GF2.matrix_to_jsonable(self.B),
            "R_B": GF2.matrix_to_jsonable(self.R_B),
            "rank": self.rank,
            "N": self.N,
        }


# =============================================================================
# Section 6. Distance search and comparison tools
# =============================================================================


@dataclass
class DistanceResult:
    name: str
    distance: Optional[int]
    witness: Optional[np.ndarray]
    status: str
    checked_patterns: int = 0
    elapsed_sec: float = 0.0
    details: dict[str, Any] = field(default_factory=dict)

    def witness_bitstring(self) -> Optional[str]:
        if self.witness is None:
            return None
        return GF2.to_bitstring(self.witness)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "distance": self.distance,
            "witness": self.witness_bitstring(),
            "status": self.status,
            "checked_patterns": self.checked_patterns,
            "elapsed_sec": self.elapsed_sec,
            "details": self.details,
        }


class DistanceEngine:
    """Exact distance and counterexample search utilities.

    Defines several distance notions:

    1. naive_kernel_distance:
         min |e| over nonzero e with Delta e = 0.
       This ignores logical effect and benignness. It is useful as a warning:
       undetected benign faults can make this artificially small.

    2. detector_logical_distance:
         min |e| with Delta e = 0 and Lambda e != 0.
       This is the usual detector-level harmful-fault distance.

    3. benign_quotient_distance:
         min |e| with Delta e = 0 and e notin B.
       This is the proposed proof-carrying Floquet quotient distance.

    4. bad_fault_for_claimed_distance:
         find e with |e|<d, Delta e=0, e notin B.
       If no such e exists, the distance claim d is certified for brute force
       domain.
    """

    @staticmethod
    def brute_force(
        N: int,
        predicate: Callable[[np.ndarray], bool],
        max_weight: Optional[int] = None,
        nonzero: bool = True,
        name: str = "distance",
    ) -> DistanceResult:
        start = time.time()
        checked = 0
        max_w = N if max_weight is None else max_weight
        for w in range(1 if nonzero else 0, max_w + 1):
            for comb in itertools.combinations(range(N), w):
                e = np.zeros(N, dtype=GF2_DTYPE)
                e[list(comb)] = 1
                checked += 1
                if predicate(e):
                    return DistanceResult(
                        name=name,
                        distance=w,
                        witness=e,
                        status="FOUND",
                        checked_patterns=checked,
                        elapsed_sec=time.time() - start,
                    )
        return DistanceResult(
            name=name,
            distance=None,
            witness=None,
            status="NOT_FOUND",
            checked_patterns=checked,
            elapsed_sec=time.time() - start,
        )

    @staticmethod
    def naive_kernel_distance(maps: LinearFaultMaps) -> DistanceResult:
        def pred(e: np.ndarray) -> bool:
            return np.all(maps.detector_syndrome(e) == 0)

        return DistanceEngine.brute_force(maps.N, pred, name="naive_kernel_distance")

    @staticmethod
    def detector_logical_distance(maps: LinearFaultMaps) -> DistanceResult:
        def pred(e: np.ndarray) -> bool:
            return np.all(maps.detector_syndrome(e) == 0) and np.any(maps.logical_effect(e) != 0)

        return DistanceEngine.brute_force(maps.N, pred, name="detector_logical_distance")

    @staticmethod
    def benign_quotient_distance(maps: LinearFaultMaps, benign: BenignSubspace) -> DistanceResult:
        def pred(e: np.ndarray) -> bool:
            return np.all(maps.detector_syndrome(e) == 0) and not benign.contains(e.reshape(1, -1))

        return DistanceEngine.brute_force(maps.N, pred, name="benign_quotient_distance")

    @staticmethod
    def bad_fault_for_claimed_distance(
        maps: LinearFaultMaps,
        benign: BenignSubspace,
        d: int,
    ) -> DistanceResult:
        def pred(e: np.ndarray) -> bool:
            return (
                GF2.hamming_weight(e) < d
                and np.all(maps.detector_syndrome(e) == 0)
                and not benign.contains(e.reshape(1, -1))
            )

        result = DistanceEngine.brute_force(
            maps.N,
            pred,
            max_weight=d - 1,
            name=f"bad_fault_under_{d}",
        )
        if result.status == "NOT_FOUND":
            result.status = "UNSAT_BY_EXHAUSTION"
            result.distance = d
        return result

    @staticmethod
    def bad_fault_drat(
        maps: LinearFaultMaps,
        benign: BenignSubspace,
        d: int,
        proof_drat: Optional[str] = None,
    ) -> Any:
        """DRAT-checked bad-fault decision (proof-carrying backend).

        Delegates to drat_artifact: re-emits the canonical CNF for
        { Delta e = 0, e notin B, |e| < d } and either re-verifies a supplied DRAT
        refutation (proof-carrying check) or self-solves with cadical. Returns a
        drat_artifact.DratResult (has .status and .to_dict()); status is one of
        UNSAT_DRAT_VERIFIED / DRAT_NOT_VERIFIED / UNSAT_VERIFIED / SAT / UNAVAILABLE.
        Lazy import avoids a module-load cycle (drat_artifact imports this module).
        """
        from drat_artifact import bad_fault_drat as _bfd

        return _bfd(maps, benign, d, proof_drat=proof_drat)

    @staticmethod
    def compare_all(maps: LinearFaultMaps, benign: BenignSubspace, claimed_d: Optional[int] = None) -> dict[str, Any]:
        results = [
            DistanceEngine.naive_kernel_distance(maps),
            DistanceEngine.detector_logical_distance(maps),
            DistanceEngine.benign_quotient_distance(maps, benign),
        ]
        if claimed_d is not None:
            results.append(DistanceEngine.bad_fault_for_claimed_distance(maps, benign, claimed_d))
        return {r.name: r.to_dict() for r in results}

    @staticmethod
    def bad_fault_z3_optional(
        maps: LinearFaultMaps,
        benign: BenignSubspace,
        d: int,
    ) -> DistanceResult:
        """Optional z3 backend for the bad-fault formula.

        This is useful for larger examples if z3-solver is installed:
            pip install z3-solver

        It encodes:
            Sum(e_i) <= d-1
            Delta e = 0 as XOR constraints
            R_B e != 0 as OR of XOR rows

        If z3 is unavailable, this function returns status UNAVAILABLE.
        """
        ok, z3 = optional_import("z3")
        if not ok:
            return DistanceResult(
                name=f"z3_bad_fault_under_{d}",
                distance=None,
                witness=None,
                status="UNAVAILABLE",
                details={"reason": "z3-solver not installed"},
            )

        start = time.time()
        N = maps.N
        e = [z3.Bool(f"e_{i}") for i in range(N)]
        solver = z3.Solver()

        def xor_expr(indices: list[int]) -> Any:
            if not indices:
                return z3.BoolVal(False)
            expr = e[indices[0]]
            for idx in indices[1:]:
                expr = z3.Xor(expr, e[idx])
            return expr

        # Detector invisibility.
        for row in maps.Delta:
            idxs = [i for i, val in enumerate(row) if val]
            solver.add(xor_expr(idxs) == False)

        # Non-benign: OR of rows of R_B e being 1.
        rb_xors = []
        for row in benign.R_B:
            idxs = [i for i, val in enumerate(row) if val]
            rb_xors.append(xor_expr(idxs))
        if rb_xors:
            solver.add(z3.Or(*rb_xors))
        else:
            # B = full space means no non-benign vector exists.
            solver.add(z3.BoolVal(False))

        # Weight.
        solver.add(z3.Sum([z3.If(bit, 1, 0) for bit in e]) <= d - 1)

        sat_result = solver.check()
        elapsed = time.time() - start

        if sat_result == z3.sat:
            model = solver.model()
            witness = np.array([1 if bool(model.evaluate(bit, model_completion=True)) else 0 for bit in e], dtype=GF2_DTYPE)
            return DistanceResult(
                name=f"z3_bad_fault_under_{d}",
                distance=GF2.hamming_weight(witness),
                witness=witness,
                status="SAT",
                elapsed_sec=elapsed,
            )
        if sat_result == z3.unsat:
            return DistanceResult(
                name=f"z3_bad_fault_under_{d}",
                distance=d,
                witness=None,
                status="UNSAT",
                elapsed_sec=elapsed,
            )
        return DistanceResult(
            name=f"z3_bad_fault_under_{d}",
            distance=None,
            witness=None,
            status=str(sat_result),
            elapsed_sec=elapsed,
        )


# =============================================================================
# Section 7. Certificate and verifier
# =============================================================================


@dataclass
class FloquetCertificate:
    """Proof-carrying Floquet certificate.

    This is a practical code representation of the manuscript certificate.

    For a complete implementation, extend with:
      - measurement-record space R,
      - detector-definition matrix D,
      - fault-to-record map Omega,
      - terminal Pauli map Theta,
      - bounded-inference witness eta_t,
      - UNSAT proof artifact pi_d.

    This scaffold currently verifies the algebraic protocol, logical frame,
    benign-subspace soundness, and brute-force/z3 distance checks.
    """

    protocol: FloquetProtocol
    k: int
    logical_frames: list[LogicalFrame]
    transport_witnesses: list[TransportWitness]
    fault_model: Optional[FaultModel] = None
    maps: Optional[LinearFaultMaps] = None
    benign: Optional[BenignSubspace] = None
    claimed_distance: Optional[int] = None
    period_action: Optional[np.ndarray] = None
    metadata: dict[str, Any] = field(default_factory=dict)
    # Trust model: when True the checker re-derives the intrinsic spacetime maps
    # (Delta, Lambda) from protocol+frames+transport and requires equality with
    # the supplied `maps`, so generator-supplied maps are NOT taken on trust.
    # The boundary conventions below are the declared (checked) fault-model closure.
    spacetime_maps: bool = False
    max_pauli_slot: Optional[int] = None
    ideal_readout: bool = False
    # Proof-carrying UNSAT artifact for the bad-fault formula at claimed_distance:
    # a DRAT refutation (text) emitted by the UNTRUSTED generator. When present the
    # checker re-emits the canonical CNF from its OWN re-derived Delta/R_B and
    # re-verifies pi_d with drat-trim (the generator's CNF is never trusted).
    pi_d: Optional[str] = None


@dataclass
class VerificationIssue:
    severity: str
    code: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


@dataclass
class VerificationReport:
    accepted: bool
    issues: list[VerificationIssue] = field(default_factory=list)
    results: dict[str, Any] = field(default_factory=dict)

    def add_issue(self, severity: str, code: str, message: str, **details: Any) -> None:
        self.issues.append(VerificationIssue(severity, code, message, details))

    def fail(self, code: str, message: str, **details: Any) -> None:
        self.accepted = False
        self.add_issue("ERROR", code, message, **details)

    def warn(self, code: str, message: str, **details: Any) -> None:
        self.add_issue("WARNING", code, message, **details)

    def to_dict(self) -> dict[str, Any]:
        return {
            "accepted": self.accepted,
            "issues": [x.to_dict() for x in self.issues],
            "results": self.results,
        }


class FloquetVerifier:
    """Trusted checker for FloquetCertificate.

    This version is exact for the implemented obligations and deliberately
    conservative for not-yet-implemented components.
    """

    def verify(self, cert: FloquetCertificate, exhaustive_distance: bool = True) -> VerificationReport:
        report = VerificationReport(accepted=True)
        protocol = cert.protocol
        space = protocol.space

        # Compute or validate stabilizers.
        stabs = protocol.compute_stabilizers()

        # Protocol checks.
        if not protocol.S0.is_isotropic():
            report.fail("S0_NOT_ISOTROPIC", "Initial stabilizer is not isotropic.")

        for t, layer in enumerate(protocol.layers):
            if not layer.is_isotropic():
                report.fail("M_NOT_ISOTROPIC", f"Measurement layer {t} is not isotropic.")
            if not stabs[t + 1].is_isotropic():
                report.fail("S_NEXT_NOT_ISOTROPIC", f"Updated stabilizer S{t+1} is not isotropic.")

        ranks = [S.rank for S in stabs]
        expected_rank = protocol.n - cert.k
        if any(r != expected_rank for r in ranks):
            report.fail(
                "RANK_PROFILE_INVALID",
                "Stabilizer ranks do not preserve the claimed k.",
                ranks=ranks,
                expected_rank=expected_rank,
            )

        if not protocol.is_closed_periodic():
            report.warn(
                "NOT_CLOSED_PERIODIC",
                "Protocol is not closed periodic. This may be valid for twisted protocols, but no twist is checked here.",
            )

        # Logical frame checks.
        if len(cert.logical_frames) != len(stabs):
            report.fail(
                "LOGICAL_FRAME_COUNT",
                "Need one logical frame per stabilizer time slice.",
                expected=len(stabs),
                got=len(cert.logical_frames),
            )
        else:
            for t, (S, L) in enumerate(zip(stabs, cert.logical_frames)):
                if not L.is_valid_for(S):
                    report.fail("INVALID_LOGICAL_FRAME", f"Logical frame at time {t} is invalid.")

        # Transport witness checks.
        if len(cert.transport_witnesses) != len(protocol.layers):
            report.fail(
                "TRANSPORT_WITNESS_COUNT",
                "Need one transport witness per layer.",
                expected=len(protocol.layers),
                got=len(cert.transport_witnesses),
            )
        else:
            for t, W in enumerate(cert.transport_witnesses):
                S = stabs[t]
                S_next = stabs[t + 1]
                M = protocol.layers[t]
                L = cert.logical_frames[t]
                L_next = cert.logical_frames[t + 1]
                C = GF2.arr(W.C)
                Q = GF2.arr(W.Q)
                if C.shape != (2 * cert.k, S.rank):
                    report.fail("C_SHAPE", f"C witness has wrong shape at time {t}.", got=C.shape)
                    continue
                if Q.shape != (2 * cert.k, S_next.rank):
                    report.fail("Q_SHAPE", f"Q witness has wrong shape at time {t}.", got=Q.shape)
                    continue
                rep = L.frame ^ GF2.matmul(C, S.generators)
                if not np.all(space.symp_product_matrix(rep, M.measurements) == 0):
                    report.fail("TRANSPORT_COMMUTATION", f"Transport representative does not commute with M{t}.")
                rhs = rep ^ GF2.matmul(Q, S_next.generators)
                if not np.array_equal(rhs, L_next.frame):
                    report.fail("TRANSPORT_EQUALITY", f"Transport equality fails at time {t}.")

        # Period action check if supplied.
        if cert.period_action is not None and len(cert.logical_frames) == len(stabs):
            A = GF2.arr(cert.period_action)
            Jk = cert.logical_frames[0].Jk
            if A.shape != (2 * cert.k, 2 * cert.k):
                report.fail("A_SHAPE", "Period action has wrong shape.", got=A.shape)
            elif not np.array_equal((A @ Jk @ A.T) % 2, Jk):
                report.fail("A_NOT_SYMPLECTIC", "Period action is not symplectic.")

            if protocol.is_closed_periodic():
                L0 = cert.logical_frames[0].frame
                LT = cert.logical_frames[-1].frame
                # Check LT + A L0 is in rowspace S0 row by row.
                AL0 = GF2.matmul(A, L0)
                diff = LT ^ AL0
                for i, row in enumerate(diff):
                    if not GF2.in_rowspace(row.reshape(1, -1), stabs[0].generators):
                        report.fail(
                            "PERIOD_ACTION_MISMATCH",
                            "Period action does not match terminal logical frame modulo S0.",
                            row=i,
                        )

        # Fault map and benign checks.
        if cert.maps is not None and cert.benign is not None:
            maps = cert.maps
            benign = cert.benign
            if maps.N != benign.N:
                report.fail("FAULT_DIM_MISMATCH", "maps and benign subspace have different N.", maps_N=maps.N, benign_N=benign.N)
            if cert.fault_model is not None and cert.fault_model.N != maps.N:
                report.fail("FAULT_MODEL_DIM_MISMATCH", "fault model size and map columns differ.")

            # Trust model: do NOT trust generator-supplied Delta/Lambda. Re-derive
            # the intrinsic spacetime maps from the (trusted) schedule + frames +
            # transport under the declared boundary closure and require equality.
            if cert.spacetime_maps:
                report.results["maps_verified"] = self._check_maps_from_schedule(cert, report)
            else:
                # Maps were supplied but not re-derived: record that the accept (if
                # any) rests on TRUSTING the generator's maps, so a consumer cannot
                # mistake a trusting-accept for a checker-verified one.
                report.results["maps_verified"] = False
                report.warn(
                    "MAPS_TAKEN_ON_TRUST",
                    "Delta/Lambda were taken on trust (spacetime_maps=False); they "
                    "were NOT re-derived from the schedule. Acceptance is relative to "
                    "the supplied maps.",
                )

            if not np.all((maps.Delta @ benign.B.T) % 2 == 0):
                report.fail("BENIGN_DETECTED", "Some benign generator is detected by Delta.")
            if not np.all((maps.Lambda @ benign.B.T) % 2 == 0):
                report.fail("BENIGN_LOGICAL", "Some benign generator has nonzero logical effect.")
            if not benign.validate_parity_check():
                report.fail("RB_INVALID", "R_B is not a valid parity-check matrix for B.")

            if cert.claimed_distance is not None and exhaustive_distance:
                bad = DistanceEngine.bad_fault_for_claimed_distance(maps, benign, cert.claimed_distance)
                report.results["bad_fault_check"] = bad.to_dict()
                if bad.status != "UNSAT_BY_EXHAUSTION":
                    report.fail(
                        "DISTANCE_COUNTEREXAMPLE",
                        "Found low-weight detector-invisible non-benign fault.",
                        witness=bad.witness_bitstring(),
                        weight=bad.distance,
                    )

                # Proof-carrying check: re-verify the supplied DRAT refutation pi_d.
                # The checker re-emits its OWN canonical CNF from the (re-derived)
                # Delta/R_B and re-runs drat-trim; the generator's CNF is never
                # trusted. This is the transferable UNSAT proof of the bad-fault
                # formula and runs IN ADDITION to the brute-force search above.
                if cert.pi_d is not None:
                    drat = DistanceEngine.bad_fault_drat(
                        maps, benign, cert.claimed_distance, proof_drat=cert.pi_d
                    )
                    report.results["bad_fault_drat"] = drat.to_dict()
                    if drat.status == "UNAVAILABLE":
                        report.warn(
                            "DRAT_UNAVAILABLE",
                            "A DRAT proof pi_d was supplied but the cadical/drat-trim "
                            "toolchain is unavailable; pi_d was NOT re-checked.",
                        )
                    elif drat.status != "UNSAT_DRAT_VERIFIED":
                        report.fail(
                            "DRAT_NOT_VERIFIED",
                            "Supplied UNSAT proof pi_d did not re-verify under the "
                            "checker's canonical CNF for the claimed distance.",
                            drat_status=drat.status,
                        )
        else:
            report.warn(
                "NO_FAULT_CERTIFICATE",
                "No fault maps / benign subspace supplied; only algebraic protocol checks were performed.",
            )

        report.results["rank_profile"] = ranks
        report.results["closed_periodic"] = protocol.is_closed_periodic()
        report.results["protocol"] = protocol.to_dict()
        return report

    def _check_maps_from_schedule(self, cert: "FloquetCertificate", report: "VerificationReport") -> bool:
        """Re-derive Delta/Lambda from the schedule and require equality.

        Honours the "untrusted generator + trusted checker" model: the schedule
        (cert.protocol) and the already-validated frames/transport are the trusted
        inputs; the checker recomputes the intrinsic spacetime maps under the
        declared boundary closure (max_pauli_slot, ideal_readout) and rejects any
        certificate whose supplied Delta/Lambda do not match.

        The declared closure fields are NOT trusted either: a closure that *shrinks*
        the fault model (capping the Pauli slot below L-1, or declaring an ideal
        readout the final layer does not actually implement) would let an adversary
        certify an inflated distance even with self-consistent maps, so both are
        validated against the schedule before the equality check is trusted.

        Returns True iff the maps were re-derived and matched (no derivation/closure
        failure was raised).
        """
        # Lazy import to avoid a module-load circular dependency.
        from floquet_spacetime import build_spacetime_maps, UnrolledSchedule

        protocol = cert.protocol
        maps = cert.maps
        try:
            schedule = UnrolledSchedule(
                space=protocol.space,
                S_init=protocol.S0.generators,
                layers=[layer.measurements for layer in protocol.layers],
            )
            recomputed = build_spacetime_maps(
                schedule,
                cert.logical_frames,
                cert.transport_witnesses,
                cert.k,
                max_pauli_slot=cert.max_pauli_slot,
                ideal_readout=cert.ideal_readout,
            )
        except Exception as exc:  # defensive: a malformed schedule is a rejection
            report.fail(
                "MAPS_RECOMPUTE_FAILED",
                f"Could not re-derive intrinsic maps from schedule: {exc}",
            )
            return False

        ok = True

        # --- Closure soundness (declared fields are untrusted) --------------------
        # Pauli-slot cap: a sound finite experiment must include every Pauli slot
        # 0..L-1. None (slot L included, unsealed) only ADDS faults, so it can only
        # lower the distance and is safe; a cap below L-1 DROPS faults and inflates
        # the distance, so it is rejected.
        L = schedule.L
        if cert.max_pauli_slot is not None and cert.max_pauli_slot < L - 1:
            ok = False
            report.fail(
                "CLOSURE_PAULI_SLOT_UNSOUND",
                "Declared max_pauli_slot truncates the spacetime fault model below "
                "slot L-1, excluding legitimate Pauli faults and inflating distance.",
                max_pauli_slot=cert.max_pauli_slot,
                required_min=L - 1,
            )

        # Ideal readout: declaring the final layer's records noiseless is only sound
        # if that layer actually reads out the complete pre-readout stabilizer group
        # (its rowspace must contain the ISG just before the readout layer).
        if cert.ideal_readout:
            stabs = recomputed.prop.stabs
            readout_layer = schedule.layers[-1]
            pre_readout = stabs[-2].generators
            stacked = np.vstack([readout_layer, pre_readout]) if pre_readout.size else readout_layer
            if GF2.rank(stacked) != GF2.rank(readout_layer):
                ok = False
                report.fail(
                    "CLOSURE_READOUT_NOT_IDEAL",
                    "ideal_readout=True but the final layer does not read out the full "
                    "pre-readout stabilizer group; its records cannot be assumed noiseless.",
                )

        # --- Map equality ---------------------------------------------------------
        rD, sD = recomputed.Delta % 2, maps.Delta % 2
        if rD.shape != sD.shape or not np.array_equal(rD, sD):
            ok = False
            report.fail(
                "DELTA_NOT_DERIVED_FROM_SCHEDULE",
                "Supplied Delta does not match the map re-derived from the schedule.",
                recomputed_shape=rD.shape,
                supplied_shape=sD.shape,
            )
        rL, sL = recomputed.Lambda_total % 2, maps.Lambda % 2
        if rL.shape != sL.shape or not np.array_equal(rL, sL):
            ok = False
            report.fail(
                "LAMBDA_NOT_DERIVED_FROM_SCHEDULE",
                "Supplied Lambda does not match the map re-derived from the schedule.",
                recomputed_shape=rL.shape,
                supplied_shape=sL.shape,
            )
        return ok


# =============================================================================
# Section 8. Examples and demos
# =============================================================================


def make_five_qubit_static_example() -> tuple[FloquetCertificate, dict[str, Any]]:
    """Build a static [[5,1,3]] code certificate skeleton.

    This demonstrates static reduction:
        Delta p = p J S^T
        B = S
        ker(Delta)/B = S^perp/S
    """
    space = SymplecticSpace(5)
    gens = [space.parse_pauli_string(s) for s in ["XZZXI", "IXZZX", "XIXZZ", "ZXIXZ"]]
    S = StabilizerSubspace(space, np.vstack(gens), name="S0")

    # Degenerate period: measure same stabilizer layer.
    M0 = MeasurementLayer(space, S.generators, name="measure_S", time_index=0)
    protocol = FloquetProtocol(space=space, S0=S, layers=[M0], name="static_5qubit_as_floquet")
    stabs = protocol.compute_stabilizers()

    # Choose one valid logical frame for the 5-qubit code.
    # A simple pair that commutes with stabilizers and anticommutes with each other:
    # logical X = XXXXX, logical Z = ZZZZZ.
    L0 = LogicalFrame(space, np.vstack([space.parse_pauli_string("XXXXX"), space.parse_pauli_string("ZZZZZ")]), k=1, name="L0")
    L1 = L0

    W = find_transport_witness_bruteforce(stabs[0], M0, stabs[1], L0, L1)
    if W is None:
        raise RuntimeError("Could not find transport witness for static example.")

    # Fault model: the 3n single-qubit Paulis (X_i, Y_i, Z_i for each qubit) ---
    # exactly the generating fault set of the static-reduction proposition (one
    # weight-1 fault per qubit per X, Y, Z). With this generating set the MINIMUM
    # coordinate (Hamming) weight of a fault pattern realizing a given physical
    # Pauli equals that Pauli's weight (each single-qubit factor is one fault), so
    # the certified distance coincides with the static code distance d(S)=3 -- the
    # point of the static reduction. The fault->Pauli map is NOT injective (in
    # binary-symplectic coordinates Y_i = X_i + Z_i, so the pattern {X_i,Y_i,Z_i}
    # applies the identity); its kernel is benign and is absorbed into B below.
    #
    # (Enumerating each full multi-qubit Pauli as one abstract elementary fault, as
    # an earlier version did, instead collapses every logical operator to
    # coordinate-weight 1 and spuriously reports d=1: a weight notion mismatch, not
    # a soundness failure of the checker. A 2n basis (X_i, Z_i only) would charge
    # Y_i a spurious weight 2 and can over-count for Y-rich logicals.)
    faults = []
    pauli_rows = []
    for i in range(space.n):
        for pch in ("X", "Y", "Z"):
            s = "".join(pch if j == i else "I" for j in range(space.n))
            v = space.parse_pauli_string(s).reshape(1, -1).astype(GF2_DTYPE)
            faults.append(ElementaryFault(label=f"{pch}{i + 1}", pauli=v))
            pauli_rows.append(v.flatten())
    F = FaultModel(faults)

    # P maps a fault pattern (length N=3n) to the binary-symplectic Pauli it
    # applies (width 2n): row i is the Pauli of fault i.
    P = np.vstack(pauli_rows).astype(GF2_DTYPE)
    N = P.shape[0]
    # Delta has one syndrome row per stabilizer generator. Delta[:,i] = p_i J S^T.
    Delta = (P @ space.J @ S.generators.T % 2).T

    # Logical map: p_i commutation with logical frame. Nonzero means logical effect.
    Lambda = (P @ space.J @ L0.frame.T % 2).T

    # Benign subspace in fault coordinates: a pattern e is benign iff the Pauli eP
    # it applies lies in rowspace(S). This P-preimage of rowspace(S) is obtained as
    # the left-nullspace of [P; S] (rows [e|c] with eP + cS = 0, i.e. eP = cS in
    # rowspace(S)) projected onto the e-coordinates. It contains ker(P) (identity-
    # applying patterns, e.g. {X_i,Y_i,Z_i}) plus the single-coordinate preimages
    # of the stabilizer generators, so ker(Delta)/B = S^perp/S has dimension 2k=2
    # with a weight-3 minimum nonzero coset representative (the static distance).
    M = np.vstack([P, S.generators]).astype(GF2_DTYPE)
    left_null = GF2.nullspace(M.T)  # rows [e|c] with eP = cS
    B_coord = GF2.rowspace_basis(left_null[:, :N], width=N).astype(GF2_DTYPE)

    maps = LinearFaultMaps(Delta=Delta, Lambda=Lambda)
    benign = BenignSubspace(B_coord)

    cert = FloquetCertificate(
        protocol=protocol,
        k=1,
        logical_frames=[L0, L1],
        transport_witnesses=[W],
        fault_model=F,
        maps=maps,
        benign=benign,
        claimed_distance=3,
        period_action=np.eye(2, dtype=GF2_DTYPE),
        metadata={"example": "static_5qubit_reduction"},
    )

    # Direct stabilizer distance using Pauli space, independent sanity check.
    direct_distance = static_stabilizer_distance(S)
    meta = {"direct_static_distance": direct_distance}
    return cert, meta


def static_stabilizer_distance(S: StabilizerSubspace) -> int:
    """Exact static stabilizer distance by enumerating V_n."""
    space = S.space
    best = math.inf
    for v in GF2.enumerate_vectors(space.width, nonzero=True):
        row = v.reshape(1, -1)
        if np.all(space.symp_product_matrix(row, S.generators) == 0):
            if not GF2.in_rowspace(row, S.generators):
                best = min(best, space.pauli_weight(row))
    return int(best)


def make_three_qubit_floquet_toy() -> tuple[FloquetCertificate, dict[str, Any]]:
    """Build the noncommuting rank-preserving 3-qubit Floquet toy protocol.

    S0=<Z1Z2, Z2Z3>
    M0=<X1, Z2Z3>
    M1=<Z1Z2, Z2Z3>
    S2=S0.

    Logical frames:
    L0=(X1X2X3, Z1)
    L1=(X2X3, Z2)
    L2=L0.
    """
    space = SymplecticSpace(3)
    a = space.pauli(z=[1, 2])
    b = space.pauli(z=[2, 3])
    c = space.pauli(x=[1])

    S0 = StabilizerSubspace(space, np.vstack([a, b]), name="S0")
    M0 = MeasurementLayer(space, np.vstack([c, b]), name="M0=<X1,Z2Z3>", time_index=0)
    M1 = MeasurementLayer(space, np.vstack([a, b]), name="M1=<Z1Z2,Z2Z3>", time_index=1)
    protocol = FloquetProtocol(space=space, S0=S0, layers=[M0, M1], name="three_qubit_floquet_toy")
    stabs = protocol.compute_stabilizers()

    L0 = LogicalFrame(space, np.vstack([space.pauli(x=[1, 2, 3]), space.pauli(z=[1])]), k=1, name="L0")
    L1 = LogicalFrame(space, np.vstack([space.pauli(x=[2, 3]), space.pauli(z=[2])]), k=1, name="L1")
    L2 = L0

    W0 = find_transport_witness_bruteforce(stabs[0], M0, stabs[1], L0, L1)
    W1 = find_transport_witness_bruteforce(stabs[1], M1, stabs[2], L1, L2)
    if W0 is None or W1 is None:
        raise RuntimeError("Could not find transport witnesses for Floquet toy.")

    cert = FloquetCertificate(
        protocol=protocol,
        k=1,
        logical_frames=[L0, L1, L2],
        transport_witnesses=[W0, W1],
        period_action=np.eye(2, dtype=GF2_DTYPE),
        metadata={"example": "three_qubit_floquet_toy"},
    )
    meta = {"rank_profile": protocol.rank_profile(), "closed_periodic": protocol.is_closed_periodic()}
    return cert, meta


def make_repetition_detector_example(claimed_distance: int = 3) -> tuple[FloquetCertificate, dict[str, Any]]:
    """Restricted 3-bit repetition detector-distance example.

    This example is not a quantum Floquet protocol. It is an exact detector-map
    sanity check:
        faults: X1, X2, X3
        detectors: Z1Z2 and Z2Z3 parity flips
        Delta = [[1,1,0],[0,1,1]]
    """
    space = SymplecticSpace(3)
    # Dummy stabilizer protocol for certificate shell.
    S0 = StabilizerSubspace(space, np.vstack([space.pauli(z=[1, 2]), space.pauli(z=[2, 3])]), name="S0")
    M0 = MeasurementLayer(space, S0.generators, name="measure_repetition", time_index=0)
    protocol = FloquetProtocol(space=space, S0=S0, layers=[M0], name="repetition_detector_sanity")
    stabs = protocol.compute_stabilizers()
    L0 = LogicalFrame(space, np.vstack([space.pauli(x=[1, 2, 3]), space.pauli(z=[1])]), k=1, name="L0")
    L1 = L0
    W = find_transport_witness_bruteforce(stabs[0], M0, stabs[1], L0, L1)
    if W is None:
        raise RuntimeError("No transport witness for repetition static shell.")

    faults = FaultModel([
        ElementaryFault("X1", pauli=space.pauli(x=[1])),
        ElementaryFault("X2", pauli=space.pauli(x=[2])),
        ElementaryFault("X3", pauli=space.pauli(x=[3])),
    ])
    Delta = np.array([[1, 1, 0], [0, 1, 1]], dtype=GF2_DTYPE)
    # Logical X effect under repetition restricted X-fault model: XXX is logical X.
    Lambda = np.array([[1, 1, 1], [0, 0, 0]], dtype=GF2_DTYPE)
    maps = LinearFaultMaps(Delta=Delta, Lambda=Lambda, detector_labels=["D12", "D23"], logical_labels=["logical_X", "logical_Z"])

    B = np.zeros((0, 3), dtype=GF2_DTYPE)
    benign = BenignSubspace(B)

    cert = FloquetCertificate(
        protocol=protocol,
        k=1,
        logical_frames=[L0, L1],
        transport_witnesses=[W],
        fault_model=faults,
        maps=maps,
        benign=benign,
        claimed_distance=claimed_distance,
        period_action=np.eye(2, dtype=GF2_DTYPE),
        metadata={"example": "repetition_detector_sanity"},
    )
    meta = DistanceEngine.compare_all(maps, benign, claimed_d=claimed_distance)
    return cert, meta


def make_benign_quotient_comparison_example(claimed_distance: int = 3) -> tuple[LinearFaultMaps, BenignSubspace, dict[str, Any]]:
    """Synthetic detector/benign quotient example.

    Purpose:
        Show that naive nonzero kernel distance can be smaller than the true
        benign-quotient/logical distance because an undetected low-weight fault
        is benign.

    Fault coordinates: e1,e2,e3,e4.

    Kernel(Delta) is span{
        b = 1100   weight 2, benign,
        v = 0111   weight 3, non-benign/logical
    }.

    Therefore:
        naive kernel distance        = 2
        benign quotient distance     = 3
        detector logical distance    = 3

    This is the core phenomenon the paper wants to capture:
        ker(Delta) alone is too pessimistic;
        ker(Delta)/B is the right quotient.
    """
    Delta = np.array([
        [1, 1, 0, 1],
        [0, 0, 1, 1],
    ], dtype=GF2_DTYPE)
    # B = span{1100}
    B = np.array([[1, 1, 0, 0]], dtype=GF2_DTYPE)
    benign = BenignSubspace(B)
    # Lambda kills B but detects v=0111: dot with [1,1,0,0] kills B? row [1,1,0,0] dot v=1.
    Lambda = np.array([[1, 1, 0, 0]], dtype=GF2_DTYPE)
    maps = LinearFaultMaps(Delta=Delta, Lambda=Lambda, detector_labels=["D0", "D1"], logical_labels=["L0"])

    comparison = DistanceEngine.compare_all(maps, benign, claimed_d=claimed_distance)
    return maps, benign, comparison


# =============================================================================
# Section 9. Export and reporting
# =============================================================================


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True))


def write_csv_summary(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Simple CSV writer without pandas dependency.
    keys = sorted({k for row in rows for k in row.keys()})
    lines = [",".join(keys)]
    for row in rows:
        vals = []
        for k in keys:
            v = row.get(k, "")
            s = json.dumps(v) if isinstance(v, (dict, list)) else str(v)
            s = '"' + s.replace('"', '""') + '"'
            vals.append(s)
        lines.append(",".join(vals))
    path.write_text("\n".join(lines) + "\n")


def summarize_report(report: VerificationReport) -> str:
    lines = []
    lines.append(f"accepted={report.accepted}")
    for issue in report.issues:
        lines.append(f"[{issue.severity}] {issue.code}: {issue.message}")
        if issue.details:
            lines.append(f"  details={issue.details}")
    for k, v in report.results.items():
        if k in {"protocol"}:
            continue
        lines.append(f"{k}: {v}")
    return "\n".join(lines)


# =============================================================================
# Section 10. CLI demos
# =============================================================================


def run_all_demos(out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    verifier = FloquetVerifier()
    all_results: dict[str, Any] = {"environment": environment_report(), "demos": {}}
    summary_rows: list[dict[str, Any]] = []

    # Demo 1.
    cert5, meta5 = make_five_qubit_static_example()
    report5 = verifier.verify(cert5, exhaustive_distance=True)
    all_results["demos"]["five_qubit_static"] = {
        "metadata": meta5,
        "verification": report5.to_dict(),
    }
    summary_rows.append({
        "demo": "five_qubit_static",
        "accepted": report5.accepted,
        "direct_static_distance": meta5.get("direct_static_distance"),
        "bad_fault_status": report5.results.get("bad_fault_check", {}).get("status"),
    })

    # Demo 2.
    certtoy, metatoy = make_three_qubit_floquet_toy()
    reporttoy = verifier.verify(certtoy, exhaustive_distance=True)
    all_results["demos"]["three_qubit_floquet_toy"] = {
        "metadata": metatoy,
        "verification": reporttoy.to_dict(),
    }
    summary_rows.append({
        "demo": "three_qubit_floquet_toy",
        "accepted": reporttoy.accepted,
        "rank_profile": metatoy.get("rank_profile"),
        "closed_periodic": metatoy.get("closed_periodic"),
    })

    # Demo 3.
    certrep, metarep = make_repetition_detector_example(claimed_distance=3)
    reportrep = verifier.verify(certrep, exhaustive_distance=True)
    all_results["demos"]["repetition_detector"] = {
        "metadata": metarep,
        "verification": reportrep.to_dict(),
    }
    summary_rows.append({
        "demo": "repetition_detector",
        "accepted": reportrep.accepted,
        "bad_fault_status": reportrep.results.get("bad_fault_check", {}).get("status"),
        "benign_quotient_distance": metarep.get("benign_quotient_distance", {}).get("distance"),
    })

    # Demo 4.
    mapsb, benignb, metab = make_benign_quotient_comparison_example(claimed_distance=3)
    all_results["demos"]["benign_quotient_comparison"] = {
        "maps": mapsb.to_dict(),
        "benign": benignb.to_dict(),
        "comparison": metab,
    }
    summary_rows.append({
        "demo": "benign_quotient_comparison",
        "accepted": True,
        "naive_kernel_distance": metab["naive_kernel_distance"]["distance"],
        "detector_logical_distance": metab["detector_logical_distance"]["distance"],
        "benign_quotient_distance": metab["benign_quotient_distance"]["distance"],
        "bad_fault_status": metab["bad_fault_under_3"]["status"],
    })

    write_json(out_dir / "all_demo_results.json", all_results)
    write_csv_summary(out_dir / "summary.csv", summary_rows)
    return all_results


def print_demo_summary(results: dict[str, Any]) -> None:
    print("=== Environment ===")
    print(json.dumps(results["environment"], indent=2))
    print("\n=== Demo summaries ===")
    for name, data in results["demos"].items():
        print(f"\n--- {name} ---")
        if "verification" in data:
            report = VerificationReport(
                accepted=data["verification"]["accepted"],
                issues=[VerificationIssue(**issue) for issue in data["verification"]["issues"]],
                results=data["verification"].get("results", {}),
            )
            print(summarize_report(report))
            print("metadata:", json.dumps(data.get("metadata", {}), indent=2))
        else:
            print(json.dumps(data.get("comparison", data), indent=2))


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Proof-carrying Floquet certificate pipeline scaffold."
    )
    parser.add_argument(
        "--demo",
        choices=["all"],
        default="all",
        help="Run built-in exact demos.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("floquet_pipeline_results"),
        help="Output directory for JSON/CSV results.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress printed summary.",
    )

    args = parser.parse_args(argv)

    if args.demo == "all":
        results = run_all_demos(args.out)
        if not args.quiet:
            print_demo_summary(results)
        print(f"\nWrote results to: {args.out.resolve()}")
        return 0

    raise ValueError(f"Unsupported demo {args.demo}")


if __name__ == "__main__":
    raise SystemExit(main())
