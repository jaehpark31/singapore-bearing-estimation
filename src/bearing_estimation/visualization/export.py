"""Palette-stable GIF and optional portable FFmpeg video export."""

from __future__ import annotations

import json
import shutil
import subprocess

import numpy as np
from PIL import Image


def ffmpeg_executable():
    binary = shutil.which("ffmpeg")
    if binary:
        return binary
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise ValueError(
            "MP4 needs ffmpeg; install python -m pip install -e '.[video]' or omit --video"
        ) from None


def export_animation(view, context, output, fps, video):
    from .scene import render
    from .style import plt

    if not 1 <= fps <= 50:
        raise ValueError("--fps must be between 1 and 50")
    times = view["time"]
    duration = times[-1] - times[0] + view["window_s"]
    target = times[0] + np.arange(max(1, round(duration * fps))) / fps
    indices = [int(np.argmin(np.abs(times - time))) for time in target]
    frames = []
    for index in indices:
        figure = render(view, index, context)
        figure.set_dpi(100)
        figure.canvas.draw()
        frame = Image.fromarray(np.asarray(figure.canvas.buffer_rgba()).copy()).convert("RGB")
        frames.append(frame.resize((1120, 640), Image.Resampling.LANCZOS))
        plt.close(figure)
    # Derive one palette from thumbnails across the whole scene, not only frame one.
    montage = Image.new("RGB", (112 * len(frames), 64))
    for index, frame in enumerate(frames):
        montage.paste(frame.resize((112, 64)), (112 * index, 0))
    palette = montage.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    gif_frames = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    # GIF times have 10 ms granularity. Carry rounding over the complete timeline.
    ends = np.rint(np.arange(len(frames) + 1) * 100 / fps).astype(int) * 10
    durations = np.diff(ends).tolist()
    path = output / "scene.gif"
    gif_frames[0].save(
        path,
        save_all=True,
        append_images=gif_frames[1:],
        duration=durations,
        disposal=2,
        loop=0,
        optimize=False,
    )
    with Image.open(path) as image:
        observed_duration = 0
        for index in range(image.n_frames):
            image.seek(index)
            observed_duration += image.info["duration"]
        encoded_frames = image.n_frames
        if (
            not 1 <= encoded_frames <= len(frames)
            or image.size != (1120, 640)
            or observed_duration != sum(durations)
        ):
            raise ValueError("GIF dimensions/frame count/timing did not survive encoding")
    if video:
        command = [
            ffmpeg_executable(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "1120x640",
            "-r",
            str(fps),
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str((output / "scene.mp4").resolve()),
        ]
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for frame in frames:
                process.stdin.write(frame.tobytes())
            process.stdin.close()
            errors = process.stderr.read().decode("utf-8", errors="replace")
            if process.wait() != 0:
                raise ValueError(f"FFmpeg encoding failed: {errors}")
        except BrokenPipeError:
            raise ValueError("FFmpeg stopped before all frames were encoded") from None
        # Decode the complete output to catch truncated/corrupt encodes.
        subprocess.run(
            [
                ffmpeg_executable(),
                "-v",
                "error",
                "-i",
                str(output / "scene.mp4"),
                "-f",
                "null",
                "-",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    manifest = dict(
        frames=len(frames),
        gif_encoded_frames=encoded_frames,
        fps_requested=fps,
        encoded_duration_ms=observed_duration,
        size=[1120, 640],
        source_frame_indices=indices,
        source_frame_center_s=[float(times[i]) for i in indices],
        ray_note="Illustrative geometric paths; amplitudes and high-order RIR paths are not drawn",
        outputs=["scene.gif"] + (["scene.mp4"] if video else []),
    )
    (output / "animation.json").write_text(json.dumps(manifest, indent=2) + "\n")
