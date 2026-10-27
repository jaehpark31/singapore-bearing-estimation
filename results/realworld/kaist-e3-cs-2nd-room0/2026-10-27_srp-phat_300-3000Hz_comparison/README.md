# kaist-e3-cs-2nd-room0 · 300–3,000 Hz SRP-PHAT map 비교

| 분석 기록 | 내용 |
|---|---|
| 어떤 데이터 | [2026-10-20 UMA16–iPhone 16 실측](../../../../data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/README.md), `uma16_room_20261020` v1.0.0, 기존 8조건 |
| 무슨 작업 | SRP-PHAT 계산 대역을 300–3,000 Hz로 제한해 방향별 score map을 다시 계산 |
| 언제 | 2026-10-27 |
| 왜 | 3 kHz 초과 성분을 제외했을 때 map의 정면 능선·경쟁 peak·방위각 추정이 어떻게 달라지는지 확인 |
| 비교 기준 | [2026-10-24의 300–4,000 Hz 분석](../2026-10-24_srp-phat_distance-obstacle-comparison/README.md); 입력 manifest와 비교 summary의 SHA-256을 새 summary에 기록 |

## 결과 보기

- [300–3,000 Hz score map: 8조건](figures/srp_phat_azimuth_score_maps.png)
- [두 대역 좌우 비교: 왼쪽 300–4,000 Hz / 오른쪽 300–3,000 Hz](figures/srp_phat_frequency_band_comparison.png)
- [추정 방위각의 시간 변화](figures/azimuth_tracks_all_conditions.png) · [3D 재생](azimuth_playback.html)
- [프레임 요약 CSV](pra_srp_phat_condition_and_frequency_metrics.csv) · [분석 설정·입력 기록](recorded_dataset_analysis_summary.json)
- [앞서 수행한 300–2,000 Hz 분석](../2026-10-27_srp-phat_300-2000Hz_comparison/README.md)

## 처리·표시 규칙

원본 WAV·16채널 기하·PRA SRP-PHAT 구현·Hann 40 ms·hop 20 ms·수평 2° 격자·음속 343 m/s를 유지했습니다.
시간 평활화와 별도 에너지 gate를 적용하지 않았습니다. 시뮬레이션·추가 녹음·코드 변경은 수행하지 않았습니다.
300–3,000 Hz의 FFT bin만 SRP-PHAT 합산에 사용했습니다. 48 kHz / 1,920 samples 기준 25 Hz 간격의 **109개 bin**이며 양 끝을 포함합니다.
원본 WAV를 별도 필터 파일로 변환하지 않았습니다. 정렬·활성 표시는 원래 300–4,000 Hz 기준입니다.
음원 기준 활성 표시는 평가·표시용이며 VAD나 추정기 입력이 아닙니다.
300–2,000 / 300–3,000 / 300–4,000 Hz 세 결과 모두 프레임 시각·각도 격자·활성 마스크가 정확히 같습니다.
조건마다 380프레임 중 218활성 프레임을 사용합니다.

그림의 각 프레임은 `(score − min) / (max − min)`으로 0–1 정규화했습니다.
색은 **프레임 안에서 상대적으로 높은 후보 방향**을 뜻하며 확률·신뢰도·절대 음압이 아닙니다.
하얀 구간은 공통 음성 활성 마스크에서 제외한 프레임입니다. 계산된 원래 점수는 NPZ에 남아 있습니다.

## 관측 결과

평균 편차와 원형 표준편차는 같은 218활성 프레임에서 계산했습니다.
중앙은 사용자 보고 정면 기준이며, **구석은 명목 정면 편차로 정확한 각도 MAE가 아닙니다.** 구석의 정확도 필드는 null입니다.

| 조건 | 평균 편차 300–4k | 평균 편차 300–3k | 원형 표준편차 300–4k | 원형 표준편차 300–3k |
|---|---:|---:|---:|---:|
| Center 1 m, open | 2.30° | 2.34° | 0.84° | 1.20° |
| Center 2 m, open | 1.05° | 2.29° | 1.45° | 3.09° |
| Center 2 m + panel | 50.40° | 42.38° | 30.56° | 36.48° |
| Center 3 m + panel | 44.33° | 43.69° | 47.35° | 46.34° |
| Corner 1 m, open | 1.33° | 4.26° | 1.16° | 14.68° |
| Corner 2 m, open | 47.40° | 88.55° | 69.07° | 140.40° |
| Corner 2 m + panel | 79.58° | 77.90° | 83.70° | 76.12° |
| Corner 4 m + panel | 79.76° | 76.65° | 46.75° | 48.71° |

- 중앙의 가림 없는 1/2 m는 정면 근처에 모입니다. 평균 편차는 300–2,000 Hz 때의 3.26°/4.13°에서 2.34°/2.29°로 줄었지만, 300–4,000 Hz의 2.30°/1.05°보다 작지는 않습니다.
- 구석의 가림 없는 1 m는 300–2,000 Hz보다 큰 각도로 튀는 프레임이 줄었습니다. 명목 정면 편차는 24.89°에서 4.26°로 줄었지만 300–4,000 Hz의 1.33°보다 큽니다.
- 구석의 가림 없는 2 m는 여전히 큰 측면 방향을 선택합니다. 명목 정면 편차는 300–2,000 Hz의 81.30°보다 큰 88.55°이며, 300–4,000 Hz는 47.40°입니다.
- 장애물 조건도 평균 편차와 흔들림의 변화가 서로 다릅니다. 대역을 바꿨을 때 모든 조건이 함께 좋아지는 결과는 아닙니다.

한 방·한 음원·조건별 1 take의 탐색 비교입니다. 주파수별 영향의 인과 분리나 독립 성능 검증으로 해석하지 않습니다.

## 재현

저장소 루트에서 실행하며 `--output`에는 매번 새 run ID를 씁니다.

```sh
.venv/bin/bearing analyze-recorded-dataset \
  --dataset data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16 \
  --band-hz 300 3000 \
  --compare-analysis-run results/realworld/kaist-e3-cs-2nd-room0/2026-10-24_srp-phat_distance-obstacle-comparison \
  --purpose 'Compare 300-3000 Hz SRP-PHAT maps with the retained 300-4000 Hz maps on identical real-world frames' \
  --output outputs/realworld-band-analysis/2026-10-27_kaist-room0_srp-phat_300-3000Hz_run01
```

`recorded_conditions/<조건>/300-3000Hz/`에 프레임 CSV·원래 score NPZ·설정·지표를 저장합니다.
`run.json`은 실제 계산 당시 코드·라이브러리·명령을, `analysis_manifest.json`은 입력 ID·버전·해시와 결과 체크섬을 기록합니다.
`plot-recorded-dataset`으로 이 폴더를 읽으면 추정을 다시 계산하지 않고 비교 그림까지 재생성합니다.
