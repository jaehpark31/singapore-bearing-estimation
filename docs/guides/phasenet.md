# PhaseNet: 시뮬레이션 학습 방위각 추정 (v1 baseline)

16채널 위상차로 음원의 수평 방위각을 추정하는 신경망(LSTM · Transformer · Mamba)의 데이터 생성·학습·비교 절차입니다.
andrewwwj의 `v1` 브랜치(d7d08bb, pull request 3)가 추가한 파일 21개를 **내용 변경 없이** 가져왔습니다.
`v1`이 지우거나 고친 기존 파일은 반영하지 않았으므로 실측 녹음·분석·테스트가 그대로 남아 있습니다.

```text
rir-dataset → render-rir → build-heatmaps → train-phase-net → scripts/compare_runs.py
```

## 설치

학습과 평가에는 PyTorch가, `render-rir`에는 PFFDTD와 CUDA 컴파일러(`nvcc`), HDF5(serial)가 더 필요합니다.

```sh
python -m pip install -c requirements.lock -e '.[dev,ml]'

git clone https://github.com/bsxfun/pffdtd.git .tools/pffdtd && git -C .tools/pffdtd checkout aa319f6
(cd .tools/pffdtd/c_cuda && make cpu && PATH=/usr/local/cuda/bin:$PATH \
  make gpu NVCCFLAGS="-I. -O3 -arch=sm_89 -x cu -I/usr/include/hdf5/serial/")   # sm_89 = RTX 4090
uv venv --python 3.12 .tools/venv_pffdtd
uv pip install --python .tools/venv_pffdtd/bin/python "numpy<2.3" scipy h5py numba psutil tqdm memory_profiler matplotlib resampy
```

`-arch`는 GPU 세대에 맞춥니다. 위 값은 v1이 쓴 RTX 4090용입니다.

## 1. 데이터

입력은 `uma16_room_20261020` 데이터셋의 재생 음원 1개, 16채널 배경 녹음 1개, 마이크 좌표입니다.
8조건 녹음은 학습 데이터에 들어가지 않습니다. 음원은 재배포 권리가 확인되지 않았으므로 외부에 공개하지 않습니다.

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

- `rir-dataset`: 장면을 뽑고 경로 종류를 붙입니다(`cases.csv`, `scenes.json`). 설정 8개의 합계는 1,768배치입니다.
- `render-rir`: 음원마다 16채널 응답을 계산합니다(`rir.npz`, 48 kHz, 방 4 kHz / 야외 2 kHz까지).
- `build-heatmaps`: 배치마다 0.52초 클립 32개, 합계 56,576개를 만듭니다. 결과는 약 12 GB이며 모두 메모리에 모았다가
  저장하므로 실행 중에는 더 많은 메모리가 필요합니다.

## 2. 학습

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

v1 README의 명령 그대로입니다. Mamba에만 `--class-target soft --extra-augment`가 붙으므로, 구조만 비교하려면
세 모델의 옵션을 같게 맞춥니다.

## 3. 결과와 비교

학습이 끝나면 출력 폴더에 `model.pt`, `history.csv`, `predictions.csv`(`cnn_deg`는 네트워크, `srp_deg`는 SRP-PHAT),
`metrics.json`, `figures/`가 생깁니다. 여러 모델은 처음 보는 방·야외 장면에서 배치 단위로 비교합니다.

```sh
python scripts/compare_runs.py outputs/<비교>/comparison.json "LSTM=outputs/phase-net/<lstm-run>" \
  "Mamba=outputs/phase-net/<mamba-run>"
```

검증·시험에 쓰이는 배치는 합쳐서 방 96개(방 8개), 야외 8개입니다. 실측 녹음을 평가하는 명령은 아직 없습니다.
