#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
figures/floquet_style.py

Single source of truth for the visual language of every figure and panel in the
proof-carrying Floquet QEC artifact. Importing this module installs the paper-grade
Matplotlib rcParams and exposes the colourblind-safe (Wong) palette plus the shared
drawing/serialisation helpers (``_save``, ``_box``, ``_terminal_panel``).

Keeping the palette and typography here means the four original Bacon-Shor figures,
the three new figures (Theta-toy, Floquet schedule, static reduction), and the two
rendered console panels are guaranteed to look like one coherent family.
"""

from __future__ import annotations

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

# ---------------------------------------------------------------------------
# Output directory: this module lives in figures/, every artifact lands beside it.
# ---------------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Palette -- Wong colourblind-safe set, with fixed semantic roles.
# ---------------------------------------------------------------------------
C_BENIGN = "#0072B2"    # blue        -- undetected & harmless (e in B)
C_HARMFUL = "#D55E00"   # vermillion  -- undetected & harmful  (e not in B)
C_OK = "#1B7F4B"        # green       -- trusted checker / ACCEPT
C_RECORD = "#CC79A7"    # reddish purple -- free measurement record / Theta route
C_SKY = "#56B4E9"       # sky blue    -- time axis / schedule
C_AMBER = "#E69F00"     # amber       -- highlight / load-bearing callout
C_TEAL = "#009E73"      # bluish green -- secondary structure

C_INK = "#222222"
C_MUTE = "#6E6E6E"
C_GRIDLINE = "#C7C7C7"
C_PANEL = "#F4F4F4"

# Soft tints for filled boxes (kept consistent across figures).
T_BENIGN = "#DCE7F0"
T_HARMFUL = "#FBEEE6"
T_OK = "#EAF3EC"
T_RECORD = "#F4E3EE"
T_NEUTRAL = "#ECECEC"

# Terminal-panel colours (dark console look for the rendered "screenshots").
TERM_BG = "#1B1E23"
TERM_FG = "#E6E6E6"
TERM_DIM = "#9AA0A6"
TERM_OK = "#5BD18B"
TERM_BAD = "#FF7B6B"
TERM_ACCENT = "#5CB8E6"


def apply_style() -> None:
    """Install the paper-grade rcParams (idempotent; called on import)."""
    plt.rcParams.update({
        "figure.dpi": 120,
        "savefig.dpi": 240,
        "savefig.bbox": "tight",
        "font.family": "serif",
        "font.size": 11,
        "mathtext.fontset": "cm",
        "axes.edgecolor": C_INK,
        "axes.labelcolor": C_INK,
        "text.color": C_INK,
        "xtick.color": C_INK,
        "ytick.color": C_INK,
    })


apply_style()


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------
def _save(fig, name: str, *, png_only: bool = False) -> None:
    """Write a figure as vector PDF (+ PNG) into figures/. Panels pass png_only."""
    exts = ("png",) if png_only else ("pdf", "png")
    for ext in exts:
        fig.savefig(os.path.join(HERE, f"{name}.{ext}"))
    plt.close(fig)
    written = ", ".join(f"figures/{name}.{e}" for e in exts)
    print(f"  wrote {written}")


def _box(ax, xy, w, h, title, lines, face, edge, title_color=None,
         title_size=10.5, body_size=8.5):
    """A rounded titled text box in axis coordinates (used by the flow figures)."""
    x, y = xy
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.012,rounding_size=0.02",
                                facecolor=face, edgecolor=edge, lw=1.5, zorder=2))
    ax.text(x + w / 2, y + h - 0.045, title, ha="center", va="top",
            fontsize=title_size, fontweight="bold",
            color=title_color or C_INK, zorder=3)
    if lines:
        ax.text(x + 0.022, y + h - 0.135, "\n".join(lines), ha="left", va="top",
                fontsize=body_size, color=C_INK, zorder=3, linespacing=1.5)


def _terminal_panel(ax, lines, *, title=None):
    """Render a dark console-style panel of (text, colour) lines into a full axis.

    ``lines`` is a list of (text, colour) tuples; colour None -> TERM_FG. The axis
    is cleared and given the terminal background; text is monospaced.
    """
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.add_patch(FancyBboxPatch((0.0, 0.0), 1.0, 1.0,
                                boxstyle="round,pad=0.0,rounding_size=0.018",
                                facecolor=TERM_BG, edgecolor="#3A3F47", lw=1.4,
                                zorder=0, clip_on=False))
    # title bar with the three "traffic light" dots
    if title is not None:
        for i, dot in enumerate(("#FF5F56", "#FFBD2E", "#27C93F")):
            ax.add_patch(plt.matplotlib.patches.Circle(
                (0.028 + i * 0.026, 0.955), 0.009, color=dot, zorder=2))
        ax.text(0.5, 0.955, title, ha="center", va="center",
                color=TERM_DIM, fontsize=8.5, family="monospace", zorder=2)
        y = 0.90
    else:
        y = 0.95
    dy = 0.86 / max(len(lines), 1)
    dy = min(dy, 0.052)
    for text, colour in lines:
        ax.text(0.035, y, text, ha="left", va="top", family="monospace",
                fontsize=8.2, color=colour or TERM_FG, zorder=2)
        y -= dy
