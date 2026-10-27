# Retained simulation results

Result tables and score maps for the configured experiments. Run the commands in the
[experiment guides](../../docs/experiment_catalog.md) and compare new outputs with these tables.

These are independent synthetic experiments. Speech inputs come from the pinned
[LibriSpeech subset](../../data/simulation/librispeech_dev_clean_subset/README.md);
synthetic noise, room/array/source geometry and seeds are specified in each manifest/config.
The table below describes each experiment's purpose. These historical folders keep their
experiment names; the exact computation date is only known where explicitly recorded in
a manifest. A Git commit date or this folder move is not a substitute for a computation date.
Historical manifests retain their original input path labels and hashes; current commands
use `data/simulation/`. Input identity is the unchanged content hash.

| Directory | Experiment |
|---|---|
| `direction_check/` | Clean-signal direction/sign check |
| `static/` | Static speech/noise and array radius |
| `geometry_sensitivity/`, `geometry_mismatch/` | Known and mismatched microphone coordinates |
| `dynamic/`, `dynamic_diversity/` | Moving source/receiver and room/path variations |
| `rir_interval/` | 100, 50 and 25 ms RIR updates |
| `interference/`, `room_shape/` | Second speaker and box/L-shaped rooms |
| `srp_static/`, `mel_static/` | Custom/PRA SRP and Mel weighting |
| `pra_scenes/`, `mel_scenes/` | Fixed/moving room scenes |
| `temporal/` | Causal averaging of PRA score maps |

`frames.csv` contains frame estimates and errors; summary CSVs aggregate those records.
Manifests describe inputs and settings. NPZ files contain score maps and selected frame examples.
Timing columns depend on the host and are excluded from numerical comparisons.

See [reproduction](../../docs/reproduction.md) for a complete run and result comparison.

For new retained runs, use `<analysis-date>_<task>_<purpose>/` and record input selections,
hashes, seeds, settings, date and purpose in the run metadata and README.
Real recordings and analyses using them live under `data/realworld/` and `results/realworld/`.
