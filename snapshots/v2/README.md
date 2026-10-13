# Task 2.3 v2 result index — 2026-09-29

The meeting's current evidence is in the first group below. Read each local manifest before quoting a number. `uma8_proxy` always means **assumed seven-microphone geometry**, never measured UMA-8 v2 performance.

## Meeting evidence

| Directory | What it answers | Scope |
|---|---|---|
| [`libri_pilot_24utt/`](libri_pilot_24utt/) | Static speech and independent-channel white/impulsive noise across 16 predeclared 3D shoebox conditions | 8 speakers × 3 utterances; 24 files; final v0.2.0 noise seed rule; 30/36/42 mm assumed ring vs documented UMA-16 coordinates |
| [`dynamic_pilot/`](dynamic_pilot/RESULTS_KO.md) | B1 moving cart + moving speech; B2 stationary Go1 height proxy + moving speech | 8 speakers × one three-second excerpt; one room and one trajectory per scenario; 25 ms RIR knots |
| [`dynamic_diversity_8sp/`](dynamic_diversity_8sp/RESULTS_KO.md) | Whether B1/B2 white-noise failures persist across additional room/path settings | 8 speakers; two room settings × two straight paths per scenario; clean and white +5 dB; 25 ms RIR knots |
| [`interferer_pilot/`](interferer_pilot/README.md) | Target speech with a second, spatially coherent speaker | 8 different-speaker utterance pairs; two rooms; target-active average TIR ±5 dB |
| [`geometry_sensitivity_24utt/`](geometry_sensitivity_24utt/) and [`geometry_mismatch_24utt/`](geometry_mismatch_24utt/) | Assumed ring radius, angular placement error and estimator coordinate mismatch | Four selected acoustic conditions, 24 utterances, one geometry-jitter seed; exploratory |
| [`room_shape_probe/`](room_shape_probe/README.md) | Whether the pipeline can run a nonrectangular extruded 3D L-shaped room | One easy pose; eight speakers; functional check only |

## Validation and superseded pilots

- `clean_sign_qa/`: no-added-noise direction-sign check with actual speech.
- `dynamic_convergence_100ms/`, `dynamic_convergence_50ms/`, `dynamic_convergence_25ms/`: two-speaker clean RIR-knot comparison underlying `dynamic_pilot/convergence_check.csv`.
- `smoke/` and `mismatch_smoke/`: synthetic signal or small functional checks; **not performance evidence**.
- `libri_pilot/`: early eight-utterance static run with first-active-window selection; **superseded by `libri_pilot_24utt/`**. Do not quote it at the meeting.

Frame rows within one utterance or trajectory are correlated. For the motion result use the per-speaker rows in `dynamic_pilot/scene_summary.csv` and summarize across speakers. The static pooled-frame p90 is descriptive for its condition matrix. All SNR/TIR labels refer to an **overall target-active power ratio**; individual 40 ms windows can have much lower or higher ratios.
