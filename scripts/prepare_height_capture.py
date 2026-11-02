"""Prepare a fresh height-study capture session without opening an audio device.

Uses only the Python standard library, so it also works in a recording-only
environment. Run from the repository root after downloading the Git LFS inputs.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import shlex


MEASUREMENT_FIELDS = [
    "take_id",
    "planned_height_offset_m",
    "array_plane_height_m",
    "speaker_outlet_height_m",
    "measured_source_local_x_m",
    "measured_source_local_y_m",
    "position_uncertainty_m",
    "angle_uncertainty_deg",
    "phone_orientation",
    "playback_volume",
    "operator_note",
    "recording_status",
]


def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def prepare_session(output, config, device="UMA16"):
    project = Path.cwd().resolve()
    if not (project / "pyproject.toml").is_file():
        raise ValueError("Run from the repository root")
    output = Path(output).resolve()
    if (
        not output.is_relative_to(project / "outputs")
        or len(output.relative_to(project / "outputs").parts) < 2
    ):
        raise ValueError("Use a new outputs/<experiment>/<session-id> directory")
    if output.exists():
        raise ValueError("Session directory already exists; choose a new session ID")
    plan = json.loads(Path(config).read_text())
    for path_key, digest_key in (
        ("source_wav", "source_sha256"),
        ("geometry_file", "geometry_sha256"),
    ):
        path = (project / plan[path_key]).resolve()
        if Path(plan[path_key]).is_absolute() or not path.is_relative_to(project):
            raise ValueError("Input paths must be relative to this repository")
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != plan[digest_key]:
            raise ValueError(
                f"Input missing or checksum mismatch: {plan[path_key]}. Run git lfs pull and check inputs."
            )
    takes = plan["takes"]
    names = [take["take_id"] for take in takes]
    if (
        not takes
        or len(set(names)) != len(names)
        or any(Path(n).name != n or n in {".", ".."} for n in names)
    ):
        raise ValueError("Take IDs must be distinct simple directory names")
    relative = output.relative_to(project)
    plan["session_root"] = str(relative)
    plan["device_selector"] = device
    plan["status"] = "planned_not_recorded"
    plan["background_directory"] = str(relative / "captures/background_take01")
    for take in takes:
        take["capture_directory"] = str(relative / "captures" / take["take_id"])
    settings = plan["capture_settings"]
    common = [
        ".venv/bin/python",
        "scripts/record_microphone.py",
        "--device",
        device,
        "--channels",
        str(settings["channels"]),
        "--rate",
        str(settings["sample_rate_hz"]),
        "--seconds",
        str(settings["seconds"]),
        "--countdown",
        "5",
        "--wait-for-enter",
    ]
    lines = [
        "#!/usr/bin/env bash",
        "set -euo pipefail",
        "test -f pyproject.toml || { echo '저장소 루트에서 실행하세요.'; exit 2; }",
        ".venv/bin/python scripts/record_microphone.py --list",
        "printf '%s\\n' '배경 녹음: 재생하지 않고 배치를 유지합니다.'",
        shlex.join(common + ["--background", "--output", plan["background_directory"]]),
    ]
    for index, take in enumerate(takes, 1):
        message = f"{index}/{len(takes)} | {take['take_id']} | 상대 높이 {take['height_offset_m']:g} m. 재배치하고 measurements.csv에 실제 위치를 기록하세요."
        lines.append("printf '%s\\n' " + shlex.quote(message))
        lines.append(shlex.join(common + ["--playback", "--output", take["capture_directory"]]))
        if index == 1:
            lines.append(
                "printf '%s\\n' '첫 take의 채널 신호·클리핑·청취본을 검토하세요. 다음 Enter 전까지 기다릴 수 있습니다.'"
            )
    output.mkdir(parents=True, exist_ok=False)
    (output / "capture_plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    write_csv(output / "take_order.csv", takes, list(takes[0]))
    write_csv(
        output / "measurements.csv",
        [
            dict(
                take_id=t["take_id"],
                planned_height_offset_m=t["height_offset_m"],
                recording_status="not_recorded",
            )
            for t in takes
        ],
        MEASUREMENT_FIELDS,
    )
    (output / "capture_commands.sh").write_text("\n".join(lines) + "\n")
    (output / "README.md").write_text(
        "# 높이 민감도 실측 세션\n\n"
        "장소: kaist-e3-cs-2nd-room0. 기존 UMA16v2·iPhone 16, 장애물 없음.\n"
        "수평거리 0.5 m·로컬 +30°, 상대 높이 0/0.5/1 m × 3회와 배경 1회.\n\n"
        "take_order.csv는 계획이며 measurements.csv에 실제 위치·자세·음량을 기록합니다.\n"
        "목표 좌표는 측정된 정답이 아닙니다. 배열면 높이 H를 확인하고 음원은\n"
        "H, H+0.5, H+1 m에 둡니다. 수평 위치와 폰 자세·음량은 유지합니다.\n\n"
        "랩탑에서 녹음 의존성을 설치하고 UMA16을 연결한 뒤 입력 목록을 확인하세요.\n"
        "macOS에서는 녹음에 사용하는 터미널/앱의 마이크 접근을 허용합니다.\n"
        "전체 절차는 저장소의 docs/guides/height_capture.md를 참고합니다.\n\n"
        "저장소 루트에서 다음 명령을 실행합니다. 각 녹음은 Enter 후 시작합니다.\n\n"
        f"```sh\nbash {shlex.quote(str(relative / 'capture_commands.sh'))}\n```\n\n"
        "먼저 배경을 녹음하고, 첫 재생 take의 품질을 확인한 뒤 계속합니다.\n"
        "녹음 시작 표시 후 iPhone에서 원본 WAV를 한 번 재생합니다.\n"
        "이미 녹음한 경로에서는 중단됩니다. 재개할 때는 명령 파일의 미실행\n"
        "명령만 사용하고 재녹음은 새 take ID를 씁니다. recording.wav가 수치 입력입니다.\n"
        "아직 녹음은 시작하지 않았습니다. 입력 해시는 capture_plan.json에 있습니다.\n"
    )
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("configs/height_capture_plan.json"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", default="UMA16")
    args = parser.parse_args()
    try:
        output = prepare_session(args.output, args.config, args.device)
    except (ValueError, FileNotFoundError) as error:
        parser.exit(2, f"Error: {error}\n")
    print(f"Prepared: {output.relative_to(Path.cwd().resolve())}")
    print("No audio device opened. Read README.md and fill measurements.csv at capture time.")


if __name__ == "__main__":
    main()
