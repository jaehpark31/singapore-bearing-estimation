"""Physical-label/USB level matrix and per-recording alignment review figures."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def plot_channel_mapping(probes, levels, traces, output):
    matrix = np.full((16, 16), np.nan)
    for row, channel_levels in zip(probes, levels):
        matrix[row["physical_mic_label"] - 1] = channel_levels - channel_levels.max()
    fig, ax = plt.subplots(figsize=(10, 9), constrained_layout=True)
    cmap = plt.get_cmap("viridis").copy()
    cmap.set_bad("lightgrey")
    graphic = ax.imshow(matrix, vmin=-40, vmax=0, cmap=cmap)
    for row in probes:
        y, x = row["physical_mic_label"] - 1, row["dominant_usb_channel_one_based"] - 1
        ax.text(x, y, str(x + 1), ha="center", va="center", color="black", weight="bold")
    ax.set(
        xticks=np.arange(16),
        xticklabels=np.arange(1, 17),
        yticks=np.arange(16),
        yticklabels=np.arange(1, 17),
        xlabel="Observed USB channel (1-based)",
        ylabel="User-labelled physical MIC position",
        title="Near-source probes: band RMS relative to each row maximum\nIndependent row winners; no forced permutation, no bearing accuracy score",
    )
    fig.colorbar(graphic, ax=ax, label="Relative band RMS (dB)")
    fig.savefig(output / "channel_matrix.png", dpi=150)
    plt.close(fig)

    layout = ((8, 7, 10, 9), (6, 5, 12, 11), (4, 3, 14, 13), (2, 1, 16, 15))
    by_label = {row["physical_mic_label"]: (row, trace) for row, trace in zip(probes, traces)}
    fig, axes = plt.subplots(4, 4, figsize=(16, 12), constrained_layout=True)
    for label, ax in zip(np.array(layout).ravel(), axes.ravel()):
        if label not in by_label:
            ax.set_title(f"MIC {label}: missing", color="red")
            continue
        row, trace = by_label[label]
        envelope = trace["recorded_band_envelope"]
        reference = trace["reference_band_envelope"]
        ax.plot(
            trace["envelope_time_s"],
            envelope / max(envelope.max(), 1e-12),
            linewidth=0.8,
            label="Recording",
        )
        ax.plot(
            row["playback_interval_s"][0] + (np.arange(len(reference)) + 0.5) * 0.01,
            reference / max(reference.max(), 1e-12),
            linewidth=0.8,
            alpha=0.65,
            label="Reference",
        )
        ax.axvspan(*row["background_interval_s"], color="grey", alpha=0.15)
        ax.set_title(
            f"MIC {label} -> USB {row['dominant_usb_channel_one_based']} | r={row['alignment_pearson']:.2f}\ngap={row['top_two_margin_db']:.1f} dB"
            + (" | partial" if "partial_reference_requires_review" in row["review_flags"] else ""),
            fontsize=10,
            color="darkorange" if row["review_flags"] else "black",
        )
        ax.set(xlabel="Recording time (s)", ylabel="Envelope / own peak", ylim=(-0.05, 1.05))
    axes[0, 0].legend(fontsize=8)
    fig.suptitle(
        "Physical layout: front at top, USB at bottom | grey: selected background | partial spans need review"
    )
    fig.savefig(output / "alignment_overview.png", dpi=130)
    plt.close(fig)
