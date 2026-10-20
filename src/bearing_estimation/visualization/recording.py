"""Signal-level inspection figures from saved numerical evidence."""

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_inspection(report, rows, evidence, output):
    fig, axes = plt.subplots(3, 1, figsize=(12, 9), constrained_layout=True)
    start, end = report["aligned_playback_window_candidate_s"]
    bg_start, bg_end = report["background_interval_s"]
    times = evidence["envelope_time_s"]
    recorded = evidence["recorded_band_envelope"]
    reference = evidence["reference_band_envelope"]
    hop_s = report["alignment_envelope_hop_s"]
    axes[0].plot(times, 20 * np.log10(np.maximum(recorded, 1e-12)), linewidth=0.8)
    axes[0].axvspan(start, end, color="tab:blue", alpha=0.15, label="Aligned playback candidate")
    axes[0].axvspan(bg_start, bg_end, color="grey", alpha=0.2, label="Selected background")
    axes[0].set(xlabel="Recording time (s)", ylabel="Band RMS (dBFS)")
    axes[0].legend(loc="upper right")
    block = round(start / hop_s)
    excerpt = recorded[block : block + len(reference)]
    relative = (np.arange(len(reference)) + 0.5) * hop_s
    axes[1].plot(relative, reference / reference.max(), label="Reference")
    axes[1].plot(relative, excerpt / max(excerpt.max(), 1e-12), label="Recording", alpha=0.75)
    axes[1].set(
        xlabel="Time within playback candidate (s)",
        ylabel="Envelope / own peak",
        title=f"Coarse envelope alignment: Pearson r = {report['alignment_pearson']:.3f}",
    )
    axes[1].legend()
    axes[2].bar(
        [row["usb_channel_one_based"] for row in rows],
        [row["band_power_contrast_db"] for row in rows],
        color="tab:blue",
    )
    axes[2].set(
        xlabel="USB channel (1-based; physical positions unverified)",
        ylabel="Playback/background power (dB)",
        title="Power contrast includes background; not isolated clean-speech SNR",
        xticks=[row["usb_channel_one_based"] for row in rows],
    )
    low, high = report["band_hz"]
    fig.suptitle(f"Recorded-WAV acquisition inspection | {low:g}-{high:g} Hz | No bearing score")
    fig.savefig(output, dpi=160)
    plt.close(fig)
