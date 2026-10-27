# Reference results

Result tables and score maps for the configured experiments. Run the commands in the
[experiment guides](../docs/experiment_catalog.md) and compare new outputs with these tables.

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
| [`hardware_room_20261020_v1/`](realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/README.md) | Exploratory local UMA16/iPhone recordings; one take per condition, corner truth unavailable |

`frames.csv` contains frame estimates and errors; summary CSVs aggregate those records.
Manifests describe inputs and settings. NPZ files contain score maps and selected frame examples.
Timing columns depend on the host and are excluded from numerical comparisons.

See [reproduction](../docs/reproduction.md) for a complete run and result comparison.
