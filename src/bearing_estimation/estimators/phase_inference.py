"""Bearing from raw multichannel spectra with a trained PhaseNet checkpoint (requires PyTorch).

Inputs are the training features (``estimators/heatmap``): per clip, Hann-windowed 40 ms frames at
a 20 ms hop (48 kHz) of the 300–4000 Hz bins, reduced by ``phase_features`` to the phase of
microphones 1…M−1 against microphone 0 and the frame and bin levels. The network's direct-path
IPD is matched against far-field plane-wave templates over the 2° azimuth grid × the training
elevations, as ``experiments/phase_training`` estimates. The per-azimuth ``curve`` is the best
cosine similarity over elevation, in [−1, 1]; its argmax is the training estimate.

``tta`` also runs the eight D4 symmetries of the square array (each a microphone permutation, the
augmentation the network trained with), maps each curve back to the array frame and averages them.

Azimuth is in the array frame of ``--array-geometry``: from +x towards +y (UMA-16: +x front,
opposite the USB extension; +y left).
"""

from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import torch
from bearing_estimation.estimators.heatmap import Heatmapper, phase_features
from bearing_estimation.estimators.phase_net import (
    PATH_CLASSES,
    PhaseNet,
    d4_permutations,
    direct_path_ipd,
    network_input,
)

DEFAULT_ELEVATIONS_DEG = (0, 10, 20, 30, 40, 50, 60)
GRID_DEG = 2


def training_elevations(checkpoint):
    """``--elevations-deg`` of the checkpoint's training run (``run.json`` beside it), else the
    ``train-phase-net`` default."""
    run = Path(checkpoint).with_name("run.json")
    if run.is_file():
        options = json.loads(run.read_text()).get("options", {})
        return tuple(options.get("elevations_deg", DEFAULT_ELEVATIONS_DEG))
    return DEFAULT_ELEVATIONS_DEG


class PhaseNetEstimator:
    def __init__(
        self, checkpoint, xyz_m, device="cpu", elevations_deg=None, tta=False, rate_hz=48000,
        max_batch=32,
    ):  # fmt: skip
        self.max_batch = max_batch  # network inputs per call: Mamba's scan is quadratic in bins
        saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
        if saved.get("target", "dp-ipd-phase") != "dp-ipd-phase" or saved.get(
            "map_input", "none"
        ) not in (None, "none"):
            raise ValueError(f"{checkpoint}: not a direct-path IPD PhaseNet without map input")
        xyz = np.asarray(xyz_m, float)
        if saved["pairs"] != len(xyz) - 1:
            raise ValueError(
                f"{checkpoint}: trained on {saved['pairs'] + 1} microphones, geometry has {len(xyz)}"
            )
        self.device = torch.device(device)
        self.arch = saved["arch"]
        self.model = PhaseNet(saved["pairs"], saved["width"], saved["blocks"], arch=saved["arch"])
        self.model.load_state_dict(saved["state_dict"])
        self.model.eval().to(self.device)
        self.parameters = sum(p.numel() for p in self.model.parameters())
        self.mapper = Heatmapper(xyz, rate_hz)
        self.azimuth_deg = np.arange(0, 360, GRID_DEG, dtype=float)
        self.elevations_deg = tuple(elevations_deg or training_elevations(checkpoint))
        tensor = dict(dtype=torch.float32, device=self.device)
        templates = direct_path_ipd(
            torch.tensor(self.azimuth_deg, **tensor)[None],
            torch.tensor(xyz, **tensor),
            torch.tensor(self.mapper.frequency_hz, **tensor),
            torch.tensor(self.elevations_deg, **tensor)[:, None],
        )  # (elevations, azimuths, bins, pairs), unit-modulus entries
        self.templates = templates.flatten(0, 1) / np.sqrt(np.prod(templates.shape[2:]))
        symmetries = d4_permutations(xyz) if tta else [(0, 1, np.arange(len(xyz)))]
        self.permutations = [perm for (_, _, perm) in symmetries]
        # The permuted scene hears the source at s·θ + 90k: curve index (s·i + k·90/GRID) mod A.
        index = np.arange(len(self.azimuth_deg))
        self.unrotate = torch.tensor(
            np.stack([(s * index + k * (90 // GRID_DEG)) % len(index) for (k, s, _) in symmetries]),
            device=self.device,
        )

    def features(self, spectra):
        """Network input (clips × symmetries, frames, bins, 2P + 2) of (clips, frames, bins, M)."""
        valid = np.ones(len(self.mapper.frequency_hz), bool)
        parts = [
            phase_features(clip[..., perm], valid) for clip in spectra for perm in self.permutations
        ]
        (ipd, frames, bins) = [
            torch.from_numpy(np.stack([p[key] for p in parts])).to(self.device).float()
            for key in ("ipd", "frame_level", "bin_level")
        ]
        return network_input(ipd, frames, bins)

    def estimate(self, spectra):
        """Per clip of ``spectra`` (clips, frames, bins, M) or one clip (frames, bins, M):
        ``azimuth_deg``, ``score`` (the curve's peak), ``curve`` (clips, azimuths) and
        ``path_probs`` (clips, len(PATH_CLASSES))."""
        spectra = np.asarray(spectra)
        if spectra.ndim == 3:
            spectra = spectra[None]
        return self.infer(self.features(spectra))

    @torch.inference_mode()
    def infer(self, x):
        """``estimate`` from network inputs (clips × symmetries, frames, bins, 2P + 2), as
        ``features`` or ``estimators/streaming.StreamingFeatures`` make them."""
        s = len(self.permutations)
        n = len(x) // s
        cuda = self.device.type == "cuda"
        with torch.autocast(self.device.type, dtype=torch.float16, enabled=cuda):
            outs = [self.model(x[i : i + self.max_batch]) for i in range(0, len(x), self.max_batch)]
        (ipd, logits) = (torch.cat([o[0] for o in outs]), torch.cat([o[1] for o in outs]))
        norm = ipd.abs().square().sum(dim=(1, 2)).sqrt().clamp_min(1e-12)
        match = torch.einsum("nfp,kfp->nk", ipd, self.templates.conj()).real / norm[:, None]
        curve = match.reshape(n * s, len(self.elevations_deg), -1).amax(dim=1).reshape(n, s, -1)
        curve = curve.gather(2, self.unrotate[None].expand(n, -1, -1)).mean(dim=1)
        probs = logits.float().softmax(dim=-1).reshape(n, s, -1).mean(dim=1)
        (peak, best) = curve.max(dim=1)
        return dict(
            azimuth_deg=self.azimuth_deg[best.cpu().numpy()],
            score=peak.cpu().numpy(),
            curve=curve.cpu().numpy(),
            path_probs=probs.cpu().numpy(),
        )


def path_class(probs):
    return PATH_CLASSES[int(np.argmax(probs))]


def clip_spectra(mapper: Heatmapper, audio, first_frame, frames=25):
    """Spectra (frames, bins, M) of ``frames`` consecutive frames of ``audio`` (M × samples)."""
    starts = (first_frame + np.arange(frames)) * mapper.hop_samples
    return mapper.spectra(audio, starts)
