# kaist-e3-cs-2nd-room0 · 300–2,000 Hz SRP-PHAT map 비교

| 분석 기록 | 내용 |
|---|---|
| 어떤 데이터 | [2026-10-20 UMA16–iPhone 16 실측](../../../../data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/README.md), `uma16_room_20261020` v1.0.0, 기존 8조건 |
| 무슨 작업 | SRP-PHAT 계산 대역을 300–2,000 Hz로 제한해 방향별 score map을 다시 계산 |
| 언제 | 2026-10-27 |
| 왜 | 2 kHz 초과 성분을 제외했을 때 map의 정면 능선·경쟁 peak·방위각 추정이 어떻게 달라지는지 확인 |
| 비교 기준 | [2026-10-24의 300–4,000 Hz 분석](../2026-10-24_srp-phat_distance-obstacle-comparison/README.md); 입력 manifest와 비교 summary의 SHA-256을 새 summary에 기록 |

## 결과 보기

- [300–2,000 Hz score map: 8조건](figures/srp_phat_azimuth_score_maps.png)
- [두 대역 좌우 비교: 왼쪽 300–4,000 Hz / 오른쪽 300–2,000 Hz](figures/srp_phat_frequency_band_comparison.png)
- [추정 방위각의 시간 변화](figures/azimuth_tracks_all_conditions.png) · [3D 재생](azimuth_playback.html)
- [프레임 요약 CSV](pra_srp_phat_condition_and_frequency_metrics.csv) · [분석 설정·입력 기록](recorded_dataset_analysis_summary.json)

## 처리·표시 규칙

원본 WAV·16채널 기하·PRA SRP-PHAT 구현·Hann 40 ms·hop 20 ms·수평 2° 격자·음속 343 m/s를 유지했습니다.
시간 평활화와 별도 에너지 gate를 적용하지 않았습니다. 시뮬레이션·추가 녹음은 수행하지 않았습니다.
300–2,000 Hz의 FFT bin만 SRP-PHAT 합산에 사용했습니다. 48 kHz / 1,920 samples 기준 25 Hz 간격의 **69개 bin**이며 양 끝을 포함합니다.
원본 WAV를 별도 필터 파일로 변환하지 않았습니다. 정렬·활성 표시는 원래 300–4,000 Hz 기준입니다.
음원 기준 활성 표시는 평가·표시용이며 VAD나 추정기 입력이 아닙니다.
모든 조건에서 기존 결과와 프레임 시각·각도 격자·활성 마스크가 정확히 같고, 조건마다 380프레임 중 218활성 프레임입니다.

그림의 각 프레임은 `(score − min) / (max − min)`으로 0–1 정규화했습니다.
색은 **프레임 안에서 상대적으로 높은 후보 방향**을 뜻하며 확률·신뢰도·절대 음압이 아닙니다.
하얀 구간은 공통 음성 활성 마스크에서 제외한 프레임입니다. 계산된 원래 점수는 NPZ에 남아 있습니다.

## 관측 결과

평균 편차와 원형 표준편차는 같은 218활성 프레임에서 계산했습니다.
중앙은 사용자 보고 정면 기준이며, **구석은 명목 정면 편차로 정확한 각도 MAE가 아닙니다.** 구석의 정확도 필드는 null입니다.

| 조건 | 평균 편차 300–4k | 평균 편차 300–2k | 원형 표준편차 300–4k | 원형 표준편차 300–2k |
|---|---:|---:|---:|---:|
| Center 1 m, open | 2.30° | 3.26° | 0.84° | 3.02° |
| Center 2 m, open | 1.05° | 4.13° | 1.45° | 6.95° |
| Center 2 m + panel | 50.40° | 38.33° | 30.56° | 44.03° |
| Center 3 m + panel | 44.33° | 42.83° | 47.35° | 47.85° |
| Corner 1 m, open | 1.33° | 24.89° | 1.16° | 45.12° |
| Corner 2 m, open | 47.40° | 81.30° | 69.07° | 129.63° |
| Corner 2 m + panel | 79.58° | 74.50° | 83.70° | 84.01° |
| Corner 4 m + panel | 79.76° | 73.60° | 46.75° | 63.37° |

- 중앙의 가림 없는 1/2 m에서 정면 능선이 더 넓게 보이고 평균 편차·프레임 간 흔들림이 늘었습니다.
- 구석의 가림 없는 1/2 m에서 큰 각도의 경쟁 peak와 방향 전환이 더 자주 관측됩니다.
- 중앙 2 m + 판의 평균 편차는 줄었지만 원형 표준편차는 커졌습니다. 평균 편차 감소를 추정 안정성 개선으로 해석하지 않습니다.
- 장애물 조건의 일부 평균 편차는 줄었지만 모든 조건에서 좋아진 결과는 아닙니다. 한 방·한 음원·조건별 1 take의 탐색 비교이며 원인 분리·독립 성능 검증은 아닙니다.

## 재현

저장소 루트에서 실행하며 `--output`에는 매번 새 run ID를 씁니다.

```sh
.venv/bin/bearing analyze-recorded-dataset \
  --dataset data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16 \
  --band-hz 300 2000 \
  --compare-analysis-run results/realworld/kaist-e3-cs-2nd-room0/2026-10-24_srp-phat_distance-obstacle-comparison \
  --purpose 'Compare 300-2000 Hz with 300-4000 Hz on identical recorded frames' \
  --output outputs/realworld-band-analysis/2026-10-27_kaist-room0_srp-phat_300-2000Hz_run01
```

`recorded_conditions/<조건>/300-2000Hz/`에 프레임 CSV·원래 score NPZ·설정·지표를 저장합니다.
`run.json`은 실제 계산 당시 코드·라이브러리·명령을, `analysis_manifest.json`은 입력 ID·버전·해시와 결과 체크섬을 기록합니다.
`plot-recorded-dataset`으로 이 폴더를 읽으면 추정을 다시 계산하지 않고 비교 그림까지 재생성합니다.
