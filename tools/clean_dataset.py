"""
clean_dataset.py
----------------
Removes generated dataset files so you can start a fresh render.

Clears:
  - dataset/images/          (EXR renders)
  - dataset/images_png/      (converted PNGs)
  - dataset/masks/           (all mask subdirectories)
  - dataset/annotations/     (metadata JSON)

Does NOT remove:
  - dataset/analysis/        (comparison results — pass --all to include)
  - config/                  (configuration files)

Usage:
  uv run python tools/clean_dataset.py          # standard clean
  uv run python tools/clean_dataset.py --all    # also remove analysis/
  uv run python tools/clean_dataset.py --dry    # show what would be deleted
"""

import argparse
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASET_DIR = PROJECT_ROOT / "dataset"

STANDARD_DIRS = [
    "images",
    "images_png",
    "masks/object_index",
    "masks/semantic_label",
    "masks/semantic_viz",
    "masks/instance_id",
    "masks/instance_viz",
    "annotations",
]

EXTRA_DIRS = [
    "analysis",
]


def clean(include_analysis=False, dry_run=False):
    dirs = STANDARD_DIRS + (EXTRA_DIRS if include_analysis else [])
    total_files = 0

    for rel in dirs:
        d = DATASET_DIR / rel
        if not d.exists():
            continue
        files = list(d.iterdir())
        count = len(files)
        total_files += count
        if dry_run:
            print(f"  [dry] {d.relative_to(PROJECT_ROOT)}/  ({count} files)")
        else:
            shutil.rmtree(d)
            d.mkdir(parents=True, exist_ok=True)
            print(f"  Cleaned {d.relative_to(PROJECT_ROOT)}/  ({count} files removed)")

    if dry_run:
        print(f"\nDry run: {total_files} files would be deleted.")
    else:
        print(f"\nDone. Removed {total_files} files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Clean dataset for fresh generation")
    parser.add_argument("--all", action="store_true",
                        help="Also remove dataset/analysis/")
    parser.add_argument("--dry", action="store_true",
                        help="Show what would be deleted without deleting")
    args = parser.parse_args()
    clean(include_analysis=args.all, dry_run=args.dry)
