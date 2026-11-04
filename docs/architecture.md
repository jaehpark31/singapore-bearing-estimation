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
| `estimators` | Custom/PRA/Mel numerical kernels and common `FrameEstimator` contract |
| `evaluation` | Circular errors, speaker aggregation, keyed comparison, causal maps and stage timings |
| `io` | Validated configuration/data/result loading, UTF-8 tables, hashes and run provenance |
| `experiments` | Configured orchestration; no plotting or global mutable array selection |
| `visualization` | Saved-evidence plots/room views, palette-stable GIF and optional FFmpeg MP4 |
| `cli` | Shared public commands, readable errors and protected/new output directories |

Simulation and plotting have separate entry points. Rendering a figure does not select new speech,
generate new RIR audio, change an estimator, or overwrite a numerical run. NumPy score normalization
is shared independently of Matplotlib. Headless plots use the Agg backend.

Recorded-WAV inspection follows the same separation: `io.recordings` preserves raw channel
levels, `audio.alignment` computes filtered RMS envelopes/correlations, `evaluation.recording`
compares explicit playback/background windows, and `experiments.recording` plus
`visualization.recording` provide `bearing inspect-recording` and its figure. Inspection needs
no USB geometry and does not infer a channel map or produce bearing accuracy scores.

Recorded bearing estimation is separate: `io.recordings.read_channel_geometry` validates explicit
channel order and evidence status, `evaluation.recorded_bearing` passes unmodified frames to the
common estimator, and `experiments.recorded_bearing` writes frames, maps and metadata. Reported
phone positions enter only scene metadata; there is no ground-truth direction input to the
estimation kernel. Current handheld takes are qualitative checks excluded from quantitative
calibration and accuracy evaluation. `replay-recordings` validates saved CSV/map peaks before
creating a self-contained HTML replay and static figure; it never reruns an estimator.

## Numerical conventions

- Coordinates are metres, arrays are centred local `[microphone, xyz]`; audio is real
  `[microphone, sample]`. The local +x axis is front. Positive yaw is counterclockwise about z.
- World azimuth is `atan2(source_y-receiver_y, source_x-receiver_x)`. Local truth subtracts receiver
  yaw and wraps to `[0,360)`. Dynamic ground truth uses the **analysis-window centre**.
- Circular error is `abs((estimate-truth+180) % 360-180)` degrees.
- The standard analysis window is 1,920 samples (40 ms) at 48 kHz; hop 960 samples (20 ms),
  horizontal grid 2°, and band 300–4,000 Hz. Settings are explicit, not device guarantees.
- Dynamic audio uses one dry waveform and triangular weights that sum to one, then sums
  convolutions with quasi-static RIR snapshots. Doppler/retarded-time motion is not included.
- Geometry mismatch preserves separate rendered coordinates and the estimator's nominal
  coordinates. It must not be replaced by a plot-label change or recalibrated silently.

## Public estimator contract

`FrameEstimator(geometry, method=...).predict(frame)` returns `BearingEstimate`: method,
local azimuth, candidate grid, **raw** score map, optional uncalibrated peak margin, optional
FFT-bin weights and geometry evidence. Supported methods: `baseline`, `pra`, `mel_hard`, `mel_soft`.

Omitting `method` selects `pra`, the pyroomacoustics SRP-PHAT implementation. Use it as the
default for new hardware analysis and matched sim-to-real experiments. `baseline` explicitly
selects the historical custom delay-domain implementation; the label is retained in saved data.
The existing `static`, `dynamic`, `interferer` and `room-shape` reproduction commands instantiate
custom SRP directly. Paired/scene profiles choose their documented methods explicitly; this API
default does not change their reference experiments or convert custom Mel weighting to PRA.

Lower-level `SRPPhat`, `PraSRP` and `MelWeightedSRP` are available for stage diagnosis and the
experiment runners. Their return values are documented in their methods.
Custom SRP interpolates delay-domain GCC values; PRA uses its frequency-domain map. They are
distinct implementations. Mel weights multiply complex pair spectra **after** PHAT normalization;
the original phase is retained. The weights use observed audio, not truth/activity labels.

## Storage and extension

Recorded inputs live under `data/realworld/<site>/<capture-date>_<devices>/`, with collection
specifications beside the original files. Analyses live separately under
`results/realworld/<site>/<analysis-date>_<task>_<purpose>/`; each analysis manifest links
the exact input dataset ID, version, root and SHA-256 and records its date, task and purpose.
Simulation inputs and independent simulation results use `data/simulation/` and `results/simulation/`.
`io.recorded_dataset` imports unchanged capture
files without moving inputs or creating aliases, and verifies every registered SHA-256.
`evaluation.dataset_recording` aligns the canonical source once per take and uses the
same broadband activity mask across analysis bands, without passing pose to the estimator.
`analyze-recorded-dataset` orchestrates the batch; `plot-recorded-dataset` redraws saved
evidence without recomputing bearings. Corner-pose accuracy remains null when only an
approximate placement was reported. `io.analysis_layout` defines one format for calculation,
retention, plotting and replay; no export transformation is required. See the [project entry](../README.md).

`maps.npz` uses `[CSV record, candidate]`; `srp_maps.npz` stores one `[frame, candidate]` array
per method plus the grid. Result loading checks dimensions, finite scores, temporal order and
CSV/map peak consistency before drawing or averaging.

`height-sensitivity` uses the unchanged canonical hardware playback and confirmed
USB geometry with static vertical source sweeps. `geometry.height` constructs
fixed-horizontal poses, `acoustics.measured` renders complete RIR convolutions,
and `evaluation.height` applies source-clock paired noise and circular metrics.
`estimate_dataset_band` optionally selects explicit increasing source frame
indices; its default still estimates every content frame. Height selection is
made once from canonical source activity, before any rendering or prediction.
`plot-height-sensitivity` reads saved evidence and can compare exact zero-height
site poses with retained real maps; it does not establish real height sensitivity.
See the [study guide](guides/height_sensitivity.md) for controls and limitations.

`compare-height-recordings` pairs a saved height capture analysis with a full-active
height simulation at the same nominal room/array/source poses. `io.height_comparison`
checks input hashes, settings, maps and identical canonical source times;
`evaluation.height_comparison` excludes inactive time gaps from adjacent-jump counts.
The experiment runner writes paired metrics and calls the separate offline HTML
serializer/template in `visualization`. Playback never runs an estimator and never
interpolates across inactive source intervals. See the [comparison guide](guides/height_comparison.md).

`analyze-height-recordings` reads the registered retained height dataset through
`io.height_capture`, which reconstructs current input paths from dataset-relative
records rather than historical capture commands. `evaluation.height_capture`
computes take summaries and equal-take height aggregates. `plot-height-recordings`
uses separate saved-evidence orchestration and visualization. The reproduction
script calls these installed commands and compares full frames and raw maps.

To add a method, implement its frame/map output in `estimators`, register its label and numerical
checks, add a paired experiment configuration, then compare identical inputs. To add a trajectory,
extend the declarative geometry model and validate containment/pose/time. See [configuration](configuration.md).
