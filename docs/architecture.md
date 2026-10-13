# Architecture and contracts

## Processing flow

```mermaid
flowchart LR
  A[Verified mono speech] --> B[Resample and excerpt]
  C[Array, room and motion config] --> D[pyroomacoustics RIR]
  B --> E[Continuous multichannel rendering]
  D --> E
  E --> F[Noise or spatial speech interferer]
  F --> G[Frame estimator]
  G --> H[CSV, raw maps and manifest]
  H --> I[Evaluation and result comparison]
  H --> J[Plots and animation]
```

## Module responsibilities

| Package | Responsibility |
|---|---|
| `audio` | Waveform loading, rational resampling, excerpt/tile and independent-channel noise |
| `geometry` | Immutable array coordinates, world pose/yaw, local truth and JSON trajectories |
| `acoustics` | Shared shoebox fields, polygonal rooms, moving RIR overlap-add and geometric paths |
| `estimators` | Preserved custom/PRA/Mel numerical kernels and common `FrameEstimator` contract |
| `evaluation` | Circular errors, speaker aggregation, keyed comparison, causal maps and stage timings |
| `io` | Validated configuration/data/result loading, UTF-8 tables, hashes and run provenance |
| `experiments` | Configured orchestration; no plotting or global mutable array selection |
| `visualization` | Saved-evidence plots/room views, palette-stable GIF and optional FFmpeg MP4 |
| `cli` | Shared public commands, readable errors and protected/new output directories |

Simulation and plotting have separate entry points. Rendering a figure does not select new speech,
generate new RIR audio, change an estimator, or overwrite a numerical run. NumPy score normalization
is shared independently of Matplotlib. Headless plots use the Agg backend.

## Numerical conventions

- Coordinates are metres, arrays are centred local `[microphone, xyz]`; audio is real
  `[microphone, sample]`. The local +x axis is front. Positive yaw is counterclockwise about z.
- World azimuth is `atan2(source_y-receiver_y, source_x-receiver_x)`. Local truth subtracts receiver
  yaw and wraps to `[0,360)`. Dynamic ground truth uses the **analysis-window centre**.
- Circular error is `abs((estimate-truth+180) % 360-180)` degrees.
- The standard post-v2 window is 1,920 samples (40 ms) at 48 kHz; hop 960 samples (20 ms),
  horizontal grid 2°, and band 300–4,000 Hz. Settings are explicit, not device guarantees.
- Dynamic audio uses one dry waveform and triangular weights that sum to one, then sums
  convolutions with quasi-static RIR snapshots. Doppler/retarded-time motion is not included.
- Geometry mismatch preserves separate rendered coordinates and the estimator's nominal
  coordinates. It must not be replaced by a plot-label change or recalibrated silently.

## Public estimator contract

`FrameEstimator(geometry, method=...).predict(frame)` returns `BearingEstimate`: method,
local azimuth, candidate grid, **raw** score map, optional uncalibrated peak margin, optional
FFT-bin weights and geometry evidence. Supported methods: `baseline`, `pra`, `mel_hard`, `mel_soft`.

Lower-level `SRPPhat`, `PraSRP` and `MelWeightedSRP` are available for stage diagnosis and the
preserved experiment kernels. Their compatibility tuples are documented in their methods.
Custom SRP interpolates delay-domain GCC values; PRA uses its frequency-domain map. They are
distinct implementations. Mel weights multiply complex pair spectra **after** PHAT normalization;
the original phase is retained. The weights use observed audio, not truth/activity labels.

## Storage and extension

`maps.npz` uses `[CSV record, candidate]`; `srp_maps.npz` stores one `[frame, candidate]` array
per method plus the grid. Result loading checks dimensions, finite scores, temporal order and
CSV/map peak consistency before drawing or averaging.

To add a method, implement its frame/map output in `estimators`, register its label and numerical
checks, add a paired experiment configuration, then compare identical inputs. To add a trajectory,
extend the declarative geometry model and validate containment/pose/time. See [configuration](configuration.md)
and [CONTRIBUTING](../CONTRIBUTING.md).
