"""Train and evaluate the direct-path phase network on ``build-heatmaps`` clips.

The network (``estimators/phase_net.py``, ``--arch lstm | transformer | mamba``) reads each
clip's inter-microphone phase per frame and bin and regresses the direct-path IPD per bin. The
loss is the mean squared error to the true direction's far-field IPD at every bin, using the
source azimuth and elevation, for microphones 1…15 against microphone 0 of ``--array-geometry``
(the build's array, in its channel order), plus ``--class-weight`` × path-class cross-entropy.
The estimate is the best template match over the 2° azimuth grid × ``--elevations-deg``.

Split by group (room or open scene), never by clip: in every set of ``--train-sets`` the groups
are shuffled with ``--seed`` and max(1, round(``--holdout-fraction`` × groups)) go to ``test``,
as many to ``val`` and the rest to ``train``. ``--train-only-sets`` go wholly to ``train``
without touching that split; every other set is ``test`` only. Training augments with a random D4 symmetry of the square array (a microphone
permutation re-referenced to microphone 0) and, in half the clips, high-band dropout above a
random cutoff ≥ ``--dropout-from-hz``. ``--extra-augment`` adds a random bin block and frame
block set to zero and a random per-microphone phase error. ``--class-target soft`` trains the
path-class head on Fresnel-soft los / grazing targets with label smoothing 0.1.

Batches run in float16 autocast with gradient clipping 5; ``--micro-batch`` accumulates
gradients so a ``--batch-size`` step fits in GPU memory. Features move to the GPU once when they
fit in half its free memory. ``--compile`` uses ``torch.compile`` (needs a C compiler). The last
epoch's model is kept. Writes ``model.pt``, ``history.csv``, ``predictions.csv`` (every clip;
``cnn_deg`` is the network, ``srp_deg`` the SRP-PHAT baseline), ``metrics.json`` and figures.
"""

from __future__ import annotations
import csv
import json
import time
from pathlib import Path
import numpy as np
from bearing_estimation.io.tables import write_csv

LOG_STEPS = 100


def configure_parser(parser):
    parser.add_argument("--heatmaps", type=Path, required=True, help="bearing build-heatmaps run")
    parser.add_argument("--array-geometry", type=Path, required=True, help="the build's array")
    parser.add_argument("--train-sets", nargs="+", default=["pilot-003", "open-pilot-001"])
    parser.add_argument(
        "--train-only-sets", nargs="+", default=[], help="sets used for training only"
    )
    parser.add_argument("--arch", choices=("lstm", "transformer", "mamba"), default="lstm")
    parser.add_argument("--epochs", type=int, default=60)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument(
        "--micro-batch", type=int, help="accumulate gradients over micro-batches of this size"
    )
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--weight-decay", type=float, default=1e-4)
    parser.add_argument("--width", type=int, default=96)
    parser.add_argument("--blocks", type=int, default=3)
    parser.add_argument("--class-weight", type=float, default=0.2)
    parser.add_argument("--dropout-from-hz", type=float, default=2000.0)
    parser.add_argument(
        "--elevations-deg", type=float, nargs="+", default=[0, 10, 20, 30, 40, 50, 60]
    )
    parser.add_argument("--compile", action="store_true", help="torch.compile the network")
    parser.add_argument(
        "--class-target",
        choices=("hard", "soft"),
        default="hard",
        help="path-class targets: one-hot, or Fresnel-soft los/grazing with label smoothing",
    )
    parser.add_argument(
        "--extra-augment",
        action="store_true",
        help="also mask a bin block and a frame block and add per-microphone phase errors",
    )
    parser.add_argument("--holdout-fraction", type=float, default=0.1)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--output", type=Path, required=True)


def split_of(rows, train_sets, holdout_fraction=0.1, seed=0, train_only=()):
    """Role per row. Sets in ``train_only`` go wholly to ``train`` and draw nothing from the
    random stream, so adding them leaves the other sets' split unchanged."""
    groups = {}
    for row in rows:
        groups.setdefault(row["set"], set()).add(row["group"])
    role = {}
    rng = np.random.default_rng(seed)
    for name, members in groups.items():
        ordered = sorted(members)
        role.update(dict.fromkeys(ordered, "train" if name in train_only else "test"))
        if name in train_sets and name not in train_only:
            k = max(1, round(holdout_fraction * len(ordered)))
            if len(ordered) < 2 * k + 1:
                raise ValueError(f"{name}: too few groups for train/val/test")
            shuffled = [ordered[i] for i in rng.permutation(len(ordered))]
            role.update(dict.fromkeys(shuffled[k : 2 * k], "val"))
            role.update(dict.fromkeys(shuffled[2 * k :], "train"))
    return [role[r["group"]] for r in rows]


