# Moving source and receiver

Purpose: B1 moving cart/source and B2 stationary Go1-height proxy/moving source, using one
continuous waveform and time-varying RIRs. Follow [onboarding](../onboarding.md) first.

## First motion run

```sh
bearing dynamic --conditions configs/conditions_dynamic.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --max-speakers 1 --condition-name B1_cart_clean_scripted_motion --rir-update-ms-override 25 --output outputs/dynamic/smoke-001
bearing plot --run outputs/dynamic/smoke-001 --kind time-map --output outputs/dynamic/map-001
```

Expect 298 records: one speaker × 149 frames × two arrays, plus `maps.npz`, condition table and
per-scene summaries. The map command selects one condition/speaker/array; the selection is saved
with the figure. `--max-frames-per-scene` produces sparse functional checks, not dense motion evidence.

## Full baseline and expanded rooms/paths

```sh
bearing dynamic --conditions configs/conditions_dynamic.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --max-speakers 8 --rir-update-ms-override 25 --output outputs/dynamic/run-001
bearing compare --expected snapshots/v2/dynamic_pilot/frames.csv --actual outputs/dynamic/run-001/frames.csv
bearing dynamic --conditions configs/conditions_dynamic_diversity.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --max-speakers 8 --rir-update-ms-override 25 --output outputs/dynamic/diversity-001
bearing compare --expected snapshots/v2/dynamic_diversity_8sp/frames.csv --actual outputs/dynamic/diversity-001/frames.csv
```

The baseline has 11,920 records. The expanded set is a different declared study; use its own
comparison. Ground truth subtracts receiver yaw at frame-centre time. Oracle activity is scored
separately; `estimate_ms` excludes offline RIR/render cost.

## RIR interval sensitivity

Use clean B1/B2 only and two speakers. Run separately at 100, 50 and 25 ms. For example:

```sh
bearing dynamic --conditions configs/conditions_dynamic.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --max-speakers 2 --condition-name B1_cart_clean_scripted_motion --condition-name B2_stationary_Go1_clean_height_proxy --rir-update-ms-override 50 --output outputs/dynamic/convergence-50ms-001
bearing compare --expected snapshots/v2/dynamic_convergence_50ms/frames.csv --actual outputs/dynamic/convergence-50ms-001/frames.csv
```

Replace 50 consistently with 100 or 25 for the other runs/snapshots. Reduced sensitivity is not a
convergence proof or a real robot motion model. Next: [room/scene visualizations](../visualization.md).
