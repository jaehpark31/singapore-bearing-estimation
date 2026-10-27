# singapore-bearing-estimation

For the UMA16 collection at **kaist-e3-cs-2nd-room0** (recorded 2026-10-20), start with the [workspace map](docs/workspace.md),
the [versioned recording dataset](data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/README.md),
and the [hardware analysis report](docs/guides/hardware_analysis_2026-10-24.md).
The [dated analysis and visualization bundle](reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/README.md)
includes frame estimates, figures, standalone 3D playback and simulation references.
Audio and NPZ evidence use Git LFS; see [storage and download instructions](docs/naming_and_storage.md).

Microphone-array horizontal bearing estimation with LibriSpeech speech and pyroomacoustics
room simulation. Run static and moving-source experiments, compare custom/PRA SRP and Mel
frequency weighting, and reproduce the result tables, score maps and animations.

한국어 안내: [README_KO.md](README_KO.md).

## Quick start

Use Git and Python **3.12** on macOS or Linux. From the repository root:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock -e '.[dev]'
bearing verify-data
bearing paired-static --profile mel --max-speakers 1 --limit-conditions 1 --snr-db 20 --frames-per-case 2 --output outputs/quickstart/run-001
bearing plot --run outputs/quickstart/run-001 --kind summary --output outputs/quickstart/figures-001
```

Expect 12 result rows and `outputs/quickstart/figures-001/summary.png`.
The repository includes the required 24 utterances from 8 speakers; no audio download is needed.
Use a new output directory for each run. See [setup](docs/onboarding.md) for cloning,
installation, output files and MP4 support.

## Experiments

| Reproduce | Guide |
|---|---|
| Static speech/noise, array radius and geometry mismatch | [Static and geometry](docs/guides/static_geometry.md) |
| Moving source/receiver, rooms/paths and RIR update intervals | [Dynamic](docs/guides/dynamic.md) |
| Custom versus PRA SRP; Mel hard/soft weighting | [Paired estimators](docs/guides/paired_estimators.md) |
| A second speaker; volume-matched box/L-shaped rooms | [Interference and rooms](docs/guides/interference_rooms.md) |
| Fixed/moving room scenes and animations | [Scenes](docs/guides/scenes.md) |
| Temporal map averaging and estimator timings | [Temporal and latency](docs/guides/temporal_latency.md) |

The [experiment catalog](docs/experiment_catalog.md) lists settings and expected outputs.
Follow [reproduction](docs/reproduction.md) to run all experiments and compare saved results,
or [visualization](docs/visualization.md) to generate PNG/PDF/GIF/MP4 from a completed run.

## Code and files

| Location | Contents |
|---|---|
| `src/bearing_estimation/` | Audio, geometry, acoustics, estimators, experiments, evaluation, IO and visualization |
| `configs/` | Room, array, motion, noise and analysis settings |
| `data/fixtures/` | Speech files, attribution and input manifest |
| `reference_results/` | Reference result tables and maps |
| `outputs/` | Generated runs and figures; excluded from Git |
| `docs/` | Setup, experiment guides, configuration and implementation details |

See [architecture](docs/architecture.md) and [configuration](docs/configuration.md) to modify a run.
The seven-microphone ring uses assumed UMA-8 coordinates; geometry and evaluation assumptions
are listed in [model assumptions](docs/limitations.md).

## Microphone documentation

[UMA-8 v2 and UMA-16 v2 product briefs and user manuals](docs/hardware/README.md)
are included as original PDFs.

For a physical microphone connection check, use the standalone
[USB microphone recording guide](docs/guides/hardware_recording.md).
It provides the Python script used to verify UMA-16 v2 and UMA-8 v2 recordings on macOS,
with a small dependency list that does not require the simulation package.
For the staged placement, recording and sim-to-real workflow, see the
[UMA-16 hardware experiment plan](docs/guides/hardware_experiment.md).
New analyses using `FrameEstimator(geometry)` default to pyroomacoustics SRP-PHAT (`pra`);
the historical `baseline` method is the custom implementation.
`bearing estimate-recording` and `bearing replay-recordings` provide recorded-WAV inference
and a local 3D replay. The earlier handheld takes are qualitative function checks with unverified
channel geometry; they are excluded from quantitative calibration and accuracy evaluation.
For the subsequently verified channel mapping and new fixed-pose recordings, follow the
[custom-source sim-to-real guide](docs/guides/hardware_sim_to_real.md).
`bearing simulate-measured` and `bearing compare-fixed-recordings` compare signals and bearings
using the same playback WAV and measured pose. The 3D replay shows the reported truth and
per-frame error, with explicit placement uncertainty and acoustic model assumptions.
