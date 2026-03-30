"""
verify_dataset.py
-----------------
Quick sanity check on the generated dataset:
  - Count matched image/mask pairs
  - Show class pixel distribution statistics
  - Save a side-by-side visualization grid

Usage:
  python tools/verify_dataset.py

Requirements:
  pip install opencv-python numpy matplotlib
"""

import os
import json
import numpy as np
import cv2
import matplotlib.pyplot as plt
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IMAGES_DIR   = PROJECT_ROOT / "dataset" / "images_png"
LABELS_DIR   = PROJECT_ROOT / "dataset" / "masks" / "semantic_label"
ANNOT_PATH   = PROJECT_ROOT / "dataset" / "annotations" / "metadata.json"

CLASS_NAMES = {0: "background", 1: "froth_surface", 2: "bubble", 3: "cell_wall"}
CLASS_COLORS_RGB = {
    0: (0,   0,   0),
    1: (0, 200,   0),
    2: (255, 0,   0),
    3: (128, 128, 128),
}


def overlay(image, label, alpha=0.5):
    h, w = label.shape
    color_mask = np.zeros((h, w, 3), dtype=np.uint8)
    for cls_idx, color in CLASS_COLORS_RGB.items():
        color_mask[label == cls_idx] = color
    return cv2.addWeighted(image, 1 - alpha, color_mask, alpha, 0)


def main():
    image_files = sorted(IMAGES_DIR.glob("*.png"))
    label_files = sorted(LABELS_DIR.glob("*.png"))

    print(f"Images : {len(image_files)}")
    print(f"Labels : {len(label_files)}")

    matched = [(i, l) for i, l in zip(image_files, label_files) if i.stem == l.stem]
    print(f"Matched pairs: {len(matched)}")

    if not matched:
        print("ERROR: No matched pairs found. Check file naming.")
        return

    # Class distribution over entire dataset
    class_counts = np.zeros(4, dtype=np.int64)
    for _, label_path in matched[:100]:  # sample first 100 for speed
        lbl = cv2.imread(str(label_path), cv2.IMREAD_GRAYSCALE)
        if lbl is None:
            continue
        for c in range(4):
            class_counts[c] += np.sum(lbl == c)

    total = class_counts.sum()
    print("\nClass pixel distribution (first 100 images):")
    for c, name in CLASS_NAMES.items():
        pct = class_counts[c] / total * 100 if total > 0 else 0
        print(f"  [{c}] {name:<15} {pct:5.1f}%")

    # Visualization grid (3x3)
    fig, axes = plt.subplots(3, 3, figsize=(15, 15))
    sample_indices = np.linspace(0, len(matched) - 1, 9, dtype=int)

    for ax, idx in zip(axes.flat, sample_indices):
        img_path, lbl_path = matched[idx]
        img = cv2.imread(str(img_path))
        lbl = cv2.imread(str(lbl_path), cv2.IMREAD_GRAYSCALE)
        if img is None or lbl is None:
            continue
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        ov = overlay(img_rgb, lbl)
        ax.imshow(ov)
        ax.set_title(img_path.stem, fontsize=8)
        ax.axis("off")

    plt.tight_layout()
    out_path = PROJECT_ROOT / "dataset" / "annotations" / "verification_grid.png"
    plt.savefig(str(out_path), dpi=150)
    print(f"\nVerification grid saved to {out_path}")


if __name__ == "__main__":
    main()
