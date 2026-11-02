# 실측 작업

현재 배치·수집 자료는 [데이터 README](../data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/README.md)에,
수치·시각화는 [분석 README](../results/realworld/kaist-e3-cs-2nd-room0/2026-10-24_srp-phat_distance-obstacle-comparison/README.md)에 있습니다.
이 문서는 새 녹음의 취득·기록과 오프라인 분석 절차를 다룹니다.

## 높이 민감도 실측

높이 변화의 첫 측정은 [9 take 실측 절차](guides/height_capture.md)를 따릅니다.
기존 UMA16v2·iPhone 16과 같은 방에서 장애물 없이 시작하며, 계획과 실제
측정값은 구분해 기록합니다.

## 취득

UMA16의 마이크 면을 위로 수평 고정합니다. 정면은 USB 연결부 반대쪽이고,
배열 로컬 +x가 정면, +y가 왼쪽, +z가 위입니다. 방 좌표·배열 중심과 yaw·스피커 구멍 위치를 m/°로 기록합니다.
거리만으로 각도를 보정하거나 추정값에 맞춰 정답을 바꾸지 않습니다.

```sh
.venv/bin/python scripts/record_microphone.py --list
.venv/bin/python scripts/record_microphone.py \
  --device UMA16 --channels 16 --rate 48000 --seconds 15 \
  --countdown 5 --wait-for-enter --playback \
  --output outputs/recordings/2026-10-27_kaist-e3-cs-2nd-room0_corner-open-2m_take02
```

Enter → 5초 카운트다운 → **녹음 시작 표시 후 음원을 한 번 재생**합니다.
출력은 원래 USB 채널 순서의 `recording.wav`, 당시 설정·레벨의 `report.json`,
정규화 청취본, 자동 파형입니다. 수치 입력은 원본 WAV입니다.
같은 폴더를 재사용하지 않습니다. `--background`는 별도 배경만 취득할 때 선택합니다.
기존 실험의 추가 배경은 수집하지 않았으므로 새로 측정한 것으로 표시하지 않습니다.

## 기록과 데이터셋

`data/realworld/<site>/<수집일>_<녹음장치>-<음원장치>/dataset.json`을 기준으로
음원 선택·단위·조건·원본 SHA-256을 관리합니다. 같은 위치의 README에는 수집 출처와 사양을 씁니다.
반복 취득은 새 take ID를 쓰고, 기존 원본을 덮어쓰지 않습니다.
채널 대응은 확인한 `calibration/geometry.json`을 재사용하며 같은 장치·펌웨어·원본 채널 경로의
단순 USB 재연결마다 16개를 다시 검사하지 않습니다. 배열의 이동·회전은 방 안 pose에 기록합니다.

초기 채널 대응은 각 물리 마이크에 가까이 놓은 음원으로 독립 확인했습니다.
이는 감도·위상 교정과 구별합니다. 근거와 원본은 해당 데이터의 `calibration/`, `raw/channel_probes/`에 있습니다.
측정하지 않은 값은 null로 두며, 대략적인 구석 각도와 handheld take를 정확도 정답으로 쓰지 않습니다.

## 분석과 보관

PRA SRP-PHAT, Hann 40 ms / hop 20 ms / 2° 격자 / 300–4,000 Hz가 현재 기본값입니다.
수평 방위각만 계산하며 결과 시각은 프레임 중심입니다. 별도 선택 없이 시간 평활화를 적용하지 않습니다.
`baseline`은 기존 custom 구현을 명시적으로 선택하는 이름입니다.

`analyze-recorded-dataset`은 원본과 확인된 기하를 사용하고 원본 음원의 거친 정렬·활성 표시는
오프라인 평가에만 씁니다. 위치·정답 각도는 추정기에 입력하지 않습니다.
`plot-recorded-dataset`과 `replay-recordings`는 저장 결과를 읽어 추정을 재계산하지 않습니다.
모든 재현 명령은 [분석 README](../results/realworld/kaist-e3-cs-2nd-room0/2026-10-24_srp-phat_distance-obstacle-comparison/README.md)에 있습니다.

새 결과도 저장된 결과와 같은 폴더·파일 형식입니다.
`--purpose '분석 목적'`을 지정하면 입력 데이터 ID·버전·경로·해시와 분석일·작업·목적이 결과 기록에 남습니다.
검토 후 폴더를 `results/realworld/<site>/<분석일>_<작업>_<목적>/`에 옮기고,
그 안의 README에 입력 데이터 링크·설정·해석·재현 명령을 적습니다. 분석일은 폴더 정리일과 구별합니다.

## 주파수 대역을 바꿔 score map 비교하기

`analyze-recorded-dataset --band-hz LOW_HZ HIGH_HZ`는 지정한 대역 하나만 계산합니다.
생략하면 기존 300–4,000 / 300–1,000 / 1,000–2,000 / 2,000–4,000 Hz 네 대역을 계산합니다.
제한하는 것은 PRA SRP-PHAT에 합산할 FFT 주파수 bin입니다. 원본 WAV는 수정하지 않습니다.
음원 정렬·활성 프레임 선택은 300–4,000 Hz 기준을 유지하므로 대역별로 같은 시점을 비교합니다.

```sh
.venv/bin/bearing analyze-recorded-dataset \
  --dataset data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16 \
  --band-hz 300 2000 \
  --compare-analysis-run results/realworld/kaist-e3-cs-2nd-room0/2026-10-24_srp-phat_distance-obstacle-comparison \
  --purpose 'Compare 300-2000 Hz with 300-4000 Hz on identical recorded frames' \
  --output outputs/realworld-band-analysis/2026-10-27_kaist-room0_srp-phat_300-2000Hz_run01
```

`--compare-analysis-run`을 지정하면 입력 데이터·프레임 시각·각도 격자·활성 마스크가 같은 저장 결과와 비교합니다.
출력은 `recorded_conditions/<조건>/300-2000Hz/`, `figures/srp_phat_azimuth_score_maps.png`,
좌우 비교 그림 `figures/srp_phat_frequency_band_comparison.png`입니다.
그림은 프레임 내 최솟값·최댓값으로 0–1 정규화하며, 색은 확률·신뢰도·절대 에너지를 뜻하지 않습니다.
원래 SRP 점수는 각 대역 폴더의 `azimuth_candidate_score_maps.npz`에 보관합니다.

300–3,000 Hz도 같은 명령에서 `--band-hz 300 3000`으로 지정하고 새 출력 폴더명을 사용합니다.
완료한 8조건의 결과는 [300–3,000 Hz 비교 분석](../results/realworld/kaist-e3-cs-2nd-room0/2026-10-27_srp-phat_300-3000Hz_comparison/README.md)에 있습니다.
