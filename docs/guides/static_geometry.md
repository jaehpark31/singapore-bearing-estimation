# Static speech and array geometry

Reproduce static speech/noise results and the effect of array radius, placement error and
estimator geometry. Complete [setup](../onboarding.md); run from the repository root.

## Inputs and settings

Use the bundled LibriSpeech fixture. `conditions_pilot.json` defines 16 room/noise conditions;
`conditions_geometry_sensitivity.json` defines four conditions for geometry comparisons.
Arrays include UMA-16 and assumed seven-microphone rings. See [configuration](../configuration.md).

## Quick example

```sh
bearing static --conditions configs/conditions_smoke.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --max-speech-files 1 --limit-conditions 1 --max-frames-per-case 2 --uma8-radius-mm 36 --output outputs/static/smoke-001
bearing plot --run outputs/static/smoke-001 --kind summary --output outputs/static/smoke-figures-001
```

Expect 4 rows: 1 utterance × 1 condition × 2 arrays × 2 windows.
Open `outputs/static/smoke-figures-001/summary.png`.

## Full static comparison

```sh
bearing static --conditions configs/conditions_pilot.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --uma8-radius-mm 30 36 42 --output outputs/static/run-001
bearing compare --expected reference_results/simulation/static/frames.csv --actual outputs/static/run-001/frames.csv
bearing plot --run outputs/static/run-001 --kind summary --output outputs/static/figures-001
```

Expect 15,360 rows: 24 utterances × 16 conditions × 4 arrays × 10 windows.
Use all 24 utterances; `--one-per-parent` selects only 8.

## Array geometry

```sh
bearing static --conditions configs/conditions_geometry_sensitivity.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --uma8-radius-mm 30 36 42 --uma8-angular-jitter-deg 0 5 10 --output outputs/geometry/sensitivity-001
bearing compare --expected reference_results/simulation/geometry_sensitivity/frames.csv --actual outputs/geometry/sensitivity-001/frames.csv
bearing static --conditions configs/conditions_geometry_sensitivity.json --speech-glob 'data/fixtures/librispeech_dev_clean_subset/audio/**/*.flac' --uma8-radius-mm 30 36 42 --uma8-angular-jitter-deg 0 5 10 --estimator-use-nominal-ring --output outputs/geometry/mismatch-001
bearing compare --expected reference_results/simulation/geometry_mismatch/frames.csv --actual outputs/geometry/mismatch-001/frames.csv
```

Expect 9,600 rows per run. Sensitivity uses the perturbed coordinates for rendering and estimation.
Mismatch keeps perturbed rendering but estimates with nominal coordinates.

## Output and viewing

Read `frames.csv` for angles/errors, `summary.csv` for conditions and `paired_utterances.csv`
for paired array comparisons. `manifest.json` records geometry, inputs and settings.
Generate a summary PNG/PDF for either geometry run with `bearing plot --kind summary` and its
run directory. Use a new figure output directory each time.
