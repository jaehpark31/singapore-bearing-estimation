# 한국어 빠른 시작

이 저장소는 실제 음성과 pyroomacoustics RIR을 사용한 방위각 추정 실험을 재현하고
팀원이 함께 수정하기 위한 코드베이스입니다. v2 이후 작업을 포함합니다.

## 1. 저장소와 환경 준비

GitHub 접근 권한을 받은 뒤 저장소를 받고 폴더로 이동합니다.

```sh
git clone https://github.com/jaehpark31/singapore-bearing-estimation.git
cd singapore-bearing-estimation
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock -e '.[dev]'
```

Python 3.12를 사용합니다. 이후 명령은 이 폴더와 활성화한 환경에서 실행하세요.

실물 마이크의 연결과 녹음부터 확인하려면 [USB 마이크 녹음 안내](docs/guides/hardware_recording.md)를
따르세요. 2026-10-16 맥북에서 사용한 UMA-16 v2·UMA-8 v2 녹음 스크립트와 실행 명령을
포함하며, 이 녹음 확인에는 시뮬레이션 패키지 설치가 필요하지 않습니다.

## 2. 입력과 테스트 확인

```sh
bearing verify-data
python -m unittest discover -s tests -v
```

첫 명령은 음원 24개·화자 8명의 파일 해시와 형식을 확인합니다. 두 번째 명령은
배열·각도·SNR·이동·RIR·추정기·결과 비교의 기본 검증입니다.

## 3. 작은 실험 실행과 결과 보기

```sh
bearing paired-static --profile mel --max-speakers 1 --limit-conditions 1 --snr-db 20 --frames-per-case 2 --output outputs/quickstart/run-001
bearing plot --run outputs/quickstart/run-001 --kind summary --output outputs/quickstart/figures-001
```

12개 방법/프레임 기록이 만들어집니다. `frames.csv`는 수치, `manifest.json`은 조건과
입력 출처, `run.json`은 실행 환경과 코드·산출물 해시입니다.
`outputs/quickstart/figures-001/summary.png`를 열어 그림을 확인합니다.
다시 실행할 때는 `run-002`처럼 새 출력 폴더를 사용하세요.

## 4. 기존 Mel 결과 전체 재현

```sh
bearing paired-static --profile mel --baseline snapshots/meeting/static_paired/frames.csv --output outputs/paired-mel/run-001
bearing compare --expected snapshots/mel/static_paired/frames.csv --actual outputs/paired-mel/run-001/frames.csv
```

기준선 1,536개를 확인하며 세 방법의 기록 4,608개를 생성합니다.
비교 결과가 `passed`인지 확인합니다. 계산시간은 컴퓨터마다 달라 수치 동등성 비교에서
제외합니다. 결과가 다르면 먼저 환경·입력·설정·seed를 확인합니다.

## 5. 목적에 맞는 안내로 이동

- [전체 문서와 실험별 안내](README.md#find-your-next-task)
- [환경 설치와 문제 확인](docs/onboarding.md)
- [기존 결과 재현](docs/reproduction.md)
- [그림·GIF·MP4 생성](docs/visualization.md)
- [팀 공동 작업](CONTRIBUTING.md)

7마이크 결과는 가정한 배열의 시뮬레이션입니다. 음성 활동 정답은 평가용 oracle이며,
추정기 계산시간은 실제 장치 전체 지연이 아닙니다. 자세한 가정은 [한계 문서](docs/limitations.md)에 있습니다.
