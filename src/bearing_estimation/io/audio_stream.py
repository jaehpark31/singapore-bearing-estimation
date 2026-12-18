"""Multichannel audio as a stream of float32 blocks (samples, channels): a live input device or a
recording read in the same block size, so a replay runs through the same code as live capture."""

from __future__ import annotations
import queue
from pathlib import Path
import numpy as np


class LiveSource:
    """All input channels of the one device whose name contains ``name`` (PortAudio through
    ``sounddevice``). The callback only copies blocks into a queue; ``blocks`` hands over
    everything queued at once, so a slow consumer catches up instead of drifting behind."""

    def __init__(self, name, rate_hz, blocksize, latency="high"):
        import sounddevice as sd

        self.sd = sd
        found = [
            (i, d)
            for (i, d) in enumerate(sd.query_devices())
            if d["max_input_channels"] > 0 and name.casefold() in d["name"].casefold()
        ]
        if len(found) != 1:
            names = [d["name"] for (_, d) in found]
            raise ValueError(f"expected one input device matching {name!r}, found {names}")
        (self.index, info) = found[0]
        (self.name, self.channels) = (info["name"], info["max_input_channels"])
        (self.rate_hz, self.blocksize, self.latency) = (rate_hz, blocksize, latency)
        sd.check_input_settings(
            self.index, channels=self.channels, samplerate=rate_hz, dtype="float32"
        )
        self.queue = queue.Queue()
        self.overflows = 0
        self.input_latency_s = None

    def _callback(self, data, frames, timing, status):
        if status.input_overflow:
            self.overflows += 1
        self.queue.put(data.copy())

    def blocks(self):
        stream = self.sd.InputStream(
            device=self.index,
            channels=self.channels,
            samplerate=self.rate_hz,
            dtype="float32",
            blocksize=self.blocksize,
            latency=self.latency,
            callback=self._callback,
        )
        with stream:
            self.input_latency_s = float(stream.latency)
            while True:
                try:
                    parts = [self.queue.get(timeout=2.0)]
                except queue.Empty:
                    raise ValueError(f"{self.name}: no audio for 2 s; is it in use elsewhere?")
                while not self.queue.empty():
                    parts.append(self.queue.get_nowait())
                yield np.concatenate(parts)


class WavSource:
    """A recording read in blocks of ``blocksize`` samples, as fast as they are consumed."""

    def __init__(self, path, blocksize):
        import soundfile as sf

        self.sf = sf
        info = sf.info(path)
        (self.path, self.name, self.channels) = (path, Path(path).name, info.channels)
        (self.rate_hz, self.blocksize, self.overflows) = (info.samplerate, blocksize, 0)
        self.input_latency_s = None

    def blocks(self):
        with self.sf.SoundFile(self.path) as f:
            yield from f.blocks(blocksize=self.blocksize, dtype="float32", always_2d=True)
