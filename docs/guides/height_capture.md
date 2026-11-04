# 음원 높이 민감도: 첫 실측

## 확인할 질문

**같은 수평 위치에서 음원만 높였을 때, 방위각의 편향이나 흔들림이
반복해서 달라지는가?**

UMA16v2와 iPhone 16, 기존 장소 `kaist-e3-cs-2nd-room0`를 사용합니다.
장애물 없이 중앙 배치에서 시작합니다. 현재 단계에서는 실제 장치와 방을
하나의 시스템으로 보고 높이별 변화를 비교합니다.

## 최소 측정: 재생 녹음 9 take

| 항목 | 설정 |
|---|---|
| 음성 | 기존 `playback_48k_mono_pad2s.wav`, 한 번 재생 |
| 수평거리 / 방위각 | 배열 중심에서 0.5 m / 로컬 +30° |
| 상대 높이 | 배열의 마이크 면보다 0, 0.5, 1 m 높게 |
| 반복 | 각 높이를 별도로 재배치해 3회, 총 9 take |
| 녹음 | take당 15초, 48 kHz, 16채널, 원래 USB 순서, PCM 24-bit |

30°는 시뮬레이션에서 높이에 따른 변화가 관측된 진단 방향입니다.
0.5 m 수평거리·높이 차이 1 m의 직접음 모델에서는 약 +4° 편향이
나타났습니다. 실측이 반드시 이 수치를 따라야 한다는 합격선은 없습니다.

## 배치

배열의 마이크 면을 위로 수평 고정합니다. 정면은 USB 연결부 반대쪽입니다.
로컬 +x가 정면, +y가 왼쪽, +z가 위입니다. 음원 위치는 폰의 스피커
구멍으로 정하고, 폰 자세와 재생 음량을 유지하며 수직으로 이동합니다.

| 목표 위치 | 로컬 x | 로컬 y | 배열면과의 높이 차이 |
|---|---:|---:|---:|
| 낮음 | 0.4330 m | 0.2500 m | 0 m |
| 중간 | 0.4330 m | 0.2500 m | 0.5 m |
| 높음 | 0.4330 m | 0.2500 m | 1 m |

수평거리 0.5 m를 바닥면에서 유지합니다. 높이가 달라져도 음원까지의
줄자 직선거리를 0.5 m로 맞추지 않습니다. 배열면의 바닥 기준 높이를 H라고
하면 스피커 구멍의 목표 높이는 H, H+0.5, H+1 m입니다. H=0.45 m일 때는
0.45, 0.95, 1.45 m입니다. H와 실제 수평 위치는 현장에서 기록합니다.

각 take에서 기록할 것은 take ID, 실제 x/y/높이, 재생 음량·폰 자세,
배치 정확도와 특이사항 정도입니다. 측정하지 않은 값은 비워 두고,
목표 좌표를 측정된 정답으로 취급하지 않습니다.

## 녹음 환경 준비

저장소 루트에서 실행합니다. 이 브랜치를 처음 받는 랩탑에서는 다음을 실행합니다.

```sh
git lfs install
git lfs pull
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-recording.txt
```

이미 쓰던 Python 3.12 가상환경이 있다면 다시 만들지 않고 녹음 의존성만
설치합니다. uv로 관리하는 환경에서는 `uv pip install --python .venv/bin/python
-r requirements-recording.txt`를 사용할 수 있습니다. 녹음 준비와 취득에는
pyroomacoustics 설치가 필요하지 않습니다. 분석용 환경은 [설치 안내](../onboarding.md)를 따릅니다.

