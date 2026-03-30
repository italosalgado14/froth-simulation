"""
scene_setup.py  (iteration 2)
------------------------------
Creates and manages the flotation cell scene in Blender:
  - Rectangular tank (cell walls)
  - Dark slurry liquid surface
  - Bubble layer — bimodal size distribution, flattened spheres
  - Static top-down camera
  - Lighting

Key changes vs iteration 1:
  - spawn_bubbles(): bimodal sizes (small dense carpet + scattered large bubbles),
    each bubble flattened in Z to mimic real oval/squished froth bubbles.
  - move_bubbles(): translate existing bubbles by a flow vector + turbulence each
    frame; wrap at cell borders. Replaces clear+respawn for animation.
  - make_bubble_material(): stronger specular / Fresnel for wet-bubble look.
  - make_liquid_material(): darker slurry matching real images.
"""

import bpy
import bmesh
import math
import random
from mathutils import Vector


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)


def set_active(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


def _base_z(x, weir_x, weir_half, weir_height, trough_z, cascade_width,
            dome_height=0.025, dome_width=0.18):
    """Return the froth surface height at a given x position.

    Cell side (right of weir): gentle dome rising toward weir lip
    Cascade zone: smoothstep from weir_height down to trough_z
    Trough (left of weir, past cascade): trough_z

    dome_height: max height of the froth dome above z=0 near the weir.
    dome_width:  how far (in x) the dome effect extends from the weir.
    """
    if x >= weir_x + weir_half:
        # Cell side: dome rises as x approaches the weir
        dist_to_weir = x - (weir_x + weir_half)
        if dist_to_weir < dome_width:
            # Exponential rise toward weir lip
            t = 1.0 - dist_to_weir / dome_width
            return dome_height * t * t  # quadratic curve
        return 0.0
    elif x >= weir_x - weir_half:
        return dome_height  # weir zone: at dome peak height
    else:
        dist = (weir_x - weir_half) - x
        if dist < cascade_width:
            t = dist / cascade_width
            t = t * t * (3 - 2 * t)  # smoothstep
            # Cascade from dome_height (weir lip) down to trough_z
            return dome_height * (1 - t) + trough_z * t
        else:
            return trough_z


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------

def create_cell_tank(width=1.0, length=1.0, depth=0.5, wall_thickness=0.02):
    """Rectangular flotation cell tank (open top)."""
    bm = bmesh.new()
    hw, hl, wt = width / 2, length / 2, wall_thickness

    verts_outer = [
        Vector((-hw - wt, -hl - wt, -depth)),
        Vector(( hw + wt, -hl - wt, -depth)),
        Vector(( hw + wt,  hl + wt, -depth)),
        Vector((-hw - wt,  hl + wt, -depth)),
        Vector((-hw - wt, -hl - wt, 0)),
        Vector(( hw + wt, -hl - wt, 0)),
        Vector(( hw + wt,  hl + wt, 0)),
        Vector((-hw - wt,  hl + wt, 0)),
    ]
    verts_inner = [
        Vector((-hw, -hl, -depth)),
        Vector(( hw, -hl, -depth)),
        Vector(( hw,  hl, -depth)),
        Vector((-hw,  hl, -depth)),
        Vector((-hw, -hl, 0)),
        Vector(( hw, -hl, 0)),
        Vector(( hw,  hl, 0)),
        Vector((-hw,  hl, 0)),
    ]

    vo = [bm.verts.new(v) for v in verts_outer]
    vi = [bm.verts.new(v) for v in verts_inner]

    bm.faces.new([vi[0], vi[1], vi[2], vi[3]])  # floor

    wall_quads = [
        [vi[0], vi[4], vi[5], vi[1]],
        [vi[1], vi[5], vi[6], vi[2]],
        [vi[2], vi[6], vi[7], vi[3]],
        [vi[3], vi[7], vi[4], vi[0]],
    ]
    for q in wall_quads:
        bm.faces.new(q)

    mesh = bpy.data.meshes.new("CellTankMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("CellTank", mesh)
    bpy.context.collection.objects.link(obj)
    obj.pass_index = 3
    return obj


def create_weir(width=1.0, length=1.0, weir_cfg=None):
    """
    Diagonal overflow weir — the raised ridge visible in every reference image.

    The weir runs roughly parallel to the Y axis with a slight angle,
    positioned ~25% from the left edge of the cell. Froth piles up on the
    right (accumulation) side and overflows/drains on the left.

    weir_cfg keys:
      x_position: X offset from center (negative = left side). Default -0.15.
      angle_deg:  rotation around Z axis. Default 5.
      height:     how far the weir lip protrudes above the liquid. Default 0.04.
      bar_width:  cross-section width of the weir bar. Default 0.025.
    """
    if weir_cfg is None:
        weir_cfg = {}

    x_pos     = weir_cfg.get("x_position", -0.15)
    angle_deg = weir_cfg.get("angle_deg",  5.0)
    height    = weir_cfg.get("height",     0.04)
    bar_width = weir_cfg.get("bar_width",  0.025)

    trough_z  = weir_cfg.get("trough_z_offset", -0.06)

    hl = length / 2
    # Bar extends the full length of the cell plus a small overshoot
    bar_length = length + 0.04

    bm = bmesh.new()
    hw = bar_width / 2
    # Weir extends down to trough floor so the wall is visible at the lower level
    z_bottom = trough_z - 0.02
    z_top = height

    # 8 verts for a box
    verts = [
        bm.verts.new(Vector((-hw, -bar_length / 2, z_bottom))),
        bm.verts.new(Vector(( hw, -bar_length / 2, z_bottom))),
        bm.verts.new(Vector(( hw,  bar_length / 2, z_bottom))),
        bm.verts.new(Vector((-hw,  bar_length / 2, z_bottom))),
        bm.verts.new(Vector((-hw, -bar_length / 2, z_top))),
        bm.verts.new(Vector(( hw, -bar_length / 2, z_top))),
        bm.verts.new(Vector(( hw,  bar_length / 2, z_top))),
        bm.verts.new(Vector((-hw,  bar_length / 2, z_top))),
    ]

    # 6 faces (closed box)
    bm.faces.new([verts[0], verts[1], verts[2], verts[3]])  # bottom
    bm.faces.new([verts[4], verts[7], verts[6], verts[5]])  # top
    bm.faces.new([verts[0], verts[4], verts[5], verts[1]])  # front
    bm.faces.new([verts[2], verts[6], verts[7], verts[3]])  # back
    bm.faces.new([verts[0], verts[3], verts[7], verts[4]])  # left
    bm.faces.new([verts[1], verts[5], verts[6], verts[2]])  # right

    mesh = bpy.data.meshes.new("WeirMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Weir", mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = (x_pos, 0, 0)
    obj.rotation_euler = (0, 0, math.radians(angle_deg))
    obj.pass_index = 3  # cell_wall class

    # Wet metal material — similar to tank but wetter (lower roughness)
    mat = bpy.data.materials.new("Mat_Weir")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.12, 0.11, 0.10, 1)
    bsdf.inputs["Metallic"].default_value = 0.8
    bsdf.inputs["Roughness"].default_value = 0.30
    mat.node_tree.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    obj.data.materials.append(mat)

    print(f"[create_weir] x={x_pos}, angle={angle_deg}°, "
          f"height={height}, width={bar_width}")
    return obj


def create_liquid_surface(width=1.0, length=1.0, z=-0.02,
                          x_offset=0.0, x_width=None, name="LiquidSurface"):
    """Subdivided plane representing the slurry surface with wave displacement.

    x_offset: center X position of the plane.
    x_width:  width in X (defaults to full cell width).
    name:     object name (allows multiple liquid surfaces).

    The plane is subdivided and given a procedural displacement modifier
    so that animate_liquid_surfaces() can shift the texture offset each
    frame, producing scrolling waves that follow the bubble flow direction.
    """
    if x_width is None:
        x_width = width
    bpy.ops.mesh.primitive_plane_add(size=1, location=(x_offset, 0, z))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (x_width, length, 1)
    bpy.ops.object.transform_apply(scale=True)
    obj.pass_index = 1

    # Subdivide for displacement detail
    sub = obj.modifiers.new("Subdivide", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 5           # 32×32 = 1024 faces — smooth wave detail
    sub.render_levels = 5

    # --- Layer 1: medium-scale swell from bulk flow / recirculation ---
    tex_swell = bpy.data.textures.new(f"{name}_SwellTex", type="CLOUDS")
    tex_swell.noise_scale = 0.12
    tex_swell.noise_depth = 2
    tex_swell.noise_basis = "IMPROVED_PERLIN"

    disp_swell = obj.modifiers.new("SwellDisplace", "DISPLACE")
    disp_swell.texture = tex_swell
    disp_swell.strength = 0.018    # ~18mm swell peaks
    disp_swell.mid_level = 0.5
    disp_swell.direction = "Z"
    disp_swell.texture_coords = "OBJECT"

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x_offset, 0, z))
    empty_swell = bpy.context.active_object
    empty_swell.name = f"{name}_TexCtrl"
    disp_swell.texture_coords_object = empty_swell

    # --- Layer 2: fine choppy ripples from impeller agitation ---
    tex_chop = bpy.data.textures.new(f"{name}_ChopTex", type="VORONOI")
    tex_chop.noise_scale = 0.04     # high-frequency: small choppy ripples
    tex_chop.distance_metric = "DISTANCE"
    tex_chop.noise_intensity = 1.0

    disp_chop = obj.modifiers.new("ChopDisplace", "DISPLACE")
    disp_chop.texture = tex_chop
    disp_chop.strength = 0.008     # ~8mm choppy peaks (subtler than swell)
    disp_chop.mid_level = 0.5
    disp_chop.direction = "Z"
    disp_chop.texture_coords = "OBJECT"

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x_offset, 0, z))
    empty_chop = bpy.context.active_object
    empty_chop.name = f"{name}_ChopCtrl"
    disp_chop.texture_coords_object = empty_chop

    return obj


