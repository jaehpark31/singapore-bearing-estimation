# Configuration reference

Run commands from the repository root. Copy a configuration to a new named file before changing
an experiment; keep its hash and the command with the resulting run.
Reproduction uses the tracked settings unchanged.

| File | Purpose |
|---|---|
| `conditions_pilot.json` | 16 shoebox/noise conditions for the 24-utterance static study |
| `conditions_smoke.json` | Small functional condition set |
| `conditions_clean_qa.json` | Separate no-added-noise direction/sign QA |
| `conditions_geometry_sensitivity.json` | Four conditions used for radius/jitter/calibration comparisons |
| `conditions_dynamic.json` | B1/B2 receiver/source endpoints, yaw and noise |
| `conditions_dynamic_diversity.json` | Expanded B1/B2 rooms and paths |
| `interferer_pilot.json` | Target/interferer pairs, independent RIR poses and active-power TIR |
| `paired_static.json` | Four room/pose settings, matched frames and custom/PRA or Mel comparisons |
| `scenes.json` | Explicit fixed, waypoint, orbit and opposing-motion polygon scenes |

## Coordinates, rates and noise

Positions and room sizes are metres; yaw/azimuth/elevation are degrees. Local +x is front.
The standard analysis is 48 kHz, 40 ms window, 20 ms hop, 2° horizontal grid, 300–4,000 Hz.
`static`/`dynamic` expose window/hop/grid CLI options; paired/scenes store them in JSON.

`snr_db` refers to clean rendered target power divided by independent-channel noise power over
oracle-active samples. A quiet individual window can have a much lower local SNR. `tir_db`
instead refers to target versus a spatial interferer with its own waveform and RIR.

UMA-16 geometry is fixed to the documented 4×4, 42 mm layout. Proxy radius, yaw rotation and
angular jitter are parameters of an assumed seven-microphone ring. In a normal sensitivity
run the estimator knows the perturbed coordinates. `--estimator-use-nominal-ring` deliberately
uses nominal coordinates for estimation while retaining perturbed rendering geometry.

[Product briefs and user manuals](hardware/README.md) are bundled for reference.

## Temporal motion

Dynamic endpoints/yaw interpolate in world coordinates. `rir_update_ms` is the acoustic snapshot
interval; it differs from the analysis hop. Use `--rir-update-ms-override 25` for the full
dynamic run. The original JSON contains 100 ms; the effective override is recorded.

Scene trajectories are JSON models: constant point, waypoints, linear path, linear plus sine,
orbit, and constant/sinusoidal yaw. The configuration specifies speaker index and seed.
Fixed scene/source/array cases compute one RIR, rather than redundant identical snapshots.

## Reproducible selection

Static selection is up to the requested evenly spaced oracle-active frames across the excerpt.
Dynamic frame caps sample the whole trajectory and are functional checks, not the dense full run.
Paired experiments select one sorted utterance per speaker and rotate method timing order.
The interference configuration pins exact different-speaker utterance IDs.

Do not change file selection, noise seed, oracle threshold, frame-centre truth or rendered versus
estimator geometry during a cleanup without documenting and reviewing the resulting differences.
