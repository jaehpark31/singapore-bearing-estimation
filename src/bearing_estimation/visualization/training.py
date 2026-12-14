"""Figures of a ``train-phase-net`` run: training curves and error distributions."""

from __future__ import annotations
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

(NET, SRP) = ("#087F8C", "#DE794B")


def plot_training(output, history, predictions):
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False})
    folder = output / "figures"
    folder.mkdir(parents=True, exist_ok=True)
    epochs = [h["epoch"] for h in history]
    (figure, (left, right)) = plt.subplots(1, 2, figsize=(10, 3.4))
    left.plot(epochs, [h["train_loss"] for h in history], color=NET, label="train")
    left.plot(epochs, [h["val_loss"] for h in history], color=SRP, label="val")
    left.plot(epochs, [h["val_ipd_term"] for h in history], color=SRP, ls="--", label="val: IPD")
    left.plot(epochs, [h["val_class_term"] for h in history], color=SRP, ls=":", label="val: path class")
    left.set(xlabel="epoch", ylabel="loss", title="loss (IPD + path class)")
    left.legend(frameon=False)
    right.plot(epochs, [h["val_mae_deg"] for h in history], color=NET)
    right.set(xlabel="epoch", ylabel="MAE (deg)", title="validation azimuth MAE")
    figure.tight_layout()
    figure.savefig(folder / "training.png", dpi=150)
    plt.close(figure)

    keys = [
        k for k in dict.fromkeys((p["set"], p["split"]) for p in predictions) if k[1] != "train"
    ]
    columns = min(5, len(keys))
    rows = -(-len(keys) // columns)
    (figure, axes) = plt.subplots(rows, columns, figsize=(3.2 * columns, 3.2 * rows), squeeze=False)
    for ax, key in zip(axes.flat, keys):
        mine = [p for p in predictions if (p["set"], p["split"]) == key]
        for (name, label, color) in (("cnn", "network", NET), ("srp", "SRP-PHAT", SRP)):
            e = np.sort([p[f"{name}_error_deg"] for p in mine])
            fraction = np.arange(len(e) + 1) / len(e)
            ax.step(np.r_[0, e], fraction, where="post", color=color, label=label)
        ax.set(xscale="symlog", xlim=(0, 180), ylim=(0, 1), xlabel="absolute error (deg)")
        ax.set_title(f"{key[0]} / {key[1]} ({len({p['case_id'] for p in mine})} cases)", fontsize=9)
    for ax in list(axes.flat)[len(keys) :]:
        ax.axis("off")
    for ax in axes[:, 0]:
        ax.set_ylabel("fraction of clips")
    axes[0, 0].legend(frameon=False)
    figure.tight_layout()
    figure.savefig(folder / "error_cdf.png", dpi=150)
    plt.close(figure)
