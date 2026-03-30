"""
exr_to_png_mask.py
------------------
Converts Blender 5.x EXR outputs to PNG for training:

  dataset/images/*.exr                → dataset/images_png/*.png           (uint8 RGB)
  dataset/masks/object_index/*.exr    → dataset/masks/semantic_label/*.png (uint8 class index)
                                      → dataset/masks/semantic_viz/*.png   (color-coded)
                                      → dataset/masks/instance_id/*.png    (uint16 instance ID)
                                      → dataset/masks/instance_viz/*.png   (random-color overlay)

Object Index EXR encodes unique pass_index per object:
  0 = background, 1 = froth_surface, 3 = cell_wall, 10+ = individual bubbles.

Semantic mapping:  pass_index 0→0, 1→1, 3→3, >=10→2 (bubble class)
Instance mapping:  each unique pass_index is a distinct instance ID.

Usage:
  uv run python tools/exr_to_png_mask.py

Requirements:
  uv pip install OpenEXR numpy Pillow
"""

import numpy as np
from pathlib import Path
from PIL import Image

import OpenEXR

PROJECT_ROOT  = Path(__file__).resolve().parent.parent
DATASET_DIR   = PROJECT_ROOT / "dataset"

# Semantic class index → pass_index values
# pass_index:  0=background, 1=froth_surface, 3=cell_wall, 10+=bubble
PASS_INDEX_TO_CLASS = {0: 0, 1: 1, 3: 3}
BUBBLE_PASS_INDEX_MIN = 10
BUBBLE_CLASS = 2

# Color palette per class index (RGB) for semantic visualization
CLASS_COLORS = {
    0: (0,   0,   0),    # background    — black
    1: (0,   200, 0),    # froth_surface — green
    2: (0,   0,   255),  # bubble        — blue
    3: (128, 128, 128),  # cell_wall     — grey
}


def read_exr_rgba(path: Path) -> np.ndarray:
    """Read EXR RGBA image, return float32 array (H, W, 4) in [0, 1]."""
    exr = OpenEXR.File(str(path))
    ch = list(exr.channels().values())[0]
    arr = np.array(ch.pixels)             # (H, W, 4) float32
    return np.clip(arr, 0, 1)


def read_exr_float(path: Path) -> np.ndarray:
    """Read single-channel EXR (object index), return float32 (H, W)."""
    exr = OpenEXR.File(str(path))
    for name, ch in exr.channels().items():
        arr = np.array(ch.pixels)
        if arr.ndim == 2:
            return arr
        if arr.ndim == 3 and arr.shape[2] == 1:
            return arr[:, :, 0]
    raise ValueError(f"No scalar channel found in {path}")


def tonemap_filmic(arr: np.ndarray, exposure: float = 1.8) -> np.ndarray:
    """
    Reinhard tone mapping + sRGB gamma.
      linear → exposure scale → Reinhard (x/(1+x)) → gamma 2.2
    """
    rgb = arr[:, :, :3] * exposure
    rgb = rgb / (1.0 + rgb)
    rgb = np.power(np.clip(rgb, 0, 1), 1.0 / 2.2)
    return rgb


def exr_to_rgb_png(exr_path: Path, out_path: Path):
    arr = read_exr_rgba(exr_path)
    rgb = (tonemap_filmic(arr) * 255).astype(np.uint8)
    Image.fromarray(rgb, mode="RGB").save(str(out_path))


def pass_index_to_semantic(raw: np.ndarray) -> np.ndarray:
    """Map raw pass_index array to semantic class labels (0-3)."""
    idx = np.round(raw).astype(np.int32)
    semantic = np.zeros_like(idx, dtype=np.uint8)
    for pi, cls in PASS_INDEX_TO_CLASS.items():
        semantic[idx == pi] = cls
    semantic[idx >= BUBBLE_PASS_INDEX_MIN] = BUBBLE_CLASS
    return semantic


def pass_index_to_instance(raw: np.ndarray) -> np.ndarray:
    """Map raw pass_index array to instance IDs (uint16).

    Each unique pass_index becomes a unique instance:
      0 = background (no instance)
      1 = froth_surface (single instance)
      2 = cell_wall (single instance)
      3+ = individual bubbles (pass_index 10 → instance 3, 11 → 4, ...)
    """
    idx = np.round(raw).astype(np.int32)
    instance = np.zeros(idx.shape, dtype=np.uint16)
    instance[idx == 1] = 1   # froth_surface
    instance[idx == 3] = 2   # cell_wall
    bubble_mask = idx >= BUBBLE_PASS_INDEX_MIN
    instance[bubble_mask] = (idx[bubble_mask] - BUBBLE_PASS_INDEX_MIN + 3).astype(np.uint16)
    return instance


def _instance_viz(instance: np.ndarray) -> np.ndarray:
    """Random-color visualization of instance IDs."""
    h, w = instance.shape
    viz = np.zeros((h, w, 3), dtype=np.uint8)
    unique_ids = np.unique(instance)
    rng = np.random.RandomState(42)
    for uid in unique_ids:
        if uid == 0:
            continue
        color = rng.randint(40, 255, size=3)
        viz[instance == uid] = color
    return viz


def process_object_index(exr_path: Path, label_path: Path, viz_path: Path,
                         inst_path: Path, inst_viz_path: Path):
    """Derive semantic + instance masks from a single Object Index EXR."""
    raw = read_exr_float(exr_path)

    # Semantic mask
    semantic = pass_index_to_semantic(raw)
    Image.fromarray(semantic, mode="L").save(str(label_path))

    h, w = semantic.shape
    viz = np.zeros((h, w, 3), dtype=np.uint8)
    for cls_idx, color in CLASS_COLORS.items():
        viz[semantic == cls_idx] = color
    Image.fromarray(viz, mode="RGB").save(str(viz_path))

    # Instance mask (uint16 PNG)
    instance = pass_index_to_instance(raw)
    Image.fromarray(instance, mode="I;16").save(str(inst_path))

    # Instance visualization
    inst_viz = _instance_viz(instance)
    Image.fromarray(inst_viz, mode="RGB").save(str(inst_viz_path))


def main():
    dirs = {
        "images_png":     DATASET_DIR / "images_png",
        "semantic_label": DATASET_DIR / "masks" / "semantic_label",
        "semantic_viz":   DATASET_DIR / "masks" / "semantic_viz",
        "instance_id":    DATASET_DIR / "masks" / "instance_id",
        "instance_viz":   DATASET_DIR / "masks" / "instance_viz",
    }
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)

    # RGB images
    img_exrs = sorted((DATASET_DIR / "images").glob("*.exr"))
    print(f"Converting {len(img_exrs)} RGB images...")
    for p in img_exrs:
        stem = p.stem.rstrip("_")
        exr_to_rgb_png(p, dirs["images_png"] / f"{stem}.png")

    # Object Index → semantic + instance masks
    idx_exrs = sorted((DATASET_DIR / "masks" / "object_index").glob("*.exr"))
    print(f"Converting {len(idx_exrs)} object index masks → semantic + instance...")
    for p in idx_exrs:
        stem = p.stem.rstrip("_")
        process_object_index(
            p,
            dirs["semantic_label"] / f"{stem}.png",
            dirs["semantic_viz"]   / f"{stem}.png",
            dirs["instance_id"]    / f"{stem}.png",
            dirs["instance_viz"]   / f"{stem}.png",
        )

    print("\nDone.")
    for name, d in dirs.items():
        count = len(list(d.glob("*.png")))
        print(f"  {name}: {count} PNGs → {d}")


if __name__ == "__main__":
    main()