def circular_error_deg(a, b):
    return np.abs((np.asarray(a) - np.asarray(b) + 180) % 360 - 180)


def summarize(errors):
    errors = np.asarray(errors)
    return dict(
        clips=int(errors.size),
        mae_deg=float(errors.mean()),
        median_deg=float(np.median(errors)),
        within_5deg=float(np.mean(errors <= 5)),
        within_10deg=float(np.mean(errors <= 10)),
        within_20deg=float(np.mean(errors <= 20)),
    )


def case_rows(heatmaps, rows):
    """Per clip, its ``rir-dataset`` case row (``cases.csv``), from the build's scene runs."""
    options = json.loads((heatmaps / "run.json").read_text())["options"]
    sources = {Path(scenes).name: Path(scenes) for scenes, _ in options["sim"]}
    (out, tables) = ([], {})
    for row in rows:
        folder = sources[row["set"]]
        if folder not in tables:
            tables[folder] = list(csv.DictReader(open(folder / "cases.csv")))
        out.append(next(c for c in tables[folder] if c["case_id"] == row["case_id"]))
    return out


def run(args):
    import torch
    from torch.nn import functional as F
    from bearing_estimation.estimators.phase_net import (
        PATH_CLASSES,
        PhaseNet,
        d4_augment_phase,
        d4_permutations,
        direct_path_ipd,
        mask_bins_and_frames,
        network_input,
        perturb_mic_phase,
        soft_path_targets,
    )
    from bearing_estimation.io.recordings import read_channel_geometry

    if args.device.startswith("cuda") and not torch.cuda.is_available():
        raise ValueError("CUDA is not visible (outside the sandbox?); pass --device cpu explicitly")
    torch.manual_seed(args.seed)
    device = torch.device(args.device)
    cuda = device.type == "cuda"
    rows = list(csv.DictReader(open(args.heatmaps / "clips.csv")))
    with np.load(args.heatmaps / "phase.npz") as data:
        ipd_all = torch.from_numpy(data["ipd"])
        frame_level = torch.from_numpy(data["frame_level"])
        bin_level = torch.from_numpy(data["bin_level"])
        frequency = torch.tensor(data["frequency_hz"], dtype=torch.float32, device=device)
    size = sum(t.numel() * t.element_size() for t in (ipd_all, frame_level, bin_level))
    if cuda and size < torch.cuda.mem_get_info(device)[0] / 2:
        (ipd_all, frame_level, bin_level) = [t.to(device) for t in (ipd_all, frame_level, bin_level)]
        print(f"features on the GPU: {size / 2**30:.1f} GiB", flush=True)
    truth = torch.tensor([float(r["truth_deg"]) for r in rows], device=device)
    elevation = torch.tensor([float(r["source_elevation_deg"]) for r in rows], device=device)
    xyz_np = read_channel_geometry(args.array_geometry, 16)[0].xyz_m
    xyz = torch.tensor(xyz_np, dtype=torch.float32, device=device)
    symmetries = d4_permutations(xyz_np)
    azimuth = torch.arange(0, 360, 2, dtype=torch.float32, device=device)
    grid_el = torch.tensor(args.elevations_deg, dtype=torch.float32, device=device)
    templates = direct_path_ipd(azimuth[None], xyz, frequency, grid_el[:, None]).flatten(0, 1)
    roles = np.array(
        split_of(rows, args.train_sets, args.holdout_fraction, args.seed, args.train_only_sets)
    )
    labels = torch.tensor([PATH_CLASSES.index(r["path_class"]) for r in rows], device=device)
    class_target = labels
    if args.class_target == "soft":
        fresnel = [c["fresnel_number_1khz"] for c in case_rows(args.heatmaps, rows)]
        fresnel = torch.tensor([float(f) if f else np.nan for f in fresnel], device=device)
        class_target = soft_path_targets(labels, fresnel)
        open_path = labels <= PATH_CLASSES.index("grazing")
        flipped = (class_target.argmax(dim=1) != labels) & open_path & (fresnel != 1)
        if flipped.any():
            raise ValueError(f"{int(flipped.sum())} clips: Fresnel numbers disagree with los/grazing")
    train = torch.tensor(np.flatnonzero(roles == "train"))
    val = torch.tensor(np.flatnonzero(roles == "val"))
    lowest = int(np.searchsorted(frequency.cpu().numpy(), args.dropout_from_hz))
    model = PhaseNet(ipd_all.shape[3], args.width, args.blocks, arch=args.arch).to(device)
    net = model.compiled() if args.compile else model
    optimizer = torch.optim.AdamW(model.parameters(), args.lr, weight_decay=args.weight_decay)
    steps = args.epochs * int(np.ceil(len(train) / args.batch_size))
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, args.lr, total_steps=steps)
    scaler = torch.amp.GradScaler(enabled=cuda)
    generator = torch.Generator(device=device).manual_seed(args.seed)
    order_generator = torch.Generator().manual_seed(args.seed)

    def batch_of(index):
        return [t[index.to(t.device)].to(device).float() for t in (ipd_all, frame_level, bin_level)]

    def forward(ipd, frames, bins):
        with torch.autocast(device.type, dtype=torch.float16, enabled=cuda):
            return net(network_input(ipd, frames, bins))

    def loss_of(out, theta, phi, path):
        """Loss and its (IPD, weighted path-class) terms."""
        (pred, path_logits) = out
        error = (pred - direct_path_ipd(theta, xyz, frequency, phi)).abs().square().mean()
        term = args.class_weight * F.cross_entropy(path_logits.float(), path)
        return (error + term, torch.stack([error.detach(), term.detach()]))

    def estimate(pred):
        """Azimuth of the best template match over the azimuth × elevation grid."""
        match = torch.einsum("nfp,kfp->nk", pred, templates.conj()).real
        return azimuth[match.reshape(len(pred), len(grid_el), -1).amax(dim=1).argmax(dim=1)]

    def evaluate(index, size=4 * (args.micro_batch or args.batch_size)):
        model.eval()
        if cuda:  # cached training blocks can leave no room for the inference LSTM workspace
            torch.cuda.empty_cache()
        (degs, paths, total) = ([], [], 0.0)
        terms = torch.zeros(2, device=device)
        with torch.inference_mode():
            for i in range(0, len(index), size):
                part = index[i : i + size]
                out = forward(*batch_of(part))
                (loss, parts) = loss_of(out, truth[part], elevation[part], class_target[part])
                terms += parts * len(part)
                total += float(loss) * len(part)
                degs.append(estimate(out[0]))
                paths.append(out[1].argmax(dim=1))
        return (torch.cat(degs), torch.cat(paths), total / len(index), (terms / len(index)).tolist())

    history = []
    # step=N/TOTAL loss=… steps/s=… every LOG_STEPS optimizer steps, the form kube-gpu reads progress and ETA from
    (step, window, window_clips, begun) = (0, 0.0, 0, time.perf_counter())
    if cuda:
        torch.cuda.reset_peak_memory_stats(device)
    for epoch in range(args.epochs):
        model.train()
        order = train[torch.randperm(len(train), generator=order_generator)]
        (total, seen, start) = (0.0, 0, time.perf_counter())
        terms = torch.zeros(2, device=device)
        for i in range(0, len(order), args.batch_size):
            batch = order[i : i + args.batch_size]
            optimizer.zero_grad(set_to_none=True)
            for j in range(0, len(batch), args.micro_batch or args.batch_size):
                part = batch[j : j + (args.micro_batch or args.batch_size)]
                (ipd, frames, bins) = batch_of(part)
                (ipd, theta, _, _) = d4_augment_phase(ipd, truth[part], symmetries, generator)
                cut = torch.randint(
                    lowest, len(frequency) + 1, (len(part),), device=device, generator=generator
                )
                drop = torch.rand(len(part), device=device, generator=generator) < 0.5
                keep = (
                    torch.arange(len(frequency), device=device)[None]
                    < torch.where(drop, cut, len(frequency))[:, None]
                )
                (ipd, bins) = (ipd * keep[:, None, :, None, None], bins * keep)
                if args.extra_augment:
                    (ipd, frames, bins) = mask_bins_and_frames(ipd, frames, bins, generator)
                    ipd = perturb_mic_phase(ipd, frequency, generator)
                out = forward(ipd, frames, bins)
                (loss, parts) = loss_of(out, theta, elevation[part], class_target[part])
                terms += parts * len(part)
                scaler.scale(loss * len(part) / len(batch)).backward()
                value = float(loss.detach()) * len(part)
                (total, window) = (total + value, window + value)
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            scaler.step(optimizer)
            scaler.update()
            schedule.step()
            (seen, step, window_clips) = (seen + len(batch), step + 1, window_clips + len(batch))
            if step % LOG_STEPS == 0 or step == steps:
                rate = step / (time.perf_counter() - begun)  # validation included, so the ETA is too
                print(f"step={step}/{steps} loss={window / window_clips:.4f} steps/s={rate:.2f}", flush=True)
                (window, window_clips) = (0.0, 0)
        if cuda:
            torch.cuda.synchronize(device)
        elapsed = time.perf_counter() - start
        (val_deg, _, val_loss, val_terms) = evaluate(val)
        train_terms = (terms / seen).tolist()
        history.append(
            dict(
                epoch=epoch,
                train_loss=total / seen,
                val_loss=val_loss,
                train_ipd_term=train_terms[0],
                train_class_term=train_terms[1],
                val_ipd_term=val_terms[0],
                val_class_term=val_terms[1],
                val_mae_deg=float(circular_error_deg(val_deg.cpu(), truth[val].cpu()).mean()),
                train_clips_per_s=seen / elapsed,
                lr=schedule.get_last_lr()[0],
            )
        )
        print(json.dumps(history[-1]), flush=True)
    (deg, path, _, _) = evaluate(torch.arange(len(rows)))
    checkpoint = dict(
        state_dict=model.state_dict(),
        width=args.width,
        blocks=args.blocks,
        arch=args.arch,
        pairs=ipd_all.shape[3],
        target="dp-ipd-phase",
    )
    write_results(args, rows, roles, deg, path, history, model, device, checkpoint)