# ---------------------------------------------------------------------------
# Spatial grid for Poisson-disk bubble packing
# ---------------------------------------------------------------------------

class _SpatialGrid:
    """
    2D spatial hash for O(1) neighbor lookups during bubble placement.
    Each cell stores a list of (x, y, r) tuples.
    """

    def __init__(self, cell_size, xmin, xmax, ymin, ymax):
        self.cell_size = cell_size
        self.xmin, self.ymin = xmin, ymin
        self.nx = max(1, int((xmax - xmin) / cell_size) + 1)
        self.ny = max(1, int((ymax - ymin) / cell_size) + 1)
        self.grid = {}

    def _cell(self, x, y):
        ix = min(max(0, int((x - self.xmin) / self.cell_size)), self.nx - 1)
        iy = min(max(0, int((y - self.ymin) / self.cell_size)), self.ny - 1)
        return (ix, iy)

    def insert(self, x, y, r):
        cell = self._cell(x, y)
        self.grid.setdefault(cell, []).append((x, y, r))

    def can_place(self, x, y, r, overlap_factor):
        """
        Check if (x, y, r) can be placed without violating the minimum
        distance to any existing neighbor.

        overlap_factor controls packing tightness:
          1.0 = bubbles just touching (no overlap)
          0.7 = 30% overlap allowed (tight foam packing)
          0.5 = 50% overlap allowed
        """
        # Search radius: this bubble's r + maximum possible neighbor r.
        # We scan enough grid cells to cover this distance.
        search_cells = int(r / self.cell_size) + 2
        cx, cy = self._cell(x, y)

        for dx in range(-search_cells, search_cells + 1):
            gx = cx + dx
            if gx < 0 or gx >= self.nx:
                continue
            for dy in range(-search_cells, search_cells + 1):
                gy = cy + dy
                if gy < 0 or gy >= self.ny:
                    continue
                for nx, ny, nr in self.grid.get((gx, gy), ()):
                    min_dist = (r + nr) * overlap_factor
                    dist_sq = (x - nx) ** 2 + (y - ny) ** 2
                    if dist_sq < min_dist * min_dist:
                        return False
        return True


# ---------------------------------------------------------------------------
# Bubble mesh templates (Phase 4)
# ---------------------------------------------------------------------------

def _create_sphere_template(segments, ring_count):
    """Create a unit-radius UV sphere mesh (radius=1) as a reusable template.

    Smooth shading is baked into the mesh so specular highlights follow
    interpolated normals instead of flat facets.
    """
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=ring_count,
                              radius=1.0)
    # Enable smooth shading on all faces
    for face in bm.faces:
        face.smooth = True
    mesh = bpy.data.meshes.new(f"_BubbleTemplate_{segments}x{ring_count}")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


# --------- LOD tiers: (max_radius_threshold, segments, ring_count) ---------------#
# Smaller bubbles get fewer polygons — invisible at render resolution.

# Base configuration
# _BUBBLE_LODS = [
#     (0.010, 8,  4),
#     (0.025, 12, 6),
#     (0.040, 16, 8),
#     (1e9,   24, 12),
# ]

# Second configuration with more details
_BUBBLE_LODS = [
    (0.010, 16, 8),
    (0.025, 24, 12),
    (0.040, 32, 16),
    (1e9,   48, 24),
]
# ----------------------------------------------------------------------------------#

def _get_bubble_templates():
    """Lazily create and cache one template mesh per LOD tier."""
    templates = []
    for _, seg, rings in _BUBBLE_LODS:
        templates.append(_create_sphere_template(seg, rings))
    return templates


def _template_for_radius(templates, r):
    """Pick the appropriate LOD template for a given bubble radius."""
    for idx, (threshold, _, _) in enumerate(_BUBBLE_LODS):
        if r <= threshold:
            return templates[idx]
    return templates[-1]


