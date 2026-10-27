# Spatial interference and room shape

Reproduce a second-speaker experiment and a volume-matched box/L-room comparison.
Complete [setup](../onboarding.md); run from the repository root.

## Inputs and settings

Use the bundled speech. `interferer_pilot.json` pins target/interferer utterances, positions and
target-to-interferer ratios (TIR). Each source has its own room response.
The room-shape experiment uses box and L-shaped rooms of 90 m³, with matching source/receiver
pose and absorption.

## Spatial second speaker

```sh
bearing interferer --config configs/interferer_pilot.json --subset-manifest data/fixtures/librispeech_dev_clean_subset/manifest.json --output outputs/interferer/run-001
bearing compare --expected reference_results/simulation/interference/frames.csv --actual outputs/interferer/run-001/frames.csv --fields clean_estimate_deg mixed_estimate_deg clean_target_error_deg mixed_target_error_deg mixed_interferer_error_deg mixed_srp_confidence
bearing plot --run outputs/interferer/run-001 --kind summary --output outputs/interferer/figures-001
```

Expect 640 frame rows and 64 scene summaries. Read `frames.csv`, `scene_summary.csv` and
`condition_summary.csv`. Open `outputs/interferer/figures-001/summary.png`.
TIR is calibrated over target-active samples; it differs from independent-channel sensor noise.

## Box versus L-shaped room

```sh
bearing room-shape --data data/fixtures/librispeech_dev_clean_subset --output outputs/room-shape/run-001
bearing compare --expected reference_results/simulation/room_shape/frames.csv --actual outputs/room-shape/run-001/frames.csv
```

Expect 480 rows: 2 rooms × 8 speakers × 2 arrays × 15 windows.
Read `summary.csv` for each room/array's mean speaker error, `per_speaker.csv` for speaker results,
and `frames.csv` for individual estimates.
For a reduced run, `--frames-per-file 3` creates 96 rows; compare complete runs to the reference.
Use the [scene guide](scenes.md) for room layouts and moving-source views.
