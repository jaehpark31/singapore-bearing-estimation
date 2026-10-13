# B1/B2 방·경로 다양화 파일럿 — 2026-09-29

## 질문과 방법

초기 B1/B2 실험의 한 방·한 직선 경로 결과가 다른 간단한 방·경로에서도 반복되는지 보았다. 실행 전에 [`conditions_dynamic_diversity.json`](../../config/conditions_dynamic_diversity.json)으로 **두 3D 직육면체 방 설정 × B1/B2 각각 두 경로 × 잡음 없음/채널 독립 백색 잡음 +5 dB**의 16조건을 고정했다. 검증된 LibriSpeech dev-clean **8화자 각 한 발화의 연속 3초**를 모든 조건에 넣었다. UMA-16의 문서상 4×4·42 mm 배열과, 실제 UMA-8 v2가 아닌 **반경 36 mm·7개 균등 원형 가정 배열**을 비교했다.

48 kHz, 40 ms 분석 창, 20 ms hop, 2° 방위각 격자, **25 ms 시간 변화 RIR 갱신(조건당 121개)**을 사용했다. B1은 카트 위치·yaw와 음원 위치가 함께 변하고, B2는 0.60 m 높이의 정지 Go1 **장착 가정**과 이동 음원을 썼다. 각 배열·조건의 음성·궤적·방은 동일했다. 백색 잡음의 +5 dB는 음성 활성 구간 **전체 평균** 목표 SNR이며 각 40 ms 창의 고정 SNR이 아니다.

## 장면별 결과

아래 범위는 각 방·경로에서 **8화자의 활성 프레임 p90 오차를 먼저 구한 뒤 중앙값**을 계산하고, 같은 시나리오의 네 방·경로 중앙값에서 최솟값–최댓값을 쓴 것이다. 괄호 앞은 네 중앙값의 중앙값이다. 단위는 도(°). 방·경로 네 개를 일반 모집단의 독립 표본으로 해석하지 않는다.

| 운용 장면·잡음 | UMA-16 문서 기하: 네 장면 중앙값의 중앙값 (범위) | 7마이크 36 mm `proxy`: 동일 지표 |
|---|---:|---:|
| B1 카트+이동 음성, 무잡음 | **2.1 (1.3–3.0)** | **3.5 (1.9–6.0)** |
| B1, 백색 잡음 +5 dB | **18.4 (11.6–32.9)** | **69.0 (47.1–82.5)** |
| B2 정지 Go1 높이 가정+이동 음성, 무잡음 | **3.1 (1.3–6.5)** | **4.7 (2.1–7.3)** |
| B2, 백색 잡음 +5 dB | **19.4 (11.7–34.1)** | **68.2 (51.1–86.3)** |

![방·경로별 화자 p90 중앙값](dynamic_diversity_heatmap.png)

이 네 장면씩에서는 초기 한 장면 파일럿과 마찬가지로 백색 잡음에서 두 배열 모두 오차가 커지고, 7마이크 **가상 배치**의 증가폭이 더 컸다. 청정 조건의 작은 오차만 보고 후보를 결정하면 위험하다는 근거가 강화됐다. 그러나 시나리오당 방 두 설정·직선 경로 두 개, 같은 8화자·한 잡음 seed 구조이므로 실제 UMA-8 v2 장치 우열이나 일반적인 실내 성능으로 외삽할 수 없다.

두 방은 크기(6×5×3 m vs 8×7×3.5 m), 흡음계수(0.7 vs 0.15), 반사 차수(1 vs 3)가 **함께** 바뀐다. 표의 방별 차이는 잔향 하나의 분리된 인과 효과가 아니다. 실제 RT60/DRR은 아직 측정하지 않았다. 두 경로는 모두 직선 보간이며 가림, 회절, Go1 몸체·접지/모터 측정 소음, 마이크 소자 응답, RAW 채널 맵·동기, USB부터 출력까지 지연이 빠져 있다. 잡음 난수는 각 조건에 고정돼 배열 간 짝지음은 되지만 방·경로 사이에 동일한 파형 실현을 강제하지 않으므로 방/경로 효과의 엄밀한 요인 추정으로 쓰지 않는다.

## 재현

`work/Task23_Simulation_v2`에서 실행:

```sh
.venv/bin/python config/make_dynamic_diversity.py
.venv/bin/python -m task23_v2.dynamic \
  --conditions config/conditions_dynamic_diversity.json \
  --speech-glob 'data/librispeech_dev_clean_subset/audio/**/*.flac' \
  --output results/dynamic_diversity_8sp \
  --source-label verified_OpenSLR_LibriSpeech_dev_clean_subset \
  --seed 23 --max-speakers 8 --rir-update-ms-override 25
MPLCONFIGDIR=.mplconfig .venv/bin/python analysis/analyze_dynamic_diversity.py \
  --summary results/dynamic_diversity_8sp/scene_summary.csv \
  --output results/dynamic_diversity_8sp
```

`manifest.json`의 현재 코드·조건표 SHA-256과 원본 발화 해시가 일치한다. `frames.csv` **38,144행**, `scene_summary.csv` **256행**이며, `acoustic_scene_medians.csv`는 16조건×2배열의 화자 중앙값, `scenario_ranges.csv`는 네 방·경로 범위다. 본 실행은 기존 `dynamic_pilot/`의 한 방·한 경로 결과를 덮어쓰지 않는 별도 확장 실험이다.
