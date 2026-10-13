# Fixed and moving polygonal scenes

Purpose: inspect how location, motion, room shape, array and frequency weighting affect the
actual SRP maps. Follow [onboarding](../onboarding.md). These illustrative scenes use one utterance each.

## Run one moving comparison

```sh
bearing scenes --suite mel --scene corridor_opposing_motion --geometry 7 --output outputs/scenes/corridor-001
bearing plot --run outputs/scenes/corridor-001/7mic_corridor_opposing_motion --kind time-map --method mel_soft --output outputs/scenes/map-001
bearing animate --run outputs/scenes/corridor-001/7mic_corridor_opposing_motion --method mel_soft --animate --output outputs/scenes/animation-001
```

The case contains 447 records (149 frames × 3 methods). The simulation writes frames, method maps,
summary, declarative scene/geometry metadata and visibility-checked geometric ray examples.
The visualization command only reads those records. The default GIF is 1120×640, about 3 s at 10 fps.
It labels the actual selected analysis time; it does not invent additional audio-frame estimates.

## Full scene suites

```sh
bearing scenes --suite mel --output outputs/scenes/mel-001
bearing scenes --suite meeting --output outputs/scenes/meeting-001
```

Mel recreates 11 paired cases: four fixed cases × two arrays and three moving cases × seven-mic
proxy. Meeting uses PRA and also includes the original L-room motion check. Per-case folders have
`<channels>mic_<scene>` names. Compare each Mel case to its same-named folder in
`snapshots/mel/scene_paired`. The [reproduction script](../reproduction.md) maps meeting names to
their original fixed/UMA-16/scene-suite/L-dynamic evidence.

Use `--methods baseline pra mel_soft` to create a new same-input study; do not label it as an
unchanged historical suite. `--geometry 7`, `16` or `both` overrides the suite's array selection.
Edit a copied `scenes.json` for new paths, SNRs or room shapes. Source/microphone containment is checked.

The rendered rays show a valid geometric first-order subset. They do not draw RIR intensity,
all higher-order paths, body scattering or diffraction. Next: [causal map analysis](temporal_latency.md).
