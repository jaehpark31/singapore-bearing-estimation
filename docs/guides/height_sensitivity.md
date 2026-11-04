# Source height and horizontal bearing sensitivity

This study asks how a source's height relative to a horizontal UMA16 affects the
**existing horizontal PRA SRP-PHAT estimate**. It does not estimate source height.
Proceed by inspecting results between stages; there is no calendar-based schedule.
The working branch is `study/source-height-sensitivity`.

The first completed study, figures and diagnostic runs are retained under
[2026-11-02_source-height-sensitivity](../../results/simulation/2026-11-02_source-height-sensitivity/README.md).

## Input and controls

Use the exact iPhone 16 playback from the
[2026-10-20 dataset](../../data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/README.md):
`raw/stimuli/custom/playback_48k_mono_pad2s.wav` within that dataset.
SHA-256: `87d2f8cfed1824a231fb0dbc33ae75fd8b6e705713409eaf7f1321769f77cc70`.
The entire 48 kHz mono PCM is rendered unchanged, including the 2 s padding on
each side. Content is 7.637333 s, total duration 11.637333 s. There is no new
download, resampling, normalization, cropping, tiling, or LibriSpeech substitution.
One stimulus cannot support conclusions across speakers or source spectra.

Hold the array horizontal and fix horizontal source coordinates within each sweep.
Record all four quantities explicitly:

- Relative height `dh = source_z - array_z` in metres.
- Horizontal distance `dxy` in metres.
- Slant distance `sqrt(dxy**2 + dh**2)` in metres.
- Elevation `atan2(dh, dxy)` in degrees.

Horizontal ground-truth azimuth stays constant when height changes. The source
directly above/below the array centre is excluded because azimuth is undefined.
The main estimator receives audio and array geometry, never the source position,
truth, height, or activity labels. Settings remain 48 kHz, Hann 1,920 samples
(40 ms), hop 960 samples (20 ms), 2-degree grid, 300–4,000 Hz, 343 m/s, one source,
far-field horizontal search, and no temporal smoothing or energy gate.

## Simulation design

[height_sensitivity.json](../../configs/height_sensitivity.json) defines:

| Scene | Room / array centre in metres | Horizontal distances | Azimuths |
|---|---|---|---|
| `controlled` | room 8 × 7 × 3.5; centre (4, 3.5, 1.25), yaw 0° | 0.5, 1, 2 m | 0°, 30°, 45°, 90° |
| `site_center` | recorded room 3.35 × 7 × 2.5; centre (1.675, 3.5, 0.45), yaw 90° | 1, 2 m | 0°, 45° |

Each uses relative heights 0, 0.25, 0.5, 0.75, 1 m: 80 poses in total. The site
scene is checked against `center_open_d2m_take01` in the dataset. Its geometry is
reported, not a metrology-grade measurement. Absolute array height differs
between scenes, so their difference cannot be attributed solely to room size.

Each pose has four models:

| Model | Propagation | Received SNR |
|---|---|---|
| `direct_clean` | direct path, reflection order 0 | no added noise |
| `direct_noise20` | same direct-path rendering | 20 dB |
| `room_clean` | uniform assumed energy absorption 0.4, reflection order 8 | no added noise |
| `room_noise20` | same assumed room rendering | 20 dB |

Noise models use independent-channel white noise and seeds 1729, 1730, 1731.
SNR is broadband received power, including reflections, averaged across channels
and the union of all source-active windows. This controls received SNR as slant
distance changes; it does not represent fixed source SPL or measured ambient noise.
The same noise pattern is aligned to source time for a given seed across poses.
Noise is added within the aligned content window only. Original source levels and
the clean simulation are not normalized. RIR convolution tails are retained.

Canonical 300–4,000 Hz source energy defines 218 active frames on a 380-frame
content grid. By default, **16 evenly spaced active indices** are selected once
before rendering and used in every pose/model/seed. Selection does not depend on
estimated angles. All models use broadband envelope alignment of the clean
rendering, on a 10 ms grid; noise never changes alignment. This is a coarse
source-time comparison, not sample-accurate acoustic-delay calibration.

The default run contains 640 cases / 10,240 selected-frame records. This first
pass exposes trends at modest cost with the original PRA implementation.
Use `--active-frames 0` to evaluate all 218 active frames in selected conditions
before relying on tail errors or an operating boundary. Source PCM remains full
length regardless of frame selection. Noise seeds are synthetic repeats;
frames, overlapping windows and seeds are not independent real-world trials.

## Run and redraw

Complete [setup](../onboarding.md). Run from the repository root. Choose a new
output directory on every execution. Thread limits avoid excess BLAS threads;
they do not change the estimator definition and are recorded in the manifest.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/bearing height-sensitivity \
  --scenes controlled --heights-m 0 0.5 1 --distances-m 0.5 \
  --azimuths-deg 0 30 --noise-seeds 1729 \
  --output outputs/height-sensitivity/pilot-001

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/bearing height-sensitivity \
  --output outputs/height-sensitivity/sweep-001