def spawn_bubbles(count=300, width=1.0, length=1.0,
                  r_small_min=0.003, r_small_max=0.012,
                  r_large_min=0.018, r_large_max=0.065,
                  large_fraction=0.20,
                  seed=0,
                  overlap_factor=0.70,
                  max_attempts=60,
                  weir_x=None,
                  weir_bar_width=0.025,
                  weir_height=0.04,
                  trough_z=0.0,
                  cascade_width=0.08,
                  dome_height=0.025,
                  dome_width=0.18,
                  gap_filler_count=0,
                  gap_filler_overlap=None,
                  xy_stretch=0.0,
                  deferred_retry=True):
    """
    Spawn bubble objects on the froth surface using Poisson-disk packing.

    Placement algorithm:
      1. Generate all requested bubble sizes (log-normal distribution).
      2. Sort largest-first so big bubbles claim space before small ones.
      3. For each bubble, try random positions up to max_attempts times,
         rejecting placements that violate the minimum distance to existing
         neighbors (controlled by overlap_factor via _SpatialGrid).
      4. Small bubbles that fail initial placement get a second chance with
         a relaxed overlap factor (0.5) to fill remaining gaps.

    Uses pre-created template meshes (Phase 4) and mesh.copy() for speed.
    Scale (radius, xy stretch, z flatten) is baked into vertex data so
    obj.scale stays (1,1,1).

    overlap_factor: packing tightness (1.0 = touching, 0.7 = 30% overlap).
    max_attempts: placement tries per bubble before skipping.
    gap_filler_overlap: overlap factor for gap-filler bubbles. Defaults to
        overlap_factor (same as main bubbles). Set lower for tighter gap fills.
    xy_stretch: per-bubble random XY stretch range. 0.0 = perfect circles,
        0.15 = ±15% random stretch. Higher values make bubbles oval but may
        cause visual intersections beyond what overlap_factor accounts for.
    deferred_retry: if True, bubbles that fail first pass get a second attempt
        with relaxed overlap (overlap_factor * 0.7). Set False to strictly
        respect overlap_factor for all bubbles.
    weir_x: if set, X position of the weir. Bubbles avoid the weir strip
        and are sparser on the overflow side (x < weir_x).
    weir_bar_width: width of the weir exclusion zone.
    weir_height: height of the weir lip above cell liquid (for _base_z).
    trough_z: z offset for the trough liquid surface (negative = lower).
    cascade_width: distance over which bubbles transition from weir lip to trough.

    Each object gets pass_index = 10 + i (unique) for instance segmentation.
    Post-processing maps pass_index >= 10 → semantic class 2 (bubble).
    """
    rng = random.Random(seed)
    materials = make_bubble_materials(n_variants=12, seed=seed)
    hw, hl = width * 0.48, length * 0.48
    collection = bpy.context.collection
    templates = _get_bubble_templates()

    # Weir exclusion zone (bubbles cannot overlap the bar itself)
    if weir_x is not None:
        weir_half = weir_bar_width / 2 + 0.005  # small margin around bar
        weir_xmin = weir_x - weir_half
        weir_xmax = weir_x + weir_half
    else:
        weir_xmin = weir_xmax = None

    # -- Step 1: generate all bubble params upfront --------------------------
    # Log-normal size distribution: many small bubbles, long tail of large ones.
    # Matches real foam physics better than the old bimodal (small/large) split.
    #
    # Parameters chosen so median ≈ r_small_max (most bubbles are "small")
    # with a right tail extending to r_large_max. Values are clamped to
    # [r_small_min, r_large_max] to stay within physically plausible bounds.
    r_min = r_small_min
    r_max = r_large_max
    r_median = r_small_max  # median bubble sits at the small/large boundary
    ln_mu = math.log(r_median)
    ln_sigma = 0.55  # controls spread — higher = more large bubbles

    bubble_params = []
    for i in range(count):
        r = min(max(rng.lognormvariate(ln_mu, ln_sigma), r_min), r_max)
        # Flatten factor: larger bubbles flatten more (heavier, gravity)
        t = (r - r_min) / (r_max - r_min)  # 0 = smallest, 1 = largest
        flatten_z = 0.80 - t * 0.35         # small≈0.80, large≈0.45
        flatten_z *= rng.uniform(0.90, 1.10) # slight per-bubble variation
        bubble_params.append((r, flatten_z))

    # -- Step 2: sort largest-first (hierarchical packing) -------------------
    bubble_params.sort(key=lambda p: -p[0])

    # Spatial grid cell size = 2× the largest bubble radius for efficient
    # neighbor queries (most checks hit ≤9 cells).
    max_r = bubble_params[0][0] if bubble_params else r_large_max
    grid = _SpatialGrid(max_r * 2.0, -hw, hw, -hl, hl)

    # -- Step 3: place with rejection sampling -------------------------------
    placed = []       # [(x, y, r, flatten_z), ...]
    deferred = []     # bubbles that failed first pass (get a relaxed retry)

    def _random_x():
        """
        Generate a random X position, biased by the weir.
        Trough side (x < weir_x): ~18% of placements (semi-collapsed froth).
        Accumulation side (x > weir_x): ~82% of placements (dense froth).
        """
        if weir_x is None:
            return rng.uniform(-hw, hw)
        # Pick which side, then uniform within that side
        if rng.random() < 0.18:
            # Trough side (left of weir) — very sparse
            return rng.uniform(-hw, weir_xmin)
        else:
            # Accumulation side (right of weir) — dense
            return rng.uniform(weir_xmax, hw)

    def _in_weir_zone(x, r):
        """Check if a bubble at x with radius r overlaps the weir bar."""
        if weir_xmin is None:
            return False
        return (x + r) > weir_xmin and (x - r) < weir_xmax

    for r, flatten_z in bubble_params:
        success = False
        for _ in range(max_attempts):
            x = _random_x()
            y = rng.uniform(-hl, hl)
            if _in_weir_zone(x, r):
                continue
            if grid.can_place(x, y, r, overlap_factor):
                grid.insert(x, y, r)
                placed.append((x, y, r, flatten_z))
                success = True
                break
        if not success:
            deferred.append((r, flatten_z))

    # -- Step 4: retry deferred bubbles with relaxed overlap -----------------
    if deferred_retry:
        relaxed_factor = min(overlap_factor * 0.7, 0.50)
        for r, flatten_z in deferred:
            for _ in range(max_attempts):
                x = _random_x()
                y = rng.uniform(-hl, hl)
                if _in_weir_zone(x, r):
                    continue
                if grid.can_place(x, y, r, relaxed_factor):
                    grid.insert(x, y, r)
                    placed.append((x, y, r, flatten_z))
                    break

    # -- Step 4b: gap-filler pass — very small bubbles in crevices -----------
    # Real froth has tiny bubbles filling every gap between large ones.
    # Gap filler overlap defaults to main overlap_factor (no extra intersection).
    gap_filler_factor = gap_filler_overlap if gap_filler_overlap is not None else overlap_factor
    gap_r_min = r_small_min
    gap_r_max = r_small_min + (r_small_max - r_small_min) * 0.25
    gap_filled = 0
    for _ in range(gap_filler_count):
        r_gap = rng.uniform(gap_r_min, gap_r_max)
        fz_gap = rng.uniform(0.70, 0.90)
        for _ in range(max_attempts // 2):
            x = _random_x()
            y = rng.uniform(-hl, hl)
            if _in_weir_zone(x, r_gap):
                continue
            if grid.can_place(x, y, r_gap, gap_filler_factor):
                grid.insert(x, y, r_gap)
                placed.append((x, y, r_gap, fz_gap))
                gap_filled += 1
                break
    if gap_filler_count > 0:
        print(f"[spawn_bubbles] Gap-fillers: placed {gap_filled}/{gap_filler_count}")

    # -- Step 4c: cascade-zone densification — chaotic overflow bubbles ------
    # The cascade zone (just left of weir) should be densely populated with
    # small-to-medium tumbling bubbles simulating froth overflowing the lip.
    cascade_filled = 0
    if weir_x is not None:
        cascade_count = 500
        cascade_xmin = weir_x - weir_half - cascade_width
        cascade_xmax = weir_x - weir_half
        cascade_r_min = r_small_min
        cascade_r_max = r_small_max * 1.5  # small-to-medium
        for _ in range(cascade_count):
            r_cas = rng.uniform(cascade_r_min, cascade_r_max)
            fz_cas = rng.uniform(0.25, 0.55)  # heavily flattened (tumbling)
            for _ in range(max_attempts // 2):
                x = rng.uniform(cascade_xmin, cascade_xmax)
                y = rng.uniform(-hl, hl)
                if grid.can_place(x, y, r_cas, gap_filler_factor):
                    grid.insert(x, y, r_cas)
                    placed.append((x, y, r_cas, fz_cas))
                    cascade_filled += 1
                    break
        print(f"[spawn_bubbles] Cascade-zone: placed {cascade_filled}/{cascade_count}")

    # -- Step 5: create Blender objects from all placed positions -------------
    # All bubbles sit directly on the pulp surface (single layer, no stacking).
    all_placed = [(x, y, r, fz) for x, y, r, fz in placed]
    bubbles = []
    for i, (x, y, r, flatten_z) in enumerate(all_placed):
        # Compute z from topography (single layer, directly on pulp surface)
        if weir_x is not None:
            z = _base_z(x, weir_x, weir_half, weir_height, trough_z,
                        cascade_width, dome_height, dome_width)
            # Trough-side bubbles: chaotic semi-collapsed froth
            # Wide range: some nearly intact (just overflowed), some fully collapsed
            in_trough = x < weir_x - weir_half
            if in_trough:
                r *= rng.uniform(0.40, 0.85)       # wider range: some nearly full size
                flatten_z *= rng.uniform(0.15, 0.60) # wider: some very flat, some round
        else:
            z = 0.0

        # Slight z-jitter: real froth surface is not perfectly smooth —
        # bubbles sit at slightly different heights due to uneven packing.
        # Scale jitter proportional to bubble radius (bigger bubbles, bigger variation).
        z += rng.uniform(-r * 0.15, r * 0.15)

        sx = r * rng.uniform(1.0 - xy_stretch, 1.0 + xy_stretch) if xy_stretch > 0 else r
        sy = r * rng.uniform(1.0 - xy_stretch, 1.0 + xy_stretch) if xy_stretch > 0 else r
        sz = r * flatten_z

        template = _template_for_radius(templates, r)
        mesh = template.copy()
        mesh.name = f"BubbleMesh_{i:04d}"
        mesh.transform(
            ((sx, 0, 0, 0),
             (0, sy, 0, 0),
             (0, 0, sz, 0),
             (0, 0, 0, 1))
        )

        obj = bpy.data.objects.new(f"Bubble_{i:04d}", mesh)
        obj.pass_index = 10 + i  # unique per bubble for instance segmentation
        obj.location = (x, y, z)
        obj.data.materials.append(materials[i % len(materials)])
        collection.objects.link(obj)
        bubbles.append(obj)

    # Clean up template meshes
    for tmpl in templates:
        if tmpl.users == 0:
            bpy.data.meshes.remove(tmpl)

    skipped = count - len(placed)
    print(f"[spawn_bubbles] Placed {len(placed)}/{count} bubbles "
          f"(skipped {skipped})")
    return bubbles


# ---------------------------------------------------------------------------
# Proximity-based foam deformation (Phase 2)
# ---------------------------------------------------------------------------

# Per-bubble original vertex positions, keyed by object name.
# Stored on first deform call so re-deformation after move_bubbles()
# starts from the undeformed shape (avoids cumulative drift).
_original_verts = {}


def _get_bubble_xy_radius(obj):
    """Effective XY radius from the mesh bounding box (scale is baked in)."""
    bb = obj.bound_box  # 8 corners in local space
    xs = [v[0] for v in bb]
    ys = [v[1] for v in bb]
    return max(max(xs) - min(xs), max(ys) - min(ys)) / 2.0


def deform_bubbles(bubbles, push_strength=0.6, neighbor_scale=0.90):
    """
    Push bubble vertices outward where they penetrate neighboring bubbles,
    creating flat contact boundaries (Plateau borders) characteristic of
    real packed foam.

    For each bubble, each vertex is tested against nearby bubble centers.
    If the vertex (in world space) is inside a neighbor's effective radius
    (scaled by neighbor_scale), it is pushed outward along the line between
    the two bubble centers.

    push_strength: fraction of the penetration depth to correct (0-1).
        Higher = flatter contact patches. 0.6 is a good balance.
    neighbor_scale: fraction of neighbor radius that triggers deformation.
        0.90 = deformation starts when vertex is within 90% of neighbor radius.

    Preserves object topology (only vertex positions change) and pass_index.
    Can be called multiple times — always starts from the original mesh shape.
    """
    if not bubbles:
        return

    # -- Restore all vertices to original state FIRST -------------------------
    # This must happen before computing radii, otherwise bounding boxes reflect
    # the previous frame's deformation and radii inflate each frame (snowball).
    for obj in bubbles:
        mesh = obj.data
        name = obj.name
        n_verts = len(mesh.vertices)
        if name not in _original_verts:
            orig = [None] * n_verts
            for v in mesh.vertices:
                orig[v.index] = v.co.copy()
            _original_verts[name] = orig
        else:
            orig = _original_verts[name]
            for v in mesh.vertices:
                v.co = orig[v.index].copy()
        mesh.update()

    # -- Collect bubble centers and radii (from restored geometry) ------------
    centers = []  # [(x, y, r_xy), ...]
    for obj in bubbles:
        loc = obj.location
        r_xy = _get_bubble_xy_radius(obj)
        centers.append((loc.x, loc.y, r_xy))

    # -- Build spatial grid for neighbor lookup ------------------------------
    max_r = max(c[2] for c in centers)
    xs = [c[0] for c in centers]
    ys = [c[1] for c in centers]
    grid = _SpatialGrid(
        max_r * 2.0,
        min(xs) - max_r, max(xs) + max_r,
        min(ys) - max_r, max(ys) + max_r,
    )
    for cx, cy, cr in centers:
        grid.insert(cx, cy, cr)

    # -- Deform each bubble's mesh ------------------------------------------
    for idx, obj in enumerate(bubbles):
        mesh = obj.data
        my_cx, my_cy, my_r = centers[idx]

        # Find neighbors whose radius reaches this bubble
        search_cells = int((my_r + max_r) / grid.cell_size) + 2
        gcx, gcy = grid._cell(my_cx, my_cy)
        neighbors = []
        for dx in range(-search_cells, search_cells + 1):
            gx = gcx + dx
            if gx < 0 or gx >= grid.nx:
                continue
            for dy in range(-search_cells, search_cells + 1):
                gy = gcy + dy
                if gy < 0 or gy >= grid.ny:
                    continue
                for ncx, ncy, nr in grid.grid.get((gx, gy), ()):
                    # Skip self
                    if abs(ncx - my_cx) < 1e-9 and abs(ncy - my_cy) < 1e-9:
                        continue
                    # Only consider neighbors close enough to overlap
                    dist_sq = (my_cx - ncx) ** 2 + (my_cy - ncy) ** 2
                    reach = my_r + nr
                    if dist_sq < reach * reach:
                        neighbors.append((ncx, ncy, nr))

        if not neighbors:
            continue

        # Push vertices away from each overlapping neighbor center.
        # Cap total displacement per vertex to 12% of this bubble's radius
        # so bubbles maintain their round form factor even when packed.
        max_disp = my_r * 0.12
        max_disp_sq = max_disp * max_disp

        for v in mesh.vertices:
            # Vertex world position (location only, scale is baked)
            vx = v.co.x + my_cx
            vy = v.co.y + my_cy
            total_dx = 0.0
            total_dy = 0.0

            for ncx, ncy, nr in neighbors:
                dx = vx + total_dx - ncx
                dy = vy + total_dy - ncy
                dist = math.sqrt(dx * dx + dy * dy)
                threshold = nr * neighbor_scale

                if dist < threshold and dist > 1e-9:
                    penetration = threshold - dist
                    push = penetration * push_strength
                    inv_dist = 1.0 / dist
                    total_dx += dx * inv_dist * push
                    total_dy += dy * inv_dist * push

            # Clamp total displacement
            disp_sq = total_dx * total_dx + total_dy * total_dy
            if disp_sq > max_disp_sq and disp_sq > 0:
                scale = max_disp / math.sqrt(disp_sq)
                total_dx *= scale
                total_dy *= scale

            v.co.x += total_dx
            v.co.y += total_dy

        mesh.update()


def move_bubbles(bubbles, anim_cfg, cell_cfg, seed=0, weir_cfg=None):
    """
    Translate all existing bubbles with physically-motivated flow dynamics.

    Flow model (when weir is present):
      - Primary flow is right → left (negative X) across both cell and trough.
      - Cell side: velocity gradient (faster far from weir, slower near it).
      - When bubbles cross the weir they "overflow" into the trough and drop
        down following the cascade topography (_base_z).
      - Trough side: continues right → left toward discharge.
      - Respawn on wrap: when a bubble exits the left wall or right wall, it
        reappears at the opposite edge with a **randomized Y position** to
        simulate a fresh bubble rising from the pulp. This prevents stream
        formation and maintains uniform coverage over time.
      - Y-axis: sinusoidal lateral sway (zero net drift) + turbulence.

    Without a weir, falls back to uniform flow + wrap-around (legacy behavior).
    """
    rng = random.Random(seed)
    base_flow_x = anim_cfg.get("flow_x",      0.012)
    flow_y      = anim_cfg.get("flow_y",      0.006)
    turb        = anim_cfg.get("turbulence",  0.004)
    hw = cell_cfg.get("width",  1.0) * 0.48
    hl = cell_cfg.get("length", 1.0) * 0.48

    # Weir-aware flow parameters
    weir_x = None
    weir_half = 0
    weir_height = 0.04
    trough_z_val = 0.0
    cascade_w = 0.08
    dome_h = 0.025
    dome_w = 0.18
    if weir_cfg and weir_cfg.get("enabled", True):
        weir_x = weir_cfg.get("x_position", -0.15)
        weir_half = weir_cfg.get("bar_width", 0.025) / 2 + 0.005
        weir_height = weir_cfg.get("height", 0.04)
        trough_z_val = weir_cfg.get("trough_z_offset", -0.06)
        cascade_w = weir_cfg.get("cascade_width", 0.08)
        dome_h = weir_cfg.get("dome_height", 0.025)
        dome_w = weir_cfg.get("dome_width", 0.18)

    # Scene X boundaries
    xmin = -hw   # left wall
    xmax = hw    # right wall

    # Cell-side boundaries (where bubbles respawn — simulates rising from pulp)
    cell_xmin = (weir_x + weir_half) if weir_x is not None else -hw
    cell_xmax = xmax

    # Y-axis: sinusoidal lateral sway using seed as time proxy.
    # Zero net drift over time — prevents bubbles from streaming to one side.
    y_sway = flow_y * math.sin(seed * 0.3)

    for bubble in bubbles:
        bx = bubble.location.x

        if weir_x is not None:
            # Uniform flow speed across both cell and trough (right → left).
            # Trough side slightly slower (friction from collapsed froth).
            if bx > cell_xmin:
                dx = -base_flow_x + rng.uniform(-turb, turb)
            else:
                dx = -base_flow_x * 0.8 + rng.uniform(-turb, turb)
        else:
            dx = base_flow_x + rng.uniform(-turb, turb)

        dy = y_sway + rng.uniform(-turb, turb)

        bubble.location.x += dx
        bubble.location.y += dy

        if weir_x is not None:
            # RESPAWN: when a bubble exits either wall, respawn it at a
            # random (X, Y) position on the cell side. This simulates new
            # bubbles continuously rising from the pulp across the entire
            # cell surface — maintaining uniform density at all times.
            needs_respawn = (bubble.location.x < xmin or
                             bubble.location.x > xmax)

            if needs_respawn:
                bubble.location.x = rng.uniform(cell_xmin, cell_xmax)
                bubble.location.y = rng.uniform(-hl, hl)
                if bubble.name in _original_verts:
                    del _original_verts[bubble.name]

            # Update z from topography — makes bubbles drop in cascade
            bubble.location.z = _base_z(bubble.location.x, weir_x, weir_half,
                                        weir_height, trough_z_val,
                                        cascade_w, dome_h, dome_w)
        else:
            # Legacy: simple wrap at boundaries
            if bubble.location.x > hw:
                bubble.location.x = rng.uniform(-hw, hw)
                bubble.location.y = rng.uniform(-hl, hl)
                if bubble.name in _original_verts:
                    del _original_verts[bubble.name]
            elif bubble.location.x < -hw:
                bubble.location.x = rng.uniform(-hw, hw)
                bubble.location.y = rng.uniform(-hl, hl)
                if bubble.name in _original_verts:
                    del _original_verts[bubble.name]

        # Y-axis: wrap
        if bubble.location.y > hl:
            bubble.location.y -= 2 * hl
        elif bubble.location.y < -hl:
            bubble.location.y += 2 * hl


def animate_liquid_surfaces(anim_cfg, frame_index=0):
    """Animate liquid surfaces with realistic sea-like wave motion.

    Uses layered sinusoidal oscillations at different frequencies and phases
    to create smooth, continuous wave motion — like ocean surface dynamics.

    Three displacement layers, each with its own motion pattern:

    1. Swell (slow): long-period rolling waves — bulk flow + gentle sinusoidal
       oscillation. Mimics the large recirculation patterns in the cell.
    2. Chop (medium): shorter-period cross-waves from impeller agitation.
       Moves at a different angle and frequency than the swell.
    3. Material texture: smooth flow + orbital oscillation + gentle swirl
       rotation, so the surface pattern undulates organically.

    The key to realism: all motion is smooth and continuous (sin/cos of time),
    not random jitter. Multiple incommensurate frequencies prevent repetition.
    """
    t = frame_index  # continuous time variable

    flow_x = anim_cfg.get("flow_x", 0.012)
    flow_y = anim_cfg.get("flow_y", 0.006)

    # ── Wave parameters (incommensurate frequencies → non-repeating) ──

    # Swell: slow rolling waves (period ~25 frames)
    swell_freq   = 0.25    # radians per frame
    swell_amp_x  = 0.006   # lateral oscillation amplitude
    swell_amp_y  = 0.004

    # Chop: medium-frequency impeller agitation (period ~10 frames)
    chop_freq    = 0.63    # incommensurate with swell → no repetition
    chop_amp_x   = 0.008
    chop_amp_y   = 0.006

    # Secondary chop harmonic (period ~6 frames) — adds complexity
    chop2_freq   = 1.07
    chop2_amp_x  = 0.003
    chop2_amp_y  = 0.004

    # Swirl: gentle rotational oscillation on material (period ~40 frames)
    swirl_freq   = 0.16
    swirl_amp    = 0.012   # ~0.7° max rotation

    # 1. Swell empties: steady flow + slow sinusoidal oscillation
    #    Creates the large rolling wave movement
    sx = -flow_x * 0.5 + swell_amp_x * math.sin(swell_freq * t)
    sy =  flow_y * 0.3 + swell_amp_y * math.cos(swell_freq * t * 0.7)
    for obj in bpy.data.objects:
        if obj.name.endswith("_TexCtrl"):
            obj.location.x += sx
            obj.location.y += sy

    # 2. Chop empties: faster cross-waves from impeller zone
    #    Two layered harmonics for complex, non-repeating choppy motion
    cx = (-flow_x * 1.0
          + chop_amp_x  * math.sin(chop_freq  * t)
          + chop2_amp_x * math.sin(chop2_freq * t + 1.3))
    cy = (-flow_y * 0.6
          + chop_amp_y  * math.cos(chop_freq  * t + 0.8)
          + chop2_amp_y * math.cos(chop2_freq * t + 2.1))
    for obj in bpy.data.objects:
        if obj.name.endswith("_ChopCtrl"):
            obj.location.x += cx
            obj.location.y += cy

    # 3. Material texture: smooth flow + orbital oscillation + swirl
    #    The orbital path (sin on X, cos on Y) creates a gentle circular
    #    drift in the texture, like watching the surface of a pool.
    mat_dx = (-flow_x * 0.8
              + swell_amp_x * 0.5 * math.sin(swell_freq * t + 0.5)
              + chop_amp_x  * 0.3 * math.sin(chop_freq  * t + 1.0))
    mat_dy = ( flow_y * 0.4
              + swell_amp_y * 0.5 * math.cos(swell_freq * t + 0.5)
              + chop_amp_y  * 0.3 * math.cos(chop_freq  * t + 1.0))
    mat_swirl = swirl_amp * math.sin(swirl_freq * t)

    for mat in bpy.data.materials:
        if mat.name.startswith("Mat_Liquid") or mat.name.startswith("Mat_TroughLiquid"):
            if mat.node_tree is None:
                continue
            mapping = mat.node_tree.nodes.get("FlowMapping")
            if mapping is not None:
                mapping.inputs["Location"].default_value[0] += mat_dx
                mapping.inputs["Location"].default_value[1] += mat_dy
                mapping.inputs["Rotation"].default_value[2] = mat_swirl


def clear_bubbles():
    """Remove all bubble objects (used on full re-spawn if needed)."""
    to_delete = [obj for obj in bpy.data.objects if obj.name.startswith("Bubble_")]
    bpy.ops.object.select_all(action="DESELECT")
    for obj in to_delete:
        obj.select_set(True)
    if to_delete:
        bpy.ops.object.delete()


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def make_tank_material():
    mat = bpy.data.materials.new("Mat_Tank")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.20, 0.20, 0.20, 1)
    bsdf.inputs["Metallic"].default_value = 0.7
    bsdf.inputs["Roughness"].default_value = 0.5
    mat.node_tree.links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return mat


def make_liquid_material():
    """
    Dense mineral slurry surface (ganga/gangue in mining flotation context).

    Real flotation cell liquid is a turbid dark-grey suspension of water +
    crushed ore particles (silicates, sulfides). Key visual features:
    - Medium-dark grey base (not black — mineral particles reflect ambient light)
    - Fine granular texture from suspended mineral particles in solution
    - Slight surface micro-ripple from bubble agitation (bump map)
    - Low specularity (wet but matte — dense suspension dampens reflections)

    Two noise layers:
    1. Voronoi (scale=30): coarser mineral-cluster distribution
    2. Noise (scale=60): fine-grain particle suspension texture
    Mixed and remapped to a grey-brown color range matching real images.
    """
    mat = bpy.data.materials.new("Mat_Liquid")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)

    texco = nodes.new("ShaderNodeTexCoord")
    texco.location = (-900, 0)

    # ── Mapping node for animated flow ──
    # animate_liquid_surfaces() shifts this node's Location each frame
    # so the liquid texture scrolls in the flow direction.
    mapping = nodes.new("ShaderNodeMapping")
    mapping.name = "FlowMapping"
    mapping.location = (-750, 0)
    links.new(texco.outputs["Object"], mapping.inputs["Vector"])

    # ── Coarse mineral cluster texture (Voronoi) ──
    voronoi = nodes.new("ShaderNodeTexVoronoi")
    voronoi.location = (-600, 150)
    voronoi.voronoi_dimensions = "3D"
    voronoi.inputs["Scale"].default_value      = 30.0
    voronoi.inputs["Randomness"].default_value = 0.85
    links.new(mapping.outputs["Vector"], voronoi.inputs["Vector"])

    # ── Fine-grain particle suspension (Noise) ──
    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-600, -100)
    noise.inputs["Scale"].default_value     = 60.0
    noise.inputs["Detail"].default_value    = 10.0
    noise.inputs["Roughness"].default_value = 0.65
    noise.inputs["Distortion"].default_value= 1.2   # stronger distortion = impeller churn
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

    # ── Mix both texture layers ──
    mix = nodes.new("ShaderNodeMixRGB")
    mix.location = (-280, 50)
    mix.blend_type = "MIX"
    mix.inputs["Fac"].default_value = 0.55   # mostly noise, hint of voronoi clusters
    links.new(voronoi.outputs["Distance"], mix.inputs["Color1"])
    links.new(noise.outputs["Fac"],        mix.inputs["Color2"])

    # ── Remap to grey-brown mineral slurry palette ──
    # Real images: medium-dark grey (~15-30% brightness), slightly warm/brown
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-50, 50)
    ramp.color_ramp.interpolation = "LINEAR"
    els = ramp.color_ramp.elements
    els[0].position = 0.0;  els[0].color = (0.08, 0.072, 0.060, 1)  # dark trough
    els[1].position = 1.0;  els[1].color = (0.28, 0.250, 0.200, 1)  # lit mineral particle
    mid = els.new(0.5);     mid.color    = (0.15, 0.138, 0.115, 1)   # mid-grey slurry
    links.new(mix.outputs["Color"], ramp.inputs["Fac"])

    # ── Bump map for surface agitation (impeller turbulence) ──
    bump = nodes.new("ShaderNodeBump")
    bump.location = (-50, -200)
    bump.inputs["Strength"].default_value = 0.45   # stronger bump = more agitated surface
    bump.inputs["Distance"].default_value = 0.005
    links.new(noise.outputs["Fac"], bump.inputs["Height"])

    # ── Principled BSDF ──
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (300, 50)
    bsdf.inputs["Roughness"].default_value        = 0.80   # wet dense slurry — matte
    bsdf.inputs["Specular IOR Level"].default_value = 0.25  # slight reflection
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_trough_liquid_material():
    """Collapsed froth residue material for the launder/trough zone.

    The trough surface is a rough, dark, broken-foam texture — not a smooth
    liquid plane. Uses Voronoi cells (bubble remnants) + Noise (irregular
    breakup) to simulate half-collapsed froth film.
    """
    mat = bpy.data.materials.new("Mat_TroughLiquid")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)

    texco = nodes.new("ShaderNodeTexCoord")
    texco.location = (-800, 0)

    # ── Mapping node for animated flow ──
    mapping = nodes.new("ShaderNodeMapping")
    mapping.name = "FlowMapping"
    mapping.location = (-650, 0)
    links.new(texco.outputs["Object"], mapping.inputs["Vector"])

    # ── Voronoi: collapsed bubble cell pattern ──
    voronoi = nodes.new("ShaderNodeTexVoronoi")
    voronoi.location = (-500, 150)
    voronoi.voronoi_dimensions = "3D"
    voronoi.inputs["Scale"].default_value = 25.0      # dense collapsed cells
    voronoi.inputs["Randomness"].default_value = 0.90
    links.new(mapping.outputs["Vector"], voronoi.inputs["Vector"])

    # ── Noise: irregular surface breakup ──
    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-500, -100)
    noise.inputs["Scale"].default_value = 40.0
    noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.70
    noise.inputs["Distortion"].default_value = 0.6
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

    # ── Mix voronoi + noise for combined texture ──
    mix = nodes.new("ShaderNodeMixRGB")
    mix.location = (-250, 50)
    mix.blend_type = "MIX"
    mix.inputs["Fac"].default_value = 0.45
    links.new(voronoi.outputs["Distance"], mix.inputs["Color1"])
    links.new(noise.outputs["Fac"], mix.inputs["Color2"])

    # ── Dark wet collapsed-froth palette ──
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-50, 50)
    ramp.color_ramp.interpolation = "LINEAR"
    els = ramp.color_ramp.elements
    els[0].position = 0.0;  els[0].color = (0.010, 0.009, 0.007, 1)  # near-black film
    els[1].position = 1.0;  els[1].color = (0.060, 0.054, 0.044, 1)  # wet mineral residue
    links.new(mix.outputs["Color"], ramp.inputs["Fac"])

    # ── Bump: rough broken-foam surface relief ──
    bump = nodes.new("ShaderNodeBump")
    bump.location = (-50, -200)
    bump.inputs["Strength"].default_value = 0.50
    bump.inputs["Distance"].default_value = 0.005
    links.new(mix.outputs["Color"], bump.inputs["Height"])

    # ── Principled BSDF ──
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (300, 50)
    bsdf.inputs["Roughness"].default_value = 0.90
    bsdf.inputs["Specular IOR Level"].default_value = 0.15
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def create_collapsed_froth_surface(width, length, trough_z, x_offset, x_width):
    """Create a displaced subdivided plane in the trough to simulate collapsed froth.

    Uses a Displace modifier driven by a procedural Cloud texture to create
    an irregular, rough surface above the trough liquid plane. This represents
    the broken foam film that accumulates in the launder.
    """
    bpy.ops.mesh.primitive_plane_add(size=1, location=(x_offset, 0, trough_z))
    obj = bpy.context.active_object
    obj.name = "CollapsedFroth"
    obj.scale = (x_width, length, 1)
    bpy.ops.object.transform_apply(scale=True)
    obj.pass_index = 1  # froth_surface class

    # Subdivide for displacement detail
    sub = obj.modifiers.new("Subdivide", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 4           # 16×16 = 256 faces per unit — enough detail
    sub.render_levels = 4

    # Procedural displacement — irregular bumpy collapsed foam
    tex = bpy.data.textures.new("CollapsedFrothTex", type="CLOUDS")
    tex.noise_scale = 0.06   # small scale → dense bumps
    tex.noise_depth = 3

    disp = obj.modifiers.new("Displace", "DISPLACE")
    disp.texture = tex
    disp.strength = 0.012    # subtle: ~12mm peaks
    disp.mid_level = 0.5
    disp.direction = "Z"

    return obj


def make_bubble_material(variant_id=0, roughness=0.10, metallic=0.20,
                         bump_scale=5.0, voronoi_scale=3.0,
                         color_dark=(0.055, 0.050, 0.044),
                         color_light=(0.180, 0.165, 0.140)):
    """
    Mineralized flotation froth bubble (copper/lead sulfide context).

    From CONTEXT.md and reference images:
    - Bubbles are OPAQUE and heavy — loaded with mineral particles
    - Dark metallic grey color (copper sulfide = chalcopyrite tones)
    - KEY visual feature: one sharp specular highlight per bubble dome
    - Dark grooves between packed bubbles = liquid surface between them
    - "Almost creamy" texture — slight surface roughness from mineral coating

    Bump map combines two layers:
    1. Noise (fine grain): mineral particle texture on the dome surface
    2. Voronoi (coarse grain): larger mineral cluster patches

    Parameters are varied per variant to break visual monotony across bubbles
    (different mineral loading levels on different bubbles).
    """
    mat = bpy.data.materials.new(f"Mat_Bubble_{variant_id}")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)

    texco = nodes.new("ShaderNodeTexCoord")
    texco.location = (-800, 0)

    # ── Noise bump: fine mineral grain on dome surface ──
    noise_bump = nodes.new("ShaderNodeTexNoise")
    noise_bump.location = (-550, 200)
    noise_bump.inputs["Scale"].default_value      = bump_scale
    noise_bump.inputs["Detail"].default_value     = 8.0
    noise_bump.inputs["Roughness"].default_value  = 0.60
    noise_bump.inputs["Distortion"].default_value = 0.25
    links.new(texco.outputs["Object"], noise_bump.inputs["Vector"])

    # ── Voronoi bump: coarser mineral cluster patches ──
    voronoi_bump = nodes.new("ShaderNodeTexVoronoi")
    voronoi_bump.location = (-550, 350)
    voronoi_bump.voronoi_dimensions = "3D"
    voronoi_bump.inputs["Scale"].default_value      = voronoi_scale
    voronoi_bump.inputs["Randomness"].default_value = 0.80
    links.new(texco.outputs["Object"], voronoi_bump.inputs["Vector"])

    # Mix noise + voronoi for combined bump height
    bump_mix = nodes.new("ShaderNodeMixRGB")
    bump_mix.location = (-300, 280)
    bump_mix.blend_type = "MIX"
    bump_mix.inputs["Fac"].default_value = 0.35  # mostly noise, hint of voronoi
    links.new(voronoi_bump.outputs["Distance"], bump_mix.inputs["Color1"])
    links.new(noise_bump.outputs["Fac"],        bump_mix.inputs["Color2"])

    # ── Fine mineral grain noise (high-frequency surface detail) ──
    # Real bubbles have micro-scale mineral deposits that produce edge-like
    # high-frequency texture visible in Canny analysis of real images.
    fine_noise = nodes.new("ShaderNodeTexNoise")
    fine_noise.location = (-550, 50)
    fine_noise.inputs["Scale"].default_value = 250.0     # very fine grain
    fine_noise.inputs["Detail"].default_value = 12.0
    fine_noise.inputs["Roughness"].default_value = 0.80
    fine_noise.inputs["Distortion"].default_value = 0.1
    links.new(texco.outputs["Object"], fine_noise.inputs["Vector"])

    # Mix coarse bump + fine grain noise for combined surface detail
    fine_bump_mix = nodes.new("ShaderNodeMixRGB")
    fine_bump_mix.location = (-100, 150)
    fine_bump_mix.blend_type = "ADD"
    fine_bump_mix.inputs["Fac"].default_value = 0.30  # subtle fine grain overlay
    links.new(bump_mix.outputs["Color"], fine_bump_mix.inputs["Color1"])
    links.new(fine_noise.outputs["Fac"], fine_bump_mix.inputs["Color2"])

    bump = nodes.new("ShaderNodeBump")
    bump.location = (-100, 250)
    bump.inputs["Strength"].default_value = 0.45   # increased from 0.25 for more edge detail
    bump.inputs["Distance"].default_value = 0.0008
    links.new(fine_bump_mix.outputs["Color"], bump.inputs["Height"])

    # ── Noise color: mineral coating density variation ──
    noise_color = nodes.new("ShaderNodeTexNoise")
    noise_color.location = (-550, -150)
    noise_color.inputs["Scale"].default_value     = 4.0
    noise_color.inputs["Detail"].default_value    = 5.0
    noise_color.inputs["Roughness"].default_value = 0.55
    links.new(texco.outputs["Object"], noise_color.inputs["Vector"])

    # Dark metallic grey palette — copper/lead sulfide mineral coating.
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-250, -150)
    ramp.color_ramp.interpolation = "LINEAR"
    els = ramp.color_ramp.elements
    els[0].position = 0.0;  els[0].color = (*color_dark,  1)
    els[1].position = 1.0;  els[1].color = (*color_light, 1)
    mid_r = (color_dark[0] + color_light[0]) / 2
    mid_g = (color_dark[1] + color_light[1]) / 2
    mid_b = (color_dark[2] + color_light[2]) / 2
    mid = els.new(0.55);    mid.color    = (mid_r, mid_g, mid_b, 1)
    links.new(noise_color.outputs["Fac"], ramp.inputs["Fac"])

    # ── Ambient Occlusion: darken Plateau border grooves ──
    # AO detects concave regions where packed bubbles are close together.
    # These grooves are filled with dark mineral-laden liquid film in real
    # froth. Mix the base color toward near-black where AO is occluded.
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (0, -50)
    ao.samples = 4              # low samples — just need rough proximity
    ao.inputs["Distance"].default_value = 0.020  # tighter AO = sharper Plateau borders

    groove_color = nodes.new("ShaderNodeRGB")
    groove_color.location = (0, -200)
    groove_color.outputs["Color"].default_value = (0.005, 0.004, 0.003, 1)  # near-black crevices

    color_ao_mix = nodes.new("ShaderNodeMixRGB")
    color_ao_mix.location = (200, -100)
    color_ao_mix.blend_type = "MIX"
    # AO output: 1.0 = unoccluded (dome top), 0.0 = fully occluded (groove).
    # We want groove_color where occluded, so invert: mix Fac = AO value
    # means Fac=1 → Color2 (base color), Fac=0 → Color1 (groove dark).
    links.new(ao.outputs["AO"],          color_ao_mix.inputs["Fac"])
    links.new(groove_color.outputs["Color"], color_ao_mix.inputs["Color1"])
    links.new(ramp.outputs["Color"],     color_ao_mix.inputs["Color2"])

    # ── Principled BSDF ──
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (450, 0)
    bsdf.inputs["Roughness"].default_value          = roughness
    bsdf.inputs["Metallic"].default_value           = metallic
    bsdf.inputs["IOR"].default_value                = 1.45
    bsdf.inputs["Alpha"].default_value              = 0.90
    bsdf.inputs["Specular IOR Level"].default_value = 0.8
    links.new(color_ao_mix.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bump.outputs["Normal"],        bsdf.inputs["Normal"])

    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    mat.blend_method = "BLEND"
    return mat


