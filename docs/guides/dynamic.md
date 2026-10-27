# Moving source and receiver

Reproduce direction tracks for a moving cart/source (B1) and a stationary Go1-height receiver
with moving speech (B2). Complete [setup](../onboarding.md); run from the repository root.

## Inputs and settings

Use the bundled speech and `conditions_dynamic.json`: five motion/noise conditions and two arrays.
Use `--rir-update-ms-override 25` for the full run; this overrides the JSON's 100 ms value.
Analysis uses 40 ms windows with a 20 ms hop. Ground truth uses frame-centre receiver pose/yaw.

## Quick example

```sh
bearing dynamic --conditions configs/conditions_dynamic.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --max-speakers 1 --condition-name B1_cart_clean_scripted_motion --rir-update-ms-override 25 --output outputs/dynamic/smoke-001
bearing plot --run outputs/dynamic/smoke-001 --kind time-map --output outputs/dynamic/map-001
```

Expect 298 rows: 1 speaker × 149 frames × 2 arrays.
Open `outputs/dynamic/map-001/time-map.png`. The figure selects one array/series and records it.

## Full motion comparison

```sh
bearing dynamic --conditions configs/conditions_dynamic.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --max-speakers 8 --rir-update-ms-override 25 --output outputs/dynamic/run-001
bearing compare --expected reference_results/simulation/dynamic/frames.csv --actual outputs/dynamic/run-001/frames.csv
```

Expect 11,920 rows. Read `condition_table.csv`, `scene_summary.csv`, `frames.csv`, `maps.npz`
and the manifests. Plot full runs with the same `plot --kind time-map` command and a new output path.

## Expanded rooms and paths

```sh
bearing dynamic --conditions configs/conditions_dynamic_diversity.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --max-speakers 8 --rir-update-ms-override 25 --output outputs/dynamic/diversity-001
bearing compare --expected reference_results/simulation/dynamic_diversity/frames.csv --actual outputs/dynamic/diversity-001/frames.csv
```

Expect 38,144 rows from 16 room/path/noise conditions, 8 speakers and 2 arrays.
For a particular plot, select `--condition`, `--geometry` and `--speaker` as described in
[visualization](../visualization.md).

## RIR update intervals

Run the two clean conditions with two speakers. For 50 ms:

```sh
bearing dynamic --conditions configs/conditions_dynamic.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --max-speakers 2 --condition-name B1_cart_clean_scripted_motion --condition-name B2_stationary_Go1_clean_height_proxy --rir-update-ms-override 50 --output outputs/dynamic/convergence-50ms-001
bearing compare --expected reference_results/simulation/rir_interval/50ms/frames.csv --actual outputs/dynamic/convergence-50ms-001/frames.csv
```

Expect 1,192 rows. Replace 50 consistently with 100 or 25 to reproduce the other intervals.
Frame caps make sparse quick checks; use dense runs for temporal map analysis.
