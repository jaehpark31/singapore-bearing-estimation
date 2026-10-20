"""Fixed-pose comparison figures from saved numerical evidence."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def plot_comparison(
    results,
    reference,
    rate,
    frequency,
    reference_psd,
    background_psd,
    background_trace,
    expected_delay,
    truth,
    output,
):
    fig, axes = plt.subplots(3, 2, figsize=(15, 12), constrained_layout=True)
    colors = ["#775eaf", "#087f8c", "#b76c27", "#4169b0"]
    for index, item in enumerate(results):
        times = np.array([row["source_center_s"] for row in item["rows"]])
        angle = np.array([row["estimated_deg"] for row in item["rows"]])
        active = np.array([row["reference_active"] for row in item["rows"]])
        signed = (angle - truth + 180) % 360 - 180
        axes[0, 0].scatter(
            times[active],
            signed[active],
            s=7,
            label=item["label"],
            color=colors[index % len(colors)],
            alpha=0.7,
        )
        axes[2, 0].plot(
            np.arange(1, len(item["delays"]) + 1),
            item["delays"],
            ".-",
            label=item["label"],
            color=colors[index % len(colors)],
        )
    axes[0, 0].axhline(0, color="black", linewidth=0.8)
    axes[0, 0].set(
        xlabel="Canonical source frame-centre time (s)",
        ylabel="Signed azimuth deviation from reported truth (deg)",
        ylim=(-185, 185),
        title="Raw PRA frames without temporal averaging; source-active display only",
    )
    axes[0, 0].legend(fontsize=8)
    for ax, item in zip([axes[0, 1], axes[1, 0]], results[:2]):
        grid = (item["grid"] - truth + 180) % 360 - 180
        order = np.argsort(grid)
        scores = item["scores"]
        normalized = (scores - scores.min(axis=1, keepdims=True)) / np.maximum(
            np.ptp(scores, axis=1, keepdims=True), 1e-12
        )
        active = np.array([row["reference_active"] for row in item["rows"]])
        image = np.ma.masked_where(np.broadcast_to(~active[:, None], normalized.shape), normalized)
        times = [row["source_center_s"] for row in item["rows"]]
        ax.pcolormesh(
            times, grid[order], image[:, order].T, shading="nearest", vmin=0, vmax=1, cmap="viridis"
        )
        ax.set(
            xlabel="Canonical source frame-centre time (s)",
            ylabel="Candidate relative to reported truth (deg)",
            title=item["label"] + ": SRP map / frame range (not probability)",
        )
    band = (frequency >= 300) & (frequency <= 4000)
    df = frequency[1] - frequency[0]

    def shape(psd):
        average = psd.mean(axis=1)
        return 10 * np.log10(
            np.maximum(average / max(float(average[band].sum() * df), 1e-24), 1e-24)
        )

    axes[1, 1].plot(
        frequency, shape(reference_psd), label="Canonical input", color="grey", linewidth=1
    )
    for index, item in enumerate(results):
        axes[1, 1].plot(
            frequency,
            shape(item["psd"]),
            label=item["label"],
            linewidth=1,
            color=colors[index % len(colors)],
        )
    axes[1, 1].set(
        xlim=(200, 5000),
        ylim=(-100, -10),
        xlabel="Frequency (Hz)",
        ylabel="PSD / own 300-4000 Hz power (dB/Hz)",
        title="Spectral shape; overall level removed for display only",
    )
    axes[1, 1].legend(fontsize=8)
    axes[2, 0].plot(
        np.arange(1, len(expected_delay) + 1),
        expected_delay,
        "k--",
        label="Geometric direct-path delay",
    )
    axes[2, 0].set(
        xlabel="USB channel (reference USB1)",
        ylabel="Relative delay (samples at 48 kHz)",
        title="Observed GCC-PHAT peaks; positive means later than USB1",
    )
    axes[2, 0].legend(fontsize=8)
    axes[2, 1].plot(background_trace["time_s"], background_trace["band_rms_dbfs"], linewidth=0.8)
    axes[2, 1].set(
        xlabel="Separate background recording time (s)",
        ylabel="300-4000 Hz block RMS (dBFS)",
        title="Entire measured background; 10 ms blocks, mean channel power",
    )
    fig.suptitle(
        "Fixed-pose pilot | raw PRA, no time averaging | reported truth uncertainty unquantified | frames are not independent repeats",
        fontsize=12,
    )
    fig.savefig(output, dpi=150)
    plt.close(fig)
