# kaist-e3-cs-2nd-room0 · 2026-10-20 실측 데이터

UMA16v2로 iPhone 16의 단일 음성 재생을 녹음한 데이터셋입니다.
장소는 `kaist-e3-cs-2nd-room0`, 수집일은 **2026-10-20(KST)**입니다.
데이터 ID `uma16_room_20261020`, 버전 `1.0.0`을 유지합니다.

## 출처와 파일 사양

| 항목 | 내용 |
|---|---|
| 출처 | 해당 방에서 직접 수집한 실물 마이크 원본; 시뮬레이션 아님 |
| 녹음 | UMA16v2 · 16채널 · 48 kHz · PCM 24-bit WAV · 원래 USB 채널 순서 |
| 주 실험 | 8조건 × 15초 × 1 take = 120초; 조건 ID·배치는 아래와 `conditions.csv` |
| 재생 장치 | iPhone 16, 배열을 향한 스피커 구멍, 보고 음량 약 70%; take별 음압 미측정 |
| 재생 입력 | [동일 canonical WAV](raw/stimuli/custom/playback_48k_mono_pad2s.wav), 48 kHz mono PCM 24-bit, 11.637초 |
| 음원 출처·처리 | 사용자 제공 YouTube 영상 전 구간 약 7.637초 + 앞뒤 각 2초 무음; [처리 기록](raw/stimuli/custom/stimulus.json) |
| 입력 식별 | canonical WAV SHA-256 `87d2f8cfed1824a231fb0dbc33ae75fd8b6e705713409eaf7f1321769f77cc70` |
| 권한 | 제3자 음원의 재배포 권한 미확인; 이 데이터에 공개 라이선스를 부여하지 않음 |
| 평가 범위 | 한 방·한 음원·조건별 1 take의 탐색 수집; 독립 train/test 분할 없음 |

## 배치와 수집 조건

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

## 파일과 검증

- [dataset.json](dataset.json): 조건, 배치, 입력 상대 경로, 등록된 원본 125파일의 크기·SHA-256.
- [conditions.csv](conditions.csv): 사람이 훑어볼 조건표. [location.json](location.json): 장소명과 기존 데이터 ID의 연결.
- [calibration/geometry.json](calibration/geometry.json): 물리 좌표·확인한 채널 대응. `calibration/channel_mapping_review/`는 probe 검토 근거입니다.
- `raw/recordings/`: 주 실험 8조건. `raw/background/`: 별도 배경 1개. `raw/channel_probes/`: 물리 MIC별 식별 녹음.
- `raw/onboarding/`: 초기 장치·handheld 시험. `raw/stimuli/`: 실제 재생 입력과 출처·처리 기록.
- 각 원본 폴더의 `report.json`, 청취본·자동 파형은 취득 당시 기록입니다. 수치 입력은 원본 `recording.wav`입니다.
- `dataset.json`의 `original_path`와 취득 report 안의 경로는 **당시 취득 경로**입니다. 현재 파일은 이 데이터 루트에 대한 `path`/`wav` 상대 경로로 찾습니다.

저장소 루트에서 `python scripts/check_integrity.py`로 원본과 연결된 결과를 확인합니다.
`checksums.sha256`은 이 폴더 안에서 `shasum -a 256 -c checksums.sha256`로 검증할 수 있습니다.
오디오가 LFS 포인터 상태라면 먼저 저장소 루트에서 `git lfs pull`을 실행합니다.
등록된 원본은 수정하지 않습니다. 반복 수집은 새 take, 원본·조건 교정은 새 데이터 버전으로 기록합니다.

분석 수치·해석·그림·재현 명령은 [2026-10-24 거리·장애물 분석](../../../../results/realworld/kaist-e3-cs-2nd-room0/2026-10-24_srp-phat_distance-obstacle-comparison/README.md)에 있습니다.
새 취득 절차는 [실측 작업](../../../../docs/hardware.md)을 봅니다.
