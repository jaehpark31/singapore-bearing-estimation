# 실물 녹음 데이터셋

장소 → 수집일·장치 → 버전 순서로 보관합니다. 전체 목록은 `catalog.json`에 있습니다.

| 장소 | 수집일·장치 | 버전 |
|---|---|---|
| kaist-e3-cs-2nd-room0 | [2026-10-20 · UMA16 / iPhone 16](kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/README.md) | 1.0.0 |

원본 오디오는 Git LFS, 메타데이터·자동 파형·검토 근거는 일반 Git으로 관리합니다.
새 수집은 새 take ID, 원본 정정은 새 버전으로 구분합니다. 분석은 `outputs/`에 생성하고
보관할 산출물만 `reference_results/realworld/`의 날짜별 분석 묶음으로 고정합니다.
원본을 받으려면 Git LFS를 설치하고 `git lfs pull`을 실행하세요.
