# UMA-16 실측 실험 진행 계획

고정 배치 → 음원 재생·녹음 → WAV 오프라인 분석 → 3D 재생 → sim-to-real 비교 순서로
진행합니다. 장치 조회·다채널 녹음, 재생 구간·레벨 검사, WAV 방위각 추정과 로컬 3D 재생을
제공합니다. 자체 음원과 측정한 고정 배치의 실측·시뮬레이션 비교도 지원합니다.
각 단계의 확인 결과를 보고 다음 단계로 넘어갑니다.

2026-10-20에 수행한 최종 배치·수집 데이터·분석 상태는
[당일 실험 기록](hardware_session_2026-10-20.md)에 정리했습니다.

## 작업 공간과 기본 추정기

- 개발 브랜치: `dev/microphone-hardware`.
- 세션별 기록: 새 `outputs/hardware_session/<run-id>/` 폴더의 `session.json`과 `notes.md`.
- 기록 양식: [hardware_session.template.json](../../configs/hardware_session.template.json).
  이 JSON은 실험 기록용 양식이며 현재 CLI가 읽는 실행 설정은 아닙니다.
- 녹음 원본과 진단: 기존 스크립트의 `outputs/hardware_onboarding/<UTC timestamp>/`.
  해당 경로와 WAV 해시를 세션에 연결하고 원본은 보존합니다.
- 새 분석 결과·그림은 `outputs/hardware_analysis/<run-id>/`, 시뮬레이션은
  `outputs/hardware_simulation/<run-id>/`, 비교는 `outputs/hardware_comparison/<run-id>/`에 저장합니다.
- 채널 기하 가정은 `outputs/hardware_mapping/<run-id>/geometry.json`, WAV 방위각 결과는
  `outputs/hardware_bearing/<run-id>/`, 재생 화면은 `outputs/hardware_replay/<run-id>/`에 저장합니다.

