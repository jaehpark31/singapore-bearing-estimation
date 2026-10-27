# 작업 공간 안내

현재 실물 실험은 **kaist-e3-cs-2nd-room0 · 2026-10-20 수집 · 2026-10-24 분석**입니다.
작업 브랜치는 `task/uma16-realworld-preflight`입니다.

| 찾을 내용 | 위치 |
|---|---|
| 녹음 원본·조건·배치·체크섬 | [장소별 데이터셋](../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/README.md) |
| 그림·3D 재생·프레임 CSV·SRP 지도·모델 WAV | [보관된 분석 결과](../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/README.md) |
| 결과 해석과 한계 | [10/24 분석 보고서](guides/hardware_analysis_2026-10-24.md) |
| 수집 당시 기록 | [10/20 실험 기록](guides/hardware_session_2026-10-20.md) |
| 이름·버전·Git LFS·검증 절차 | [관리 규칙](naming_and_storage.md) |
| 패키지 책임 구분 | [아키텍처](architecture.md) |

```text
data/
  fixtures/                       # 기존 LibriSpeech 재현 fixture
  recorded/
    catalog.json                  # 데이터셋·장소·수집일·결과의 연결
    kaist-e3-cs-2nd-room0/
      2026-10-20_uma16-iphone16/v1/ # 수집 원본과 버전별 메타데이터
reference_results/
  realworld/kaist-e3-cs-2nd-room0/
    2026-10-20/
      2026-10-24_srp-phat-analysis/ # GitHub에서 받을 수 있는 분석·시각화 묶음
configs/
  datasets/                       # 날짜·장소·장치별 취득 편입 사양
  workspace_layout.json           # 현재 경로와 과거 경로의 이동·출판 대응
src/bearing_estimation/
  acoustics/, estimators/          # 음향 모델·수치 커널
  io/, evaluation/                # 입출력·무결성·평가
  experiments/, visualization/    # 실행·시각화
outputs/                          # 실행 중 생성하는 로컬 작업 공간, Git 제외
  realworld_srp_phat/<dated-run>/
  realworld_srp_phat_figures/<dated-run>/
  archive/<date>_<site>_<work>/
  workspace_maintenance/<date>_<work>/
```

`data/recorded/`는 원본 데이터, `outputs/`는 새 실행, `reference_results/`는 선택하여 고정한
보관 결과입니다. 수집일과 분석일을 구분하고 장소·작업명을 경로에 넣습니다.
기존 `uma16_room_20261020` ID는 원본과 분석의 연결을 위해 유지하고 `location.json`에 장소를 붙였습니다.

과거 경로는 로컬 호환 링크로 남겼으며 IDE에서는 이 링크와 캐시를 숨겼습니다.
처음 저장소를 받은 사람은 위의 정식 경로를 사용합니다. 재현 fixture·기존 Oct 15 결과는
기존 분류를 유지하며, 이후 실물 작업과 분리해 탐색할 수 있습니다.

원본 오디오와 큰 수치 파일은 Git LFS, 설명·체크섬·CSV·그림·HTML은 일반 Git입니다.
가벼운 CI checkout은 LFS 포인터의 SHA-256과 크기를 검증하고, 실제 분석 전에는 오디오를 내려받습니다.
GitHub 보관은 별도 저장장치 백업과 구별합니다.
