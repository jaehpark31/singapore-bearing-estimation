#!/usr/bin/env bash
set -euo pipefail
test -f pyproject.toml || { echo '저장소 루트에서 실행하세요.'; exit 2; }
.venv/bin/python scripts/record_microphone.py --list
printf '%s\n' '1/9 | near30_h000_take01 | 상대 높이 0 m. 재배치하고 measurements.csv에 실제 위치를 기록하세요.'
.venv/bin/python scripts/record_microphone.py --device UMA16v2 --channels 16 --rate 48000 --seconds 15 --countdown 5 --wait-for-enter --playback --output outputs/height-realworld/2026-11-03-session-001/captures/near30_h000_take01
printf '%s\n' '첫 take의 채널 신호·클리핑·청취본을 검토하세요. 다음 Enter 전까지 기다릴 수 있습니다.'
printf '%s\n' '2/9 | near30_h500_take01 | 상대 높이 0.5 m. 재배치하고 measurements.csv에 실제 위치를 기록하세요.'
.venv/bin/python scripts/record_microphone.py --device UMA16v2 --channels 16 --rate 48000 --seconds 15 --countdown 5 --wait-for-enter --playback --output outputs/height-realworld/2026-11-03-session-001/captures/near30_h500_take01
printf '%s\n' '3/9 | near30_h1000_take01 | 상대 높이 1 m. 재배치하고 measurements.csv에 실제 위치를 기록하세요.'
.venv/bin/python scripts/record_microphone.py --device UMA16v2 --channels 16 --rate 48000 --seconds 15 --countdown 5 --wait-for-enter --playback --output outputs/height-realworld/2026-11-03-session-001/captures/near30_h1000_take01
printf '%s\n' '4/9 | near30_h1000_take02 | 상대 높이 1 m. 재배치하고 measurements.csv에 실제 위치를 기록하세요.'
.venv/bin/python scripts/record_microphone.py --device UMA16v2 --channels 16 --rate 48000 --seconds 15 --countdown 5 --wait-for-enter --playback --output outputs/height-realworld/2026-11-03-session-001/captures/near30_h1000_take02
printf '%s\n' '5/9 | near30_h000_take02 | 상대 높이 0 m. 재배치하고 measurements.csv에 실제 위치를 기록하세요.'
.venv/bin/python scripts/record_microphone.py --device UMA16v2 --channels 16 --rate 48000 --seconds 15 --countdown 5 --wait-for-enter --playback --output outputs/height-realworld/2026-11-03-session-001/captures/near30_h000_take02
printf '%s\n' '6/9 | near30_h500_take02 | 상대 높이 0.5 m. 재배치하고 measurements.csv에 실제 위치를 기록하세요.'
.venv/bin/python scripts/record_microphone.py --device UMA16v2 --channels 16 --rate 48000 --seconds 15 --countdown 5 --wait-for-enter --playback --output outputs/height-realworld/2026-11-03-session-001/captures/near30_h500_take02
printf '%s\n' '7/9 | near30_h500_take03 | 상대 높이 0.5 m. 재배치하고 measurements.csv에 실제 위치를 기록하세요.'
.venv/bin/python scripts/record_microphone.py --device UMA16v2 --channels 16 --rate 48000 --seconds 15 --countdown 5 --wait-for-enter --playback --output outputs/height-realworld/2026-11-03-session-001/captures/near30_h500_take03
printf '%s\n' '8/9 | near30_h1000_take03 | 상대 높이 1 m. 재배치하고 measurements.csv에 실제 위치를 기록하세요.'
.venv/bin/python scripts/record_microphone.py --device UMA16v2 --channels 16 --rate 48000 --seconds 15 --countdown 5 --wait-for-enter --playback --output outputs/height-realworld/2026-11-03-session-001/captures/near30_h1000_take03
printf '%s\n' '9/9 | near30_h000_take03 | 상대 높이 0 m. 재배치하고 measurements.csv에 실제 위치를 기록하세요.'
.venv/bin/python scripts/record_microphone.py --device UMA16v2 --channels 16 --rate 48000 --seconds 15 --countdown 5 --wait-for-enter --playback --output outputs/height-realworld/2026-11-03-session-001/captures/near30_h000_take03
