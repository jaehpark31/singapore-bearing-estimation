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