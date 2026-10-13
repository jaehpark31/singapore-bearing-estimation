"""One shared static rendering pipeline for custom/PRA and Mel comparisons."""

from __future__ import annotations
import json
from collections import defaultdict
from pathlib import Path
from time import perf_counter
import numpy as np
from bearing_estimation.acoustics.shoebox import build_shared_shoebox_rirs, convolve_shared_rirs
from bearing_estimation.audio.waveforms import add_noise, load_mono, tile_to_length
from bearing_estimation.estimators.mel import MelWeightedSRP
from bearing_estimation.estimators.pra import PraSRP
from bearing_estimation.estimators.srp import SRPPhat
from bearing_estimation.evaluation.metrics import circular_error_deg
from bearing_estimation.geometry.arrays import uma16_v2_documented, uma8_proxy
from bearing_estimation.io.files import select_speech, sha256
from bearing_estimation.io.tables import read_csv, write_csv

CASE_KEYS = ("room", "pose", "snr_db", "speaker_id", "geometry", "frame_index")


def case_key(row):
    return tuple(
        format(float(row[key]), ".14g") if key in {"snr_db", "frame_index"} else str(row[key])
        for key in CASE_KEYS
    )


def summarize(rows, output):
    """Give each speaker equal weight within each room/pose/SNR/array/method."""
    keys = ("room", "pose", "snr_db", "speaker_id", "geometry", "method")
    groups = defaultdict(list)
    for row in rows:
        groups[tuple((row[key] for key in keys))].append(row)
    speakers = []
    for key, selected in sorted(groups.items()):
        errors = np.asarray([r["error_deg"] for r in selected])
        speakers.append(
            dict(
                zip(keys, key),
                n_frames=len(selected),
                mae_deg=float(errors.mean()),
                within_10deg=float(np.mean(errors <= 10)),
            )
        )
    write_csv(output / "speaker_summary.csv", speakers)
    condition_keys = ("room", "pose", "snr_db", "geometry", "method")
    conditions = []
    for key in sorted({tuple((r[k] for k in condition_keys)) for r in rows}):
        rr = [r for r in rows if tuple((r[k] for k in condition_keys)) == key]
        ss = [r for r in speakers if tuple((r[k] for k in condition_keys)) == key]
        conditions.append(
            dict(
                zip(condition_keys, key),
                n_speakers=len(ss),
                speaker_mean_mae_deg=float(np.mean([r["mae_deg"] for r in ss])),
                frame_p90_error_deg=float(np.percentile([r["error_deg"] for r in rr], 90)),
                speaker_mean_within_10deg=float(np.mean([r["within_10deg"] for r in ss])),
                latency_p50_ms=float(np.median([r["estimator_ms"] for r in rr])),
                latency_p95_ms=float(np.percentile([r["estimator_ms"] for r in rr], 95)),
            )
        )
    write_csv(output / "condition_summary.csv", conditions)