`FrameEstimator(geometry)`의 기본값은 `pra`입니다. 이는 `PraSRP`가 호출하는
`pyroomacoustics.doa.SRP`의 SRP-PHAT 구현이며, 현재 고정된 설치 버전은 **0.10.1**입니다.
API는 [공식 SRP 문서](https://pyroomacoustics.readthedocs.io/en/stable/pyroomacoustics.doa.srp.html)를
참고합니다. `method="baseline"`은 기존 custom 구현을 명시적으로 선택합니다.
기존 재현 명령의 방법 구성은 [추정기 비교 안내](paired_estimators.md)와
[아키텍처](../architecture.md)를 따릅니다.

분석 시작값은 48,000 Hz, Hann 1,920 samples(40 ms), hop 960 samples(20 ms),
수평 2° 격자, 300–4,000 Hz, 단일 음원, far-field, 음속 343 m/s입니다.
움직임이 없는 첫 실험에서도 각 프레임 정답 시각은 윈도 중심으로 기록합니다.

## 1. 연결과 채널 확인

먼저 UMA-16 하나만 USB로 연결합니다. 연결 사실을 알려주면 다음 조회를 실행합니다.

```sh
.venv/bin/python scripts/record_microphone.py --list
```

16채널·48 kHz 입력 지원을 확인한 뒤, 사용자가 준비되면 10초 건강 확인 녹음을 실행합니다.
파형·RMS·클리핑·스트림 상태를 확인합니다. 이 녹음에는 위치 추정 성능 점수를 붙이지 않습니다.

```sh
.venv/bin/python scripts/record_microphone.py --device UMA16 --channels 16 --seconds 10 --countdown 5
```

## 2. 배열 좌표와 고정 배치

UMA-16을 수평으로 고정하고 배열 중심·정면 화살표·기판 방향·USB 포트 방향을 기록합니다.
좌표는 m, 배열 로컬 +x가 정면, +y가 위에서 보아 정면의 왼쪽, +z가 위쪽입니다.
방위각은 위에서 보아 반시계 방향이 양수이며 결과는 [0, 360)°로 저장합니다.

42 mm의 4×4 격자는 문서화된 기하입니다. 기존 `uma16_v2_documented()`의 행 번호는
기하 순서일 뿐 USB 채널 번호가 아닙니다. 보드 표시·공식 자료·채널별 확인 녹음을 함께
사용해 **1-based USB 채널 → 실제 위치의 xyz_m** 표와 근거를 작성합니다.
확인되지 않은 칸은 null로 두며, 배열 회전·좌우 반전도 알려진 방향의 음원으로 검증합니다.
채널 순서를 추측한 상태에서는 정량 방위각 평가를 진행하지 않습니다.

### 실제 채널 매핑 확인: 가까운 음원으로 한 위치씩 시험

손으로 들고 정면·왼쪽 앞에서 녹음한 기존 두 take는 이 확인에 사용하지 않습니다.
새 근거를 수집하는 순서는 **채널 매핑 확인 → 위치를 측정한 새 녹음 → 조건을 맞춘
시뮬레이션 비교**입니다. 먼저 가까운 음원으로 개별 마이크와 USB 채널을 구분할 수 있는지
한 위치에서 시험한 다음, 결과를 보고 나머지 위치로 확장합니다.

USB 연결부 쪽에 서서 그 반대 방향을 바라봅니다. 마이크 면은 계속 위로 두고 배열을
움직이지 않습니다. 이 시점에서 물리 MIC 번호는 다음과 같습니다. 이 표의 번호는 아직
확인되지 않은 USB 채널 번호가 아닙니다.

```text
                 정면 +x (USB 연결부 반대)
                    ↑
              8   7  10   9
              6   5  12  11
              4   3  14  13
              2   1  16  15
                  USB 연결부
```

첫 시험 위치는 왼쪽 맨 앞 모서리의 **물리 MIC 8**입니다. 아이폰 하단의 소리가 나오는
스피커 구멍을 해당 마이크 구멍 바로 위 약 1 cm에 두고, 기판에 닿지 않게 유지합니다.
휴대폰의 중심이나 USB-C 포트가 아닌 실제 스피커 구멍을 기준으로 합니다. 가까운 음원을
쓰는 별도 시험이므로 음량은 우선 약 25%로 낮추고 값을 기록합니다. 이는 1 m 평가용
음량 설정과 별개입니다. 재생 파일은 기존의 앞뒤 무음 포함 WAV 그대로 사용합니다.

IDE 터미널에서 아래 명령을 실행하고 배치가 준비되면 Enter를 누릅니다. `<run>`에는
아직 없는 고유 폴더명을 넣습니다. 5초 카운트다운 뒤 `녹음 시작`이 보이면 WAV를 한 번만
즉시 재생합니다. 매핑 확인용 녹음은 사용자 요청에 따라 **15초**로 진행합니다.
앞뒤 무음이 포함된 기존 약 12초 WAV를 사용하고, 녹음 종료까지 휴대폰 위치를 유지하며
조용히 기다립니다. 최초 MIC 8 시험은 30초였으며 그 원본은 그대로 보존합니다.

```sh
.venv/bin/python scripts/record_microphone.py \
  --device UMA16 --channels 16 --seconds 15 --countdown 5 \
  --wait-for-enter --playback \
  --output outputs/hardware_mapping/<run>/mic08-probe
```

이 명령은 원본 채널 순서를 보존한 `recording.wav`, 장치·레벨 정보인 `report.json`,
청취본, `waveforms.png`를 새 폴더에 저장합니다. 아직 녹음을 완료하지 않았다면 그 경로는
계획 경로이며 측정 근거가 아닙니다.

첫 녹음에서 스트림 상태·클리핑을 점검하고 `inspect-recording`으로 실제 재생 구간을
찾아 파형과 채널별 레벨을 확인합니다. 최초 30초 MIC 8 시험에서는 15–25초를 배경
구간으로 검사했습니다. 이후 15초 녹음에는 이 구간을 사용하지 않습니다. 실제 WAV에서
재생 전 또는 음성 종료 후 조용한 구간을 확인해 선택합니다.
전체 RMS가 아니라 재생 구간의 채널별 파워와 시간에 따른 우세를
검토합니다. 가까운 위치의 채널이 충분히 구분되지 않으면 위치·음량·스피커 방향을
조정하여 새 take를 수집합니다. 가장 큰 채널 하나만으로 전체 매핑을 확정하지 않습니다.

첫 위치가 구분되면 같은 방식으로 나머지 15곳을 시험합니다. 물리 위치별 원본 WAV와
재생 구간·설정을 보관하고, 각 위치의 우세 채널이 일대일로 대응하는지와 반복 시험의
일관성을 검토합니다. 모호한 위치는 미확인으로 남깁니다. 검토가 끝나기 전에는 기하
JSON을 `confirmed`로 바꾸지 않습니다. 이후 알려진 방향의 새 음원으로 정면·좌우를
확인하고, 매핑 확인용 자료와 독립적인 정확도 평가 자료를 구분합니다.

### 여러 위치 녹음의 채널 대응 검토

`bearing inspect-channel-map`은 명시적으로 지정한 **물리 MIC 번호와 WAV**를 받아
위치별 우세 채널을 독립적으로 계산합니다. 파일명으로 정답 대응을 만들거나 빠진
위치를 보간하지 않습니다. 입력 manifest의 경로는 프로젝트 루트 기준입니다.

```json
{
  "reference_wav": "outputs/hardware_session/<session>/stimulus/1272-128104-0000_48k_mono_pad3s.wav",
  "band_hz": [300, 3500],
  "probes": [
    {
      "physical_mic_label": 8,
      "wav": "outputs/hardware_mapping/<run>/mic08-probe/recording.wav",
      "capture_report": "outputs/hardware_mapping/<run>/mic08-probe/report.json",
      "reference_interval_s": [3, 8.855],
      "background_interval_s": [18, 24]
    }
  ]
}
```

각 위치를 `probes`에 추가하고 실제 녹음에 맞는 배경 구간을 지정합니다. 위 예의
18–24초는 최초 30초 MIC 8 녹음에만 해당합니다. 이번 15초 녹음에서는 정렬 그림을
확인하여 음성이 끝난 뒤의 12–14초를 사용했습니다.

```sh
bearing inspect-channel-map \
  --manifest outputs/hardware_mapping/<inputs-run>/manifest.json \
  --output outputs/hardware_mapping/<review-run>
```

출력은 위치별 설정·원본 해시·검토 사유를 담은 `report.json`, `probes.csv`,
40 ms 윈도·20 ms hop의 중심 시각과 우세 채널을 담은 `frames.csv`,
채널별 레벨의 `channel_levels.npz`, `channel_matrix.png`, `alignment_overview.png`,
코드·입력·산출물 정보를 담은 `run.json`입니다. 시간 검토에는 전체 채널 평균 대역
파워의 상위 25% 프레임을 선택합니다. 이 선택은 VAD나 독립 반복 수가 아닙니다.

정렬 상관 <0.65, 상위 두 채널 차이 <3 dB, 선택 프레임의 우세 채널 일치 비율 <0.9,
클리핑·무신호·스트림 오류는 검토 대상으로 표시합니다. 이 수치는 진단용 기준이며
교정된 신뢰도나 방위각 정확도 기준이 아닙니다. 일부 발화만 남았다면 실제로 일치하는
참조 구간을 명시하고 `partial_reference: true`와 선택 근거인 `note`를 기록합니다.
이번 MIC 16은 앞부분이 녹음 범위 밖에 있었던 것으로 보이며, 남아 있는 참조
5.93–8.855초와 녹음 2.24–5.165초의 일치를 검토했습니다. 전체 발화를 녹음한 것으로
취급하지 않습니다.

명령은 누락 위치·중복 우세 채널을 보고하고 기하를 자동 확정하지 않습니다. 원본 위치
기록·정렬·채널 차이·시간별 일관성·그림을 검토한 뒤 별도 `geometry.json`에 확정 근거와
검토 범위를 남깁니다. 2026-10-20의 16곳 가까운 음원 시험에서는 **USB n = 물리 MIC n**이
확인되었습니다. 이는 채널 식별 확인이며 위상·감도 보정이나 방위각 성능 검증은 아닙니다.
다음에는 측정한 정면·측면 배치로 배열 좌표축과 추정 방향을 확인합니다.

### USB 재연결 후 확인한 매핑 재사용

같은 실물 UMA-16과 펌웨어, 원래 16채널 순서를 보존하는 녹음 경로에서는 저장한
확정 `geometry.json`을 재사용합니다. 단순 USB 재연결마다 16곳을 다시 녹음하지 않습니다.
장치 목록의 index와 장치 내부 채널 번호는 별개입니다. 녹음기는 매번 `UMA16` 이름으로
입력을 찾고 16채널·48 kHz 지원을 확인합니다. 장치·펌웨어·채널 재배열 설정을 바꿨거나
대응이 의심될 때 근접 위치 몇 곳부터 점검하고, 필요하면 전체 매핑을 다시 확인합니다.
배열을 방 안에서 회전·이동한 경우에는 채널 대응을 유지하고 배열의 방 안 위치·방향을
갱신합니다. 확정 기하 파일과 근거 녹음은 함께 보관합니다.

스피커의 음향 중심과 마이크 평면 높이를 맞춥니다. 배열 중심에서 스피커까지 거리와 방향,
방 치수, 배열·스피커의 방 안 좌표, 벽·책상·주요 장애물을 기록합니다.
처음에는 가림 없는 단일 음원만 사용합니다. 스피커 모델·유선/무선 연결·OS와 스피커 음량,
EQ·자동 음량 처리 설정도 기록합니다. 측정하지 않은 수치는 null로 둡니다.

## 3. 재생과 반복 녹음

아래 LibriSpeech 절차는 초기 장치 확인용입니다. 사용자가 선택한 자체 음원과 15초
고정 배치 비교는 [자체 음원 안내](hardware_sim_to_real.md)를 따릅니다.

첫 발화는 기존 paired 실험의 첫 정렬 화자인 **1272-128104-0000**으로 고정하고,
기존 시뮬레이션과 같은 `load_mono(..., 48000)` 전처리를 적용한 재생 WAV를 저장합니다.
원본 FLAC·실제 재생 WAV의 SHA256, 재생 gain·구간을 보관하고 이후 시뮬레이션 입력도
같은 WAV로 고정합니다. 준비 단계에서는 재생이나 녹음을 자동 시작하지 않습니다.

### 아이폰 내장 스피커로 재생

별도 스피커 대신 아이폰을 사용할 수 있습니다. 세션의 `stimulus/`에 앞뒤 3초 무음을 붙인
48 kHz mono PCM_24 WAV를 준비합니다. 발화는 `load_mono` 전처리 후 디지털 gain 0.8을
적용하며, 정확한 파일·해시·음성 구간·gain은 함께 저장한 `stimulus.json`을 기준으로 합니다.
아이폰에서는 이 WAV 파일을 재생하고 시뮬레이션도 무음이 포함된 같은 WAV를 사용합니다.

Mac의 Finder에서 파일을 AirDrop으로 아이폰에 옮기고, 아이폰의 파일 앱 등에 저장합니다.
다음 단계의 안내를 받기 전에는 실험 재생을 시작하지 않습니다. 아이폰 모델·음량과 가능한 경우 재생 앱,
설정·케이스 유무·배열을 향하는 휴대폰 방향과 실제 소리가 나오는 위치를 기록합니다.
음량은 첫 시험 녹음으로 정한 뒤 조건 사이에 고정합니다. 첫 재생·입력 확인은 손으로 들고
진행할 수 있으며, 이 경우 `handheld`와 대략적인 거리·방향을 기록합니다. 반복 성능 평가에는
휴대폰을 고정하고 위치를 측정합니다. 음성 통화나 알림 같은 다른 소리가 들어온 take는
별도로 표시합니다.

채팅 UI의 지연을 피하려면 IDE 터미널에서 아래 명령을 직접 실행합니다. WAV를 준비하고
Enter를 누르면 5초 카운트다운 뒤 30초 녹음이 시작됩니다. 터미널의 `녹음 시작` 안내를 보고
아이폰 WAV를 한 번 재생하고, 남은 시간 동안 배치를 유지하며 조용히 기다립니다.

```sh
.venv/bin/python scripts/record_microphone.py --device UMA16 --channels 16 --seconds 30 --countdown 5 --wait-for-enter --playback
```

자세한 출력·취소 방법은 [녹음 안내](hardware_recording.md#run-directly-in-an-ide-terminal-for-phone-playback)를
참고합니다. 수동 재생 지연은 여전히 있으므로 파일의 3초 무음과 WAV 안 음성 구간은 파일 시간이며,
녹음에서의 실제 도착 시각은 파형 정렬로 구합니다. 아이폰 재생 응답과 실제 방·마이크의
응답이 함께 포함되므로 첫 비교에서는 이를 전체 sim-to-real 차이로 평가합니다.

조건을 폴더명으로 구분하려면 `--output outputs/hardware_onboarding/front-left-45deg-001`처럼
아직 없는 출력 폴더를 지정합니다. 기본 시간 폴더명은 UTC이며, 터미널에는 한국시간도
함께 표시됩니다. 계획과 다른 각도로 녹음했다면 실제 사용자 보고 각도를 기록하고 원본을
보존합니다. 매핑 확인용 교정 take와 독립적인 성능 평가 take를 구분합니다.

공간이 허용하면 1 m에서 0°·45°·90°를 각각 3회 측정합니다. 먼저 0° 한 번으로
부호·배치·레벨을 확인하고 조건 수를 늘립니다. 이후 2 m를 추가합니다.
이는 계획값이며 실제 측정 위치를 별도로 기록합니다. 음량은 조건 사이에 고정합니다.
각 take 전후에 재생 없는 3초 구간을 확보하고 배경소음 전용 녹음도 남깁니다.
재생·녹음 장치의 지연과 클럭 차이가 있으므로 파형으로 재생 시작을 정렬하고,
음성이 도착한 구간·배경 구간을 WAV 시간 기준으로 기록합니다.

### 녹음의 재생 구간과 레벨 검사

채널 매핑을 확인하기 전에도 `bearing inspect-recording`으로 재생 구간과 신호 수준을
검사할 수 있습니다. 기록 음량을 바꾸거나 채널을 섞지 않습니다. 아래 경로의 `<take>`,
`<session>`, `<run>`을 실제 폴더로 바꾸고 새 출력 폴더를 사용합니다.

```sh
bearing inspect-recording \
  --wav outputs/hardware_onboarding/<take>/recording.wav \
  --reference outputs/hardware_session/<session>/stimulus/1272-128104-0000_48k_mono_pad3s.wav \
  --reference-interval-s 3 8.855 --background-interval-s 15 25 \
  --output outputs/hardware_analysis/<run>
```

`3 8.855`는 이번 재생 파일의 발화 내용 구간입니다. 다른 음원을 사용하면 `stimulus.json`의
구간을 지정합니다. `15 25`는 30초 시험 녹음에서 재생이 끝난 뒤 조용했던 구간에만
사용합니다. 다른 take에서는 파형을 확인하고 실제 배경 구간을 지정합니다.
정렬된 재생 후보와 배경 구간이 겹치면 명령이 실패합니다.

이 검사는 300–3,500 Hz의 오프라인 Butterworth 필터와 10 ms RMS envelope의 Pearson
상관으로 대략적인 정렬 후보를 찾습니다. 표본 단위 전파 지연 측정·음성 VAD·매핑 검증이
아니며, 상관값은 교정된 신뢰도가 아닙니다. 기존 방위각 추정 대역 300–4,000 Hz와 별개인
취득 상태 검사입니다. 휴대폰·방의 응답과 클럭 차이 때문에 정렬 그림도 확인합니다.

출력은 `report.json`, 1-based USB 채널별 `channels.csv`, 정렬 근거 `alignment.npz`,
`inspection.png`와 코드·입력·산출물 해시를 담은 `run.json`입니다.
재생 내용 전체 구간에는 발화 내부의 쉼과 배경소음도 포함됩니다. 보고되는 대역 파워 대비는
`10*log10(재생 구간 파워 / 배경 구간 파워)`이며 분리된 음성 SNR이나 물리 SPL이 아닙니다.
이 단계는 방위각 정답이나 오차 점수를 만들지 않습니다.

## 4. WAV 오프라인 추정과 3D 재생

### 이번에 손으로 들고 녹음한 자료의 용도

2026-10-20의 두 파일은 사용자가 아이폰을 들고 대략 정면·왼쪽 앞에 둔 **동작 확인용**입니다.
두 번째 파일의 정확한 각도는 측정되지 않았습니다. 사용자의 명시적 요청에 따라 이 두
파일은 **정량 교정과 정확도 평가에서 제외**합니다. 앞선 도착시간과 0°·45°를 비교한 해석도
교정 근거에서 제외하며 USB 채널 매핑을 확정하지 않습니다.
측정된 정답 방향·각도 오차·MAE·교정 통계를 생성하지 않습니다.
배치 설명과 화면용 위치는 추정기에 전달하지 않습니다.

### 기하 JSON과 명시적 가정

기하 파일에는 `name`, `xyz_m`, `usb_channels_one_based`, `evidence`, `evidence_status`를
기록합니다. `xyz_m`은 선택한 채널과 같은 순서의 중심 좌표 `[microphone, xyz]`이며 m 단위입니다.
채널 번호는 중복 없는 1-based WAV 채널 번호입니다. USB 번호 순서와 기하 순서를 함께 지정하며
원본 채널을 혼합하거나 자동 재배열하지 않습니다.

`uma16_v2_mic_numbered()`는 공식 매뉴얼 p.7 Figure 1의 **물리 MIC 번호**에 따른 좌표입니다.
기존 시뮬레이션의 `uma16_v2_documented()` 기하 순서는 변경하지 않습니다.
`USB n = MIC n` 대응을 가정한 파일의 `evidence_status`는 `provisional`이며, 현재 두 녹음에서
얻은 각도 일치나 도착시간은 그 가정을 검증한 교정 근거로 인정하지 않습니다.
이 가정으로 동작을 확인할 때만 `--allow-provisional-geometry`를 명시합니다.
이 옵션은 교정이나 실제 채널 대응 확인을 수행하지 않습니다.

### 원본 WAV의 PRA 방위각 추정

```sh
bearing estimate-recording \
  --wav outputs/hardware_onboarding/<take>/recording.wav \
  --geometry outputs/hardware_mapping/<geometry-run>/geometry.json \
  --allow-provisional-geometry \
  --interval-s 4.06 9.915 --background-interval-s 15 25 \
  --illustrative-azimuth-deg 45 --approx-distance-m 1 \
  --placement-description '왼쪽 앞 부근' --label '왼쪽 앞 부근 · 동작 확인' \
  --output outputs/hardware_bearing/<bearing-run>
```

구간은 각 녹음의 `inspect-recording` 결과를 확인한 뒤 지정합니다. 예시 구간은 해당 take에만
사용합니다. `--illustrative-azimuth-deg 45`는 왼쪽 앞이라는 설명을 **개략 그림으로 배치하는 값**이며
측정 각도·정답·교정 입력이 아닙니다. 화면에는 정확한 45° 비교선이나 각도 오차를 표시하지 않습니다.
방 치수를 측정하기 전에는 마이크 평면 z=0인 배열 로컬 공간만 표시합니다.

기본 방법은 `pra`이며 40 ms Hann, 20 ms hop, 2° 격자, 300–4,000 Hz, 단일 far-field 음원,
음속 343 m/s를 사용합니다. WAV의 실제 표본율을 읽고 모든 결과 시각은 윈도 중심입니다.
모든 프레임을 계산하고 선택한 배경 구간 대비 대역 파워가 기본 6 dB 이상인 프레임을
`energy_gate`로 표시합니다. 이는 VAD·음성 정답·교정된 음원 존재 확률이 아니며, 배경 구간과
분석 구간이 겹치면 명령이 실패합니다. 방향 추정에는 원본 다채널 프레임을 사용합니다.

출력은 `frames.csv`, 원시 `maps.npz`, 가정·입력 해시·설정을 담은 `manifest.json`,
코드·버전·산출물 해시를 담은 `run.json`, 별도의 청취용 `preview_mono.wav`입니다.
청취본만 선택된 한 채널을 peak 0.8로 정규화하며 원본과 수치 분석 입력은 바꾸지 않습니다.

### 저장된 결과의 3D 재생

```sh
bearing replay-recordings \
  --runs outputs/hardware_bearing/<front-run> outputs/hardware_bearing/<oblique-run> \
  --output outputs/hardware_replay/<replay-run>
```

생성된 `replay.html`을 브라우저로 엽니다. 외부 네트워크 없이 동작하며, 재생·일시정지·시간 이동·
속도 조절·녹음 선택을 지원합니다. 드래그/방향키로 시점을 돌리고 휠 또는 +/−로 확대합니다.
`녹음 소리 듣기`를 선택하면 청취본을 함께 재생합니다. 초기에는 소리가 꺼져 있습니다.
배열·아이폰 위치의 개략 표시·수평 추정선·시간별 추정값을 보여주며, 에너지 기준 미달에서는
추정선을 숨깁니다. 추정선 길이는 표시용이고 거리나 고도를 추정하지 않습니다.
`bearing_tracks.png`는 두 녹음의 추정값·에너지 기준을 적용한 SRP map 요약입니다.
이 단계에는 측정된 정답이나 정확도 점수가 없습니다.
재생 명령은 CSV와 저장된 SRP peak의 일치 및 시간 순서를 검증한 뒤 결과만 그립니다.

## 5. 측정한 고정 배치의 sim-to-real 비교

별도의 반복 평가 단계를 생략하고 자체 음원 한 개·고정 배치 한 곳의 실측/시뮬레이션
한 쌍부터 시작할 수 있습니다. 이 비교에 필요한 새 녹음·위치 측정은 비교 단계에
포함합니다. 2026-10-20 사용자 변경사항인 YouTube 영상 전 구간 사용, 앞뒤 2초 패딩,
방 좌표 측정과 진행 절차는 [자체 음원 sim-to-real 안내](hardware_sim_to_real.md)를 따릅니다.
기존 LibriSpeech 재현 실험과 이전 녹음의 용도는 변경하지 않습니다.

자체 WAV·실제 배열/스피커 방 좌표의 신호 생성은 `bearing simulate-measured`로 제공합니다.
기하 회전·입력 정책·흡음 가정과 출력은 [자체 음원 안내](hardware_sim_to_real.md#실제-위치를-입력하는-시뮬레이션)를
따릅니다. 새 녹음·별도 배경·측정 기록·시뮬레이션 폴더는
`bearing compare-fixed-recordings`로 연결합니다. 명령과 필수 측정 기록 필드는
[통합 비교 절차](hardware_sim_to_real.md#측정-기록에-연결한-실측시뮬레이션-비교)에 있습니다.
새 결과는 `reference_active` 표시와 측정 기준 정답을 가지며, 기존 handheld take의
정량 교정·정확도 평가 제외 방침은 유지합니다.

같은 재생 WAV·USB 순서에 맞춘 기하·실측 배치·표본율·윈도·hop·대역·격자·PRA 방법을
사용합니다. 방 치수·흡음 설정과 그 근거를 보관합니다. 현재 측정 배치의 image-source
모델에는 난수를 사용하지 않습니다(난수 실험의 계획 seed는 1729).
반사·잔향을 맞추지 못한 조건은 가정으로 표시합니다. 방음계 측정 없는 dBFS를 SPL로
해석하지 않고, 실측 잡음·잔향을 독립 센서 잡음만으로 맞췄다고 가정하지 않습니다.

| 비교 수준 | 기록할 값 |
|---|---|
| 신호 | 배경 구간의 채널별 RMS dBFS·PSD, 음성 구간 PSD, 전역 재생 지연을 정렬한 채널 간 TDOA |
| 추정 | 원본 활성 구간의 원형 각도 MAE·중앙값·p95, 고정 음원에 대한 원형 분산·인접 추정 변화 |
| 실패 | 원본 활성 구간에서 원형 오차 >15°인 비율. 무효 입력은 실패하고 약한 정렬은 각도 요약을 null로 보고 |

신호 비교에서 물리 음압 교정 없는 응답 차이는 결합된 재생·방·마이크 특성으로 해석합니다.
첫 실험은 이 전체 차이를 기록하고, 이후 잡음·반사·주파수 응답 등 큰 요인을 분리합니다.
중첩 프레임은 독립 반복으로 세지 않고 take 단위 요약과 반복 간 변동도 남깁니다.
원본 활성 표시는 원본 대역 파워가 peak보다 20 dB 이내인 프레임이며 VAD가 아닙니다.
방위각은 시간 평균 없이 모든 프레임에서 계산합니다. PSD/시간차는 신호 진단이고
주파수 대역별 방위각 실패 분석은 별도 후속 작업입니다.

비교 폴더의 `real`, `sim01` 등을 `replay-recordings --runs`에 지정하면 측정 음원 위치·
초록 정답 방향·보라 추정 방향·프레임 오차와 방 전체 보기를 제공합니다.
정확한 위치를 측정하지 않은 이전 재생 결과에는 이 정답과 오차를 추가하지 않습니다.
