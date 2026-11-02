"""Height sensitivity figures drawn only from saved numerical evidence."""

import numpy as np
from bearing_estimation.visualization.style import configure_style
import matplotlib.pyplot as plt
from matplotlib.text import Text
from bearing_estimation.evaluation.maps import normalized_maps


def sensitivity_curves(manifest, rows, output):
    configure_style()
    scenes = [s["name"] for s in manifest["config"]["scenes"]]
    models = [m["name"] for m in manifest["config"]["models"]]
    heights = sorted(manifest["config"]["height_offsets_m"])
    fig, axes = plt.subplots(
        len(scenes),
        len(models),
        figsize=(4 * len(models), 3.5 * len(scenes)),
        squeeze=False,
        constrained_layout=True,
    )
    for si, scene in enumerate(scenes):
        for mi, model in enumerate(models):
            ax = axes[si, mi]
            chosen = [r for r in rows if r["scene"] == scene and r["model"] == model]
            for distance in sorted({float(r["horizontal_distance_m"]) for r in chosen}):
                means, lo, hi = [], [], []
                for height in heights:
                    values = [
                        float(r["mae_deg"])
                        for r in chosen
                        if float(r["horizontal_distance_m"]) == distance
                        and float(r["height_offset_m"]) == height
                    ]
                    means.append(np.mean(values))
                    lo.append(min(values))
                    hi.append(max(values))
                (line,) = ax.plot(heights, means, ".-", label=f"dxy={distance:g} m")
                ax.fill_between(heights, lo, hi, color=line.get_color(), alpha=0.12)
            ax.set(
                title=f"{scene} | {model}",
                xlabel="Source height - array height (m)",
                ylabel="Circular MAE (deg)",
                ylim=(0, None),
            )
            ax.legend(fontsize=8)
            ax.grid(alpha=0.2)
    fig.suptitle(
        "One unchanged playback stimulus | mean across azimuths/seeds; bands show their range, not confidence intervals",
        fontsize=11,
    )
    fig.savefig(output / "height_sensitivity.png", dpi=150)
    fig.savefig(output / "height_sensitivity.pdf")
    plt.close(fig)


def distance_maps(manifest, rows, output):
    configure_style()
    scenes = [s["name"] for s in manifest["config"]["scenes"]]
    models = [m["name"] for m in manifest["config"]["models"]]
    heights = sorted(manifest["config"]["height_offsets_m"])
    cells = {}
    for scene in scenes:
        for model in models:
            selected = [r for r in rows if r["scene"] == scene and r["model"] == model]
            distances = sorted({float(r["horizontal_distance_m"]) for r in selected})
            matrix = []
            for distance in distances:
                values = []
                for height in heights:
                    group = [
                        r
                        for r in selected
                        if float(r["horizontal_distance_m"]) == distance
                        and float(r["height_offset_m"]) == height
                    ]
                    angles = {float(r["azimuth_deg"]) for r in group}
                    values.append(
                        max(
                            np.mean(
                                [float(r["mae_deg"]) for r in group if float(r["azimuth_deg"]) == a]
                            )
                            for a in angles
                        )
                    )
                matrix.append(values)
            cells[scene, model] = (distances, np.array(matrix))
    vmax = max(float(m.max()) for _, m in cells.values()) or 1
    fig, axes = plt.subplots(
        len(scenes),
        len(models),
        figsize=(4 * len(models), 3 * len(scenes)),
        squeeze=False,
        constrained_layout=True,
    )
    for si, scene in enumerate(scenes):
        for mi, model in enumerate(models):
            ax = axes[si, mi]
            distances, matrix = cells[scene, model]
            im = ax.imshow(matrix, origin="lower", aspect="auto", vmin=0, vmax=vmax, cmap="magma")
            ax.set(
                xticks=range(len(heights)),
                xticklabels=[f"{h:g}" for h in heights],
                yticks=range(len(distances)),
                yticklabels=[f"{d:g}" for d in distances],
                xlabel="Relative height (m)",
                ylabel="Horizontal distance (m)",
                title=f"{scene} | {model}",
            )
            for y, x in np.ndindex(matrix.shape):
                ax.text(
                    x,
                    y,
                    f"{matrix[y, x]:.1f}",
                    ha="center",
                    va="center",
                    color="black" if matrix[y, x] > vmax * 0.65 else "white",
                    fontsize=9,
                )
    fig.colorbar(im, ax=axes, label="Worst-azimuth MAE (deg)", shrink=0.8)
    fig.suptitle(
        "Worst tested azimuth after seed averaging | fixed received SNR in noisy models | sampled conditions only",
        fontsize=11,
    )
    fig.savefig(output / "height_distance_maps.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def score_panels(panels, output, title):
    """Panels is a rectangular nested list of (label, validated saved case)."""
    configure_style()
    fig, axes = plt.subplots(
        len(panels),
        len(panels[0]),
        figsize=(max(8, 5 * len(panels[0])), 3.5 * len(panels)),
        dpi=150,
        squeeze=False,
        constrained_layout=False,
    )
    fig.subplots_adjust(left=0.06, right=0.9, bottom=0.09, top=0.86, hspace=0.4, wspace=0.3)
    for i, row in enumerate(panels):
        for j, (label, case) in enumerate(row):
            ax = axes[i, j]
            grid = (case["grid"] + 180) % 360 - 180
            order = np.argsort(grid)
            values = normalized_maps(case["scores"])
            values = np.ma.masked_where(
                np.broadcast_to(~case["active"][:, None], values.shape), values
            )
            im = ax.pcolormesh(
                np.arange(len(case["times"])),
                grid[order],
                values[:, order].T,
                vmin=0,
                vmax=1,
                shading="nearest",
                cmap="viridis",
            )
            ax.set(
                title=label,
                xlabel="Selected source frame centre (s)",
                ylabel="Candidate azimuth (deg)",
                ylim=(-180, 180),
            )
            ticks = np.unique(
                np.rint(np.linspace(0, len(case["times"]) - 1, min(6, len(case["times"]))))
            ).astype(int)
            ax.set_xticks(ticks, [f"{case['times'][t]:.2f}" for t in ticks])
    color_axis = fig.add_axes([0.92, 0.18, 0.015, 0.56])
    fig.colorbar(im, cax=color_axis, label="Within-frame relative score (not probability)")
    fig.suptitle(
        title + "\nEqual-width columns, labelled by canonical source time", fontsize=11, y=0.98
    )
    fig.canvas.draw()
    # Axis labels and tick text deliberately extend outside the mesh axes.
    for label in fig.findobj(Text):
        label.set_clip_on(False)
    fig.savefig(output, dpi=150)
    plt.close(fig)
