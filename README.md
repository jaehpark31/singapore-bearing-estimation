# Singapore bearing estimation

실물 UMA16 녹음과 pyroomacoustics 시뮬레이션으로 **수평 방위각**을 추정하는 Python 3.12 프로젝트입니다.
새 실측 분석의 기본 추정기는 pyroomacoustics SRP-PHAT(`pra`)입니다.

## 인계받았다면 여기서 시작

현재 실험은 [kaist-e3-cs-2nd-room0 · 2026-10-20](studies/kaist-e3-cs-2nd-room0/2026-10-20/README.md)입니다.
그 폴더 하나에 **실험 설명·원본 데이터·최종 분석·그림·3D 재생**이 있습니다.
분석에 사용한 파일과 저장한 파일의 형식은 같습니다. 별도 배포용 사본이나 호환 링크는 없습니다.

```text
studies/<장소>/<수집일>/
  README.md                 # 배치, 결과 해석, 재현 명령
  dataset/                  # 원본 녹음, 조건표, 채널 매핑, 체크섬
  analysis/<분석일>_srp-phat/ # 최종 수치, 그림, azimuth_playback.html
src/bearing_estimation/     # 수치 커널·실험 실행·평가·입출력·시각화
tests/                     # 정확성·입출력·원본 보존 검사
configs/                   # 시뮬레이션 설정과 새 실험 기록 양식
data/fixtures/             # 기존 LibriSpeech 재현 입력
reference_results/simulation/ # 기존 시뮬레이션 기준 결과
outputs/                   # 새 실행의 임시 작업 공간, Git 제외
```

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
python scripts/check_studies.py
python -m unittest discover -s tests -v
```

데이터를 나중에 받으려면 `GIT_LFS_SKIP_SMUDGE=1 git clone ...`을 사용합니다.
그 상태에서는 `python scripts/check_studies.py --allow-lfs-pointers`로 파일 ID만 확인할 수 있습니다.
실제 분석 전에는 `git lfs pull`이 필요합니다. 상세 설치·문제 해결은 [환경 설정](docs/onboarding.md)을 봅니다.

## 개발·새 실험

- 실측 데이터의 분석·결과 해석: [현재 실험 README](studies/kaist-e3-cs-2nd-room0/2026-10-20/README.md)
- 새 하드웨어 취득과 기록 규칙: [실측 작업](docs/hardware.md)
- 코드 책임과 수치 규약: [아키텍처](docs/architecture.md)
- 기존 시뮬레이션 재현: [실험 목록](docs/experiment_catalog.md), [전체 재현](docs/reproduction.md)
- 마이크 공식 자료: [UMA-8 / UMA16 매뉴얼](docs/hardware/README.md)

새 실행은 `outputs/<실험>/<새 run-id>/`에 만듭니다. 검토한 결과 폴더를 해당 study의 `analysis/`로 옮겨
그대로 보관합니다. 원본 수정은 새 데이터 버전, 반복 취득은 새 take, 분석 변경은 새 run으로 구분합니다.
과거 실행·실패 결과는 Git 이력으로 확인하며 현재 작업 폴더에 복사본을 계속 쌓지 않습니다.