def make_bubble_materials(n_variants=6, seed=0):
    """
    Create multiple bubble material variants with slightly different
    roughness, metallic, bump scale, and color parameters.

    Simulates real froth where different bubbles carry different amounts
    of mineral coating (some shinier, some more matte/loaded).
    """
    rng = random.Random(seed + 9999)  # offset to not collide with bubble RNG
    materials = []
    for i in range(n_variants):
        # 2-3 variants get low roughness for bright specular highlights
        # (simulates wet mineral surfaces catching light in real froth)
        if i < 3:
            roughness = rng.uniform(0.04, 0.08)   # shiny — bright specular hits
        else:
            roughness = rng.uniform(0.10, 0.22)    # standard matte mineral coating
        metallic     = rng.uniform(0.25, 0.50)
        bump_scale   = rng.uniform(8.0, 15.0)
        voronoi_scale = rng.uniform(2.0, 5.0)
        # Vary the color endpoints slightly per variant
        # Wider light_base range: some bubbles are brighter (real froth has long bright tail)
        dark_base  = rng.uniform(0.015, 0.035)
        light_base = rng.uniform(0.140, 0.350)   # widened from 0.250 for bright tail
        # Slightly warm/cool shift
        warm = rng.uniform(-0.008, 0.008)
        color_dark  = (dark_base,  dark_base  - 0.005 + warm, dark_base  - 0.010 + warm)
        color_light = (light_base, light_base - 0.015 + warm, light_base - 0.030 + warm)

        mat = make_bubble_material(
            variant_id=i, roughness=roughness, metallic=metallic,
            bump_scale=bump_scale, voronoi_scale=voronoi_scale,
            color_dark=color_dark, color_light=color_light,
        )
        materials.append(mat)
    return materials


