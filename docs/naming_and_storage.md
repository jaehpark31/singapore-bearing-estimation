# 이름·보관·재현 규칙

## 이름

- 장소 ID: `kaist-e3-cs-2nd-room0`.
- 날짜: `YYYY-MM-DD`. **수집일과 분석일을 별도 기록**합니다.
- 데이터: `data/recorded/<site>/<capture-date>_<array>-<speaker>/<version>/`.
- 보관 결과: `reference_results/realworld/<site>/<capture-date>/<analysis-date>_<method>-analysis/`.
- 새 실행: `outputs/<experiment>/<date>_<site>_<work>[_run-<nn>]/`.
- 조건: `center_open_d2m_take01`, `corner_panel_d4m_panel3m_take01`처럼
  배열 위치·음원 거리·판 거리·take를 명시합니다.
- 파일: `pra_srp_phat_frame_estimates.csv`, `azimuth_candidate_score_maps.npz`,
  `recording_to_source_envelope_alignment.png`처럼 내용과 방법을 드러냅니다.
  원본 WAV는 의미 있는 조건 폴더 안에 `recording.wav`로 보관합니다.

이미 사용한 데이터 ID·조건 ID·원본 해시는 유지합니다. 장소 이름 추가나 폴더 이름 정리 때문에
새로운 실험이 생긴 것으로 세지 않습니다. `location.json`, `catalog.json`,
`configs/workspace_layout.json`, 보관 결과의 `publication_manifest.json`이 이 관계를 기록합니다.

## 무엇을 GitHub에 보관하는가

`task/uma16-realworld-preflight`는 Oct 15 이후의 하드웨어 작업 이력을 포함합니다.

| 내용 | 보관 방식 |
|---|---|
| 코드·설명·조건표·원본/결과 체크섬 | 일반 Git |
| 자동 파형·검토 그림·분석 PNG·독립 HTML 재생 | 일반 Git |
| 수집 WAV/FLAC/WEBM | Git LFS |
| 대용량 원본 취득 응답(`source.info.json`) | Git LFS |
| 보관 결과의 FLOAT 모델 WAV와 NPZ | Git LFS |
| 캐시·빌드·중복/실패 실행·전체 작업 로그 | 로컬 `outputs/`, Git 제외 |

주요 데이터 125등록 파일과 분석 산출물 294개는 매니페스트로 검증합니다.
분석 수치를 바꾸지 않고 이름을 바꾼 복사본의 원래 경로·SHA-256을 함께 남겼습니다.
초기 handheld와 채널 식별 자료도 보관하지만 정량 성능 평가와 구별합니다.

## 받기

Git LFS는 [공식 설치 안내](https://docs.github.com/en/repositories/working-with-files/managing-large-files/installing-git-large-file-storage)를 따릅니다.
원본과 보관 모델을 전부 받으려면:

```sh
git clone --branch task/uma16-realworld-preflight https://github.com/jaehpark31/singapore-bearing-estimation.git
cd singapore-bearing-estimation
git lfs install
git lfs pull
```

코드·문서·그림·재생 HTML만 먼저 보려면:

```sh
GIT_LFS_SKIP_SMUDGE=1 git clone --branch task/uma16-realworld-preflight https://github.com/jaehpark31/singapore-bearing-estimation.git
```

필요할 때 `git lfs pull --include="data/recorded/kaist-e3-cs-2nd-room0/**"`로 수집 원본을 받습니다.
모델 WAV는 `reference_results/realworld/kaist-e3-cs-2nd-room0/**`에 있습니다.
큰 파일의 보관·다운로드는 저장소 소유자의 [Git LFS 사용량](https://docs.github.com/en/billing/concepts/product-billing/git-lfs)에 포함됩니다.
CI에서는 원본 전체를 자동 다운로드하지 않습니다.

## 검증·수정

설치 후 저장소 루트에서 실행합니다.

```sh
.venv/bin/python scripts/check_study_release.py
.venv/bin/python scripts/check_docs.py
.venv/bin/python -m unittest discover -s tests -v
```

포인터만 받은 checkout의 파일 ID를 확인할 때는 `scripts/check_study_release.py --allow-lfs-pointers`를
사용합니다. 이는 실제 오디오를 읽은 검증과 다르며, 분석 명령은 실제 파일이 없으면 중단합니다.

새 수집은 새 take, 원본 정정은 새 버전, 분석 변경은 새 run ID를 사용합니다.
저장소의 원본·기존 보관 결과를 덮어쓰지 않습니다. 새 산출물은 먼저 `outputs/`에 만들고,
검토한 뒤 매니페스트와 함께 `reference_results/realworld/`에 보관합니다.
배포하려면 문서 링크·원본 및 결과 해시·LFS 대상·경량 checkout·관련 테스트를 확인합니다.
