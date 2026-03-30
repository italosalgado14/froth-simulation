"""
generate_dataset.py  (iteration 2)
------------------------------------
Main dataset generation loop.

Usage (headless):
  blender --background --python generate_dataset.py

Iteration 2 changes vs iteration 1:
  - Camera is set ONCE at scene init and never moved (static camera).
  - Bubbles are spawned ONCE and then MOVED each frame via move_bubbles()
    instead of being destroyed and re-spawned. This simulates bubble flow.
  - Per-frame randomization is lighting + liquid material only.
  - Config keys updated: camera uses {height, angle, fov} (not min/max ranges);
    bubbles use {count, radius_small_*, radius_large_*, large_fraction}.
"""

import bpy
import sys
import os
import json
import random
import math

SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
sys.path.insert(0, SCRIPT_DIR)

import scene_setup
import randomize as rnd


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

def load_config(path=None):
    if path is None:
        path = os.path.join(PROJECT_ROOT, "config", "dataset_config.json")
    with open(path) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Output paths
# ---------------------------------------------------------------------------

def set_output_paths(frame_id, dataset_dir):
    """Update compositor file_name prefix so Blender writes frame_XXXXX_0000.ext."""
    tree = bpy.context.scene.compositing_node_group
    prefix = f"frame_{frame_id:05d}_"
    for node in tree.nodes:
        if node.type == "OUTPUT_FILE":
            node.file_name = prefix
    bpy.context.scene.frame_current = 0


# ---------------------------------------------------------------------------
# Metadata
# ---------------------------------------------------------------------------

def collect_frame_metadata(frame_id, cam_obj, bubble_count, cfg):
    cam = cam_obj.data
    return {
        "id": frame_id,
        "filename":      f"frame_{frame_id:05d}_0000.exr",
        "mask_instance": f"frame_{frame_id:05d}_0000.exr",
        "mask_semantic": f"frame_{frame_id:05d}_0000.exr",
        "camera": {
            "location":       list(cam_obj.location),
            "rotation_euler": list(cam_obj.rotation_euler),
            "fov_deg":        math.degrees(cam.angle),
        },
        "bubble_count": bubble_count,
        "classes": cfg["classes"],
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    cfg        = load_config()
    dataset_dir = os.path.abspath(
        os.path.join(PROJECT_ROOT, cfg["dataset"]["output_dir"])
    )

    for sub in ["images", "masks/object_index", "annotations"]:
        os.makedirs(os.path.join(dataset_dir, sub), exist_ok=True)

    cam_cfg    = cfg["camera"]
    bub_cfg    = cfg["bubbles"]
    anim_cfg   = cfg.get("animation", {})
    cell_cfg   = cfg["cell"]
    weir_cfg   = cfg.get("weir", {})
    light_cfg  = cfg.get("lighting", {})
    base_seed  = cfg["dataset"]["seed"]

    # ---- Build scene -------------------------------------------------------
    scene_cfg = {
        "width":          cell_cfg["width"],
        "length":         cell_cfg["length"],
        "depth":          cell_cfg["depth"],
        "bubble_count":   bub_cfg["count"],
        "r_small_min":    bub_cfg["radius_small_min"],
        "r_small_max":    bub_cfg["radius_small_max"],
        "r_large_min":    bub_cfg["radius_large_min"],
        "r_large_max":    bub_cfg["radius_large_max"],
        "large_fraction": bub_cfg.get("large_fraction", 0.20),
        "overlap_factor": bub_cfg.get("overlap_factor", 0.70),
        "max_attempts":   bub_cfg.get("max_attempts",   60),
        "gap_filler_count":   bub_cfg.get("gap_filler_count", 0),
        "gap_filler_overlap": bub_cfg.get("gap_filler_overlap", None),
        "xy_stretch":         bub_cfg.get("xy_stretch", 0.0),
        "deferred_retry":     bub_cfg.get("deferred_retry", False),
        "deform_bubbles":     bub_cfg.get("deform_bubbles", True),
        "camera_height":  cam_cfg["height"],
        "camera_angle":   cam_cfg["angle"],
        "fov":            cam_cfg["fov"],
        "samples":        cfg["render"]["samples"],
        "output_dir":     dataset_dir,
        "seed":           base_seed,
        "weir":           cfg.get("weir", {}),
        "hdri":           cfg.get("hdri", {}),
    }

    tank, liquid, bubbles = scene_setup.build_scene(scene_cfg)

    cam_obj = bpy.data.objects["Camera_Main"]
    sun     = bpy.data.objects["Sun_Key"]
    area    = bpy.data.objects["Area_Fill"]

    num_images = cfg["dataset"]["num_images"]
    metadata   = []

    print(f"[generate_dataset] Static camera — {num_images} frames — bubbles flow via move_bubbles()")
    print(f"[generate_dataset] Output → {dataset_dir}")

    # ---- Render loop -------------------------------------------------------
    for i in range(num_images):
        frame_id   = i
        frame_seed = base_seed + i

        # Frame 0: bubbles already spawned + deformed by build_scene.
        # Frame 1+: move bubbles + liquid waves to next position, then re-deform.
        if i > 0:
            scene_setup.move_bubbles(bubbles, anim_cfg, cell_cfg, seed=frame_seed,
                                    weir_cfg=weir_cfg)
            scene_setup.animate_liquid_surfaces(anim_cfg, frame_index=i)
            if bub_cfg.get("deform_bubbles", True):
                scene_setup.deform_bubbles(
                    bubbles,
                    push_strength=bub_cfg.get("deform_strength", 0.6),
                    neighbor_scale=bub_cfg.get("deform_neighbor_scale", 0.90))

        # Randomize lighting and liquid material (camera stays fixed)
        rnd.apply_frame(sun, area, liquid, light_cfg=light_cfg,
                        frame_seed=frame_seed)

        # Set output file names
        set_output_paths(frame_id, dataset_dir)

        # Render
        bpy.ops.render.render(write_still=False, use_viewport=False)

        meta = collect_frame_metadata(frame_id, cam_obj, len(bubbles), cfg)
        metadata.append(meta)

        pct = (i + 1) / num_images * 100
        print(f"  [{pct:5.1f}%] frame {frame_id:05d}")

    # ---- Save metadata -----------------------------------------------------
    meta_path = os.path.join(dataset_dir, "annotations", "metadata.json")
    with open(meta_path, "w") as f:
        json.dump(metadata, f, indent=2)

    print(f"[generate_dataset] Done. Metadata → {meta_path}")


if __name__ == "__main__":
    main()