# ---------------------------------------------------------------------------
# Camera
# ---------------------------------------------------------------------------

def create_camera(height=1.5, angle_deg=15, fov_deg=60):
    """
    Static top-down camera.
    angle_deg: tilt from vertical (0 = straight down, 90 = horizontal).
    At 15° the camera is nearly top-down with a slight forward tilt.
    """
    bpy.ops.object.camera_add()
    cam_obj = bpy.context.active_object
    cam_obj.name = "Camera_Main"

    offset_y = height * math.sin(math.radians(angle_deg))
    cam_obj.location = Vector((0, -offset_y, height))
    cam_obj.rotation_euler = (math.radians(angle_deg), 0, 0)

    cam_obj.data.lens_unit = "FOV"
    cam_obj.data.angle = math.radians(fov_deg)

    # No depth of field — real industrial cameras have deep DoF (small aperture)
    # and sharp segmentation masks require crisp bubble edges everywhere.
    cam_obj.data.dof.use_dof = False

    bpy.context.scene.camera = cam_obj
    return cam_obj


# ---------------------------------------------------------------------------
# Lighting
# ---------------------------------------------------------------------------

def create_lighting(hdri_path=None, hdri_strength=0.12, hdri_rotation=0.0):
    """Create scene lighting: sun key + area fill + environment.

    hdri_path: optional path to an HDRI .exr/.hdr file for environment lighting.
        Provides realistic ambient reflections on metallic bubble domes.
        If None, falls back to a procedural Hosek-Wilkie sky.
    hdri_strength: brightness of the HDRI environment (default 0.12 — subtle fill).
    hdri_rotation: Z rotation of the HDRI in degrees (controls light direction).
    """
    # Sun lamp — strong directional key light from one side.
    # Directional light is essential: it creates a bright highlight on one
    # side of each bubble and a shadow on the other, giving perceived volume.
    bpy.ops.object.light_add(type="SUN", location=(2, -2, 4))
    sun = bpy.context.active_object
    sun.name = "Sun_Key"
    sun.data.energy = 8.0
    sun.rotation_euler = (math.radians(55), 0, math.radians(40))

    # Area lamp — small, dim fill from opposite side.
    # Small size (0.4m) = harder light with visible falloff.
    bpy.ops.object.light_add(type="AREA", location=(-1.5, 1.5, 1.5))
    area = bpy.context.active_object
    area.name = "Area_Fill"
    area.data.energy = 35
    area.data.size = 0.4
    area.rotation_euler = (math.radians(50), 0, math.radians(-140))

    # Environment lighting
    world = bpy.data.worlds.new("World_Sky")
    bpy.context.scene.world = world
    world.use_nodes = True
    wnodes = world.node_tree.nodes
    wlinks = world.node_tree.links
    wnodes.clear()

    bg = wnodes.new("ShaderNodeBackground")
    bg.location = (400, 0)

    out = wnodes.new("ShaderNodeOutputWorld")
    out.location = (600, 0)
    wlinks.new(bg.outputs["Background"], out.inputs["Surface"])

    import os
    if hdri_path and os.path.isfile(hdri_path):
        # HDRI environment map — realistic ambient reflections
        bg.inputs["Strength"].default_value = hdri_strength

        texco = wnodes.new("ShaderNodeTexCoord")
        texco.location = (-200, 0)

        mapping = wnodes.new("ShaderNodeMapping")
        mapping.location = (0, 0)
        mapping.inputs["Rotation"].default_value[2] = math.radians(hdri_rotation)
        wlinks.new(texco.outputs["Generated"], mapping.inputs["Vector"])

        env_tex = wnodes.new("ShaderNodeTexEnvironment")
        env_tex.location = (200, 0)
        env_tex.image = bpy.data.images.load(hdri_path)
        wlinks.new(mapping.outputs["Vector"], env_tex.inputs["Vector"])
        wlinks.new(env_tex.outputs["Color"], bg.inputs["Color"])

        print(f"[create_lighting] HDRI loaded: {hdri_path} "
              f"(strength={hdri_strength}, rotation={hdri_rotation}°)")
    else:
        # Fallback: procedural Hosek-Wilkie sky
        bg.inputs["Strength"].default_value = 0.08

        sky = wnodes.new("ShaderNodeTexSky")
        sky.location = (0, 0)
        sky.sky_type = "HOSEK_WILKIE"
        sky.sun_elevation = math.radians(30)
        sky.sun_rotation = math.radians(40)
        wlinks.new(sky.outputs["Color"], bg.inputs["Color"])

        if hdri_path:
            print(f"[create_lighting] HDRI not found: {hdri_path} — using procedural sky")
        else:
            print("[create_lighting] No HDRI configured — using procedural sky")

    return sun, area