def write_results(args, rows, roles, deg, path, history, model, device, checkpoint):
    """Predictions, per set/split metrics, checkpoint, hardware summary and figures."""
    import torch
    from bearing_estimation.estimators.phase_net import PATH_CLASSES
    from bearing_estimation.visualization.training import plot_training

    (deg, path) = (deg.cpu().numpy(), path.cpu().numpy())
    predictions = []
    for i, row in enumerate(rows):
        t = float(row["truth_deg"])
        predictions.append(
            dict(
                clip=i,
                set=row["set"],
                split=roles[i],
                group=row["group"],
                case_id=row["case_id"],
                path_class=row["path_class"],
                truth_deg=t,
                cnn_deg=float(deg[i]),
                srp_deg=float(row["srp_deg"]),
                cnn_error_deg=float(circular_error_deg(deg[i], t)),
                srp_error_deg=float(circular_error_deg(float(row["srp_deg"]), t)),
                predicted_path_class=PATH_CLASSES[path[i]],
            )
        )
    metrics = {}
    for key in dict.fromkeys((p["set"], p["split"]) for p in predictions):
        mine = [p for p in predictions if (p["set"], p["split"]) == key]
        entry = metrics[f"{key[0]}/{key[1]}"] = dict(
            cases=len({p["case_id"] for p in mine}),
            cnn=summarize([p["cnn_error_deg"] for p in mine]),
            srp=summarize([p["srp_error_deg"] for p in mine]),
            path_class_accuracy=float(
                np.mean([p["predicted_path_class"] == p["path_class"] for p in mine])
            ),
            by_class={},
        )
        for name in PATH_CLASSES:
            subset = [p for p in mine if p["path_class"] == name]
            if subset:
                entry["by_class"][name] = dict(
                    cnn_mae_deg=summarize([p["cnn_error_deg"] for p in subset])["mae_deg"],
                    srp_mae_deg=summarize([p["srp_error_deg"] for p in subset])["mae_deg"],
                    clips=len(subset),
                )
    args.output.mkdir(parents=True, exist_ok=True)
    torch.save(checkpoint, args.output / "model.pt")
    write_csv(args.output / "history.csv", history)
    write_csv(args.output / "predictions.csv", predictions)
    hardware = dict(
        device=torch.cuda.get_device_name(device) if device.type == "cuda" else "cpu",
        parameters=sum(p.numel() for p in model.parameters()),
        peak_memory_mb=torch.cuda.max_memory_allocated(device) / 2**20
        if device.type == "cuda"
        else None,
        mean_train_clips_per_s=float(np.mean([h["train_clips_per_s"] for h in history[1:]] or [0])),
        split_clips={r: int(np.sum(roles == r)) for r in ("train", "val", "test")},
    )
    result = dict(hardware=hardware, metrics=metrics)
    (args.output / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    plot_training(args.output, history, predictions)
    print(json.dumps(result, indent=2))
