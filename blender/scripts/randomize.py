"""
randomize.py  (iteration 2)
----------------------------
Domain randomization utilities.

Iteration 2 changes:
  - Camera is NOW STATIC (set once in generate_dataset.py, not randomized per frame).
  - randomize_camera() kept for optional full-randomization mode.
  - apply_frame() replaces apply_all(): randomizes lighting + liquid material
    per frame for domain diversity. Bubble movement is handled by scene_setup.move_bubbles().
"""

import bpy
import random
import math
from mathutils import Vector


def randomize_camera(cam_obj, cfg):
    """Full camera randomization (used once at scene init for static mode).
    angle convention: 0 = straight down, 90 = horizontal.
    """
    height    = cfg.get("height",    1.5)
    angle_deg = cfg.get("angle",     15)
    fov_deg   = cfg.get("fov",       60)

    offset_y = height * math.sin(math.radians(angle_deg))
    cam_obj.location = Vector((0, -offset_y, height))
    cam_obj.rotation_euler = (math.radians(angle_deg), 0, 0)
    cam_obj.data.angle = math.radians(fov_deg)


def randomize_lighting(sun, area, cfg):
    s_min = cfg.get("sun_energy_min", 2.0)
    s_max = cfg.get("sun_energy_max", 5.0)
    fixed = cfg.get("fixed", False)

    sun.data.energy = random.uniform(s_min, s_max)

    if not fixed:
        sun.rotation_euler = (
            math.radians(random.uniform(35, 65)),
            0,
            math.radians(random.uniform(0, 360)),
        )

        area.data.energy = random.uniform(20, 60)
        area.rotation_euler = (
            math.radians(random.uniform(0, 30)),
            0,
            math.radians(random.uniform(0, 360)),
        )


def randomize_hdri_rotation():
    """Rotate HDRI environment map randomly for varied reflections each frame."""
    world = bpy.context.scene.world
    if world is None or not world.use_nodes:
        return
    for node in world.node_tree.nodes:
        if node.type == "MAPPING":
            node.inputs["Rotation"].default_value[2] = math.radians(random.uniform(0, 360))
            break


def randomize_liquid_material(liquid_obj):
    """Vary slurry darkness and texture between frames.

    The liquid material uses a node chain: Voronoi+Noise → MixRGB → ColorRamp → BSDF.
    Setting BSDF Base Color default_value has no effect when a node is connected.
    Instead we vary:
      - MixRGB Fac: shifts the balance between voronoi clusters and noise grain
      - ColorRamp dark endpoint: overall darkness variation
      - BSDF Roughness: slight wet/matte variation
    """
    mat = liquid_obj.data.materials[0]
    nodes = mat.node_tree.nodes

    # Vary texture mix balance
    mix_node = None
    for n in nodes:
        if n.type == "MIX_RGB":
            mix_node = n
            break
    if mix_node is not None:
        mix_node.inputs["Fac"].default_value = random.uniform(0.35, 0.70)

    # Vary ColorRamp dark endpoint (overall slurry darkness)
    ramp_node = None
    for n in nodes:
        if n.type == "VALTORGB":
            ramp_node = n
            break
    if ramp_node is not None:
        v = random.uniform(0.04, 0.12)
        warm = random.uniform(-0.005, 0.005)
        ramp_node.color_ramp.elements[0].color = (v, v - 0.008 + warm, v - 0.018 + warm, 1)

    # Vary roughness
    bsdf = nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Roughness"].default_value = random.uniform(0.75, 0.95)


def apply_frame(sun, area, liquid_obj, light_cfg=None, frame_seed=None):
    """
    Per-frame update for static-camera mode.
    Randomizes lighting, liquid material, and HDRI rotation each frame
    for domain diversity. Bubble movement is handled separately by move_bubbles().
    """
    if frame_seed is not None:
        random.seed(frame_seed)

    if light_cfg is None:
        light_cfg = {}

    randomize_lighting(sun, area, light_cfg)
    randomize_liquid_material(liquid_obj)
    randomize_hdri_rotation()


# ---------------------------------------------------------------------------
# Legacy: kept for backward compatibility / full-random mode
# ---------------------------------------------------------------------------

def apply_all(cam_obj, sun, area, liquid_obj,
              cam_cfg, light_cfg, bubble_cfg, frame_seed=None):
    """Full randomization including camera — used in non-static mode."""
    if frame_seed is not None:
        random.seed(frame_seed)

    randomize_camera(cam_obj, cam_cfg)
    randomize_lighting(sun, area, light_cfg)
    randomize_liquid_material(liquid_obj)

    count = random.randint(
        bubble_cfg.get("count_min", bubble_cfg.get("count", 300)),
        bubble_cfg.get("count_max", bubble_cfg.get("count", 300)),
    )
    return {"bubble_count": count, "frame_seed": frame_seed}
