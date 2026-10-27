# kaist-e3-cs-2nd-room0 · 2026-10-20 수집 / 2026-10-24 SRP-PHAT 분석

8조건·4주파수 대역과 이상적 무장애물 시뮬레이션 12개를 보관한 결과 묶음입니다.
폴더의 날짜는 **수집일 / 분석일**로 구분합니다. 원래 수치·원본 해시는 유지했습니다.

| 찾을 내용 | 파일 |
|---|---|
| 3D 방위각 재생 | [kaist-e3-cs-2nd-room0_azimuth_playback.html](kaist-e3-cs-2nd-room0_azimuth_playback.html) |
| 조건·주파수별 지표 | [pra_srp_phat_condition_and_frequency_metrics.csv](pra_srp_phat_condition_and_frequency_metrics.csv) |
| 녹음 품질·음원 정렬 | [recording_quality_and_source_alignment.csv](recording_quality_and_source_alignment.csv) |
| 이상적 무장애물 기준 모델 | [unobstructed_reference_model_metrics.csv](unobstructed_reference_model_metrics.csv) |
| 전체 분석 요약 | [recorded_dataset_analysis_summary.json](recorded_dataset_analysis_summary.json) |
| 방위각·SRP 지도·대역·정렬·신호 그림 | [figures](figures/) |
| 8조건 프레임 CSV·점수 지도·청취본 | [recorded_conditions](recorded_conditions/) |
| 직접음 / 가정 반사 모델과 FLOAT WAV | [simulated_unobstructed_references](simulated_unobstructed_references/) |
| 최초 중앙 1 m 비교 | [prior_pilot_2026-10-20](prior_pilot_2026-10-20/) |
| 코드·브라우저 검증 | [validation](validation/) |
| 이름 변경 전 파일명·SHA-256 대응 | [publication_manifest.json](publication_manifest.json) |

HTML은 다운로드한 뒤 브라우저로 엽니다. 녹음·모델 WAV와 NPZ는 Git LFS로 받습니다.

```sh
git lfs pull --include="reference_results/realworld/kaist-e3-cs-2nd-room0/**"
.venv/bin/python scripts/check_study_release.py
```

구석 조건은 정확한 각도 정답이 없어 정확도 필드는 null입니다. 명목 정면 편차와
원형 변동성을 구별합니다. 모델에는 아크릴 산란·회절, 실제 RT60, 재생기/마이크 응답이나
측정 잡음이 포함되지 않았습니다. 단일 방·음원·take 결과이며 독립 성능 벤치마크가 아닙니다.

[전체 분석 해석](../../../../../docs/guides/hardware_analysis_2026-10-24.md) ·
[데이터셋](../../../../../data/recorded/kaist-e3-cs-2nd-room0/2026-10-20_uma16-iphone16/v1/README.md)
