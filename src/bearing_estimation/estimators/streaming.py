"""Streaming bearing estimation: audio blocks in, at most one estimate per block out.

``BearingStream.push(block)`` runs, for the channels of ``--array-geometry``:

- ``StreamingFeatures``: each completed 40 ms frame (20 ms hop, Hann, 300–4000 Hz bins) is
  turned once, on arrival, into each microphone's unit phasor Y / |Y| and its per-bin power,
  stored in ring buffers on the estimator's device. A window then only needs its levels
  (normalised to its loudest frame and bin) and the ring in time order, so the network input is
  ``phase_features`` of the same frames up to float16 rounding, without recomputing them: the
  phase against the reference microphone is u_m u_0*, for microphone 0 or, under a D4 test-time
  symmetry, for the permuted array's microphone 0.
- ``ActivityGate``: a frame is active when its band power is ``gate_db`` above the
  ``floor_percentile`` of the last ``floor_s`` of frame powers.
- every ``update_s``, when at least ``min_active`` of the window's frames are active, the
  network (``estimators/phase_inference.PhaseNetEstimator.infer``) and the template match.
- ``Tracker``: per-azimuth curves of accepted windows (peak ≥ ``min_score``) summed with
  exponential decay (``half_life_s``), forgotten after ``reset_s`` without one.

Only the newest due window of a block is estimated, so a stalled consumer skips windows rather
than falling behind. Times are stream times: the end of the window's last frame.
"""

from __future__ import annotations
import time
from collections import deque
from dataclasses import dataclass, field
import numpy as np
import torch
from bearing_estimation.estimators.heatmap import LEVEL_RANGE_DB
from bearing_estimation.estimators.phase_net import PATH_CLASSES, network_input


@dataclass
class Estimate:
    t_s: float
    azimuth_deg: float
    tracked_deg: float
    score: float
    active_fraction: float
    level_db: float  # mean level of the window's active frames
    floor_db: float
    path_probs: np.ndarray
    latency_ms: float
    curve: np.ndarray = field(repr=False)

    @property
    def path_class(self):
        return PATH_CLASSES[int(np.argmax(self.path_probs))]

    def row(self):
        return dict(
            t_s=round(self.t_s, 3),
            azimuth_deg=self.azimuth_deg,
            tracked_deg=self.tracked_deg,
            score=round(self.score, 4),
            active_fraction=round(self.active_fraction, 3),
            level_db=round(self.level_db, 2),
            floor_db=round(self.floor_db, 2),
            path_class=self.path_class,
            **{f"p_{c}": round(float(p), 4) for c, p in zip(PATH_CLASSES, self.path_probs)},
            latency_ms=round(self.latency_ms, 2),
        )


ROW_FIELDS = list(Estimate(0, 0, 0, 0, 0, 0, 0, np.zeros(len(PATH_CLASSES)), 0, None).row())


def _level(power):
    """Training levels: 0 at ``LEVEL_RANGE_DB`` below the loudest, 1 at it, float16-rounded."""
    db = 10 * torch.log10(power.clamp_min(1e-30))
    return (1 + (db - db.max()) / LEVEL_RANGE_DB).clamp(0, 1).half().float()


