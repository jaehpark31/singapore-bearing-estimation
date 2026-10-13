> Historical research record. Paths and commands below refer to the original dated workspace; use the current experiment catalog and guides to execute this repository.

# UMA-8 v2 하드웨어 근거와 미확인 항목

확인일: 2026-09-29. 시뮬레이션에서 ‘실물 사양’이라고 부를 수 있는 범위를 고정하기 위한 기록이다.

| 항목 | 확인된 내용 | 근거/상태 |
|---|---|---|
| 제품 | miniDSP UMA-8 USB mic array V2.0 | [제조사 제품 페이지](https://www.minidsp.com/products/usb-audio-interface/uma-8-microphone-array) |
| 설치 마이크 | Knowles SPH1668LM4H MEMS **7개**, 원형 배치 | [제품 브리프](https://www.minidsp.com/images/documents/Product%20Brief-UMA-8%20v2.pdf), [제품 페이지](https://www.minidsp.com/products/usb-audio-interface/uma-8-microphone-array) |
| 마이크 소자 공칭 음향 사양 | 제조사 제품 브리프: 무지향 수음, SNR 65 dB, 120 dB SPL에서 왜율 1.6%. 이는 **소자/제품 표기 사양**이며 배열 설치 상태의 방향 정확도나 Go1 장착 소음 수치가 아님 | [제품 브리프](https://www.minidsp.com/images/documents/Product%20Brief-UMA-8%20v2.pdf) p.2 |
| 중앙 | 미실장 **MIC#8 예비 PDM 포트**. 따라서 중심에 설치 마이크가 있다는 가정은 금지 | [제품 브리프](https://www.minidsp.com/images/documents/Product%20Brief-UMA-8%20v2.pdf) p.2 |
| USB 입력 | RAW 펌웨어에서 8입력 중 설치 마이크 신호 7개+예비 포트 1개; 기본 DSP 펌웨어에서는 처리 모노를 2채널에 복제 | [사용자 매뉴얼](https://www.minidsp.com/images/documents/UMA-8%20v2%20User%20manual.pdf) pp.15–16 |
| 예비 USB 채널 번호 | **미확인**. ‘MIC#8’이라는 PCB 포트 표기와 USB 8번 채널을 동일시할 근거 없음 | 매뉴얼에 USB 채널 매핑표 없음 |
| 표본화 | 24 bit, 최대 48 kHz. 공식 브리프: 11/16/32/44.1/48 kHz | [제품 브리프](https://www.minidsp.com/images/documents/Product%20Brief-UMA-8%20v2.pdf) p.2 |
| 크기 | 원형 보드 지름 90 mm. LED 링 포함 높이 20 mm, 미포함 14 mm | [제품 브리프](https://www.minidsp.com/images/documents/Product%20Brief-UMA-8%20v2.pdf) p.2 |
| 연결 | USB Audio Class 2. Linux ALSA/macOS 무드라이버, Windows ASIO | [제품 브리프](https://www.minidsp.com/images/documents/Product%20Brief-UMA-8%20v2.pdf) |
| RAW 신호 처리 | RAW와 내장 DSP beamforming/잡음 억제/AEC는 별도 펌웨어 모드. RAW에는 DSP 모드의 디지털 이득 없음 | [사용자 매뉴얼](https://www.minidsp.com/images/documents/UMA-8%20v2%20User%20manual.pdf) pp.15–16 |
| 정확한 음향 포트 좌표·반경·마이크 순서 | **공식 공개 수치 없음**. 보드 반경 45 mm를 음향 포트 반경으로 쓰지 않음 | v2 브리프·매뉴얼·제품 페이지 확인 |
| 가격·재고 | 제조사 표시가 USD 105, 재고 있음(확인 시점) | [제조사 제품 페이지](https://www.minidsp.com/products/usb-audio-interface/uma-8-microphone-array) |

2017년 [제조사 포럼의 UMA-8 DWG 첨부](https://www.minidsp.com/community/threads/mic-distances-pcb-schema.13366/)는 v2 개정판이라는 근거가 없어 좌표의 정답으로 사용하지 않는다. 2018년 논문의 ‘원주 반경 약 43 mm’ 역시 현재 판매 중인 v2의 제조사 보증 좌표가 아니므로, 쓴다면 `uma8_proxy`의 가정값 중 하나로 기록한다.

## 제조사에 확인할 항목

1. 현재 판매되는 UMA-8 v2의 PCB revision과 그 revision의 CAD/실장도.
2. 설치된 7개 **음향 포트 중심**의 3D 좌표(mm), 원점·전방·회전 방향·보드면 기준, 위치 공차.
3. PCB MIC# 레이블과 RAW USB 채널 1–8의 일대일 대응, 예비 입력의 USB 채널 번호와 그 채널의 출력 상태.
4. 7개 RAW 채널의 공통 샘플 클록/정렬, 고정 지연·위상·필터·PDM→PCM 처리와 캘리브레이션 자료.
5. 현재 RAW 펌웨어의 제공 위치/버전, Linux에서 7개 유효 채널 동시 수집 절차, 모드 전환 방법.
6. 케이스 장착 시 권장 마이크 방향과 음향 포트/응답 변화 자료.

이 정보가 없더라도 `uma8_proxy`로 반경·각도·위치 오차를 변화시키는 **민감도 실험은 가능**하다. 하지만 그 결과를 ‘실물 UMA-8 v2의 예상 정확도’로 확정해서는 안 된다.
