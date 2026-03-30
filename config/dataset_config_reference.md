# Dataset Configuration Reference

Complete reference for every parameter in `config/dataset_config.json`.

All dimensional values (radius, width, height, position) are in **meters** within Blender's coordinate system. The flotation cell is centered at the origin.

---

## `render` — Blender render engine settings

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `resolution_x` | int | 1024 | Output image width in pixels. |
| `resolution_y` | int | 1024 | Output image height in pixels. |
| `samples` | int | 32 | Cycles path-tracing samples per pixel. Higher = less noise but slower. **32** for development, **128-256** for production-quality datasets. |
| `engine` | string | `"CYCLES"` | Blender render engine. Must be `"CYCLES"` (GPU ray tracing). EEVEE is not supported. |

---

## `dataset` — Output and generation control

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `num_images` | int | 100 | Number of frames to render. Each frame has slightly different bubble positions (flow simulation), lighting, and liquid material. |
| `output_dir` | string | `"dataset"` | Root directory for all outputs (relative to project root). Subdirectories `images/`, `masks/object_index/`, and `annotations/` are created automatically. |
| `seed` | int | 42 | Base random seed for reproducibility. Frame `i` uses seed `seed + i`. Controls bubble placement, sizes, material variants, and randomization. Same seed = identical dataset. |

---

## `camera` — Static top-down camera

The camera looks down at the froth surface from above, simulating an industrial overhead camera mounted above the flotation cell.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `height` | float | 0.75 | Camera height above the froth surface in meters. Lower = closer/more detail, higher = wider field of view. |
| `angle` | float | 5 | Tilt angle from vertical in degrees. **0** = perfectly straight down, **90** = horizontal. Small values (5-15) give a nearly top-down view with slight perspective. |
| `fov` | float | 60 | Field of view in degrees. Controls how much of the cell is visible. Wider FOV shows more area but with more distortion at edges. |
| `static` | bool | true | When `true`, camera position is fixed for all frames. When `false`, camera is re-randomized each frame via `randomize.apply_all()`. Always use `true` for flow-simulation datasets. |

---

## `bubbles` — Bubble spawning and size distribution

Bubbles are spawned using a **log-normal size distribution** with Poisson-disk packing (rejection sampling). Sizes are clamped to `[radius_small_min, radius_large_max]`.