macOS에서는 pip로 설치하는 sounddevice 패키지에 PortAudio가 포함됩니다.
녹음에 사용하는 터미널이나 앱의 마이크 접근을 허용합니다.
[sounddevice 설치 안내](https://python-sounddevice.readthedocs.io/en/latest/installation.html)

Linux에서 `PortAudio library not found`가 나오면 시스템 라이브러리를
설치합니다. 이 명령은 터미널에서 관리자 인증이 필요할 수 있습니다.

```sh
sudo apt-get install libportaudio2
```

두 환경 모두 UMA16을 연결한 뒤 다음 명령으로 입력을 확인합니다.

```sh
.venv/bin/python scripts/record_microphone.py --list
```

UMA16을 연결하고 원래 16채널 입력이 보이는지 확인합니다. 장치 목록 조회는
녹음하지 않습니다. 같은 물리 장치·펌웨어·원본 채널 경로에서는 기존의
확인된 [채널 기하](../../data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/calibration/geometry.json)를
재사용합니다. 녹음 경로가 달라지면 원래 채널 순서인지 먼저 확인합니다.

## 진행 순서

먼저 버전 관리되는 [계획 템플릿](../../configs/height_capture_plan.json)에서 새
세션의 순서표·빈 측정표·녹음 명령을 생성합니다. 이 준비 명령은 원본 음원과
기하의 해시를 검사하며 마이크를 열거나 녹음하지 않습니다.

```sh
.venv/bin/python scripts/prepare_height_capture.py \
  --output outputs/height-realworld/session-001
```

`session-001`은 새 이름으로 바꿀 수 있습니다. 이미 존재하는 세션은
덮어쓰지 않습니다. 생성된 README를 읽고 measurements.csv에 실제 측정값을
기록합니다. 데스크탑의 outputs 폴더를 복사할 필요는 없습니다.

1. 장소·배열 수평·정면·H를 확인하고 기록합니다. 기존 중앙 좌표를 목표로
   사용할 수 있지만 실제로 맞췄는지 확인합니다.
2. 아이폰에서 원본 WAV를 준비하고 음량과 자세를 정합니다.
3. 첫 높이 0 m take를 녹음해 모든 채널의 신호, 클리핑, 파일 길이와 청취본을
   확인합니다. 원본 음성이 충분히 담겼는지 확인하고 나머지를 진행합니다.
4. 준비된 take 순서대로 반복합니다. 첫 take와 마지막 take는 높이 0 m로
   두고, 각 반복에서 높이 순서를 순환시킵니다.

| 순서 | 상대 높이 | 반복 번호 |
|---:|---:|---:|
| 1 | 0 m | 1 |
| 2 | 0.5 m | 1 |
| 3 | 1 m | 1 |
| 4 | 1 m | 2 |
| 5 | 0 m | 2 |
| 6 | 0.5 m | 2 |
| 7 | 0.5 m | 3 |
| 8 | 1 m | 3 |
| 9 | 0 m | 3 |

같은 높이가 연속되어도 별도의 take로 재배치하고 위치를 확인합니다.

새 `outputs/height-realworld/<session-id>/`에 계획과 측정 기록을 두고,
녹음은 그 아래 `captures/<take-id>/`에 저장합니다. 구체적인 출력 경로를
포함한 절차는 각 session의 README를 참고합니다. 기존 폴더를 덮어쓰지 않습니다.

기본 재생 녹음 명령은 다음과 같습니다.

```sh
.venv/bin/python scripts/record_microphone.py \
  --device UMA16 --channels 16 --rate 48000 --seconds 15 \
  --countdown 5 --wait-for-enter --playback \
  --output outputs/height-realworld/session-001/captures/near30_h000_take01
```

Enter → 5초 카운트다운 → 녹음 시작 표시를 기다리고 iPhone에서 한 번만
재생합니다. 재생 후에는 녹음 종료까지 조용히 기다립니다.

## 첫 분석과 다음 판단

2026-11-03 첫 9 take를 취득하고 전체 활성 구간의 비교를 수행했습니다.
현재 실행 폴더와 결과 요약은 [진행 기록](../../progress.md)에 있습니다.
수평거리 1/2 m 확장은 아직 수행하지 않았습니다.
같은 명목 조건의 시뮬레이션과 저장된 실측 지도를 나란히 보려면
[높이별 HTML 비교](height_comparison.md)를 사용합니다.

PRA SRP-PHAT, 40 ms / hop 20 ms / 2° / 300–4,000 Hz를 유지하고,
각 take의 음성 활동 구간 전체를 분석합니다. 위치를 측정한 경우 각 take의
실측 각도로 평가하고, 근사 배치만 아는 경우 명목 방향으로부터의 편차로
보고합니다. 정답 각도를 추정 결과에 맞춰 보정하지 않습니다.

먼저 take별 평균 방향, 원형 표준편차, 큰 방향 전환 빈도를 나란히 놓고,
높이 0 m 대비 변화와 세 번의 반복 간 차이를 봅니다. 프레임 수를 독립 반복
수로 취급하지 않습니다. 높이별 변화가 반복되는지가 첫 판단 기준입니다.

결과를 본 뒤 1/2 m로의 거리 확장, 다른 방위각, 넓은 주파수 대역 비교 등을
선택합니다. 반사·회절·장치 구조의 기여를 처음부터 분리할 필요는 없습니다.
원본 데이터를 보관하면 필요할 때 자세히 분석할 수 있습니다.

[시뮬레이션 설계](height_sensitivity.md) ·
[단계별 해석](../notes/propagation_hypotheses.md) ·
[공통 실측 절차](../hardware.md)