# ---------------------------------------------------------------------------
# Render settings
# ---------------------------------------------------------------------------

def configure_render(resolution=(1024, 1024), samples=64):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = resolution[0]
    scene.render.resolution_y = resolution[1]
    scene.cycles.samples = samples
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"

    # ── Performance optimizations ──────────────────────────────────────
    # OptiX denoiser: allows much fewer samples while keeping clean output.
    # With denoiser, 32-64 samples looks as clean as 128+ without it.
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPTIX"       # GPU-accelerated, near-instant

    # Persistent data: keeps BVH and textures in GPU memory between frames.
    # Huge speedup for multi-frame renders (avoids re-uploading scene).
    scene.render.use_persistent_data = True

    # Fast GI approximation: replaces slow multi-bounce GI with a fast
    # viewport-quality approximation. Fine for froth (mostly diffuse).
    scene.cycles.use_fast_gi = True
    scene.cycles.fast_gi_method = "REPLACE"

    # Tile size: 256-512 is optimal for modern NVIDIA GPUs.
    scene.cycles.tile_size = 512

    # Limit light bounces — froth is mostly opaque, doesn't need deep paths
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4

    # ── GPU setup ──────────────────────────────────────────────────────
    try:
        prefs = bpy.context.preferences
        cprefs = prefs.addons["cycles"].preferences
        # Try OptiX first (fastest on NVIDIA), fall back to CUDA
        for device_type in ("OPTIX", "CUDA"):
            cprefs.compute_device_type = device_type
            cprefs.refresh_devices()
            gpu_devices = [d for d in cprefs.devices if d.type != "CPU"]
            if gpu_devices:
                for d in cprefs.devices:
                    d.use = (d.type != "CPU")  # GPU only, skip CPU
                scene.cycles.device = "GPU"
                print(f"[configure_render] GPU ({device_type}): "
                      f"{[d.name for d in gpu_devices if d.use]}")
                break
        else:
            print("[configure_render] No GPU found, using CPU.")
    except Exception as e:
        print(f"[configure_render] GPU setup failed ({e}), using CPU.")

    view_layer = scene.view_layers["ViewLayer"]
    view_layer.use_pass_object_index = True

    scene.render.use_compositing = True