.venv/bin/bearing plot-height-sensitivity \
  --run outputs/height-sensitivity/sweep-001 \
  --reference-analysis-run results/realworld/kaist-e3-cs-2nd-room0/2026-10-24_srp-phat_distance-obstacle-comparison \
  --output outputs/height-sensitivity/figures-001
```

Overrides `--scenes`, `--models`, `--heights-m`, `--distances-m`, `--azimuths-deg`,
`--noise-seeds`, `--grid-deg`, and `--active-frames` are saved in the effective
config. Every sweep must include height zero. All selected positions must lie
inside the room; invalid configurations fail before rendering.

Examples of targeted follow-ups, kept separate from the main sweep:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/bearing height-sensitivity \
  --scenes controlled --heights-m 0 1 --distances-m 0.5 --azimuths-deg 30 \
  --models direct_clean --active-frames 0 \
  --output outputs/height-sensitivity/all-active-check-001

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/bearing height-sensitivity \
  --scenes controlled --heights-m 0 1 --distances-m 0.5 --azimuths-deg 30 \
  --models direct_clean --grid-deg 0.5 \
  --output outputs/height-sensitivity/fine-grid-check-001

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/bearing height-sensitivity \
  --scenes site_center --heights-m 0 0.5 1 --distances-m 0.5 --azimuths-deg 30 \
  --output outputs/height-sensitivity/site-near30-001
```

`plot-height-sensitivity` does not run an estimator. Omit
`--reference-analysis-run` to draw only simulations. A real comparison requires
exact zero-height site poses, the same input dataset, geometry, analysis settings,
source frame centres, activity mask and candidate grid. It selects the **same
16 source indices** from the retained real result; its metrics therefore differ
from that report's full 218-frame metrics. A different grid cannot be directly
compared with the retained 2-degree maps.

## Evidence and interpretation

- `manifest.json`: effective config, poses, canonical source/geometry hashes,
  all/selected source frame indices, activity, assumptions and noise policy.
- `summary.csv`: per-case circular MAE, p95, circular signed bias and spread,
  fraction above 15° / within 10°, and changes relative to the corresponding
  zero-height case with the same scene/model/distance/azimuth/noise seed.
- `cases/<id>/frames.csv`, `maps.npz`, `manifest.json`: source and receive frame
  centres, raw estimates/maps, clean alignment, actual SNR and acoustic pose.
- `run.json`: code hashes, dirty-state flag, versions, options and artifact hashes.
- `height_sensitivity.png/.pdf`: mean MAE across tested azimuths/seeds and their
  range, **not** a confidence interval.
- `height_distance_maps.png`: worst tested azimuth after averaging noise seeds.
- `height_score_maps.png`: a deterministic selected diagnostic pose; every case
  remains available in the numerical run. Columns are selected frames at uniform
  display spacing, labelled with source time; no continuous timeline is implied.
- `sim_to_real_baseline.csv/.png`: same-height real/direct/assumed-room comparison.
  Raw maps are retained; displayed maps are normalized within each frame and do
  not represent probability, calibrated confidence, or absolute sound level.

Small mean angle errors do not imply matching propagation: examine competing
peaks, map shape, temporal changes and circular spread too. Real baseline map
differences quantify a model gap at **height zero only**. Do not adjust absorption,
channel geometry or truth to make this same take look better and then call it an
independent validation. Order 8 and absorption 0.4 are assumptions, not measured
RT60 or a convergence guarantee. Selected follow-ups may check reflection order,
frequency band, finer angle grids, negative direct-path heights, or known-elevation
steering as an explicitly labelled diagnostic. These are not silently pooled into
the main sweep.

The first run exposed sparse-sample sensitivity in reflected cases: a single
180° flip among 16 frames gives MAE 11.25°. Expanding selected 2 m front cases to
all 218 active frames found two flips and MAE about 1.65° instead. This does not
imply a persistent 11° bearing bias or monotonic degradation with height. Keep
rare-jump counts, spread and complete-frame checks alongside summary curves.

## Real-world follow-up

Begin with the [first capture protocol](height_capture.md): no obstacle, horizontal
range 0.5 m, local azimuth 30°, height offsets 0/0.5/1 m, three separately
repositioned takes at each height. Nine playback takes form the first comparison;
no separate background recording is required. Use the same UMA16v2, iPhone 16 and
canonical waveform in the existing room. Record actual positions and keep the
array, playback volume and phone orientation fixed.

Compare the direction shift and spread relative to height zero across takes,
using the complete active interval. Treat the device and room as a single system
for this initial comparison. The 4° direct-model shift is a hypothesis to test,
not a pass/fail target. Exact mechanisms can be examined after a repeatable
system-level change is established. See the [interpretation layers](../notes/propagation_hypotheses.md).

An optional wider matrix is heights 0/0.25/0.5/1 m × horizontal ranges 1/2 m ×
azimuths 0°/45° × 3 takes = 48 takes. Select extensions after reviewing the first
recordings; they are not prerequisites for beginning. Existing recordings with
source and array at the same height do not establish measured height sensitivity.
Preserve new originals under new capture/take IDs and do not relabel old takes.
