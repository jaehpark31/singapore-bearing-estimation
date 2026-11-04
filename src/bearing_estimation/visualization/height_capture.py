"""Plot retained height capture estimates without recomputing bearings."""

import numpy as np
from matplotlib.ticker import MaxNLocator
from bearing_estimation.visualization.style import configure_style, plt


def plot_capture(summaries, data, plan, output):
    nominal = plan["takes"][0]["nominal_azimuth_deg"]
    distance = plan["takes"][0]["horizontal_distance_m"]
    heights = sorted({float(row["planned_height_offset_m"]) for row in summaries})
    repeats = sorted({int(row["repeat"]) for row in summaries})
    active_count = int(next(iter(data.values()))[2].sum())
    configure_style()
    colors = ["#007C91", "#B75726", "#7954A2"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), sharex=True)
    panels = [
        (
            "active_mean_offset_from_nominal_deg",
            f"Mean direction offset [deg]\n(relative to nominal {nominal:g} deg)",
        ),
        ("active_circular_std_deg", "Within-take circular\nstandard deviation [deg]"),
        (
            "delta_mean_direction_deg",
            "Mean direction change [deg]\n(relative to same-repeat height 0 m)",
        ),
        ("adjacent_jump_over_15deg_count", "Adjacent active-frame jumps\n>15 deg [count]"),
    ]
    for ax, (field, label) in zip(axes.flat, panels):
        for repeat, color in zip(repeats, colors):
            rows = sorted(
                [r for r in summaries if int(r["repeat"]) == repeat],
                key=lambda r: float(r["planned_height_offset_m"]),
            )
            ax.plot(
                [float(r["planned_height_offset_m"]) for r in rows],
                [float(r[field]) for r in rows],
                "o-",
                color=color,
                label=f"Repeat {repeat}",
                lw=1.5,
                alpha=0.85,
            )
        ax.set_ylabel(label)
        ax.set_xticks(heights)
        ax.grid(alpha=0.2)
        if field in ("active_mean_offset_from_nominal_deg", "delta_mean_direction_deg"):
            ax.axhline(0, color="#777777", lw=0.8, ls="--")
        else:
            ax.set_ylim(bottom=-0.1)
        if field.endswith("_count"):
            ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    axes[0, 0].legend(frameon=False)
    for ax in axes[-1]:
        ax.set_xlabel("Planned source height relative to array [m]")
    fig.suptitle(
        f"Height capture | horizontal range {distance:g} m, nominal azimuth {nominal:g} deg\nPRA SRP-PHAT, 300-4000 Hz, full source-active interval ({active_count} frames per take)",
        fontsize=12,
    )
    fig.text(
        0.5,
        0.015,
        f"{len(repeats)} repositioned takes per height; lines join repeats. Nominal deviations, not calibrated accuracy. No confidence intervals.",
        ha="center",
        fontsize=9,
    )
    fig.tight_layout(rect=[0, 0.045, 1, 0.92])
    fig.savefig(output / "height_take_comparison.png", dpi=170)
    plt.close(fig)

    all_offsets = np.concatenate(
        [((angles[active] - nominal + 180) % 360 - 180) for times, angles, active in data.values()]
    )
    limits = (min(float(all_offsets.min()), 0) - 2, max(float(all_offsets.max()), 0) + 2)
    fig, axes = plt.subplots(
        len(heights), 1, figsize=(12, max(4, 2.67 * len(heights))), sharex=True, sharey=True
    )
    axes = np.atleast_1d(axes)
    for ax, height in zip(axes, heights):
        for repeat, color in zip(repeats, colors):
            row = next(
                r
                for r in summaries
                if int(r["repeat"]) == repeat and float(r["planned_height_offset_m"]) == height
            )
            times, angles, active = data[row["take_id"]]
            offsets = (angles - nominal + 180) % 360 - 180
            offsets[~active] = np.nan
            ax.plot(
                times,
                offsets,
                ".-",
                color=color,
                ms=2,
                lw=0.7,
                alpha=0.75,
                label=f"Repeat {repeat}",
            )
        ax.axhline(0, color="#555555", lw=0.8, ls="--")
        ax.set_title(f"Relative height {height:g} m", loc="left", fontsize=11)
        ax.set_ylabel(f"Offset from {nominal:g} deg [deg]")
        ax.set_ylim(*limits)
        ax.grid(alpha=0.2)
    axes[0].legend(ncol=3, frameon=False, loc="upper right")
    axes[-1].set_xlabel("Canonical source frame-centre time [s] (includes 2 s leading padding)")
    fig.suptitle(
        f"Source-aligned active-frame bearing estimates | {len(summaries)} takes\nInactive frames omitted; no smoothing; same vertical scale in all panels",
        fontsize=12,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(output / "source_aligned_bearings.png", dpi=170)
    plt.close(fig)
