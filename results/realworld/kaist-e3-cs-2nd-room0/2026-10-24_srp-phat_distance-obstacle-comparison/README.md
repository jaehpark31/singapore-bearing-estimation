# kaist-e3-cs-2nd-room0 · SRP-PHAT 거리·장애물 분석

| 분석 기록 | 내용 |
|---|---|
| 어떤 데이터 | [2026-10-20 UMA16–iPhone 16 실측](../../../../data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/README.md), `uma16_room_20261020` v1.0.0, 8조건 |
| 무슨 작업 | PRA SRP-PHAT 수평 방위각 추정, 시간·주파수 대역별 비교, 취득 품질·음원 정렬 검사 |
| 언제 | 수치 분석 2026-10-24; 폴더·설명 정리 2026-10-27, 재계산 없음 |
| 왜 | 중앙/구석, 거리, 아크릴 가림에 따른 방위각 편차·흔들림을 탐색하고 단순 무장애물 모델과 비교 |

방 치수·좌표·채널 매핑·음원 출처·녹음 사양·8조건 표는 위 **데이터 README**에 있습니다.
이 폴더는 그 데이터를 사용한 한 분석의 결과입니다. 비교용 합성 신호는 `simulated_unobstructed_references/`에 구별하며,
독립적인 시뮬레이션 실험은 [results/simulation](../../../simulation/README.md)에 보관합니다.

## 바로 보기

- [8조건 3D 방위각 재생](azimuth_playback.html): HTML을 브라우저로 엽니다.
- [방위각 그림](figures/azimuth_tracks_all_conditions.png), [SRP 지도](figures/srp_phat_azimuth_score_maps.png), [주파수 대역 비교](figures/frequency_band_azimuth_deviation_and_spread.png).
- [정렬 검토](figures/recording_to_source_envelope_alignment.png), [PSD·채널 시간차](figures/recorded_spectra_and_gcc_phat_relative_delays.png).
- [전체 지표 CSV](pra_srp_phat_condition_and_frequency_metrics.csv), [취득 검사](recording_quality_and_source_alignment.csv).

## 분석 결과

PRA SRP-PHAT, Hann 40 ms / hop 20 ms / 수평 격자 2° / 300–4,000 Hz, 음속 343 m/s입니다.
시간 평활화 없이 조건별 380프레임을 저장했고 원본 음원 기준 활성 218프레임에서 요약했습니다.
이 활성 표시는 VAD가 아니며 추정기 입력도 아닙니다. 모든 대역에서 동일한 정렬·활성 프레임을 썼습니다.

중앙 수치는 사용자 보고 정면 기준 오차입니다. **구석 수치는 명목 정면 편차이며 정확한 각도 MAE가 아닙니다.**
구석의 정확도·실패율 필드는 null로 유지합니다. 겹치는 프레임은 독립 반복이 아닙니다.

| 조건 | 평균 정면 편차 | 편차 p95 | 원형 표준편차 |
|---|---:|---:|---:|
| Center 1 m, open | 2.30° | 4.0° | 0.84° |
| Center 2 m, open | 1.05° | 2.0° | 1.45° |
| Center 2 m + panel | 50.40° | 66.3° | 30.56° |
| Center 3 m + panel | 44.33° | 64.0° | 47.35° |
| Corner 1 m, open | 1.33° | 2.0° | 1.16° |
| Corner 2 m, open | 47.40° | 104.3° | 69.07° |
| Corner 2 m + panel | 79.58° | 156.3° | 83.70° |
| Corner 4 m + panel | 79.76° | 106.0° | 46.75° |

가림 없는 중앙 1/2 m와 구석 1 m는 정면 근처에 모였습니다. 중앙 장애물은 주로 측면 방향에 몰리거나
양쪽 방향으로 전환합니다. 구석 2 m는 가림이 없어도 약 ±100°로 튀고, 장애물 조건은 정면 편차가 더 큽니다.
구석 2 m와 4 m 장애물 조건은 판 위치도 달라 거리 하나의 효과로 분리할 수 없습니다.

### 대역별 평균 정면 편차

