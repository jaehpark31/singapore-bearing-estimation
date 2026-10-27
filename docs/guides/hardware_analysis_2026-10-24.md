# UMA16 Room v1 · 2026-10-24 분석

장소: **kaist-e3-cs-2nd-room0**. 10/27 장소 이름과 보관 경로를 정리했습니다.
이 문서의 수집일·분석일·수치 결과는 그대로 유지합니다.

10/20 수집한 최종 **8조건을 모두 분석**했습니다. 중앙 1 m 기존 결과를 재현하고,
미분석 7조건의 취득 상태·정렬·PRA 방위각·주파수 대역·시뮬레이션 기준을 확인했습니다.
데이터셋은 [uma16_room_20261020 v1.0.0](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/README.md)입니다.

현재 데이터에서 가림 없는 중앙 1/2 m와 구석 1 m는 정면 근처에 안정적으로 모입니다.
중앙 장애물 조건과 구석 2 m 이상은 큰 편차 또는 방향 전환이 나타났습니다.
조건당 1회 수집이므로 일반적인 성능이나 장애물의 단독 인과 효과로 해석하지 않습니다.

## 결과와 볼거리

- [8조건 3D 재생](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/kaist-e3-cs-2nd-room0_azimuth_playback.html):
  조건 선택·시간 이동·방 전체 보기·아크릴판 배치 표시·선택적 청취.
  서버 없이 HTML을 브라우저로 열 수 있습니다. Safari에서 실제 열기·조건 선택·무음 재생을 확인했습니다.
- [프레임별 방위각](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/figures/azimuth_tracks_all_eight_conditions.png)
- [SRP 지도](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/figures/srp_phat_azimuth_score_maps.png)
- [주파수 대역 비교](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/figures/frequency_band_azimuth_deviation_and_spread.png)
- [정렬 검토](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/figures/recording_to_source_envelope_alignment.png)
- [PSD·관측 채널 간 시간차](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/figures/recorded_spectra_and_gcc_phat_relative_delays.png)
- [전체 수치 요약](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/recorded_dataset_analysis_summary.json),
  [지표 CSV](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/pra_srp_phat_condition_and_frequency_metrics.csv),
  [취득 검사 CSV](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/recording_quality_and_source_alignment.csv).

## 공통 분석 방법

- 원본 16채널 PCM을 그대로 읽고, 확인한 USB–MIC 매핑을 사용했습니다.
- PRA SRP-PHAT, 단일 far-field 음원, 수평 2° 격자, 음속 343 m/s.
- Hann 40 ms / hop 20 ms, 프레임 중심 시각. 추정값의 시간 평균·평활화 없음.
- 주 분석은 300–4,000 Hz. 탐색 대역은 300–1,000 / 1,000–2,000 / 2,000–4,000 Hz.
- 모든 대역에서 **같은 300–4,000 Hz 기준 정렬과 원본 활성 프레임**을 사용했습니다.
  대역별로 정렬이나 평가하기 쉬운 프레임을 다시 선택하지 않았습니다.
- 활성 표시는 원본 음원 파워가 peak −20 dB 이내인 구간이며, VAD나 추정기 입력이 아닙니다.
- 각 조건 380프레임을 보관했고 같은 활성 218프레임에서 요약했습니다.
  인접 활성 프레임 변화는 두 프레임이 모두 활성인 쌍에서만 계산했습니다.
- 아래 평균·표준편차는 결과 요약 통계입니다. 프레임별 추정을 평균해서 만든 값이 아닙니다.

중앙 조건의 기준은 사용자 보고 정면 0°이며 배치 불확실성은 정량화하지 않았습니다.
구석은 좌표·45° 회전 설명이 대략적이므로 정확도·실패율 필드는 `null`로 유지하고,
**명목 정면에서의 편차**와 원형 변동성만 별도로 보고합니다.
초기 handheld 자료는 여전히 정량 평가에서 제외합니다.

## 전체 대역 결과

‘평균 절대 편차’는 중앙에서는 보고된 정면 기준 오차, 구석에서는 명목 정면과의 차이입니다.
구석의 수치를 정확한 방위각 MAE로 읽지 않습니다. 원형 표준편차는 방향의 퍼짐을 나타냅니다.

| 과거 조건 | 최종 조건 | 평균 절대 편차 | 편차 p95 | 원형 표준편차 | 15° 초과 비율 |
|---|---|---:|---:|---:|---:|
| 1-a | 중앙 가림 없음 1 m | 2.30° | 4.0° | 0.84° | 0.0% |
| 1-b | 중앙 가림 없음 2 m | 1.05° | 2.0° | 1.45° | 0.0% |
| 2-b | 중앙 판 있음 2 m, 판 앞 1 m | 50.40° | 66.3° | 30.56° | 97.2% |
| 2-a | 중앙 판 있음 3 m, 판 앞 1 m | 44.33° | 64.0° | 47.35° | 92.2% |
| 3-a | 구석 가림 없음 1 m | 1.33°* | 2.0°* | 1.16° | 0.0%* |
| 3-b | 구석 가림 없음 2 m | 47.40°* | 104.3°* | 69.07° | 43.6%* |
| 3-c | 구석 판 있음 2 m, 판 앞 1 m | 79.58°* | 156.3°* | 83.70° | 96.3%* |
| 3-d | 구석 판 있음 4 m, 판 앞 3 m | 79.76°* | 106.0°* | 46.75° | 89.4%* |

