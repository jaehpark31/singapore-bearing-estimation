"""Readable collection-level figures and existing offline 3D playback from saved evidence."""

import json
from importlib.resources import files
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from bearing_estimation.io.recordings import load_recorded_bearings
from bearing_estimation.io.tables import read_csv
from bearing_estimation.io.analysis_layout import NAMES as F, FIGURES, band_folder
from bearing_estimation.visualization.hardware_replay import replay_payload


def plot_dataset(output, conditions, dataset, figure_directory=None):
    destination = figure_directory or output / "figures"
    destination.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(4, 2, figsize=(14, 13), constrained_layout=True)
    fig_maps, map_axes = plt.subplots(4, 2, figsize=(14, 13), constrained_layout=True)
    fig_align, align_axes = plt.subplots(4, 2, figsize=(14, 12), constrained_layout=True)
    spectra, delays = plt.subplots(1, 2, figsize=(15, 5), constrained_layout=True)
    band_means, band_spreads = [], []
    for index, c in enumerate(conditions):
        folder = output / F["conditions"] / c["id"]
        rows = read_csv(folder / band_folder("broadband") / F["frames"])
        times = np.array([float(r["source_center_s"]) for r in rows])
        angles = (np.array([float(r["estimated_deg"]) for r in rows]) + 180) % 360 - 180
        active = np.array([r["reference_active"] == "True" for r in rows])
        title = c["id"] + " | " + c["label"]
        ax = axes.flat[index]
        ax.scatter(times[~active], angles[~active], s=3, color="#bbb", alpha=0.4)
        ax.scatter(times[active], angles[active], s=7, color="#6351a2")
        ax.axhline(0, color="#138c82", linestyle="--", linewidth=0.8)
        ax.set(
            title=title,
            ylim=(-185, 185),
            yticks=[-180, -90, 0, 90, 180],
            ylabel="Azimuth vs nominal front (deg)",
            xlabel="Canonical source time (s)",
        )
        with np.load(folder / band_folder("broadband") / F["scores"]) as data:
            grid = (data["grid_deg"] + 180) % 360 - 180
            scores = data["scores"]
        order = np.argsort(grid)
        normalized = (scores - scores.min(axis=1, keepdims=True)) / np.maximum(
            np.ptp(scores, axis=1, keepdims=True), 1e-12
        )
        image = np.ma.masked_where(np.broadcast_to(~active[:, None], scores.shape), normalized)
        map_axes.flat[index].pcolormesh(
            times, grid[order], image[:, order].T, shading="nearest", vmin=0, vmax=1, cmap="viridis"
        )
        map_axes.flat[index].set(
            title=title,
            xlabel="Canonical source time (s)",
            ylabel="Candidate azimuth (deg)",
            ylim=(-180, 180),
        )
        alignment = json.loads((folder / F["alignment"]).read_text())
        with np.load(folder / F["alignment_evidence"]) as data:
            t, env = data["envelope_time_s"], data["recorded_band_envelope"]
            ref = data["reference_band_envelope"]
            ax = align_axes.flat[index]
            ax.plot(
                t,
                env / max(float(env.max()), 1e-20),
                color="#6351a2",
                lw=0.8,
                label="Recording, normalized envelope",
            )
            ax.plot(
                (np.arange(len(ref)) + 0.5) * 0.01 + alignment["first"] / 48000,
                ref / max(float(ref.max()), 1e-20),
                color="#148c82",
                lw=0.8,
                label="Aligned source, normalized envelope",
            )
            ax.axvspan(
                alignment["first"] / 48000, alignment["last"] / 48000, color="#148c82", alpha=0.07
            )
            ax.set(
                title=title + f" | envelope r={alignment['pearson']:.3f}",
                xlabel="Recording time (s)",
                ylabel="Envelope / own peak",
                ylim=(0, 1.1),
            )
        with np.load(folder / F["signal"]) as data:
            f, psd = data["frequencies_hz"], data["psd"].mean(axis=1)
            band = (f >= 300) & (f <= 4000)
            shape = 10 * np.log10(
                np.maximum(psd / max(float(psd[band].sum() * (f[1] - f[0])), 1e-24), 1e-24)
            )
            delays[0].plot(f, shape, label=c["id"], lw=0.8)
            delays[1].plot(
                np.arange(1, 17),
                data["observed_relative_delay_samples"],
                ".-",
                label=c["id"],
                lw=0.8,
            )
        summaries = [
            json.loads((folder / band_folder(name) / F["band_summary"]).read_text())
            for name in ("broadband", "low", "mid", "high")
        ]
        band_means.append([s["nominal_deviation_mae_deg"] for s in summaries])
        band_spreads.append([s["active_circular_std_deg"] for s in summaries])
    for ax in axes.flat[len(conditions) :]:
        ax.set_visible(False)
    for ax in map_axes.flat[len(conditions) :]:
        ax.set_visible(False)
    for ax in align_axes.flat[len(conditions) :]:
        ax.set_visible(False)
    fig.suptitle("Raw PRA, 300-4000 Hz | no smoothing | corner: NOMINAL front, not exact truth")
    fig.savefig(destination / FIGURES["tracks"], dpi=150)
    plt.close(fig)
    fig_maps.suptitle("SRP score maps / frame range (not probability) | source-active display")
    fig_maps.savefig(destination / FIGURES["maps"], dpi=150)
    plt.close(fig_maps)
    fig_align.suptitle(
        "Alignment review | 10 ms RMS envelopes | independently peak-normalized for display"
    )
    align_axes.flat[0].legend(fontsize=7)
    fig_align.savefig(destination / FIGURES["alignment"], dpi=150)
    plt.close(fig_align)
    delays[0].set(
        xlim=(200, 5000),
        ylim=(-80, -10),
        xlabel="Frequency (Hz)",
        ylabel="PSD / own 300-4000 Hz power (dB/Hz)",
        title="Spectral shape, overall level removed",
    )
    delays[1].set(
        xlabel="USB channel, reference USB1",
        ylabel="Observed delay (samples, 48 kHz)",
        title="GCC-PHAT peaks, spacing-limited; no direction used to select peaks",
    )
    for ax in delays:
        ax.legend(ncol=2, fontsize=8)
    spectra.savefig(destination / FIGURES["signal"], dpi=150)
    plt.close(spectra)
    heat, axs = plt.subplots(1, 2, figsize=(12, 6), constrained_layout=True)
    for ax, matrix, label in zip(
        axs,
        (band_means, band_spreads),
        ("Mean deviation from NOMINAL front (deg)", "Circular standard deviation (deg)"),
    ):
        matrix = np.asarray([[np.nan if x is None else x for x in row] for row in matrix])
        im = ax.imshow(matrix, aspect="auto", cmap="magma", vmin=0)
        ax.set(
            xticks=range(4),
            xticklabels=["0.3-4", "0.3-1", "1-2", "2-4"],
            yticks=range(len(conditions)),
            yticklabels=[c["id"] for c in conditions],
            xlabel="PRA frequency band (kHz)",
            title=label,
        )
        for i in range(matrix.shape[0]):
            for j in range(4):
                value = matrix[i, j]
                ax.text(
                    j,
                    i,
                    f"{value:.1f}" if np.isfinite(value) else "unreviewed",
                    ha="center",
                    va="center",
                    color="black"
                    if np.isfinite(value) and value > np.nanmax(matrix) * 0.6
                    else "white",
                    fontsize=9,
                )
        heat.colorbar(im, ax=ax, shrink=0.8)
    heat.suptitle(
        "Exploratory subbands | SAME broadband alignment and source-active frames | one take each"
    )
    heat.savefig(destination / FIGURES["bands"], dpi=150)
    plt.close(heat)


def write_dataset_replay(output, conditions):
    payload = [
        replay_payload(
            load_recorded_bearings(output / F["conditions"] / c["id"] / band_folder("broadband"))
        )
        for c in conditions
    ]
    template = (
        files("bearing_estimation.visualization").joinpath("hardware_replay.html").read_text()
    )
    data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    (output / F["replay"]).write_text(template.replace("__RUN_DATA_JSON__", data))