class StreamingFeatures:
    """Network inputs of the latest ``frames`` frames of a stream fed in blocks of any size."""

    def __init__(self, estimator, frames=25):
        self.mapper = estimator.mapper
        self.device = estimator.device
        self.frames = frames
        (bins, mics) = (len(self.mapper.bins), self.mapper.microphones)
        self.unit = torch.zeros(frames, bins, mics, dtype=torch.complex64, device=self.device)
        self.bin_power = torch.zeros(frames, bins, device=self.device)
        self.count = 0  # frames so far; frame j lives in ring slot j mod ``frames``
        self.pending = np.zeros((mics, 0), np.float32)
        self.permutations = torch.tensor(np.stack(estimator.permutations), device=self.device)

    def push(self, block):
        """Add ``block`` (samples, M); return the band power of each frame it completed."""
        self.pending = np.concatenate([self.pending, np.asarray(block, np.float32).T], axis=1)
        (size, hop) = (self.mapper.frame_samples, self.mapper.hop_samples)
        new = max(0, (self.pending.shape[1] - size) // hop + 1)
        if not new:
            return np.zeros(0)
        spectra = self.mapper.spectra(self.pending, np.arange(new) * hop)  # (new, bins, M)
        self.pending = self.pending[:, new * hop :]
        power = np.abs(spectra) ** 2
        kept = spectra[-self.frames :]  # after a stall only the newest frames can matter
        y = torch.from_numpy(kept).to(self.device)
        size_ = y.abs()
        unit = torch.where(size_ > 0, y / size_.clamp_min(1e-30), torch.zeros_like(y))
        slots = (self.count + torch.arange(new - len(kept), new, device=self.device)) % self.frames
        self.unit[slots] = unit
        self.bin_power[slots] = (y.abs() ** 2).mean(dim=-1)
        self.count += new
        return power.mean(axis=(1, 2))

    def window(self):
        """Network input (symmetries, frames, bins, 2P + 2) of the latest frames, oldest first."""
        order = (self.count + torch.arange(self.frames, device=self.device)) % self.frames
        unit = self.unit[order][..., self.permutations].movedim(2, 0)  # (S, T, F, M)
        ipd = unit[..., 1:] * unit[..., :1].conj()  # against each symmetry's microphone 0
        ipd = torch.stack([ipd.real, ipd.imag], dim=-1).half().float()
        power = self.bin_power[order]
        s = len(self.permutations)
        return network_input(
            ipd, _level(power.mean(dim=1))[None].expand(s, -1), _level(power.mean(dim=0))[None].expand(s, -1)
        )  # fmt: skip


class ActivityGate:
    """Frames whose band power is ``gate_db`` above a percentile floor of recent frames."""

    def __init__(self, gate_db, floor_frames, percentile):
        (self.gate_db, self.percentile) = (gate_db, percentile)
        self.history = deque(maxlen=floor_frames)
        self.floor_db = np.nan

    def update(self, power):
        db = 10 * np.log10(max(float(power), 1e-30))
        self.history.append(db)
        self.floor_db = float(np.percentile(self.history, self.percentile))
        return (db - self.floor_db >= self.gate_db, db)


class Tracker:
    """Exponentially decaying sum of direction curves; forgotten after a gap."""

    def __init__(self, azimuth_deg, half_life_s, reset_s):
        (self.azimuth_deg, self.half_life_s, self.reset_s) = (azimuth_deg, half_life_s, reset_s)
        (self.total, self.last_s) = (None, None)

    def update(self, curve, t_s):
        if self.total is None or t_s - self.last_s > self.reset_s:
            self.total = np.zeros_like(curve)
        else:
            self.total *= 0.5 ** ((t_s - self.last_s) / self.half_life_s)
        self.total += curve
        self.last_s = t_s
        return float(self.azimuth_deg[np.argmax(self.total)])


class BearingStream:
    def __init__(
        self, estimator, channels, clip_frames=25, update_s=0.02, min_active=0.6, gate_db=6.0,
        floor_s=10.0, floor_percentile=10.0, min_score=0.0, half_life_s=0.5, reset_s=1.5,
    ):  # fmt: skip
        if not 0 <= min_active <= 1 or update_s <= 0 or clip_frames < 1:
            raise ValueError("need 0 ≤ min_active ≤ 1, update_s > 0 and clip_frames ≥ 1")
        mapper = estimator.mapper
        if len(channels) != mapper.microphones:
            raise ValueError(
                f"{len(channels)} channels for a {mapper.microphones}-microphone array"
            )
        (self.estimator, self.channels) = (estimator, np.asarray(channels))
        (self.min_active, self.min_score) = (min_active, min_score)
        self.rate_hz = mapper.rate_hz
        self.hop_s = mapper.hop_samples / mapper.rate_hz
        self.every = max(1, round(update_s / self.hop_s))
        self.features = StreamingFeatures(estimator, clip_frames)
        self.gate = ActivityGate(gate_db, max(1, round(floor_s / self.hop_s)), floor_percentile)
        self.tracker = Tracker(estimator.azimuth_deg, half_life_s, reset_s)
        self.active = deque(maxlen=clip_frames)
        self.levels = deque(maxlen=clip_frames)
        (self.windows, self.estimates, self.latencies_ms) = (0, 0, [])

    @property
    def frames(self):
        return self.features.count

    def warm_up(self):
        """Run the network once, so CUDA start-up happens before the stream, not in it."""
        shape = (
            len(self.estimator.permutations),
            self.features.frames,
            len(self.estimator.mapper.bins),
            self.estimator.model.encode.in_features,
        )
        self.estimator.infer(torch.rand(shape, device=self.estimator.device))

    def push(self, block):
        """Feed ``block`` (samples, device channels); the newest due estimate, if any."""
        powers = self.features.push(np.asarray(block)[:, self.channels])
        due = False
        for count, power in enumerate(powers, start=self.frames - len(powers) + 1):
            (on, db) = self.gate.update(power)
            self.active.append(on)
            self.levels.append(db)
            due = due or (len(self.active) == self.active.maxlen and count % self.every == 0)
        return self._estimate() if due else None

    def _estimate(self):
        self.windows += 1
        hop = self.estimator.mapper.hop_samples
        t_s = ((self.frames - 1) * hop + self.estimator.mapper.frame_samples) / self.rate_hz
        active = np.array(self.active)
        fraction = float(active.mean())
        if fraction < self.min_active:
            return None
        start = time.perf_counter()
        out = self.estimator.infer(self.features.window())
        latency = 1000 * (time.perf_counter() - start)
        self.latencies_ms.append(latency)
        score = float(out["score"][0])
        if score < self.min_score:
            return None
        self.estimates += 1
        levels = np.array(self.levels)
        return Estimate(
            t_s=t_s,
            azimuth_deg=float(out["azimuth_deg"][0]),
            tracked_deg=self.tracker.update(out["curve"][0], t_s),
            score=score,
            active_fraction=fraction,
            level_db=float(levels[active].mean()) if active.any() else float("nan"),
            floor_db=self.gate.floor_db,
            path_probs=out["path_probs"][0],
            latency_ms=latency,
            curve=out["curve"][0],
        )
