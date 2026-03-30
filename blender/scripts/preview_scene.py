"""
preview_scene.py
----------------
Opens Blender with the froth scene built and ready to inspect.
Run WITHOUT --background so the Blender GUI stays open.

Usage:
  blender --python blender/scripts/preview_scene.py

In the Blender GUI you can:
  - Press NUMPAD 0  → camera view (top-down froth view)
  - Press SPACE     → play animation (if keyframes exist)
  - Press Z         → toggle rendered / solid / wireframe viewport
  - Press F12       → render single frame
"""

import bpy
import sys
import os
import json

SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
sys.path.insert(0, SCRIPT_DIR)

import scene_setup

def load_config():
    path = os.path.join(PROJECT_ROOT, "config", "dataset_config.json")
    with open(path) as f:
        return json.load(f)

cfg     = load_config()
cam_cfg = cfg["camera"]
bub_cfg = cfg["bubbles"]
cell_cfg= cfg["cell"]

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
    "samples":        16,                       # low samples for fast preview
    "output_dir":     "/tmp/froth_preview",     # throwaway output
    "seed":           cfg["dataset"]["seed"],
    "weir":           cfg.get("weir", {}),
    "hdri":           cfg.get("hdri", {}),
}

scene_setup.build_scene(scene_cfg)

# Set viewport to camera view
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        for space in area.spaces:
            if space.type == "VIEW_3D":
                space.region_3d.view_perspective = "CAMERA"

print("[preview_scene] Scene ready. Press NUMPAD 0 for camera view, Z for render preview.")
