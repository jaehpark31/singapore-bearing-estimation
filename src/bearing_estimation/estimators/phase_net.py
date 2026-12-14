"""Direct-path phase network over multichannel phase (requires PyTorch).

After FN-SSL and IPDnet (Wang, Yang and Li, 2023–2024). The input (batch, frames, bins, 2P + 2)
holds, per frame and bin, the phase of microphones 1…P against microphone 0 as real and
imaginary parts, the frame level and the bin level (``estimators/heatmap.phase_features``).
Each block is residual and pre-normalized:

- narrow band: a BLSTM along time in every bin, to find the frames that carry the direct path;
- full band: a BLSTM along frequency in every frame, to tie the bins to one direction.

``arch="transformer"`` swaps each BLSTM for a pre-norm Transformer encoder layer (4 heads,
feed-forward 4 × width, dropout 0.1) over the same axis. Sinusoidal positions are added once
after the input projection: half of the channels encode the frame, half the bin.

``arch="mamba"`` swaps each BLSTM for a bidirectional Mamba-2 mixer, as TF-Mamba (Xiao and
Das, 2025) does for FN-SSL: a causal mixer on the sequence and one on its reverse,
concatenated. The selective scan is plain PyTorch (``selective_scan``), so no custom kernels
are needed.

Output: the direct-path IPD per bin and microphone pair (complex, frame-averaged) and
path-class logits. The azimuth is the best match against plane-wave IPD templates
(``direct_path_ipd``).
"""

from __future__ import annotations
import numpy as np
import torch
from torch import nn

PATH_CLASSES = ("los", "grazing", "shadow", "reflection_only")


def direct_path_ipd(azimuth_deg, xyz_m, frequency_hz, elevation_deg=0.0, c_m_s=343.0):
    """Far-field plane-wave IPD of microphones 1…M−1 against microphone 0.

    The normalized cross-spectrum Y_m Y_0* / |Y_m Y_0| of rfft spectra for a wave from
    ``azimuth_deg`` and ``elevation_deg`` (array frame, broadcast together),
    exp(2πj f (p_m − p_0)·u / c): shape (..., frequencies, M − 1).
    """
    elevation = torch.as_tensor(elevation_deg, dtype=azimuth_deg.dtype, device=azimuth_deg.device)
    (a, e) = torch.broadcast_tensors(torch.deg2rad(azimuth_deg), torch.deg2rad(elevation))
    u = torch.stack([torch.cos(e) * torch.cos(a), torch.cos(e) * torch.sin(a), torch.sin(e)], -1)
    lead_s = u @ (xyz_m[1:] - xyz_m[:1]).T / c_m_s  # (..., M − 1)
    return torch.exp(2j * np.pi * frequency_hz[:, None] * lead_s[..., None, :])


