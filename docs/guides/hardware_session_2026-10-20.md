# 2026-10-20 실물 마이크 실험 기록

실험 장소의 현재 이름은 **kaist-e3-cs-2nd-room0**입니다. 수집 후 사용자가 지정한 이름이며
원래 수집 좌표·조건·채널 매핑·녹음 바이트를 변경하지 않았습니다.

이 문서는 **10/20 수집 종료 당시** 상태입니다. 10/24 사용자 요청으로 분석을 재개했고,
최신 상태는 [분석 보고서](hardware_analysis_2026-10-24.md), 데이터 위치는
[작업 공간 안내](../workspace.md)를 기준으로 합니다. 아래 과거 경로는 호환 링크로 유지합니다.

최종 자체 음원 실험 **8조건·각 1회 수집 완료**. 중앙 정면 1 m 조건만 기존 분석과
시뮬레이션 비교를 완료했고, 추가 7조건은 **사용자의 명시적 요청까지 분석 보류**입니다.
이번 정리는 파일 존재·녹음 메타데이터·기존 결과만 대조했습니다. 새 음원 분석,
파형 검토, 방위각 계산, 시뮬레이션은 실행하지 않았습니다.

## 오늘 수행한 작업

- `dev/microphone-hardware` 개발 브랜치에서 실물 UMA16v2 취득·분석 경로를 준비했습니다.
- 새 추정의 기본값은 pyroomacoustics SRP-PHAT(`pra`)으로 정리했습니다.
  기존 custom 구현은 `baseline`으로 명시적으로 선택합니다.
- 터미널에서 Enter → 5초 카운트다운 → 녹음 시작을 확인하고 수동 재생하도록
  녹음기를 준비했습니다. 저장 경로와 UTC/KST 요청 시각을 실제 실행에 연결했습니다.
- 초기 장치 확인과 LibriSpeech 재생 시험, 16개 근접 위치의 채널 매핑 확인을 수행했습니다.
- 이후 사용자 제공 자체 음원으로 전환하고 재생 WAV·전처리·해시를 고정했습니다.
- 방 치수·배열 위치·방향·스피커 높이를 기록했습니다.
- 중앙 1 m 고정 배치에서 실측·별도 배경·직접음/가정 반사 시뮬레이션 비교와
  시간별 수평 방위각의 3D 재생 화면을 만들었습니다.
- 이후 중앙 거리·장애물·구석 배치로 확장하여 7조건을 추가 수집했습니다.
  이 단계의 추가 배경 녹음은 사용자 요청으로 모두 생략했습니다.

## 공통 셋업

| 항목 | 설정 |
|---|---|
| 방 | 가로 x 3.35 × 깊이 y 7.00 × 높이 z 2.50 m |
| 마이크 | UMA16v2, 4×4 배열, 마이크 간격 42 mm, 수평·마이크 면 위 |
| 배열 정면 | USB 연결부 반대쪽 |
| 재생 장치 | iPhone 16 내장 스피커, 하단 스피커 구멍을 위치 기준으로 사용 |
| 마이크 면 / 스피커 구멍 높이 | 바닥에서 0.45 m |
| 음원 | 사용자 제공 YouTube 영상 전체에서 준비한 동일 WAV |
| 재생 WAV | 48 kHz mono, 원본 내용 약 7.637초 + 앞뒤 각 2초 무음 = 약 11.637초 |
| 본 실험 취득 | 조건별 15초, 16채널, 48 kHz, PCM 24-bit, 원래 USB 채널 순서 |
| 재생 | 녹음 시작 표시 후 WAV 한 번, 조건 사이 음량·폰 방향 유지 지침 |
| 음량 | 세션에서 약 70%로 보고됨; 각 take의 실제 설정은 별도로 검증하지 않음 |
| 좌표·각도 | 사용자 보고와 배치 설명에 근거; 측정 불확실성은 정량화하지 않음 |

실제 재생 파일:
[playback_48k_mono_pad2s.wav](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/raw/stimuli/custom/playback_48k_mono_pad2s.wav).
원본 선택·변환·해시는 같은 폴더의
[stimulus.json](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/raw/stimuli/custom/stimulus.json)에 있습니다.
이후 시뮬레이션도 이 WAV를 사용하며 다시 정규화하거나 반복·절단하지 않습니다.

## 최종 실험·데이터 목록

아래 8조건 모두 `recording.wav`, `report.json`, `preview_mono_normalized.wav`,
`waveforms.png`의 저장 존재를 확인했습니다. 본 실험 음원 녹음은 합계 120초입니다.
자동 저장 파형·청취본의 존재가 분석 완료를 의미하지는 않습니다.