### Size parameters

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `count` | int | 800 | Target number of main bubbles to place. Actual count may be lower if the surface is saturated (packing can't fit more). |
| `radius_small_min` | float | 0.0005 | Minimum bubble radius (0.5 mm). Bubbles smaller than this are clamped up. Sets the lower bound of the size distribution. |
| `radius_small_max` | float | 0.012 | **Median** of the log-normal distribution (12 mm). Most bubbles cluster near this size. |
| `radius_large_min` | float | 0.012 | Minimum radius considered "large". In practice, with the log-normal distribution this equals `radius_small_max` and serves as a distribution parameter. |
| `radius_large_max` | float | 0.055 | Maximum bubble radius (55 mm). The upper clamp of the size distribution. Occasional very large bubbles appear in the right tail. |

### Packing parameters

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `overlap_factor` | float | 0.85 | Packing tightness. **1.0** = bubbles just touching (no overlap), **0.85** = 15% overlap allowed, **>1.0** = gap between bubbles (e.g. 1.1 = 10% gap). Lower values create denser foam. Range: 0.3 (very tight) to 1.2 (spaced out). |
| `max_attempts` | int | 150 | Maximum random placement attempts per bubble before giving up. Higher = more bubbles placed but slower generation. 60-150 is a good range. |
| `deferred_retry` | bool | false | When `true`, bubbles that fail initial placement get a second attempt with relaxed overlap (`overlap_factor * 0.7`). When `false`, strictly respects `overlap_factor` for all bubbles — no exceptions. |

### Gap fillers

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `gap_filler_count` | int | 3750 | Number of extra tiny bubbles to place in remaining gaps after the main pass. Sizes in the lower 40% of the small range. Simulates the tiny bubbles that fill every crevice in real foam. |
| `gap_filler_overlap` | float/null | `null` | Overlap factor specifically for gap-filler bubbles. When `null`, uses the same `overlap_factor` as main bubbles (no extra intersection). Set lower (e.g. 0.35) to let gap fillers squeeze into tighter spaces — but this **will cause visual intersections**. |

### Shape & deformation

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `xy_stretch` | float | 0.0 | Per-bubble random XY stretch range. **0.0** = perfectly circular bubbles, **0.15** = ±15% random oval/elliptical stretch. Higher values add natural shape variation but may cause visual intersections not accounted for by `overlap_factor`. To compensate, increase `overlap_factor` by the same amount (e.g. `xy_stretch: 0.15` + `overlap_factor: 1.15`). |
| `deform_bubbles` | bool | false | Enable/disable Plateau border deformation. When `true`, bubble vertices are pushed outward at contact points to create flat inter-bubble boundaries (realistic packed-foam look). When `false`, bubbles remain as perfect spheroids — no vertex modification. |
| `deform_strength` | float | 0.6 | How aggressively vertices are pushed at contact points. Range 0.0–1.0. **0.3** = subtle flattening, **0.6** = moderate (default), **0.9** = very flat contact patches. Only used when `deform_bubbles` is `true`. |
| `deform_neighbor_scale` | float | 0.90 | How close a vertex must be to a neighbor's radius to trigger deformation. **0.80** = only very deep penetrations deform (narrow flat zones), **0.90** = moderate (default), **0.95** = deformation starts early (wide flat zones). Only used when `deform_bubbles` is `true`. |

### Intersection control summary

To **avoid all intersections** between bubbles:
```json
"overlap_factor": 1.0,      // or higher for gaps
"gap_filler_overlap": null,  // inherits overlap_factor
"xy_stretch": 0.0,           // no oval stretch
"deferred_retry": false,     // no relaxed retry
"deform_bubbles": false       // no vertex deformation
```

To get **realistic packed foam** (with natural overlaps/contacts):
```json
"overlap_factor": 0.55,      // 45% overlap
"gap_filler_overlap": 0.35,  // tight gap fills
"xy_stretch": 0.15,          // oval bubbles
"deferred_retry": true,      // fill more gaps
"deform_bubbles": true        // flat Plateau borders
```

### Size distribution diagram

```
Frequency
  |
  |  ████
  | ██████
  |████████
  |██████████
  |████████████
  |██████████████
  |████████████████████
  +-----|---------|---------->  radius
    0.0005   0.012        0.055
     (min)   (median)     (max)
```

---

## `animation` — Bubble flow dynamics

Controls how bubbles move between frames. Flow simulates froth drifting toward the weir.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `flow_x` | float | 0.008 | Base flow velocity in X (meters per frame). Bubbles drift toward the weir (negative X direction). Higher = faster flow. With weir enabled, a velocity gradient scales this (fast far from weir, slow near it). |
| `flow_y` | float | 0.003 | Lateral drift velocity in Y (meters per frame). Gentle sideways movement simulating uneven agitation. Bubbles wrap at Y boundaries. |
| `turbulence` | float | 0.003 | Random per-bubble velocity noise (meters per frame). Added to both X and Y as `uniform(-turbulence, +turbulence)`. Creates natural irregularity in flow — real froth doesn't move uniformly. |

---

## `weir` — Overflow weir (cell/trough divider)

The weir is the raised bar that separates the flotation cell (right side, where froth accumulates) from the trough/launder (left side, where overflow drains). This creates the characteristic two-level topography of real flotation cells.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `enabled` | bool | true | Enable/disable the weir. When `false`, the scene is a single flat cell with uniform flow. |
| `x_position` | float | -0.15 | X coordinate of the weir center. Negative = left of cell center. Typically placed ~25-30% from the left edge. |
| `angle_deg` | float | 5 | Rotation of the weir around Z axis in degrees. Slight angle makes it non-parallel to Y axis, matching real installations. |
| `height` | float | 0.06 | Height of the weir lip above the cell liquid surface (60 mm). Froth must rise above this to overflow. |
| `bar_width` | float | 0.015 | Cross-section width of the weir bar (15 mm). Bubbles cannot occupy this zone. |
| `trough_z_offset` | float | -0.06 | Vertical offset of the trough liquid surface relative to the cell surface. Negative = lower. The trough is 60 mm below the cell level. |
| `cascade_width` | float | 0.08 | Horizontal distance over which the froth surface transitions from weir lip height down to trough level. Uses a smoothstep curve. |
| `dome_height` | float | 0.025 | Maximum height of the froth dome above z=0 near the weir lip. Froth piles up as it approaches the weir, creating a dome profile. |
| `dome_width` | float | 0.18 | How far (in X) the dome effect extends from the weir into the cell side. Beyond this distance, bubbles sit at z=0. |

### Topography cross-section (X axis)

```
     z
     |      dome_height
     |         /\
     |        /  \
  0  |-------/    \--- weir lip (height)
     |                 \
     |                  \--- cascade (smoothstep)
     |                   \
trough_z |                \_______________ trough level
     |
     +-----|-----|-----|-----|--------> x
        -0.5  trough  weir  cell   +0.5
                      -0.15
```

---

## `cell` — Flotation cell tank dimensions

Physical dimensions of the rectangular flotation cell.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `width` | float | 1.0 | Cell width in X (1 meter). The tank extends from -0.5 to +0.5. |
| `length` | float | 1.0 | Cell length in Y (1 meter). The tank extends from -0.5 to +0.5. |
| `depth` | float | 0.5 | Cell depth below the liquid surface (0.5 meters). Visible as the tank walls below the froth. |

---

## `lighting` — Scene illumination

Controls the sun and area lamps. Per-frame randomization is handled by `randomize.apply_frame()`.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `sun_energy_min` | float | 8.0 | Minimum sun lamp energy (Blender units). Each frame, sun energy is randomized between min and max. Set both equal for fixed sun intensity. |
| `sun_energy_max` | float | 8.0 | Maximum sun lamp energy. When `min == max`, sun intensity is constant across all frames. |
| `fixed` | bool | true | When `true`, sun angle and area lamp are **not** randomized per frame — only sun energy varies (between min/max). When `false`, sun angle (35-65 elevation, 0-360 azimuth) and area lamp (energy 20-60, angle 0-30) are fully randomized each frame. |

### Lighting setup

- **Sun_Key**: Directional sun lamp. Energy 8.0, angle (55, 0, 40) degrees. Creates the primary specular highlight on each bubble dome.
- **Area_Fill**: Area lamp (0.4m size). Energy 35. Provides softer fill light from the opposite side.
- **HDRI environment**: Ambient reflections (see `hdri` section). Rotation randomized per frame.
- **World ambient**: 0.08 strength procedural sky (fallback when no HDRI).

---

## `hdri` — Environment lighting (HDRI map)

Optional HDRI environment map for realistic ambient reflections on bubble surfaces. Downloaded via `tools/download_hdri.py`.

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| `path` | string | `"config/hdri/..."` | Path to the HDRI `.exr` file, relative to project root. If the file doesn't exist, falls back to procedural sky. |
| `strength` | float | 0.12 | HDRI environment brightness. Keep low (0.05-0.20) so the HDRI provides ambient reflections without overpowering the sun/area lamps. Higher values make the scene brighter overall. |
| `rotation` | float | 0 | Initial Z rotation of the HDRI in degrees. Controls the direction of environment lighting. **Note:** Per-frame HDRI rotation randomization (0-360) is applied automatically by `apply_frame()`, so this only affects frame 0. |

### Recommended HDRIs

| Name | Character |
|------|-----------|
| `industrial_workshop_foundry` | Warm industrial interior (default) |
| `machine_shop_02` | Metallic factory floor |
| `small_empty_room_3` | Neutral enclosed space |
| `kloppenheim_06` | Overcast outdoor, neutral grey sky |

---

## `classes` — Segmentation class definitions

Maps class index to class name. Used in metadata and post-processing (`exr_to_png_mask.py`).

| Index | Name | Blender `pass_index` | Description |
|-------|------|---------------------|-------------|
| 0 | `background` | 0 | Empty space, sky, anything not part of the cell |
| 1 | `froth_surface` | 1 | Liquid surface planes (cell + trough) and collapsed froth |
| 2 | `bubble` | 10+ (unique per bubble) | Individual bubble objects. Each gets `pass_index = 10 + i` for instance segmentation |
| 3 | `cell_wall` | 3 | Tank walls and weir bar |

### Pass index mapping in post-processing

```
pass_index 0        -> class 0 (background)
pass_index 1        -> class 1 (froth_surface)
pass_index 3        -> class 3 (cell_wall)
pass_index >= 10    -> class 2 (bubble), instance_id = pass_index - 10 + 3
```