def setup_compositor_nodes(output_dir):
    """
    Compositor outputs (Blender 5.0 API):
      - RGB render     → output_dir/images/
      - Object index   → output_dir/masks/object_index/

    Object Index EXR contains unique pass_index per object:
      0 = background, 1 = froth_surface, 3 = cell_wall, 10+ = individual bubbles.
    Post-processing (exr_to_png_mask.py) derives both semantic and instance masks.
    """
    scene = bpy.context.scene

    tree = bpy.data.node_groups.new("Compositor", "CompositorNodeTree")
    scene.compositing_node_group = tree
    scene.use_nodes = True
    tree.nodes.clear()

    rl = tree.nodes.new("CompositorNodeRLayers")
    rl.location = (-300, 0)

    # RGB output
    rgb_out = tree.nodes.new("CompositorNodeOutputFile")
    rgb_out.name = "RGB_Output"
    rgb_out.location = (300, 200)
    rgb_out.directory = f"{output_dir}/images/"
    rgb_out.file_name = "frame"
    rgb_item = rgb_out.file_output_items.new("RGBA", "Image")
    rgb_item.override_node_format = True
    rgb_item.format.file_format = "PNG"
    rgb_item.format.color_mode = "RGBA"
    tree.links.new(rl.outputs["Image"], rgb_out.inputs[0])

    # Object index (unique per object — used for both semantic + instance masks)
    idx_out = tree.nodes.new("CompositorNodeOutputFile")
    idx_out.name = "ObjectIndex_Output"
    idx_out.location = (300, -100)
    idx_out.directory = f"{output_dir}/masks/object_index/"
    idx_out.file_name = "frame"
    idx_item = idx_out.file_output_items.new("FLOAT", "Value")
    idx_item.override_node_format = True
    idx_item.format.file_format = "OPEN_EXR"
    tree.links.new(rl.outputs["Object Index"], idx_out.inputs[0])


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def build_scene(config=None):
    if config is None:
        config = {
            "width": 1.0, "length": 1.0, "depth": 0.5,
            "camera_height": 1.2, "camera_angle": 87, "fov": 55,
            "samples": 32, "output_dir": "../../dataset", "seed": 0,
        }

    clear_scene()

    tank = create_cell_tank(config["width"], config["length"], config["depth"])

    # Weir (optional — enabled by default)
    weir_cfg = config.get("weir", {})
    weir_enabled = weir_cfg.get("enabled", True)
    weir_x = None
    weir_bar_width = weir_cfg.get("bar_width", 0.025)
    weir_height = weir_cfg.get("height", 0.04)
    trough_z = weir_cfg.get("trough_z_offset", -0.06)
    cascade_width = weir_cfg.get("cascade_width", 0.08)
    dome_height = weir_cfg.get("dome_height", 0.025)
    dome_width = weir_cfg.get("dome_width", 0.18)

    # Create liquid surface(s) — two planes at different heights when weir enabled
    liquid_mat = make_liquid_material()
    if weir_enabled:
        weir_obj = create_weir(config["width"], config["length"], weir_cfg)
        weir_x = weir_cfg.get("x_position", -0.15)
        weir_half = weir_bar_width / 2 + 0.005

        # Cell liquid: at bubble equator level so bubbles appear embedded
        # in the liquid, not floating above it. z=0.0 matches bubble centers.
        cell_right_edge = config["width"] / 2
        cell_liquid_center = (weir_x + weir_half + cell_right_edge) / 2
        cell_liquid_width = cell_right_edge - (weir_x + weir_half)
        liquid = create_liquid_surface(
            width=config["width"], length=config["length"], z=0.0,
            x_offset=cell_liquid_center, x_width=cell_liquid_width,
            name="LiquidSurface_Cell")
        liquid.data.materials.append(liquid_mat)

        # Trough liquid: at trough bubble equator level (embedded, not below)
        cell_left_edge = -config["width"] / 2
        trough_center = (cell_left_edge + (weir_x - weir_half)) / 2
        trough_width = (weir_x - weir_half) - cell_left_edge
        trough_liquid = create_liquid_surface(
            width=config["width"], length=config["length"],
            z=trough_z,
            x_offset=trough_center, x_width=trough_width,
            name="LiquidSurface_Trough")
        trough_liquid_mat = make_trough_liquid_material()
        trough_liquid.data.materials.append(trough_liquid_mat)

        # Collapsed froth surface: rough displaced plane above the trough liquid
        collapsed = create_collapsed_froth_surface(
            config["width"], config["length"],
            trough_z, trough_center, trough_width)
        collapsed.data.materials.append(trough_liquid_mat)  # same dark material

        # Launder slope: slight tilt along Y for drainage toward one end.
        # ~2° slope — subtle but visible in the height difference across
        # the cell length. Real launders drain toward a discharge point.
        launder_slope = math.radians(2.0)
        trough_liquid.rotation_euler.x = launder_slope
        collapsed.rotation_euler.x = launder_slope
    else:
        liquid = create_liquid_surface(config["width"], config["length"])
        liquid.data.materials.append(liquid_mat)

    tank.data.materials.append(make_tank_material())

    bubbles = spawn_bubbles(
        count          = config.get("bubble_count", 300),
        width          = config["width"],
        length         = config["length"],
        r_small_min    = config.get("r_small_min",   0.003),
        r_small_max    = config.get("r_small_max",   0.012),
        r_large_min    = config.get("r_large_min",   0.018),
        r_large_max    = config.get("r_large_max",   0.065),
        large_fraction = config.get("large_fraction", 0.20),
        seed           = config.get("seed", 0),
        overlap_factor = config.get("overlap_factor", 0.70),
        max_attempts   = config.get("max_attempts",   60),
        weir_x         = weir_x,
        weir_bar_width = weir_bar_width,
        weir_height    = weir_height,
        trough_z       = trough_z if weir_enabled else 0.0,
        cascade_width  = cascade_width,
        dome_height    = dome_height,
        dome_width     = dome_width,
        gap_filler_count = config.get("gap_filler_count", 0),
        gap_filler_overlap = config.get("gap_filler_overlap", None),
        xy_stretch       = config.get("xy_stretch", 0.0),
        deferred_retry   = config.get("deferred_retry", False),
    )

    # Deform bubbles where they overlap (flat Plateau border contacts)
    if config.get("deform_bubbles", True):
        deform_bubbles(bubbles,
                       push_strength=config.get("deform_strength", 0.6),
                       neighbor_scale=config.get("deform_neighbor_scale", 0.90))

    create_camera(config["camera_height"], config["camera_angle"], config["fov"])

    hdri_cfg = config.get("hdri", {})
    create_lighting(
        hdri_path=hdri_cfg.get("path"),
        hdri_strength=hdri_cfg.get("strength", 0.12),
        hdri_rotation=hdri_cfg.get("rotation", 0.0),
    )

    configure_render(samples=config["samples"])
    setup_compositor_nodes(config["output_dir"])

    print("[scene_setup] Scene built successfully.")
    return tank, liquid, bubbles


if __name__ == "__main__":
    build_scene()
