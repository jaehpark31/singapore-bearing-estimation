"""Build the network's clips from rendered RIRs.

Simulated clips: each case's 16 PFFDTD responses are convolved with the recorded dataset's
canonical playback WAV (the only source signal). Each clip is ``--clip-frames`` consecutive
40 ms frames (20 ms hop) with at least ``--min-active`` source-active frames (frame power
≥ 1 % of the maximum, shifted by the direct-path delay); ``--clips-per-case`` clips are drawn
per case. The dataset's 16-channel background recording, at a random offset, is added at a
uniform random SNR (``--snr-db``, 300–4000 Hz power over the clip); STFT linearity lets signal
and noise be mixed per clip.

Writes ``phase.npz`` (per clip the inter-microphone phase of every frame and bin against
microphone 0 plus frame and bin levels, ``estimators/heatmap.phase_features``, and
``frequency_hz``), ``clips.csv`` (truth, path class, source elevation and the SRP-PHAT baseline
``srp_deg`` per clip) and ``summary.json``.
"""

from __future__ import annotations
import csv
import json
from pathlib import Path
import numpy as np
from scipy.signal import fftconvolve
from bearing_estimation.estimators.heatmap import Heatmapper, phase_features
from bearing_estimation.io.integrity import verify_identity
from bearing_estimation.io.recorded_dataset import contained
from bearing_estimation.io.recordings import read_channel_geometry, read_recording
from bearing_estimation.io.tables import write_csv

C_M_S = 343.0


def configure_parser(parser):
    parser.add_argument(
        "--sim",
        nargs=2,
        action="append",
        default=[],
        metavar=("SCENES", "RENDER"),
        help="bearing rir-dataset run and its bearing render-rir run (repeatable)",
    )
    parser.add_argument(
        "--recorded",
        type=Path,
        required=True,
        help="data/realworld dataset: stimulus, background noise and array geometry",
    )
    parser.add_argument("--clips-per-case", type=int, default=32)
    parser.add_argument("--clip-frames", type=int, default=25)
    parser.add_argument("--min-active", type=float, default=0.8)
    parser.add_argument("--snr-db", type=float, nargs=2, default=(5.0, 35.0))
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", type=Path, required=True)


def _active(power, shift=0):
    """Frames whose source power is ≥ 1 % of the maximum, delayed by ``shift`` frames."""
    active = power >= power.max() * 0.01
    return np.r_[np.zeros(shift, bool), active][: len(active)]


def _frame_power(signal, starts, size):
    return np.array([np.mean(signal[s : s + size] ** 2) for s in starts])


def _windows(active, frames, min_active):
    starts = np.arange(len(active) - frames + 1)
    keep = [np.mean(active[s : s + frames]) >= min_active for s in starts]
    return starts[np.asarray(keep, bool)]


def case_rir(render_dir, case):
    """(16 PFFDTD responses in channel order, fmax_hz) of a ``rir-dataset`` case."""
    folder = Path(render_dir) / case["source_id"]
    rows = [r for r in csv.DictReader(open(folder / "receivers.csv"))]
    index = [
        int(r["index"])
        for r in sorted(
            (r for r in rows if r["case_id"] == case["case_id"]), key=lambda r: int(r["channel"])
        )
    ]
    with np.load(folder / "rir.npz") as data:
        return (data["rir"][index].astype(float), float(data["fmax_hz"]))


def _sim_clips(args, rng, mapper, stimulus, noise, scenes_dir, render_dir):
    name = Path(scenes_dir).name
    hop, size, frames = mapper.hop_samples, mapper.frame_samples, args.clip_frames
    for case in csv.DictReader(open(Path(scenes_dir) / "cases.csv")):
        (rir, fmax) = case_rir(render_dir, case)
        received = fftconvolve(rir, stimulus[None], axes=1)
        starts = np.arange(0, received.shape[1] - size + 1, hop)
        delay = round(float(case["source_distance_m"]) / C_M_S * mapper.rate_hz / hop)
        active = _active(_frame_power(np.r_[stimulus, np.zeros(rir.shape[1])], starts, size), delay)
        spectra = mapper.spectra(received, starts)
        windows = _windows(active, frames, args.min_active)
        for _ in range(args.clips_per_case):
            first = int(rng.choice(windows))
            signal = spectra[first : first + frames]
            n0 = int(rng.integers(0, len(noise) - frames + 1))
            hum = noise[n0 : n0 + frames]
            snr = float(rng.uniform(*args.snr_db))
            on = active[first : first + frames]
            gain = np.sqrt(
                np.mean(np.abs(signal[on]) ** 2) / np.mean(np.abs(hum) ** 2) / 10 ** (snr / 10)
            )
            clip = signal + gain * hum
            row = dict(
                set=name,
                group=f"{name}/{case['room_id']}",
                case_id=case["case_id"],
                path_class=case["path_class"],
                truth_deg=float(case["truth_local_azimuth_deg"]),
                source_elevation_deg=float(case["source_elevation_deg"]),
                source_distance_m=float(case["source_distance_m"]),
                fmax_hz=fmax,
                snr_db=snr,
                first_frame=first,
                srp_deg=mapper.srp_deg(clip, fmax),
            )
            yield (row, phase_features(clip, mapper.frequency_hz <= fmax))


def run(args):
    dataset = json.loads((args.recorded / "dataset.json").read_text())
    registry = {item["path"]: item for item in dataset["files"]}
    for path in (dataset["geometry"], dataset["stimulus"]["wav"], dataset["background_wav"]):
        verify_identity(
            contained(args.recorded, path), registry[path]["sha256"], registry[path]["bytes"]
        )
    (geometry, channels, _) = read_channel_geometry(
        contained(args.recorded, dataset["geometry"]), 16
    )
    (stimulus, rate) = read_recording(contained(args.recorded, dataset["stimulus"]["wav"]))
    (background, background_rate) = read_recording(
        contained(args.recorded, dataset["background_wav"])
    )
    if rate != 48000 or background_rate != rate:
        raise ValueError("expected 48 kHz stimulus and background")
    stimulus = stimulus[:, 0]
    mapper = Heatmapper(geometry.xyz_m, rate)
    noise = mapper.all_spectra(background[:, channels].T)
    rng = np.random.default_rng(args.seed)
    sources = [_sim_clips(args, rng, mapper, stimulus, noise, s, r) for s, r in args.sim]
    (rows, phases) = ([], [])
    for clips in sources:
        for row, phase in clips:
            rows.append(dict(clip=len(rows), **row))
            phases.append(phase)
        print(json.dumps(dict(clips=len(rows), last_set=rows[-1]["set"])), flush=True)
    args.output.mkdir(parents=True, exist_ok=True)
    np.savez(
        args.output / "phase.npz",
        **{k: np.stack([p[k] for p in phases]) for k in phases[0]},
        frequency_hz=mapper.frequency_hz,
    )
    write_csv(args.output / "clips.csv", rows)
    summary = dict(
        clips_per_set={
            s: sum(r["set"] == s for r in rows) for s in dict.fromkeys(r["set"] for r in rows)
        },
        phase_shape=list(phases[0]["ipd"].shape),
        frame_ms=1000 * mapper.frame_samples / rate,
        hop_ms=1000 * mapper.hop_samples / rate,
        stimulus=dataset["stimulus"]["wav"],
        noise=dataset["background_wav"],
    )
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
