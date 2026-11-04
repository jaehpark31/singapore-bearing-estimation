# 높이별 시뮬레이션 ↔ 실측 HTML 비교

높이 0/0.5/1 m의 실측 9 take와 같은 명목 조건의 직접음·가정 반사 모델을
같은 원본 음원 시각에서 나란히 확인합니다. 로컬 브라우저에서 파일 하나로
작동하며 서버·인터넷 연결·외부 업로드가 필요하지 않습니다.

## 입력 준비

실측은 [첫 실측 절차](height_capture.md)로 취득한 2026-11-03의 수평거리
0.5 m·로컬 +30° 조건입니다. [등록 데이터셋](../../data/realworld/kaist-e3-cs-2nd-room0/2026-11-03_uma16-iphone16-height/README.md)의
원본 9 take·음원·기하·측정 기록을 사용합니다. 수평거리 1/2 m 실측은 포함하지 않습니다.

검토한 [최종 결과](../../results/realworld/kaist-e3-cs-2nd-room0/2026-11-03_srp-phat_source-height-sensitivity/README.md)는 `real/`, `simulation/`,
`figures/`, `comparison/`에 있습니다. HTML만 다시 만들 때는 저장된 결과를 사용합니다.

```sh
.venv/bin/bearing compare-height-recordings \
  --real-run results/realworld/kaist-e3-cs-2nd-room0/2026-11-03_srp-phat_source-height-sensitivity/real \
  --simulation-run results/realworld/kaist-e3-cs-2nd-room0/2026-11-03_srp-phat_source-height-sensitivity/simulation \
  --output outputs/height-realworld/comparison-html-001
```

원본부터 수치·그림·HTML을 모두 다시 만들고 보관 수치와 비교하려면 다음을 실행합니다.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python scripts/reproduce_height.py \
  --output outputs/reproduction/height-001
```

이 스크립트는 `analyze-height-recordings`, `height-sensitivity`,
`plot-height-recordings`, `compare-height-recordings`를 설치된 패키지에서 순서대로 실행합니다.
`reproduction_report.json`은 실측 3,420개·시뮬레이션 1,308개 프레임의 수치와
15개 원점수 지도·각도 격자를 보관 결과와 비교합니다. 시간 측정은 비교하지 않습니다.

개별 계산은 다음과 같습니다. 시뮬레이션은 **전체 활성 218프레임**으로 대응하며,
`height_capture_comparison.json`에 명목 기하·단위·직접음/가정 반사·선택 조건이 고정돼 있습니다.
기존 16프레임 진단 결과를 이 비교에 사용할 수 없습니다.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/bearing analyze-height-recordings \
  --dataset data/realworld/kaist-e3-cs-2nd-room0/2026-11-03_uma16-iphone16-height \
  --output outputs/height-realworld/real-001

OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/bearing height-sensitivity \
  --dataset data/realworld/kaist-e3-cs-2nd-room0/2026-11-03_uma16-iphone16-height \
  --config configs/height_capture_comparison.json \
  --output outputs/height-realworld/simulation-001

.venv/bin/bearing plot-height-recordings \
  --run outputs/height-realworld/real-001 \
  --output outputs/height-realworld/figures-001
```

저장소 루트에서 설치된 CLI를 사용하고, 실행할 때마다 새 출력 폴더를 선택합니다.
이 HTML 생성 명령은 저장된 점수 지도만 읽으며 추정기를 다시 실행하지 않습니다.
입력 해시·채널 기하·분석 설정·명목 기하·공통 활성 시각·후보 각도 격자·CSV/map
피크 일치를 검사합니다. 서로 다른 입력이나 희소 시각을 조용히 섞지 않습니다.

## 화면 사용

생성한 `index.html`을 브라우저에서 여세요.

- 상대 높이, 시뮬레이션 모델, 실측 반복을 선택합니다. 양쪽 패널은 같은 시각을 유지합니다.
- 원형 지도는 현재 프레임의 수평 방위각 점수입니다. 명목 +30°는 점선입니다.
  지도에 포인터를 올리면 양쪽의 같은 후보 각도에서 원점수·상대 점수를 확인합니다.
- 시간–각도 지도는 동일한 각도 축과 색 범위를 사용합니다. 클릭·드래그로 시간을 이동합니다.
- 재생은 **무음 애니메이션**입니다. 원본 음원 시각으로 탐색하며 비활성 구간에는
  프레임 추정을 표시하지 않습니다. 활성 프레임 사이의 빈 시간을 보간하지 않습니다.
- 이전/다음 버튼과 좌우 화살표 키는 활성 프레임을 이동합니다. Space는 재생/정지입니다.
- 조건별 요약에서 평균 방향·원형 표준편차·높이 0 m 대비 변화·15° 초과 인접 전환 수를
  봅니다. 전환은 연속 활성 프레임 사이에서만 세며 음원 비활성 간격을 건너지 않습니다.
- 내장 JSON 내려받기는 화면의 원점수와 지표를 저장합니다. 입력 녹음은 포함하지 않습니다.

## 해석과 산출물

공통 음원·채널 기하·분석 설정과 **명목 배치**를 대응한 비교입니다.
실측의 정확한 take별 위치와 폰/마이크 응답, 측정한 RT60은 없습니다.
직접음 모델과 가정 반사 모델을 실측 정답처럼 취급하지 않습니다.
가정 반사는 균일 에너지 흡음률 0.4·8차 반사이며 추가 잡음은 없습니다.
세 실측 반복에 같은 결정론적 시뮬레이션을 대응하며, 시뮬 반복을 새로 만든 것은 아닙니다.

색은 프레임별 최소–최대 정규화 점수 0–1입니다. 확률·교정 신뢰도·절대 음압이 아닙니다.
현재 점수 지도·시간별 피크·큰 전환과 함께 평균 지표를 해석합니다.
독립 반복 단위는 실측 take이며, 겹치는 프레임을 독립 반복 수로 세지 않습니다.

| 파일 | 내용 |
|---|---|
| `index.html` | 점수·지표·설명을 내장한 단일 오프라인 비교 페이지 |
| `series_summary.csv` | 실측 9개·시뮬레이션 6개의 활성 구간 요약 |
| `paired_comparison.csv` | 18개 실측–모델 쌍의 피크 방향·정규화 지도 차이 |
| `manifest.json` | 입력 연결·해시·비교 및 표시 정책 |
| `run.json` | 코드·버전·산출물 해시·실행 옵션 |

관련 문서: [높이 민감도 설계](height_sensitivity.md) · [진행 기록](../../progress.md)
