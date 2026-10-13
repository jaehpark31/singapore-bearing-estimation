# Static speech and array geometry

Purpose: compare arrays on the same speech, room/source field, noise seed and selected frames.
Prerequisite: complete [onboarding](../onboarding.md). Run from the repository root.

## Small pipeline check

```sh
bearing static --conditions configs/conditions_smoke.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --max-speech-files 1 --limit-conditions 1 --max-frames-per-case 2 --uma8-radius-mm 36 --output outputs/static/smoke-001
bearing plot --run outputs/static/smoke-001 --kind summary --output outputs/static/smoke-figures-001
```

Expect 4 frame records: one file × one condition × two arrays × two selected windows.
Inspect `frames.csv`, `summary.csv`, `paired_utterances.csv`, `manifest.json`, `run.json` and the PNG.

## Full 24-utterance historical study

```sh
bearing static --conditions configs/conditions_pilot.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --uma8-radius-mm 30 36 42 --output outputs/static/run-001
bearing compare --expected snapshots/v2/libri_pilot_24utt/frames.csv --actual outputs/static/run-001/frames.csv
```

Expect 15,360 records: 24 utterances × 16 conditions × 4 arrays × 10 selected windows.
Do not use `--one-per-parent` for this study: that selects only 8 utterances.

## Geometry sensitivity and calibration mismatch

```sh
bearing static --conditions configs/conditions_geometry_sensitivity.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --uma8-radius-mm 30 36 42 --uma8-angular-jitter-deg 0 5 10 --output outputs/geometry/sensitivity-001
bearing compare --expected snapshots/v2/geometry_sensitivity_24utt/frames.csv --actual outputs/geometry/sensitivity-001/frames.csv
bearing static --conditions configs/conditions_geometry_sensitivity.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --uma8-radius-mm 30 36 42 --uma8-angular-jitter-deg 0 5 10 --estimator-use-nominal-ring --output outputs/geometry/mismatch-001
bearing compare --expected snapshots/v2/geometry_mismatch_24utt/frames.csv --actual outputs/geometry/mismatch-001/frames.csv
```

Each has 9,600 records. Sensitivity uses the simulated coordinates in the estimator; mismatch
uses a nominal ring to estimate perturbed rendering geometry. Read the calibration mode and
geometry coordinates in the manifest. The jitter seed is one controlled example, not a measured
distribution of device tolerances. Next: [paired method comparisons](paired_estimators.md).
