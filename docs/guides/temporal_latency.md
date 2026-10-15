# Temporal map averaging and compute time

Complete [setup](../onboarding.md); run from the repository root.

## Inputs and settings

Temporal averaging reads saved, regularly sampled PRA maps from the [scene experiment](scenes.md).
It averages the current and past normalized maps, with history widths 1/5/15 by default.
The timing experiment instead uses seeded synthetic frames and pre-built estimators.

## Temporal averaging

First generate the PRA scene suite:

```sh
bearing scenes --suite meeting --output outputs/scenes/meeting-001
bearing temporal --run outputs/scenes/meeting-001/7mic_T_room_corner_turn --method pra --history-maps 1 5 15 --output outputs/temporal/T-room-001
```

Read `outputs/temporal/T-room-001/summary.csv` for active-frame MAE/p90 and history duration.
`frames.csv` contains each history width's predictions and errors; `manifest.json` records the method.
Five maps include up to 80 ms of past history; fifteen include up to 280 ms.
Inactive maps remain in the history. Source activity is used only to score results.

The [full reproduction command](../reproduction.md) combines the L/T/trapezoid/corridor cases
and compares their temporal results to the reference. Sparse frame-capped runs are unsuitable
for this analysis.

## Estimator compute time

Run after other computation finishes:

```sh
bearing latency --repeats 100 --warm 10 --output outputs/latency/run-001
bearing plot --run outputs/latency/run-001 --kind latency --output outputs/latency/figures-001
```

Expect 12 rows in `stages.csv`: 6 stages × 2 arrays. Open
`outputs/latency/figures-001/latency.png` for median/p95 times. PDF is also saved.
Stages are custom total, PRA FFT+locate, PRA locate with prepared spectrum, FFT/window only,
Mel hard and Mel soft.

Times are milliseconds for estimator computation. Input/rendering, VAD, USB, scheduling,
communications and robot action are excluded. Values depend on the host and are measured afresh.
