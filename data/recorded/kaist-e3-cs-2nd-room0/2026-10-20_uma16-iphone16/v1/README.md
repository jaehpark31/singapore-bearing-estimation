# kaist-e3-cs-2nd-room0 · 2026-10-20 · UMA16 / iPhone 16 · v1.0.0

장소 ID는 **`kaist-e3-cs-2nd-room0`**입니다. 이 이름은 10/27 사용자가 지정했습니다.
기존 데이터 ID `uma16_room_20261020`과 `dataset.json` 바이트·원본 해시는 유지합니다.
장소 주석은 `location.json`, 현재 경로와 결과 연결은 상위 `catalog.json`을 기준으로 합니다.

본 실험 8조건 × 1회, 별도 배경 1개, 채널 probe 16개, 초기 장치/handheld 시험 3개입니다.
본 실험은 15초·16채널·48 kHz·PCM 24-bit이며 원래 USB 순서를 유지합니다.

```text
v1/
  dataset.json                     # 등록된 원본 125파일·조건·배치·SHA-256
  location.json                    # 장소 ID와 기존 데이터 ID 연결
  conditions.csv                   # 8조건 요약
  checksums.sha256                  # 원본 체크섬
  calibration/geometry.json         # 확인한 USB n = 물리 MIC n
  calibration/channel_mapping_review/ # 검토 근거와 그림
  provenance/                      # 원래 취득·이동·채널 확인 기록
  raw/                            # 오디오는 Git LFS, 보조 JSON/PNG는 일반 Git
    recordings/<condition-id>/
    background/center_take01/
    channel_probes/mic01 … mic16/
    onboarding/
    stimuli/custom/
    stimuli/librispeech/
```

조건 ID는 `<center|corner>_<open|panel>_d<스피커거리>m[_panel<판거리>m]_take<번호>`입니다.
`corner_panel_d4m_panel3m_take01`은 배열–스피커 4 m, 배열–판 3 m입니다.
`recording.wav`는 조건 폴더 안의 원본 다채널이며 `preview_mono_normalized.wav`는 청취용입니다.

구석 좌표와 회전은 대략적인 사용자 보고입니다. 정확한 방위각 정답으로 쓰지 않습니다.
초기 handheld는 정량 평가에서 제외하며 채널 매핑 확인도 감도·위상 교정과 구별합니다.
원래 capture report의 일반적인 `geometry not verified` 문구는 그대로 보관했습니다.
확인 상태는 `calibration/geometry.json`과 검토 근거를 기준으로 합니다.
`provenance/final_collection_plan.json`의 분석 보류 문구는 수집 종료 당시의 기록입니다.

## 받기·검증·재분석

Git LFS를 설치한 다음 저장소 루트에서 실행합니다. 일반적인 ZIP 다운로드에는
LFS 원본이 없을 수 있으므로 clone과 LFS pull을 사용합니다.

```sh
git lfs install
git lfs pull --include="data/recorded/kaist-e3-cs-2nd-room0/**"

.venv/bin/bearing recorded-dataset \
  --dataset data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1 \
  --output outputs/dataset_verification/2026-10-27_kaist-e3-cs-2nd-room0_audio-checksums

.venv/bin/bearing analyze-recorded-dataset \
  --dataset data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1 --include-simulations \
  --output outputs/realworld_srp_phat/2026-10-27_kaist-e3-cs-2nd-room0_capture-2026-10-20_run-03
```

출력은 새 run ID를 사용합니다. 원본·기존 결과를 덮어쓰지 않습니다.
`--conditions <condition-id> ...`로 일부 조건만 분석할 수 있습니다.
LFS 포인터만 있는 상태에서는 분석을 거부하고 `git lfs pull`을 안내합니다.

이 자료는 같은 방·세션·음원을 공유하고 독립 반복이 없습니다. 프레임 무작위 분할을
독립 train/test 평가로 보고하지 않습니다. 별도 배경은 중앙 1 m에서만 수집했습니다.
사용자 제공 YouTube 원본의 재배포 권한은 확인하지 않았으며 공개 라이선스를 부여하지 않았습니다.

[작업 공간 안내](../../../../../docs/workspace.md) ·
[수집 기록](../../../../../docs/guides/hardware_session_2026-10-20.md) ·
[분석 보고서](../../../../../docs/guides/hardware_analysis_2026-10-24.md)
