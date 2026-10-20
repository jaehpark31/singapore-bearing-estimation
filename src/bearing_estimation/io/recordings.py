"""Read recorded audio without mixing channels, rescaling levels or assuming geometry."""

from pathlib import Path
import numpy as np
import soundfile as sf


def read_recording(path: Path):
    audio, rate = sf.read(path, dtype="float64", always_2d=True)
    if not audio.size or not np.isfinite(audio).all():
        raise ValueError(f"audio must be nonempty and finite: {path}")
    return audio, rate
