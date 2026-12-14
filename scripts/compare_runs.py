"""Case-level comparison of phase-net runs on unseen groups, with paired 95 % bootstrap intervals.

usage: compare_runs.py OUT.json LABEL=RUN_DIR [LABEL=RUN_DIR ...]
The first run also supplies the SRP column. Cases are keyed by (set, group, case_id).
Each case counts once: mean and SD are over case-mean errors, and the ≤ 10° / ≤ 30° rates are the
mean over cases of each case's fraction of clips within that error.
"""

import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOMS = ("pilot-003", "pilot-more-001")
OPEN = ("open-pilot-001", "open-more-001")


def group_of(row):
    if row["split"] not in ("val", "test"):
        return None
    if row["set"] in ROOMS:
        return f"Room {row['path_class']}"
    if row["set"] in OPEN:
        return f"Open {row['path_class']}"
    return None


def case_errors(run, column):
    sums = defaultdict(list)
    for row in csv.DictReader(open(Path(run) / "predictions.csv")):
        g = group_of(row)
        if g:
            sums[(g, row["set"], row["group"], row["case_id"])].append(float(row[column]))
    return {k: np.array(v) for k, v in sums.items()}


def interval(diff, rng, n=10000):
    pick = rng.integers(0, len(diff), (n, len(diff)))
    return np.percentile(diff[pick].mean(axis=1), [2.5, 97.5]).tolist()


(out, specs) = (sys.argv[1], [s.split("=", 1) for s in sys.argv[2:]])
errors = {"SRP": case_errors(specs[0][1], "srp_error_deg")}
errors.update({label: case_errors(path, "cnn_error_deg") for label, path in specs})
runs = {label: {k: float(v.mean()) for k, v in e.items()} for label, e in errors.items()}
keys = sorted(runs["SRP"])
assert all(sorted(r) == keys for r in runs.values()), "runs cover different cases"
order = ["Room los", "Room grazing", "Room shadow", "Open grazing", "Open shadow"]
rng = np.random.default_rng(0)
# PAIRS="A|B;C|D" reports B − A and D − C instead of the default pairs
PAIRS = [tuple(p.split("|")) for p in os.environ.get("PAIRS", "").split(";") if p]
labels = list(runs)
result = {"groups": {}, "paired": {}}
print("| Group | Cases | " + " | ".join(labels) + " |")
for g in order + ["Room all"]:
    mine = [k for k in keys if k[0] == g or (g == "Room all" and k[0].startswith("Room "))]
    if not mine:
        continue
    means = {label: float(np.mean([runs[label][k] for k in mine])) for label in labels}
    stats = {
        label: dict(
            mean_deg=means[label],
            sd_deg=float(np.std([runs[label][k] for k in mine])),
            within_10deg=float(np.mean([np.mean(errors[label][k] <= 10) for k in mine])),
            within_30deg=float(np.mean([np.mean(errors[label][k] <= 30) for k in mine])),
        )
        for label in labels
    }
    result["groups"][g] = dict(cases=len(mine), mean_deg=means, stats=stats)
    print(f"| {g} | {len(mine)} | " + " | ".join(f"{means[name]:.1f}°" for name in labels) + " |")
    for (a, b) in PAIRS or [(labels[1], name) for name in labels[2:]] + [(labels[2], name) for name in labels[3:]]:
        diff = np.array([runs[b][k] - runs[a][k] for k in mine])
        (lo, hi) = interval(diff, rng)
        result["paired"].setdefault(f"{b} − {a}", {})[g] = dict(mean=float(diff.mean()), ci95=[lo, hi])
print("\n| Group | Model | Mean ± SD | ≤ 10° | ≤ 30° |\n|---|---|---|---|---|")
for g, d in result["groups"].items():
    for label, st in d["stats"].items():
        print(f"| {g} ({d['cases']}) | {label} | {st['mean_deg']:.1f} ± {st['sd_deg']:.1f}° | {100 * st['within_10deg']:.0f} % | {100 * st['within_30deg']:.0f} % |")
for name, by_group in result["paired"].items():
    print(f"\n{name}")
    for g, d in by_group.items():
        print(f"  {g}: {d['mean']:+.1f}° [{d['ci95'][0]:+.1f}, {d['ci95'][1]:+.1f}]")
for label, path in specs:
    h = list(csv.DictReader(open(Path(path) / "history.csv")))
    best = min(h, key=lambda r: float(r["val_mae_deg"]))
    m = json.load(open(Path(path) / "metrics.json"))["hardware"]
    result.setdefault("training", {})[label] = dict(
        best_val_mae_deg=float(best["val_mae_deg"]),
        best_epoch=int(best["epoch"]),
        final_val_mae_deg=float(h[-1]["val_mae_deg"]),
        **m,
    )
    print(f"{label}: val best {float(best['val_mae_deg']):.1f}° @ {best['epoch']}, final {float(h[-1]['val_mae_deg']):.1f}°, {m['parameters']} params, {m['mean_train_clips_per_s']:.0f} clips/s, peak {m['peak_memory_mb']:.0f} MB, split {m['split_clips']}")
Path(out).parent.mkdir(parents=True, exist_ok=True)
Path(out).write_text(json.dumps(result, indent=2) + "\n")
