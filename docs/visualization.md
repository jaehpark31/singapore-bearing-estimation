# Plot results and export animations

Use a completed run and the installed environment. Plotting reads saved results, so you can
change figures without rerunning the simulation. Write each figure set to a new output folder.

## Choose a plot

| View | Option | Required run files |
|---|---|---|
| Mean speaker error | `plot --kind summary` | `frames.csv` |
| Baseline-minus-method error by condition | `plot --kind conditions` | Paired frames/condition summary |
| True and estimated angle over time | `plot --kind track` | One temporal series |
| Azimuth × time score map | `plot --kind time-map` | CSV and raw maps |
| First-frame SRP maps and Mel weights | `plot --kind frame` | `example_frame.npz` |
| Median/p95 compute times | `plot --kind latency` | `stages.csv` |
| Room, top view, map and track | `animate` | Saved room/pose metadata and maps |
| GIF / MP4 | `animate --animate` / add `--video` | Same scene files |

## Paired condition comparison

Generate the full Mel run from [paired estimators](guides/paired_estimators.md), then:

```sh
bearing plot --run outputs/paired/mel-001 --kind conditions --method mel_soft --output outputs/visualization/conditions-001
```

Open `conditions.png` or `conditions.pdf`. `condition_comparison.csv` stores the values.
Positive values mean lower MAE than baseline, with equal speaker weight within each condition.

![Condition comparison example](../assets/condition-comparison.png)

## Time map

Generate the corridor run from [scenes](guides/scenes.md), then:

```sh
bearing plot --run outputs/scenes/corridor-001/7mic_corridor_opposing_motion --method mel_soft --kind time-map --output outputs/visualization/map-001
```

Open `time-map.png`. The plot overlays truth and saved map peaks. Grey marks oracle-inactive
intervals; the lower panel shows active-frame error. Scores are normalized within each frame.
For multi-series runs, select `--condition`, `--geometry` or `--speaker`; the chosen identifiers
are recorded with the plot. CSV peaks and map dimensions are checked before plotting.

## Room view, GIF and MP4

Install `.[dev,video]` as shown in [setup](onboarding.md) for MP4, then:

```sh
bearing animate --run outputs/scenes/corridor-001/7mic_corridor_opposing_motion --method mel_soft --animate --video --output outputs/visualization/corridor-001
```

Open `scene.png`/`scene.pdf`, `scene.gif` or `scene.mp4`.
`animation.json` records source frame indices/times, size and duration.
Omit `--video` for GIF only, or omit `--animate` for a still. `--frame` selects a saved frame;
`--fps` changes playback sampling. Playback uses the nearest available saved analysis frame.

![Scene example](../assets/scene.png)

Figures use Matplotlib, GIF uses Pillow, and MP4 uses FFmpeg. The exporter verifies GIF timing/size
and decodes MP4 after encoding. Room rays illustrate selected reflection paths.

## 높이별 실측과 시뮬레이션 비교

`bearing compare-height-recordings`로 공통 활성 음원 시각의 점수 지도와 방위각을
좌우로 동기화하는 단일 오프라인 HTML을 생성합니다.
입력·실행·표시 정책은 [높이별 비교 가이드](guides/height_comparison.md)를 참고합니다.
