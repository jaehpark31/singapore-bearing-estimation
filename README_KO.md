# singapore-bearing-estimation

LibriSpeech 음성과 pyroomacoustics 방 음향 시뮬레이션으로 마이크 배열의 수평 방위각을
추정하는 코드베이스입니다. 정적·이동 실험, custom/PRA SRP와 Mel 가중치 비교 결과를
계산하고 표·지도·그림·영상으로 재현할 수 있습니다.

실물 실험의 현재 데이터셋·분석·과거 기록은 [작업 공간 안내](docs/workspace.md)에서
찾을 수 있습니다. [자체 수집 데이터셋](data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/README.md)은
녹음 원본과 배치·출처·체크섬을 분석 결과와 분리하여 관리합니다.
장소는 **kaist-e3-cs-2nd-room0**, 수집일은 **2026-10-20**입니다.
[10/24 분석·시각화 보관본](reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/README.md)에
그림·3D 재생·프레임별 추정·시뮬레이션을 모았습니다. 오디오와 NPZ는 Git LFS로 받습니다.

## 빠른 실행

Git과 Python **3.12**, macOS 또는 Linux를 사용합니다. 저장소를 받은 뒤 실행하세요.

```sh
git clone https://github.com/jaehpark31/singapore-bearing-estimation.git
cd singapore-bearing-estimation
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock -e '.[dev]'
bearing verify-data
bearing paired-static --profile mel --max-speakers 1 --limit-conditions 1 --snr-db 20 --frames-per-case 2 --output outputs/quickstart/run-001
bearing plot --run outputs/quickstart/run-001 --kind summary --output outputs/quickstart/figures-001
```

음원 24개·화자 8명의 입력 검사가 통과하고, 12개 결과 행과
`outputs/quickstart/figures-001/summary.png`가 생성됩니다. 필요한 음원은 저장소에 포함됩니다.
재실행할 때는 `run-002`, `figures-002`처럼 새 출력 폴더를 사용하세요.
자세한 설치·출력 파일 안내는 [환경 설정](docs/onboarding.md)에 있습니다.

실물 마이크의 연결과 녹음부터 확인하려면 [USB 마이크 녹음 안내](docs/guides/hardware_recording.md)를
따르세요. 2026-10-16 맥북에서 사용한 UMA-16 v2·UMA-8 v2 녹음 스크립트와 실행 명령을
포함하며, 이 녹음 확인에는 시뮬레이션 패키지 설치가 필요하지 않습니다.

이번 실측 작업의 순서는 [UMA-16 실험 계획](docs/guides/hardware_experiment.md)에 있습니다.
새 분석에서 `FrameEstimator(geometry)`의 기본 추정기는 pyroomacoustics SRP-PHAT(`pra`)입니다.
기존 결과의 `baseline`은 custom 구현을 뜻하며, 재현 실험은 각 안내의 방법 구성을 사용합니다.
`bearing estimate-recording`과 `bearing replay-recordings`로 WAV를 추정하고 로컬 3D 화면을
재생할 수 있습니다. 초기의 손으로 들고 녹음한 자료는 동작 확인용이며 정량 교정·정확도 평가에서 제외합니다.
이후 별도 시험으로 확인한 채널 매핑과 새 고정 배치 녹음은
[자체 음원 sim-to-real 비교](docs/guides/hardware_sim_to_real.md)를 따릅니다.
`bearing simulate-measured`와 `bearing compare-fixed-recordings`는 같은 재생 파일·측정 배치의
신호와 방위각을 비교하며, 3D 화면에는 측정 기준 방향과 프레임별 오차를 표시합니다.

## 실험별 재현

| 재현할 내용 | 안내 |
|---|---|
| 정적 음성·잡음, 배열 크기·배치 오차 | [정적·배열 실험](docs/guides/static_geometry.md) |
| 음원·수신기 이동, 방·경로, RIR 갱신 간격 | [이동 실험](docs/guides/dynamic.md) |
| Custom/PRA SRP와 Mel hard/soft 비교 | [추정기 비교](docs/guides/paired_estimators.md) |
| 방해 화자, 같은 체적의 직사각형·L자 방 | [간섭·방 형상](docs/guides/interference_rooms.md) |
| 고정·이동 장면과 애니메이션 | [장면 실험](docs/guides/scenes.md) |
| 시간별 지도 평균과 추정기 계산시간 | [시간 처리·계산시간](docs/guides/temporal_latency.md) |

[실험 목록](docs/experiment_catalog.md)에서 설정과 예상 결과를 확인할 수 있습니다.
[전체 재현](docs/reproduction.md)과 [PNG·PDF·GIF·MP4 생성](docs/visualization.md) 명령도 제공합니다.

## 코드와 자료

- `src/bearing_estimation/`: 음성·배열·음향·추정·실험·평가·시각화 모듈
- `configs/`: 실험 설정, `data/fixtures/`: 입력 음성
- `reference_results/`: 비교용 결과, `outputs/`: 실행 후 생성되는 결과
- [코드 구조](docs/architecture.md), [설정 항목](docs/configuration.md)
- [UMA-8 v2·UMA-16 v2 공식 제품 브리프와 매뉴얼](docs/hardware/README.md)

7마이크 링의 좌표는 UMA-8 가정 모델입니다. 결과 해석에 필요한 조건은
[모델 가정](docs/limitations.md)에 정리되어 있습니다.
