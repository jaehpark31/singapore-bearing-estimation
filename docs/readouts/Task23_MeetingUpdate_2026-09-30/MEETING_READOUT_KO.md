> Historical research record. Paths and commands below refer to the original dated workspace; use the current experiment catalog and guides to execute this repository.

# Task 2.3 내부 미팅: 이번 재계산의 발표용 해설

## 한 장으로 전할 결론

이번 실험은 **실제 LibriSpeech 음성을 가상의 3D 방과 이동 경로에 놓고**, 7채널 UMA-8 v2 **가정 배열**과 문서화된 UMA-16 v2 배열에서 2D 방위각을 추정한 파일럿이다. 같은 다채널 음성 프레임에 기존 GCC-PHAT 기반 SRP와 `pyroomacoustics.doa.SRP`를 각각 적용했다. 20·30 dB의 쉬운 잡음 조건에서 오차가 줄어드는 경향을 확인했고, L자형 방의 3초 이동 예시와 실제 계산한 SRP 지도를 만들었다. **UMA-8 v2의 실제 마이크 좌표 및 채널 매핑, 장치 지연, 실환경 성능은 아직 검증하지 않았다.**

## 발표 흐름 제안

1. **목표**: 카트 탑재(B1), Go1 고정 탑재(B2) 모두에서 움직이는 음성원의 상대 방위각을 지속 추정한다. 초점은 한 화자의 방위각이다. 동시 화자는 이번 발표의 깊은 분석 범위에서 제외한다.
2. **입력**: LibriSpeech는 오디오북 낭독으로 만든 약 1000시간 규모의 16 kHz 영어 음성 코퍼스다. 이번에는 `dev-clean`에서 확인된 8명 화자의 발화 1개씩을 택했고, 정적 비교에서는 각 발화의 앞 2초를 48 kHz로 리샘플했다. 따라서 언어·발성·현장 잡음의 대표 표본으로 해석할 수 없다. [OpenSLR 공식 자료](https://www.openslr.org/12/)
3. **공간·잡음**: `pyroomacoustics`로 3D shoebox 두 조건과 L자형 다각형 방의 반사 응답(RIR)을 만들었다. 원 음성을 RIR과 합성하고 목표 SNR의 잡음을 추가했다. 정적 비교는 5/20/30 dB 백색 잡음, L자형 이동 예시는 20 dB다.
4. **방향 계산**: 두 알고리즘 모두 48 kHz, 40 ms 창, 20 ms hop, 300–4000 Hz 대역, 2° 수평 방위각 격자를 쓴다. 기존 구현은 마이크 쌍의 GCC-PHAT를 역 FFT하여 후보 방향 지연 위치의 값을 합한다. 추가 구현은 `pyroomacoustics.doa.SRP`의 내장 주파수 영역 PHAT 지도를 만들고 최대값 위치를 고른다. 같은 프레임을 입력으로 사용했으나 점수의 절댓값은 알고리즘 간 비교하지 않는다. [pyroomacoustics SRP 문서](https://pyroomacoustics.readthedocs.io/en/stable/pyroomacoustics.doa.srp.html)
5. **실험 결과**: `figures/bearing_error_vs_snr.png`, `figures/table_bearing_error.png`, `figures/srp_map_paired_real_frame.png`, `figures/L_room_srp_azimuth_time.png` 순서로 제시. 정적 조건 4개(방 2 × 음원 위치 2)의 화자별 MAE 평균을 다시 평균하면, UMA-8 가정 배열의 `pyroomacoustics` SRP는 5/20/30 dB에서 각각 **27.2°/10.2°/3.8°**다. 기존 구현은 **27.3°/10.3°/3.9°**다. UMA-16은 각각 내장 **11.8°/3.7°/2.5°**, 기존 **11.6°/3.6°/2.4°**다. 이는 8명, 정해진 네 장면의 서술 통계이며 신뢰구간이나 실제 장비 성능은 아니다.
6. **L자형 이동 예시**: 정지한 마이크 중심 `(2.6, 1.6, 0.65) m`와 3점으로 정의한 이동 음원을 3초간 놓고, 25 ms마다 RIR 121개를 다시 구했다. 2차 반사, 흡음계수 0.35, 20 dB 백색 잡음. 활성 프레임 109개에서 기존/내장 SRP MAE는 **7.56°/7.57°**. `videos/L_room_simulation.gif`에는 3D 방, 배열, 경로, 직접음/바닥 반사 경로, 위에서 본 실제/추정 각도, 그 시점의 실제 SRP 지도가 보인다. `figures/L_room_srp_azimuth_time.png`는 전체 프레임의 방위각×시간 SRP 점수다. 한 발화·한 경로 예시이므로 성능 일반화에 사용하지 않는다.
7. **계산시간**: 정적 실험 전 프레임을 합친 프레임당 추정 코드 P95는 UMA-8 가정 배열에서 기존 **0.44 ms**, 내장 SRP **7.69 ms**; UMA-16에서는 기존 **1.90 ms**, 내장 SRP **24.81 ms**였다. 내장 SRP의 UMA-16 결과는 20 ms hop보다 느리다. 이는 FFT·지도·최대값 계산만 잰 수치이며 40 ms 관측창, 오디오 취득, VAD, USB, ROS, 자세 동기화와 RIR 계산은 빠져 있다. 따라서 **종단간 실시간성은 아직 검증되지 않았다.** 발표에는 `figures/table_estimator_latency.png`를 사용한다.

## 고정 음원 후속 보완

고정 음원·고정 배열을 둔 직사각형/L자형 방 각각에서 30 dB와 5 dB를 비교한 네 영상, 발표용 표, 원시 SRP 지도도 추가했다. 방마다 한 LibriSpeech 발화와 RIR을 고정하고 잡음 세기만 바꾼 짝 실험이다. 활성 프레임 MAE는 직사각형에서 **2.15°→17.36°**, L자형에서 **5.25°→26.24°**(30→5 dB). `figures/table_fixed_source_cases.png`, `videos/*_fixed_*.gif`, `FIXED_SOURCE_READOUT_KO.md`에 조건·해석이 있다. 각 행은 화자 한 명/발화 하나의 사례이며 방 간 차이를 방 형태 하나의 영향으로 해석하지 않는다.

**UMA-16 v2 동일 조건 재실험:** 직사각형 30/5 dB MAE **1.56°/6.51°**, L자형 30/5 dB **1.50°/14.17°**. `figures/table_fixed_source_array_comparison.png`, `videos/uma16_*_fixed_*.gif`, `UMA16_AND_TIME_MAPS_READOUT_KO.md`에서 확인한다. 두 배열은 채널 수와 기하가 함께 달라지며 실물 장치 검증은 아니다. `figures/srp_azimuth_time/`에는 주요 이동·고정·과거 B1/B2 장면의 방위각×시간 지도 16개와 고정 조건 비교 패널 2개를 추가했다.

## 기존 실험 용어의 간단한 설명

| 표기 | 뜻 |
|---|---|
| Dry / Reverb | 서로 다른 방 흡음·반사 설정. Dry는 흡음 0.70/최대 1차 반사로 **상대적으로 반사가 적은 방**이고, Reverb는 흡음 0.15/최대 3차 반사로 **더 강한 반사 방**이다. Dry도 완전 무반향이 아니며, RT60을 실측한 구분은 아니다. |
| White / Impulse | White는 각 채널에 추가한 연속적인 백색 잡음, Impulse는 드문 짧은 충격성 잡음(기존 코드에서 대략 채널당 초당 8회, 약 3 ms 폭)이다. 이번 새 5/20/30 dB 비교에는 White만 썼다. |
| SNR +5 / -5 dB | RIR 합성 뒤 음성/잡음 **평균 전력비**를 로그로 표시한 값. +5 dB는 음성이 잡음보다 약 3.16배 강하고, -5 dB는 약 0.316배다. 값이 클수록 쉬운 잡음 조건이다. 활성 음성 구간 전체에서 설정하므로 40 ms 개별 창의 SNR은 다를 수 있다. |
| 20 / 30 dB | 음성 전력이 잡음보다 각각 100배 / 1000배인 비교적 쉬운 조건. Cross3D 원문은 30 dB·T60 0.3 s를 유리한 SRP 지도 예로, 5 dB·T60 0.9 s를 어려운 예로 제시한다. 훈련 첫 20 epoch에 30 dB를 사용한 뒤 5–30 dB 범위로 확장했다. **이번 프로젝트가 Cross3D의 방·마이크·평가지표를 재현했다는 뜻은 아니다.** [Cross3D 저자 원문](https://arxiv.org/pdf/2006.09006) |

## 방법의 범위와 다음 결정

- **확인된 하드웨어 문서 사항**: 제조사 UMA-8 v2 자료는 원형 보드 직경 90 mm, 설치된 MEMS 7개와 중앙의 여분 PDM 포트 1개, 8채널 raw 모드 및 48 kHz 지원을 명시한다. 공개 자료만으로 7개 캡슐 중심의 정확한 좌표와 USB 채널 순서를 확정하지 못했다. 이번 36 mm 반경 정칠각형은 **가정**이며 제품의 정확한 배열이라고 발표하면 안 된다. [miniDSP 제품 브리프](https://www.minidsp.com/images/documents/Product%20Brief-UMA-8%20v2.pdf)
- **후보 비교 이미지**: `figures/table_microphone_candidates.png`에 UMA-8 v2, UMA-16 v2, UMIK-X의 형태·채널·제조사 표시가를 모았다. 현재 표시가는 각각 **USD 105 / 199 / 599부터**이며 배송·세금·설치 부품은 제외한다. 미팅에서 UMA-8 v2를 조건부 우선 후보로 논의할 수 있으나 아직 구매 결론은 아니다. [UMA-8 v2](https://www.minidsp.com/products/microphone-arrays/uma-8), [UMA-16 v2](https://www.minidsp.com/products/microphone-arrays/uma-16), [UMIK-X](https://www.minidsp.com/products/microphone-arrays/umik-x)
- **반사**: 방과 벽의 기하, 제한된 차수의 이미지 소스 반사는 `pyroomacoustics`가 계산한다. 영상의 보라색 꺾인 선은 그중 바닥 1차 반사 경로를 기하학적으로 표시한 것이다. L자형은 `Room.from_corners(...).extrude(3)`로 모델링했다. 간섭은 합성된 음파/잡음의 중첩 차원에서 존재하지만 별도 방해 화자나 공간적 간섭원 실험은 이번 추가 계산에 넣지 않았다. **회절, 로봇 본체 차폐·산란, 실제 마이크 응답과 동기 오차는 모델링하지 않았다.**
- **녹음 전 추가 시뮬레이션 계획**: (1) 교수님 미팅에서 실제 장치·설치 위치를 정한다. (2) UMA-8 실물 캡슐 중심과 채널 순서를 측정·검증한 뒤 기존 가정 배열을 교체하고 기하 민감도 재평가. (3) LibriSpeech 외 언어/발화 방식과 현장에 가까운 공간 잡음·기계 잡음, 표면별 흡음 및 다양한 이동 궤적을 시험. (4) B1/B2 모두에서 oracle 활성 표시 대신 실제 VAD, 자세 동기화, 오디오 I/O를 묶어 종단간 지연·오차를 측정. (5) 녹음 전에 가능한 결론은 **가정된 장치·방·잡음 모델 안에서의 상대 비교와 실패 조건**까지로 제한한다.

## 그래프 해석시 특히 주의할 점

- `srp_map_paired_real_frame.png`는 **실패 사례**다. 반사가 강한 방의 한 40 ms 프레임에서 두 방법 모두 10° 최대값을 고른 반면 실제 각도는 150°였다. 지도 전체의 모양을 보여주며, 한 프레임 최대값의 실패를 감추지 않기 위해 포함했다. 대표 성능은 조건 표의 화자 평균으로 본다.
- `L_room_srp_azimuth_time.png` 초반의 흔들리는 피크에는 음성 비활성 프레임이 섞여 있다. MAE 계산에는 oracle 활성 프레임만 사용했다. 아직 실제 VAD의 오류까지 포함한 추적 성능은 아니다.
- UMA-16과 UMA-8 사이의 차이는 채널 수뿐 아니라 배열 크기·모양의 차이도 함께 반영한다. 동일 비용/크기 제품의 우열이라고 해석하지 않는다.
