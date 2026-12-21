# Singapore bearing estimation

16채널 마이크 배열(UMA-16, 4 × 4)의 다채널 위상으로 음원의 **수평 방위각**을 추정하는 PhaseNet(LSTM ·
Transformer · Mamba) 파이프라인입니다. PFFDTD로 시뮬레이션한 방·열린 공간으로 학습하고 평가합니다.

```text
rir-dataset → render-rir → build-heatmaps → train-phase-net → scripts/compare_runs.py
```

## 설치

Linux, Python 3.12, NVIDIA GPU·CUDA, HDF5(serial), [uv](https://docs.astral.sh/uv/)가 필요합니다. 저장소 루트에서
가상환경 두 개를 만듭니다.

```sh
# 1) 프로젝트 환경 .venv: bearing 명령, PyTorch(ml), ruff(dev)
python3.12 -m venv .venv && source .venv/bin/activate
python -m pip install -c requirements.lock -e '.[dev,ml]'
git lfs install && git lfs pull

# 2) PFFDTD 환경 .tools/venv_pffdtd: render-rir가 이 Python과 빌드한 엔진으로 렌더합니다
git clone https://github.com/bsxfun/pffdtd.git .tools/pffdtd && git -C .tools/pffdtd checkout aa319f6
(cd .tools/pffdtd/c_cuda && make cpu && PATH=/usr/local/cuda/bin:$PATH \
  make gpu NVCCFLAGS="-I. -O3 -arch=sm_89 -x cu -I/usr/include/hdf5/serial/")   # sm_89 = RTX 4090
uv venv --python 3.12 .tools/venv_pffdtd
uv pip install --python .tools/venv_pffdtd/bin/python "numpy<2.3" scipy h5py numba psutil tqdm memory_profiler matplotlib resampy
```

모든 명령은 새 `outputs/<실험>/<run-id>/`에 쓰고, 옵션·코드 해시를 `run.json`에 남깁니다.

## 1. 데이터 처리

- 입력: `data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16`의 재생 자극음(유일한 음원), 16채널
  배경 녹음(잡음), 마이크 좌표. 자극음은 재배포 권리가 없어 외부에 공개·업로드하지 않습니다.
- 설정 `configs/rir_dataset_*.json`: 무작위 방(`pilot*`, 상자·패널 1–3개)과 열린 공간(`open*`, 6–12 m 음원 +
  장애물 1개). `*_extra*`는 학습 전용 추가분입니다.

```sh
RUNS="pilot:pilot-003 pilot_more:pilot-more-001 open_pilot:open-pilot-001 open_more:open-more-001
      pilot_extra:pilot-extra-001 open_extra:open-extra-001 pilot_extra2:pilot-extra2-001
      open_extra2:open-extra2-001"   # 이 순서가 클립 난수 순서를 정합니다
for pair in $RUNS; do
  bearing rir-dataset --config configs/rir_dataset_${pair%%:*}.json --output outputs/rir-dataset/${pair#*:}
  bearing render-rir --dataset outputs/rir-dataset/${pair#*:} --output outputs/rir-render/${pair#*:}
done
SIM=""; for pair in $RUNS; do SIM="$SIM --sim outputs/rir-dataset/${pair#*:} outputs/rir-render/${pair#*:}"; done
bearing build-heatmaps $SIM \
  --recorded data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16 --output outputs/heatmaps/train4x-phase-002
```

- `rir-dataset`: 장면을 뽑고 경로 클래스(`los`, `grazing`, `shadow`, `reflection_only`)를 붙입니다(`cases.csv`).
- `render-rir`: 음원마다 16채널 RIR을 계산합니다(`rir.npz`, 48 kHz, 4 kHz 대역; 열린 공간 2 kHz). GPU 필요.
- `build-heatmaps`: RIR ⊛ 자극음 + 배경 녹음(SNR 5–35 dB)으로 케이스마다 0.52 s 클립 32개를 만듭니다.
  `phase.npz`는 300–4000 Hz 149 bin × 마이크쌍 15개의 위상차와 레벨, `clips.csv`는 정답·경로 클래스·SRP-PHAT
  기준선(`srp_deg`)입니다. 위 빌드는 56,576 클립, 약 12 GB입니다(학습 중 호스트 메모리에 올라갑니다).

## 2. 학습

- **모델**(`estimators/phase_net.py`, 약 1 M 파라미터): 블록 3개가 시간·주파수 축을 번갈아 처리하고
  (`--arch lstm | transformer | mamba`), 직접음 위상차(DP-IPD)와 경로 클래스를 출력합니다.
- **손실·추정**: 정답 방향 평면파 위상차와의 MSE + 0.2 × 경로 클래스 CE. 방위는 평면파 템플릿(방위 2° ×
  고도 0–60°)과 가장 잘 맞는 방향입니다.
- **분할·증강**: 방·장면 단위로 `--train-sets`의 10 %씩 검증·시험, `--train-only-sets`는 전부 학습. D4 대칭과
  고역 제거, `--extra-augment`(블록 마스킹·마이크 위상 오차), `--class-target soft`(소프트 경로 클래스).

```sh
COMMON="--heatmaps outputs/heatmaps/train4x-phase-002
  --array-geometry data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/calibration/geometry.json
  --train-sets pilot-003 pilot-more-001 open-pilot-001 open-more-001
  --train-only-sets pilot-extra-001 open-extra-001 pilot-extra2-001 open-extra2-001 --batch-size 64"
bearing train-phase-net $COMMON --arch lstm --output outputs/phase-net/<lstm-run>
bearing train-phase-net $COMMON --arch transformer --micro-batch 32 --output outputs/phase-net/<transformer-run>
bearing train-phase-net $COMMON --arch mamba --class-target soft --extra-augment --compile \
  --output outputs/phase-net/<mamba-run>
```

60 epoch, AdamW(lr 1e-3, OneCycle), float16, 시드 0, 마지막 epoch 모델. `--micro-batch`는 그래디언트를 누적하고,
`--compile`은 `torch.compile`을 씁니다(C 컴파일러 필요).

## 3. 평가

학습이 끝나면 모든 클립을 예측해 출력 폴더에 씁니다: `predictions.csv`(클립별 정답, 네트워크 `cnn_deg`·SRP-PHAT
`srp_deg` 추정과 오차), `metrics.json`(세트·분할별 MAE, ≤ 5/10/20° 비율, 경로 클래스 정확도, 학습 하드웨어),
`history.csv`, `figures/`(학습 곡선, 오차 분포). 여러 모델은 케이스 단위로 비교합니다(처음 보는 방의
los/grazing/shadow, 열린 공간; 짝지은 bootstrap 95 % 구간).

```sh
python scripts/compare_runs.py outputs/<비교>/comparison.json "LSTM=outputs/phase-net/<lstm-run>" \
  "Mamba=outputs/phase-net/<mamba-run>"
```

## 4. 실시간 방위 추정 (UMA-16)

연결된 UMA-16에서 받은 소리를 학습과 같은 특징으로 바꿔 체크포인트로 방위를 냅니다. 녹음 파일(`--wav`)도 같은 블록
단위로 재생해 실시간과 같은 코드로 검증합니다.

```text
io/audio_stream.py      UMA-16 (48 kHz × 16, sounddevice) 또는 WAV → 20 ms 블록
estimators/streaming.py BearingStream.push(block) → 추정 0–1개
  StreamingFeatures     프레임이 들어올 때 한 번: 40 ms Hann rfft(300–4000 Hz) → 마이크별 단위 위상·빈 파워 → 링 버퍼(GPU)
                        창마다: 레벨 정규화 + 시간순 정렬만 (phase_features와 float16 반올림 이내로 같음, D4 TTA는 순열)
  ActivityGate          잡음 바닥(최근 10 s의 10 백분위) + 6 dB, 0.52 s 창의 ≥ 60 % 활성일 때만 추정
  PhaseNetEstimator     네트워크 → 평면파 템플릿 정합 방위 곡선 (estimators/phase_inference.py)
  Tracker               곡선의 지수 감쇠 누적(반감기 0.5 s) → 추적 방위
experiments/live_bearing.py  CLI: estimates.csv · summary.json · recording.wav(--save-audio)
```

```sh
python -m pip install -c requirements.lock -e '.[ml,live]'     # Ubuntu: sudo apt install libportaudio2
python scripts/smoke_phase_net.py <run>/model.pt --array-geometry <geometry.json>   # 체크포인트·스트리밍 특징 점검
bearing live-bearing --checkpoint <run>/model.pt --array-geometry <geometry.json> \
  --save-audio --output outputs/live-bearing/<run-id>                # Ctrl-C로 종료
bearing live-bearing ... --wav outputs/live-bearing/<run-id>/recording.wav --output outputs/live-bearing/<새 run-id>
python scripts/direction_check.py --checkpoint <run>/model.pt --array-geometry <geometry.json> \
  --background <배경 run> 0=<run> 90=<run> 180=<run> 270=<run>      # 알려진 방향으로 채널·축 확인
```

기본은 20 ms마다 추정합니다(`--update-s`). 추정 1회는 RTX 3070 Laptop에서 mamba 약 9–11 ms, lstm 약 3–5 ms이고,
`--tta`는 약 8배여서 20 ms 안에 들지 않습니다(그때는 늦은 창을 건너뜁니다). 방위는 배열 좌표계입니다: +x 정면(USB
반대쪽), +y 왼쪽, 반시계 방향. `estimates.csv`는 추정마다 원시 방위(`azimuth_deg`), 추적 방위(`tracked_deg`), 정합
점수, 활성 비율, 창의 활성 프레임 평균 레벨(`level_db`)과 잡음 바닥, 경로 클래스 확률, 지연을 적습니다.

`--viz`는 브라우저 창(`visualization/live_view.html`, Chrome 앱 창)을 띄워 추정을 열린 공간 3D 장면의 배열 위에
그립니다: 추적 방위 빔, 창 추정, 방위 가능도, 위로 쌓이는 10 s 기록. 드래그로 돌리고 휠로 확대합니다. 녹음은
명령을 줄 때만 합니다. 창의 버튼이나 `R`, 또는 터미널 Enter로 테이크를 시작·정지하고, `q`로 끝냅니다. 테이크마다
`takes/take-NNN/`에 16채널 `audio.wav`, 그동안의 `estimates.csv`, 브라우저가 녹화한 캔버스 `screen.webm`, 채널
평균을 −1 dBFS로 맞춘 `audio_mono.wav`, 둘을 벽시계로 맞춰 합친 `screen_with_audio.mp4`(ffmpeg), 시각과 오프셋을
담은 `take.json`을 씁니다. 녹화 중에는 창을 가리지 마세요. `--wav`와 함께 쓰면 녹음을 실시간 속도로 재생합니다.
화면 글자·범례는 기본 2배이고, 주소 뒤에 `?scale=1`을 붙이면 예전 크기입니다.
`scripts/enhance_take_audio.py takes/take-NNN ...`은 원본을 건드리지 않고 더 깨끗한 소리를 만듭니다: 추적 방위로
조향한 delay-and-sum, 약한 스펙트럼 차감, 250 Hz 고역 통과, 레벨 맞춤 → `audio_v2.wav`,
`screen_with_audio_v2.mp4`(영상은 그대로 복사), `audio_v2.json`.

```sh
bearing live-bearing --checkpoint <run>/model.pt --array-geometry <geometry.json> --min-active 0 --viz \
  --output outputs/live-bearing/<run-id>
```

다른 프로그램(예: 로봇 노드)에서는 `BearingStream`을 직접 씁니다:

```python
estimator = PhaseNetEstimator(checkpoint, geometry.xyz_m, "cuda")
stream = BearingStream(estimator, channels)        # channels: geometry의 0 기준 USB 채널
stream.warm_up()
for block in LiveSource("UMA16", 48000, 960).blocks():
    if (estimate := stream.push(block)) is not None:
        print(estimate.tracked_deg, estimate.score, estimate.path_class)
```