`*`는 명목 정면 기준 진단이며 실제 각도 정확도나 실패 확률이 아닙니다.
중앙의 15° 초과 비율도 이번 활성 프레임의 경험적 비율입니다. 독립 반복의 확률 추정이 아닙니다.

### 관측한 패턴

1. **중앙 가림 없음 1/2 m**는 정면 근처에 모였습니다. 2 m의 오차가 더 작지만
   거리 증가가 성능을 개선한다고 결론 내릴 반복 자료는 없습니다.
2. **중앙 판 2 m**는 주로 오른쪽 약 50° 부근에 몰리고 일부 프레임에서 다른 방향으로
   전환합니다. **중앙 판 3 m**는 양옆 방향 사이의 전환이 더 빈번합니다.
   인접 활성 프레임 변화의 중앙값은 각각 2° / 37°입니다.
3. **구석 가림 없음 2 m**는 정면 성분이 남아 있으면서 약 ±100° 부근으로 튀는 패턴이
   보입니다. 인접 변화 중앙값은 92°입니다. 평균 방향 하나만 보면 이 다중 피크를 놓칩니다.
4. **구석 판 2/4 m**는 명목 정면과 크게 다른 방향이 반복됩니다. 4 m는 주로 오른쪽
   약 90° 근처로 쏠립니다. 2 m와 4 m 사이에는 판 위치도 1→3 m로 바뀌어
   거리 하나의 효과로 분리할 수 없습니다.

이 패턴만으로 반사 경로 하나를 실제 도달 방향이라고 확정하거나,
채널 순서·배열 yaw를 결과에 맞춰 다시 교정하지 않았습니다.

## 주파수 대역별 탐색

같은 활성 프레임에서 계산한 평균 절대 정면 편차입니다. 구석은 여전히 명목 편차입니다.

| 조건 | 300–4,000 Hz | 300–1,000 Hz | 1,000–2,000 Hz | 2,000–4,000 Hz |
|---|---:|---:|---:|---:|
| 중앙 가림 없음 1 m | 2.3° | 20.9° | 3.2° | 2.2° |
| 중앙 가림 없음 2 m | 1.0° | 18.8° | 4.3° | 1.2° |
| 중앙 판 2 m | 50.4° | 24.9° | 47.7° | 52.4° |
| 중앙 판 3 m | 44.3° | 32.0° | 48.7° | 46.2° |
| 구석 가림 없음 1 m | 1.3° | 55.0° | 36.6° | 1.4° |
| 구석 가림 없음 2 m | 47.4° | 99.8° | 71.4° | 18.5° |
| 구석 판 2 m | 79.6° | 86.8° | 71.3° | 97.3° |
| 구석 판 4 m | 79.8° | 65.9° | 79.9° | 73.1° |

가림 없는 조건에서 낮은 대역 단독 사용이 불안정하고, 구석 가림 없는 2 m에서는
2–4 kHz 사용 시 편차가 감소합니다. 중앙 판 조건에서는 낮은 대역의 편차가 상대적으로 작지만
여전히 25–32° 수준입니다. 모든 조건에 공통으로 좋은 대역은 확인하지 못했습니다.

이는 특정 음원·단일 take에서 **대역을 바꾸었을 때 관측한 추정 차이**입니다.
음원 대역 에너지·방·폰·마이크·장애물 효과가 합쳐져 있어 ‘어느 주파수가 실패의 원인’이라고
분리한 결과가 아닙니다. 이 자료에서 가장 좋아 보인 대역으로 기본값을 교체하거나
독립 평가 성능으로 보고하지 않았습니다.

## 취득 상태와 신호 진단

- 8조건 모두 16채널·48 kHz·15초이며 capture metadata와 실제 표본 수가 일치했습니다.
- 모든 채널에 0이 아닌 신호가 있고, near-full-scale 표본과 PortAudio stream 오류는 없었습니다.
- 10 ms RMS envelope 정렬 상관은 **0.787–0.907**입니다. 발화 패턴의 대응을 그림으로
  검토했으며, 전 조건의 원본 내용 구간이 녹음 안에 들어갑니다.
- 일부 조건에서 추정된 재생 파일 원점이 음수입니다(최저 약 −0.39초).
  앞 무음 전체가 포착되었다거나 재생 시작 지연을 정밀 측정했다는 뜻으로 쓰지 않습니다.
  이번 검토는 실제 발화 구간의 거친 정렬이며, 전파 지연·클럭 드리프트·하드웨어 latency 교정이 아닙니다.
- PSD는 각 조건의 스펙트럼과 표시용 대역 정규화 형태를 저장했습니다. 원본 수치 입력은
  정규화하지 않았습니다. 취득 CSV의 dBFS는 교정된 SPL이 아닙니다.
