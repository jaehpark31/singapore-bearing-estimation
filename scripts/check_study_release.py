"""Check every registered recording and published artifact, also in lightweight CI clones."""

import argparse
import json
from pathlib import Path
from bearing_estimation.io.recorded_dataset import verify_recorded_dataset
from bearing_estimation.io.study_publication import verify_publication


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-lfs-pointers", action="store_true")
    args = parser.parse_args()
    catalog = json.loads(Path("data/recorded/catalog.json").read_text())
    for study in catalog["studies"]:
        print(json.dumps(verify_recorded_dataset(study["dataset_root"], args.allow_lfs_pointers)))
        print(json.dumps(verify_publication(study["published_results"], args.allow_lfs_pointers)))


if __name__ == "__main__":
    main()
