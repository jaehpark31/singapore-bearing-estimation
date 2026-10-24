# 작업 공간 안내

실물 실험은 **데이터셋 → 분석 실행 → 과거 기록** 순서로 찾아갑니다.

| 찾을 내용 | 위치 |
|---|---|
| 수집 원본·배치·체크섬 | [UMA16 Room 데이터셋 v1](../data/recorded/uma16_room_20261020/v1/README.md) |
| 10/24 분석 결과와 해석 | [분석 보고서](guides/hardware_analysis_2026-10-24.md) |
| Git으로 추적하는 분석 수치 | [결과 스냅샷](../reference_results/hardware_room_20261020_v1/README.md) |
| 10/20 수집 당시 기록 | [수집 기록](guides/hardware_session_2026-10-20.md) |
| 새 녹음 명령·조건별 절차 | [수집 안내](guides/hardware_collection.md) |
| 이전 분석·검토·수정 기록 | `outputs/archive/20261020-hardware/` |
| 패키지 구조·책임 구분 | [아키텍처](architecture.md) |

```text
data/
  fixtures/                      # 기존 LibriSpeech 재현 fixture
  recorded/uma16_room_20261020/v1/ # 자체 수집 데이터셋, raw는 Git 제외
configs/datasets/                # 원본을 데이터셋으로 편입한 명시적 사양
src/bearing_estimation/
  io/                            # 입출력·검증·데이터셋 무결성
  evaluation/                    # 정렬·수치 분석·요약
  experiments/                   # CLI 작업 흐름
  visualization/                 # 저장 결과의 그림·3D 재생
outputs/
  dataset_analysis/<run-id>/      # 현재 결과: summary, 지표, 그림, replay.html
  dataset_figures/<run-id>/       # 저장 수치에서 다시 그린 검토용 그림
  dataset_import/<run-id>/        # 편입·체크섬 검증 실행 기록
  dataset_verification/<run-id>/  # 이후 무결성 확인 기록
  archive/20261020-hardware/      # 이전 hardware_* 실행 기록
```

원본은 `raw/recordings/<condition-id>/recording.wav`이며 정규화 청취본과 구별합니다.
조건 ID에는 배열 위치·음원 거리·장애물 거리·take 번호를 넣었습니다.
기존 `outputs/hardware_*`는 과거 문서·해시·실행 기록을 깨지 않게 남긴 호환 링크입니다.
IDE 탐색기에서는 이 링크와 빌드/캐시를 숨겨 실제 데이터셋과 현재 결과가 먼저 보이게 했습니다.

분석마다 새 run ID를 쓰고 데이터셋 버전·매니페스트 해시·원본 해시·코드 상태를 기록합니다.
조건을 추가 수집할 때는 새 take ID, 데이터 정정·릴리스 변경은 새 버전으로 관리합니다.
실험 설명은 `dataset.json`을 기준으로 하고, 과거 수집 계획의 취소 조건을 현재 조건과 섞지 않습니다.

원본의 Git 제외는 백업을 의미하지 않습니다. 현재 보관은 로컬 디스크이며,
외부 백업을 만들 때는 버전 폴더 전체를 복사한 뒤 체크섬을 확인합니다.