def run(args):
    config = json.loads(args.config.read_text())
    (fs, frame_size, hop) = (config[k] for k in ("sample_rate_hz", "frame_samples", "hop_samples"))
    conditions = config["conditions"][: args.limit_conditions]
    snrs = config["snr_db"] if args.snr_db is None else args.snr_db
    chosen_count = args.frames_per_case or config["active_frames_per_case"]
    files = select_speech([str(args.data / "audio/**/*.flac")], args.max_speakers)
    geometries = [uma16_v2_documented(), uma8_proxy(36, seed=config["geometry_seed"])]
    methods = (
        ("baseline", "pra") if args.profile == "meeting" else ("baseline", "mel_hard", "mel_soft")
    )
    models = {
        g.name: MelWeightedSRP(
            SRPPhat(g, fs, frame_size, config["grid_deg"], tuple(config["band_hz"]))
        )
        for g in geometries
    }
    pra_models = (
        {
            g.name: PraSRP(g, fs, frame_size, config["grid_deg"], config["band_hz"])
            for g in geometries
        }
        if "pra" in methods
        else {}
    )
    original = {}
    if args.baseline:
        original = {
            case_key(r): float(r["estimated_deg"])
            for r in read_csv(args.baseline)
            if r["method"] in {"baseline", "custom GCC–SRP"}
        }
    args.output.mkdir(parents=True, exist_ok=True)
    (rows, maps, matched) = ([], [], 0)
    rirs = {}
    for condition in conditions:
        key = (condition["room"], condition["pose"])
        (rirs[key], _) = build_shared_shoebox_rirs(
            geometries,
            condition["room_m"],
            condition["absorption"],
            condition["max_order"],
            condition["azimuth_deg"],
            condition["elevation_deg"],
            condition["distance_m"],
            1.2,
            fs,
        )
    example_saved = False
    for file_index, path in enumerate(files):
        speech = tile_to_length(load_mono(path, fs), round(config["speech_seconds"] * fs))
        for condition in conditions:
            clean = convolve_shared_rirs(
                geometries, speech, rirs[condition["room"], condition["pose"]]
            )
            starts = np.arange(0, len(speech) - frame_size + 1, hop)
            delay = round(condition["distance_m"] / 343 * fs)
            energies = np.array(
                [
                    np.mean(speech[max(0, s - delay) : max(0, s - delay) + frame_size] ** 2)
                    for s in starts
                ]
            )
            active = np.flatnonzero(energies >= max(energies.max() * 0.01, 1e-08))
            chosen = active[np.rint(np.linspace(0, len(active) - 1, chosen_count)).astype(int)]
            mask = np.zeros(len(speech), dtype=bool)
            for index in active:
                mask[starts[index] : starts[index] + frame_size] = True
            for snr in snrs:
                seed = (
                    config["seed"]
                    + file_index * 100003
                    + (0 if condition["pose"] == "near" else 31)
                )
                audio = {
                    g.name: add_noise(clean[g.name][:, : len(speech)], "white", snr, seed, fs, mask)
                    for g in geometries
                }
                for geometry in geometries:
                    model = models[geometry.name]
                    for selected_index, index in enumerate(chosen):
                        index = int(index)
                        frame = audio[geometry.name][
                            :, int(starts[index]) : int(starts[index]) + frame_size
                        ]
                        outcomes = {}
                        order = (
                            methods[selected_index % len(methods) :]
                            + methods[: selected_index % len(methods)]
                        )
                        for method in order:
                            begin = perf_counter()
                            if method == "pra":
                                (pred, scores) = pra_models[geometry.name].estimate(frame)
                                weights = np.zeros(frame_size // 2 + 1)
                            else:
                                (pred, scores, weights) = model.estimate(frame, method)
                            outcomes[method] = (
                                pred,
                                scores,
                                weights,
                                (perf_counter() - begin) * 1000,
                            )
                        base = dict(
                            room=condition["room"],
                            pose=condition["pose"],
                            snr_db=snr,
                            speaker_id=path.stem.split("-")[0],
                            speech_file=str(path),
                            geometry=geometry.name,
                            frame_index=index,
                            center_s=(starts[index] + frame_size / 2) / fs,
                            truth_deg=condition["azimuth_deg"],
                        )
                        if args.baseline:
                            key = case_key(base)
                            if key not in original or outcomes["baseline"][0] != original[key]:
                                raise ValueError(f"Baseline mismatch for {key}")
                            matched += 1
                        for method in methods:
                            (pred, scores, weights, elapsed) = outcomes[method]
                            rows.append(
                                dict(
                                    base,
                                    method=method,
                                    estimated_deg=pred,
                                    error_deg=circular_error_deg(pred, base["truth_deg"]),
                                    selected_bins=int(np.count_nonzero(weights)),
                                    estimator_ms=elapsed,
                                )
                            )
                            maps.append(scores)
                        if not example_saved:
                            np.savez_compressed(
                                args.output / "example_frame.npz",
                                frame=frame,
                                grid_deg=model.baseline.grid,
                                truth_deg=base["truth_deg"],
                                frequencies_hz=np.fft.rfftfreq(frame_size, 1 / fs),
                                **{method + "_scores": outcomes[method][1] for method in methods},
                                **{method + "_weights": outcomes[method][2] for method in methods},
                            )
                            example_saved = True
        print("Completed speaker", path.stem.split("-")[0], flush=True)
    write_csv(args.output / "frames.csv", rows)
    np.savez_compressed(
        args.output / "maps.npz",
        grid_deg=models[geometries[0].name].baseline.grid,
        scores=np.asarray(maps),
    )
    summarize(rows, args.output)
    manifest = dict(
        experiment_kind="paired static",
        profile=args.profile,
        config=config,
        methods=methods,
        source_files_sha256={str(p): sha256(p) for p in files},
        baseline_predictions_checked=matched,
        conditions_run=conditions,
        snr_db_run=snrs,
        frames_per_case=chosen_count,
        record_count=len(rows),
        geometry=[
            dict(name=g.name, evidence=g.evidence, xyz_m=g.xyz_m.tolist()) for g in geometries
        ],
        timing_scope="estimator only; excludes rendering, input, VAD, USB and robot communication",
        activity="dry-source energy oracle for scoring/SNR only; never used for Mel selection",
        aggregation="Equal speaker weight within a condition; overlapping frames are correlated",
    )
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Wrote", len(rows), "method/frame records; checked", matched, "baseline peaks")


def configure_parser(parser):
    parser.add_argument("--config", type=Path, default=Path("configs/paired_static.json"))
    parser.add_argument(
        "--data", type=Path, default=Path("data/fixtures/librispeech_dev_clean_subset")
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", choices=["meeting", "mel"], default="mel")
    parser.add_argument(
        "--baseline", type=Path, help="Optional historical static frames.csv for exact peak checks"
    )
    parser.add_argument("--max-speakers", type=int, default=8)
    parser.add_argument("--limit-conditions", type=int)
    parser.add_argument("--snr-db", type=float, nargs="+")
    parser.add_argument("--frames-per-case", type=int)
    return parser
