"""Clearer audio for ``live-bearing --viz`` takes, without touching the take's original files.

For each take folder (``takes/take-NNN``): the 16-channel ``audio.wav`` is steered, STFT frame by
STFT frame, to the bearing the stream tracked at that moment (``estimates.csv``, ``tracked_deg``,
read ``--lead-s`` later because an estimate describes the 0.52 s window that ends at its time) by
delay-and-sum with the array coordinates of ``--array-geometry`` (horizontal plane wave). That
averages away up to 10·log10(16) ≈ 12 dB of noise that differs between microphones (their own
self-noise, which dominates a quiet recording); below about 1 kHz the 12.6 cm array has little
directivity. A mild spectral subtraction follows: the noise spectrum is the mean of the quietest
``--noise-quantile`` of frames, subtracted ``--over`` times, never below ``--floor-db``; then a
``--highpass-hz`` high-pass (a ramp from 0.7× that frequency; the takes' rumble sits below
about 300 Hz, the played notes above 500 Hz) a level where the louder half of
50 ms frames averages ``--target-rms-dbfs``, and a look-ahead limiter at ``--peak-dbfs``.

Writes ``audio_v2.wav`` (mono, PCM_24), ``screen_with_audio_v2.mp4`` (the video stream of
``screen_with_audio.mp4`` copied, the new audio aligned with the take's recorded offset) and
``audio_v2.json`` (settings and before/after contrast: the 95th over the 10th percentile of
50 ms frame powers, for the plain channel mean and for v2).
"""

from __future__ import annotations
import argparse
import csv
import json
import shutil
import subprocess
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.ndimage import uniform_filter1d
from scipy.signal import istft, stft
from bearing_estimation.io.recordings import read_channel_geometry

C = 343.0
GEOMETRY = (
    "data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/calibration/geometry.json"
)


def tracked_bearing(take, lead_s):
    """Stream times and unit vectors of ``tracked_deg`` (circularly interpolated)."""
    rows = list(csv.DictReader(open(take / "estimates.csv")))
    t = np.array([float(r["t_s"]) for r in rows])
    a = np.radians([float(r["tracked_deg"]) for r in rows])

    def at(stream_s):
        q = np.clip(stream_s + lead_s, t[0], t[-1])
        return np.arctan2(np.interp(q, t, np.sin(a)), np.interp(q, t, np.cos(a)))

    return at


