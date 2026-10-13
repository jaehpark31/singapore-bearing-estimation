"""Consistent scientific labels, colors, angular wraps and headless output."""

from __future__ import annotations
from bearing_estimation.evaluation.maps import normalized_maps as normalized_maps
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

COLORS = {"baseline": "#173149", "pra": "#775EAF", "mel_hard": "#DE794B", "mel_soft": "#087F8C"}
LABELS = {
    "baseline": "Custom SRP-PHAT",
    "pra": "PRA SRP-PHAT",
    "mel_hard": "Mel hard",
    "mel_soft": "Mel soft",
}


def configure_style():
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "figure.facecolor": "white",
            "savefig.facecolor": "white",
        }
    )


def break_wrap(values):
    result = np.asarray(values, dtype=float).copy()
    result[np.flatnonzero(np.abs(np.diff(result)) > 180) + 1] = np.nan
    return result


def shade_inactive(ax, times, active):
    if len(times) < 2:
        return
    edges = np.r_[
        times[0] - (times[1] - times[0]) / 2,
        (times[:-1] + times[1:]) / 2,
        times[-1] + (times[-1] - times[-2]) / 2,
    ]
    for i, flag in enumerate(active):
        if not flag:
            ax.axvspan(edges[i], edges[i + 1], color="#D5DDE2", alpha=0.3, lw=0)


def cell_edges(values):
    values = np.asarray(values)
    if len(values) < 2:
        raise ValueError("At least two samples are required for a heatmap")
    return np.r_[
        values[0] - (values[1] - values[0]) / 2,
        (values[1:] + values[:-1]) / 2,
        values[-1] + (values[-1] - values[-2]) / 2,
    ]
