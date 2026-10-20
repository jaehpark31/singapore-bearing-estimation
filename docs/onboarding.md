# Setup and first result

Use Git, Python **3.12**, and macOS or Linux. Run commands from the repository root
(the folder containing `pyproject.toml`).

## 1. Get the repository

```sh
git clone https://github.com/jaehpark31/singapore-bearing-estimation.git
cd singapore-bearing-estimation
```

For a private repository, authenticate Git with an account that has access.

## 2. Install the environment

```sh
python3.12 --version
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock -e '.[dev]'
bearing --version
```

Expect Python 3.12.x and `bearing 0.1.0`. The constraints file pins the dependencies.
If `python3.12` is missing, install Python 3.12 first. For installation errors, see
[troubleshooting](troubleshooting.md).

For MP4 export, also install:

```sh
python -m pip install -c requirements.lock -e '.[dev,video]'
```

PNG, PDF and GIF work with the base installation.

## 3. Verify the inputs

```sh
bearing verify-data
```

Expect `status: passed`, `utterances: 24`, `speakers: 8`. The speech files are bundled.
For attribution or restoration of missing files, see [input data](data_sources.md).

## 4. Run and view a small experiment

```sh
bearing paired-static --profile mel --max-speakers 1 --limit-conditions 1 --snr-db 20 --frames-per-case 2 --output outputs/quickstart/run-001
bearing plot --run outputs/quickstart/run-001 --kind summary --output outputs/quickstart/figures-001
```

Expect **12 rows**: 2 arrays × 2 selected frames × 3 methods.
Open `outputs/quickstart/figures-001/summary.png`.

| Run file | Contents |
|---|---|
| `frames.csv` | Frame estimates, truth, angle error, selected bins and compute time |
| `speaker_summary.csv`, `condition_summary.csv` | Speaker and condition summaries |
| `maps.npz` | Raw score maps aligned with the CSV rows |
| `example_frame.npz` | First input frame, score maps and frequency weights |
| `manifest.json`, `run.json` | Settings, input hashes and execution details |

Choose new output folders on each execution, for example `run-002` and `figures-002`.
Activate `.venv` again when opening a new terminal.

## 5. Reproduce a complete experiment

For first recordings from a physical UMA array, use the
[USB microphone recording guide](guides/hardware_recording.md).

Select a guide from the [experiment catalog](experiment_catalog.md).
Use [reproduction](reproduction.md) for a complete result comparison or
[visualization](visualization.md) for additional plots and animations.
