# Custom/PRA SRP and Mel comparisons

Compare methods on the same microphone frames. Complete [setup](../onboarding.md) and run from
the repository root.

## Inputs and settings

`paired_static.json` defines 8 speakers, four room/distance conditions, white noise at 5/20/30 dB,
two arrays, and 8 selected active frames per condition. Analysis is 48 kHz, 40 ms windows,
20 ms hop, 2° grid and 300–4,000 Hz.

- Profile `srp`: custom SRP-PHAT (`baseline`) and pyroomacoustics SRP (`pra`).
- Profile `mel`: baseline, Mel band selection (`mel_hard`) and frequency weighting (`mel_soft`).

For new analyses, the public `FrameEstimator(geometry)` defaults to `pra` (pyroomacoustics
SRP-PHAT). These reproduction profiles select their methods explicitly. Their saved `baseline`
label continues to mean the custom implementation; Mel hard/soft here build on that custom kernel.

## Quick example

```sh
bearing paired-static --profile mel --max-speakers 1 --limit-conditions 1 --snr-db 20 --frames-per-case 2 --output outputs/paired/smoke-001
bearing plot --run outputs/paired/smoke-001 --kind frame --output outputs/paired/frame-001
```

Expect 12 rows. Open `outputs/paired/frame-001/frame.png` for the first saved frame's maps/weights.

## Custom versus PRA

```sh
bearing paired-static --profile srp --output outputs/paired/srp-001
bearing compare --expected reference_results/simulation/srp_static/frames.csv --actual outputs/paired/srp-001/frames.csv
bearing plot --run outputs/paired/srp-001 --kind conditions --method pra --output outputs/paired/pra-figures-001
```

Expect 3,072 rows. Comparison accepts the reference method labels `custom GCC–SRP` and
`pyroomacoustics SRP`. Open `outputs/paired/pra-figures-001/conditions.png`.

## Mel hard/soft comparison

```sh
bearing paired-static --profile mel --output outputs/paired/mel-001
bearing compare --expected reference_results/simulation/mel_static/frames.csv --actual outputs/paired/mel-001/frames.csv
bearing plot --run outputs/paired/mel-001 --kind conditions --method mel_soft --output outputs/paired/conditions-001
```

Expect 4,608 rows. Open `outputs/paired/conditions-001/conditions.png`.
Positive heatmap values indicate lower MAE than the baseline; speakers have equal weight per condition.

## Output and viewing

`frames.csv` contains predictions/errors for each method. `speaker_summary.csv` and
`condition_summary.csv` contain aggregate errors and timings. `maps.npz` stores all raw maps;
`example_frame.npz` stores the first input frame and weights. Use [visualization](../visualization.md)
for summary, condition, frame and temporal plots. The first-frame diagnostic is an example input;
use the condition summaries to compare overall results.
