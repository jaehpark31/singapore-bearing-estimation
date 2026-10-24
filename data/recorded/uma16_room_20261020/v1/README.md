# UMA16 Room 2026-10-20 · v1.0.0

iPhone 16의 동일 음원을 UMA16v2로 녹음한 단일 방·단일 세션 탐색용 데이터셋입니다.
본 실험 8조건 × 1회, 별도 배경 1개, 채널 식별 probe 16개, 초기 장치/handheld 시험 3개를
구분해 보관합니다. 본 실험은 15초·16채널·48 kHz·PCM 24-bit입니다.

```text
v1/
  dataset.json                 # 원본 선택·배치 근거·조건·파일 SHA-256의 기준
  conditions.csv               # 한눈에 보는 조건표
  checksums.sha256             # 파일 무결성 확인
  calibration/geometry.json    # 확인한 USB–MIC 대응과 물리 좌표
  provenance/migration.json    # 이전 경로 → 새 경로 및 무손실 이동 기록
  raw/                        # Git 제외, 원본 바이트 유지
    recordings/<condition-id>/ # 원본 WAV + 당시 report/청취본/자동 파형
    background/center_take01/
    channel_probes/mic01 … mic16/
    onboarding/               # 연결 시험 및 정량 평가 제외 handheld
    stimuli/custom/           # 출처 파일·재생 WAV·전처리 기록
    stimuli/librispeech/      # 초기/채널 식별에 사용한 기준 음원
```

배치의 원점·단위·불확실성은 `dataset.json`을 기준으로 합니다. 구석 방 좌표는 대략적인
벽 간격·회전각 설명에서 유도한 값이므로 정확한 정답 방향을 부여하지 않습니다.
USB 채널 매핑 확인은 감도·위상 교정과 별개입니다. 초기 handheld는 정확도 평가에 쓰지 않습니다.
당시 녹음기의 `report.json`에 있는 일반적인 `geometry not verified` 문구는 수정하지 않았습니다.
확인 상태는 별도의 `calibration/geometry.json`과 `provenance/channel_mapping_review.json`을
기준으로 하며, 원본 capture report를 나중의 검증 상태로 덮어쓰지 않습니다.
`provenance/final_collection_plan.json`은 수집 종료 당시의 기록입니다.
그 안의 분석 보류 문구는 과거 상태이며 현재 분석 상태는 분석 보고서에서 관리합니다.

이름은 `<배열위치>_<open|panel>_d<음원거리>m[_panel<판거리>m]_take<번호>`입니다.
예: `corner_panel_d4m_panel3m_take01`은 배열–스피커 4 m, 배열–판 3 m입니다.
과거 대화의 1-a/2-b/3-d 등은 `legacy_condition_id`에 보존합니다.

저장소 루트에서 검증 및 분석:

```sh
.venv/bin/bearing recorded-dataset \
  --dataset data/recorded/uma16_room_20261020/v1 \
  --output outputs/dataset_verification/check-001

.venv/bin/bearing analyze-recorded-dataset \
  --dataset data/recorded/uma16_room_20261020/v1 --include-simulations \
  --output outputs/dataset_analysis/run-002
```

기존 출력은 덮어쓰지 않습니다. 일부 조건만 분석하려면 `--conditions <condition-id> ...`를
사용합니다. 실제 입력 데이터셋 매니페스트와 원본 파일의 해시는 분석 실행 기록에 연결됩니다.

모든 조건은 같은 방·같은 음원을 공유하고 독립 반복이 없습니다. 프레임을 무작위로 나눠
독립 train/test 성능으로 보고하지 않습니다. 별도 배경은 중앙 1 m에서만 측정했습니다.
사용자 제공 YouTube 원본의 재배포 권한은 확인하지 않았으며 공개 데이터 라이선스를 부여하지 않았습니다.

현재 원본은 이 로컬 디스크에 있습니다. 원격 저장소나 외부 백업으로 전송한 상태는 아닙니다.
이 버전을 백업하려면 `v1/` 전체(숨겨진 파일 포함)를 별도 저장장치에 복사한 뒤 위 검증을 실행합니다.

수집 당시 세부 기록: [2026-10-20 실험 기록](../../../../docs/guides/hardware_session_2026-10-20.md).
정리·분석 진입점: [작업 공간 안내](../../../../docs/workspace.md).