def contrast_db(x, rate):
    """95th over 10th percentile of 50 ms frame power: how far sound stands above the noise."""
    n = rate // 20
    p = (x[: len(x) // n * n].reshape(-1, n) ** 2).mean(axis=1) + 1e-30
    return float(10 * np.log10(np.percentile(p, 95) / np.percentile(p, 10)))


def highpassed_mean(audio, rate, cutoff_hz):
    from scipy.signal import butter, sosfiltfilt

    return sosfiltfilt(butter(4, cutoff_hz, "highpass", fs=rate, output="sos"), audio.mean(axis=1))


def level(y, rate, target_rms_dbfs, peak_dbfs):
    """Gain so the louder half of 50 ms frames has ``target_rms_dbfs``; peaks above
    ``peak_dbfs`` are limited (5 ms look-ahead, 80 ms release) instead of lowering everything."""
    from scipy.ndimage import minimum_filter1d
    from scipy.signal import lfilter

    n = rate // 20
    frames = (y[: len(y) // n * n].reshape(-1, n) ** 2).mean(axis=1)
    loud = frames[frames >= np.median(frames)].mean()
    y = y * 10 ** (target_rms_dbfs / 20) / np.sqrt(max(loud, 1e-30))
    ceiling = 10 ** (peak_dbfs / 20)
    need = np.minimum(1.0, ceiling / np.maximum(np.abs(y), 1e-12))
    ahead = int(0.005 * rate)
    need = minimum_filter1d(need, 2 * ahead + 1)
    release = np.exp(-1 / (0.08 * rate))
    # smooth upward (release) only; reductions take effect at once via the look-ahead minimum
    smooth = 1 - lfilter([1 - release], [1, -release], 1 - need)
    gain = np.minimum(need, smooth)
    y = np.clip(y * gain, -ceiling, ceiling)
    reduction = -20 * np.log10(gain)
    return y, dict(
        limiter_reduction_db_p99=float(np.percentile(reduction, 99)),
        limiter_reduction_db_max=float(reduction.max()),
        limited_fraction=float(np.mean(reduction > 1.0)),
    )


def enhance(audio, rate, xyz, bearing_at, stream_start_s, args):
    nfft, hop = args.nfft, args.nfft // 4
    (f, t, X) = stft(audio.T, rate, window="hann", nperseg=nfft, noverlap=nfft - hop)  # (M,F,T)
    azimuth = bearing_at(stream_start_s + t)
    u = np.stack([np.cos(azimuth), np.sin(azimuth), np.zeros_like(azimuth)], axis=1)  # (T, 3)
    delays = xyz @ u.T / C  # (M, T): how much earlier each microphone hears the source
    Y = np.empty(X.shape[1:], np.complex128)
    for start in range(0, X.shape[2], 512):
        sl = slice(start, start + 512)
        align = np.exp(-2j * np.pi * f[None, :, None] * delays[:, None, sl])
        Y[:, sl] = (X[:, :, sl] * align).mean(axis=0)
    # mild spectral subtraction against the quietest frames
    power = uniform_filter1d(np.abs(Y) ** 2, size=5, axis=1)
    frame_energy = power[(f >= 100) & (f <= 8000)].sum(axis=0)
    quiet = frame_energy <= np.quantile(frame_energy, args.noise_quantile)
    noise = power[:, quiet].mean(axis=1, keepdims=True)
    floor = 10 ** (args.floor_db / 20)
    gain = np.sqrt(np.clip(1 - args.over * noise / np.maximum(power, 1e-30), floor**2, 1))
    gain = uniform_filter1d(uniform_filter1d(gain, size=3, axis=0), size=3, axis=1)
    highpass = np.clip((f - 0.7 * args.highpass_hz) / (0.3 * args.highpass_hz), 0, 1)[:, None]
    gain *= highpass
    (_, beam) = istft(Y * highpass, rate, window="hann", nperseg=nfft, noverlap=nfft - hop)
    (_, y) = istft(Y * gain, rate, window="hann", nperseg=nfft, noverlap=nfft - hop)
    y = y[: len(audio)]
    (y, info_level) = level(y, rate, args.target_rms_dbfs, args.peak_dbfs)
    info = dict(noise_frames=int(quiet.sum()), frames=int(len(t)))
    info["contrast_db_beam_only"] = contrast_db(beam[: len(audio)], rate)
    info.update(info_level)
    return y, info


def steering_check(audio, rate, xyz, azimuth_deg):
    """Delay-and-sum power above 1 kHz over azimuth: its peak should sit near the tracked one."""
    (f, _, X) = stft(audio.T, rate, window="hann", nperseg=1024, noverlap=768)
    keep = (f >= 1000) & (f <= 8000)
    (f, X) = (f[keep], X[:, keep])
    grid = np.arange(0, 360, 5.0)
    power = []
    for a in np.radians(grid):
        d = xyz @ np.array([np.cos(a), np.sin(a), 0.0]) / C
        power.append(
            np.mean(
                np.abs((X * np.exp(-2j * np.pi * f[None, :, None] * d[:, None, None])).mean(axis=0))
                ** 2
            )
        )
    best = float(grid[int(np.argmax(power))])
    return best, float(abs((best - azimuth_deg + 180) % 360 - 180))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("takes", nargs="+", type=Path, help="takes/take-NNN folders")
    parser.add_argument("--array-geometry", type=Path, default=Path(GEOMETRY))
    parser.add_argument("--lead-s", type=float, default=0.26)
    parser.add_argument("--nfft", type=int, default=1024)
    parser.add_argument("--noise-quantile", type=float, default=0.2)
    parser.add_argument("--over", type=float, default=1.5)
    parser.add_argument("--floor-db", type=float, default=-15.0)
    parser.add_argument("--highpass-hz", type=float, default=250.0)
    parser.add_argument("--peak-dbfs", type=float, default=-2.0)
    parser.add_argument("--target-rms-dbfs", type=float, default=-20.0)
    args = parser.parse_args()
    ffmpeg = shutil.which("ffmpeg")
    for take in args.takes:
        meta = json.loads((take / "take.json").read_text())
        (audio, rate) = sf.read(take / "audio.wav", dtype="float32", always_2d=True)
        (geometry, channels, _) = read_channel_geometry(args.array_geometry, audio.shape[1])
        audio = audio[:, channels].astype(np.float64)
        xyz = np.asarray(geometry.xyz_m, float)
        bearing_at = tracked_bearing(take, args.lead_s)
        (y, info) = enhance(audio, rate, xyz, bearing_at, meta["stream_start_s"], args)
        sf.write(take / "audio_v2.wav", y, rate, subtype="PCM_24")
        middle = meta["stream_start_s"] + len(audio) / rate / 2
        tracked_mid = float(np.degrees(bearing_at(np.array([middle - args.lead_s])))[0] % 360)
        mid = slice(int(len(audio) / 2 - rate), int(len(audio) / 2 + rate))
        (srp_deg, srp_err) = steering_check(audio[mid], rate, xyz, tracked_mid)
        report = dict(
            settings={k: (str(v) if isinstance(v, Path) else v) for k, v in vars(args).items() if k != "takes"},
            **info,
            contrast_db_channel_mean=contrast_db(audio.mean(axis=1), rate),
            contrast_db_channel_mean_highpass=contrast_db(highpassed_mean(audio, rate, args.highpass_hz), rate),
            contrast_db_v2=contrast_db(y, rate),
            steering_check=dict(tracked_deg=tracked_mid, delay_and_sum_peak_deg=srp_deg, difference_deg=srp_err),
        )  # fmt: skip
        offset = meta["mux"]["video_minus_audio_start_s"]
        if ffmpeg and (take / "screen_with_audio.mp4").exists():
            audio_in = ["-ss", f"{offset:.3f}"] if offset >= 0 else ["-itsoffset", f"{-offset:.3f}"]
            command = [
                ffmpeg, "-y", "-loglevel", "error", "-i", "screen_with_audio.mp4", *audio_in,
                "-i", "audio_v2.wav", "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                "screen_with_audio_v2.mp4",
            ]  # fmt: skip
            done = subprocess.run(command, cwd=take, capture_output=True, text=True)
            report["mux"] = dict(command=" ".join(command[1:]), returncode=done.returncode,
                                 video_minus_audio_start_s=offset, stderr=done.stderr[-2000:] or None)  # fmt: skip
        (take / "audio_v2.json").write_text(json.dumps(report, indent=2) + "\n")
        print(
            f"{take}: contrast {report['contrast_db_channel_mean']:.1f} → {report['contrast_db_v2']:.1f} dB, "
            f"steering check {tracked_mid:.0f}° vs delay-and-sum peak {srp_deg:.0f}°, "
            f"mp4 {'ok' if report.get('mux', {}).get('returncode') == 0 else 'not written'}"
        )


if __name__ == "__main__":
    main()
