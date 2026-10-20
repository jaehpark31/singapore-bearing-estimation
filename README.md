# singapore-bearing-estimation

Reproducible microphone-array **horizontal bearing estimation** with real speech and
pyroomacoustics room impulse responses. This repository consolidates the v2 and subsequent
Singapore Task 2.3 research into reusable numerical modules, explicit experiment configurations,
result-only visualizers and a shared command interface.

The supported studies cover static speech/noise, array geometry and calibration mismatch,
moving receiver/source scenes, spatial speech interference, irregular rooms, custom versus PRA
SRP, Mel weighting, causal temporal maps and estimator stage timing. See the
[experiment catalog](docs/experiment_catalog.md) for the purpose and limits of each study.

## First run

Use Python **3.12**. Run these commands from the repository root on macOS or Linux:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock -e '.[dev]'
bearing verify-data
python -m unittest discover -s tests -v
bearing paired-static --profile mel --max-speakers 1 --limit-conditions 1 --snr-db 20 --frames-per-case 2 --output outputs/quickstart/run-001
bearing plot --run outputs/quickstart/run-001 --kind summary --output outputs/quickstart/figures-001
```

The bundled, attributed LibriSpeech fixture contains 24 utterances from 8 speakers (about 3 MiB).
The first experiment writes 12 method/frame records: two arrays × two selected frames × three
methods. Open `outputs/quickstart/figures-001/summary.png`. Every output run directory must be new.

For a clean installation, archive restoration and expected outputs at every step, follow
[onboarding](docs/onboarding.md). 한국어로 시작하려면 [빠른 시작 안내](README_KO.md)를 보세요.

For a physical microphone connection check, use the standalone
[USB microphone recording guide](docs/guides/hardware_recording.md).
It provides the Python script used to verify UMA-16 v2 and UMA-8 v2 recordings on macOS,
with a small dependency list that does not require the simulation package.

## Reproduce a historical result

```sh
bearing paired-static --profile mel --baseline snapshots/meeting/static_paired/frames.csv --output outputs/paired-mel/run-001
bearing compare --expected snapshots/mel/static_paired/frames.csv --actual outputs/paired-mel/run-001/frames.csv
bearing plot --run outputs/paired-mel/run-001 --kind conditions --method mel_soft --output outputs/paired-mel/conditions-001
```

This checks 1,536 baseline peaks while generating all 4,608 method/frame records, then compares
all methods against the historical results. Computation times and machine paths are excluded
from numeric equality checks. Other full commands are in the [reproduction guide](docs/reproduction.md).
The [validation report](validation/reproduction_report.json) records the actual checked cases
and environment; it is distinct from unexecuted future research.

## Explore and explain results

![Paired condition comparison](assets/condition-comparison.png)

![Saved room, trajectory and SRP map](assets/scene.png)

Create tables, condition heatmaps, bearing tracks, SRP time maps, frame-level Mel diagnostics,
3D/top-view room panels and GIF/MP4 animations using the [visualization guide](docs/visualization.md).
These commands consume saved evidence; they do not rerun the acoustic simulation.

## Find your next task

| Goal | Guide |
|---|---|
| Install and run the first example | [Onboarding](docs/onboarding.md) |
| Connect a USB array and record its input channels | [Hardware recording](docs/guides/hardware_recording.md) |
| Static arrays/noise and geometric mismatch | [Static and geometry](docs/guides/static_geometry.md) |
| Moving source/receiver and RIR convergence | [Dynamic](docs/guides/dynamic.md) |
| A second spatial speech source | [Interference and room shape](docs/guides/interference_rooms.md) |
| Fixed or moving polygonal room scenes | [Scenes](docs/guides/scenes.md) |
| Custom/PRA or Mel paired comparisons | [Paired estimators](docs/guides/paired_estimators.md) |
| Causal map means or compute-stage timing | [Temporal and latency](docs/guides/temporal_latency.md) |
| Change a parameter or add a method | [Configuration](docs/configuration.md), [architecture](docs/architecture.md) |
| Submit a change | [Contributing](CONTRIBUTING.md) |

`src/bearing_estimation/` holds reusable audio, geometry, acoustics, estimator, evaluation,
IO and visualization components. `configs/` describes experiments. `snapshots/` is immutable
historical evidence, `outputs/` is ignored generated work, and `docs/readouts/` holds dated research
interpretations. The [migration notes](docs/migration.md) explain the selected source assets.

## Interpretation boundaries

UMA-16 uses documented geometric coordinates; the seven-microphone UMA-8 ring is an **assumed
proxy**, not measured device coordinates or a verified USB channel map. Activity is a source-energy
oracle for scoring/SNR calibration. Overlapping frames are correlated. The simulations omit robot
body effects, diffraction, measured ego-noise and deployed acquisition/communication latency.
See [limitations](docs/limitations.md) and [data attribution](docs/data_sources.md).

## Team workflow

Use a task branch, a PR, another collaborator's review and CI before merging. Keep settings,
input hashes, seed, commit and results together. Update a historical snapshot only through a
separate reviewed change. See [CONTRIBUTING](CONTRIBUTING.md) and [ROADMAP](ROADMAP.md).
