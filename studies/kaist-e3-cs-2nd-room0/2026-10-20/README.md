# kaist-e3-cs-2nd-room0 · 2026-10-20 UMA16 실험

이 폴더가 이 실험의 인계 단위입니다. **배치·원본·최종 분석·시각화**가 모두 여기에 있습니다.
수집일은 2026-10-20, 분석일은 2026-10-24입니다. 원본 데이터 ID는 `uma16_room_20261020`입니다.

## 바로 보기

- [8조건 3D 방위각 재생](analysis/2026-10-24_srp-phat/azimuth_playback.html): HTML을 브라우저로 엽니다.
- [방위각 그림](analysis/2026-10-24_srp-phat/figures/azimuth_tracks_all_conditions.png), [SRP 지도](analysis/2026-10-24_srp-phat/figures/srp_phat_azimuth_score_maps.png), [주파수 대역 비교](analysis/2026-10-24_srp-phat/figures/frequency_band_azimuth_deviation_and_spread.png).
- [정렬 검토](analysis/2026-10-24_srp-phat/figures/recording_to_source_envelope_alignment.png), [PSD·채널 시간차](analysis/2026-10-24_srp-phat/figures/recorded_spectra_and_gcc_phat_relative_delays.png).
- [전체 지표 CSV](analysis/2026-10-24_srp-phat/pra_srp_phat_condition_and_frequency_metrics.csv), [취득 검사](analysis/2026-10-24_srp-phat/recording_quality_and_source_alignment.csv).

## 배치와 수집 자료

- 방: x 가로 3.35 × y 깊이 7.00 × z 높이 2.50 m. 마이크 면·스피커 구멍 높이 0.45 m.
- UMA16v2는 수평·마이크 면 위, USB 연결부 반대가 정면입니다. iPhone 16 스피커는 배열을 향합니다.
- 중앙 배열: (1.675, 3.50, 0.45) m, 정면 +깊이(yaw 90°).
- 구석 배열: 약 (3.05, 0.30, 0.45) m, 중앙 배치에서 왼쪽 45° 회전(yaw 약 135°).
  스피커는 새 정면에 놓았습니다. 구석의 방 좌표는 보고된 거리·각도에서 유도한 명목 좌표입니다.
- 장애물: 폭 1.80 × 높이 1.00 m의 아크릴판을 바닥에 세워 직선을 수직으로 가립니다. 두께는 미측정입니다.
- 동일 11.637초 WAV를 한 번 재생했습니다(원본 내용 약 7.637초 + 앞뒤 각 2초 무음). 음량은 약 70%로 보고됐습니다.
- 본 실험: 조건별 15초, 16채널, 48 kHz, PCM 24-bit, 원래 USB 순서. 조건별 1회이며 총 120초입니다.

| 조건 ID | 원래 이름 | 거리 | 배열–판 / 판–음원 |
|---|---|---:|---|
| `center_open_d1m_take01` | 1-a | 1 m | 가림 없음 |
| `center_open_d2m_take01` | 1-b | 2 m | 가림 없음 |
| `center_panel_d2m_panel1m_take01` | 2-b | 2 m | 1 / 1 m |
| `center_panel_d3m_panel1m_take01` | 2-a | 3 m | 1 / 2 m |
| `corner_open_d1m_take01` | 3-a | 1 m | 가림 없음 |
| `corner_open_d2m_take01` | 3-b | 2 m | 가림 없음 |
| `corner_panel_d2m_panel1m_take01` | 3-c | 2 m | 1 / 1 m |
| `corner_panel_d4m_panel3m_take01` | 3-d | 4 m | 3 / 1 m |

추가로 중앙 1 m 별도 배경 15초 1개, 채널 식별 probe 16개, 초기 장치/handheld 시험 3개가 있습니다.
이후 7조건의 별도 배경은 수집하지 않았습니다. 초기 handheld 두 녹음은 정량 교정·정확도 평가에서 제외합니다.
채널 식별 결과는 USB n = 물리 MIC n입니다. 같은 장치·펌웨어·원본 취득 경로의 단순 재연결마다 재검사하지 않습니다.
MIC16 probe는 남은 발화 일부 구간으로 식별했고 전체 발화 평가에는 사용하지 않았습니다. 감도·위상 교정은 아닙니다.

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
배열·음원 배치 6개 × 직접음/가정 반사 2개 = [무장애물 기준 12개](analysis/2026-10-24_srp-phat/unobstructed_reference_model_metrics.csv)도 보관합니다.
가정 반사는 균일 에너지 흡음률 0.4·8차입니다. 아크릴 산란·회절, 측정 RT60, 폰/마이크 응답, 배경소음은 모델링하지 않았습니다.
이 단순 모델은 구석 2 m 실측의 큰 흔들림을 재현하지 못했습니다. 장애물 포함 재현 모델로 해석하지 않습니다.

## 재현

저장소 루트에서 실행합니다. 원본을 아직 받지 않았다면 먼저 `git lfs pull`을 합니다.

```sh
.venv/bin/python scripts/check_studies.py
.venv/bin/bearing plot-recorded-dataset \
  --dataset studies/kaist-e3-cs-2nd-room0/2026-10-20/dataset \
  --analysis-run studies/kaist-e3-cs-2nd-room0/2026-10-20/analysis/2026-10-24_srp-phat \
  --output outputs/review/2026-10-27_kaist-room0

.venv/bin/bearing analyze-recorded-dataset \
  --dataset studies/kaist-e3-cs-2nd-room0/2026-10-20/dataset --include-simulations \
  --output outputs/analysis/2026-10-27_kaist-room0_run01
```

첫 명령은 해시 검증, 두 번째는 저장 결과에서 그림만 다시 생성, 세 번째는 수치 분석 재실행입니다.
기존 폴더를 덮어쓰지 않습니다. 검토한 새 run은 같은 형식 그대로 `analysis/<새 분석일>_srp-phat/`에 옮깁니다.
입력 pose·채널을 추정 결과에 맞춰 보정하지 않습니다. RT60 측정·독립 반복·이동 음원·지연 평가는 아직 하지 않았습니다.

## 파일 기준

- `dataset/dataset.json`: 실제 입력의 상대 경로·조건·원본 SHA-256. 등록된 125파일은 그대로 보존했습니다.
- `dataset/calibration/`: 확인한 기하와 채널 식별 근거. `raw/`에는 original WAV, 당시 capture report, 청취본·자동 파형이 있습니다.
- `analysis/2026-10-24_srp-phat/analysis_manifest.json`: 현재 결과 파일의 체크섬.
- `recorded_conditions/`: 프레임 CSV, 대역별 SRP 지도, 정렬·PSD·시간차, 3D 메타데이터.
- `simulated_unobstructed_references/`: 기준 모델 WAV와 결과. 원본 실측과 구별합니다.
- `run.json`: 계산 당시 코드·라이브러리 identity. 기록에 남은 과거 취득 경로는 현재 파일을 찾는 경로가 아닙니다.

취득 원음 출처·전처리는 `dataset/raw/stimuli/custom/stimulus.json`을 기준으로 합니다.
사용자가 준 YouTube 음원의 전 구간을 사용했고 재배포 권한은 확인하지 않았습니다. 공개 데이터 라이선스를 부여하지 않았습니다.
새 취득 절차와 파일 규칙은 [실측 작업](../../../docs/hardware.md), 전체 코드 진입점은 [프로젝트 README](../../../README.md)를 봅니다.