- USB1 기준 GCC-PHAT 상대 지연을 저장했습니다. 실제 peak는 마이크 간격에 따른 탐색
  범위에서 선택했으며 정답 방향은 peak 선택에 사용하지 않았습니다.
  이 차이는 직접음 하나의 지연이라고 확정한 값이 아닙니다.
- 이후 7조건에 별도 배경을 수집하지 않았으므로 조건별 독립 SNR·배경 변화 비교는 하지 않았습니다.
  처음 중앙 1 m의 배경은 그대로 보관하며 다른 조건의 새 배경으로 취급하지 않았습니다.

## 시뮬레이션 기준과 sim-to-real 차이

서로 다른 배열·음원 배치 6개에 대해 **직접음 / 가정 반사** 기준 2개씩, 총 12개를 생성했습니다.
실측과 같은 canonical PCM·채널 기하·PRA 설정을 사용합니다. 난수·추가 잡음은 없습니다.
가정 반사는 균일 에너지 흡음률 0.4·8차 image-source이며 실제 RT60를 맞춘 모델이 아닙니다.
휴대폰·마이크의 전달 특성도 모델링하지 않았습니다.

직접음 모델은 모든 배치에서 정면 편차 0°입니다. 가정 반사 모델의 정면 편차 평균은
중앙 세 배치에서 0°, 구석 1/2/4 m에서 각각 약 **0.29° / 0.83° / 1.96°**입니다.
특히 구석 가림 없는 2 m의 실측 47.4° 편차는 이 단순 모델이 재현하지 못했습니다.

**아크릴판의 산란·회절은 모델링하지 않았습니다.** 판 조건에 연결한 시뮬레이션도
‘같은 배열·스피커 위치에서 판이 없는 이상적 기준’입니다. 장애물을 포함한 재현 모델로
부르지 않으며, 모델과 실측의 차이를 아크릴 하나의 영향이라고 해석하지 않습니다.

[시뮬레이션 지표](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/unobstructed_reference_model_metrics.csv)와
개별 FLOAT WAV·pose·분석 결과는 보관 묶음의 `simulated_unobstructed_references/`에 있습니다.

## 재현과 저장 구조

```sh
.venv/bin/bearing recorded-dataset \
  --dataset data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1 \
  --output outputs/dataset_verification/check-002

.venv/bin/bearing analyze-recorded-dataset \
  --dataset data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1 --include-simulations \
  --output outputs/realworld_srp_phat/2026-10-27_kaist-e3-cs-2nd-room0_capture-2026-10-20_run-03

.venv/bin/bearing plot-recorded-dataset \
  --dataset data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1 \
  --analysis-run outputs/realworld_srp_phat/2026-10-27_kaist-e3-cs-2nd-room0_capture-2026-10-20_run-03 \
  --output outputs/realworld_srp_phat_figures/2026-10-27_kaist-e3-cs-2nd-room0_saved-evidence-redraw
```

각 run은 덮어쓰지 않고 새 ID를 사용합니다.
로컬 실행은 `conditions/<condition-id>/<band>/`에 CSV·SRP 지도·요약을 저장합니다.
GitHub 보관본은 `recorded_conditions/<condition-id>/300-4000Hz/`처럼 대역과 내용이
드러나는 이름으로 정리했으며 원래 경로는 `publication_manifest.json`에 있습니다.
별도의 정규화 청취본과 3D 메타데이터도 포함합니다. 그림만 수정할 때는 저장 수치에서
`plot-recorded-dataset`으로 다시 그리며 추정을 재계산하지 않습니다.

원본 125파일의 SHA-256과 이동 후 무결성을 확인했습니다.
기존 중앙 1 m와 새 결과의 SRP 지도 차이 최대 절대값은 **0**입니다.
기존 hardware 폴더 13개는 `outputs/archive/20261020-hardware/`에 모았으며,
과거 244파일의 해시와 데이터셋 참조 30곳을 유지했습니다.

후속 실험에서는 특히 ‘구석 2 m·가림 없음’의 독립 반복과 위치·각도 측정을 우선할 수 있습니다.
현재 RT60 측정, 요인별 인과 분리, 독립 평가용 반복, 이동 음원·지연 평가는 미수행입니다.

## 검증과 변경 추적

테스트 39개, Ruff 검사, 문서 링크 검사, wheel 빌드가 통과했습니다.
그림 5종을 검토하고 주파수 그림의 축 글자 겹침을 수정했습니다. 수치 추정은 재계산하지 않았습니다.
검증 기록은 [보관된 검증 JSON](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/validation/numeric_and_browser_checks_2026-10-24.json)에 있습니다.
주요 수치의 Git 보관본은 [reference_results](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/README.md)에
두었습니다. 10/27부터 원본 오디오·모델 WAV·NPZ는 Git LFS로 보관합니다.
받기와 검증 절차는 [관리 규칙](../naming_and_storage.md)을 참고하세요.
