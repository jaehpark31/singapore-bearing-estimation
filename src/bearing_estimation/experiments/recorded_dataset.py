"""Import or verify a versioned dataset without altering original recording bytes."""

import json
from pathlib import Path
from bearing_estimation.io.recorded_dataset import (
    curate_recorded_dataset,
    verify_recorded_dataset,
)


def configure_parser(parser):
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--import-spec", type=Path)
    parser.add_argument(
        "--allow-lfs-pointers",
        action="store_true",
        help="Verify pointer OIDs without downloading audio; not an audio check",
    )
    parser.add_argument("--output", type=Path, required=True)


def run(args):
    if args.import_spec:
        spec = json.loads(args.import_spec.read_text())
        result = curate_recorded_dataset(spec, args.dataset, Path.cwd())
    else:
        result = verify_recorded_dataset(args.dataset, args.allow_lfs_pointers)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "verification.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2), flush=True)
