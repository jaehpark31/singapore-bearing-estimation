"""Verify each retained study with the same layout locally and in CI."""

import argparse
import json
from pathlib import Path
from bearing_estimation.io.recorded_dataset import verify_recorded_dataset
from bearing_estimation.io.integrity import verify_analysis


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-lfs-pointers", action="store_true")
    args = parser.parse_args()
    datasets = sorted(Path("studies").glob("*/*/dataset/dataset.json"))
    if not datasets:
        raise ValueError("no retained study found")
    for manifest in datasets:
        print(json.dumps(verify_recorded_dataset(manifest.parent, args.allow_lfs_pointers)))
        for analysis in sorted(
            (manifest.parent.parent / "analysis").glob("*/analysis_manifest.json")
        ):
            print(json.dumps(verify_analysis(analysis.parent, args.allow_lfs_pointers)))


if __name__ == "__main__":
    main()