| 조건 | 배치 | 마이크–스피커 | 마이크–판 / 판–스피커 | 저장 폴더 | 분석 상태 |
|---|---|---|---|---|---|
| 1-a | 중앙, 가림 없음 | 1 m | — | [custom-front-1m-001](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/raw/recordings/center_open_d1m_take01) | 기존 분석·sim-to-real·3D 완료 |
| 1-b | 중앙, 가림 없음 | 2 m | — | [custom-front-2m-001](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/raw/recordings/center_open_d2m_take01) | 미분석 |
| 2-b | 중앙, 아크릴판 | 2 m | 1 m / 1 m | [custom-obstacle-2m-001](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/raw/recordings/center_panel_d2m_panel1m_take01) | 미분석 |
| 2-a | 중앙, 아크릴판 | 3 m | 1 m / 2 m | [custom-obstacle-3m-001](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/raw/recordings/center_panel_d3m_panel1m_take01) | 미분석 |
| 3-a | 구석, 가림 없음 | 1 m | — | [custom-corner-1m-001](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/raw/recordings/corner_open_d1m_take01) | 미분석 |
| 3-b | 구석, 가림 없음 | 2 m | — | [custom-corner-2m-001](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/raw/recordings/corner_open_d2m_take01) | 미분석 |
| 3-c | 구석, 아크릴판 | 2 m | 1 m / 1 m | [custom-corner-obstacle-2m-001](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/raw/recordings/corner_panel_d2m_panel1m_take01) | 미분석 |
| 3-d | 구석, 아크릴판 | 4 m | 3 m / 1 m | [custom-corner-obstacle-4m-001](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/raw/recordings/corner_panel_d4m_panel3m_take01) | 미분석 |

수집 순서는 1-a → 1-b → 2-b → 2-a → 3-a → 3-b → 3-c → 3-d였습니다.
시각은 `inventory.json`에 저장한 KST 호스트 녹음 요청 시각을 참고합니다.
이 시각은 첫 오디오 표본 또는 아이폰 실제 재생 시작 시각이 아닙니다.

### 중앙 배치

- 배열 중심 (1.675, 3.50, 0.45) m, 정면 +깊이, 방 +x 기준 yaw 90°.
- 스피커는 배열 정면: 거리 1/2/3 m에 각각 y=4.50/5.50/6.50 m,
  x=1.675 m, z=0.45 m이며 배열을 향합니다.
- 중앙 장애물은 폭 중앙 x=1.675 m, 깊이 y=4.50 m로 두 조건 모두 동일합니다.
- 판은 폭 1.80 × 높이 1.00 m 아크릴판을 바닥에 세우고 넓은 면이
  마이크–스피커 직선을 수직으로 가로막게 했습니다. 두께는 무시 지침이며 실측값은 없습니다.

### 구석 배치

- 배열 중심은 x=3.35 m 벽에서 약 0.30 m, y=0.30 m:
  약 (3.05, 0.30, 0.45) m입니다.
- 이전 +깊이 정면에서 왼쪽 45° 회전, 명목 room yaw 135°.
- 스피커는 회전한 새 정면 직선 위에 놓고 배열을 향합니다.
- 3-c의 판은 배열 앞 1 m, 3-d의 판은 배열 앞 3 m로 옮깁니다.
  판 크기·재질·바닥에서 세우는 방식·직선에 수직인 방향은 유지합니다.

| 조건 | 설명에서 유도한 스피커 xyz (m) | 판 폭 중앙 xy (m) |
|---|---|---|
| 3-a | (2.343, 1.007, 0.45) | 없음 |
| 3-b | (1.636, 1.714, 0.45) | 없음 |
| 3-c | (1.636, 1.714, 0.45) | (2.343, 1.007) |
| 3-d | (0.222, 3.128, 0.45) | (0.929, 2.421) |

구석 좌표는 대략적인 벽 간격·회전·거리 설명에서 **유도한 명목 좌표**입니다.
스피커/판의 방 좌표를 독립 측정한 값이나 정확한 방위각 정답으로 취급하지 않습니다.
최종 조건의 수집 완료는 사용자 보고에 근거하며 실물 배치를 별도 관찰하지 않았습니다.

### 변경·취소된 계획

- 2-a의 원래 1 m 음원 계획은 최종 3 m로 변경했습니다.
- 2-a의 판 깊이 4.00 m 표기는 사용자 확인 후 4.50 m 유지로 대체했습니다.
- 구석의 초기 배열 (3.30, 0.50) / 스피커 (2.60, 0.70) m는 최종 배치로 대체했습니다.
- 3-d의 1 m 및 1.5 m 음원 계획은 최종 4 m로 대체했습니다.
  해당 취소 조건의 녹음 폴더는 없으며, 수집한 조건으로 세지 않았습니다.
- 따라서 최종 3-d에는 앞서 말한 ‘판을 마이크 앞 1 m에 고정’ 조건이 적용되지 않습니다.

## 별도 수집 자료

