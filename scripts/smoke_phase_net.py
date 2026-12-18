"""Smoke test of PhaseNet checkpoints on synthetic array audio, before using them on a device.

Per checkpoint: strict load into ``PhaseNet``; finite outputs of the right shapes; bearing error
on far-field plane waves (no room) and on image-source rooms (pyroomacoustics, RT60 0.3–0.6 s),
both with speech-like sources and 20 dB sensor noise, with and without D4 TTA, beside the
SRP-PHAT baseline; batch-1 latency. Also checks that the incremental features of
``live-bearing`` (``estimators/streaming``), fed in blocks of any size, equal the offline
features of the same frames. The networks never saw these signals, rooms or this noise:
expect errors of a few degrees, not the paper numbers.

    .venv/bin/python scripts/smoke_phase_net.py ../d4/*/model.pt \
        --array-geometry data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/calibration/geometry.json
"""

from __future__ import annotations
import argparse
import time
from pathlib import Path
import numpy as np
import torch
from bearing_estimation.estimators.phase_inference import PhaseNetEstimator, clip_spectra
from bearing_estimation.estimators.streaming import StreamingFeatures
from bearing_estimation.io.recordings import read_channel_geometry

RATE = 48000
C = 343.0


def speech_like(seconds, rng):
    """Voiced harmonics on a gliding f0 plus breath noise, under a 3–5 Hz syllable envelope."""
    t = np.arange(round(seconds * RATE)) / RATE
    f0 = rng.uniform(100, 220) * (1 + 0.15 * np.sin(2 * np.pi * rng.uniform(0.3, 1.0) * t))
    phase = 2 * np.pi * np.cumsum(f0) / RATE
    voiced = sum(np.sin(h * phase + rng.uniform(0, 2 * np.pi)) / h for h in range(1, 30))
    envelope = (
        np.clip(np.sin(2 * np.pi * rng.uniform(3, 5) * t + rng.uniform(0, 6)), 0, None) ** 1.5
    )
    return envelope * (voiced + 0.3 * rng.standard_normal(len(t)))


def plane_wave(signal, xyz, azimuth_deg, elevation_deg):
    """(M, samples): microphone p leads the origin by p·u / c (fractional, via the FFT)."""
    (a, e) = np.deg2rad([azimuth_deg, elevation_deg])
    lead_s = xyz @ np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)]) / C
    n = len(signal) + 4096
    spectrum = np.fft.rfft(signal, n)[None] * np.exp(
        2j * np.pi * np.fft.rfftfreq(n, 1 / RATE)[None] * lead_s[:, None]
    )
    return np.fft.irfft(spectrum, n)[:, : len(signal)]


def add_noise(audio, snr_db, rng):
    noise = rng.standard_normal(audio.shape)
    return audio + noise * np.sqrt(np.mean(audio**2) / np.mean(noise**2) / 10 ** (snr_db / 10))


def room_audio(signal, xyz, rng):
    """Image-source room: array 1.0–1.4 m up, source 1–3 m away. Returns audio, azimuth, elevation."""
    import pyroomacoustics as pra

    size = np.array([rng.uniform(4, 8), rng.uniform(4, 7), rng.uniform(2.6, 3.2)])
    rt60 = rng.uniform(0.3, 0.6)
    (absorption, order) = pra.inverse_sabine(rt60, size)
    center = np.array([rng.uniform(1.5, size[0] - 1.5), rng.uniform(1.5, size[1] - 1.5), 0])
    center[2] = rng.uniform(1.0, 1.4)
    while True:
        (azimuth, distance) = (rng.uniform(0, 360), rng.uniform(1.0, 3.0))
        source = center + [
            distance * np.cos(np.deg2rad(azimuth)),
            distance * np.sin(np.deg2rad(azimuth)),
            rng.uniform(-0.3, 0.5),
        ]
        if np.all((source > 0.3) & (source < size - 0.3)):
            break
    room = pra.ShoeBox(size, fs=RATE, materials=pra.Material(absorption), max_order=min(order, 17))
    room.add_source(source, signal=signal)
    room.add_microphone_array((center + xyz).T)
    room.simulate()
    offset = source - center
    elevation = np.rad2deg(np.arctan2(offset[2], np.hypot(*offset[:2])))
    return (room.mic_array.signals[:, : len(signal)], azimuth, elevation)


def error_deg(a, b):
    return np.abs((np.asarray(a) - np.asarray(b) + 180) % 360 - 180)


def describe(errors):
    e = np.asarray(errors)
    return f"MAE {e.mean():5.1f}°  median {np.median(e):4.1f}°  ≤5° {np.mean(e <= 5):4.0%}  ≤10° {np.mean(e <= 10):4.0%}"


