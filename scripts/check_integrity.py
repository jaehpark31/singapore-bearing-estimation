"""Verify recorded datasets and their linked analyses locally and in CI."""

import argparse
import json
from pathlib import Path
from bearing_estimation.io.recorded_dataset import verify_recorded_dataset
from bearing_estimation.io.integrity import verify_analysis


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-lfs-pointers", action="store_true")
    args = parser.parse_args()
    datasets = sorted(Path("data/realworld").rglob("dataset.json"))
    if not datasets:
        raise ValueError("no recorded dataset found under data/realworld/")
    for manifest in datasets:
        print(
            json.dumps(
                dict(
                    dataset_root=str(manifest.parent),
                    **verify_recorded_dataset(manifest.parent, args.allow_lfs_pointers),
                )
            )
        )
    roots = {p.parent.resolve() for p in datasets}
    for analysis in sorted(Path("results/realworld").rglob("analysis_manifest.json")):
        metadata = json.loads(analysis.read_text())
        if Path(metadata["dataset_root"]).resolve() not in roots:
            raise ValueError(f"analysis input is not a retained real-world dataset: {analysis}")
        print(
            json.dumps(
                dict(
                    analysis_root=str(analysis.parent),
                    **verify_analysis(analysis.parent, args.allow_lfs_pointers),
                )
            )
        )


if __name__ == "__main__":
    main()
