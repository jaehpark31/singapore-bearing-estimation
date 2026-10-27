"""Apply the tracked workspace layout, preserving bytes and original-path aliases."""

import argparse
import json
from pathlib import Path
from bearing_estimation.io.study_publication import relocate_tree, export_study


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    root = Path.cwd()
    if not args.output.resolve().is_relative_to(root / "outputs") or args.output.exists():
        raise ValueError("use a new outputs/<experiment>/<run-id>/ directory")
    layout = json.loads(args.layout.read_text())
    args.output.mkdir(parents=True)
    moves = []
    for move in layout["relocations"]:
        result = relocate_tree(root / move["source"], root / move["destination"])
        result.update(source=move["source"], destination=move["destination"])
        moves.append(result)
        (args.output / "relocations.json").write_text(json.dumps(moves, indent=2) + "\n")
    if args.export:
        manifest = export_study(layout, root, args.output / "publication")
        print("Publication files:", len(manifest["files"]))
    print("Verified relocations:", len(moves))


if __name__ == "__main__":
    main()
