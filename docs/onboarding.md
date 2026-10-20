# Onboarding: from a clean checkout to a checked result

## Prerequisites

Obtain collaborator access to the private repository. Install Git and Python 3.12.
The validated local runtime is Python 3.12.14 on macOS; CI exercises Python 3.12 on Linux/macOS.
Native Windows is outside the currently validated platform set.

All commands below run from the repository root: the directory containing `pyproject.toml`.
They use a new local environment, not the original Codex workspace or its installed packages.

## 1. Get the code

```sh
git clone https://github.com/jaehpark31/singapore-bearing-estimation.git
cd singapore-bearing-estimation
git status --short
```

An empty status means the checkout is unchanged. Access errors are resolved by accepting the
GitHub invitation and authenticating Git, not by changing the repository to public.

## 2. Install the frozen environment

```sh
python3.12 --version
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock -e '.[dev]'
bearing --version
```

Expect Python 3.12.x and `bearing 0.1.0`. `requirements.lock` constrains runtime and development
dependencies; `uv.lock` records their distributions/hashes. If a wheel is unavailable,
pyroomacoustics may need the platform's C++ build tools. See [troubleshooting](troubleshooting.md).
Do not commit `.venv`, package caches or generated font caches.

Optional MP4 support:

```sh
python -m pip install -c requirements.lock -e '.[dev,video]'
```

GIF/PNG/PDF require only the base installation. The video extra supplies an FFmpeg executable
when the system does not already have one.

## 3. Verify the exact input fixture

```sh
bearing verify-data
```

Expect `status: passed`, `utterances: 24`, `speakers: 8`. This checks the SHA-256 and native audio
format of every pinned file. Read [data sources](data_sources.md) before replacing the fixture.
No download is needed for the initial examples.

To restore missing files from the official `dev-clean.tar.gz`, download the archive URL recorded
in the fixture manifest, then use the location where you saved it:

```sh
bearing restore-data --archive data/raw/dev-clean.tar.gz
bearing verify-data
```

The restore command checks the pinned archive MD5 and extracts only the 24 named regular files.
The archive is a user-provided input, not included in Git.

## 4. Run the basic checks

```sh
python -m unittest discover -s tests -v
ruff check src tests scripts
ruff format --check src tests scripts
python scripts/check_docs.py
```

The tests include a real-speech, direct-path pyroomacoustics RIR check and all four estimator
contracts, in addition to geometry, SNR, motion bookkeeping and comparison integrity.

## 5. Run the smallest complete example

```sh
bearing paired-static --profile mel --max-speakers 1 --limit-conditions 1 --snr-db 20 --frames-per-case 2 --output outputs/quickstart/run-001
bearing plot --run outputs/quickstart/run-001 --kind summary --output outputs/quickstart/figures-001
```

The run produces 12 rows: 2 arrays × 2 selected frames × 3 methods. Inspect:

| File | Purpose |
|---|---|
| `frames.csv` | Per-method estimates, truth, error, selected FFT bins and compute time |
| `speaker_summary.csv` | Speaker-level aggregation |
| `condition_summary.csv` | Equal-speaker condition comparison |
| `maps.npz` | Raw SRP score map aligned one-to-one with the CSV rows |
| `example_frame.npz` | First saved input frame, maps and post-PHAT weights |
| `manifest.json` | Effective conditions, geometry evidence and input hashes |
| `run.json` | Environment, options, code and artifact identity |

Open `outputs/quickstart/figures-001/summary.png`. This small run checks the pipeline;
it does not reproduce the full study or establish a general performance claim.

## 6. Choose a study and contribute

For first recordings from a physical UMA array, use the
[USB microphone recording guide](guides/hardware_recording.md).

Follow the [experiment catalog](experiment_catalog.md), then the linked purpose-specific guide.
Use a new output directory for every run. If you only want new plots, reuse a saved run;
you do not need to recompute RIRs. Read [CONTRIBUTING](../CONTRIBUTING.md) before your first PR.