def scenes(xyz, rng, mapper, kind, count, clips_per_scene=4):
    """Spectra (clips, 25, bins, M), truth azimuths and SRP-PHAT estimates."""
    (spectra, truth, srp) = ([], [], [])
    for i in range(count):
        signal = speech_like(3.0, rng)
        if kind == "plane":
            azimuth = 360 * i / count + rng.uniform(-3, 3)
            audio = plane_wave(signal, xyz, azimuth, rng.uniform(0, 30))
        else:
            (audio, azimuth, _) = room_audio(signal, xyz, rng)
        audio = add_noise(audio, 20.0, rng)
        for first in np.linspace(15, 110, clips_per_scene).astype(int):
            clip = clip_spectra(mapper, audio, first)
            spectra.append(clip)
            truth.append(azimuth % 360)
            srp.append(mapper.srp_deg(clip))
    return (np.stack(spectra), np.array(truth), np.array(srp))


def latency_ms(estimator, clip, repeats=20):
    estimator.estimate(clip)
    times = []
    for _ in range(repeats):
        if estimator.device.type == "cuda":
            torch.cuda.synchronize()
        start = time.perf_counter()
        estimator.estimate(clip)
        if estimator.device.type == "cuda":
            torch.cuda.synchronize()
        times.append(1000 * (time.perf_counter() - start))
    return float(np.median(times))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("checkpoints", nargs="+", type=Path)
    parser.add_argument("--array-geometry", type=Path, required=True)
    parser.add_argument("--plane-scenes", type=int, default=36)
    parser.add_argument("--room-scenes", type=int, default=24)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    xyz = read_channel_geometry(args.array_geometry, 16)[0].xyz_m
    cuda = torch.cuda.is_available()
    print(
        f"torch {torch.__version__}, {'CUDA ' + torch.cuda.get_device_name(0) if cuda else 'CPU only'}"
    )

    # Streaming features, fed in blocks of any size (and one stall), must equal offline ones.
    device = "cuda" if cuda else "cpu"
    rng = np.random.default_rng(args.seed)
    audio = np.stack([speech_like(3.0, rng) for _ in range(16)]).astype(np.float32)
    for tta in (False, True):
        probe = PhaseNetEstimator(args.checkpoints[0], xyz, device, tta=tta)
        stream = StreamingFeatures(probe, 25)
        (worst, at, checked) = (0.0, 0, 0)
        while at < audio.shape[1]:
            size = 60000 if checked == 3 else int(rng.integers(1, 3000))  # one 1.25 s stall
            stream.push(audio[:, at : at + size].T)
            at += size
            if stream.count >= 25:
                offline = probe.features(probe.mapper.all_spectra(audio[:, :at])[None, -25:])
                worst = max(worst, float((stream.window() - offline).abs().max()))
                checked += 1
        assert worst < 2e-3, f"streaming features differ from offline ones by {worst}"
        print(f"streaming == offline features{' (D4 TTA)' if tta else ''}: OK over {checked} "
              f"windows, random blocks and a stall, max |diff| {worst:.1e} (float16 rounding)")  # fmt: skip
    probe = PhaseNetEstimator(args.checkpoints[0], xyz, "cpu")

    rng = np.random.default_rng(args.seed)
    data = {
        "plane": scenes(xyz, rng, probe.mapper, "plane", args.plane_scenes),
        "room": scenes(xyz, rng, probe.mapper, "room", args.room_scenes),
    }
    for kind, (_, truth, srp) in data.items():
        print(f"{kind:>5}: {len(truth)} clips · SRP-PHAT  {describe(error_deg(srp, truth))}")

    for checkpoint in args.checkpoints:
        name = checkpoint.parent.name
        plain = PhaseNetEstimator(checkpoint, xyz, device)
        tta = PhaseNetEstimator(checkpoint, xyz, device, tta=True)
        out = plain.estimate(data["plane"][0][:2])
        assert out["curve"].shape == (2, 180) and out["path_probs"].shape == (2, 4)
        assert np.isfinite(out["curve"]).all() and np.allclose(
            out["path_probs"].sum(1), 1, atol=1e-4
        )
        print(f"\n== {name}: {plain.arch}, {plain.parameters:,} parameters, strict load OK, "
              f"elevations {plain.elevations_deg}")  # fmt: skip
        for kind, (spectra, truth, _) in data.items():
            for label, estimator in (("plain", plain), ("D4 TTA", tta)):
                estimate = np.concatenate(
                    [estimator.estimate(spectra[i : i + 32])["azimuth_deg"] for i in range(0, len(spectra), 32)]
                )  # fmt: skip
                print(f"  {kind:>5} {label:>6}: {describe(error_deg(estimate, truth))}")
        clip = data["room"][0][0]
        timing = [
            f"{label} {latency_ms(e, clip):.1f} ms"
            for label, e in (("GPU" if cuda else "CPU", plain), ("+TTA", tta))
        ]
        if cuda:
            timing.append(
                f"CPU {latency_ms(PhaseNetEstimator(checkpoint, xyz, 'cpu'), clip, 5):.1f} ms"
            )
        print("  batch-1 latency: " + ", ".join(timing))


if __name__ == "__main__":
    main()