| 조건 | 300–4,000 Hz | 300–1,000 Hz | 1,000–2,000 Hz | 2,000–4,000 Hz |
|---|---:|---:|---:|---:|
| Center 1 m, open | 2.3° | 20.9° | 3.2° | 2.2° |
| Center 2 m, open | 1.0° | 18.8° | 4.3° | 1.2° |
| Center 2 m + panel | 50.4° | 24.9° | 47.7° | 52.4° |
| Center 3 m + panel | 44.3° | 32.0° | 48.7° | 46.2° |
| Corner 1 m, open | 1.3° | 55.0° | 36.6° | 1.4° |
| Corner 2 m, open | 47.4° | 99.8° | 71.4° | 18.5° |
| Corner 2 m + panel | 79.6° | 86.8° | 71.3° | 97.3° |
| Corner 4 m + panel | 79.8° | 65.9° | 79.9° | 73.1° |

공통으로 가장 좋은 대역은 확인하지 못했습니다. 이 음원·방·한 take에서 관측한 탐색 결과이며,
대역을 선택해 독립 평가 성능이 좋아졌다고 보고하지 않습니다. 주파수·방·폰·마이크 영향을 인과적으로 분리한 결과도 아닙니다.

모든 채널에 신호가 있고 클리핑·PortAudio 오류는 없었습니다. 정렬 상관은 0.787–0.907이며 파형을 검토했습니다.
일부 추정 파일 원점은 음수여서 앞 무음 전체 취득이나 정밀한 재생 지연 교정을 보장하지 않습니다. dBFS는 SPL이 아닙니다.
배열·음원 배치 6개 × 직접음/가정 반사 2개 = [무장애물 기준 12개](unobstructed_reference_model_metrics.csv)도 보관합니다.
가정 반사는 균일 에너지 흡음률 0.4·8차입니다. 아크릴 산란·회절, 측정 RT60, 폰/마이크 응답, 배경소음은 모델링하지 않았습니다.
이 단순 모델은 구석 2 m 실측의 큰 흔들림을 재현하지 못했습니다. 장애물 포함 재현 모델로 해석하지 않습니다.

## 재현

저장소 루트에서 실행합니다. 원본을 아직 받지 않았다면 먼저 `git lfs pull`을 합니다.
`--output`에는 매번 새 run ID를 씁니다.

```sh
.venv/bin/python scripts/check_integrity.py
.venv/bin/bearing plot-recorded-dataset \
  --dataset data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16 \
  --analysis-run results/realworld/kaist-e3-cs-2nd-room0/2026-10-24_srp-phat_distance-obstacle-comparison \
  --output outputs/realworld-review/2026-10-27_kaist-room0_run01

.venv/bin/bearing analyze-recorded-dataset \
  --dataset data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16 --include-simulations \
  --purpose 'Compare distance and acrylic-panel effects across center and corner placements' \
  --output outputs/realworld-analysis/2026-10-27_kaist-room0_distance-obstacle_run01
```

첫 명령은 해시 검증, 두 번째는 저장 결과에서 그림만 다시 생성, 세 번째는 수치 분석 재실행입니다.
검토한 run은 같은 형식 그대로 `results/realworld/<장소>/<분석일>_<작업>_<목적>/`에 보관합니다.
`dataset_root`는 저장소 루트 기준 입력 경로이므로 결과 폴더만 옮겨도 입력 연결은 유지됩니다.
입력 pose·채널을 추정 결과에 맞춰 보정하지 않습니다. RT60 측정·독립 반복·이동 음원·지연 평가는 아직 하지 않았습니다.

## 파일 기준

- [analysis_manifest.json](analysis_manifest.json): 입력 ID·버전·경로·수집일, 분석일·작업·목적, 결과 파일의 크기·체크섬.
- [recorded_dataset_analysis_summary.json](recorded_dataset_analysis_summary.json): 입력 manifest 해시·선택 조건·처리 설정·수치 요약.
- `recorded_conditions/`: 조건·대역별 프레임 CSV, SRP 지도, 정렬·PSD·채널 시간차, 3D 메타데이터.
- `simulated_unobstructed_references/`: 이 비교에만 사용한 기준 모델 WAV와 결과. 실측 원본과 구별합니다.
- `run.json`: 수치 계산 당시 코드·라이브러리 identity. 폴더 정리를 새 수치 계산으로 기록하지 않습니다.

새 취득 절차는 [실측 작업](../../../../docs/hardware.md), 전체 코드 진입점은 [프로젝트 README](../../../../README.md)를 봅니다.
