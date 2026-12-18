"""Known-direction check of the array frame and a PhaseNet checkpoint from live recordings.

Each ``AZIMUTH=RUN`` is a ``bearing live-bearing --save-audio`` run (or a WAV) recorded with one
source at that azimuth in the array frame (+x front, opposite the USB extension; +y left;
counter-clockwise). Its 0.52 s windows, every ``--step-frames``, are kept when ≥ ``--min-active``
of their frames are ``--gate-db`` above the noise floor: the median frame power of ``--background``
(a silent run), else the recording's own 10th percentile. Each kept window is estimated by the
network (plain and D4 TTA) and SRP-PHAT.

Per direction: the circular median estimate, its error and the share of windows within 10° and
20°. Then the D4 transform θ → s·θ + 90k that best maps the truths to the medians: identity means
the channel order and axes of ``--array-geometry`` match the hardware; a mirror (s = −1) or a
quarter turn (k ≠ 0) means they do not. The mean residual is the array's yaw misalignment.
"""

from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
from bearing_estimation.estimators.phase_inference import PhaseNetEstimator
from bearing_estimation.io.recordings import read_channel_geometry


def error_deg(a, b):
    return np.abs((np.asarray(a, float) - np.asarray(b, float) + 180) % 360 - 180)


def circular_median(deg):
    grid = np.arange(0, 360, 0.5)
    return float(grid[error_deg(np.asarray(deg)[None], grid[:, None]).sum(axis=1).argmin()])


def audio_of(path):
    path = Path(path)
    (audio, rate) = sf.read(path / "recording.wav" if path.is_dir() else path, always_2d=True)
    if rate != 48000:
        raise ValueError(f"{path}: {rate} Hz, expected 48000")
    return audio


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("runs", nargs="+", help="AZIMUTH=live-bearing run directory or WAV")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--array-geometry", type=Path, required=True)
    parser.add_argument("--background", type=Path, help="silent run (or WAV) for the noise floor")
    parser.add_argument("--gate-db", type=float, default=6.0)
    parser.add_argument("--min-active", type=float, default=0.6)
    parser.add_argument("--step-frames", type=int, default=5)
    parser.add_argument("--clip-frames", type=int, default=25)
    parser.add_argument("--output", type=Path, help="write the summary JSON here")
    args = parser.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    (geometry, channels, _) = read_channel_geometry(args.array_geometry, 16)
    plain = PhaseNetEstimator(args.checkpoint, geometry.xyz_m, device)
    tta = PhaseNetEstimator(args.checkpoint, geometry.xyz_m, device, tta=True)
    mapper = plain.mapper

    def spectra_of(path):
        return mapper.all_spectra(audio_of(path)[:, channels].T)

    def level_db(spectra):
        return 10 * np.log10(np.maximum((np.abs(spectra) ** 2).mean(axis=(1, 2)), 1e-30))

    summary = dict(checkpoint=str(args.checkpoint), gate_db=args.gate_db, directions=[])
    floor = None
    if args.background:
        spectra = spectra_of(args.background)
        floor = float(np.median(level_db(spectra)))
        ambient = dict(
            floor_db=floor,
            srp_deg=mapper.srp_deg(spectra),
            network_deg=float(plain.estimate(spectra[: args.clip_frames])["azimuth_deg"][0]),
        )
        summary["background"] = ambient
        print(f"background: floor {floor:.1f} dB, ambient direction SRP-PHAT "
              f"{ambient['srp_deg']:.0f}°, network {ambient['network_deg']:.0f}°")  # fmt: skip
    print(
        f"\n{'truth':>6} {'windows':>8} {'SNR':>6} | {'network':^22} | {'network+TTA':^22} | {'SRP-PHAT':^22}"
    )
    print(f"{'':>6} {'':>8} {'dB':>6} | " + " | ".join(["median  err  ≤10° ≤20°"] * 3))  # fmt: skip
    for item in args.runs:
        (truth, run) = item.split("=", 1)
        truth = float(truth) % 360
        spectra = spectra_of(run)
        db = level_db(spectra)
        run_floor = floor if floor is not None else float(np.percentile(db, 10))
        active = db >= run_floor + args.gate_db
        starts = np.arange(0, len(spectra) - args.clip_frames + 1, args.step_frames)
        keep = [s for s in starts if active[s : s + args.clip_frames].mean() >= args.min_active]
        entry = dict(truth_deg=truth, run=run, windows=len(keep), of_windows=len(starts))
        summary["directions"].append(entry)
        if not keep:
            print(f"{truth:6.0f} {0:>8}  no active windows: is the source loud enough?")
            continue
        clips = np.stack([spectra[s : s + args.clip_frames] for s in keep])
        entry["snr_db"] = float(np.median(db[active]) - run_floor)
        cells = []
        for name, deg in (
            ("network", plain.estimate(clips)["azimuth_deg"]),
            ("network_tta", tta.estimate(clips)["azimuth_deg"]),
            ("srp", np.array([mapper.srp_deg(c) for c in clips])),
        ):
            e = error_deg(deg, truth)
            median = circular_median(deg)
            entry[name] = dict(
                median_deg=median,
                median_error_deg=float(error_deg(median, truth)),
                mae_deg=float(e.mean()),
                within_10deg=float(np.mean(e <= 10)),
                within_20deg=float(np.mean(e <= 20)),
                estimates_deg=[float(d) for d in deg],
            )
            cells.append(
                f"{median:5.0f}° {error_deg(median, truth):4.0f}° {np.mean(e <= 10):4.0%} {np.mean(e <= 20):4.0%}"
            )
        print(
            f"{truth:6.0f} {len(keep):>4}/{len(starts):<3} {entry['snr_db']:6.1f} | "
            + " | ".join(cells)
        )

    measured = [d for d in summary["directions"] if "network_tta" in d]
    if len(measured) >= 2:
        truths = np.array([d["truth_deg"] for d in measured])
        print()
        for name in ("network_tta", "srp"):
            medians = np.array([d[name]["median_deg"] for d in measured])
            fits = []
            for k in range(4):
                for s in (1, -1):
                    mapped = (s * truths + 90 * k) % 360
                    fits.append((error_deg(medians, mapped).mean(), k, s, mapped))
            (cost, k, s, mapped) = min(fits, key=lambda f: f[0])
            offset = (medians - mapped + 180) % 360 - 180
            verdict = "identity: channels and axes match the geometry" if (k, s) == (0, 1) else (
                f"θ → {'−' if s < 0 else ''}θ + {90 * k}°: the geometry does NOT match the hardware"
            )  # fmt: skip
            summary[f"{name}_transform"] = dict(
                k=k, s=s, mean_error_deg=float(cost), mean_offset_deg=float(offset.mean())
            )
            print(f"{name:>12}: best D4 fit {verdict} (mean residual {cost:.1f}°, "
                  f"mean offset {offset.mean():+.1f}° = array yaw misalignment)")  # fmt: skip
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(summary, indent=2) + "\n")
        print(f"\nwrote {args.output}")


if __name__ == "__main__":
    main()
