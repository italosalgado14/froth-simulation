# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Synthetic dataset generator for flotation cell froth segmentation. Uses Blender 5.0 (headless, Cycles GPU) to render realistic froth images with pixel-perfect segmentation masks for training deep learning models.

## Commands

### Full pipeline (clean → render → convert → verify)
```bash
bash run_pipeline.sh
```

### Individual steps
```bash
# Generate dataset (headless Blender)
blender --background --python blender/scripts/generate_dataset.py

# Convert EXR renders to PNG images + masks
uv run python tools/exr_to_png_mask.py

# Verify dataset integrity and class distribution
uv run python tools/verify_dataset.py

# Clean previous outputs (--all includes analysis/, --dry for preview)
uv run python tools/clean_dataset.py --all

# Preview scene in Blender GUI (interactive, low samples)
blender --python blender/scripts/preview_scene.py

# Assemble frames into video
uv run python tools/make_video.py --fps 5

# Compare real vs simulated images (colorimetry, LBP texture)
uv run python tools/compare_real_vs_sim.py

# Download HDRI environment map
uv run python tools/download_hdri.py --name industrial_workshop_foundry
```

### Dependencies
- **Blender scripts** (`blender/scripts/`): run inside Blender's bundled Python — no pip packages, no yaml. Use JSON for config.
- **Post-processing tools** (`tools/`): run with `uv run python`. Require: `numpy`, `opencv-python`, `matplotlib`, `OpenEXR`, `Pillow`. Install via `uv pip install -r requirements.txt` plus `uv pip install OpenEXR Pillow`.

## Architecture

### Two-runtime design
The project has two separate Python runtimes that cannot share packages:

1. **Blender Python** (`blender/scripts/`): Runs inside Blender's embedded interpreter. Only `bpy`, `bmesh`, `mathutils`, and stdlib are available. Config must be JSON (no yaml).
2. **System Python** (`tools/`): Runs via `uv run`. Has access to numpy, OpenCV, matplotlib, OpenEXR, etc.

The bridge between them is the filesystem: Blender writes EXR files to `dataset/`, then `tools/` scripts read and convert them.

### Blender scripts flow
- `generate_dataset.py` — Main entry point. Loads config, calls `scene_setup.build_scene()` once, then loops: move bubbles → randomize lighting/material → render frame.
- `scene_setup.py` — Builds the full 3D scene: tank geometry, liquid surface, bubble spawning (log-normal size distribution + Poisson-disk packing), weir/trough topography, camera, lighting, HDRI environment, compositor nodes for Object Index pass output.
- `randomize.py` — Per-frame domain randomization: lighting energy/angle, liquid material color/roughness, HDRI rotation. Camera stays static.
- `preview_scene.py` — Opens GUI for visual inspection (low samples).

### Instance segmentation via Object Index pass
Each bubble gets a unique `pass_index = 10 + i`. The compositor writes a single Object Index EXR per frame. Post-processing (`exr_to_png_mask.py`) splits this into:
- Semantic masks: pass_index {0→background, 1→froth_surface, 3→cell_wall, ≥10→bubble(class 2)}
- Instance masks: each unique pass_index becomes a unique uint16 ID

### Bubble simulation
Bubbles are spawned once at scene init, then **moved** each frame (not respawned). `move_bubbles()` applies flow velocity + turbulence + boundary wrapping. `deform_bubbles()` pushes vertices at contact points to create Plateau borders (flat inter-bubble boundaries).

## Blender 5.0 API gotchas

These differ from 3.x/4.x documentation and tutorials:
- `scene.node_tree` → `scene.compositing_node_group` (must create manually via `bpy.data.node_groups.new("Compositor", "CompositorNodeTree")`)
- `node.base_path` → `node.directory`; `node.file_slots[0].path` → `node.file_name`
- File Output node `format.file_format` is locked to `OPEN_EXR_MULTILAYER` at node level. Per-item override: `item.override_node_format = True; item.format.file_format = "PNG"`
- Render layer output: `"IndexOB"` → `"Object Index"`
- New file output item: `file_output_items.new(socket_type, name)` → input at `node.inputs[0]`
- Particle system instances do NOT propagate `pass_index` — must create individual objects

## Configuration

All scene parameters live in `config/dataset_config.json`. Full reference: `config/dataset_config_reference.md`. Key sections: render, dataset, camera, bubbles (size distribution, packing, deformation), animation (flow), weir (topography), lighting, hdri, classes.

## Dataset output

```
dataset/
  images/              # Raw EXR from Blender
  images_png/          # uint8 RGB PNGs
  masks/
    semantic_label/    # uint8 PNG, pixel = class index 0-3
    instance_id/       # uint16 PNG, unique ID per object
    semantic_viz/      # Color-coded visualization
    instance_viz/      # Random-color overlay
  annotations/
    metadata.json      # Per-frame camera, bubble count, classes
  analysis/            # Real vs sim comparison outputs
```
