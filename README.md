# Singapore bearing estimation

마이크 배열의 다채널 신호로 **수평 방위각**을 추정하고, 시뮬레이션과 실물 녹음에서 결과를 비교하는 연구용 Python 프로젝트입니다.
방의 반사·잡음·배열 기하·음원의 움직임이 추정에 미치는 영향을 재현 가능한 실험으로 살펴봅니다.

## 주요 기능

- **시뮬레이션:** pyroomacoustics로 방·배열·음원 배치를 구성하고, 정적·이동 음원과 잡음·간섭 조건을 실험합니다.
- **추정기 비교:** pyroomacoustics SRP-PHAT, 기존 custom SRP-PHAT, Mel 가중 방식의 결과를 같은 입력에서 비교합니다. 실측 분석의 기본 추정기는 pyroomacoustics 구현(`pra`)입니다.
- **실측 분석:** UMA16 다채널 WAV와 채널 기하를 사용해 방위각·주파수 대역별 경향을 분석하고, 그림과 3D 재생 화면으로 확인합니다. 3D 화면에서도 추정 대상은 수평 방위각입니다.

## 저장소 구성

```text
src/bearing_estimation/  # 추정기·음향 모델·실험 실행·평가·입출력·시각화
tests/                  # 수치 계산과 데이터 입출력 검증
configs/                # 실험 조건과 처리 설정
scripts/                # 하드웨어 녹음·무결성 검사·전체 재현 도구
data/
  simulation/           # 출처·선택 규칙·해시를 기록한 시뮬레이션 입력
  realworld/            # 장소·수집일·장치별 원본 녹음과 수집 사양
results/
  simulation/           # 보관된 시뮬레이션 결과
  realworld/            # 장소·분석일·작업·목적별 실측 분석과 시각화
docs/                   # 설치·실험·설정·구현 안내
outputs/                # 새 실행 결과, Git 제외
```

데이터의 출처·사양은 각 데이터 폴더의 README와 manifest에, 분석의 입력·목적·설정·해석은 각 결과 폴더에 기록합니다.
새 실행은 `outputs/<실험>/<새 run-id>/`에 만들고, 검토한 결과는 `results/`에 보관합니다.

## 빠른 시작

Python **3.12**, macOS 또는 Linux 환경에서 저장소 루트를 기준으로 실행합니다.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock -e '.[dev]'
bearing verify-data

bearing paired-static --profile srp --max-speakers 1 --limit-conditions 1 --snr-db 20 --frames-per-case 2 --output outputs/quickstart/run-001
bearing plot --run outputs/quickstart/run-001 --kind summary --output outputs/quickstart/figures-001
```

고정된 LibriSpeech 입력으로 custom/PRA SRP-PHAT의 작은 비교 실험을 실행합니다.
결과 그림은 `outputs/quickstart/figures-001/summary.png`입니다. 다시 실행할 때는 새 출력 폴더명을 사용합니다.
실측 오디오와 대용량 분석 파일은 **Git LFS**로 관리하며, 사용 전 `git lfs install`과 `git lfs pull`이 필요합니다.

## 문서

- [설치·환경 설정](docs/onboarding.md) · [입력 데이터와 출처](docs/data_sources.md)
- [실험 목록](docs/experiment_catalog.md) · [결과 재현](docs/reproduction.md) · [시각화](docs/visualization.md)
- [실물 마이크 녹음·분석](docs/hardware.md) · [UMA 매뉴얼](docs/hardware/README.md)
- [음원 높이 민감도: 첫 실측 절차](docs/guides/height_capture.md) · [실측–시뮬레이션 비교·재현](docs/guides/height_comparison.md)
- [PhaseNet: 시뮬레이션 학습 방위각 추정](docs/guides/phasenet.md)
- [아키텍처](docs/architecture.md) · [설정](docs/configuration.md) · [한계](docs/limitations.md)
- [진행 상황과 실험 기록](progress.md)
