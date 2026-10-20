"""Record a USB array without a GUI; preserve all input channels in a WAV."""

import argparse
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List inputs without recording")
    parser.add_argument("--device", default="UMA16", help="Unique device-name substring")
    parser.add_argument("--channels", type=int, default=16)
    parser.add_argument("--rate", type=int, default=48000)
    parser.add_argument("--seconds", type=float, default=10)
    parser.add_argument(
        "--countdown", type=int, default=3, help="Seconds to prepare before recording"
    )
    parser.add_argument(
        "--wait-for-enter", action="store_true", help="Wait for Enter before the countdown"
    )
    capture_mode = parser.add_mutually_exclusive_group()
    capture_mode.add_argument(
        "--playback", action="store_true", help="Show instructions for manual external playback"
    )
    capture_mode.add_argument(
        "--background",
        action="store_true",
        help="Record background only; do not speak or play audio",
    )
    parser.add_argument(
        "--output", type=Path, help="New outputs/<experiment>/<run-id> directory (must not exist)"
    )
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or args.seconds <= 0 or args.rate <= 0 or args.channels <= 0:
        parser.error("seconds, rate, and channels must be positive")
    frames = round(args.seconds * args.rate)
    if frames < 1:
        parser.error("seconds must produce at least one sample at the selected rate")
    if args.countdown < 0:
        parser.error("countdown must be non-negative")
    outputs_root = Path.cwd().resolve() / "outputs"
    if args.output is not None:
        args.output = args.output.resolve()
        if (
            not args.output.is_relative_to(outputs_root)
            or len(args.output.relative_to(outputs_root).parts) < 2
        ):
            parser.error("--output must be a new outputs/<experiment>/<run-id> directory")
        if args.output.exists():
            parser.error("Output directory already exists; choose a new run ID")

    try:
        import numpy as np
        import sounddevice as sd
        import soundfile as sf
    except ImportError as exc:
        parser.exit(
            1,
            f"Missing dependency: {exc}. Install requirements-recording.txt in your environment.\n",
        )

    devices = sd.query_devices()
    inputs = [(i, d) for i, d in enumerate(devices) if d["max_input_channels"] > 0]
    for index, info in inputs:
        print(f"[{index}] {info['name']} | {info['max_input_channels']} input channels")
    if args.list:
        return
    matches = [(i, d) for i, d in inputs if args.device.casefold() in d["name"].casefold()]
    if len(matches) != 1:
        parser.exit(
            1,
            f"Expected one matching input for {args.device!r}, found {len(matches)}. Use --device NAME.\n",
        )
    index, info = matches[0]
    if info["max_input_channels"] < args.channels:
        parser.exit(1, "Device has too few input channels; check its RAW/DSP mode.\n")
    sd.check_input_settings(
        device=index, channels=args.channels, samplerate=args.rate, dtype="float32"
    )

    print(
        f"\nReady: {info['name']}, {args.channels} channels, {args.rate} Hz, {args.seconds:g} seconds.",
        flush=True,
    )
    if args.playback:
        print(
            "재생 WAV를 시작 위치에 준비하세요. 녹음 시작 안내가 나오면 아이폰에서 한 번 재생하세요.",
            flush=True,
        )
    elif args.background:
        print(
            "배경소음만 녹음합니다. 재생하지 말고 배치를 유지하며 조용히 기다려 주세요.", flush=True
        )
    else:
        print("After RECORDING starts, speak for several seconds near the array.", flush=True)
    try:
        if args.wait_for_enter:
            input("준비되면 Enter를 누르세요. 그다음 카운트다운이 시작됩니다: ")
        for remaining in range(args.countdown, 0, -1):
            print(f"Starting in {remaining}... / 녹음 시작까지 {remaining}초", flush=True)
            time.sleep(1)
        started_utc = datetime.now(timezone.utc)
        started_kst = started_utc.astimezone(ZoneInfo("Asia/Seoul"))
        out = args.output or (
            outputs_root / "hardware_onboarding" / started_utc.strftime("%Y%m%dT%H%M%S.%fZ")
        )
        out.mkdir(parents=True, exist_ok=False)
        print(f"\nRun ID: {out.name}", flush=True)
        print(f"Started (UTC): {started_utc.isoformat()}", flush=True)
        print(f"Started (KST, UTC+09:00): {started_kst.isoformat()}", flush=True)
        print(f"Output directory: {out}", flush=True)
        audio = sd.rec(
            frames,
            samplerate=args.rate,
            channels=args.channels,
            dtype="float32",
            device=index,
        )
        print("\n● RECORDING / 녹음 시작", flush=True)
        if args.playback:
            print(
                "▶ 지금 아이폰에서 WAV를 한 번 재생하세요. 재생 후에는 조용히 기다려 주세요.",
                flush=True,
            )
        elif args.background:
            print("배경소음 녹음 중입니다. 재생·말소리 없이 배치를 유지해 주세요.", flush=True)
        else:
            print("Speak now. If macOS asks, allow microphone access.", flush=True)
        deadline = time.monotonic() + frames / args.rate
        while (remaining_s := deadline - time.monotonic()) > 0:
            print(f"\r녹음 중... 남은 시간 약 {math.ceil(remaining_s):2d}초", end="", flush=True)
            time.sleep(min(1, remaining_s))
        sd.wait()
        print("\r녹음 종료. WAV와 채널 진단을 저장합니다.          ", flush=True)
    except KeyboardInterrupt:
        sd.stop()
        parser.exit(130, "Recording cancelled; no WAV saved.\n")
    except EOFError:
        parser.exit(2, "No terminal input available; run interactively or omit --wait-for-enter.\n")
    status = str(sd.get_status())
    sf.write(out / "recording.wav", audio, args.rate, subtype="PCM_24")
    peak = np.max(np.abs(audio), axis=0)
    rms = np.sqrt(np.mean(audio.astype(np.float64) ** 2, axis=0))
    rms_db = 20 * np.log10(np.maximum(rms, 1e-12))
    clipped = np.mean(np.abs(audio) >= 0.999, axis=0)
    preview_channel = int(np.argmax(rms))
    if peak[preview_channel] > 0:
        preview = audio[:, preview_channel] * (0.8 / float(peak[preview_channel]))
        sf.write(out / "preview_mono_normalized.wav", preview, args.rate, subtype="PCM_24")
    report = {
        "device": dict(info),
        "device_index": index,
        "sample_rate_hz": args.rate,
        "channels": args.channels,
        "frames": len(audio),
        "duration_s": len(audio) / args.rate,
        "capture_mode": (
            "manual_external_playback"
            if args.playback
            else "background_only"
            if args.background
            else "speech_health_check"
        ),
        "countdown_s": args.countdown,
        "host_capture_request_utc": started_utc.isoformat(),
        "host_capture_request_kst": started_kst.isoformat(),
        "run_id": out.name,
        "output_directory": str(out.relative_to(Path.cwd().resolve())),
        "timing_note": "Host request time and displayed countdown are not audio sample timestamps; align playback from recorded audio",
        "portaudio_status": status,
        "peak": peak.tolist(),
        "rms_dbfs": rms_db.tolist(),
        "clipped_fraction": clipped.tolist(),
        "preview_channel_one_based": preview_channel + 1,
        "preview_note": "Normalized mono for listening only; use recording.wav for analysis",
        "channel_order": "original device order; geometry not verified",
    }
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("\nChannel  RMS(dBFS)  Peak    Clipped(%)")
    for i in range(args.channels):
        print(f"{i + 1:7d}  {rms_db[i]:9.1f}  {peak[i]:.4f}  {100 * clipped[i]:10.3f}")
    print(f"\nSaved: {(out / 'recording.wav').resolve()}")
    if peak[preview_channel] > 0:
        print(
            f"Listen: {(out / 'preview_mono_normalized.wav').resolve()} (channel {preview_channel + 1}, volume normalized)"
        )
    if status:
        print(f"Audio-stream warning: {status}")
    if not np.any(peak > 0):
        print("WARNING: All channels are zero. Check microphone permission and device connection.")
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(
            args.channels, 1, figsize=(12, max(4, args.channels * 0.7)), sharex=True
        )
        step = max(1, len(audio) // 5000)
        time_axis = np.arange(0, len(audio), step) / args.rate
        for i, ax in enumerate(np.atleast_1d(axes)):
            ax.plot(time_axis, audio[::step, i], linewidth=0.5)
            ax.set_ylabel(str(i + 1), rotation=0, labelpad=10)
            limit = max(float(peak[i]) * 1.1, 1e-6)
            ax.set_ylim(-limit, limit)
            ax.ticklabel_format(axis="y", style="sci", scilimits=(0, 0))
        np.atleast_1d(axes)[-1].set_xlabel("Time (s)")
        fig.suptitle(
            f"{info['name']} | Original device channel order | Each channel scaled separately"
        )
        fig.tight_layout()
        fig.savefig(out / "waveforms.png", dpi=120)
        plt.close(fig)
        print(f"Waveforms: {(out / 'waveforms.png').resolve()}")
    except ImportError:
        pass


if __name__ == "__main__":
    main()
