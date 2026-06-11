#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
figures/make_figures.py

Publication figures for the proof-carrying Floquet QEC certification result.

All figures are derived from the *committed certificate data* of the 3x3
Floquetified Bacon-Shor target (bacon_shor_floquet.build_bacon_shor), so they
regenerate exactly from the same intrinsic spacetime maps the trusted checker
verifies. Each figure is written as both vector PDF (for LaTeX \\includegraphics)
and PNG (for quick preview) into this directory.

Figures
-------
fig1_propagation : the two distance witnesses on the 3x3 grid -- a weight-2
    benign gauge pair (undetected, no logical effect) vs the weight-3 logical
    X-bar (undetected, harmful). The intuition for "undetected != harmful".
fig2_spectrum    : spacetime weight spectrum -- count of undetected faults per
    weight, split benign vs harmful. Benign appear at w=2, harmful first at w=3:
    the quantitative proof that naive distance 2 < certified distance 3.
fig3_pipeline    : the certificate + trust model (untrusted generator -> trusted
    checker obligations -> accept/reject).
fig4_structure   : the linear-algebra objects -- spy plots of Delta and Lambda
    over the 159 faults, and the nested subspace dimensions with the quotient
    ker(Delta)/B_max = 2.
"""

from __future__ import annotations

import os
import sys
from itertools import combinations

_FIGDIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(_FIGDIR))  # repo root (build APIs)
sys.path.insert(0, _FIGDIR)                    # this dir (floquet_style), import-safe

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Circle

from bacon_shor_floquet import build_bacon_shor
from proof_carrying_floquet_full_pipeline import (
    GF2, DistanceEngine, LinearFaultMaps, make_five_qubit_static_example,
)
from theta_toy_floquet import build_theta_toy, blind_maps, find_theta_witness

# ---------------------------------------------------------------------------
# Style: single source of truth in figures/floquet_style.py (Wong palette,
# paper-grade typography, shared _save/_box/_terminal_panel helpers).
# ---------------------------------------------------------------------------
from floquet_style import (  # noqa: E402
    HERE, _save, _box, _terminal_panel,
    C_BENIGN, C_HARMFUL, C_OK, C_RECORD, C_SKY, C_AMBER, C_TEAL,
    C_INK, C_MUTE, C_GRIDLINE, C_PANEL,
    T_BENIGN, T_HARMFUL, T_OK, T_RECORD, T_NEUTRAL,
    TERM_BG, TERM_FG, TERM_DIM, TERM_OK, TERM_BAD, TERM_ACCENT,
)

GRID = 3  # 3x3 lattice


# ---------------------------------------------------------------------------
# Data: everything is computed live from the certificate maps
# ---------------------------------------------------------------------------
def _pack_columns(M: np.ndarray) -> np.ndarray:
    """Pack each GF(2) column of M into a Python-int bitmask (rows = bits)."""
    M = np.asarray(M, dtype=np.int64)
    cols = np.zeros(M.shape[1], dtype=object)
    for i in range(M.shape[0]):
        cols = (cols << 1) | M[i, :].astype(object)
    return cols


def compute_data(periods: int = 2, max_weight: int = 3) -> dict:
    """Build the Bacon-Shor maps and derive every quantity the figures need."""
    build = build_bacon_shor(periods=periods)
    maps = build.maps
    fm = maps.fault_model
    D = np.asarray(maps.Delta, dtype=np.int64)        # detectors x N
    Lam = np.asarray(maps.Lambda_total, dtype=np.int64)  # 2k x N
    N = fm.N

    # ----- weight spectrum: undetected (Delta.e = 0) split benign/harmful -----
    # e undetected lies in ker(Delta); since B_max = ker(Delta) ∩ ker(Lambda),
    # such an e is benign iff Lambda.e = 0, harmful iff Lambda.e != 0.
    dcol = _pack_columns(D)
    lcol = _pack_columns(Lam)
    spectrum = []  # list of (w, benign_count, harmful_count)
    for w in range(1, max_weight + 1):
        if w == 1:
            idx = np.arange(N).reshape(-1, 1)
        else:
            idx = np.fromiter(
                (i for c in combinations(range(N), w) for i in c),
                dtype=np.int64,
            ).reshape(-1, w)
        dx = np.bitwise_xor.reduce(dcol[idx], axis=1)
        undet = dx == 0
        if not undet.any():
            spectrum.append((w, 0, 0))
            continue
        lx = np.bitwise_xor.reduce(lcol[idx[undet]], axis=1)
        benign = int(np.count_nonzero(lx == 0))
        harmful = int(np.count_nonzero(lx != 0))
        spectrum.append((w, benign, harmful))

    # ----- witnesses (decoded to physical operators) -----
    def decode(i: int) -> dict:
        lab = fm.labels[i]
        slot = fm.pauli_slot[i]
        mf = fm.measflip_record[i]
        if mf is None:
            P = lab[0]
            q = int(lab[1:lab.index("@")]) - 1
            return {"label": lab, "pauli": P, "qubit": q,
                    "rc": (q // GRID, q % GRID), "slot": slot, "kind": "pauli"}
        return {"label": lab, "record": mf, "kind": "measflip"}

    # documented minimal witnesses of the committed certificate
    naive_support = [0, 3]        # X1@t0, X2@t0   (horizontal gauge pair)
    harmful_support = [0, 9, 18]  # X@col0         (logical X-bar)

    # self-validation: the documented supports must be genuinely undetected and
    # correctly classified by the LIVE maps (Delta.e=0 for both; Lambda.e=0 for
    # the benign one, !=0 for the harmful one). Fails loudly rather than letting
    # the figures silently mislabel if the build ever changes.
    def _syndrome(support):
        dx = np.zeros(D.shape[0], dtype=np.int64)
        lx = np.zeros(Lam.shape[0], dtype=np.int64)
        for j in support:
            dx ^= D[:, j]
            lx ^= Lam[:, j]
        return dx % 2, lx % 2

    dn, ln = _syndrome(naive_support)
    dh, lh = _syndrome(harmful_support)
    assert not dn.any(), "naive witness is detected (Delta.e != 0)"
    assert not ln.any(), "naive witness is not benign (Lambda.e != 0)"
    assert not dh.any(), "harmful witness is detected (Delta.e != 0)"
    assert lh.any(), "harmful witness is not harmful (Lambda.e == 0)"

    # distances DERIVED from the spectrum (not hardcoded):
    #   naive     = least weight with any undetected fault
    #   certified = least weight with any HARMFUL undetected fault
    naive_distance = next((w for (w, b, h) in spectrum if (b + h) > 0), None)
    certified_distance = next((w for (w, b, h) in spectrum if h > 0), None)
    assert naive_distance == len(naive_support), \
        "naive witness weight != spectrum naive distance"
    assert certified_distance == len(harmful_support), \
        "harmful witness weight != spectrum certified distance"

    rank_D = GF2.rank(maps.Delta)
    rank_L = GF2.rank(maps.Lambda_total)
    rank_Bmax = GF2.rank(maps.B_max)
    rank_Bstab = GF2.rank(maps.B_stab)
    ker_delta = N - rank_D

    return {
        "N": N, "L": build.L, "k": build.k,
        "n_detectors": D.shape[0], "n_records": maps.prop.n_records,
        "D": D, "Lam": Lam,
        "spectrum": spectrum,
        "naive": [decode(i) for i in naive_support],
        "harmful": [decode(i) for i in harmful_support],
        "rank_D": rank_D, "rank_L": rank_L,
        "rank_Bmax": rank_Bmax, "rank_Bstab": rank_Bstab,
        "ker_delta": ker_delta, "quotient": ker_delta - rank_Bmax,
        "naive_distance": naive_distance, "certified_distance": certified_distance,
    }


# ---------------------------------------------------------------------------
# Figure 1 -- fault propagation: benign gauge pair vs harmful logical
# ---------------------------------------------------------------------------
def _draw_grid(ax, fault_qubits, color, band=None, pair=None):
    ax.set_xlim(-0.7, GRID - 0.3)
    ax.set_ylim(-0.9, GRID - 0.3)
    ax.set_aspect("equal")
    ax.axis("off")
    # optional logical-support band (column highlight)
    if band is not None:
        col = band
        ax.add_patch(Rectangle((col - 0.4, -0.4), 0.8, GRID - 0.2,
                               facecolor=color, alpha=0.12, edgecolor="none",
                               zorder=0))
    # optional gauge-pair link
    if pair is not None:
        (qa, qb) = pair
        ra, ca = qa // GRID, qa % GRID
        rb, cb = qb // GRID, qb % GRID
        ax.plot([ca, cb], [GRID - 1 - ra, GRID - 1 - rb],
                color=color, lw=7, alpha=0.25, solid_capstyle="round", zorder=0)
    for q in range(GRID * GRID):
        r, c = q // GRID, q % GRID
        x, y = c, GRID - 1 - r
        if q in fault_qubits:
            ax.add_patch(Circle((x, y), 0.27, facecolor=color, edgecolor=C_INK,
                                lw=1.3, zorder=3))
            ax.text(x, y, r"$X$", ha="center", va="center", color="white",
                    fontsize=12, fontweight="bold", zorder=4)
        else:
            ax.add_patch(Circle((x, y), 0.22, facecolor="white",
                                edgecolor=C_GRIDLINE, lw=1.2, zorder=2))
        ax.text(x, y - 0.43, fr"$q_{{{q}}}$", ha="center", va="center",
                color=C_MUTE, fontsize=7.5, zorder=4)


def fig1_propagation(data: dict) -> None:
    # drawn supports come from the decoded witnesses (not literals)
    naive_q = sorted(d["qubit"] for d in data["naive"] if d["kind"] == "pauli")
    harm_q = sorted(d["qubit"] for d in data["harmful"] if d["kind"] == "pauli")
    w_naive, w_harm = data["naive_distance"], data["certified_distance"]
    pair = tuple(naive_q[:2]) if len(naive_q) == 2 else None
    hcols = {q % GRID for q in harm_q}
    band = next(iter(hcols)) if len(hcols) == 1 else None

    fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.9))
    fig.suptitle("Undetected $\\neq$ harmful: the two distance witnesses "
                 "(faults inserted at $t_0$)", fontsize=13, y=0.99)

    # ---- (a) benign gauge pair ----
    ax = axes[0]
    _draw_grid(ax, fault_qubits=set(naive_q), color=C_BENIGN, pair=pair)
    ax.set_title(f"(a) weight {w_naive} $\\;$ benign", color=C_BENIGN,
                 fontsize=12, pad=6)
    ax.text(1.0, -0.78,
            "$\\Delta\\!\\cdot\\! e = 0$  (undetected)\n"
            "$\\Lambda\\!\\cdot\\! e = 0$  $\\Rightarrow$ $e\\in B$ (benign)\n"
            "horizontal $XX$ gauge pair $\\to$ no logical effect",
            ha="center", va="top", fontsize=9.0, color=C_INK)

    # ---- (b) harmful logical ----
    ax = axes[1]
    _draw_grid(ax, fault_qubits=set(harm_q), color=C_HARMFUL, band=band)
    ax.set_title(f"(b) weight {w_harm} $\\;$ harmful", color=C_HARMFUL,
                 fontsize=12, pad=6)
    ax.text(1.0, -0.78,
            "$\\Delta\\!\\cdot\\! e = 0$  (undetected)\n"
            "$\\Lambda\\!\\cdot\\! e \\neq 0$  $\\Rightarrow$ $e\\notin B$ (harmful)\n"
            f"$X$ on a full column $=\\ \\bar{{X}}$ logical $\\to$ distance ${w_harm}$",
            ha="center", va="top", fontsize=9.0, color=C_INK)

    # shared schedule strip
    fig.text(0.5, 0.045,
             "measurement schedule:  $t_0$ $XX$  $\\cdot$  $t_1$ $ZZ$  $\\cdot$  "
             "$t_2$ $XX$  $\\cdot$  $t_3$ $ZZ$  $\\cdot$  $t_4$ readout"
             "   ($n=9$, $L=5$, ideal time boundary)",
             ha="center", va="center", fontsize=9, color=C_MUTE)
    fig.subplots_adjust(left=0.04, right=0.96, top=0.86, bottom=0.13, wspace=0.12)
    _save(fig, "fig1_propagation")


# ---------------------------------------------------------------------------
# Figure 2 -- spacetime weight spectrum
# ---------------------------------------------------------------------------
def fig2_spectrum(data: dict) -> None:
    spectrum = data["spectrum"]
    ws = [w for (w, _, _) in spectrum]
    benign = [b for (_, b, _) in spectrum]
    harmful = [h for (_, _, h) in spectrum]

    fig, ax = plt.subplots(figsize=(7.4, 4.9))
    x = np.arange(len(ws))
    b1 = ax.bar(x, benign, width=0.62, color=C_BENIGN, edgecolor=C_INK, lw=0.8,
                label="benign  ($e\\in B$, no logical effect)")
    b2 = ax.bar(x, harmful, width=0.62, bottom=benign, color=C_HARMFUL,
                edgecolor=C_INK, lw=0.8,
                label="harmful  ($e\\notin B$, corrupts the logical)")

    ax.set_xticks(x)
    ax.set_xticklabels([f"{w}" for w in ws])
    ax.set_xlabel("fault weight $|e|$")
    ax.set_ylabel("number of undetected spacetime faults  ($\\Delta\\cdot e = 0$)")
    ax.set_title("Spacetime weight spectrum: benign begin at 2, harmful first at 3",
                 fontsize=12.5)
    ax.spines[["top", "right"]].set_visible(False)

    top = max((b + h) for b, h in zip(benign, harmful)) or 1
    ax.set_ylim(0, top * 1.22)

    # count annotations
    for xi, (b, h) in enumerate(zip(benign, harmful)):
        if b:
            ax.text(xi, b / 2, f"{b}", ha="center", va="center", color="white",
                    fontsize=9.5, fontweight="bold")
        if h:
            ax.text(xi, b + h / 2, f"{h}", ha="center", va="center",
                    color="white", fontsize=9.5, fontweight="bold")
        if h == 0 and b == 0:
            ax.text(xi, top * 0.03, "0", ha="center", va="bottom", color=C_MUTE)
        if h == 0 and b > 0:
            ax.text(xi, b + top * 0.03, "0 harmful", ha="center", va="bottom",
                    color=C_HARMFUL, fontsize=9)

    # distance annotations
    i_naive = ws.index(data["naive_distance"])
    i_cert = ws.index(data["certified_distance"])
    ax.annotate("naive distance $= 2$\n(first undetected fault)",
                xy=(i_naive, benign[i_naive]),
                xytext=(i_naive - 0.05, top * 0.62),
                ha="center", fontsize=9, color=C_BENIGN,
                arrowprops=dict(arrowstyle="->", color=C_BENIGN, lw=1.3))
    ax.annotate("certified distance $= 3$\n(first harmful fault)",
                xy=(i_cert, benign[i_cert] + harmful[i_cert]),
                xytext=(i_cert, top * 1.10),
                ha="center", fontsize=9, color=C_HARMFUL,
                arrowprops=dict(arrowstyle="->", color=C_HARMFUL, lw=1.3))

    ax.legend(loc="upper left", frameon=False, fontsize=9.5,
              bbox_to_anchor=(0.0, 0.92))
    fig.text(0.5, 0.005,
             "the weight-$<3$ bad-fault search is UNSAT (brute force and z3): "
             "$\\ker\\Delta \\cap W_{<3} \\subseteq B$",
             ha="center", fontsize=8.6, color=C_MUTE)
    fig.subplots_adjust(left=0.12, right=0.97, top=0.91, bottom=0.13)
    _save(fig, "fig2_spectrum")


# ---------------------------------------------------------------------------
# Figure 3 -- certificate + trust model
# ---------------------------------------------------------------------------
def fig3_pipeline(data: dict) -> None:
    fig, ax = plt.subplots(figsize=(11.0, 5.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("Proof-carrying certification: untrusted generator, trusted checker",
                 fontsize=13, pad=8)

    # generator
    _box(ax, (0.015, 0.40), 0.20, 0.30, "Untrusted generator",
         ["heuristics / SAT / SMT", "Stim / ML / manual", "", "(correctness not",
          " assumed)"],
         face="#FBEEE6", edge=C_HARMFUL, title_color=C_HARMFUL)

    # certificate
    _box(ax, (0.275, 0.30), 0.235, 0.50, "Certificate",
         ["schedule (protocol)", "logical frames $F_t$",
          "transport $W_t$",
          "maps  $\\Delta,\\ \\Lambda$",
          "benign space  $B$",
          "claimed distance $d$",
          "closure flags"],
         face="#EEF3F8", edge=C_MUTE)

    # checker
    _box(ax, (0.55, 0.13), 0.30, 0.74, "Trusted checker  (exact GF(2))",
         ["1.  re-derive $\\Delta,\\Lambda$ from schedule",
          "      (reject if not equal)",
          "2.  validate boundary closure",
          "3.  frames / transport valid",
          "4.  $B \\subseteq \\ker\\Delta \\cap \\ker\\Lambda$",
          "      (benign soundness)",
          "5.  $\\ker\\Delta \\cap W_{<d} \\subseteq B$",
          "      $\\Leftrightarrow$ low-weight bad fault UNSAT",
          "      (brute force $+$ z3)"],
         face="#EAF3EC", edge=C_OK, title_color=C_OK)

    # verdicts
    _box(ax, (0.885, 0.55), 0.105, 0.20, "ACCEPT",
         ["distance $d$", "certified"], face="#EAF3EC", edge=C_OK,
         title_color=C_OK)
    _box(ax, (0.885, 0.20), 0.105, 0.22, "REJECT",
         ["with explicit", "reason code"], face="#FBEEE6", edge=C_HARMFUL,
         title_color=C_HARMFUL)

    def arrow(x0, y0, x1, y1, color=C_INK):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1),
                                     arrowstyle="-|>", mutation_scale=15,
                                     lw=1.6, color=color, zorder=1))
    arrow(0.215, 0.55, 0.275, 0.55)
    arrow(0.510, 0.55, 0.55, 0.55)
    arrow(0.850, 0.62, 0.885, 0.64, color=C_OK)
    arrow(0.850, 0.42, 0.885, 0.33, color=C_HARMFUL)

    fig.text(0.5, 0.02,
             "this work certifies on the Floquet spacetime quotient $\\ker(\\Delta)/B$ "
             "instead of the static stabilizer quotient $S^{\\perp}/S$",
             ha="center", fontsize=9, color=C_MUTE)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.06)
    _save(fig, "fig3_pipeline")


# ---------------------------------------------------------------------------
# Figure 4 -- linear-algebra structure: spy plots + subspace dimensions
# ---------------------------------------------------------------------------
def fig4_structure(data: dict) -> None:
    D, Lam = data["D"], data["Lam"]
    N = data["N"]
    fig = plt.figure(figsize=(11.0, 5.0))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.55, 1.0],
                          height_ratios=[D.shape[0], Lam.shape[0] + 6],
                          hspace=0.38, wspace=0.22)

    witness_cols = [(0, C_BENIGN), (3, C_BENIGN), (9, C_HARMFUL), (18, C_HARMFUL)]

    # ---- (a) spy of Delta ----
    axD = fig.add_subplot(gs[0, 0])
    for c, color in witness_cols:
        axD.axvspan(c - 0.5, c + 0.5, color=color, alpha=0.30, zorder=0)
    axD.imshow(np.where(D > 0, 1.0, np.nan), aspect="auto", cmap="binary",
               vmin=0, vmax=1, interpolation="nearest", zorder=1)
    axD.set_facecolor("white")
    axD.set_title("(a)  detector error model $\\Delta$  "
                  "($16$ detectors $\\times\\ 159$ faults)", fontsize=10.5)
    axD.set_ylabel("detector")
    axD.set_xticklabels([])
    axD.tick_params(labelsize=8)

    # ---- Lambda spy (shares fault axis) ----
    axL = fig.add_subplot(gs[1, 0])
    for c, color in witness_cols:
        axL.axvspan(c - 0.5, c + 0.5, color=color, alpha=0.30, zorder=0)
    axL.imshow(np.where(Lam > 0, 1.0, np.nan), aspect="auto", cmap="binary",
               vmin=0, vmax=1, interpolation="nearest", zorder=1)
    axL.set_title("$\\Lambda$  logical map ($\\bar X,\\bar Z$ rows)", fontsize=10.5)
    axL.set_xlabel("spacetime fault index  (Pauli insertions $0\\!-\\!134$, "
                   "measurement flips $135\\!-\\!158$)")
    axL.set_yticks([0, 1])
    axL.set_yticklabels([r"$\bar X$", r"$\bar Z$"])
    axL.tick_params(labelsize=8)
    # witness legend (shaded columns)
    from matplotlib.patches import Patch
    axL.legend(handles=[
        Patch(facecolor=C_BENIGN, alpha=0.5, label="benign witness (cols 0,3)"),
        Patch(facecolor=C_HARMFUL, alpha=0.5, label=r"harmful witness $\bar X$ (cols 0,9,18)"),
    ], loc="upper center", bbox_to_anchor=(0.5, -0.55), ncol=2,
        frameon=False, fontsize=7.8, handlelength=1.2)

    # ---- (b) nested subspace dimensions ----
    axB = fig.add_subplot(gs[:, 1])
    axB.set_xlim(0, 1)
    axB.set_ylim(0, 1)
    axB.axis("off")
    axB.set_title("(b)  fault-space filtration", fontsize=10.5)

    nest = [
        ("fault space  $\\mathbb{F}_2^{%d}$" % N, "#ECECEC", C_MUTE),
        ("$\\ker\\Delta$  (undetected),  $\\dim %d$" % data["ker_delta"],
         "#DCE7F0", C_BENIGN),
        ("$B=\\ker\\Delta\\cap\\ker\\Lambda$,  $\\dim %d$" % data["rank_Bmax"],
         "#CFE8D6", C_OK),
    ]
    for i, (label, face, edge) in enumerate(nest):
        pad = i * 0.115
        x0, w = 0.04 + pad, 0.92 - 2 * pad
        y0, h = 0.18 + pad, 0.76 - 2 * pad
        axB.add_patch(FancyBboxPatch((x0, y0), w, h,
                                     boxstyle="round,pad=0.005,rounding_size=0.02",
                                     facecolor=face, edgecolor=edge, lw=1.6))
        axB.text(x0 + w / 2, y0 + h - 0.045, label,
                 ha="center", va="top", fontsize=8.8, color=edge)

    axB.annotate(
        "quotient $\\ker(\\Delta)/B$\n$\\dim = %d\\ (=\\bar X,\\bar Z)$"
        % data["quotient"],
        xy=(0.5, 0.265), ha="center", va="center", fontsize=8.8, color=C_HARMFUL,
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=C_HARMFUL, lw=1.2))
    axB.text(0.5, 0.07,
             "soundness:  $\\ker\\Delta \\cap W_{<3} \\subseteq B$",
             ha="center", va="center", fontsize=8.6, color=C_MUTE)

    fig.suptitle("Certified linear-algebra objects over the spacetime fault space",
                 fontsize=13, y=0.99)
    fig.subplots_adjust(left=0.07, right=0.985, top=0.88, bottom=0.12)
    _save(fig, "fig4_structure")


# ---------------------------------------------------------------------------
# Figure 5 -- Theta is load-bearing (time-dependent [[4,1,2]] example)
# ---------------------------------------------------------------------------
def compute_theta_data() -> dict:
    """Derive every fig5 quantity LIVE from the Theta-toy spacetime maps."""
    build = build_theta_toy(periods=1)
    maps = build.maps
    space = build.protocol.space
    Lambda_pauli, _ = blind_maps(maps)
    witness = find_theta_witness(maps)

    lfm_true = LinearFaultMaps(Delta=maps.Delta, Lambda=maps.Lambda_total)
    lfm_blind = LinearFaultMaps(Delta=maps.Delta, Lambda=Lambda_pauli)
    true_d = DistanceEngine.detector_logical_distance(lfm_true).to_dict()["distance"]
    blind_d = DistanceEngine.detector_logical_distance(lfm_blind).to_dict()["distance"]

    layers = []
    for t, layer in enumerate(build.protocol.layers):
        M = np.asarray(layer.measurements, dtype=np.int64)
        paulis = [space.vector_to_pauli_string(M[r].reshape(1, -1))
                  for r in range(M.shape[0])]
        layers.append({"t": t, "paulis": paulis, "ngen": M.shape[0]})
    rank_profile = [S.rank for S in maps.prop.stabs]

    # Self-validation: fail loudly if the construction stops being load-bearing.
    assert true_d < blind_d, "Theta no longer load-bearing (true >= blind)"
    assert not any(witness["delta_syndrome"]), "witness is detected"
    assert not any(witness["lambda_pauli_effect"]), "witness not Pauli-benign"
    assert any(witness["lambda_total_effect"]), "witness not logically harmful"
    assert len(set(rank_profile)) == 1, "ISG rank not constant"

    return {
        "n": space.n, "L": build.L, "k": build.k,
        "layers": layers, "rank_profile": rank_profile,
        "true_d": true_d, "blind_d": blind_d, "witness": witness,
    }


def fig5_theta(td: dict) -> None:
    layers = td["layers"]
    wt = td["witness"]
    free_t = wt["record_layer"]
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.9))
    fig.suptitle("$\\Theta$ is load-bearing: a free measurement record routed "
                 "into the logical frame", fontsize=13, y=0.995)

    # ---- (a) the one-period schedule, free record highlighted ----
    ax = axes[0]
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("(a)  one period of the time-dependent $[[4,1,2]]$ schedule",
                 fontsize=11, pad=2)
    nL = len(layers)
    margin, gap = 0.035, 0.02
    boxw = (1 - 2 * margin - (nL - 1) * gap) / nL
    yb, bh = 0.50, 0.30
    cx_free = None
    for L in layers:
        t = L["t"]
        x = margin + t * (boxw + gap)
        is_alt = L["ngen"] == 1                 # rank-1 alternating 3rd check
        is_free = (t == free_t)
        edge = C_RECORD if is_alt else C_SKY
        face = T_RECORD if is_free else "white"
        ax.add_patch(FancyBboxPatch((x, yb), boxw, bh,
                     boxstyle="round,pad=0.006,rounding_size=0.02",
                     facecolor=face, edgecolor=edge,
                     lw=2.0 if is_free else 1.4, zorder=2))
        ax.text(x + boxw / 2, yb + bh - 0.03, f"$t_{{{t}}}$", ha="center",
                va="top", fontsize=10, fontweight="bold", color=edge, zorder=3)
        ax.text(x + boxw / 2, yb + bh / 2 - 0.03, "\n".join(L["paulis"]),
                ha="center", va="center", fontsize=8.4, family="monospace",
                color=C_INK, zorder=3)
        if is_free:
            cx_free = x + boxw / 2
        if t < nL - 1:
            ax.add_patch(FancyArrowPatch((x + boxw, yb + bh / 2),
                         (x + boxw + gap, yb + bh / 2), arrowstyle="-|>",
                         mutation_scale=9, lw=1.1, color=C_MUTE, zorder=1))
    # Z-bar target + Theta route arrow from the free-record layer
    zx, zy, zw, zh = 0.40, 0.07, 0.20, 0.12
    ax.add_patch(FancyBboxPatch((zx, zy), zw, zh,
                 boxstyle="round,pad=0.006,rounding_size=0.02",
                 facecolor=T_HARMFUL, edgecolor=C_HARMFUL, lw=1.6, zorder=2))
    ax.text(zx + zw / 2, zy + zh / 2, "logical $\\bar Z$", ha="center",
            va="center", fontsize=9.5, color=C_HARMFUL, zorder=3)
    ax.add_patch(FancyArrowPatch((cx_free, yb - 0.01), (zx + zw / 2, zy + zh),
                 arrowstyle="-|>", mutation_scale=13, lw=1.8, color=C_RECORD,
                 connectionstyle="arc3,rad=-0.25", zorder=1))
    ax.text(0.72, 0.265,
            "$M_{%d}=%s$ measured\nalone $\\Rightarrow$ record\nunpinned (free)\n"
            "$\\Rightarrow\\ \\Theta\\neq 0$" % (free_t, wt["record_generator"]),
            ha="center", va="center", fontsize=8.4, color=C_RECORD)
    ax.text(0.5, -0.02,
            "instantaneous-stabilizer rank $R_t=%d$ for all $t$ "
            "($k=%d$ logical qubit)" % (td["rank_profile"][0], td["k"]),
            ha="center", va="center", fontsize=8.6, color=C_MUTE)

    # ---- (b) consequence: distances + witness signature ----
    ax = axes[1]
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("(b)  dropping $\\Theta$ over-certifies the distance",
                 fontsize=11, pad=2)

    def chip(x, w, label, dval, color, tint, mark, note):
        ax.add_patch(FancyBboxPatch((x, 0.66), w, 0.26,
                     boxstyle="round,pad=0.008,rounding_size=0.03",
                     facecolor=tint, edgecolor=color, lw=1.8, zorder=2))
        ax.text(x + w / 2, 0.885, label, ha="center", va="top", fontsize=9.2,
                color=color, fontweight="bold", zorder=3)
        ax.text(x + w / 2, 0.775, f"$d={dval}$", ha="center", va="center",
                fontsize=16, color=color, zorder=3)
        ax.text(x + w / 2, 0.695, f"{mark} {note}", ha="center", va="center",
                fontsize=8.0, color=color, zorder=3)

    chip(0.04, 0.43, "$\\Theta$-aware (true)", td["true_d"], C_OK, T_OK,
         "$\\checkmark$", "correct")
    chip(0.53, 0.43, "$\\Theta$-blind", td["blind_d"], C_HARMFUL, T_HARMFUL,
         "$\\times$", "over-certifies (unsound)")

    ax.add_patch(FancyBboxPatch((0.04, 0.14), 0.92, 0.44,
                 boxstyle="round,pad=0.01,rounding_size=0.02",
                 facecolor=C_PANEL, edgecolor=C_MUTE, lw=1.2, zorder=1))
    lp = "(" + ",".join(str(b) for b in wt["lambda_pauli_effect"]) + ")"
    ltot = "(" + ",".join(str(b) for b in wt["lambda_total_effect"]) + ")"
    ax.text(0.07, 0.53,
            "witness  $e^{*}=$ Mflip@$t_{%d}$  (free $%s$ record, $|e^{*}|=%d$)"
            % (free_t, wt["record_generator"], wt["weight"]),
            ha="left", va="top", fontsize=9.2, color=C_INK, fontweight="bold")
    ax.text(0.085, 0.43, "$\\Delta\\, e^{*}=0$", ha="left", va="top",
            fontsize=9.5, color=C_BENIGN)
    ax.text(0.40, 0.43, "undetected", ha="left", va="top", fontsize=8.6,
            color=C_MUTE)
    ax.text(0.085, 0.34, "$\\Lambda_{\\mathrm{Pauli}}\\, e^{*}=%s$" % lp,
            ha="left", va="top", fontsize=9.5, color=C_BENIGN)
    ax.text(0.40, 0.34, "$\\Theta$-blind sees: benign", ha="left", va="top",
            fontsize=8.6, color=C_MUTE)
    ax.text(0.085, 0.25, "$\\Lambda_{\\mathrm{total}}\\, e^{*}=%s$" % ltot,
            ha="left", va="top", fontsize=9.5, color=C_HARMFUL)
    ax.text(0.40, 0.25, "$\\Theta$-aware sees: flips $\\bar Z$ (harmful)",
            ha="left", va="top", fontsize=8.6, color=C_MUTE)
    ax.text(0.5, 0.025,
            "trusted checker ACCEPTS $d=%d$, REJECTS $d=%d$  "
            "(DISTANCE_COUNTEREXAMPLE)" % (td["true_d"], td["blind_d"]),
            ha="center", va="center", fontsize=8.4, color=C_MUTE)

    fig.subplots_adjust(left=0.02, right=0.98, top=0.88, bottom=0.06, wspace=0.10)
    _save(fig, "fig5_theta")


# ---------------------------------------------------------------------------
# Figure 6 -- Floquet measurement schedule + ISG evolution (both targets)
# ---------------------------------------------------------------------------
def compute_schedule_data() -> dict:
    def ribbon(build, n):
        space = build.protocol.space
        rows = []
        for t, layer in enumerate(build.protocol.layers):
            M = np.asarray(layer.measurements, dtype=np.int64)
            xpart = bool(M[:, :n].any())
            zpart = bool(M[:, n:].any())
            typ = "X" if (xpart and not zpart) else ("Z" if (zpart and not xpart) else "XZ")
            paulis = [space.vector_to_pauli_string(M[r].reshape(1, -1))
                      for r in range(M.shape[0])]
            rows.append({"t": t, "type": typ, "ngen": M.shape[0],
                         "paulis": paulis})
        rp = [S.rank for S in build.prop.stabs]
        theta = bool(np.asarray(build.maps.Theta).any())
        return {"rows": rows, "rank_profile": rp, "theta_nonzero": theta,
                "n": n, "L": build.L}

    bs = ribbon(build_bacon_shor(periods=2), 9)
    th = ribbon(build_theta_toy(periods=1), 4)
    assert not bs["theta_nonzero"], "Bacon-Shor unexpectedly has Theta != 0"
    assert th["theta_nonzero"], "Theta-toy lost its Theta != 0"
    return {"bacon": bs, "theta": th}


def _draw_ribbon(ax, rib, title, subtitle, show_paulis):
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.text(0.0, 0.92, title, ha="left", va="center", fontsize=11,
            fontweight="bold", color=C_INK)
    ax.text(1.0, 0.92, subtitle, ha="right", va="center", fontsize=9,
            color=C_MUTE)
    rows = rib["rows"]
    nL = len(rows)
    margin, gap = 0.02, 0.018
    boxw = (1 - 2 * margin - (nL - 1) * gap) / nL
    yb, bh = 0.28, 0.42
    type_color = {"X": C_BENIGN, "Z": C_TEAL, "XZ": C_SKY}
    for L in rows:
        t = L["t"]
        x = margin + t * (boxw + gap)
        readout = (t == nL - 1)
        col = C_MUTE if readout else type_color.get(L["type"], C_SKY)
        ax.add_patch(FancyBboxPatch((x, yb), boxw, bh,
                     boxstyle="round,pad=0.006,rounding_size=0.02",
                     facecolor="white", edgecolor=col, lw=1.5, zorder=2))
        ax.text(x + boxw / 2, yb + bh - 0.03, f"$t_{{{t}}}$", ha="center",
                va="top", fontsize=9.5, fontweight="bold", color=col, zorder=3)
        if readout:
            body = "readout\n($%s$, %d)" % (L["type"], L["ngen"])
        elif show_paulis:
            body = "\n".join(L["paulis"])
        else:
            body = "$%s$ gauge\n%d checks" % (L["type"], L["ngen"])
        ax.text(x + boxw / 2, yb + bh / 2 - 0.04, body, ha="center",
                va="center", fontsize=8.0,
                family="monospace" if show_paulis else "serif",
                color=C_INK, zorder=3)
        if t < nL - 1:
            ax.add_patch(FancyArrowPatch((x + boxw, yb + bh / 2),
                         (x + boxw + gap, yb + bh / 2), arrowstyle="-|>",
                         mutation_scale=8, lw=1.0, color=C_MUTE, zorder=1))
    rp = rib["rank_profile"]
    rp_str = ",".join(str(r) for r in rp)
    constant = len(set(rp)) == 1
    theta = rib["theta_nonzero"]
    tcol = C_RECORD if theta else C_OK
    tmsg = ("$\\Theta\\neq0$: a record is unpinned (free) and routed into the "
            "logical frame" if theta else
            "$\\Theta=0$: every record is pinned by a detector")
    ax.text(0.0, 0.10,
            "ISG rank $R_t = %s$%s" % (rp_str, "  (constant)" if constant else ""),
            ha="left", va="center", fontsize=8.6, color=C_MUTE)
    ax.text(1.0, 0.10, tmsg, ha="right", va="center", fontsize=8.6, color=tcol)


def fig6_schedule(sd: dict) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(11.0, 6.0))
    fig.suptitle("Floquet measurement schedule and instantaneous-stabilizer "
                 "evolution over the unrolled schedule", fontsize=13, y=0.99)
    bs, th = sd["bacon"], sd["theta"]
    _draw_ribbon(axes[0], bs,
                 "3$\\times$3 Floquet Bacon-Shor  $[[9,1,3]]$",
                 "$n=9$, $L=%d$, time-periodic gauge schedule" % bs["L"],
                 show_paulis=False)
    _draw_ribbon(axes[1], th,
                 "time-dependent toy  $[[4,1,2]]$",
                 "$n=4$, $L=%d$, 3rd check alternates $X_2X_3\\leftrightarrow Z_1Z_2$"
                 % th["L"], show_paulis=True)
    fig.text(0.5, 0.015,
             "the certified object is the spacetime quotient $\\ker(\\Delta)/B$; "
             "$\\Theta$ records when a free measurement outcome must be transported "
             "into the logical frame",
             ha="center", fontsize=8.8, color=C_MUTE)
    fig.subplots_adjust(left=0.04, right=0.97, top=0.90, bottom=0.08, hspace=0.32)
    _save(fig, "fig6_schedule")


# ---------------------------------------------------------------------------
# Figure 7 -- static reduction ker(Delta)/B = S^perp/S on [[5,1,3]]
# ---------------------------------------------------------------------------
def compute_static_data() -> dict:
    cert, meta = make_five_qubit_static_example()
    D = np.asarray(cert.maps.Delta, dtype=np.int64)
    Lam = np.asarray(cert.maps.Lambda, dtype=np.int64)
    B = np.asarray(cert.benign.B, dtype=np.int64)
    N = D.shape[1]
    n = N // 3
    k = Lam.shape[0] // 2
    rank_D = GF2.rank(D)
    ker = N - rank_D
    dimB = GF2.rank(B)
    quotient = ker - dimB
    d = cert.claimed_distance
    direct = meta["direct_static_distance"]

    assert N == 3 * n, "fault basis is not the 3n single-qubit set"
    assert quotient == 2 * k, "quotient dim != 2k (reduction broken)"
    assert d == direct, "certified distance != direct static distance"

    return {"N": N, "n": n, "k": k, "rank_D": rank_D, "ker": ker,
            "dimB": dimB, "quotient": quotient, "d": d}


def fig7_static(sd: dict) -> None:
    n, N = sd["n"], sd["N"]
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.7),
                             gridspec_kw={"width_ratios": [1.0, 1.25]})
    fig.suptitle("Static reduction: the Floquet quotient collapses to "
                 "$S^{\\perp}/S$ on a $[[5,1,3]]$ code", fontsize=13, y=0.99)

    # ---- (a) the 3n single-qubit fault basis ----
    ax = axes[0]
    ax.set_xlim(-0.8, n - 0.2)
    ax.set_ylim(-1.0, 3.0)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("(a)  single-qubit fault basis "
                 "$\\{X_i,Y_i,Z_i\\}$,  $3n=%d$" % N, fontsize=10.5, pad=2)
    rows = [("Z", 0, C_TEAL), ("Y", 1, C_AMBER), ("X", 2, C_BENIGN)]
    for pch, ry, col in rows:
        ax.text(-0.7, ry, f"${pch}_i$", ha="center", va="center",
                fontsize=10, color=col)
        for i in range(n):
            ax.add_patch(Circle((i, ry), 0.30, facecolor="white",
                                edgecolor=col, lw=1.5, zorder=2))
            ax.text(i, ry, pch, ha="center", va="center", fontsize=8.5,
                    color=col, zorder=3)
    for i in range(n):
        ax.text(i, -0.85, f"$q_{{{i+1}}}$", ha="center", va="center",
                fontsize=8.5, color=C_MUTE)
    ax.text((n - 1) / 2, 2.75,
            "each column = one physical qubit", ha="center", va="center",
            fontsize=8.3, color=C_MUTE)

    # ---- (b) filtration + isomorphism + distance ----
    ax = axes[1]
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_title("(b)  fault-space filtration and the static isomorphism",
                 fontsize=10.5, pad=2)
    nest = [
        ("fault space $\\mathbb{F}_2^{%d}$" % N, T_NEUTRAL, C_MUTE),
        ("$\\ker\\Delta$  (undetected),  $\\dim %d$" % sd["ker"], T_BENIGN, C_BENIGN),
        ("$B$  (benign),  $\\dim %d$" % sd["dimB"], T_OK, C_OK),
    ]
    for i, (label, face, edge) in enumerate(nest):
        pad = i * 0.10
        x0, w = 0.05 + pad, 0.62 - 2 * pad
        y0, h = 0.30 + pad, 0.62 - 2 * pad
        ax.add_patch(FancyBboxPatch((x0, y0), w, h,
                     boxstyle="round,pad=0.005,rounding_size=0.02",
                     facecolor=face, edgecolor=edge, lw=1.6))
        ax.text(x0 + w / 2, y0 + h - 0.03, label, ha="center", va="top",
                fontsize=8.8, color=edge)
    ax.annotate(
        "$\\ker(\\Delta)/B$\n$\\dim=%d=2k$" % sd["quotient"],
        xy=(0.36, 0.385), ha="center", va="center", fontsize=8.8,
        color=C_HARMFUL,
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=C_HARMFUL, lw=1.2))
    ax.add_patch(FancyArrowPatch((0.69, 0.55), (0.80, 0.55), arrowstyle="-|>",
                 mutation_scale=14, lw=1.8, color=C_INK))
    ax.text(0.745, 0.60, "$\\cong$", ha="center", va="center", fontsize=13,
            color=C_INK)
    ax.add_patch(FancyBboxPatch((0.80, 0.42), 0.18, 0.26,
                 boxstyle="round,pad=0.008,rounding_size=0.03",
                 facecolor=T_HARMFUL, edgecolor=C_HARMFUL, lw=1.6))
    ax.text(0.89, 0.605, "$S^{\\perp}/S$", ha="center", va="center",
            fontsize=11, color=C_HARMFUL)
    ax.text(0.89, 0.49, "$\\dim 2k$", ha="center", va="center", fontsize=8.6,
            color=C_HARMFUL)
    ax.text(0.5, 0.13,
            "$d_{\\mathrm{cert}} = d(S) = %d$  "
            "(certified distance $=$ static code distance)" % sd["d"],
            ha="center", va="center", fontsize=9.5, color=C_OK,
            bbox=dict(boxstyle="round,pad=0.3", fc=T_OK, ec=C_OK, lw=1.2))

    fig.subplots_adjust(left=0.03, right=0.98, top=0.88, bottom=0.06, wspace=0.06)
    _save(fig, "fig7_static")


# ---------------------------------------------------------------------------
# Rendered console panels (repo-only "screenshots"; PNG only)
# ---------------------------------------------------------------------------
def panel_ci() -> None:
    """Terminal-style render of a passing run_all.py CI run.

    The step labels are imported live from run_all.STEPS (single source of
    truth), so the panel can never drift from the actual suite. It depicts a
    passing run; run_all.py itself is the authoritative gate (nonzero exit on
    any failure).
    """
    from run_all import STEPS  # single source of truth for the ordered steps

    lines = [("$ python run_all.py", TERM_ACCENT), ("", None)]
    for title, _fn in STEPS:
        lines.append((f"  [OK] {title}", TERM_OK))
    lines.append(("", None))
    lines.append(("============================ SUMMARY ============================", TERM_DIM))
    lines.append(("ALL STEPS PASSED", TERM_OK))
    fig, ax = plt.subplots(figsize=(8.6, 4.6))
    _terminal_panel(ax, lines, title="run_all.py  —  full suite + CI (passing run)")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
    _save(fig, "panel_ci", png_only=True)


def panel_verify() -> None:
    """Terminal-style render of a trusted-checker ACCEPT, from the committed bundle."""
    import json
    repo = os.path.dirname(HERE)
    with open(os.path.join(repo, "test_results", "bacon_shor_floquet.json")) as f:
        bj = json.load(f)
    v = bj["verifier"]
    r = v["results"]
    s = bj["summary"]
    bf = r["bad_fault_check"]
    drat = r.get("bad_fault_drat") or {}
    accepted = v["accepted"]
    d = bf["distance"]
    lines = [
        ("$ python bacon_shor_floquet.py   # untrusted cert -> trusted checker",
         TERM_ACCENT),
        ("", None),
        (f"target  bacon_shor_floquet   n={s['n']}  L={s['L']}  "
         f"N={s['N_faults']} faults  ({s['n_detectors']} detectors)", TERM_FG),
        ("", None),
        (f"  re-derive  Delta,Lambda  from schedule .......... maps_verified: "
         f"{r['maps_verified']}", TERM_FG),
        ("  benign soundness   B subset of kerD cap kerL ..... OK", TERM_FG),
        (f"  bad-fault search   kerD cap W_<{d} subset of B ... UNSAT "
         f"({bf['checked_patterns']} patterns)", TERM_FG),
        (f"  DRAT proof         drat-trim re-check ............ "
         f"{drat.get('status', 'UNAVAILABLE')}", TERM_FG),
        (f"                     ({drat.get('n_vars','?')} vars, "
         f"{drat.get('n_clauses','?')} clauses)", TERM_DIM),
        ("", None),
        ("----------------------------------------------------------------", TERM_DIM),
        (f"  VERIFIER: {'ACCEPT' if accepted else 'REJECT'}      "
         f"certified distance  d = {d}", TERM_OK if accepted else TERM_BAD),
    ]
    fig, ax = plt.subplots(figsize=(9.0, 4.2))
    _terminal_panel(ax, lines, title="trusted checker  —  Bacon-Shor ACCEPT")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
    _save(fig, "panel_verify", png_only=True)


# ---------------------------------------------------------------------------
def main() -> int:
    print("Computing certificate data (Bacon-Shor 3x3) ...")
    data = compute_data()
    print(f"  N={data['N']} faults, ker(Delta)={data['ker_delta']}, "
          f"B_max={data['rank_Bmax']}, quotient={data['quotient']}")
    print(f"  spectrum (w, benign, harmful): {data['spectrum']}")
    print("Rendering figures ...")
    fig1_propagation(data)
    fig2_spectrum(data)
    fig3_pipeline(data)
    fig4_structure(data)

    print("Computing Theta-toy data (time-dependent [[4,1,2]]) ...")
    tdata = compute_theta_data()
    print(f"  true_d={tdata['true_d']} < blind_d={tdata['blind_d']} "
          f"(Theta load-bearing), rank_profile={tdata['rank_profile']}")
    fig5_theta(tdata)

    print("Computing schedule data (both targets) ...")
    sdata = compute_schedule_data()
    print(f"  Bacon-Shor ISG={sdata['bacon']['rank_profile']} "
          f"(Theta={sdata['bacon']['theta_nonzero']}); "
          f"Theta-toy ISG={sdata['theta']['rank_profile']} "
          f"(Theta={sdata['theta']['theta_nonzero']})")
    fig6_schedule(sdata)

    print("Computing static-reduction data ([[5,1,3]]) ...")
    stdata = compute_static_data()
    print(f"  N={stdata['N']}, ker(Delta)={stdata['ker']}, B={stdata['dimB']}, "
          f"quotient={stdata['quotient']}=2k, d={stdata['d']}")
    fig7_static(stdata)

    print("Rendering console panels (repo-only PNGs) ...")
    panel_ci()
    panel_verify()
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
