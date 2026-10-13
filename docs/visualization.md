# Visualize saved evidence

Prerequisite: an installed environment and a completed run. Commands are run from the repository
root and write to new `outputs/` directories. No visualization command reruns audio simulation.

## 1. Select your purpose

| Output | Command option | Input |
|---|---|---|
| Descriptive run summary | `plot --kind summary` | Frame CSV |
| Paired condition improvement heatmap | `plot --kind conditions` | Paired run/condition summary |
| True versus estimated trajectory | `plot --kind track` | One complete temporal series |
| SRP azimuth × time and active error | `plot --kind time-map` | CSV plus aligned raw maps |
| Same-frame scores and Mel weights | `plot --kind frame` | Paired first-input-frame NPZ |
| Median/p95 compute stages | `plot --kind latency` | `stages.csv` |
| Room/top-view/map/track panels | `animate` | Saved positions, room/array metadata and maps |
| GIF or MP4 | `animate --animate`, optionally `--video` | Same saved room series |

## 2. Make a numeric-comparison figure

```sh
bearing plot --run outputs/paired/mel-001 --kind conditions --method mel_soft --output outputs/visualization/conditions-001
```

Open `conditions.png`; `conditions.pdf` is suitable for export. `condition_comparison.csv` records
the actual values. Positive baseline-minus-method MAE means lower observed error, with equal
speaker weights within a condition. The figure does not hide degraded conditions.

## 3. Inspect a temporal map

```sh
bearing plot --run outputs/scenes/corridor-001/7mic_corridor_opposing_motion --method mel_soft --kind time-map --output outputs/visualization/map-001
```

Maps are **per-frame normalized scores**, not confidence probabilities. Grey is oracle-inactive,
truth and saved map peaks are overlaid, and 359→0 angular wrap is broken to avoid false jumps.
The loader rejects nonfinite maps, misaligned dimensions and CSV/map peak disagreement.
For a run containing several series, `--condition`, `--geometry`, `--speaker` select one; by
default the first complete matching series is chosen and its identifiers are recorded.

## 4. Make the scene and animation

```sh
bearing animate --run outputs/scenes/corridor-001/7mic_corridor_opposing_motion --method mel_soft --animate --video --output outputs/visualization/corridor-001
```

For MP4 first install `python -m pip install -c requirements.lock -e '.[dev,video]'`.
Omit `--video` for the base GIF path. Expect scene PNG/PDF, GIF, optional MP4 and animation metadata
with dimensions, source frame indices/times and encoded duration. GIF uses one palette sampled
across the full scene and validates the saved timing/size. MP4 is decoded after encoding.

Use `--frame` to choose a stored scene frame, `--fps` to change playback sampling and omit
`--animate` for a still only. Playback uses nearest available saved frames; it never estimates
new acoustic states. Historical CSV-only dynamic runs can show tracks without a raw-map panel.

## Implementation choice and QA

Matplotlib is used for static scientific figures and room/trajectory panels, Pillow for palette-
stable GIF, and optional FFmpeg for portable MP4. Shared loaders, labels, style, wrap/activity and
normalization replace the competing older scripts. Numerical checks and opening representative
PNG outputs are both required. Geometric rays are an illustrative visibility-checked subset,
without intensity or high-order completeness. Read [limitations](limitations.md).
