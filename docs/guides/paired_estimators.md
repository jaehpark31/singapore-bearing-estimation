# Same-input custom/PRA and Mel comparisons

Purpose: compare implementation/method choices with **identical** microphone frames. These
settings differ from the earlier v2 static noise matrix. Follow [onboarding](../onboarding.md).

## Small example and frame diagnostic

```sh
bearing paired-static --profile mel --max-speakers 1 --limit-conditions 1 --snr-db 20 --frames-per-case 2 --output outputs/paired/smoke-001
bearing plot --run outputs/paired/smoke-001 --kind frame --output outputs/paired/frame-001
```

Expect 12 records and one first-input-frame diagnostic. That diagnostic is not a representative
improvement example; it identifies the first saved input. Maps/weights retain the complex phase.

## Full custom versus PRA

```sh
bearing paired-static --profile meeting --output outputs/paired/meeting-001
bearing compare --expected snapshots/meeting/static_paired/frames.csv --actual outputs/paired/meeting-001/frames.csv
```

Expect 3,072 records. Comparison translates the historical `custom GCC–SRP` and `pyroomacoustics SRP`
labels to `baseline` and `pra`. These are distinct numerical implementations, not interchangeable
names for one result.

## Full Mel hard/soft

```sh
bearing paired-static --profile mel --baseline snapshots/meeting/static_paired/frames.csv --output outputs/paired/mel-001
bearing compare --expected snapshots/mel/static_paired/frames.csv --actual outputs/paired/mel-001/frames.csv
bearing plot --run outputs/paired/mel-001 --kind conditions --method mel_soft --output outputs/paired/conditions-001
```

Expect 4,608 records and 1,536 checked historical baseline peaks. The heatmap uses baseline MAE
minus comparison MAE; positive is lower observed error. It gives equal weight to speakers within
each room/pose/SNR/array setting. Soft improvement is not universal; retain worsening cases.

`paired_static.json` defines speech duration, seed, geometry seed, frame/hop/grid/band, SNRs and
the four room/pose conditions. Use a new config and run ID for new conditions. Next: [Mel scenes](scenes.md).
