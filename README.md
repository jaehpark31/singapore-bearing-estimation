# Singapore bearing estimation

실물 UMA16 녹음과 pyroomacoustics 시뮬레이션으로 **수평 방위각**을 추정하는 Python 3.12 프로젝트입니다.
새 실측 분석의 기본 추정기는 pyroomacoustics SRP-PHAT(`pra`)입니다.

## 인계받았다면 여기서 시작

현재 실측은 **kaist-e3-cs-2nd-room0 · 2026-10-20**입니다.
[데이터·수집 사양](data/realworld/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/README.md)과 [분석·그림·3D 재생](results/realworld/kaist-e3-cs-2nd-room0/2026-10-24_srp-phat_distance-obstacle-comparison/README.md)을 구분해 보관합니다.
데이터는 출처·수집일·장치·조건·원본 해시를, 분석은 **어떤 데이터로 / 무슨 작업을 / 언제 / 왜 했는지**를 기록합니다.

```text
data/
  realworld/<장소>/<수집일>_<녹음장치>-<음원장치>/
    README.md               # 출처·녹음 사양·배치·수집 조건
    dataset.json, raw/, calibration/
  simulation/<입력자료명>/   # 출처·선택 규칙·원본 해시를 가진 고정 시뮬레이션 입력
results/
  realworld/<장소>/<분석일>_<작업>_<목적>/
    README.md               # 입력 데이터 링크·분석 목적·설정·해석·재현 명령
    analysis_manifest.json  # 입력 ID·버전·해시, 분석 기록, 결과 체크섬
    figures/, azimuth_playback.html
  simulation/<실험명>/       # 기존 시뮬레이션 수치·설정 기록
src/bearing_estimation/     # 수치 커널·실험 실행·평가·입출력·시각화
tests/                     # 정확성·입출력·원본 보존 검사
configs/                   # 시뮬레이션 실험 설정
outputs/                   # 새 실행의 임시 작업 공간, Git 제외
```

`realworld`는 직접 수집한 실측, `simulation`은 시뮬레이션용 입력·독립 시뮬레이션 결과입니다.
실측 분석에 포함된 비교용 합성 모델은 해당 분석의 `simulated_unobstructed_references/`에 표시합니다.
새 시뮬레이션 결과도 `<분석일>_<작업>_<목적>`으로 이름을 짓고 입력·seed·설정·목적을 기록합니다.

## 설치·확인

Git LFS를 설치한 뒤 이 브랜치를 받습니다. 오디오·NPZ는 LFS로, 설명·CSV·그림·HTML은 일반 Git으로 보관합니다.

```sh
git clone --branch task/uma16-realworld-preflight https://github.com/jaehpark31/singapore-bearing-estimation.git
cd singapore-bearing-estimation
git lfs install
git lfs pull
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c requirements.lock -e '.[dev]'
python scripts/check_integrity.py
python -m unittest discover -s tests -v
```

데이터를 나중에 받으려면 `GIT_LFS_SKIP_SMUDGE=1 git clone ...`을 사용합니다.
그 상태에서는 `python scripts/check_integrity.py --allow-lfs-pointers`로 파일 ID만 확인할 수 있습니다.
실제 분석 전에는 `git lfs pull`이 필요합니다. 상세 설치·문제 해결은 [환경 설정](docs/onboarding.md)을 봅니다.

## 개발·새 실험

- 실측 데이터의 분석·결과 해석: [거리·장애물 분석](results/realworld/kaist-e3-cs-2nd-room0/2026-10-24_srp-phat_distance-obstacle-comparison/README.md)
- 새 하드웨어 취득과 기록 규칙: [실측 작업](docs/hardware.md)
- 코드 책임과 수치 규약: [아키텍처](docs/architecture.md)
- 기존 시뮬레이션 재현: [실험 목록](docs/experiment_catalog.md), [전체 재현](docs/reproduction.md)
- 마이크 공식 자료: [UMA-8 / UMA16 매뉴얼](docs/hardware/README.md)

새 실행은 `outputs/<실험>/<새 run-id>/`에 만듭니다. 검토한 분석 폴더를 `results/realworld/` 또는
`results/simulation/`에 같은 형식 그대로 보관합니다. 원본 수정은 새 데이터 버전,
반복 취득은 새 take, 분석 변경은 새 run으로 구분합니다.
과거 실행·실패 결과는 Git 이력으로 확인하며 현재 작업 폴더에 복사본을 계속 쌓지 않습니다.
