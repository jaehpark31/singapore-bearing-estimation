# Causal map history and implementation timing

These analyses answer different questions. Follow [onboarding](../onboarding.md).

## Training-free causal map means

Generate a dense PRA room scene using the [scene guide](scenes.md), then:

```sh
bearing temporal --run outputs/scenes/meeting-001/7mic_T_room_corner_turn --method pra --history-maps 1 5 15 --output outputs/temporal/T-room-001
```

The mean uses current and past per-frame normalized maps. Inactive history stays in the input;
oracle activity only selects evaluation frames. Inspect `summary.csv` for MAE/p90 and recorded
history duration; inspect `frames.csv` for frame predictions. A larger history may reduce jitter
and add motion error/lag. This is not a learned network.

The full historical comparison uses all four L/T/trapezoid/corridor PRA cases. The
[reproduction script](../reproduction.md) constructs that combined analysis and checks it against
`snapshots/meeting/temporal_map_probe`. Sparse/capped irregularly spaced frames are rejected.

## Warmed stage timing

Run after other computation jobs finish, on a stable machine:

```sh
bearing latency --repeats 100 --warm 10 --output outputs/latency/run-001
bearing plot --run outputs/latency/run-001 --kind latency --output outputs/latency/figures-001
```

Expect 12 rows: six stages × two geometries. Stages cover custom total, PRA FFT+locate,
PRA locate on a prepared spectrum, FFT/window only, Mel hard and Mel soft. Inputs are seeded
random frames to isolate compute, not an accuracy test. Objects are built and warmed beforehand.

Times are milliseconds and host-dependent. These measurements exclude waveform input, RIR
rendering, resampling, VAD, USB, scheduling/communications and robot action. Do not infer complete
device latency or treat old versus current timings as numerical regression equality.