| 자료 | 수량 | 용도·상태 |
|---|---|---|
| 중앙 1 m 별도 배경 | 15초 1개 | 기존 분석에 사용. 이후 조건의 별도 배경은 수집하지 않음 |
| 근접 채널 매핑 probe | 물리 MIC 16곳, WAV 16개 | 검토 및 채널 대응 확정 완료 |
| 초기 onboarding | WAV 3개 | 10초 연결 시험 1개 + 30초 handheld 재생 시험 2개 |

배경 원본:
[hardware_background/custom-front-1m-001](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/raw/background/center_take01).
2 m 배경 폴더는 비어 있으므로 배경 데이터로 세지 않습니다.

확정 매핑은 **USB n = 물리 MIC n**입니다.
[확정 geometry.json](../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/calibration/geometry.json)에
검토 근거를 보관했습니다. MIC16은 남은 음성 일부 구간을 검토하여 채널 식별에만 사용했습니다.
이는 감도·위상 교정이나 방향 추정 정확도 검증과는 구별됩니다.
같은 장치·펌웨어·원본 채널 경로라면 단순 USB 재연결마다 16개를 다시 검사하지 않습니다.

초기 handheld 두 파일 `20261020T071332.501713Z`, `20261020T072922.565089Z`에는
재생 구간 검사·PRA 추정·정성 3D 재생 결과가 있습니다. 정확한 배치 각도를 측정하지 않아
계속 **정량 교정과 정확도 평가에서 제외**합니다. 약 45° 설명을 정답으로 쓰지 않습니다.

## 이미 완료된 분석: 1-a만

다음 수치는 기존 저장 결과를 옮긴 것이며 이번 정리에서 재계산하지 않았습니다.

- PRA SRP-PHAT, Hann 40 ms / hop 20 ms / 격자 2° / 대역 300–4,000 Hz.
- 수평 방위각을 프레임별로 계산했고 방위각 시간 평균·시간 평활화는 적용하지 않았습니다.
- 전체 380프레임, 원본 음원 파워가 peak −20 dB 이내인 활성 218프레임에서 평가했습니다.
  이 활성 표시는 오프라인 원본 기준이며 음성 VAD나 추정기 입력이 아닙니다.

| 사례 | 활성 구간 MAE | 오차 p95 | 오차 >15° 비율 |
|---|---|---|---|
| 중앙 1 m 실측 | 약 2.30° | 4° | 0% |
| 같은 배치 직접음 시뮬레이션 | 0° | 0° | 0% |
| 같은 배치 가정 반사 시뮬레이션 | 0° | 0° | 0% |

이 결과는 고정 배치 한 번의 시험입니다. 겹치는 프레임은 독립 반복이 아니며,
배치의 측정 불확실성도 정량화하지 않았습니다. 전체 조건의 성능을 대표하지 않습니다.

신호 수준에서는 PSD·별도 배경·USB1 기준 GCC-PHAT 채널 간 시간차를 진단했습니다.
반사 모델은 균일 에너지 흡음률 0.4, image-source 8차를 가정했습니다.
실제 RT60·휴대폰/마이크 주파수 응답·소음을 맞춘 모델이 아니며,
스피커·방·소음·마이크 각 요소의 영향을 따로 분리한 결과도 아닙니다.
주파수 대역별 방위각 실패 분석, 이동 음원·지연 평가는 아직 수행하지 않았습니다.

- 최종 기존 비교: [20261020-custom-front-pair-003](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/prior_pilot_2026-10-20/fixed_pose_sim_to_real_comparison).
- 3D 재생: [replay.html](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/prior_pilot_2026-10-20/fixed_front_1m_azimuth_playback.html).
- 기존 완료 기록: [notes.md](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/prior_pilot_2026-10-20/completion_notes.md).
- 기존 구현 검증 기록: [hardware_validation/20261020-fixed-comparison-001](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/validation/pilot_code_and_browser_checks_2026-10-20.json).
  당시 테스트 36개·스타일·빌드·브라우저 확인 통과 기록이며 이번 정리에서 재실행하지 않았습니다.
- 비교 폴더의 `pair-001/002/003`은 같은 take의 분석 개정본이며 서로 다른 실측 반복이 아닙니다.

## 분석 대기·최종 기록

**1-b, 2-b, 2-a, 3-a, 3-b, 3-c, 3-d의 7조건은 모두 미분석**입니다.
재생 구간 정렬·입력 품질·주파수 특성·방위각·오차·실패율·시뮬레이션 비교는
사용자가 따로 분석을 요청한 후 진행합니다. 녹음기의 자동 진단 파일은 보존합니다.

최종 수집 상태와 메타데이터:
[collection_plan.json](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/provenance/final_collection_plan.json),
[inventory.json](../../reference_results/realworld/kaist-e3-cs-2nd-room0/2026-10-20/2026-10-24_srp-phat-analysis/provenance/collection_inventory.json).
취득 명령과 조건별 절차는 [hardware_collection.md](hardware_collection.md)에 있습니다.
