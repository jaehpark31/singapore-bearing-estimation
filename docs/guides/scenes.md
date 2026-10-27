# Fixed and moving room scenes

Reproduce score maps, tracks and animations in rectangular, L-shaped, T-shaped, trapezoid and
corridor rooms. Complete [setup](../onboarding.md); run from the repository root.

## Inputs and settings

`scenes.json` defines room corners, height, source/receiver paths, noise and selected speech.
Suite `mel` compares baseline/Mel hard/Mel soft. Suite `pra` uses PRA SRP.
The cases use one utterance each and 40 ms windows with a 20 ms hop.

## One moving scene

```sh
bearing scenes --suite mel --scene corridor_opposing_motion --geometry 7 --output outputs/scenes/corridor-001
bearing plot --run outputs/scenes/corridor-001/7mic_corridor_opposing_motion --kind time-map --method mel_soft --output outputs/scenes/map-001
bearing animate --run outputs/scenes/corridor-001/7mic_corridor_opposing_motion --method mel_soft --animate --output outputs/scenes/animation-001
```

Expect 447 rows: 149 frames × 3 methods. Open:

- `outputs/scenes/map-001/time-map.png`: score map over time, truth, peak and active-frame error.
- `outputs/scenes/animation-001/scene.png`: room, trajectory and selected frame.
- `outputs/scenes/animation-001/scene.gif`: about 3 seconds at 10 fps, 1120×640.

Add `--video` to `animate` for MP4 after installing the video extra from [setup](../onboarding.md).

## Full scene suites

```sh
bearing scenes --suite mel --output outputs/scenes/mel-001
bearing scenes --suite pra --output outputs/scenes/pra-001
```

Mel produces 11 cases: four fixed scenes × two arrays plus three moving seven-microphone cases.
PRA produces 12 cases, including L-room motion. Case folders are named `<channels>mic_<scene>`.

## Output and comparison

Each case contains `frames.csv`, `srp_maps.npz`, `summary.csv` and `manifest.json`;
the suite root contains a combined `summary.csv`. Maps include a separate array for each method.

To compare the Mel corridor result:

```sh
bearing compare --expected reference_results/simulation/mel_scenes/7mic_corridor_opposing_motion/frames.csv --actual outputs/scenes/corridor-001/7mic_corridor_opposing_motion/frames.csv
```

The [full reproduction command](../reproduction.md) compares all cases against their reference tables.
Change `--methods`, `--geometry` or a copied scene config for a new experiment.
Drawn reflection rays are geometric examples; the plot does not encode path energy.
