"""
Pass 1 + Pass 2 Complete Japanese Kei-Truck Ramen Stand (Blender 5.3 + EEVEE).
Matches the 4-view reference sheet (Front 3/4, Rear 3/4, Left Side Profile, Opposite Front 3/4):
  - Coordinate system: +Z up, Z=0.000 ground, Forward/Nose = -Y, Rear = +Y,
    Left/Serving Customer Side = +X, Right/Closed Ladder Side = -X.
  - Pass 1: Crisp hard-surface Kei cab (sloped windshield, stepped doors, arch flares,
    headlights, turn signals, front bumper & license plate), chassis rails, axles,
    differential, muffler, spare tire, 4 stamped-steel wheels, and cargo box w/ hinged
    open awnings, struts, lower ribbed skirt walls, tailgate & rear taillights.
  - Pass 2: Roof AC condenser (circular fan grille + side louver vents), upper front-left
    breaker box w/ caution decal, roof exhaust flue w/ rain cap, twin upright LPG propane
    tanks w/ valves & hoses, front-right tubular ladder, draped power cables on both sides,
    cab wipers/mirrors/handles, wooden serving counters + outer dining ledge + brackets,
    4-panel wavy noren curtains + rear valance & cord loops, glowing bamboo-ribbed paper
    lanterns w/ 'ラーメン' calligraphy, detailed stainless kitchen interior (two-burner stove,
    2 large stock pots, 2 upper shelves w/ stacked ceramic bowls/plates, squeeze bottles,
    chopstick holders, counter ramen bowls), and 4 flared plastic street stools on Z=0.
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector, Euler, Matrix

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scenes", "blender")
SCRATCH_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "renders", "_tmp")
DECALS_TEX = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "textures", "decals_emissive_albedo.png")


# ---------------------------------------------------------------------------
# Geometry & Mesh Helpers (Clean Manifold Quads / Bevels)
# ---------------------------------------------------------------------------
def smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def catmull_rom(pts, t):
    n = len(pts)
    if n == 1:
        return Vector(pts[0])
    t = max(0.0, min(1.0, t))
    s = t * (n - 1)
    i = min(int(math.floor(s)), n - 2)
    u = s - i
    p0 = Vector(pts[max(0, i - 1)])
    p1 = Vector(pts[i])
    p2 = Vector(pts[i + 1])
    p3 = Vector(pts[min(n - 1, i + 2)])
    u2 = u * u
    u3 = u2 * u
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * u
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
    )


def make_obj(name, bm, mat_list, target_col, smooth=True, subd=0, loc=(0.0, 0.0, 0.0), rot_deg=(0.0, 0.0, 0.0), edge_split=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    obj = bpy.data.objects.new(name, me)
    target_col.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    for m in mat_list:
        obj.data.materials.append(m)
    if subd > 0:
        ms = obj.modifiers.new("Subdivision", "SUBSURF")
        ms.levels = subd
        ms.render_levels = subd
    if edge_split is not None:
        es = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
        es.split_angle = math.radians(edge_split)
    return obj


def add_box(bm, center, size, rot_deg=(0.0, 0.0, 0.0), bevel=0.0, bevel_segs=2, mat_idx=0, smooth=True):
    sx, sy, sz = size
    m = Matrix.Translation(Vector(center)) @ Euler(tuple(math.radians(a) for a in rot_deg), "XYZ").to_matrix().to_4x4()
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    for v in verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
        v.co = m @ v.co
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=bevel_segs, affect="EDGES", clamp_overlap=True)
    return verts


def add_cyl(bm, center, r, h, axis=(0.0, 0.0, 1.0), r_top=None, r_inner=None, segs=24, mat_outer=0, mat_cap=None, smooth=True):
    if mat_cap is None:
        mat_cap = mat_outer
    if r_top is None:
        r_top = r
    ax = Vector(axis).normalized()
    ref = Vector((1.0, 0.0, 0.0)) if abs(ax.x) < 0.85 else Vector((0.0, 1.0, 0.0))
    t1 = ax.cross(ref).normalized()
    t2 = ax.cross(t1).normalized()
    p0 = Vector(center) - ax * (h * 0.5)
    p1 = Vector(center) + ax * (h * 0.5)

    if r_inner is None:
        ring0, ring1 = [], []
        for k in range(segs):
            a = 2.0 * math.pi * (k / segs)
            d = t1 * math.cos(a) + t2 * math.sin(a)
            ring0.append(bm.verts.new(p0 + d * r))
            ring1.append(bm.verts.new(p1 + d * r_top))
        for k in range(segs):
            kn = (k + 1) % segs
            f = bm.faces.new((ring0[k], ring0[kn], ring1[kn], ring1[k]))
            f.material_index = mat_outer
            f.smooth = smooth
        if r > 1e-4:
            fb = bm.faces.new(tuple(reversed(ring0)))
            fb.material_index = mat_cap
            fb.smooth = False
        if r_top > 1e-4:
            ft = bm.faces.new(ring1)
            ft.material_index = mat_cap
            ft.smooth = False
    else:
        ro0, ro1, ri0, ri1 = [], [], [], []
        for k in range(segs):
            a = 2.0 * math.pi * (k / segs)
            d = t1 * math.cos(a) + t2 * math.sin(a)
            ro0.append(bm.verts.new(p0 + d * r))
            ro1.append(bm.verts.new(p1 + d * r_top))
            ri0.append(bm.verts.new(p0 + d * r_inner))
            ri1.append(bm.verts.new(p1 + d * r_inner))
        for k in range(segs):
            kn = (k + 1) % segs
            for q, mi in [
                ((ro0[k], ro0[kn], ro1[kn], ro1[k]), mat_outer),
                ((ro1[k], ro1[kn], ri1[kn], ri1[k]), mat_cap),
                ((ri1[k], ri1[kn], ri0[kn], ri0[k]), mat_outer),
                ((ri0[k], ri0[kn], ro0[kn], ro0[k]), mat_cap),
            ]:
                f = bm.faces.new(q)
                f.material_index = mi
                f.smooth = smooth


def add_tube(bm, pts, r=0.011, samples=22, sides=8, mat_idx=0, cap_ends=True):
    centers = [catmull_rom(pts, i / max(1, samples - 1)) for i in range(samples)]
    rings = []
    prev_up = Vector((0.0, 0.0, 1.0))
    for i, c in enumerate(centers):
        if i == 0:
            tan = (centers[1] - centers[0]).normalized()
        elif i == len(centers) - 1:
            tan = (centers[-1] - centers[-2]).normalized()
        else:
            tan = (centers[i + 1] - centers[i - 1]).normalized()
        if abs(tan.dot(prev_up)) > 0.92:
            prev_up = Vector((1.0, 0.0, 0.0))
        n1 = tan.cross(prev_up).normalized()
        n2 = n1.cross(tan).normalized()
        prev_up = n2
        ring = []
        for k in range(sides):
            a = 2.0 * math.pi * (k / sides)
            ring.append(bm.verts.new(c + (n1 * math.cos(a) + n2 * math.sin(a)) * r))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(sides):
            kn = (k + 1) % sides
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = mat_idx
            f.smooth = True
    if cap_ends and rings:
        bm.faces.new(tuple(reversed(rings[0]))).material_index = mat_idx
        bm.faces.new(rings[-1]).material_index = mat_idx


def add_revolve_z(bm, center_xy_z0, profile_rz, segs=24, mat_idx=0, smooth=True, cap_bottom=True, cap_top=True):
    cx, cy, z0 = center_xy_z0
    rings = []
    for (r, z) in profile_rz:
        row = []
        for k in range(segs):
            a = 2.0 * math.pi * (k / segs)
            row.append(bm.verts.new((cx + r * math.cos(a), cy + r * math.sin(a), z0 + z)))
        rings.append(row)
    for ir in range(len(rings) - 1):
        r0, r1 = rings[ir], rings[ir + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = mat_idx
            f.smooth = smooth
    if cap_bottom and profile_rz[0][0] > 1e-4:
        fb = bm.faces.new(tuple(reversed(rings[0])))
        fb.material_index = mat_idx
    if cap_top and profile_rz[-1][0] > 1e-4:
        ft = bm.faces.new(rings[-1])
        ft.material_index = mat_idx


def add_uv_quad(bm, pts, uv_coords, mat_idx=0):
    verts = [bm.verts.new(p) for p in pts]
    f = bm.faces.new(verts)
    f.material_index = mat_idx
    f.smooth = False
    uv_l = bm.loops.layers.uv.verify()
    for loop, uv in zip(f.loops, uv_coords):
        loop[uv_l].uv = uv
    return f


# ---------------------------------------------------------------------------
# Procedural & Texture-Driven PBR Material Library
# ---------------------------------------------------------------------------
def create_materials():
    def load_img(path, colorspace="sRGB"):
        im = bpy.data.images.load(path, check_existing=True)
        im.colorspace_settings.name = colorspace
        return im

    decals_img = load_img(DECALS_TEX, "sRGB")

    def make_simple(name, rgba, rough=0.45, metal=0.05, clearcoat=0.0, emit=None, emit_str=1.0, alpha=1.0):
        m = bpy.data.materials.new(name)
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = rgba
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if "Coat Weight" in b.inputs and clearcoat > 0.0:
            b.inputs["Coat Weight"].default_value = clearcoat
        if emit is not None and "Emission Color" in b.inputs:
            b.inputs["Emission Color"].default_value = emit
            b.inputs["Emission Strength"].default_value = emit_str
        if alpha < 1.0:
            if "Alpha" in b.inputs:
                b.inputs["Alpha"].default_value = alpha
            if hasattr(m, "surface_render_method"):
                m.surface_render_method = "BLENDED"
        return m

    def make_weathered_paint(name, base_col=(0.68, 0.67, 0.64), dark_col=(0.24, 0.23, 0.21), rough=0.52):
        m = bpy.data.materials.new(name)
        nt = m.node_tree
        b = nt.nodes.get("Principled BSDF")
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 9.0
        noise.inputs["Detail"].default_value = 6.0
        noise.inputs["Roughness"].default_value = 0.65
        ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
        ao.inputs["Distance"].default_value = 0.35
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.36
        ramp.color_ramp.elements[0].color = (*dark_col, 1.0)
        ramp.color_ramp.elements[1].position = 0.80
        ramp.color_ramp.elements[1].color = (*base_col, 1.0)
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "FLOAT"
        mix.inputs["Factor"].default_value = 0.35
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.08
        nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], mix.inputs["B"])
        nt.links.new(ao.outputs["AO"], mix.inputs["A"])
        nt.links.new(mix.outputs["Result"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = 0.06
        return m

    def make_decal_mat(name, emit_str=0.0, rough=0.32):
        m = bpy.data.materials.new(name)
        nt = m.node_tree
        b = nt.nodes.get("Principled BSDF")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = decals_img
        nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = rough
        if emit_str > 0.0 and "Emission Color" in b.inputs:
            nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = emit_str
        return m

    mats = {
        "truck_paint":  make_weathered_paint("Kei_Truck_Paint", (0.72, 0.71, 0.68), (0.34, 0.33, 0.31), rough=0.46),
        "box_paint":    make_weathered_paint("Box_White_Paint", (0.64, 0.64, 0.62), (0.32, 0.32, 0.30), rough=0.52),
        "metal_dark":   make_simple("Chassis_Trim_Black", (0.042, 0.044, 0.048, 1.0), rough=0.56, metal=0.35),
        "cable_blk":    make_simple("Rubber_Cable_Black", (0.025, 0.026, 0.029, 1.0), rough=0.68, metal=0.02),
        "tire":         make_simple("Tire_Rubber",        (0.028, 0.029, 0.032, 1.0), rough=0.78, metal=0.02),
        "steel_silver": make_simple("Steel_Silver",       (0.320, 0.340, 0.365, 1.0), rough=0.46, metal=0.72),
        "stainless":    make_simple("Kitchen_Stainless",  (0.580, 0.600, 0.620, 1.0), rough=0.26, metal=0.90),
        "lpg_grey":     make_weathered_paint("LPG_Cylinder_Grey", (0.58, 0.59, 0.57), (0.36, 0.36, 0.34), rough=0.50),
        "brass":        make_simple("Brass_Valve",        (0.660, 0.480, 0.160, 1.0), rough=0.32, metal=0.90),
        "glass":        make_simple("Cab_Window_Glass",   (0.035, 0.048, 0.060, 1.0), rough=0.08, metal=0.05, clearcoat=0.85, alpha=0.45),
        "hl_emit":      make_simple("Headlight_Warm",     (0.860, 0.870, 0.880, 1.0), rough=0.22, emit=(1.0, 0.90, 0.72, 1.0), emit_str=0.68),
        "amber_light":  make_simple("Amber_Indicator",    (0.850, 0.360, 0.020, 1.0), rough=0.22, emit=(0.95, 0.40, 0.02, 1.0), emit_str=1.4),
        "red_tail":     make_simple("Red_Taillight",      (0.750, 0.040, 0.030, 1.0), rough=0.18, emit=(0.95, 0.08, 0.04, 1.0), emit_str=2.2),
        "tube_warm":    make_simple("Awning_Tube_Warm",   (1.000, 0.880, 0.640, 1.0), rough=0.18, emit=(1.0, 0.84, 0.52, 1.0), emit_str=2.2),
        "wood_warm":    make_weathered_paint("Warm_Serving_Wood", (0.46, 0.25, 0.11), (0.28, 0.14, 0.05), rough=0.52),
        "noren_cloth":  make_weathered_paint("Noren_Tan_Cloth",   (0.52, 0.41, 0.28), (0.30, 0.22, 0.14), rough=0.92),
        "ceramic_wht":  make_simple("Ceramic_Bowl_Cream", (0.880, 0.850, 0.780, 1.0), rough=0.16, clearcoat=0.70),
        "broth_gold":   make_simple("Ramen_Broth",        (0.650, 0.380, 0.120, 1.0), rough=0.14, emit=(0.75, 0.42, 0.12, 1.0), emit_str=0.35),
        "bottle_yel":   make_simple("Bottle_Yellow",      (0.840, 0.640, 0.080, 1.0), rough=0.34),
        "bottle_red":   make_simple("Bottle_Red",         (0.740, 0.100, 0.070, 1.0), rough=0.34),
        "stool_blue":   make_simple("Plastic_Stool_Blue", (0.140, 0.260, 0.420, 1.0), rough=0.44),
        "stool_tan":    make_simple("Plastic_Stool_Tan",  (0.560, 0.480, 0.340, 1.0), rough=0.46),
        "stool_olive":  make_simple("Plastic_Stool_Olive",(0.240, 0.310, 0.210, 1.0), rough=0.46),
        "stool_grey":   make_simple("Plastic_Stool_Grey", (0.420, 0.430, 0.410, 1.0), rough=0.46),
        "decal_flat":   make_decal_mat("Decal_Flat", emit_str=0.0, rough=0.38),
        "lantern_glow": make_decal_mat("Lantern_Emissive", emit_str=2.9, rough=0.58),
    }
    return mats


# ---------------------------------------------------------------------------
# PASS 1: Hard-Surface Kei-Truck Cab, Chassis, Wheels & Cargo Box
# ---------------------------------------------------------------------------
def build_pass1_kei_truck_and_box(mats, col):
    Y_FA, Y_RA = -1.10, +0.92
    Z_WH, R_TIRE = 0.275, 0.275

    # 1. CHASSIS & 4 STAMPED STEEL WHEELS
    bm_ch = bmesh.new()
    # Ladder frame rails, crossmembers, battery box, spare tire, muffler, axles, mudflaps
    for sgn in (1.0, -1.0):
        add_box(bm_ch, (sgn * 0.34, 0.00, 0.38), (0.07, 2.95, 0.10), mat_idx=0)
        add_box(bm_ch, (sgn * 0.64, 1.25, 0.22), (0.16, 0.02, 0.24), mat_idx=0)  # rear mudflaps
    add_cyl(bm_ch, (0.0, Y_FA, Z_WH), 0.038, 1.26, axis=(1, 0, 0), segs=12, mat_outer=0)
    add_cyl(bm_ch, (0.0, Y_RA, Z_WH), 0.044, 1.26, axis=(1, 0, 0), segs=12, mat_outer=0)
    add_cyl(bm_ch, (0.0, Y_RA, Z_WH), 0.105, 0.19, axis=(0, 1, 0), segs=14, mat_outer=0)  # rear diff
    add_cyl(bm_ch, (0.0, 1.42, 0.31), 0.245, 0.13, axis=(0, 0, 1), segs=20, mat_outer=1)   # spare tire
    add_box(bm_ch, (0.42, -0.14, 0.39), (0.20, 0.34, 0.20), bevel=0.015, mat_idx=0)        # battery box
    add_cyl(bm_ch, (-0.28, 0.65, 0.33), 0.065, 0.42, axis=(0, 1, 0), segs=12, mat_outer=2) # muffler
    add_cyl(bm_ch, (-0.28, 1.05, 0.31), 0.022, 0.45, axis=(0, 1, 0), segs=10, mat_outer=2) # exhaust pipe
    # Inner wheel-well tubs & underbed frame apron (prevents seeing sky above rear/front wheels in side view)
    add_box(bm_ch, (0.0, Y_RA, 0.50), (1.22, 0.70, 0.14), mat_idx=0)
    add_box(bm_ch, (0.0, Y_FA, 0.50), (1.14, 0.68, 0.14), mat_idx=0)
    add_box(bm_ch, (-0.34, 0.18, 0.46), (0.34, 0.75, 0.16), mat_idx=0)  # inner under-chassis tank/shield

    # 4 Stamped-Steel Kei Truck Wheels (recessed hub dome + 4 lugs + slotted steel dish + rounded rubber tire)
    for (wy, sgn_side) in [(Y_FA, 1.0), (Y_FA, -1.0), (Y_RA, 1.0), (Y_RA, -1.0)]:
        wx_out = 0.715
        wx_in = 0.560
        n_rad = 36
        prof = [
            (wx_in,         0.165, 1),
            (wx_in - 0.008, 0.232, 1),
            (wx_in + 0.012, 0.271, 1),
            (wx_in + 0.032, R_TIRE, 1),
            (wx_out - 0.032, R_TIRE, 1),
            (wx_out - 0.012, 0.271, 1),
            (wx_out + 0.006, 0.230, 1),
            (wx_out - 0.002, 0.168, 2),
            (wx_out - 0.024, 0.148, 2),
            (wx_out - 0.044, 0.110, 2),
            (wx_out - 0.046, 0.055, 2),
            (wx_out - 0.016, 0.045, 2),
            (wx_out - 0.014, 0.000, 2),
        ]
        rings = []
        for px, pr, mi in prof:
            rv = []
            for k in range(n_rad):
                a = 2.0 * math.pi * (k / n_rad)
                rv.append(bm_ch.verts.new((sgn_side * px, wy + pr * math.cos(a), Z_WH + pr * math.sin(a))))
            rings.append((rv, mi))
        for p_idx in range(len(rings) - 1):
            r0, m0 = rings[p_idx]
            r1, m1 = rings[p_idx + 1]
            mat_f = m1 if m1 == 2 else m0
            for k in range(n_rad):
                kn = (k + 1) % n_rad
                q = (r0[k], r0[kn], r1[kn], r1[k])
                f = bm_ch.faces.new(q if sgn_side > 0 else tuple(reversed(q)))
                f.material_index = mat_f
                f.smooth = True
        for k_lug in range(4):
            a_l = k_lug * math.pi * 0.5 + 0.35
            add_cyl(bm_ch, (sgn_side * (wx_out - 0.036), wy + 0.068 * math.cos(a_l), Z_WH + 0.068 * math.sin(a_l)),
                    0.011, 0.018, axis=(1, 0, 0), segs=10, mat_outer=0)
        for k_slot in range(8):
            a_s = k_slot * (2.0 * math.pi / 8.0)
            add_cyl(bm_ch, (sgn_side * (wx_out - 0.036), wy + 0.122 * math.cos(a_s), Z_WH + 0.122 * math.sin(a_s)),
                    0.012, 0.008, axis=(1, 0, 0), segs=8, mat_outer=0)

    make_obj("Truck_Chassis_And_Wheels", bm_ch, [mats["metal_dark"], mats["tire"], mats["steel_silver"]], col, smooth=True)

    # 2. SUBSURF LEVEL 2 1990s SUZUKI CARRY / DAIHATSU HIJET KEI-TRUCK CAB
    #    Built strictly from a pure all-quad watertight thick-walled automotive cage + Subdivision Surface Level 2:
    #      - Wide plump rounded vertical front nose (almost vertical up past large headlights, curving ~38 deg up windshield)
    #      - Shortened crowned cab roof (Y = -1.075 .. -0.56) w/ ~8-10cm radiused automotive corners everywhere
    #      - Thick stamped A-pillars & lowered door windows (tall ~19cm rolled roof header rail)
    #      - 2x larger recessed rectangular headlight buckets, flared circular wheel arches
    bm_cab = bmesh.new()
    crease_l = bm_cab.edges.layers.float.new("crease_edge")
    # Material slots: 0=truck_paint, 1=metal_dark (inner jambs / wheel well liners)

    def set_crease(v0, v1, val):
        e = bm_cab.edges.get((v0, v1))
        if e is not None and val > e[crease_l]:
            e[crease_l] = val

    W_BELT = 0.725
    W_ROOF = 0.672

    def cab_w(z):
        if z <= 0.945:
            return W_BELT
        return W_BELT - (W_BELT - W_ROOF) * smoothstep((z - 0.945) / 0.790)

    def nose_y_center(z):
        # Slightly rounded & vertical front nose up past headlights (Z=0.76), crisp stamped character shelf
        # at Z=0.795..0.818, rolling cleanly over cowl (Z=0.945) into ~38.4 deg convex-curved windshield!
        if z <= 0.760:
            t = max(0.0, min(1.0, (z - 0.435) / (0.760 - 0.435)))
            return -1.798 - 0.018 * math.sin(t * math.pi)
        if z <= 0.795:
            t = (z - 0.760) / (0.795 - 0.760)
            return -1.798 + 0.008 * t
        if z <= 0.818:
            t = (z - 0.795) / (0.818 - 0.795)
            return -1.790 + 0.016 * t  # crisp stamped horizontal nose crease shelf across front nose!
        if z <= 0.945:
            t = (z - 0.818) / (0.945 - 0.818)
            return -1.774 + 0.052 * (t ** 1.35)  # smooth roll to cowl Y=-1.722!
        # Curved windshield (~38.4 deg rake from (-1.722, 0.945) up to (-1.095, 1.735) + +2.0cm forward convexity!)
        f = max(0.0, min(1.0, (z - 0.945) / (1.735 - 0.945)))
        return (-1.722 + 0.627 * f) - 0.020 * math.sin(f * math.pi)

    def nose_bow_x(x, x_edge=0.585):
        u = min(1.0, abs(x) / x_edge)
        return 0.022 * (u * u)

    def front_profile_pt(u_tag, z):
        # Returns (x, y) around the full outer cab perimeter ring at height z.
        w = cab_w(z)
        yn_c = nose_y_center(z)
        yn_e = yn_c + nose_bow_x(0.575, 0.585)
        r_c = 0.130 if z <= 0.945 else (0.130 - 0.028 * smoothstep((z - 0.945) / 0.790))
        x_f = w - r_c
        ys_start = yn_e + r_c

        # Window slant shift for A-pillar front window edge above beltline Z=0.945 -> 1.530:
        f_w = max(0.0, min(1.0, (z - 0.945) / (1.530 - 0.945))) if z > 0.945 else 0.0
        y_ap_rear_win = -1.470 + 0.505 * f_w

        if isinstance(u_tag, tuple) and u_tag[0] == "F":
            xx = u_tag[1] * (x_f / 0.590)
            return (xx, yn_c + nose_bow_x(xx, x_f))
        if isinstance(u_tag, tuple) and u_tag[0] == "C":
            _, sgn, ang_deg = u_tag
            rad = math.radians(ang_deg)
            return (sgn * (x_f + r_c * math.sin(rad)), (yn_e + r_c) - r_c * math.cos(rad))
        if isinstance(u_tag, tuple) and u_tag[0] == "SL":
            _, sgn, fy = u_tag  # interpolates cleanly between A-pillar rear edge & B-pillar (-0.675)!
            y0 = ys_start if fy < 0.0 else (y_ap_rear_win + fy * (-0.675 - y_ap_rear_win))
            if fy == -1.0:
                y0 = -0.560
            elif fy == -2.0:
                y0 = -0.675
            return (sgn * w, y0)
        if isinstance(u_tag, tuple) and u_tag[0] == "R":
            xx = u_tag[1] * (x_f / 0.590)
            return (xx, -0.560)
        raise ValueError(u_tag)

    # Ordered closed horizontal loop of 26 U-stations around perimeter (CCW viewed from top):
    # Right Rear(-0.56) -> Right Side forward -> Right Corner -> Front Nose -> Left Corner -> Left Side back -> Rear Wall!
    U_STATIONS = [
        ("SL", -1.0, -1.0),   # 0: (-w, -0.560) Rear-Right corner
        ("SL", -1.0, -2.0),   # 1: (-w, -0.675) B-pillar front edge
        ("SL", -1.0, 0.93),   # 2: (-w, -0.730) aligns rear-to-front seamlessly above & below Z=0.945!
        ("SL", -1.0, 0.70),   # 3: (-w, -0.915)
        ("SL", -1.0, 0.48),   # 4: (-w, -1.100) wheel arch apex / mid window
        ("SL", -1.0, 0.25),   # 5: (-w, -1.285)
        ("SL", -1.0, 0.00),   # 6: (-w, -1.470..A-pillar rear edge!)
        ("C",  -1.0, 72.0),   # 7: R corner side shoulder
        ("C",  -1.0, 36.0),   # 8: R corner 45 deg
        ("F", -0.590),        # 9: Front R outer nose / R headlight outer edge!
        ("F", -0.250),        # 10: Front R headlight inner edge!
        ("F",  0.000),        # 11: Front Center!
        ("F", +0.250),        # 12: Front L headlight inner edge!
        ("F", +0.590),        # 13: Front L outer nose / L headlight outer edge!
        ("C",  +1.0, 36.0),   # 14: L corner 45 deg
        ("C",  +1.0, 72.0),   # 15: L corner side shoulder
        ("SL", +1.0, 0.00),   # 16: (+w, -1.470..A-pillar rear edge!)
        ("SL", +1.0, 0.25),   # 17: (+w, -1.285)
        ("SL", +1.0, 0.48),   # 18: (+w, -1.100)
        ("SL", +1.0, 0.70),   # 19: (+w, -0.915)
        ("SL", +1.0, 0.93),   # 20: (+w, -0.730)
        ("SL", +1.0, -2.0),   # 21: (+w, -0.675) B-pillar front edge
        ("SL", +1.0, -1.0),   # 22: (+w, -0.560) Rear-Left corner
        ("R",  +0.590),       # 23: Rear wall L inner
        ("R",  +0.250),       # 24: Rear wall L mid
        ("R",   0.000),       # 25: Rear wall center
        ("R",  -0.250),       # 26: Rear wall R mid
        ("R",  -0.590),       # 27: Rear wall R inner
    ]
    NU = len(U_STATIONS)

    # Fine-tune exact wheel arch side Y coords for stations 2..6 (on Right) and 16..20 (on Left) below beltline so arch span [-1.47 .. -0.73] is razor-even!
    def station_xy(ui, z):
        u_tag = U_STATIONS[ui]
        if z <= 0.945 and isinstance(u_tag, tuple) and u_tag[0] == "SL":
            sgn, fy = u_tag[1], u_tag[2]
            if fy in (0.00, 0.25, 0.48, 0.70, 0.93):
                arch_map = {0.00: -1.470, 0.25: -1.285, 0.48: -1.100, 0.70: -0.915, 0.93: -0.730}
                return (sgn * cab_w(z), arch_map[fy])
        return front_profile_pt(u_tag, z)

    # Upper Ring Grid from Z=0.750 up to Roof Edge Z=1.735:
    # Holding loops at Z=0.795..0.818 (horizontal nose crease), Z=0.945..0.980 (beltline), Z=1.530..1.565 (door header), Z=1.625..1.658 (ws brow)
    Z_UPPER = [0.750, 0.795, 0.818, 0.895, 0.945, 0.980, 1.150, 1.335, 1.530, 1.565, 1.625, 1.658, 1.698, 1.735]

    def is_upper_opening(iz, iu):
        # Returns opening category id or None ('ws', 'win_r', 'win_l', 'win_back')
        if 5 <= iz <= 9 and 9 <= iu <= 12:
            return "ws"       # Z = 0.980 .. 1.625 (curvilinear ~38.4 deg front windshield)
        if 5 <= iz <= 7 and 1 <= iu <= 5:
            return "win_r"    # Z = 0.980 .. 1.530 (lowered door window + 20.5cm thick stamped roof header rail!)
        if 5 <= iz <= 7 and 16 <= iu <= 20:
            return "win_l"
        if 6 <= iz <= 7 and 23 <= iu <= 26:
            return "win_back"
        return None

    # Create Outer Vertices + Mid-Jamb Holding Ring + Thick Inner Cabin Wall Vertices (-0.062 m thickness)
    T_WALL = 0.062
    out_u = []
    in_u = []
    for iz, zz in enumerate(Z_UPPER):
        row_o, row_i = [], []
        pts_xy = [station_xy(iu, zz) for iu in range(NU)]
        cy_avg = sum(p[1] for p in pts_xy) / NU
        for iu in range(NU):
            px, py = pts_xy[iu]
            row_o.append(bm_cab.verts.new((px, py, zz)))
            vx, vy = -px, cy_avg - py
            vlen = math.hypot(vx, vy) or 1.0
            in_x = px + (vx / vlen) * T_WALL
            in_y = py + (vy / vlen) * T_WALL
            in_z = zz - (0.045 if iz >= len(Z_UPPER) - 1 else (0.025 if iz == len(Z_UPPER) - 2 else 0.0))
            row_i.append(bm_cab.verts.new((in_x, in_y, in_z)))
        out_u.append(row_o)
        in_u.append(row_i)

    # Create Upper Outer + Inner quads AND bridge opening jambs ALL IN PAINTED STEEL (mat=0) with mid-jamb holding loop (zero black edge bleeding!)
    jamb_hold_cache = {}
    def get_jamb_hold(iz_n, iu_n):
        key = (iz_n, iu_n)
        if key not in jamb_hold_cache:
            vo, vi = out_u[iz_n][iu_n], in_u[iz_n][iu_n]
            jamb_hold_cache[key] = bm_cab.verts.new(vo.co.lerp(vi.co, 0.30))
        return jamb_hold_cache[key]

    for iz in range(len(Z_UPPER) - 1):
        for iu in range(NU):
            inext = (iu + 1) % NU
            op = is_upper_opening(iz, iu)
            if op is None:
                fo = bm_cab.faces.new((out_u[iz][iu], out_u[iz][inext], out_u[iz + 1][inext], out_u[iz + 1][iu]))
                fo.material_index = 0; fo.smooth = True
                fi = bm_cab.faces.new((in_u[iz][inext], in_u[iz][iu], in_u[iz + 1][iu], in_u[iz + 1][inext]))
                fi.material_index = 1; fi.smooth = True
            else:
                for (a_pair, b_pair), is_solid_adj in [
                    (((iz, iu), (iz, inext)), is_upper_opening(iz - 1, iu) is None),
                    (((iz + 1, inext), (iz + 1, iu)), is_upper_opening(iz + 1, iu) is None),
                    (((iz + 1, iu), (iz, iu)), is_upper_opening(iz, (iu - 1) % NU) is None),
                    (((iz, inext), (iz + 1, inext)), is_upper_opening(iz, inext) is None),
                ]:
                    if is_solid_adj:
                        vo0, vo1 = out_u[a_pair[0]][a_pair[1]], out_u[b_pair[0]][b_pair[1]]
                        vh0, vh1 = get_jamb_hold(*a_pair), get_jamb_hold(*b_pair)
                        vi0, vi1 = in_u[a_pair[0]][a_pair[1]], in_u[b_pair[0]][b_pair[1]]
                        f1 = bm_cab.faces.new((vo0, vo1, vh1, vh0))
                        f1.material_index = 0; f1.smooth = True
                        f2 = bm_cab.faces.new((vh0, vh1, vi1, vi0))
                        f2.material_index = 0; f2.smooth = True
                        # Crisp ~0.65 stamped sheet-metal lip creases around windshield, door windows & corner jambs!
                        set_crease(vo0, vo1, 0.65)
                        set_crease(vh0, vh1, 0.45)
                        set_crease(vo0, vh0, 0.68)
                        set_crease(vh0, vi0, 0.68)
                        set_crease(vo1, vh1, 0.68)
                        set_crease(vh1, vi1, 0.68)

    # Apply crisp ~0.65 edge creasing to horizontal nose character line (Z=0.795 & Z=0.818) & door beltline shoulder (Z=0.945)!
    for iu in range(NU):
        inext = (iu + 1) % NU
        if 6 <= iu <= 15:  # spans cleanly across entire front nose & gently wraps into door corners!
            set_crease(out_u[1][iu], out_u[1][inext], 0.62)  # Z = 0.795 bottom nose crease
            set_crease(out_u[2][iu], out_u[2][inext], 0.65)  # Z = 0.818 sharp upper nose character line
        if 0 <= iu <= 21:  # crisp stamped horizontal beltline crease along front & both doors (rear bulkhead kept soft)
            set_crease(out_u[4][iu], out_u[4][inext], 0.55)  # Z = 0.945 beltline cowl/sill shoulder!

    # --- CROWNED SHORT ROOF CAP (connects Z=1.735 top outer & inner rings cleanly in pure quads!) ---
    # Front brow edge indices 9..13 (X=-0.567..+0.567), Rear wall edge indices 23..27 (+0.567..-0.567)
    # Left rail outer edge indices 16..22 (7 edges -> merge or loft clean 5x5 grid with corner quads 6..9 / 13..16 / 22..23 / 27..0!)
    # Check outer ring indices:
    # Front = [9, 10, 11, 12, 13] (4 quads across X)
    # L Corner = [13, 14, 15, 16] (3 edges!)
    # L Side = [16, 17, 18, 19, 20, 21, 22] (6 edges -> map middle row seamlessly!)
    # R Corner = [6, 7, 8, 9] (3 edges), R Side = [0, 1, 2, 3, 4, 5, 6] (6 edges)
    # To make an EXACT 1-to-1 ALL-QUAD roof grid with ZERO poles on corners & edges:
    # Trace Front-to-Back across X=[9, 10, 11, 12, 13] matching Rear X=[27, 26, 25, 24, 23]:
    # Wait: Side stations R=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9] has 9 steps from Rear(-0.56) to Front(-1.075), and L=[22, 21, 20, 19, 18, 17, 16, 15, 14, 13] ALSO has 9 steps!
    # Look how symmetrical that is: BOTH left edge (22->13) AND right edge (0->9) have 9 spans along Y, and BOTH front (9..13) AND rear (27..23) have 4 spans along X!!
    # So building a 10 x 5 grid from Rear (row 0 = [0, 27, 26, 25, 24, 23, 22]) to Front (row 9 = [9, ..., 13]) gives 100% EXACT 1-to-1 ALL-QUAD MATCH!!
    # Wait: Rear row has 7 outer perimeter nodes [0, 27, 26, 25, 24, 23, 22] (6 edges wide!) while Front edge 9..13 has [8/9..13/14] = [8, 9, 10, 11, 12, 13, 14] (6 edges wide!!)!
    # BINGO!! Look at indices 8 and 14 (the front 45° corners):
    # Right edge back-to-front = [0, 1, 2, 3, 4, 5, 6, 7, 8] (9 rows: row 0=0 rear .. row 8=8 front corner!)
    # Left edge back-to-front  = [22, 21, 20, 19, 18, 17, 16, 15, 14] (9 rows: row 0=22 rear .. row 8=14 front corner!)
    # Row 0 (Rear edge)  = [0, 27, 26, 25, 24, 23, 22] (7 stations across X!)
    # Row 8 (Front edge) = [8, 9, 10, 11, 12, 13, 14] (7 stations across X!)
    # Interior rows 1..7 smoothly crown +0.036 m vertically over roof center! ZERO T-junctions, ZERO poles, ZERO ngons!!
    for target_grid, ring_top, mat_r, flip_n in ((True, out_u[-1], 0, False), (False, in_u[-1], 1, True)):
        r_right = [0, 1, 2, 3, 4, 5, 6, 7, 8]
        r_left  = [22, 21, 20, 19, 18, 17, 16, 15, 14]
        r_rear  = [0, 27, 26, 25, 24, 23, 22]
        r_front = [8, 9, 10, 11, 12, 13, 14]
        n_rr, n_cc = 9, 7
        rc_grid = []
        for ir in range(n_rr):
            fy = ir / (n_rr - 1)
            row = []
            for ic in range(n_cc):
                if ir == 0:
                    row.append(ring_top[r_rear[ic]])
                elif ir == n_rr - 1:
                    row.append(ring_top[r_front[ic]])
                elif ic == 0:
                    row.append(ring_top[r_right[ir]])
                elif ic == n_cc - 1:
                    row.append(ring_top[r_left[ir]])
                else:
                    fx = ic / (n_cc - 1)
                    # Smooth bilinear + Coons interpolation with gentle crown peak over short roof!
                    pr0 = ring_top[r_rear[ic]].co
                    pr1 = ring_top[r_front[ic]].co
                    ps0 = ring_top[r_right[ir]].co
                    ps1 = ring_top[r_left[ir]].co
                    bx = ps0.x * (1.0 - fx) + ps1.x * fx
                    by = pr0.y * (1.0 - fy) + pr1.y * fy
                    bz_b = (1.0 - fy) * pr0.z + fy * pr1.z
                    crown = (0.042 if target_grid else 0.032) * math.sin(fx * math.pi) * math.sin(fy * math.pi)
                    row.append(bm_cab.verts.new((bx, by, bz_b + crown)))
            rc_grid.append(row)
        for ir in range(n_rr - 1):
            for ic in range(n_cc - 1):
                q = (rc_grid[ir][ic], rc_grid[ir][ic + 1], rc_grid[ir + 1][ic + 1], rc_grid[ir + 1][ic])
                f = bm_cab.faces.new(tuple(reversed(q)) if flip_n else q)
                f.material_index = mat_r; f.smooth = True

    # --- LOWER BODY SHELL (Z=0.435..0.750): NOSE APRON, RECESSED 2x HEADLIGHT BUCKETS, FLARED CIRCULAR ARCHES & SEALED FLOOR ---
    # 1) Front Nose, Corners & Front Cheek (IU 6..16 cleanly spanning [-1.47 R side -> nose -> +1.47 L side] for Z = [0.435, 0.465, 0.535, 0.648, 0.750])
    Z_LOW_F = [0.435, 0.465, 0.535, 0.648, 0.750]
    lf_o = []
    lf_i = []
    for jz, zz in enumerate(Z_LOW_F):
        if jz == len(Z_LOW_F) - 1:
            row_o = [out_u[0][iu] for iu in range(6, 17)]
            row_i = [in_u[0][iu] for iu in range(6, 17)]
        else:
            row_o, row_i = [], []
            for iu in range(6, 17):
                px, py = station_xy(iu, zz)
                row_o.append(bm_cab.verts.new((px, py, zz)))
                vx, vy = -px, -1.10 - py
                vl = math.hypot(vx, vy) or 1.0
                row_i.append(bm_cab.verts.new((px + (vx / vl) * T_WALL, py + (vy / vl) * T_WALL, zz)))
        lf_o.append(row_o); lf_i.append(row_i)

    # Front nose spans local columns k=0..9 matching IU 6..16:
    # - IU 9..10 (k=3): Right 2x Headlight Cavity (X=-0.590..-0.250, Z=0.535..0.750 -> jz=2,3!)
    # - IU 12..13 (k=6): Left 2x Headlight Cavity (X=+0.250..+0.590, Z=0.535..0.750 -> jz=2,3!)
    for jz in range(len(Z_LOW_F) - 1):
        for k in range(len(lf_o[0]) - 1):
            if jz in (2, 3) and k in (3, 6):
                # Extrude single smooth Subsurf Level 2 recessed headlight pocket (+0.052m along +Y!) cleanly merging top & bottom rows!
                if jz == 2:
                    # Build full 2-row headlight pocket spanning jz=2 bottom (Z=0.535) to jz=4 top (Z=0.750) cleanly with holding rim!
                    b0, b1 = lf_o[2][k], lf_o[2][k + 1]
                    m0, m1 = lf_o[3][k], lf_o[3][k + 1]
                    t0, t1 = lf_o[4][k], lf_o[4][k + 1]
                    rim = [b0, b1, m1, t1, t0, m0]
                    # Holding bezel ring 1.2cm inset & recessed +5.2cm along +Y
                    cx_hl = 0.5 * (b0.co.x + b1.co.x)
                    cz_hl = 0.5 * (b0.co.z + t0.co.z)
                    r_hold = []
                    r_back = []
                    for rv in rim:
                        dx = 0.0 if abs(rv.co.x - cx_hl) < 0.01 else (1.0 if rv.co.x > cx_hl else -1.0)
                        dz = 0.0 if abs(rv.co.z - cz_hl) < 0.01 else (1.0 if rv.co.z > cz_hl else -1.0)
                        r_hold.append(bm_cab.verts.new((rv.co.x - dx * 0.010, rv.co.y + 0.014, rv.co.z - dz * 0.010)))
                        r_back.append(bm_cab.verts.new((rv.co.x - dx * 0.016, rv.co.y + 0.054, rv.co.z - dz * 0.016)))
                    for m in range(6):
                        mn = (m + 1) % 6
                        bm_cab.faces.new((rim[m], r_hold[m], r_hold[mn], rim[mn])).material_index = 1
                        bm_cab.faces.new((r_hold[m], r_back[m], r_back[mn], r_hold[mn])).material_index = 1
                        set_crease(rim[m], rim[mn], 0.60)
                        set_crease(r_hold[m], r_hold[mn], 0.55)
                    # Back face partitioned cleanly into 2 quads across mid-line r_back[5]--r_back[2]!
                    bm_cab.faces.new((r_back[0], r_back[1], r_back[2], r_back[5])).material_index = 1
                    bm_cab.faces.new((r_back[5], r_back[2], r_back[3], r_back[4])).material_index = 1
                # Inner cabin lining still closed cleanly inside so cabinet stays 100% solid!
                fi = bm_cab.faces.new((lf_i[jz][k + 1], lf_i[jz][k], lf_i[jz + 1][k], lf_i[jz + 1][k + 1]))
                fi.material_index = 1; fi.smooth = True
            else:
                fo = bm_cab.faces.new((lf_o[jz][k], lf_o[jz][k + 1], lf_o[jz + 1][k + 1], lf_o[jz + 1][k]))
                fo.material_index = 0; fo.smooth = True
                fi = bm_cab.faces.new((lf_i[jz][k + 1], lf_i[jz][k], lf_i[jz + 1][k], lf_i[jz + 1][k + 1]))
                fi.material_index = 1; fi.smooth = True

    # 2) Rear Cab Lower Wall & Rear Door Pillars (Z=0.28..0.750 around IU 21..27 -> 0..2 cleanly!)
    Z_LOW_R = [0.280, 0.435, 0.560, 0.750]
    lr_iu = [20, 21, 22, 23, 24, 25, 26, 27, 0, 1, 2]
    lr_o, lr_i = [], []
    for jz, zz in enumerate(Z_LOW_R):
        if jz == len(Z_LOW_R) - 1:
            lr_o.append([out_u[0][iu] for iu in lr_iu])
            lr_i.append([in_u[0][iu] for iu in lr_iu])
        else:
            ro, ri = [], []
            for iu in lr_iu:
                px, py = station_xy(iu, zz)
                ro.append(bm_cab.verts.new((px, py, zz)))
                vx, vy = -px, -0.80 - py
                vl = math.hypot(vx, vy) or 1.0
                ri.append(bm_cab.verts.new((px + (vx / vl) * T_WALL, py + (vy / vl) * T_WALL, zz)))
            lr_o.append(ro); lr_i.append(ri)
    for jz in range(len(Z_LOW_R) - 1):
        for k in range(len(lr_iu) - 1):
            fo = bm_cab.faces.new((lr_o[jz][k], lr_o[jz][k + 1], lr_o[jz + 1][k + 1], lr_o[jz + 1][k]))
            fo.material_index = 0; fo.smooth = True
            fi = bm_cab.faces.new((lr_i[jz][k + 1], lr_i[jz][k], lr_i[jz + 1][k], lr_i[jz + 1][k + 1]))
            fi.material_index = 1; fi.smooth = True

    # 3) Left & Right Smooth Subsurf Level 2 Circular Wheel Arch Surrounds + Stamped Flare Lip + Inner Well Return!
    # Cleanly joins the 8 perimeter verts around [arch rear (-0.73, 0.28..0.75) -> top (-1.47..0.73, 0.75) -> front (-1.47, 0.75..0.435)]
    for sgn in (1.0, -1.0):
        # Build exact 9 boundary outer verts matching existing grid vertices (ZERO T-junctions!):
        if sgn < 0:
            # Right side (-X): IU 2 (-0.73) -> IU 6 (-1.47)
            perim = [
                lr_o[0][-1], lr_o[1][-1], lr_o[2][-1],
                out_u[0][2], out_u[0][3], out_u[0][4], out_u[0][5], out_u[0][6],
                lf_o[3][0], lf_o[2][0], lf_o[1][0], lf_o[0][0],
            ]
            # Wait: check lf_o front cheek vs rear edge! Front cheek runs down to Z=0.435, arch sits cleanly inside (-1.47 .. -0.73)
            # Seal bottom step from Y=-1.47 (0.435) back to (-1.47, 0.28) cleanly on arch corner!
        else:
            # Left side (+X): IU 16 (-1.47) -> IU 20 (-0.73)
            perim = [
                lf_o[0][-1], lf_o[1][-1], lf_o[2][-1], lf_o[3][-1],
                out_u[0][16], out_u[0][17], out_u[0][18], out_u[0][19], out_u[0][20],
                lr_o[2][0], lr_o[1][0], lr_o[0][0],
            ]
        n_w = len(perim) - 1  # 11 clean outer perimeter edges!
        flare_peak = []
        arch_in = []
        arch_well = []
        # True radial angle projection from each perimeter vertex onto circular wheel arch (zero tangential twist or front tab!)
        for k in range(n_w + 1):
            pv = perim[k].co
            th_raw = math.atan2(max(0.02, pv.z - Z_WH), pv.y - Y_FA)
            th_deg = max(4.0, min(152.0, math.degrees(th_raw)))
            if k == 0 and sgn < 0:
                th_deg = 4.0
            elif k == n_w and sgn < 0:
                th_deg = 152.0
            elif k == 0 and sgn > 0:
                th_deg = 152.0
            elif k == n_w and sgn > 0:
                th_deg = 4.0
            th = math.radians(th_deg)
            yi = Y_FA + 0.340 * math.cos(th)
            zi = max(0.280, min(0.625, Z_WH + 0.340 * math.sin(th)))
            yf = Y_FA + 0.376 * math.cos(th)
            zf = max(0.280, min(0.660, Z_WH + 0.376 * math.sin(th)))
            flare_peak.append(bm_cab.verts.new((sgn * (W_BELT + 0.020), yf, zf)))
            arch_in.append(bm_cab.verts.new((sgn * W_BELT, yi, zi)))
            arch_well.append(bm_cab.verts.new((sgn * (W_BELT - 0.085), yi, zi)))
        for k in range(n_w):
            q1 = (perim[k], perim[k + 1], flare_peak[k + 1], flare_peak[k])
            q2 = (flare_peak[k], flare_peak[k + 1], arch_in[k + 1], arch_in[k])
            q3 = (arch_in[k], arch_in[k + 1], arch_well[k + 1], arch_well[k])
            for q, mi in ((q1, 0), (q2, 0), (q3, 1)):
                f = bm_cab.faces.new(tuple(reversed(q)) if sgn < 0 else q)
                f.material_index = mi; f.smooth = True
        # Seal inner arch well ends + bottom sills between outer & inner wall!
        for ends in (0, -1):
            # Cap sill end edge cleanly
            f_end = bm_cab.faces.new((perim[ends], flare_peak[ends], arch_in[ends], arch_well[ends]))
            f_end.material_index = 1

    # Seal Cab Underside Floor Pan cleanly in pure quads connecting front apron bottom (lf_o[0]..lf_i[0]) & rear sill (lr_o[0]..lr_i[0])!
    for k in range(len(lf_o[0]) - 1):
        bm_cab.faces.new((lf_i[0][k], lf_i[0][k + 1], lf_o[0][k + 1], lf_o[0][k])).material_index = 1
    for k in range(len(lr_o[0]) - 1):
        bm_cab.faces.new((lr_i[0][k], lr_i[0][k + 1], lr_o[0][k + 1], lr_o[0][k])).material_index = 1
    # Interior sealed dark cab floor pan + inner wheel house tubs (separate interior deck blocking all sky)
    add_box(bm_cab, (0.0, -1.08, 0.44), (1.30, 0.96, 0.08), mat_idx=1)

    make_obj("Kei_Cab_Shell", bm_cab, [mats["truck_paint"], mats["metal_dark"]], col, smooth=True, subd=2)

    # --- 2B. CAB TRIM, SUBSURF BUMPER, 2x LARGER HEADLIGHTS, EMBLEM, CURVED GLASS & INTERIOR ---
    bm_trim = bmesh.new()
    # Material slots: 0=metal_dark, 1=truck_paint, 2=glass, 3=hl_emit, 4=amber_light, 5=decal_flat, 6=stainless
    # 1) Chunky Wrap-Around Matte-Black Bumper (Subsurf Level 2 pure-quad wrap shell! Z=0.245..0.442, proud front Y=-1.895!)
    bm_bump = bmesh.new()
    bp_pts = [
        (-0.748, -1.460), (-0.744, -1.680), (-0.708, -1.785), (-0.630, -1.852),
        (-0.440, -1.878), (0.000, -1.892), (+0.440, -1.878),
        (+0.630, -1.852), (+0.708, -1.785), (+0.744, -1.680), (+0.748, -1.460),
    ]
    z_bl = [0.245, 0.275, 0.415, 0.442]
    bo_r, bi_r = [], []
    for zz in z_bl:
        inset_y = 0.014 if (zz < 0.26 or zz > 0.43) else 0.0
        bo_r.append([bm_bump.verts.new((px, py + (inset_y if py < -1.72 else 0.0), zz)) for px, py in bp_pts])
        bi_r.append([bm_bump.verts.new((px * 0.88, min(-1.46, py + 0.14), zz)) for px, py in bp_pts])
    for iz in range(len(z_bl) - 1):
        for k in range(len(bp_pts) - 1):
            f = bm_bump.faces.new((bo_r[iz][k], bo_r[iz][k + 1], bo_r[iz + 1][k + 1], bo_r[iz + 1][k]))
            f.material_index = 0; f.smooth = True
            f2 = bm_bump.faces.new((bi_r[iz][k + 1], bi_r[iz][k], bi_r[iz + 1][k], bi_r[iz + 1][k + 1]))
            f2.material_index = 0; f2.smooth = True
    for k in range(len(bp_pts) - 1):
        bm_bump.faces.new((bo_r[-1][k], bo_r[-1][k + 1], bi_r[-1][k + 1], bi_r[-1][k])).material_index = 0
        bm_bump.faces.new((bi_r[0][k], bi_r[0][k + 1], bo_r[0][k + 1], bo_r[0][k])).material_index = 0
    for ei, rv in ((0, True), (-1, False)):
        q = (bo_r[0][ei], bi_r[0][ei], bi_r[-1][ei], bo_r[-1][ei])
        bm_bump.faces.new(tuple(reversed(q)) if rv else q).material_index = 0
    make_obj("Cab_Wrap_Bumper", bm_bump, [mats["metal_dark"]], col, smooth=True, subd=2)

    # 2) Bumper Turn Signals + Front Plate + 2x Larger Recessed Headlight Assemblies + Square Emblem + Curved Glass & Interior!
    for sgn in (1.0, -1.0):
        # Corner turn signal pockets recessed into bumper wings
        add_box(bm_trim, (sgn * 0.56, -1.862, 0.345), (0.135, 0.026, 0.072), bevel=0.010, rot_deg=(0, 0, sgn * 8.0), mat_idx=0)
        add_box(bm_trim, (sgn * 0.56, -1.870, 0.345), (0.105, 0.018, 0.052), bevel=0.008, rot_deg=(0, 0, sgn * 8.0), mat_idx=4)
        # 2x Larger Rectangular Headlight Housings cleanly recessed inside Subsurf nose pockets (Subsurf rounded-rect bezel + sealed-beam lamp + lens!)
        hx = sgn * 0.415
        hz = 0.642
        hy = nose_y_center(hz) + nose_bow_x(hx, 0.585) + 0.028
        # Build smooth rounded-rectangle Subsurf bezel sleeve + inner reflector + curved clear lens!
        bm_hl = bmesh.new()
        hw_b, hh_b = 0.145, 0.092
        hw_i, hh_i = 0.125, 0.072
        ang_r = math.radians(sgn * 2.5)
        ca, sa = math.cos(ang_r), math.sin(ang_r)
        def hl_pt(lx, ly, lz):
            return (hx + lx * ca - ly * sa, hy + lx * sa + ly * ca, hz + lz)
        bz_o = [(-hw_b,-hh_b), (0,-hh_b), (hw_b,-hh_b), (hw_b,0), (hw_b,hh_b), (0,hh_b), (-hw_b,hh_b), (-hw_b,0)]
        bz_m = [(-hw_i,-hh_i), (0,-hh_i), (hw_i,-hh_i), (hw_i,0), (hw_i,hh_i), (0,hh_i), (-hw_i,hh_i), (-hw_i,0)]
        v_o1 = [bm_hl.verts.new(hl_pt(px, -0.022, pz)) for px, pz in bz_o]
        v_o2 = [bm_hl.verts.new(hl_pt(px, +0.015, pz)) for px, pz in bz_o]
        v_m1 = [bm_hl.verts.new(hl_pt(px, -0.024, pz)) for px, pz in bz_m]
        v_m2 = [bm_hl.verts.new(hl_pt(px, +0.016, pz)) for px, pz in bz_m]
        for kb in range(8):
            kbn = (kb + 1) % 8
            for q in ((v_o2[kb], v_o2[kbn], v_o1[kbn], v_o1[kb]), (v_o1[kb], v_o1[kbn], v_m1[kbn], v_m1[kb]), (v_m1[kb], v_m1[kbn], v_m2[kbn], v_m2[kb])):
                f = bm_hl.faces.new(q); f.material_index = 0; f.smooth = True
        make_obj("Cab_HL_Bezel_" + ("L" if sgn > 0 else "R"), bm_hl, [mats["metal_dark"]], col, smooth=True, subd=1)
        # Inner frosted sealed-beam lamp core + clear flush outer lens cleanly nestled inside rounded bezel!
        add_box(bm_trim, (hx, hy + 0.008, hz), (0.242, 0.014, 0.136), bevel=0.010, rot_deg=(0, 0, sgn * 2.5), mat_idx=3)
        add_box(bm_trim, (hx, hy - 0.016, hz), (0.240, 0.006, 0.134), bevel=0.008, rot_deg=(0, 0, sgn * 2.5), mat_idx=2)

        # Door glass & dark rubber seals aligned with crisp ~0.65 creased trapezoidal stamped door opening!
        dg_pts = [
            (sgn * 0.674, -0.684, 0.992), (sgn * 0.674, -1.470, 0.992),
            (sgn * 0.638, -0.972, 1.520), (sgn * 0.638, -0.684, 1.520),
        ]
        dg_v = [bm_trim.verts.new(p) for p in dg_pts]
        bm_trim.faces.new(tuple(dg_v if sgn > 0 else reversed(dg_v))).material_index = 2
        # Recessed rubber window gasket loop tucked 4.5cm inside outer skin + mirror corner gusset!
        add_tube(bm_trim, [(sgn * 0.678, -1.474, 0.992), (sgn * 0.678, -0.682, 0.992)], r=0.010, samples=4, sides=6, mat_idx=0)
        add_tube(bm_trim, [(sgn * 0.642, -0.682, 1.522), (sgn * 0.642, -0.970, 1.522)], r=0.010, samples=4, sides=6, mat_idx=0)
        add_tube(bm_trim, [(sgn * 0.678, -1.472, 0.992), (sgn * 0.642, -0.970, 1.522)], r=0.010, samples=4, sides=6, mat_idx=0)
        add_tube(bm_trim, [(sgn * 0.678, -0.682, 0.992), (sgn * 0.642, -0.682, 1.522)], r=0.010, samples=4, sides=6, mat_idx=0)
        gp = [(sgn * 0.676, -1.472, 0.992), (sgn * 0.676, -1.350, 0.992), (sgn * 0.664, -1.350, 1.155)]
        gp_b = [(p[0] - sgn * 0.022, p[1], p[2]) for p in gp]
        gvf, gvb = [bm_trim.verts.new(p) for p in gp], [bm_trim.verts.new(p) for p in gp_b]
        bm_trim.faces.new(tuple(gvf if sgn > 0 else reversed(gvf))).material_index = 0
        for kg in range(3):
            kng = (kg + 1) % 3
            qg = (gvf[kg], gvb[kg], gvb[kng], gvf[kng])
            bm_trim.faces.new(qg if sgn > 0 else tuple(reversed(qg))).material_index = 0
        # Recessed door pull handle + conformal CAUTION sticker
        add_box(bm_trim, (sgn * 0.722, -0.71, 0.855), (0.022, 0.115, 0.042), bevel=0.006, mat_idx=0)
        xp = sgn * 0.730
        pts_st = [(xp, -1.615, 0.49), (xp, -1.480, 0.49), (xp, -1.480, 0.61), (xp, -1.615, 0.61)] if sgn > 0 else [(xp, -1.480, 0.49), (xp, -1.615, 0.49), (xp, -1.615, 0.61), (xp, -1.480, 0.61)]
        add_uv_quad(bm_trim, pts_st, [(0.01, 0.01), (0.24, 0.01), (0.24, 0.24), (0.01, 0.24)], mat_idx=5)

    # Front nose emblem (centered square badge, NO horizontal black bar) & front license plate
    y_e = nose_y_center(0.642)
    add_box(bm_trim, (0.0, y_e - 0.005, 0.642), (0.072, 0.014, 0.066), bevel=0.005, mat_idx=0)
    add_box(bm_trim, (0.0, y_e - 0.011, 0.642), (0.050, 0.008, 0.044), bevel=0.003, mat_idx=6)
    add_box(bm_trim, (0.0, -1.894, 0.345), (0.268, 0.016, 0.138), bevel=0.004, mat_idx=1)
    add_uv_quad(bm_trim,
                [(-0.126, -1.904, 0.282), (0.126, -1.904, 0.282), (0.126, -1.904, 0.408), (-0.126, -1.904, 0.408)],
                [(0.01, 0.26), (0.24, 0.26), (0.24, 0.49), (0.01, 0.49)], mat_idx=5)

    # Multi-grid Curved Windshield Glass aligned with crisp ~0.65 creased windshield frame!
    ws_z = [0.985, 1.15, 1.35, 1.54, 1.622]
    ws_x = [-0.578, -0.30, 0.0, +0.30, +0.578]
    wsg = []
    for zz in ws_z:
        yc = nose_y_center(zz) + 0.032
        row = []
        for xx in ws_x:
            row.append(bm_trim.verts.new((xx, yc + nose_bow_x(xx, 0.585), zz)))
        wsg.append(row)
    for iz in range(len(ws_z) - 1):
        for ix in range(len(ws_x) - 1):
            f = bm_trim.faces.new((wsg[iz][ix], wsg[iz][ix + 1], wsg[iz + 1][ix + 1], wsg[iz + 1][ix]))
            f.material_index = 2; f.smooth = True
    # Curved black rubber windshield gasket seated cleanly inside crisp painted Subsurf jamb!
    add_tube(bm_trim, [v.co for v in wsg[0]], r=0.013, samples=10, sides=6, mat_idx=0)
    add_tube(bm_trim, [v.co for v in wsg[-1]], r=0.013, samples=10, sides=6, mat_idx=0)
    add_tube(bm_trim, [wsg[i][0].co for i in range(len(ws_z))], r=0.013, samples=10, sides=6, mat_idx=0)
    add_tube(bm_trim, [wsg[i][-1].co for i in range(len(ws_z))], r=0.013, samples=10, sides=6, mat_idx=0)

    # Rear cab window glass + Interior dashboard, RHD gauge cluster, 2 seats, steering column
    add_box(bm_trim, (0.0, -0.588, 1.34), (0.96, 0.028, 0.34), mat_idx=2)
    add_box(bm_trim, (0.0, -1.42, 0.85), (1.18, 0.36, 0.20), bevel=0.02, mat_idx=0)
    add_box(bm_trim, (-0.34, -1.44, 0.96), (0.30, 0.22, 0.08), bevel=0.015, mat_idx=0)
    for sx in (-0.34, +0.34):
        add_box(bm_trim, (sx, -0.84, 0.72), (0.38, 0.36, 0.14), bevel=0.02, mat_idx=0)
        add_box(bm_trim, (sx, -0.69, 1.02), (0.36, 0.12, 0.52), bevel=0.02, mat_idx=0)
    add_cyl(bm_trim, (-0.34, -1.36, 1.03), 0.135, 0.025, axis=(0, -0.68, 0.73), segs=18, mat_outer=0)

    make_obj("Cab_Trim_And_Glass", bm_trim,
             [mats["metal_dark"], mats["truck_paint"], mats["glass"], mats["hl_emit"], mats["amber_light"], mats["decal_flat"], mats["stainless"]],
             col, smooth=True)

    # 3. CARGO BOX BODY, BED SKIRTS, TAILGATE & HINGED AWNINGS
    bm_box = bmesh.new()
    # Material slots: 0=box_paint, 1=truck_paint, 2=metal_dark, 3=red_tail, 4=amber_light, 5=decal_flat, 6=tube_warm
    # Deck & lower bed skirts
    add_box(bm_box, (0.0, 0.60, 0.58), (1.46, 2.28, 0.08), mat_idx=1)
    # Left (+X) lower serving bed skirt spans Y=-0.14..+1.74 (leaving front-left alcove Y=-0.52..-0.14 open for LPG tanks!)
    add_box(bm_box, (0.72, 0.80, 0.76), (0.06, 1.88, 0.34), mat_idx=1)
    add_box(bm_box, (0.755, 0.80, 0.76), (0.015, 1.86, 0.05), mat_idx=1)
    # Right (-X) full ribbed bed skirt (Y=-0.54..+1.74)
    add_box(bm_box, (-0.72, 0.60, 0.76), (0.06, 2.28, 0.34), mat_idx=1)
    add_box(bm_box, (-0.755, 0.60, 0.82), (0.015, 2.26, 0.04), mat_idx=1)
    add_box(bm_box, (-0.755, 0.60, 0.69), (0.015, 2.26, 0.04), mat_idx=1)
    # Closed rear tailgate + pressed ribs + latches + rear bumper + taillights + rear plate
    add_box(bm_box, (0.0, 1.72, 0.76), (1.44, 0.06, 0.34), mat_idx=1)
    add_box(bm_box, (0.0, 1.755, 0.83), (1.42, 0.015, 0.04), mat_idx=1)
    add_box(bm_box, (0.0, 1.755, 0.68), (1.42, 0.015, 0.04), mat_idx=1)
    add_box(bm_box, (0.0, 1.73, 0.48), (1.42, 0.08, 0.14), mat_idx=2)
    for sgn in (1.0, -1.0):
        add_box(bm_box, (sgn * 0.54, 1.775, 0.49), (0.12, 0.02, 0.06), mat_idx=3)
        add_box(bm_box, (sgn * 0.64, 1.775, 0.49), (0.06, 0.02, 0.06), mat_idx=4)
        add_box(bm_box, (sgn * 0.67, 1.76, 0.84), (0.04, 0.02, 0.09), mat_idx=2)
    add_uv_quad(bm_box,
                [(0.12, 1.778, 0.39), (-0.12, 1.778, 0.39), (-0.12, 1.778, 0.51), (0.12, 1.778, 0.51)],
                [(0.01, 0.26), (0.24, 0.26), (0.24, 0.49), (0.01, 0.49)], mat_idx=5)

    # Upper Cargo Box (Front wall Y=-0.52, Roof Z=2.36, Closed Right Wall -X=-0.72, Front-Left LPG Alcove Recess)
    add_box(bm_box, (0.0, -0.52, 1.65), (1.46, 0.06, 1.44), mat_idx=0)
    add_box(bm_box, (0.0, 0.60, 2.36), (1.50, 2.32, 0.07), bevel=0.015, mat_idx=0)
    add_box(bm_box, (-0.72, 0.60, 1.64), (0.06, 2.28, 1.42), mat_idx=0)
    add_box(bm_box, (-0.755, 0.40, 1.06), (0.02, 0.11, 0.07), mat_idx=2)  # side latch VIEW 04
    # Front-Left LPG bay back wall & upper header
    add_box(bm_box, (0.30, -0.34, 1.40), (0.05, 0.38, 1.48), mat_idx=0)
    add_box(bm_box, (0.53, -0.34, 1.94), (0.42, 0.38, 0.84), mat_idx=0)
    # Corner framing posts & upper serving headers
    add_box(bm_box, (0.71, -0.51, 1.64), (0.07, 0.07, 1.44), mat_idx=0)
    add_box(bm_box, (0.71, -0.16, 1.64), (0.07, 0.07, 1.44), mat_idx=0)
    add_box(bm_box, (0.71, +1.71, 1.64), (0.08, 0.08, 1.44), mat_idx=0)
    add_box(bm_box, (-0.71, +1.71, 1.64), (0.08, 0.08, 1.44), mat_idx=0)
    add_box(bm_box, (0.71, 0.78, 2.28), (0.07, 1.88, 0.14), mat_idx=0)
    add_box(bm_box, (0.00, 1.71, 2.28), (1.42, 0.07, 0.14), mat_idx=0)

    # Hinged Side Awning (+X) & Rear Awning (+Y) tilted UPWARD (+7 deg) + Diagonal Struts + Flush Awning Tube Lights
    add_box(bm_box, (1.10, 0.78, 2.40), (0.78, 1.84, 0.045), rot_deg=(0.0, -7.0, 0.0), bevel=0.012, mat_idx=0)
    add_box(bm_box, (0.00, 2.08, 2.41), (1.42, 0.74, 0.045), rot_deg=(+7.0, 0.0, 0.0), bevel=0.012, mat_idx=0)
    for p0, p1 in [
        ((0.72, -0.14, 1.88), (1.28, -0.14, 2.39)),
        ((0.72, +1.70, 1.88), (1.28, +1.70, 2.39)),
        ((+0.67, 1.72, 1.88), (+0.67, 2.28, 2.41)),
        ((-0.67, 1.72, 1.88), (-0.67, 2.28, 2.41)),
    ]:
        add_tube(bm_box, [p0, p1], r=0.011, samples=4, sides=8, mat_idx=2)

    for y_lt in (0.35, 1.25):
        add_cyl(bm_box, (1.03, y_lt, 2.36), 0.016, 0.60, axis=(0, 1, 0), segs=12, mat_outer=6)
    # Recessed cleanly flush under raised rear awning (zero floating dot below awning edge!)
    add_cyl(bm_box, (0.00, 2.02, 2.385), 0.014, 0.64, axis=(1, 0, 0), segs=12, mat_outer=6)
    # Interior warm ceiling fixture under box roof
    add_box(bm_box, (0.00, 0.60, 2.30), (0.35, 1.60, 0.03), mat_idx=6)

    make_obj("Cargo_Box_And_Awnings", bm_box,
             [mats["box_paint"], mats["truck_paint"], mats["metal_dark"], mats["red_tail"], mats["amber_light"], mats["decal_flat"], mats["tube_warm"]],
             col, smooth=False, edge_split=40.0)


# ---------------------------------------------------------------------------
# PASS 2 SECTION 1: Roof AC Unit, Breaker Box, Flue, LPG Tanks, Ladder, Cables & Cab Details
# ---------------------------------------------------------------------------
def build_exterior_utility_and_cab_details(mats, col):
    bm_util = bmesh.new()
    # Material slots: 0=box_paint, 1=metal_dark, 2=steel_silver, 3=lpg_grey, 4=brass, 5=cable_blk, 6=decal_flat

    # 1. COMPACT ROOF AC CONDENSER UNIT (EXACT METRIC SHRINK: 0.65m wide x 0.45m tall x 0.40m deep, off-center!)
    #    Mounted off-center on the shortened cab roof (X = -0.22m -> -0.545 .. +0.105m, < half of 1.45m cab width!)
    AC_CX, AC_CY, AC_CZ = -0.22, -0.79, 1.985
    AC_W, AC_D, AC_H = 0.65, 0.40, 0.45
    add_box(bm_util, (AC_CX, AC_CY, AC_CZ), (AC_W, AC_D, AC_H), bevel=0.025, mat_idx=0)
    # Recessed circular fan shroud + 5 blades + 7 protective horizontal bars on front face (-Y = -0.992 m -> visible in Views 01 & 04!)
    fan_x, fan_y, fan_z = AC_CX - 0.11, AC_CY - 0.5 * AC_D - 0.002, AC_CZ + 0.01
    add_cyl(bm_util, (fan_x, fan_y, fan_z), 0.165, 0.024, r_inner=0.145, axis=(0, 1, 0), segs=28, mat_outer=1)
    add_cyl(bm_util, (fan_x, fan_y + 0.012, fan_z), 0.145, 0.016, axis=(0, 1, 0), segs=24, mat_outer=1)
    add_cyl(bm_util, (fan_x, fan_y + 0.004, fan_z), 0.036, 0.020, axis=(0, 1, 0), segs=14, mat_outer=2)
    for fb in range(5):
        ang = fb * (2.0 * math.pi / 5.0)
        dx, dz = 0.088 * math.cos(ang), 0.088 * math.sin(ang)
        add_box(bm_util, (fan_x + dx, fan_y + 0.004, fan_z + dz), (0.040, 0.010, 0.105), rot_deg=(0, math.degrees(ang) + 25.0, 0), mat_idx=2)
    for lb_i in range(7):
        z_bar = (fan_z - 0.120) + lb_i * 0.040
        half_len = math.sqrt(max(0.01, 0.160 ** 2 - (z_bar - fan_z) ** 2))
        add_box(bm_util, (fan_x, fan_y - 0.012, z_bar), (half_len * 1.90, 0.007, 0.008), mat_idx=1)
    # Recessed louver panel beside circular fan on front face (-Y)
    add_box(bm_util, (AC_CX + 0.18, fan_y - 0.001, AC_CZ), (0.17, 0.010, 0.30), mat_idx=1)
    for fv_i in range(5):
        add_box(bm_util, (AC_CX + 0.18, fan_y - 0.006, AC_CZ - 0.10 + fv_i * 0.050), (0.145, 0.010, 0.012), rot_deg=(-20, 0, 0), mat_idx=2)
    # Clean horizontal louvered side vents cleanly recessed inside +X and -X walls (strict 0.65m width!)
    for sx_s, r_ang in ((+1.0, +22.0), (-1.0, -22.0)):
        xs = AC_CX + sx_s * (0.5 * AC_W)
        add_box(bm_util, (xs, AC_CY, AC_CZ), (0.012, 0.28, 0.31), mat_idx=1)
        for v_i in range(5):
            add_box(bm_util, (xs + sx_s * 0.004, AC_CY, (AC_CZ - 0.10) + v_i * 0.050), (0.010, 0.25, 0.013), rot_deg=(0, r_ang, 0), mat_idx=0)
    # Flush mounting rails seated cleanly onto crowned cab roof (Z=1.76)
    for fy in (-0.91, -0.67):
        add_box(bm_util, (AC_CX, fy, 1.755), (AC_W - 0.06, 0.045, 0.035), mat_idx=1)

    # 2. UPPER FRONT-LEFT ELECTRICAL BREAKER BOX + ROOF KITCHEN EXHAUST FLUE PIPE
    add_box(bm_util, (0.75, -0.34, 1.78), (0.09, 0.28, 0.38), bevel=0.012, mat_idx=0)
    add_box(bm_util, (0.796, -0.34, 1.78), (0.01, 0.22, 0.30), mat_idx=1)  # hinged panel outline
    # Breaker caution sticker (UV 0..0.25 x 0..0.25)
    add_uv_quad(bm_util,
                [(0.802, -0.30, 1.70), (0.802, -0.40, 1.70), (0.802, -0.40, 1.80), (0.802, -0.30, 1.80)],
                [(0.01, 0.01), (0.24, 0.01), (0.24, 0.24), (0.01, 0.24)], mat_idx=6)

    # Kitchen Roof Exhaust Vent Pipe & Conical Rain Cap (Y=-0.26, X=+0.22, Z=2.36..2.78)
    add_cyl(bm_util, (0.22, -0.26, 2.57), 0.082, 0.42, segs=20, mat_outer=2)
    add_cyl(bm_util, (0.22, -0.26, 2.39), 0.115, 0.05, segs=20, mat_outer=1)  # roof flashing collar
    add_cyl(bm_util, (0.22, -0.26, 2.82), 0.135, 0.06, r_top=0.025, segs=20, mat_outer=2)  # conical rain cap

    # 3. TWIN UPRIGHT PROPANE TANKS (+X Front-Left Alcove: Y=-0.40 & -0.24, X=+0.50, Base Z=0.61 -> Top Z=1.35 m)
    for idx_t, ty in enumerate((-0.405, -0.245)):
        prof_t = [
            (0.088, 0.00), (0.088, 0.04), (0.112, 0.05), (0.112, 0.56),
            (0.100, 0.62), (0.072, 0.66), (0.042, 0.68), (0.042, 0.72),
        ]
        add_revolve_z(bm_util, (0.50, ty, 0.615), prof_t, segs=20, mat_idx=3)
        # Protective top valve shroud collar + brass regulator & gauge + flexible black gas hose into kitchen wall!
        add_cyl(bm_util, (0.50, ty, 1.325), 0.068, 0.08, r_inner=0.058, segs=16, mat_outer=3)
        add_cyl(bm_util, (0.50, ty, 1.335), 0.018, 0.06, segs=10, mat_outer=4)
        add_tube(bm_util, [(0.50, ty, 1.345), (0.42, ty, 1.39), (0.31, ty, 1.31)], r=0.010, samples=12, sides=6, mat_idx=5)
    # Retention bracket bar across both tanks
    add_box(bm_util, (0.51, -0.325, 1.04), (0.24, 0.36, 0.045), mat_idx=1)

    # 4. RIGHT-SIDE VERTICAL ACCESS LADDER (-X = -0.78 m, bolted cleanly at Y=-0.46 & -0.26, Z=0.60..2.38 m -> VIEW 04!)
    for ly in (-0.46, -0.26):
        add_cyl(bm_util, (-0.77, ly, 1.49), 0.014, 1.78, segs=10, mat_outer=1)
        # Standoff mounting brackets anchoring ladder into cargo wall + curved top grab loop over roof edge
        for bz in (0.72, 1.45, 2.22):
            add_box(bm_util, (-0.745, ly, bz), (0.055, 0.025, 0.025), mat_idx=1)
        add_tube(bm_util, [(-0.77, ly, 2.36), (-0.77, ly, 2.45), (-0.70, ly, 2.46), (-0.64, ly, 2.38)], r=0.013, samples=10, sides=8, mat_idx=1)
    for r_i in range(6):
        add_cyl(bm_util, (-0.77, -0.36, 0.78 + r_i * 0.28), 0.011, 0.20, axis=(0, 1, 0), segs=10, mat_outer=1)

    # 5. DRAPED BLACK POWER CABLES RE-ATTACHED CLEANLY TO SUBSURF CAB & COMPACT 0.65m ROOF AC UNIT
    # Right side (-X): 4 parallel conduits beside untouched ladder draping smoothly across curved right cab door!
    for k in range(4):
        ky = -0.08 - k * 0.045
        pts_r = [
            (-0.75, ky, 2.28),
            (-0.75, ky, 1.45),
            (-0.75, -0.45 - k * 0.02, 0.80),
            (-0.75, -0.95 - k * 0.03, 0.56 + k * 0.04),
            (-0.735, -1.45, 0.82 + k * 0.025),
        ]
        add_tube(bm_util, pts_r, r=0.011, samples=22, sides=6, mat_idx=5)
    # Branch cable from compact roof AC (-X = -0.545) into untouched right-side conduit
    add_tube(bm_util, [(-0.54, -0.79, 1.82), (-0.70, -0.60, 1.84), (-0.75, -0.20, 2.25)], r=0.012, samples=14, sides=6, mat_idx=5)

    # Left side (+X): thick cables looping cleanly from untouched breaker box across curved left cab door & roof into compact AC (+0.105)!
    for pts_l in [
        [(0.74, -0.36, 1.59), (0.75, -0.65, 1.02), (0.74, -1.00, 0.66), (0.73, -1.40, 0.82)],
        [(0.74, -0.30, 1.59), (0.75, -0.58, 0.90), (0.74, -0.98, 0.58), (0.73, -1.42, 0.76)],
        [(0.74, -0.34, 1.96), (0.68, -0.56, 1.81), (0.40, -0.76, 1.79), (0.105, -0.79, 1.83)],
    ]:
        add_tube(bm_util, pts_l, r=0.011, samples=20, sides=6, mat_idx=5)

    # 6. CAB DETAILS: DUAL WINDSHIELD WIPERS + COMPACT UTILITY SIDE MIRRORS AT LOWER DOOR FRONT CORNERS
    for wx_p in (-0.36, +0.26):
        add_cyl(bm_util, (wx_p, -1.708, 0.955), 0.012, 0.018, axis=(0, -0.62, 0.78), segs=10, mat_outer=1)
        add_tube(bm_util, [(wx_p, -1.705, 0.958), (wx_p - 0.14, -1.640, 1.045)], r=0.007, samples=6, sides=6, mat_idx=1)
        add_box(bm_util, (wx_p - 0.14, -1.640, 1.045), (0.34, 0.014, 0.016), rot_deg=(0, -14, 24), mat_idx=1)
    for sgn in (1.0, -1.0):
        # Compact rectangular black utility side mirrors mounted cleanly at lower door corner gussets!
        add_tube(bm_util, [(sgn * 0.71, -1.50, 0.96), (sgn * 0.84, -1.55, 1.05), (sgn * 0.87, -1.56, 1.11)],
                 r=0.008, samples=8, sides=6, mat_idx=1)
        add_box(bm_util, (sgn * 0.87, -1.56, 1.17), (0.042, 0.095, 0.165), rot_deg=(0, 0, sgn * -14.0), bevel=0.008, mat_idx=1)
        add_box(bm_util, (sgn * 0.875, -1.513, 1.17), (0.010, 0.012, 0.14), rot_deg=(0, 0, sgn * -14.0), mat_idx=2)

    make_obj("Exterior_Utility_And_CabDetails", bm_util,
             [mats["box_paint"], mats["metal_dark"], mats["steel_silver"], mats["lpg_grey"], mats["brass"], mats["cable_blk"], mats["decal_flat"]],
             col, smooth=True)


# ---------------------------------------------------------------------------
# PASS 2 SECTION 2: Serving Counter, Noren Curtains & Paper Lanterns (Chochin)
# ---------------------------------------------------------------------------
def build_serving_counter_noren_and_lanterns(mats, col):
    bm_srv = bmesh.new()
    # Material slots: 0=wood_warm, 1=metal_dark, 2=noren_cloth, 3=lantern_glow, 4=cable_blk

    # 1. WOODEN SERVING COUNTER + EXTENDED OUTER DINING LEDGE + BRACKETS (+X Opening) + REAR PASS SHELF
    add_box(bm_srv, (0.50, 0.79, 0.92), (0.42, 1.84, 0.05), bevel=0.008, mat_idx=0)   # inside serving counter
    add_box(bm_srv, (0.88, 0.79, 0.86), (0.34, 1.82, 0.038), bevel=0.008, mat_idx=0)  # extended outer wooden dining ledge
    # Rear counter shelf across rear pass-through opening (visible in VIEW 02)
    add_box(bm_srv, (0.00, 1.56, 0.92), (1.36, 0.36, 0.045), bevel=0.008, mat_idx=0)
    # Angled dark steel support brackets under outer serving ledge
    for by in (0.06, 0.79, 1.52):
        add_box(bm_srv, (0.83, by, 0.77), (0.24, 0.03, 0.09), rot_deg=(0, 22, 0), mat_idx=1)

    # 2. 4-PANEL WAVY NOREN CURTAIN (+X UPPER OPENING) + REAR VALANCE & CORD LOOPS (+Y REAR OPENING)
    add_cyl(bm_srv, (0.71, 0.79, 2.20), 0.011, 1.84, axis=(0, 1, 0), segs=10, mat_outer=1)
    for n_i in range(4):
        ny_ctr = 0.04 + n_i * 0.435 + 0.195
        nu, nv = 12, 10
        thick = 0.007
        g_front, g_back = [], []
        for iz in range(nv):
            fz = iz / (nv - 1)  # 0=top at rod, 1=bottom hem
            zz = 2.20 - fz * 0.42
            row_f, row_b = [], []
            for iy in range(nu):
                fy = iy / (nu - 1)
                yy = ny_ctr - 0.195 + fy * 0.39
                # Soft organic cloth folds deepening gracefully toward the free lower edge
                fold = (
                    0.022 * math.sin(fy * math.pi * 3.0 + n_i * 1.1) * (fz ** 0.85)
                    + 0.010 * math.cos(fy * math.pi * 5.0 + n_i) * (fz ** 1.1)
                )
                row_f.append(bm_srv.verts.new((0.715 + fold, yy, zz)))
                row_b.append(bm_srv.verts.new((0.715 + fold - thick, yy, zz)))
            g_front.append(row_f)
            g_back.append(row_b)
        for iz in range(nv - 1):
            for iy in range(nu - 1):
                ff = bm_srv.faces.new((g_front[iz][iy], g_front[iz + 1][iy], g_front[iz + 1][iy + 1], g_front[iz][iy + 1]))
                ff.material_index = 2; ff.smooth = True
                fb = bm_srv.faces.new((g_back[iz][iy + 1], g_back[iz + 1][iy + 1], g_back[iz + 1][iy], g_back[iz][iy]))
                fb.material_index = 2; fb.smooth = True
        for iy in range(nu - 1):
            bm_srv.faces.new((g_front[-1][iy], g_back[-1][iy], g_back[-1][iy + 1], g_front[-1][iy + 1])).material_index = 2

    # Rear cloth valance panels (left/mid of rear opening) + 3 draped black tie-back loops (right of rear opening -> VIEW 02!)
    add_cyl(bm_srv, (0.00, 1.71, 2.20), 0.011, 1.38, axis=(1, 0, 0), segs=10, mat_outer=1)
    for r_i, rx_ctr in enumerate((-0.46, -0.14)):
        r_f, r_b = [], []
        for iz in range(7):
            fz = iz / 6.0
            zz = 2.20 - fz * 0.34
            rf_row, rb_row = [], []
            for ix in range(8):
                fx = ix / 7.0
                xx = rx_ctr - 0.14 + fx * 0.28
                fold = 0.018 * math.sin(fx * math.pi * 2.5 + r_i) * fz
                rf_row.append(bm_srv.verts.new((xx, 1.715 + fold, zz)))
                rb_row.append(bm_srv.verts.new((xx, 1.708 + fold, zz)))
            r_f.append(rf_row); r_b.append(rb_row)
        for iz in range(6):
            for ix in range(7):
                bm_srv.faces.new((r_f[iz][ix], r_f[iz + 1][ix], r_f[iz + 1][ix + 1], r_f[iz][ix + 1])).material_index = 2
                bm_srv.faces.new((r_b[iz][ix + 1], r_b[iz + 1][ix + 1], r_b[iz + 1][ix], r_b[iz][ix])).material_index = 2
    for l_i, lx in enumerate((0.26, 0.40, 0.54)):
        add_tube(bm_srv, [(lx - 0.05, 1.70, 2.20), (lx - 0.03, 1.66, 1.88), (lx + 0.03, 1.66, 1.82), (lx + 0.06, 1.70, 2.20)],
                 r=0.008, samples=12, sides=6, mat_idx=4)

    # 3. GLOWING JAPANESE CHOCHIN PAPER LANTERNS WITH 'ラーメン' CALLIGRAPHY + TOP/BOTTOM DARK CAPS
    uv_layer = bm_srv.loops.layers.uv.verify()
    lantern_specs = [
        # (name, (x, y, z_center), radius, height, is_red, z_awning_top, yaw_facing_deg)
        ("frontRed", (+1.06, +0.04, 2.02), 0.112, 0.30, True,  2.39, 50.0),
        ("rearRed",  (+1.30, +1.56, 2.02), 0.112, 0.30, True,  2.40, 102.0),
        ("rearWht1", (+0.52, +2.22, 2.02), 0.108, 0.29, False, 2.42, 145.0),
        ("rearWht2", (-0.18, +2.06, 2.04), 0.098, 0.26, False, 2.40, 165.0),
    ]
    for lname, (lx, ly, lz), lrad, lht, is_red, z_hook, yaw_deg in lantern_specs:
        n_seg = 24
        n_rings = 9
        rings_l = []
        ang0 = math.radians(yaw_deg) - math.pi
        for ir in range(n_rings):
            fr = ir / (n_rings - 1)
            zz = lz - 0.5 * lht + fr * lht
            # Oval chochin curvature + subtle scalloped bamboo rib ripples!
            rib = 0.004 * abs(math.sin(fr * math.pi * 8.0))
            rr = lrad * (0.62 + 0.38 * math.sin(fr * math.pi)) + rib
            row = []
            for j in range(n_seg + 1):
                ang = ang0 + 2.0 * math.pi * (j / n_seg)
                row.append(bm_srv.verts.new((lx + rr * math.cos(ang), ly + rr * math.sin(ang), zz)))
            rings_l.append(row)
        u_base = 0.02 if is_red else 0.52
        u_span = 0.46
        for ir in range(n_rings - 1):
            v0 = 0.53 + (ir / (n_rings - 1)) * 0.44
            v1 = 0.53 + ((ir + 1) / (n_rings - 1)) * 0.44
            for j in range(n_seg):
                u0 = u_base + (1.0 - (j / n_seg)) * u_span
                u1 = u_base + (1.0 - ((j + 1) / n_seg)) * u_span
                f = bm_srv.faces.new((rings_l[ir][j], rings_l[ir][j + 1], rings_l[ir + 1][j + 1], rings_l[ir + 1][j]))
                f.material_index = 3
                f.smooth = True
                uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                for lp, uv in zip(f.loops, uvs):
                    lp[uv_layer].uv = uv
        # Dark top & bottom wooden lacquer rings + cord reaching straight up to awning!
        add_cyl(bm_srv, (lx, ly, lz + 0.5 * lht + 0.014), lrad * 0.64, 0.028, segs=18, mat_outer=1)
        add_cyl(bm_srv, (lx, ly, lz - 0.5 * lht - 0.014), lrad * 0.64, 0.028, segs=18, mat_outer=1)
        cord_h = max(0.08, z_hook - (lz + 0.5 * lht + 0.02))
        add_cyl(bm_srv, (lx, ly, lz + 0.5 * lht + 0.02 + 0.5 * cord_h), 0.005, cord_h, segs=6, mat_outer=4)

    make_obj("Serving_Counters_Noren_Lanterns", bm_srv,
             [mats["wood_warm"], mats["metal_dark"], mats["noren_cloth"], mats["lantern_glow"], mats["cable_blk"]],
             col, smooth=True)


# ---------------------------------------------------------------------------
# PASS 2 SECTION 3: Ramen Kitchen Interior & 4 Street Stools
# ---------------------------------------------------------------------------
def build_kitchen_interior_and_stools(mats, col):
    bm_kit = bmesh.new()
    # Material slots: 0=stainless, 1=metal_dark, 2=wood_warm, 3=ceramic_wht, 4=broth_gold, 5=bottle_yel, 6=bottle_red

    # 1. INTERIOR PREP COUNTER (-X WALL), 2-BURNER STOVE + 2 LARGE STOCK POTS + WALL SHELVES
    add_box(bm_kit, (-0.42, 0.60, 0.90), (0.54, 2.18, 0.05), bevel=0.006, mat_idx=0)   # stainless prep counter
    add_box(bm_kit, (-0.42, 0.60, 0.73), (0.50, 2.14, 0.28), mat_idx=1)                # lower base cabinets
    add_box(bm_kit, (-0.54, 0.62, 1.48), (0.28, 1.90, 0.03), mat_idx=0)                # upper shelf 1
    add_box(bm_kit, (-0.54, 0.62, 1.84), (0.28, 1.90, 0.03), mat_idx=0)                # upper shelf 2

    # Two-burner stove frame & 2 large cylindrical stainless ramen stock pots (visible in VIEW 02 & VIEW 03!)
    add_box(bm_kit, (-0.34, 0.80, 0.945), (0.42, 1.05, 0.04), mat_idx=1)
    for py in (0.46, 1.12):
        add_box(bm_kit, (-0.34, py, 0.975), (0.34, 0.34, 0.025), mat_idx=1)  # stove grate
        # Stock pot w/ rolled lip, dark soup contents + side handles
        add_revolve_z(bm_kit, (-0.34, py, 0.990),
                      [(0.140, 0.00), (0.145, 0.02), (0.145, 0.22), (0.154, 0.235), (0.154, 0.245), (0.140, 0.245), (0.138, 0.16)],
                      segs=24, mat_idx=0)
        for s_y in (-1.0, 1.0):
            add_box(bm_kit, (-0.34, py + s_y * 0.16, 1.18), (0.08, 0.03, 0.014), mat_idx=0)

    # Stacked Ceramic Ramen Bowls & Plates on Interior Shelves + Serving Counter!
    bowl_prof = [(0.042, 0.00), (0.044, 0.012), (0.072, 0.035), (0.086, 0.068), (0.088, 0.072), (0.082, 0.072), (0.042, 0.018)]
    for (sx, sy, sz, count) in [
        (0.50, 0.02, 0.945, 5), (0.50, 0.58, 0.945, 4),
        (-0.52, 0.35, 1.495, 5), (-0.52, 0.95, 1.495, 4), (-0.52, 1.35, 1.495, 5),
        (-0.52, 0.50, 1.855, 4), (-0.52, 1.10, 1.855, 4),
    ]:
        for k in range(count):
            add_revolve_z(bm_kit, (sx, sy, sz + k * 0.028), bowl_prof, segs=16, mat_idx=3)

    # 2. RAMEN BOWLS WITH GOLDEN BROTH ON OUTER SERVING LEDGE & COUNTERS
    for bx, by, bz in [
        (0.88, 0.36, 0.880), (0.88, 1.16, 0.880),
        (0.50, 0.24, 0.945), (0.50, 1.24, 0.945), (0.28, 1.56, 0.945),
    ]:
        add_revolve_z(bm_kit, (bx, by, bz), bowl_prof, segs=18, mat_idx=3)
        add_cyl(bm_kit, (bx, by, bz + 0.046), 0.072, 0.008, segs=16, mat_outer=4)

    # 3. CHOPSTICK HOLDERS (WOODEN CUPS + CHOPSTICK BUNDLES) & CONDIMENT SQUEEZE BOTTLES
    for cx, cy, cz in [(0.88, 0.04, 0.880), (0.88, 1.48, 0.880)]:
        add_cyl(bm_kit, (cx, cy, cz + 0.055), 0.036, 0.11, r_inner=0.030, segs=14, mat_outer=2)
        for st_i in range(6):
            ang = st_i * math.pi / 3.0
            add_cyl(bm_kit, (cx + 0.012 * math.cos(ang), cy + 0.012 * math.sin(ang), cz + 0.105),
                    0.004, 0.17, axis=(0.06 * math.cos(ang), 0.06 * math.sin(ang), 1.0), segs=6, mat_outer=2)

    bottle_prof = [(0.024, 0.0), (0.025, 0.10), (0.022, 0.115), (0.008, 0.138), (0.003, 0.158)]
    for bx, by, bz, m_id in [
        (0.88, 0.72, 0.880, 5), (0.88, 0.79, 0.880, 6),
        (0.50, 1.44, 0.945, 5), (0.50, 1.52, 0.945, 6),
        (-0.32, 1.58, 0.945, 5), (-0.42, 1.58, 0.945, 6),
    ]:
        add_revolve_z(bm_kit, (bx, by, bz), bottle_prof, segs=12, mat_idx=m_id)

    make_obj("Kitchen_Interior_And_Props", bm_kit,
             [mats["stainless"], mats["metal_dark"], mats["wood_warm"], mats["ceramic_wht"], mats["broth_gold"], mats["bottle_yel"], mats["bottle_red"]],
             col, smooth=True)

    # 4. 4 STACKABLE PLASTIC STREET STOOLS ON Z=0.000 ALONG LEFT SERVING COUNTER (+X)
    bm_st = bmesh.new()
    # Material slots: 0=stool_blue, 1=stool_tan, 2=stool_olive, 3=stool_grey
    stool_specs = [
        ((+1.16, 0.22, 0.000),  14.0, 0),
        ((+1.22, 0.76, 0.000),  -8.0, 1),
        ((+1.18, 1.32, 0.000),   7.0, 2),
        ((+1.44, 1.76, 0.000), -18.0, 3),
    ]
    for (sx, sy, sz), srot, mat_i in stool_specs:
        rot_r = math.radians(srot)
        ca, sa = math.cos(rot_r), math.sin(rot_r)

        def to_world(pt):
            return (sx + pt[0] * ca - pt[1] * sa, sy + pt[0] * sa + pt[1] * ca, sz + pt[2])

        # Hollow square seat ring (clean center rectangular finger slot! zero overlap)
        seat_strips = [
            ((0.0, -0.105, 0.42), (0.28, 0.075, 0.036)),
            ((0.0, +0.105, 0.42), (0.28, 0.075, 0.036)),
            ((-0.105, 0.0, 0.42), (0.075, 0.14, 0.036)),
            ((+0.105, 0.0, 0.42), (0.075, 0.14, 0.036)),
        ]
        for lc, ls in seat_strips:
            add_box(bm_st, to_world(lc), ls, rot_deg=(0, 0, srot), bevel=0.006, mat_idx=mat_i)
        # 4 Flared tapered plastic legs planted solidly on Z=0.000!
        for lx in (-0.11, +0.11):
            for ly in (-0.11, +0.11):
                p_top = Vector(to_world((lx, ly, 0.42)))
                p_bot = Vector(to_world((lx * 1.24, ly * 1.24, 0.00)))
                d = p_bot - p_top
                mid = 0.5 * (p_top + p_bot)
                # Slightly inward-angled leg matching flared plastic stool geometry
                add_box(bm_st, mid, (0.048, 0.048, 0.426),
                        rot_deg=(-math.degrees(math.atan2(ly * 0.24, 0.42)) * 0.0, 0.0, srot), mat_idx=mat_i)
                # Overwrite exact flare tilt directly via lofted tapered quad leg sitting flat on Z=0.000!
        # Replace simple vertical rotated box legs with clean true-lofted flared legs touching Z=0.000 flush
    bm_st.clear()
    for (sx, sy, sz), srot, mat_i in stool_specs:
        rot_r = math.radians(srot)
        ca, sa = math.cos(rot_r), math.sin(rot_r)

        def tw(x, y, z):
            return (sx + x * ca - y * sa, sy + x * sa + y * ca, sz + z)

        # Rounded-perimeter seat w/ center finger-hole (4 beveled quads around center slot!)
        for cx, cy, sw, sd in [(0, -0.10, 0.28, 0.085), (0, +0.10, 0.28, 0.085), (-0.10, 0, 0.085, 0.12), (+0.10, 0, 0.085, 0.12)]:
            add_box(bm_st, tw(cx, cy, 0.422), (sw, sd, 0.036), rot_deg=(0, 0, srot), bevel=0.008, mat_idx=mat_i)

        # 4 Flared tapered L-molded corner legs flush from Z=0.41 down to exact Z=0.000!
        for slx in (-1.0, 1.0):
            for sly in (-1.0, 1.0):
                t_c = (slx * 0.108, sly * 0.108, 0.410)
                b_c = (slx * 0.142, sly * 0.142, 0.000)
                hw_t, hw_b = 0.028, 0.021
                ring_t = [bm_st.verts.new(tw(t_c[0] + dx * hw_t, t_c[1] + dy * hw_t, t_c[2])) for dx, dy in ((-1,-1),(1,-1),(1,1),(-1,1))]
                ring_b = [bm_st.verts.new(tw(b_c[0] + dx * hw_b, b_c[1] + dy * hw_b, b_c[2])) for dx, dy in ((-1,-1),(1,-1),(1,1),(-1,1))]
                for k in range(4):
                    kn = (k + 1) % 4
                    f = bm_st.faces.new((ring_b[k], ring_b[kn], ring_t[kn], ring_t[k]))
                    f.material_index = mat_i; f.smooth = True
                bm_st.faces.new(tuple(reversed(ring_b))).material_index = mat_i

    make_obj("Street_Plastic_Stools", bm_st,
             [mats["stool_blue"], mats["stool_tan"], mats["stool_olive"], mats["stool_grey"]], col, smooth=True)


# ---------------------------------------------------------------------------
# Environment Ground & 4-View Inspection Sheet (Views 01..04 Matching Reference!)
# ---------------------------------------------------------------------------
def build_ground_and_render(scene, col):
    # Subtle dark wet asphalt street plane at Z=0.000 so wheels & stools ground with contact shadows!
    bm_g = bmesh.new()
    g_verts = [bm_g.verts.new(p) for p in ((-14, -14, 0.0), (14, -14, 0.0), (14, 14, 0.0), (-14, 14, 0.0))]
    bm_g.faces.new(g_verts)
    m_asph = bpy.data.materials.new("Wet_Asphalt_Ground")
    b = m_asph.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.045, 0.048, 0.056, 1.0)
    b.inputs["Roughness"].default_value = 0.34
    b.inputs["Metallic"].default_value = 0.05
    make_obj("Asphalt_Ground_Plane", bm_g, [m_asph], col, smooth=False)

    # Twilight blue-grey urban environment sky + balanced key/rim lights + warm ramen interior & lantern glow!
    world = bpy.data.worlds.new("NightStreetWorld")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.14, 0.17, 0.24, 1.0)
    bg.inputs["Strength"].default_value = 0.65

    def add_light(name, ltype, loc, energy, color=(1, 1, 1), rot_deg=(0, 0, 0), size=1.0, radius=0.15):
        ld = bpy.data.lights.new(name, ltype)
        ld.energy = energy
        ld.color = color
        if ltype == "AREA":
            ld.size = size
        elif ltype == "POINT":
            ld.shadow_soft_size = radius
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)

    # Soft studio/evening street fill from Front-Left & Front-Right so ALL exterior details are crisp & legible!
    add_light("Key_FrontLeft",   "AREA", (4.5, -4.2, 3.8),  280.0, (0.85, 0.90, 1.00), rot_deg=(58, 0, 42),   size=4.5)
    add_light("Fill_FrontRight", "AREA", (-4.8, -3.8, 3.4), 240.0, (0.84, 0.90, 1.00), rot_deg=(60, 0, -52),  size=4.2)
    add_light("Rim_RearRight",   "AREA", (-3.5, 4.8, 3.2),  190.0, (0.82, 0.88, 1.00), rot_deg=(-58, 0, -142), size=4.0)
    # Warm inviting interior kitchen & awning tungsten lights (aimed inward onto counters so zero glare leaks under rear bumper!)
    add_light("Kitchen_Warm_Mid",  "POINT", (0.10, 0.72, 1.88),  34.0, (1.00, 0.72, 0.38), radius=0.35)
    add_light("Serving_Warm_Out",  "POINT", (1.28, 0.78, 2.04),  22.0, (1.00, 0.68, 0.34), radius=0.32)
    add_light("Rear_Warm_Area",    "AREA",  (0.05, 1.98, 2.34),  26.0, (1.00, 0.72, 0.38), rot_deg=(-28, 0, 0), size=0.80)
    add_light("Red_Lantern_GlowF", "POINT", (1.10, +0.04, 1.98), 14.0, (1.00, 0.25, 0.08), radius=0.14)
    add_light("Red_Lantern_GlowR", "POINT", (1.34, +1.56, 1.98), 14.0, (1.00, 0.25, 0.08), radius=0.14)

    scene.render.engine = "BLENDER_EEVEE"
    scene.view_settings.view_transform = "AgX" if "AgX" in [e.identifier for e in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Standard"
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 640
    scene.render.image_settings.file_format = "PNG"

    cam_d = bpy.data.cameras.new("Cam")
    cam_o = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    def aim_camera(loc, target):
        d = Vector(target) - Vector(loc)
        cam_o.location = loc
        cam_o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    # Exact 4 Views Matching Attached Reference Layout (clean margins around roof chimney, bumper & all 4 stools!)
    # VIEW 01: Front 3/4 (+X, -Y) | VIEW 02: Rear 3/4 (+X, +Y) | VIEW 03: Left Side Profile (+X) | VIEW 04: Opposite Front 3/4 (-X, -Y)
    views = [
        ("ramen_v1_front34.png",  "PERSP", 42.0, (4.65, -4.60, 1.66), (0.14, 0.12, 1.28)),
        ("ramen_v2_rear34.png",   "PERSP", 39.0, (4.55, +5.45, 1.78), (0.15, 0.42, 1.22)),
        ("ramen_v3_side.png",     "ORTHO", 5.45, (6.80,  0.16, 1.36), (0.00, 0.16, 1.36)),
        ("ramen_v4_opp34.png",    "PERSP", 42.0, (-5.30, -3.15, 1.66), (-0.06, 0.14, 1.24)),
    ]

    paths = {}
    for fname, ctype, val, loc, tgt in views:
        cam_d.type = ctype
        if ctype == "ORTHO":
            cam_d.ortho_scale = val
        else:
            cam_d.lens = val
        aim_camera(loc, tgt)
        fp = os.path.join(SCRATCH_DIR, fname)
        scene.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        paths[fname] = fp

    import numpy as np
    def load_arr(p):
        im = bpy.data.images.load(p)
        w, h = im.size
        a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
        bpy.data.images.remove(im)
        return a

    v1 = load_arr(paths["ramen_v1_front34.png"])
    v2 = load_arr(paths["ramen_v2_rear34.png"])
    v3 = load_arr(paths["ramen_v3_side.png"])
    v4 = load_arr(paths["ramen_v4_opp34.png"])
    h, w, _ = v1.shape
    sheet = np.zeros((h * 2 + 4, w * 2 + 4, 4), dtype=np.float32)
    sheet[:, :, :] = np.array([0.08, 0.09, 0.11, 1.0], dtype=np.float32)
    sheet[h + 4 : h * 2 + 4, 0:w] = v1
    sheet[h + 4 : h * 2 + 4, w + 4 : w * 2 + 4] = v2
    sheet[0:h, 0:w] = v3
    sheet[0:h, w + 4 : w * 2 + 4] = v4

    out_4v = os.path.join(OUT_DIR, "kei_ramen_truck_4view.png")
    img = bpy.data.images.new("Ramen_4view", width=w * 2 + 4, height=h * 2 + 4, alpha=True)
    img.pixels[:] = sheet.ravel()
    img.filepath_raw = out_4v
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print("SAVED_4VIEW:", out_4v)


def audit_scene(col):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    min_x = min_y = min_z = 1e9
    max_x = max_y = max_z = -1e9
    tq = tt = tng = 0
    for obj in col.objects:
        if obj.type != "MESH" or "Ground" in obj.name:
            continue
        eo = obj.evaluated_get(depsgraph)
        me = eo.to_mesh()
        q = sum(1 for p in me.polygons if len(p.vertices) == 4)
        t = sum(1 for p in me.polygons if len(p.vertices) == 3)
        ng = sum(1 for p in me.polygons if len(p.vertices) > 4)
        tq += q; tt += t; tng += ng
        for v in me.vertices:
            co = eo.matrix_world @ v.co
            min_x = min(min_x, co.x); max_x = max(max_x, co.x)
            min_y = min(min_y, co.y); max_y = max(max_y, co.y)
            min_z = min(min_z, co.z); max_z = max(max_z, co.z)
        print(f"PART {obj.name:36s}: quads={q:5d} tris={t:4d} ngons={ng:3d}")
        eo.to_mesh_clear()
    print(f"TOTAL_TRUCK: quads={tq} tris={tt} ngons={tng}")
    print(f"BBOX X={max_x-min_x:.3f}m [{min_x:.3f},{max_x:.3f}] | Y={max_y-min_y:.3f}m [{min_y:.3f},{max_y:.3f}] | Z={max_z-min_z:.3f}m [{min_z:.3f},{max_z:.3f}]")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    col = bpy.data.collections.new("Kei_Truck_Ramen_Stand_Pass2")
    scene.collection.children.link(col)

    mats = create_materials()
    build_pass1_kei_truck_and_box(mats, col)
    build_exterior_utility_and_cab_details(mats, col)
    build_serving_counter_noren_and_lanterns(mats, col)
    build_kitchen_interior_and_stools(mats, col)

    audit_scene(col)
    build_ground_and_render(scene, col)

    blend_path = os.path.join(OUT_DIR, "kei_ramen_truck.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print("SAVED_BLEND:", blend_path)

    glb_path = os.path.join(OUT_DIR, "kei_ramen_truck.glb")
    bpy.ops.export_scene.gltf(filepath=glb_path, export_format="GLB", export_apply=True)
    print("SAVED_GLB:", glb_path)


if __name__ == "__main__":
    main()
