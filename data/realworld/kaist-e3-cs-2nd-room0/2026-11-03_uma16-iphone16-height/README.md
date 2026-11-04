# kaist-e3-cs-2nd-room0 · 2026-11-03 음원 높이 실측

UMA16v2와 iPhone 16으로 수평 위치를 유지하며 음원 높이를 바꾼 첫 실측입니다.
데이터 ID **`uma16_height_20261103` v1.0.0**. 재생 녹음 9 take만 수집했으며
수평거리 1/2 m와 별도 배경 녹음은 수집하지 않았습니다.

## 입력과 취득 사양

| 항목 | 기록 |
|---|---|
| 장소 | `kaist-e3-cs-2nd-room0`, 가로 3.35 × 깊이 7.00 × 높이 2.50 m |
| 배열 | 같은 UMA16v2, 수평·마이크 면 위, USB 연결부 반대가 정면 |
| 배열 위치 | 명목 방 중앙 (1.675, 3.50, 0.45) m, 정면 +깊이/yaw 90° |
| 확인한 배열 높이 | 바닥에서 마이크 면까지 0.45 m, 사용자 확인 |
| 수평 음원 위치 | 명목 거리 0.5 m, 로컬 +30°; 로컬 x=+0.4330, y=+0.25 m |
| 방 좌표 상대 위치 | 배열 중심에서 Δx=−0.25, Δy=+0.4330 m |
| 음원 높이 | 상대 높이 0/0.5/1 m; 스피커 구멍 목표 높이 0.45/0.95/1.45 m |
| 반복 | 각 높이 3 take, 각 take마다 별도 재배치하도록 안내 |
| 원본 | take당 15초, 48 kHz, 16채널, PCM 24-bit, 원래 USB 채널 순서 |
| 재생 | 같은 iPhone 16에서 canonical WAV 한 번, 약 70% 음량 유지하도록 안내 |
| 정답·불확도 | 실제 take별 xy/z·음량·폰 자세·불확도는 독립 계측하지 않음; 명목 편차 평가 |

실제 측정표의 미보고 값은 비워 두었습니다. 목표 좌표를 정밀 측정 정답으로
바꾸지 않습니다. 스피커 구멍의 수평 위치와 폰 기울기·음량을 유지하며 높이만
바꾸도록 안내했습니다. 세 번째 취득(`near30_h1000_take01`)은 재생이 늦었지만
음성 내용 전체가 6.21–13.85초에 들어왔으며 원본을 유지했습니다.

취득 순서는 0 → 0.5 → 1 → 1 → 0 → 0.5 → 0.5 → 1 → 0 m입니다.
조건 ID·순서·입력 경로는 [conditions.csv](conditions.csv)에 있습니다.

## 음원과 채널 기하

원본 음원은 2026-10-20 취득에서 사용한 canonical WAV와 동일합니다.
[이전 데이터의 출처·처리 기록](../2026-10-20_uma16-iphone16/README.md)을 계승하고,
재현이 이 폴더의 입력만으로 가능하도록 PCM과 확인된 채널 기하를 그대로 복사했습니다.

- `raw/stimuli/custom/playback_48k_mono_pad2s.wav`: 48 kHz mono, 총 11.637333초,
  음성 내용 2–9.637333초. 정규화·리샘플링·잘라내기 없음.
- 음원 SHA-256: `87d2f8cfed1824a231fb0dbc33ae75fd8b6e705713409eaf7f1321769f77cc70`.
- `calibration/geometry.json`: 기존 확인된 USB n = 물리 MIC n 기하를 변경 없이 복사.
- 기하 SHA-256: `76c8954536b27d32c85a76c7706567da4b312a6885a8cbe66869a040f89703a4`.
- 제3자 원음에 공개 재배포 라이선스를 부여하지 않습니다. 기존 출처·권한 상태를 유지합니다.

## 파일과 보존

- `raw/recordings/<take-id>/`: 원본 `recording.wav`, 취득 당시 `report.json`,
  정규화 청취본, 채널 파형. 모든 파일을 바이트 그대로 보존합니다.
- `collection/`: 취득 당시 계획·측정표·순서표·명령·안내문을 그대로 보관합니다.
  이 안의 `outputs/` 및 호스트 경로는 **과거 취득 이력**입니다. 재현에 사용하지 않습니다.
- [dataset.json](dataset.json): 43개 등록 파일의 데이터셋 상대 경로·크기·SHA-256,
  take별 조건, 음원과 기하 출처, 분석 기본 설정.
- [checksums.sha256](checksums.sha256): 등록 원본·취득 기록·음원·기하의 체크섬.

새 checkout에서는 `git lfs pull`로 WAV를 받습니다. 저장소 루트에서 다음을 실행합니다.

```sh
.venv/bin/python scripts/check_integrity.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python scripts/reproduce_height.py \
  --output outputs/reproduction/height-001
```

등록 원본은 수정하지 않습니다. 새 수집은 새 take/데이터셋으로 구분합니다.
분석 수치·최종 그림·HTML·결론은
[높이 민감도 결과](../../../../results/realworld/kaist-e3-cs-2nd-room0/2026-11-03_srp-phat_source-height-sensitivity/README.md)에 있습니다.