class _Block(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.norms = nn.ModuleList([nn.LayerNorm(width), nn.LayerNorm(width)])
        self.lstms = nn.ModuleList(
            [nn.LSTM(width, width, batch_first=True, bidirectional=True) for _ in range(2)]
        )
        self.outs = nn.ModuleList([nn.Linear(2 * width, width) for _ in range(2)])

    def _along(self, i, x):
        """Residual BLSTM along axis 1 of (sequences, steps, width)."""
        return x + self.outs[i](self.lstms[i](self.norms[i](x))[0])

    def forward(self, x):
        return _two_passes(self._along, x)


class _AttentionBlock(nn.Module):
    def __init__(self, width, heads=4):
        super().__init__()
        self.layers = nn.ModuleList(
            [
                nn.TransformerEncoderLayer(
                    width, heads, 4 * width, dropout=0.1, batch_first=True, norm_first=True
                )
                for _ in range(2)
            ]
        )

    def forward(self, x):
        return _two_passes(lambda i, s: self.layers[i](s), x)


class _MambaBlock(nn.Module):
    """``_Block`` with each BLSTM replaced by a forward and a backward Mamba-2 mixer."""

    def __init__(self, width):
        super().__init__()
        self.norms = nn.ModuleList([nn.LayerNorm(width), nn.LayerNorm(width)])
        self.mixers = nn.ModuleList(
            [nn.ModuleList([_Mamba2(width), _Mamba2(width)]) for _ in range(2)]
        )
        self.outs = nn.ModuleList([nn.Linear(2 * width, width) for _ in range(2)])

    def _along(self, i, x):
        h = self.norms[i](x)
        (forward, backward) = self.mixers[i]
        both = torch.cat([forward(h), backward(h.flip(1)).flip(1)], dim=-1)
        return x + self.outs[i](both)

    def forward(self, x):
        return _two_passes(self._along, x)


class _Mamba2(nn.Module):
    """Causal Mamba-2 mixer (Dao and Gu, 2024) over (sequences, steps, width).

    Input projection to the gate z, the scan input x, B, C and one step size per head; a
    depthwise causal convolution and SiLU over (x, B, C); the selective scan; a skip D·x; an
    RMS norm of y·SiLU(z); the output projection. Defaults as in ``mamba_ssm``'s ``Mamba2``
    except the state size and head count, chosen for short sequences and width ~100.
    """

    def __init__(self, width, state=64, heads=4, expand=2, kernel=4):
        super().__init__()
        (self.inner, self.state, self.heads) = (expand * width, state, heads)
        self.inp = nn.Linear(width, 2 * self.inner + 2 * state + heads, bias=False)
        channels = self.inner + 2 * state
        self.conv = nn.Conv1d(channels, channels, kernel, groups=channels, padding=kernel - 1)
        dt = torch.exp(torch.empty(heads).uniform_(np.log(1e-3), np.log(1e-1)))
        self.dt_bias = nn.Parameter(dt + torch.log(-torch.expm1(-dt)))  # softplus⁻¹(dt)
        self.a_log = nn.Parameter(torch.log(torch.empty(heads).uniform_(1, 16)))
        self.d = nn.Parameter(torch.ones(heads))
        self.norm = nn.RMSNorm(self.inner)
        self.out = nn.Linear(self.inner, width, bias=False)
        self.scan = selective_scan  # PhaseNet.compiled swaps in a separately compiled scan

    def forward(self, u):
        (n, steps) = u.shape[:2]
        (z, xbc, dt) = self.inp(u).split([self.inner, self.inner + 2 * self.state, self.heads], -1)
        xbc = nn.functional.silu(self.conv(xbc.transpose(1, 2))[..., :steps].transpose(1, 2))
        (x, b, c) = xbc.split([self.inner, self.state, self.state], dim=-1)
        dt = nn.functional.softplus(dt.float() + self.dt_bias)  # (n, steps, heads)
        x = x.reshape(n, steps, self.heads, -1)
        y = self.scan(x * dt[..., None], -torch.exp(self.a_log) * dt, b, c)
        y = (y + self.d[:, None] * x).reshape(n, steps, self.inner)
        return self.out(self.norm(y * nn.functional.silu(z)))


def selective_scan(x, a, b, c):
    """SSD scan y_t = Σ_{s≤t} (c_t · b_s) exp(a_{s+1} + … + a_t) x_s in its quadratic form.

    x (n, steps, heads, p), a (n, steps, heads) ≤ 0, b and c (n, steps, state): the recurrence
    h_t = exp(a_t) h_{t−1} + b_t x_tᵀ, y_t = h_tᵀ c_t as one masked matrix per head. Memory is
    quadratic in the steps, which is fine for the 25 frames and 149 bins here.
    """
    steps = x.shape[1]
    total = a.float().cumsum(dim=1).transpose(1, 2)  # (n, heads, steps)
    causal = torch.ones(steps, steps, dtype=torch.bool, device=x.device).tril()
    decay = torch.exp((total[..., :, None] - total[..., None, :]).masked_fill(~causal, -torch.inf))
    weight = (c @ b.transpose(1, 2))[:, None] * decay  # (n, heads, t, s)
    return torch.einsum("nhts,nshp->nthp", weight.to(x.dtype), x)


def _two_passes(along, x):
    """Narrow band (along time in every bin), then full band (along frequency in every frame)."""
    (b, t, f, w) = x.shape  # (batch, frames, bins, width)
    x = along(0, x.transpose(1, 2).reshape(b * f, t, w))
    x = x.reshape(b, f, t, w).transpose(1, 2).reshape(b * t, f, w)
    return along(1, x).reshape(b, t, f, w)


def _positions(n, width, device):
    """Sinusoidal encoding (n, width) of positions 0…n−1."""
    rate = torch.exp(torch.arange(0, width, 2, device=device) * (-np.log(1e4) / width))
    angle = torch.arange(n, device=device)[:, None] * rate
    return torch.cat([angle.sin(), angle.cos()], dim=1)


class PhaseNet(nn.Module):
    def __init__(self, pairs=15, width=96, blocks=3, classes=len(PATH_CLASSES), arch="lstm"):
        super().__init__()
        self.pairs = pairs
        self.arch = arch
        block = {"lstm": _Block, "transformer": _AttentionBlock, "mamba": _MambaBlock}[arch]
        self.encode = nn.Linear(2 * pairs + 2, width)
        self.blocks = nn.Sequential(*[block(width) for _ in range(blocks)])
        self.ipd = nn.Linear(width, 2 * pairs)
        self.path = nn.Linear(width, classes)

    def compiled(self):
        """``torch.compile`` of this network, sharing its weights.

        Each Mamba scan runs as a separately compiled graph behind a graph break: fused with the
        step sizes computed before it, torch 2.11's Inductor mis-generates the scan's cumsum.
        """
        scan = torch.compile(selective_scan, dynamic=False)

        @torch.compiler.disable
        def separate(*args):
            return scan(*args)

        for module in self.modules():
            if isinstance(module, _Mamba2):
                module.scan = separate
        return torch.compile(self, dynamic=False)

    def forward(self, x):
        z = self.encode(x)
        if self.arch == "transformer":
            (t, f, half) = (z.shape[1], z.shape[2], z.shape[3] // 2)
            z = z + torch.cat(
                [
                    _positions(t, half, z.device)[:, None].expand(t, f, half),
                    _positions(f, half, z.device)[None].expand(t, f, half),
                ],
                dim=-1,
            ).to(z.dtype)
        z = self.blocks(z)
        out = self.ipd(z.mean(dim=1)).float()  # frame-averaged: (batch, bins, 2P)
        ipd = torch.complex(out[..., : self.pairs], out[..., self.pairs :])
        return (ipd, self.path(z.mean(dim=(1, 2))))


def network_input(ipd, frame_level, bin_level):
    """(batch, frames, bins, 2P + 2) from ipd (batch, frames, bins, P, 2) and the levels."""
    (b, t, f) = ipd.shape[:3]
    return torch.cat(
        [
            ipd.reshape(b, t, f, -1),
            frame_level[:, :, None, None].expand(b, t, f, 1),
            bin_level[:, None, :, None].expand(b, t, f, 1),
        ],
        dim=-1,
    )


def d4_permutations(xyz_m, tolerance_m=1e-3):
    """Microphone permutations of the 8 symmetries θ → sθ + 90k of a square array (k, s).

    In the transformed scene microphone i hears what microphone ``perm[i]`` heard in the
    original one; positions are taken about the array centroid. Raises if the array lacks
    the symmetry.
    """
    xyz = np.asarray(xyz_m, float) - np.mean(xyz_m, axis=0)
    out = []
    for k in range(4):
        (c, n) = [(1, 0), (0, 1), (-1, 0), (0, -1)][k]
        for s in (1, -1):
            rotation = np.array([[c, -n, 0], [n, c, 0], [0, 0, 1]]) @ np.diag([1, s, 1])
            source = xyz @ rotation  # rows: R⁻¹ p_i
            distance = np.linalg.norm(source[:, None] - xyz[None], axis=-1)
            perm = distance.argmin(axis=1)
            if distance.min(axis=1).max() > tolerance_m or len(set(perm)) != len(perm):
                raise ValueError("array is not symmetric under quarter turns and mirroring")
            out.append((k, s, perm))
    return out


def d4_augment_phase(ipd, truth_deg, symmetries, generator=None):
    """Apply one random symmetry per clip: permute microphones, re-reference to microphone 0.

    ``ipd`` (batch, frames, bins, P, 2); zero (invalid) bins stay zero. Returns the new ipd,
    truth s·θ + 90k, and k and s.
    """
    device = ipd.device
    pick = torch.randint(0, len(symmetries), (ipd.shape[0],), device=device, generator=generator)
    perms = torch.tensor(np.array([p for (_, _, p) in symmetries]), device=device)[pick]
    k = torch.tensor([k for (k, _, _) in symmetries], device=device)[pick]
    s = torch.tensor([s for (_, s, _) in symmetries], device=device)[pick]
    z = torch.complex(ipd[..., 0].float(), ipd[..., 1].float())
    valid = (z.abs().sum(dim=-1, keepdim=True) > 0).to(z.dtype)
    full = torch.cat([valid, z], dim=-1)  # phase against microphone 0, microphone 0 included
    full = full.gather(-1, perms[:, None, None, :].expand_as(full))
    z = full[..., 1:] * full[..., :1].conj()
    return (
        torch.stack([z.real, z.imag], dim=-1).to(ipd.dtype),
        (s * truth_deg + 90 * k) % 360,
        k,
        s,
    )


def soft_path_targets(classes, fresnel, softness=0.5, smoothing=0.1):
    """Path-class target probabilities (n, len(PATH_CLASSES)) from class indices and Fresnel numbers.

    ``grazing`` is an open path whose nearest edge route is within half a 1 kHz wavelength, i.e.
    Fresnel number N < 1 (``geometry.obstacles.classify``), a boundary the sound barely marks.
    Open paths get p(grazing) = sigmoid(−ln N / softness), 0.5 at N = 1, and p(los) the rest;
    N = NaN (no edge route) is los. Other classes stay one-hot. Then label smoothing.
    """
    (los, grazing) = (PATH_CLASSES.index("los"), PATH_CLASSES.index("grazing"))
    target = nn.functional.one_hot(classes, len(PATH_CLASSES)).float()
    open_path = (classes == los) | (classes == grazing)
    p = torch.sigmoid(-torch.log(fresnel) / softness).nan_to_num(0.0)
    target[open_path, los] = 1 - p[open_path]
    target[open_path, grazing] = p[open_path]
    return target * (1 - smoothing) + smoothing / len(PATH_CLASSES)


def mask_bins_and_frames(ipd, frames, bins, generator=None, p=0.5, max_bins=24, max_frames=5):
    """Per clip, with probability ``p`` each, zero one block of 1…``max_bins`` bins and one of
    1…``max_frames`` frames: as invalid bins and silent frames (phase and level).

    ``ipd`` (n, frames, bins, P, 2), ``frames`` (n, frames), ``bins`` (n, bins).
    """
    (n, t, f) = ipd.shape[:3]
    device = ipd.device

    def keep(size, longest):
        width = torch.randint(1, longest + 1, (n,), device=device, generator=generator)
        start = (torch.rand(n, device=device, generator=generator) * (size - width + 1)).long()
        on = torch.rand(n, device=device, generator=generator) < p
        at = torch.arange(size, device=device)[None]
        return ~(on[:, None] & (at >= start[:, None]) & (at < (start + width)[:, None]))

    (keep_f, keep_t) = (keep(f, max_bins), keep(t, max_frames))
    ipd = ipd * keep_f[:, None, :, None, None] * keep_t[:, :, None, None, None]
    return (ipd, frames * keep_t, bins * keep_f)


def perturb_mic_phase(ipd, frequency_hz, generator=None, phase_sd_rad=0.05, delay_sd_s=1e-3 / 343):
    """Random per-microphone phase error a_m + 2π f τ_m, applied against microphone 0.

    a_m and τ_m are normal: 0.05 rad (about 3°) of phase mismatch and the delay of a 1 mm position
    error (0.07 rad at 4 kHz). ``ipd`` (n, frames, bins, P, 2); magnitudes and zero bins stay.
    """
    (n, pairs) = (ipd.shape[0], ipd.shape[3])
    device = ipd.device
    a = torch.randn(n, pairs + 1, device=device, generator=generator) * phase_sd_rad
    tau = torch.randn(n, pairs + 1, device=device, generator=generator) * delay_sd_s
    phase = (a[:, None, 1:] - a[:, None, :1]) + 2 * np.pi * frequency_hz[None, :, None] * (
        tau[:, None, 1:] - tau[:, None, :1]
    )  # (n, bins, P)
    z = torch.complex(ipd[..., 0], ipd[..., 1]) * torch.polar(torch.ones_like(phase), phase)[:, None]
    return torch.stack([z.real, z.imag], dim=-1).to(ipd.dtype)
