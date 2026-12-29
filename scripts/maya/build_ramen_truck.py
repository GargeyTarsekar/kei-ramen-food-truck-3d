"""Build a low/mid-poly Japanese Kei Ramen Food Truck in Maya 2024 with Maya-baked textures.

Coordinate system (1 Maya unit = 1 meter, Y-up):
    - Ground asphalt plane at Y = 0.0
    - Truck forward direction along +Z (nose at Z ~ +1.78, rear at Z ~ -1.76)
    - Serving / customer side along +X (open serving window, LPG bay, stools)
    - Opposite closed wall along -X (ladder, conduits, interior prep counter)

Usage in Maya 2024:
    import sys
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
    import build_ramen_truck
    build_ramen_truck.build_and_bake()
"""

from __future__ import annotations

import math
import os
from typing import Sequence

import maya.api.OpenMaya as om
import maya.cmds as cmds


TEXTURE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "textures")


def _create_mesh(
    name: str,
    vertices: Sequence[tuple[float, float, float]],
    faces: Sequence[Sequence[int]],
    parent: str | None = None,
    smooth_angle: float = 35.0,
) -> str:
    """Create a low-poly polygon mesh via OpenMaya MFnMesh (converting UI linear units -> internal cm)."""
    ui_to_cm = om.MDistance(1.0, om.MDistance.uiUnit()).asCentimeters()
    pts = om.MPointArray([om.MPoint(v[0] * ui_to_cm, v[1] * ui_to_cm, v[2] * ui_to_cm) for v in vertices])
    counts = om.MIntArray([len(f) for f in faces])
    connects = om.MIntArray([idx for f in faces for idx in f])

    fn_mesh = om.MFnMesh()
    created = fn_mesh.create(pts, counts, connects)
    trans_obj = created if created.hasFn(om.MFn.kTransform) else om.MFnDagNode(created).parent(0)
    fn_trans = om.MFnDagNode(trans_obj)
    trans_name = fn_trans.setName(name)
    full_trans = fn_trans.fullPathName()
    shape_name = cmds.listRelatives(full_trans, shapes=True, fullPath=True)[0]
    cmds.rename(shape_name, f"{trans_name}Shape")
    if parent:
        trans_name = cmds.parent(full_trans, parent)[0]
    cmds.polyNormal(trans_name, normalMode=2, userNormalMode=0, ch=False)
    cmds.polySoftEdge(trans_name, angle=smooth_angle, constructionHistory=False)
    return trans_name


def _box(
    name: str,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    subdivs: tuple[int, int, int] = (1, 1, 1),
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    bevel: float = 0.0,
    parent: str | None = None,
) -> str:
    """Create a positioned polygon box with optional subtle edge bevel."""
    m = cmds.polyCube(
        name=name,
        width=size[0],
        height=size[1],
        depth=size[2],
        subdivisionsX=subdivs[0],
        subdivisionsY=subdivs[1],
        subdivisionsZ=subdivs[2],
        constructionHistory=False,
    )[0]
    if bevel > 0.0:
        cmds.polyBevel3(m, fraction=bevel, offsetAsFraction=True, segments=1, constructionHistory=False)
    cmds.setAttr(f"{m}.rotate", rot[0], rot[1], rot[2])
    cmds.setAttr(f"{m}.translate", center[0], center[1], center[2])
    if parent:
        m = cmds.parent(m, parent)[0]
    return m


def _cyl(
    name: str,
    center: tuple[float, float, float],
    radius: float,
    height: float,
    axis: tuple[float, float, float] = (0.0, 1.0, 0.0),
    sx: int = 16,
    sy: int = 1,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    parent: str | None = None,
) -> str:
    """Create a low-poly cylinder."""
    m = cmds.polyCylinder(
        name=name,
        radius=radius,
        height=height,
        subdivisionsX=sx,
        subdivisionsY=sy,
        subdivisionsCaps=1,
        axis=axis,
        constructionHistory=False,
    )[0]
    cmds.setAttr(f"{m}.rotate", rot[0], rot[1], rot[2])
    cmds.setAttr(f"{m}.translate", center[0], center[1], center[2])
    if parent:
        m = cmds.parent(m, parent)[0]
    return m


def _catmull_rom(p0: om.MVector, p1: om.MVector, p2: om.MVector, p3: om.MVector, t: float) -> om.MVector:
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def _sweep_cable(
    name: str,
    pts: Sequence[tuple[float, float, float]],
    radius: float = 0.012,
    samples: int = 14,
    sides: int = 6,
    parent: str | None = None,
) -> str:
    """Sweep a low-poly tubular cable along a smooth Catmull-Rom curve."""
    vecs = [om.MVector(*p) for p in pts]
    padded = [vecs[0] + (vecs[0] - vecs[1])] + vecs + [vecs[-1] + (vecs[-1] - vecs[-2])]
    segs = len(vecs) - 1
    centers: list[om.MVector] = []
    for i in range(samples):
        u = (i / float(samples - 1)) * segs
        seg = min(int(u), segs - 1)
        centers.append(_catmull_rom(padded[seg], padded[seg + 1], padded[seg + 2], padded[seg + 3], u - seg))

    verts: list[tuple[float, float, float]] = []
    faces: list[list[int]] = []
    prev_up = om.MVector(0.0, 1.0, 0.0)
    for i, c in enumerate(centers):
        if i == 0:
            tan = (centers[1] - centers[0]).normal()
        elif i == len(centers) - 1:
            tan = (centers[-1] - centers[-2]).normal()
        else:
            tan = (centers[i + 1] - centers[i - 1]).normal()
        if abs(tan * prev_up) > 0.92:
            prev_up = om.MVector(1.0, 0.0, 0.0)
        n1 = (tan ^ prev_up).normal()
        n2 = (n1 ^ tan).normal()
        prev_up = n2
        for j in range(sides):
            ang = 2.0 * math.pi * j / float(sides)
            p = c + (n1 * math.cos(ang) + n2 * math.sin(ang)) * radius
            verts.append((p.x, p.y, p.z))

    for i in range(samples - 1):
        b0 = i * sides
        b1 = (i + 1) * sides
        for j in range(sides):
            jn = (j + 1) % sides
            faces.append([b0 + j, b1 + j, b1 + jn, b0 + jn])

    return _create_mesh(name, verts, faces, parent=parent, smooth_angle=60.0)


def _build_wheel(name: str, pos: tuple[float, float, float], flip_x: bool, parent: str) -> tuple[str, list[str]]:
    """Build a low-poly Kei-truck tire and recessed stamped steel rim."""
    tire = cmds.polyTorus(
        name=f"{name}_tire_GEO",
        radius=0.205,
        sectionRadius=0.072,
        subdivisionsAxis=20,
        subdivisionsHeight=10,
        axis=(1.0, 0.0, 0.0),
        constructionHistory=False,
    )[0]
    cmds.setAttr(f"{tire}.scale", 1.12, 1.0, 1.0)
    cmds.setAttr(f"{tire}.translate", pos[0], pos[1], pos[2])
    tire = cmds.parent(tire, parent)[0]

    sign = -1.0 if flip_x else 1.0
    # Outer rim barrel + recessed steel dish + central hub cap
    rim_outer = cmds.polyCylinder(
        name=f"{name}_rimOuter_GEO",
        radius=0.148,
        height=0.120,
        subdivisionsX=18,
        subdivisionsY=1,
        subdivisionsCaps=1,
        axis=(1.0, 0.0, 0.0),
        constructionHistory=False,
    )[0]
    cmds.setAttr(f"{rim_outer}.translate", pos[0] - sign * 0.015, pos[1], pos[2])
    rim_outer = cmds.parent(rim_outer, parent)[0]

    rim_lip = cmds.polyTorus(
        name=f"{name}_rimLip_GEO",
        radius=0.136,
        sectionRadius=0.014,
        subdivisionsAxis=18,
        subdivisionsHeight=6,
        axis=(1.0, 0.0, 0.0),
        constructionHistory=False,
    )[0]
    cmds.setAttr(f"{rim_lip}.translate", pos[0] + sign * 0.044, pos[1], pos[2])
    rim_lip = cmds.parent(rim_lip, parent)[0]

    rim_hub = cmds.polyCylinder(
        name=f"{name}_rimHub_GEO",
        radius=0.048,
        height=0.035,
        subdivisionsX=12,
        subdivisionsY=1,
        subdivisionsCaps=1,
        axis=(1.0, 0.0, 0.0),
        constructionHistory=False,
    )[0]
    cmds.setAttr(f"{rim_hub}.translate", pos[0] + sign * 0.048, pos[1], pos[2])
    rim_hub = cmds.parent(rim_hub, parent)[0]
    return tire, [rim_outer, rim_lip, rim_hub]


def _build_cab(parent: str) -> dict[str, list[str]]:
    """Build low-poly Kei-truck cab shell, doors, windshield, bumper, headlights, mirrors, and seats."""
    body_parts: list[str] = []
    trim_parts: list[str] = []
    decal_parts: list[str] = []
    glass_parts: list[str] = []

    cab_grp = cmds.group(empty=True, name="cab_GRP", parent=parent)

    # 1. Cab Main Shell (extruded side silhouette profile with wheel-arch cutout and sloped windshield!)
    # Side profile (z, y) from rear-bottom around nose to rear-top
    # Wheel arch centered at z=1.10, radius=0.33 (y_base=0.28)
    arch_pts: list[tuple[float, float]] = []
    for k in range(7):
        ang = math.radians(180.0 - k * 30.0)  # 180 (front z=1.43) -> 0 (rear z=0.77)
        arch_pts.append((1.10 + 0.33 * math.cos(ang), 0.28 + 0.31 * math.sin(ang)))
    # Build clean closed side polygon for cab body (below beltline + roof pillars)
    # Use clean modular low-poly blocks + sloped nose prism for crisp sharp door seams and window holes!
    # Lower cab front-to-rear body (under windshield)
    # Front fascia block & upper sloped nose cowl (between bumper y=0.45 and windshield base y=0.90)
    nose_verts = [
        (-0.72, 0.45, 1.75), (+0.72, 0.45, 1.75), (+0.72, 0.90, 1.66), (-0.72, 0.90, 1.66),
        (-0.72, 0.45, 1.38), (+0.72, 0.45, 1.38), (+0.72, 0.90, 1.38), (-0.72, 0.90, 1.38),
    ]
    nose_faces = [
        [0, 1, 2, 3], [5, 4, 7, 6], [3, 2, 6, 7], [4, 5, 1, 0], [1, 5, 6, 2], [4, 0, 3, 7]
    ]
    body_parts.append(_create_mesh("cab_frontFascia_GEO", nose_verts, nose_faces, parent=cab_grp, smooth_angle=35.0))
    # Nose beltline trim bar under windshield & lower grille intake slit
    ws_trim = _box("cab_wsLowerGasket_GEO", (0.0, 0.90, 1.665), (1.42, 0.035, 0.045), parent=cab_grp)
    grille_slit = _box("cab_frontGrille_GEO", (0.0, 0.56, 1.745), (0.68, 0.055, 0.025), parent=cab_grp)
    trim_parts.extend([ws_trim, grille_slit])

    # Cab floor, front footwell closure & rear wall
    cab_back = _box("cab_backWall_GEO", (0.0, 1.13, 0.62), (1.42, 1.24, 0.12), bevel=0.04, parent=cab_grp)
    cab_floor = _box("cab_floor_GEO", (0.0, 0.42, 1.05), (1.36, 0.16, 0.92), parent=cab_grp)
    body_parts.extend([cab_back, cab_floor])

    # Solid closed cab roof shell (windshield brow z=1.22 back to rear z=0.56, rain gutter rim)
    roof_verts = [
        (-0.69, 1.78, 0.56), (+0.69, 1.78, 0.56), (+0.69, 1.76, 1.21), (-0.69, 1.76, 1.21),
        (-0.70, 1.69, 0.56), (+0.70, 1.69, 0.56), (+0.70, 1.69, 1.22), (-0.70, 1.69, 1.22),
    ]
    roof_faces = [
        [0, 3, 2, 1], [4, 5, 6, 7], [0, 4, 7, 3], [1, 2, 6, 5], [3, 7, 6, 2], [0, 1, 5, 4]
    ]
    body_parts.append(_create_mesh("cab_roof_GEO", roof_verts, roof_faces, parent=cab_grp, smooth_angle=35.0))
    roof_brow = _box("cab_wsUpperGasket_GEO", (0.0, 1.71, 1.20), (1.34, 0.045, 0.055), parent=cab_grp)
    trim_parts.append(roof_brow)

    # Left & Right Doors + A-Pillars + B-Pillars + Wheel Arch Fenders (exact stepped Kei-truck door silhouette!)
    for side, s_x in [("L", 1.0), ("R", -1.0)]:
        x_out = s_x * 0.72
        x_in = s_x * 0.63
        # Clean closed door panels split into rear vertical panel + sill above wheel arch + front nose corner
        # Using simple convex-friendly manifold polygon with CCW outward winding
        door_2d = [
            (0.58, 0.28), (0.76, 0.28), (0.81, 0.46), (0.94, 0.58),
            (1.10, 0.61), (1.26, 0.58), (1.39, 0.46), (1.44, 0.28),
            (1.54, 0.28), (1.58, 0.45), (1.72, 0.45), (1.68, 0.89),
            (1.20, 0.94), (1.06, 1.08), (0.58, 1.08),
        ]
        n = len(door_2d)
        d_verts = [(x_out, y, z) for z, y in door_2d] + [(x_in, y, z) for z, y in door_2d]
        d_faces: list[list[int]] = []
        # NOTE: door_2d iterates CW when viewed from +X (s_x > 0), so reversed(range(n)) is CCW (+X outward)!
        if s_x > 0:
            d_faces.append(list(reversed(range(n))))
            d_faces.append([n + i for i in range(n)])
        else:
            d_faces.append(list(range(n)))
            d_faces.append([n + i for i in reversed(range(n))])
        for i in range(n):
            inext = (i + 1) % n
            if s_x > 0:
                d_faces.append([inext, i, n + i, n + inext])
            else:
                d_faces.append([i, inext, n + inext, n + i])
        d_mesh = _create_mesh(f"cab_door_{side}_GEO", d_verts, d_faces, parent=cab_grp, smooth_angle=35.0)
        cmds.polyTriangulate(d_mesh, constructionHistory=False)
        body_parts.append(d_mesh)

        # Window rubber gasket frame (quarter division bar + lower gasket + slanted A-pillar rubber)
        qtr_bar = _box(f"cab_winDivider_{side}_GEO", (s_x * 0.685, 1.36, 1.15), (0.04, 0.64, 0.035), parent=cab_grp)
        gasket_top = _box(f"cab_winGasketTop_{side}_GEO", (s_x * 0.685, 1.69, 0.91), (0.045, 0.03, 0.58), parent=cab_grp)
        gasket_bot = _box(f"cab_winGasketBot_{side}_GEO", (s_x * 0.685, 1.07, 0.84), (0.045, 0.03, 0.50), parent=cab_grp)
        trim_parts.extend([qtr_bar, gasket_top, gasket_bot])

        # Wheel arch flare trim (closed extruded rim)
        arch_verts: list[tuple[float, float, float]] = []
        arch_faces: list[list[int]] = []
        for k in range(7):
            ang = math.radians(175.0 - k * (170.0 / 6.0))
            zz = 1.10 + 0.34 * math.cos(ang)
            yy = 0.28 + 0.32 * math.sin(ang)
            arch_verts.append((x_out + s_x * 0.02, yy, zz))
            arch_verts.append((x_out + s_x * 0.02, yy + 0.045, zz))
            arch_verts.append((x_out - s_x * 0.04, yy + 0.045, zz))
            arch_verts.append((x_out - s_x * 0.04, yy, zz))
        for k in range(6):
            b0 = k * 4
            b1 = (k + 1) * 4
            for j in range(4):
                jn = (j + 1) % 4
                if s_x > 0:
                    arch_faces.append([b0 + j, b1 + j, b1 + jn, b0 + jn])
                else:
                    arch_faces.append([b0 + jn, b1 + jn, b1 + j, b0 + j])
        body_parts.append(_create_mesh(f"cab_wheelArch_{side}_GEO", arch_verts, arch_faces, parent=cab_grp, smooth_angle=45.0))

        # Slanted A-pillar (thick continuous post from z=1.67,y=0.89 up to z=1.20,y=1.73)
        a_pil = _box(
            f"cab_aPillar_{side}_GEO",
            (s_x * 0.68, 1.32, 1.44),
            (0.085, 1.00, 0.085),
            rot=(-31.0, 0.0, s_x * -2.0),
            parent=cab_grp,
        )
        # B-pillar & C-corner filler closing cab side cleanly
        b_pil = _box(
            f"cab_bPillar_{side}_GEO",
            (s_x * 0.685, 1.40, 0.60),
            (0.085, 0.72, 0.09),
            parent=cab_grp,
        )
        top_hdr = _box(
            f"cab_doorHeader_{side}_GEO",
            (s_x * 0.68, 1.72, 0.89),
            (0.08, 0.075, 0.64),
            parent=cab_grp,
        )
        body_parts.extend([a_pil, b_pil, top_hdr])

        # Door handle, side mirror, and front mudflap
        handle = _box(f"cab_handle_{side}_GEO", (s_x * 0.73, 0.88, 0.69), (0.03, 0.045, 0.11), bevel=0.1, parent=cab_grp)
        mirror = _box(f"cab_mirror_{side}_GEO", (s_x * 0.82, 1.06, 1.38), (0.045, 0.17, 0.11), bevel=0.12, parent=cab_grp)
        stalk = _box(f"cab_mirrorStalk_{side}_GEO", (s_x * 0.75, 1.01, 1.38), (0.11, 0.025, 0.025), parent=cab_grp)
        mudflap = _box(f"cab_mudflap_{side}_GEO", (s_x * 0.64, 0.21, 0.75), (0.16, 0.22, 0.025), parent=cab_grp)
        trim_parts.extend([handle, mirror, stalk, mudflap])

        # Side door glass (extruded thin pane so never holes/backface-culled)
        g_pts = [
            (x_in + s_x * 0.04, 1.07, 0.64),
            (x_in + s_x * 0.04, 1.07, 1.06),
            (x_in + s_x * 0.04, 0.93, 1.20),
            (x_in + s_x * 0.04, 0.90, 1.56),
            (x_in + s_x * 0.04, 1.69, 1.18),
            (x_in + s_x * 0.04, 1.69, 0.64),
        ]
        glass_faces = [[5, 4, 3, 2, 1, 0]] if s_x > 0 else [[0, 1, 2, 3, 4, 5]]
        glass_parts.append(_create_mesh(f"cab_doorGlass_{side}_GEO", g_pts, glass_faces, parent=cab_grp, smooth_angle=10.0))

        # Lower front door stickers (flush on smooth front door skin behind fender arch)
        st1 = _box(f"cab_sticker1_{side}_GEO", (x_out + s_x * 0.004, 0.72, 1.35), (0.005, 0.052, 0.115), rot=(10.0, 0.0, 0.0), parent=cab_grp)
        st2 = _box(f"cab_sticker2_{side}_GEO", (x_out + s_x * 0.004, 0.65, 1.32), (0.005, 0.048, 0.115), rot=(-4.0, 0.0, 0.0), parent=cab_grp)
        decal_parts.extend([st1, st2])

    # 2. Front Windshield Glass (2-sided thin pane) + Wipers + Subtle Amber Dash Glow
    ws_verts = [
        (-0.65, 0.90, 1.66), (+0.65, 0.90, 1.66),
        (+0.63, 1.70, 1.19), (-0.63, 1.70, 1.19),
    ]
    glass_parts.append(_create_mesh("cab_windshield_GEO", ws_verts, [[0, 1, 2, 3]], parent=cab_grp, smooth_angle=10.0))
    for w_i, wx in enumerate([-0.30, +0.28]):
        wiper = _box(f"cab_wiper_{w_i}_GEO", (wx, 0.95, 1.65), (0.40, 0.018, 0.025), rot=(0.0, 0.0, 8.0), parent=cab_grp)
        trim_parts.append(wiper)
    # Steering wheel + subtle cabin instrument panel glow visible through lower right windshield
    steer_col = _cyl("cab_steerCol_GEO", (0.36, 0.92, 1.30), 0.025, 0.22, axis=(0.0, 0.6, 0.8), sx=8, parent=cab_grp)
    steer_rim = cmds.polyTorus(name="cab_steerWheel_GEO", radius=0.14, sectionRadius=0.015, subdivisionsAxis=14, subdivisionsHeight=6, axis=(0.0, 0.5, 0.86), ch=False)[0]
    cmds.setAttr(f"{steer_rim}.translate", 0.36, 1.02, 1.24)
    steer_rim = cmds.parent(steer_rim, cab_grp)[0]
    dash_glow = _box("cab_dashGlow_GEO", (0.36, 0.96, 1.46), (0.14, 0.03, 0.06), rot=(-22.0, 0.0, 0.0), parent=cab_grp)
    trim_parts.extend([steer_col, steer_rim])
    decal_parts.append(dash_glow)

    # 3. Front Bumper, Headlights, Turn Signals, Front Grille Emblem & License Plate
    bumper = _box("cab_frontBumper_GEO", (0.0, 0.39, 1.73), (1.44, 0.21, 0.20), bevel=0.06, parent=cab_grp)
    air_dam = _box("cab_airDam_GEO", (0.0, 0.26, 1.71), (1.30, 0.08, 0.12), parent=cab_grp)
    badge = _box("cab_frontBadge_GEO", (0.0, 0.67, 1.77), (0.08, 0.08, 0.02), bevel=0.1, parent=cab_grp)
    trim_parts.extend([bumper, air_dam, badge])

    for side, s_x in [("L", 1.0), ("R", -1.0)]:
        # Headlight housing + emissive lamp face
        hl_box = _box(f"cab_headlightFrame_{side}_GEO", (s_x * 0.52, 0.68, 1.76), (0.20, 0.16, 0.05), bevel=0.1, parent=cab_grp)
        trim_parts.append(hl_box)
        hl_lamp = _cyl(
            f"cab_headlightLamp_{side}_GEO",
            (s_x * 0.52, 0.68, 1.775),
            radius=0.062,
            height=0.03,
            axis=(0.0, 0.0, 1.0),
            sx=14,
            parent=cab_grp,
        )
        # Bumper amber turn signal
        sig = _box(f"cab_turnSignal_{side}_GEO", (s_x * 0.53, 0.41, 1.82), (0.14, 0.055, 0.03), parent=cab_grp)
        decal_parts.extend([hl_lamp, sig])

    # Front Japanese license plate
    front_plate = _box("cab_frontPlate_GEO", (0.0, 0.37, 1.835), (0.26, 0.13, 0.015), parent=cab_grp)
    decal_parts.append(front_plate)

    # 4. Simple Cab Interior (2 Seats + Headrests + Dash/Wheel visible through glass)
    dash = _box("cab_dash_GEO", (0.0, 0.84, 1.38), (1.26, 0.24, 0.30), parent=cab_grp)
    trim_parts.append(dash)
    for s_i, sx in enumerate([-0.34, +0.34]):
        seat_b = _box(f"cab_seatBase_{s_i}_GEO", (sx, 0.60, 0.90), (0.42, 0.14, 0.42), parent=cab_grp)
        seat_bk = _box(f"cab_seatBack_{s_i}_GEO", (sx, 0.92, 0.72), (0.40, 0.52, 0.14), rot=(-10.0, 0.0, 0.0), parent=cab_grp)
        headrest = _box(f"cab_headrest_{s_i}_GEO", (sx, 1.26, 0.69), (0.22, 0.18, 0.10), bevel=0.12, parent=cab_grp)
        trim_parts.extend([seat_b, seat_bk, headrest])

    return {
        "body": body_parts,
        "trim": trim_parts,
        "decals": decal_parts,
        "glass": glass_parts,
    }


def _build_chassis_and_wheels(parent: str) -> dict[str, list[str]]:
    """Build undercarriage frame, axles, spare tire, battery box, and 4 Kei-truck wheels."""
    trim_parts: list[str] = []
    chas_grp = cmds.group(empty=True, name="chassis_GRP", parent=parent)

    # Main ladder frame rails
    for side, sx in [("L", 0.34), ("R", -0.34)]:
        rail = _box(f"chassis_rail_{side}_GEO", (sx, 0.38, -0.25), (0.07, 0.11, 2.85), parent=chas_grp)
        trim_parts.append(rail)

    # Axles & rear differential
    axle_f = _cyl("chassis_axleFront_GEO", (0.0, 0.275, 1.10), 0.04, 1.24, axis=(1.0, 0.0, 0.0), sx=10, parent=chas_grp)
    axle_r = _cyl("chassis_axleRear_GEO", (0.0, 0.275, -0.92), 0.045, 1.24, axis=(1.0, 0.0, 0.0), sx=10, parent=chas_grp)
    diff = _cyl("chassis_diff_GEO", (0.0, 0.275, -0.92), 0.10, 0.18, axis=(0.0, 0.0, 1.0), sx=12, parent=chas_grp)
    # Spare tire tucked under rear bed
    spare = _cyl("chassis_spareTire_GEO", (0.0, 0.31, -1.42), 0.25, 0.13, axis=(0.0, 1.0, 0.0), sx=16, parent=chas_grp)
    # Under-frame battery/utility box (+X mid-chassis)
    bat_box = _box("chassis_batteryBox_GEO", (0.42, 0.39, 0.14), (0.20, 0.20, 0.34), bevel=0.05, parent=chas_grp)
    # Exhaust pipe/muffler
    muffler = _cyl("chassis_muffler_GEO", (-0.28, 0.34, -0.65), 0.065, 0.42, axis=(0.0, 0.0, 1.0), sx=10, parent=chas_grp)
    trim_parts.extend([axle_f, axle_r, diff, spare, bat_box, muffler])

    # Rear mudflaps behind rear wheels
    for side, sx in [("L", 0.64), ("R", -0.64)]:
        mf = _box(f"chassis_rearMudflap_{side}_GEO", (sx, 0.22, -1.24), (0.16, 0.24, 0.02), parent=chas_grp)
        trim_parts.append(mf)

    # 4 Wheels
    for wname, pos, flip in [
        ("wheel_FL", (+0.64, 0.275, +1.10), False),
        ("wheel_FR", (-0.64, 0.275, +1.10), True),
        ("wheel_RL", (+0.64, 0.275, -0.92), False),
        ("wheel_RR", (-0.64, 0.275, -0.92), True),
    ]:
        t, rims = _build_wheel(wname, pos, flip, chas_grp)
        trim_parts.append(t)
        trim_parts.extend(rims)

    return {"trim": trim_parts}


def _build_kitchen_box_and_awnings(parent: str) -> dict[str, list[str]]:
    """Build cargo bed, serving box frame, hinged awnings, AC condenser, chimney, ladder, tanks, and cables."""
    body_parts: list[str] = []
    trim_parts: list[str] = []
    decal_parts: list[str] = []

    box_grp = cmds.group(empty=True, name="kitchenBox_GRP", parent=parent)

    # 1. Bed Deck & Ribbed Lower Skirt Panels (Y: 0.56..0.92, Z: -1.74..0.54)
    bed_deck = _box("bed_deck_GEO", (0.0, 0.58, -0.60), (1.46, 0.08, 2.28), parent=box_grp)
    body_parts.append(bed_deck)

    # Left (+X) lower serving counter wall (from Z=-1.74 to +0.16, leaving Z=+0.16..+0.54 open for LPG bay)
    bed_side_l = _box("bed_skirt_L_GEO", (0.72, 0.76, -0.79), (0.06, 0.34, 1.90), parent=box_grp)
    bed_rib_l = _box("bed_rib_L_GEO", (0.755, 0.76, -0.79), (0.015, 0.05, 1.88), parent=box_grp)
    # Right (-X) full ribbed bed wall (Z=-1.74..+0.54)
    bed_side_r = _box("bed_skirt_R_GEO", (-0.72, 0.76, -0.60), (0.06, 0.34, 2.28), parent=box_grp)
    bed_rib_r1 = _box("bed_rib_R1_GEO", (-0.755, 0.82, -0.60), (0.015, 0.04, 2.26), parent=box_grp)
    bed_rib_r2 = _box("bed_rib_R2_GEO", (-0.755, 0.69, -0.60), (0.015, 0.04, 2.26), parent=box_grp)
    # Rear tailgate (-Z)
    tailgate = _box("bed_tailgate_GEO", (0.0, 0.76, -1.72), (1.44, 0.34, 0.06), parent=box_grp)
    tail_rib1 = _box("bed_tailRib1_GEO", (0.0, 0.83, -1.755), (1.42, 0.04, 0.015), parent=box_grp)
    tail_rib2 = _box("bed_tailRib2_GEO", (0.0, 0.68, -1.755), (1.42, 0.04, 0.015), parent=box_grp)
    body_parts.extend([bed_side_l, bed_rib_l, bed_side_r, bed_rib_r1, bed_rib_r2, tailgate, tail_rib1, tail_rib2])

    # Rear bumper, taillights & rear Japanese license plate
    rear_bar = _box("bed_rearBumper_GEO", (0.0, 0.48, -1.73), (1.42, 0.14, 0.08), parent=box_grp)
    trim_parts.append(rear_bar)
    for side, sx in [("L", 0.54), ("R", -0.54)]:
        tl = _box(f"bed_taillight_{side}_GEO", (sx, 0.49, -1.775), (0.16, 0.06, 0.02), parent=box_grp)
        latch = _box(f"bed_tailLatch_{side}_GEO", (sx * 1.24, 0.84, -1.76), (0.04, 0.09, 0.02), parent=box_grp)
        decal_parts.append(tl)
        trim_parts.append(latch)
    rear_plate = _box("bed_rearPlate_GEO", (0.0, 0.45, -1.775), (0.24, 0.12, 0.015), parent=box_grp)
    decal_parts.append(rear_plate)

    # 2. Upper Box Structure (Y: 0.92..2.38, Z: -1.74..0.54)
    # Front wall (+Z=0.52), Roof (Y=2.36), Solid Right wall (-X=-0.72), Front-left LPG bay wall
    box_front = _box("box_frontWall_GEO", (0.0, 1.65, 0.52), (1.46, 1.44, 0.06), parent=box_grp)
    box_roof = _box("box_roof_GEO", (0.0, 2.36, -0.60), (1.50, 0.07, 2.32), bevel=0.04, parent=box_grp)
    box_wall_r = _box("box_solidWall_R_GEO", (-0.72, 1.64, -0.60), (0.06, 1.42, 2.28), parent=box_grp)
    # Recessed back wall behind LPG bay (X=+0.28, Z=0.16..0.50) & front-left upper header
    lpg_back = _box("box_lpgBackWall_GEO", (0.30, 1.40, 0.34), (0.05, 1.48, 0.38), parent=box_grp)
    lpg_header = _box("box_lpgHeader_GEO", (0.53, 1.94, 0.34), (0.42, 0.84, 0.38), parent=box_grp)
    # Framing corner posts & divider post
    post_fl = _box("box_post_FL_GEO", (0.71, 1.64, 0.51), (0.07, 1.44, 0.07), parent=box_grp)
    post_mid = _box("box_post_MidL_GEO", (0.71, 1.64, 0.16), (0.07, 1.44, 0.07), parent=box_grp)
    post_rl = _box("box_post_RL_GEO", (0.71, 1.64, -1.71), (0.08, 1.44, 0.08), parent=box_grp)
    post_rr = _box("box_post_RR_GEO", (-0.71, 1.64, -1.71), (0.08, 1.44, 0.08), parent=box_grp)
    hdr_side = _box("box_header_L_GEO", (0.71, 2.28, -0.78), (0.07, 0.14, 1.88), parent=box_grp)
    hdr_rear = _box("box_header_Rear_GEO", (0.0, 2.28, -1.71), (1.42, 0.14, 0.07), parent=box_grp)
    body_parts.extend([
        box_front, box_roof, box_wall_r, lpg_back, lpg_header,
        post_fl, post_mid, post_rl, post_rr, hdr_side, hdr_rear,
    ])

    # Small recessed access latch on solid -X wall (VIEW 04)
    side_latch = _box("box_sideLatch_R_GEO", (-0.755, 1.06, -0.40), (0.02, 0.07, 0.11), parent=box_grp)
    trim_parts.append(side_latch)

    # 3. Hinged Side Awning (+X) & Rear Awning (-Z) + Diagonal Support Struts + Under-Awning Tube Lights
    # Swing awnings slightly UPWARD so warm ceiling/lights/lanterns/noren are clearly visible!
    awn_side = _box(
        "awning_side_GEO",
        (1.09, 2.38, -0.78),
        (0.76, 0.045, 1.84),
        rot=(0.0, 0.0, +7.0),
        bevel=0.05,
        parent=box_grp,
    )
    awn_rear = _box(
        "awning_rear_GEO",
        (0.0, 2.37, -2.07),
        (1.42, 0.045, 0.72),
        rot=(-7.0, 0.0, 0.0),
        bevel=0.05,
        parent=box_grp,
    )
    body_parts.extend([awn_side, awn_rear])

    # Support struts for side & rear awnings
    for idx, (p0, p1) in enumerate([
        ((0.72, 1.88, 0.12), (1.34, 2.39, 0.12)),
        ((0.72, 1.88, -1.66), (1.34, 2.39, -1.66)),
        ((0.66, 1.88, -1.72), (0.66, 2.38, -2.30)),
        ((-0.66, 1.88, -1.72), (-0.66, 2.38, -2.30)),
    ]):
        strut = _sweep_cable(f"awning_strut_{idx}_GEO", [p0, p1], radius=0.011, samples=4, sides=6, parent=box_grp)
        trim_parts.append(strut)

    # Under-awning fluorescent tube bars (emissive strips)
    for t_i, z_t in enumerate([-0.35, -1.25]):
        tube = _cyl(f"awning_lightBar_{t_i}_GEO", (1.02, 2.33, z_t), 0.018, 0.62, axis=(0.0, 0.0, 1.0), sx=8, parent=box_grp)
        decal_parts.append(tube)
    rear_tube = _cyl("awning_rearLightBar_GEO", (0.0, 2.31, -1.96), 0.018, 0.68, axis=(1.0, 0.0, 0.0), sx=8, parent=box_grp)
    decal_parts.append(rear_tube)

    # 4. Rooftop AC Condenser Unit (spanning cab roof, recessed side fan grilles on +X & -X) & Chimney
    ac_body = _box("ac_housing_GEO", (0.0, 2.06, 0.78), (1.28, 0.54, 0.46), bevel=0.04, parent=box_grp)
    body_parts.append(ac_body)
    for side, sx in [("L", 1.0), ("R", -1.0)]:
        fan_ring = _cyl(f"ac_fanShroud_{side}_GEO", (sx * 0.64, 2.06, 0.85), 0.19, 0.03, axis=(1.0, 0.0, 0.0), sx=16, parent=box_grp)
        decal_parts.append(fan_ring)
        for v_i in range(4):
            louver = _box(f"ac_louver_{side}_{v_i}_GEO", (sx * 0.645, 1.94 + v_i * 0.08, 0.63), (0.02, 0.018, 0.12), parent=box_grp)
            trim_parts.append(louver)

    chimney = _cyl("roof_chimney_GEO", (0.42, 2.58, 0.28), 0.085, 0.42, sx=12, parent=box_grp)
    trim_parts.append(chimney)

    # 5. Utility Bay: 2 LPG Propane Cylinders, Bracket, Breaker Box & Curved Cables
    for t_i, tz in enumerate([0.41, 0.25]):
        tank = _cyl(f"lpg_tank_{t_i}_GEO", (0.52, 0.94, tz), 0.115, 0.68, sx=14, parent=box_grp)
        dome = cmds.polySphere(name=f"lpg_dome_{t_i}_GEO", radius=0.115, subdivisionsX=14, subdivisionsY=8, ch=False)[0]
        cmds.setAttr(f"{dome}.scaleY", 0.55)
        cmds.setAttr(f"{dome}.translate", 0.52, 1.28, tz)
        dome = cmds.parent(dome, box_grp)[0]
        valve = _cyl(f"lpg_valve_{t_i}_GEO", (0.52, 1.37, tz), 0.04, 0.09, sx=10, parent=box_grp)
        trim_parts.extend([tank, dome, valve])
    strap = _box("lpg_strap_GEO", (0.52, 1.06, 0.33), (0.24, 0.045, 0.36), parent=box_grp)
    breaker = _box("utility_breakerBox_GEO", (0.74, 1.76, 0.34), (0.08, 0.38, 0.26), bevel=0.04, parent=box_grp)
    breaker_lbl = _box("utility_breakerLabel_GEO", (0.785, 1.78, 0.34), (0.005, 0.28, 0.20), parent=box_grp)
    trim_parts.extend([strap, breaker])
    decal_parts.append(breaker_lbl)

    # Curved black rubber hoses draping across +X cab door (matching VIEW 01 & VIEW 03)
    body_cables = [
        [(0.64, 1.98, 0.62), (0.74, 1.62, 0.50), (0.75, 1.15, 0.44)],
        [(0.74, 1.56, 0.36), (0.77, 1.00, 0.42), (0.75, 0.72, 0.85), (0.75, 0.90, 1.35)],
        [(0.74, 1.56, 0.30), (0.77, 0.96, 0.38), (0.75, 0.65, 0.92), (0.75, 0.88, 1.38)],
    ]
    for c_i, c_pts in enumerate(body_cables):
        trim_parts.append(_sweep_cable(f"cable_L_{c_i}_GEO", c_pts, radius=0.011, samples=14, sides=6, parent=box_grp))

    # 6. Opposite Side (-X) Tubular Ladder & 4 Vertical Conduits Looping Across -X Cab Door (VIEW 04)
    for rail_i, rz in enumerate([0.27, 0.46]):
        l_rail = _cyl(f"ladder_rail_{rail_i}_GEO", (-0.77, 1.46, rz), 0.014, 1.78, sx=8, parent=box_grp)
        trim_parts.append(l_rail)
    for r_i in range(6):
        ry = 0.72 + r_i * 0.28
        rung = _cyl(f"ladder_rung_{r_i}_GEO", (-0.77, ry, 0.365), 0.011, 0.19, axis=(0.0, 0.0, 1.0), sx=8, parent=box_grp)
        trim_parts.append(rung)

    # 4 vertical cables beside ladder looping across -X cab door
    for k in range(4):
        kz = 0.07 + k * 0.048
        pts_r = [
            (-0.75, 2.28, kz),
            (-0.75, 1.48, kz + 0.02),
            (-0.76, 0.82, 0.48 + k * 0.06),
            (-0.75, 0.70, 0.98 + k * 0.04),
            (-0.74, 0.92, 1.38),
        ]
        trim_parts.append(_sweep_cable(f"cable_R_{k}_GEO", pts_r, radius=0.011, samples=14, sides=6, parent=box_grp))

    return {"body": body_parts, "trim": trim_parts, "decals": decal_parts}


def _build_props_and_interior(parent: str) -> dict[str, list[str]]:
    """Build counters, shelves, pots, bowls, bottles, lanterns, noren curtain, and 4 stools."""
    trim_parts: list[str] = []
    wood_parts: list[str] = []
    decal_parts: list[str] = []

    props_grp = cmds.group(empty=True, name="props_GRP", parent=parent)

    # 1. Counters & Shelving
    # Serving counter (+X inside) & drop-down exterior customer shelf (+X outside)
    in_counter = _box("counter_servingIn_GEO", (0.50, 0.92, -0.79), (0.42, 0.05, 1.82), bevel=0.04, parent=props_grp)
    ext_ledge = _box("counter_extLedge_GEO", (0.90, 0.84, -0.79), (0.32, 0.035, 1.80), bevel=0.05, parent=props_grp)
    # Interior prep/stove counter (-X wall) + 2 upper shelves
    prep_counter = _box("counter_prep_GEO", (-0.42, 0.92, -0.60), (0.54, 0.06, 2.18), parent=props_grp)
    prep_under = _box("counter_prepBase_GEO", (-0.42, 0.74, -0.60), (0.50, 0.30, 2.14), parent=props_grp)
    shelf_1 = _box("shelf_upper1_GEO", (-0.54, 1.48, -0.62), (0.28, 0.03, 1.90), parent=props_grp)
    shelf_2 = _box("shelf_upper2_GEO", (-0.54, 1.84, -0.62), (0.28, 0.03, 1.90), parent=props_grp)
    wood_parts.extend([in_counter, ext_ledge])
    trim_parts.extend([prep_counter, prep_under, shelf_1, shelf_2])

    # Triangular support brackets under exterior ledge
    for bz in [-1.52, -0.79, -0.06]:
        br = _box(f"ledge_bracket_{bz:.2f}_GEO", (0.84, 0.78, bz), (0.22, 0.09, 0.03), rot=(0.0, 0.0, 18.0), parent=props_grp)
        trim_parts.append(br)

    # 2. 4-Panel Tan Noren Curtain + Rod (+X opening) + Dark Rear Valance & Hanging Loops (-Z opening)
    noren_rod = _cyl("noren_rod_GEO", (0.71, 2.19, -0.79), 0.012, 1.82, axis=(0.0, 0.0, 1.0), sx=8, parent=props_grp)
    trim_parts.append(noren_rod)
    for n_i in range(4):
        nz = -0.04 - n_i * 0.43 - 0.20
        # Closed thin extruded wavy cloth slab (5x5 front + back) so visible from BOTH +X outside and -Z interior!
        nv_front: list[tuple[float, float, float]] = []
        nv_back: list[tuple[float, float, float]] = []
        nf: list[list[int]] = []
        thick = 0.008
        for iy in range(5):
            fy = iy / 4.0
            yy = 2.18 - fy * 0.40
            for iz in range(5):
                fz = iz / 4.0
                zz = nz - 0.19 + fz * 0.38
                wave = 0.018 * math.sin(fz * math.pi * 2.0 + n_i) * fy
                nv_front.append((0.715 + wave, yy, zz))
                nv_back.append((0.715 + wave - thick, yy, zz))
        nv = nv_front + nv_back
        off = 25
        for iy in range(4):
            for iz in range(4):
                p0 = iy * 5 + iz
                # Front (+X outward): (iz+1 -> +Z), (iy+1 -> -Y); (+Z) x (-Y) = (+X)!
                nf.append([p0, p0 + 1, p0 + 6, p0 + 5])
                # Back (-X outward)
                nf.append([off + p0, off + p0 + 5, off + p0 + 6, off + p0 + 1])
        panel = _create_mesh(f"noren_panel_{n_i}_GEO", nv, nf, parent=props_grp, smooth_angle=60.0)
        wood_parts.append(panel)

    # Rear dark fabric valance & hanging black cord loops (VIEW 02)
    rear_val = _box("rear_valance_GEO", (0.0, 2.16, -1.71), (1.36, 0.14, 0.03), parent=props_grp)
    trim_parts.append(rear_val)
    for loop_i, lx in enumerate([0.34, 0.43, 0.52]):
        l_pts = [
            (lx, 2.20, -1.68), (lx - 0.04, 1.88, -1.66), (lx + 0.03, 1.82, -1.66), (lx + 0.06, 2.20, -1.68)
        ]
        trim_parts.append(_sweep_cable(f"rear_loop_{loop_i}_GEO", l_pts, radius=0.009, samples=10, sides=5, parent=props_grp))

    # 3. 3 Hanging Glowing 'ラーメン' Paper Lanterns (2 Red on +X serving awning, 1 Cream-White on -Z/-X rear corner)
    lantern_specs = [
        ("lantern_frontRed", (+1.02, 2.02, +0.06), 0.115, 0.30),
        ("lantern_rearRed", (+1.32, 2.01, -1.60), 0.115, 0.30),
        ("lantern_backWhite", (-0.74, 1.94, -2.20), 0.115, 0.30),
    ]
    for lname, lpos, lrad, lht in lantern_specs:
        # Orient seam behind lantern and align calligraphy straight at primary camera views!
        ang0 = (math.pi * 0.25) if "backWhite" in lname else (math.pi * 0.50)
        lverts: list[tuple[float, float, float]] = []
        lfaces: list[list[int]] = []
        n_seg = 14
        n_rings = 5
        cols = n_seg + 1
        for ir in range(n_rings):
            fr = ir / float(n_rings - 1)
            yy = lpos[1] - 0.5 * lht + fr * lht
            rr = lrad * (0.65 + 0.35 * math.sin(fr * math.pi))
            for j in range(cols):
                ang = ang0 + 2.0 * math.pi * (j % n_seg) / float(n_seg)
                lverts.append((lpos[0] + rr * math.cos(ang), yy, lpos[2] + rr * math.sin(ang)))
        for ir in range(n_rings - 1):
            b0 = ir * cols
            b1 = (ir + 1) * cols
            for j in range(n_seg):
                lfaces.append([b0 + j, b1 + j, b1 + j + 1, b0 + j + 1])
        l_mesh = _create_mesh(f"{lname}_GEO", lverts, lfaces, parent=props_grp, smooth_angle=60.0)
        # Assign exact un-mirrored, non-wrapping cylindrical UVs directly via OpenMaya MFnMesh!
        sel = om.MSelectionList()
        sel.add(l_mesh)
        fn_l = om.MFnMesh(sel.getDagPath(0))
        u_base = 0.52 if "backWhite" in lname else 0.02
        u_span = 0.46
        u_arr = om.MFloatArray()
        v_arr = om.MFloatArray()
        for ir in range(n_rings):
            fr = ir / float(n_rings - 1)
            vv = 0.53 + fr * 0.44
            for j in range(cols):
                # Decrease u as ang increases CCW so text reads LEFT-TO-RIGHT from exterior!
                fu = 1.0 - (j / float(n_seg))
                u_arr.append(u_base + fu * u_span)
                v_arr.append(vv)
        uv_counts = om.MIntArray([4] * len(lfaces))
        uv_ids = om.MIntArray([idx for f in lfaces for idx in f])
        fn_l.clearUVs()
        fn_l.setUVs(u_arr, v_arr)
        fn_l.assignUVs(uv_counts, uv_ids)
        decal_parts.append(l_mesh)

        # Top/bottom caps + suspension cord reaching opened awning
        cap_t = _cyl(f"{lname}_capT_GEO", (lpos[0], lpos[1] + 0.5 * lht + 0.01, lpos[2]), lrad * 0.65, 0.025, sx=12, parent=props_grp)
        cap_b = _cyl(f"{lname}_capB_GEO", (lpos[0], lpos[1] - 0.5 * lht - 0.01, lpos[2]), lrad * 0.65, 0.025, sx=12, parent=props_grp)
        cord = _cyl(f"{lname}_cord_GEO", (lpos[0], lpos[1] + 0.5 * lht + 0.14, lpos[2]), 0.005, 0.28, sx=6, parent=props_grp)
        trim_parts.extend([cap_t, cap_b, cord])

    # 4. Kitchen Stock Pots (+ stove grates), Ramen Bowls, Stacked Bowls, Squeeze Bottles & Chopstick Cups
    # 2 large stainless stock pots on interior prep counter (visible in VIEW 02)
    for p_i, pz in enumerate([-0.46, -1.14]):
        burner = _box(f"stove_grate_{p_i}_GEO", (-0.32, 0.96, pz), (0.36, 0.025, 0.36), parent=props_grp)
        pot = _cyl(f"pot_{p_i}_GEO", (-0.32, 1.09, pz), 0.145, 0.24, sx=14, parent=props_grp)
        rim = _cyl(f"pot_rim_{p_i}_GEO", (-0.32, 1.21, pz), 0.155, 0.02, sx=14, parent=props_grp)
        trim_parts.extend([burner, pot, rim])

    # Bowls on serving counter & exterior ledge
    bowl_positions = [
        (0.50, 0.96, -0.22), (0.50, 0.96, -1.25),
        (0.88, 0.87, -0.34), (0.88, 0.87, -1.16),
        (-0.22, 0.96, -1.48),
    ]
    for b_i, bpos in enumerate(bowl_positions):
        bowl = _cyl(f"bowl_{b_i}_GEO", bpos, 0.085, 0.065, sx=12, parent=props_grp)
        soup = _cyl(f"bowl_soup_{b_i}_GEO", (bpos[0], bpos[1] + 0.02, bpos[2]), 0.072, 0.01, sx=10, parent=props_grp)
        trim_parts.append(bowl)
        wood_parts.append(soup)

    # Stacked bowls on counter & shelves
    for st_i, (sx, sy, sz, count) in enumerate([
        (0.50, 0.96, +0.02, 5), (0.50, 0.96, -0.58, 4),
        (-0.52, 1.52, -0.35, 4), (-0.52, 1.52, -0.95, 5),
        (-0.52, 1.88, -0.50, 3), (-0.52, 1.88, -1.10, 4),
    ]):
        for k in range(count):
            sb = _cyl(f"stackBowl_{st_i}_{k}_GEO", (sx, sy + k * 0.032, sz), 0.08, 0.035, sx=10, parent=props_grp)
            trim_parts.append(sb)

    # Chopstick cylinders & condiment squeeze bottles
    for c_i, cpos in enumerate([(0.88, 0.92, -0.02), (0.88, 0.92, -1.48)]):
        cup = _cyl(f"chopstickCup_{c_i}_GEO", cpos, 0.035, 0.11, sx=10, parent=props_grp)
        sticks = _cyl(f"chopsticks_{c_i}_GEO", (cpos[0], cpos[1] + 0.07, cpos[2]), 0.022, 0.14, sx=8, parent=props_grp)
        trim_parts.append(cup)
        wood_parts.append(sticks)

    for b_i, (bx, by, bz) in enumerate([
        (0.50, 1.02, -0.06), (0.50, 1.02, -1.46),
        (0.50, 1.02, -1.54), (-0.18, 1.02, -1.56), (-0.18, 1.02, -1.64),
    ]):
        btl = _cyl(f"bottle_{b_i}_GEO", (bx, by, bz), 0.026, 0.14, sx=8, parent=props_grp)
        decal_parts.append(btl)

    # 5. 4 Molded Plastic Stools (blue, tan, olive, grey-tan) along +X serving side (+ rear corner)
    stool_specs = [
        ("stool_0", (+1.18, 0.0, -0.26), 12.0),
        ("stool_1", (+1.24, 0.0, -0.82), -6.0),
        ("stool_2", (+1.16, 0.0, -1.46), 8.0),
        ("stool_3", (+1.48, 0.0, -1.86), -18.0),
        ("stool_4_rear", (+0.18, 0.0, -2.28), 15.0),
    ]
    for sname, spos, srot in stool_specs:
        # Tapered hollow plastic stool (top seat + 4 corner legs)
        s_top = _box(f"{sname}_top_GEO", (0.0, 0.42, 0.0), (0.28, 0.04, 0.28), bevel=0.08, parent=props_grp)
        legs: list[str] = [s_top]
        for lx, lz in [(-0.11, -0.11), (0.11, -0.11), (0.11, 0.11), (-0.11, 0.11)]:
            leg = _box(
                f"{sname}_leg_{lx:.1f}_{lz:.1f}_GEO",
                (lx * 1.12, 0.21, lz * 1.12),
                (0.055, 0.42, 0.055),
                rot=(lz * -45.0, 0.0, lx * 45.0),
                parent=props_grp,
            )
            legs.append(leg)
        stool = cmds.polyUnite(*legs, ch=False, name=f"{sname}_GEO")[0]
        cmds.setAttr(f"{stool}.rotateY", srot)
        cmds.setAttr(f"{stool}.translate", spos[0], spos[1], spos[2])
        stool = cmds.parent(stool, props_grp)[0]
        trim_parts.append(stool)

    return {"trim": trim_parts, "wood": wood_parts, "decals": decal_parts}


def _build_environment(parent: str | None = None) -> tuple[list[str], list[str]]:
    """Build lightweight low-poly wet night street, curb, dark city silhouettes, and sky backdrop dome."""
    if parent:
        env_grp = cmds.group(empty=True, name="Environment_GRP", parent=parent)
    else:
        env_grp = cmds.group(empty=True, name="Environment_GRP", world=True)
    # Wet asphalt plane (extends nicely under camera views)
    road = cmds.polyPlane(name="street_asphalt_GEO", width=26.0, height=26.0, subdivisionsX=4, subdivisionsY=4, ch=False)[0]
    road = cmds.parent(road, env_grp)[0]
    # Raised concrete sidewalk curb on -X side (far side behind truck in VIEW 01 & 03, behind cam_view04!)
    curb = _box("street_curb_GEO", (-7.6, 0.06, 0.0), (5.5, 0.12, 24.0), parent=env_grp)
    # Subtle dark alley shutter buildings on -X and -Z/-X corners (kept clear of VIEW 04 camera at X=-4.8!)
    bldg1 = _box("bg_building1_GEO", (-9.5, 3.2, -3.5), (3.0, 6.4, 7.0), parent=env_grp)
    bldg2 = _box("bg_building2_GEO", (-9.2, 3.4, 4.5), (3.0, 6.8, 6.5), parent=env_grp)
    bldg3 = _box("bg_building3_GEO", (0.0, 3.2, -12.5), (20.0, 6.4, 3.0), parent=env_grp)
    # Closed cylindrical night sky dome surrounding scene (so cameras see moody night sky instead of transparent alpha voids!)
    sky = cmds.polyCylinder(
        name="bg_nightSkyDome_GEO",
        radius=16.0,
        height=18.0,
        subdivisionsX=24,
        subdivisionsY=2,
        subdivisionsCaps=1,
        axis=(0.0, 1.0, 0.0),
        ch=False,
    )[0]
    cmds.setAttr(f"{sky}.translate", 0.0, 7.5, 0.0)
    # Flip normals inward so interior faces show night-sky + neon city reflections!
    cmds.polyNormal(sky, normalMode=0, userNormalMode=0, ch=False)
    sky = cmds.parent(sky, env_grp)[0]
    for env_m in (road, curb, bldg1, bldg2, bldg3, sky):
        for sh in cmds.listRelatives(env_m, shapes=True) or []:
            if cmds.attributeQuery("castsShadows", node=sh, exists=True):
                cmds.setAttr(f"{sh}.castsShadows", 0)
    return [road, curb, bldg1, bldg2, bldg3], [sky]


def _unwrap_and_pack_atlas(meshes: Sequence[str], rotate_ok: bool = True) -> None:
    """Apply clean automatic UV projection and pack non-overlapping UVs into [0, 1]."""
    valid = [m for m in meshes if cmds.objExists(m)]
    if not valid:
        return
    for m in valid:
        cmds.polyAutoProjection(
            m, lm=0, pb=0, ibd=1, cm=0, l=2, sc=1, o=1, p=6, ps=0.2, ws=1, ch=False
        )
    if len(valid) == 1:
        cmds.polyLayoutUV(valid[0], lm=1, sc=1, se=0, rbf=1 if rotate_ok else 0, fr=1, ps=0.5, l=2, ch=False)
    else:
        cmds.polyMultiLayoutUV(*valid, lm=1, sc=1, rbf=1 if rotate_ok else 0, fr=1, ps=0.5, l=2)


def _pack_u_strips(strips: list[tuple[float, float, Sequence[str]]], rotate_ok: bool = True) -> None:
    """Pack multiple mesh subsets into dedicated non-overlapping U-strips within [0, 1]."""
    pad = 0.015
    for u0, u1, meshes in strips:
        valid = [m for m in meshes if cmds.objExists(m)]
        if not valid:
            continue
        _unwrap_and_pack_atlas(valid, rotate_ok=rotate_ok)
        span_u = max(0.02, (u1 - u0) - 2.0 * pad)
        for m in valid:
            cmds.polyEditUV(f"{m}.map[*]", scaleU=span_u, scaleV=0.94, pivotU=0.0, pivotV=0.0)
            cmds.polyEditUV(f"{m}.map[*]", u=u0 + pad, v=0.03)


def _generate_decal_images(albedo_src_path: str, emit_src_path: str) -> tuple[str, str]:
    """Generate crisp vector artwork (ラーメン lanterns, Kei plates, stickers, AC grille, bottles) + emission mask."""
    from PySide2 import QtCore, QtGui, QtWidgets

    _ = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def _paint_common(is_emit: bool) -> QtGui.QImage:
        img = QtGui.QImage(1024, 1024, QtGui.QImage.Format_RGBA8888)
        img.fill(QtGui.QColor(0, 0, 0, 255) if is_emit else QtGui.QColor(40, 42, 46, 255))
        painter = QtGui.QPainter(img)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)

        # Quadrant layout in UV space (Qt Y=0 top == Maya V=1.0):
        # Top-Left (U: 0..0.5, V: 0.5..1.0): Red Glowing Ramen Lantern (EMISSIVE)
        grad_red = QtGui.QRadialGradient(256, 256, 285)
        grad_red.setColorAt(0.0, QtGui.QColor(255, 185, 65))
        grad_red.setColorAt(0.45, QtGui.QColor(255, 78, 16))
        grad_red.setColorAt(1.0, QtGui.QColor(195, 24, 10))
        painter.fillRect(0, 0, 512, 512, grad_red)

        painter.setPen(QtGui.QPen(QtGui.QColor(65, 14, 8, 130), 3))
        for ry in range(32, 512, 36):
            painter.drawLine(0, ry, 512, ry)

        font_jp = QtGui.QFont("MS Gothic", 64, QtGui.QFont.Bold)
        painter.setFont(font_jp)
        painter.setPen(QtGui.QColor(15, 8, 6))
        for lx in (128, 384):
            for idx, ch in enumerate(["ラ", "ー", "メ", "ン"]):
                painter.drawText(lx - 42, 130 + idx * 88, ch)

        # Top-Right (U: 0.5..1.0, V: 0.5..1.0): Cream-White Glowing Ramen Lantern (EMISSIVE)
        grad_w = QtGui.QRadialGradient(768, 256, 285)
        grad_w.setColorAt(0.0, QtGui.QColor(255, 248, 215))
        grad_w.setColorAt(0.58, QtGui.QColor(255, 216, 145))
        grad_w.setColorAt(1.0, QtGui.QColor(225, 165, 92))
        painter.fillRect(512, 0, 512, 512, grad_w)
        painter.setPen(QtGui.QPen(QtGui.QColor(115, 82, 48, 95), 3))
        for ry in range(32, 512, 36):
            painter.drawLine(512, ry, 1024, ry)
        painter.setFont(font_jp)
        painter.setPen(QtGui.QColor(20, 15, 12))
        for lx in (640, 896):
            for idx, ch in enumerate(["ラ", "ー", "メ", "ン"]):
                painter.drawText(lx - 42, 130 + idx * 88, ch)

        # Bottom-Left (U: 0..0.5, V: 0..0.5): License plates + Stickers + AC Fan Grille + Breaker Door (NON-EMISSIVE)
        if not is_emit:
            painter.fillRect(0, 512, 512, 512, QtGui.QColor(215, 210, 195))
            # Plate region (U: 0..0.25, V: 0.25..0.50 -> X: 0..256, Y: 512..768)
            painter.fillRect(6, 518, 244, 244, QtGui.QColor(228, 224, 206))
            painter.setPen(QtGui.QPen(QtGui.QColor(25, 70, 35), 5))
            painter.drawRect(14, 526, 228, 175)
            painter.setFont(QtGui.QFont("Arial", 23, QtGui.QFont.Bold))
            painter.drawText(54, 580, "品川 480")
            painter.setFont(QtGui.QFont("Arial", 32, QtGui.QFont.Bold))
            painter.drawText(40, 650, "あ 12-34")

            # AC Fan Grille (U: 0.25..0.50, V: 0.25..0.50 -> X: 256..512, Y: 512..768)
            painter.fillRect(256, 512, 256, 256, QtGui.QColor(82, 86, 92))
            painter.setBrush(QtGui.QColor(34, 38, 42))
            painter.setPen(QtGui.QPen(QtGui.QColor(150, 155, 160), 6))
            painter.drawEllipse(268, 524, 232, 232)
            # Subtle inner fan rotor blades
            painter.setBrush(QtGui.QColor(58, 62, 68))
            painter.setPen(QtCore.Qt.NoPen)
            painter.drawEllipse(346, 602, 76, 76)
            painter.setBrush(QtCore.Qt.NoBrush)
            painter.setPen(QtGui.QPen(QtGui.QColor(120, 124, 130), 3))
            for r_ring in (38, 70, 98):
                painter.drawEllipse(384 - r_ring, 640 - r_ring, r_ring * 2, r_ring * 2)
            for gy in range(536, 748, 14):
                painter.drawLine(276, gy, 492, gy)

            # Yellow Warning Sticker (U: 0..0.25, V: 0..0.25 -> X: 0..256, Y: 768..1024)
            painter.setBrush(QtCore.Qt.NoBrush)
            painter.fillRect(0, 768, 256, 256, QtGui.QColor(224, 186, 48))
            painter.setPen(QtGui.QPen(QtGui.QColor(45, 36, 18), 5))
            painter.drawRect(14, 796, 228, 198)
            painter.setFont(QtGui.QFont("Arial", 22, QtGui.QFont.Bold))
            painter.drawText(36, 870, "CAUTION")
            painter.setFont(QtGui.QFont("Arial", 16, QtGui.QFont.Bold))
            painter.drawText(38, 926, "RAMEN / LPG")

            # Breaker Box Faceplate (U: 0.25..0.50, V: 0..0.25 -> X: 256..512, Y: 768..1024)
            painter.setBrush(QtCore.Qt.NoBrush)
            painter.fillRect(256, 768, 256, 256, QtGui.QColor(185, 182, 172))
            painter.setPen(QtGui.QPen(QtGui.QColor(52, 50, 48), 5))
            painter.drawRect(272, 784, 224, 224)
            painter.drawLine(272, 854, 496, 854)
            painter.fillRect(450, 880, 22, 40, QtGui.QColor(45, 45, 48))
        else:
            painter.fillRect(0, 512, 512, 512, QtGui.QColor(0, 0, 0))

        # Bottom-Right (U: 0.5..1.0, V: 0..0.5):
        # Upper-Left (512..768, 512..768): Warm white headlights + tube light bars (EMISSIVE)
        painter.fillRect(512, 512, 256, 256, QtGui.QColor(255, 244, 205))
        # Upper-Right (768..1024, 512..768): Amber turn signal & warm cab dash glow (EMISSIVE)
        painter.fillRect(768, 512, 256, 256, QtGui.QColor(255, 128, 22))
        # Lower-Left (512..768, 768..1024): Red taillight (EMISSIVE)
        painter.fillRect(512, 768, 256, 256, QtGui.QColor(240, 26, 18))
        # Lower-Right (768..1024, 768..1024): Condiment squeeze bottles (NON-EMISSIVE)
        if not is_emit:
            painter.fillRect(768, 768, 128, 256, QtGui.QColor(218, 44, 24))
            painter.fillRect(896, 768, 128, 256, QtGui.QColor(236, 184, 38))
        else:
            painter.fillRect(768, 768, 256, 256, QtGui.QColor(0, 0, 0))

        painter.end()
        return img

    _paint_common(False).save(albedo_src_path, "PNG")
    _paint_common(True).save(emit_src_path, "PNG")
    return albedo_src_path, emit_src_path


def _assign_decal_uvs(decal_meshes: Sequence[str]) -> None:
    """Map each decal/lantern/lamp mesh onto its dedicated quadrant of the decal atlas."""
    for m in decal_meshes:
        if not cmds.objExists(m):
            continue
        if "lantern" in m:
            # Explicit zero-seam MFnMesh UVs already assigned cleanly on lantern barrels!
            continue
        elif "Plate" in m:
            cmds.polyPlanarProjection(m, md="z", ch=False)
            if "rearPlate" in m:
                # Flip U on rear plate so '品川 480 あ 12-34' reads left-to-right from -Z view!
                cmds.polyEditUV(f"{m}.map[*]", scaleU=-0.20, scaleV=0.16, pivotU=0.0, pivotV=0.0)
                cmds.polyEditUV(f"{m}.map[*]", u=0.22, v=0.31)
            else:
                cmds.polyEditUV(f"{m}.map[*]", scaleU=0.20, scaleV=0.16, pivotU=0.0, pivotV=0.0)
                cmds.polyEditUV(f"{m}.map[*]", u=0.02, v=0.31)
        elif "ac_fanShroud" in m:
            cmds.polyPlanarProjection(m, md="x", ch=False)
            cmds.polyEditUV(f"{m}.map[*]", scaleU=0.22, scaleV=0.22, pivotU=0.0, pivotV=0.0)
            cmds.polyEditUV(f"{m}.map[*]", u=0.265, v=0.265)
        elif "sticker" in m:
            # Map from clean axis-aligned bounding box regardless of slight X-tilt rotation!
            saved_rx = cmds.getAttr(f"{m}.rotateX")
            cmds.setAttr(f"{m}.rotateX", 0.0)
            cmds.polyPlanarProjection(m, md="x", ch=False)
            cmds.setAttr(f"{m}.rotateX", saved_rx)
            cmds.polyEditUV(f"{m}.map[*]", scaleU=0.18, scaleV=0.16, pivotU=0.0, pivotV=0.0)
            cmds.polyEditUV(f"{m}.map[*]", u=0.03, v=0.04)
        elif "breakerLabel" in m:
            cmds.polyPlanarProjection(m, md="x", ch=False)
            cmds.polyEditUV(f"{m}.map[*]", scaleU=0.21, scaleV=0.21, pivotU=0.0, pivotV=0.0)
            cmds.polyEditUV(f"{m}.map[*]", u=0.27, v=0.02)
        elif "headlightlamp" in m.lower() or "lightbar" in m.lower():
            cmds.polyAutoProjection(m, lm=0, pb=0, ibd=1, cm=0, l=2, sc=1, o=1, p=6, ps=0.2, ws=1, ch=False)
            cmds.polyEditUV(f"{m}.map[*]", scaleU=0.14, scaleV=0.14, pivotU=0.0, pivotV=0.0)
            cmds.polyEditUV(f"{m}.map[*]", u=0.56, v=0.31)
        elif "turnSignal" in m or "dashGlow" in m:
            cmds.polyAutoProjection(m, lm=0, pb=0, ibd=1, cm=0, l=2, sc=1, o=1, p=6, ps=0.2, ws=1, ch=False)
            cmds.polyEditUV(f"{m}.map[*]", scaleU=0.18, scaleV=0.18, pivotU=0.0, pivotV=0.0)
            cmds.polyEditUV(f"{m}.map[*]", u=0.78, v=0.28)
        elif "taillight" in m:
            cmds.polyAutoProjection(m, lm=0, pb=0, ibd=1, cm=0, l=2, sc=1, o=1, p=6, ps=0.2, ws=1, ch=False)
            cmds.polyEditUV(f"{m}.map[*]", scaleU=0.18, scaleV=0.18, pivotU=0.0, pivotV=0.0)
            cmds.polyEditUV(f"{m}.map[*]", u=0.53, v=0.03)
        elif "bottle" in m:
            cmds.polyAutoProjection(m, lm=0, pb=0, ibd=1, cm=0, l=2, sc=1, o=1, p=6, ps=0.2, ws=1, ch=False)
            u_off = 0.77 if ("bottle_0" in m or "bottle_2" in m or "bottle_4" in m) else 0.895
            cmds.polyEditUV(f"{m}.map[*]", scaleU=0.08, scaleV=0.18, pivotU=0.0, pivotV=0.0)
            cmds.polyEditUV(f"{m}.map[*]", u=u_off, v=0.03)


def _bake_shader_attr_to_png(
    attr_plug: str,
    meshes: Sequence[str],
    out_png: str,
    res_x: int = 1024,
    res_y: int = 1024,
) -> str:
    """Bake a Maya procedural/layered shader graph onto meshes' UV atlas via convertSolidTx."""
    dups = [cmds.duplicate(m)[0] for m in meshes if cmds.objExists(m)]
    if len(dups) > 1:
        proxy = cmds.polyUnite(*dups, ch=False, name="bake_atlas_proxy")[0]
    else:
        proxy = dups[0]
    out_posix = out_png.replace("\\", "/")
    cmds.convertSolidTx(
        attr_plug,
        proxy,
        rx=res_x,
        ry=res_y,
        fileFormat="png",
        fileImageName=out_posix,
        antiAlias=True,
        fillTextureSeams=True,
        samplePlane=False,
    )
    cmds.delete(proxy)
    return out_posix


def _create_baked_material(
    name: str,
    albedo_path: str,
    roughness_path: str | None = None,
    metalness_path: str | None = None,
    bump_path: str | None = None,
    emission_path: str | None = None,
    metalness: float = 0.0,
    roughness_val: float = 0.5,
    emission_weight: float = 0.0,
    transmission: float = 0.0,
    bump_depth: float = 0.03,
) -> str:
    """Create a lightweight standardSurface material driven purely by Maya-baked PNG file textures."""
    mat = cmds.shadingNode("standardSurface", asShader=True, name=name)
    sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f"{name}SG")
    cmds.connectAttr(f"{mat}.outColor", f"{sg}.surfaceShader", force=True)

    cmds.setAttr(f"{mat}.base", 1.0 - transmission * 0.65)
    cmds.setAttr(f"{mat}.metalness", metalness)
    cmds.setAttr(f"{mat}.specularRoughness", roughness_val)
    cmds.setAttr(f"{mat}.transmission", transmission)
    cmds.setAttr(f"{mat}.emission", emission_weight)

    def _wire_file(tex_path: str, target_attr: str, is_color: bool = True) -> str:
        fnode = cmds.shadingNode("file", asTexture=True, isColorManaged=True, name=f"{name}_{target_attr.split('.')[-1]}_FILE")
        p2d = cmds.shadingNode("place2dTexture", asUtility=True)
        for p_attr in ("coverage", "translateFrame", "rotateFrame", "mirrorU", "mirrorV", "stagger", "wrapU", "wrapV",
                       "repeatUV", "offset", "rotateUV", "noiseUV", "vertexUvOne", "vertexUvTwo", "vertexUvThree",
                       "vertexCameraOne", "outUV", "outUvFilterSize"):
            if cmds.attributeQuery(p_attr, node=p2d, exists=True) and cmds.attributeQuery(p_attr, node=fnode, exists=True):
                src = "outUV" if p_attr == "outUV" else ("outUvFilterSize" if p_attr == "outUvFilterSize" else p_attr)
                dst = "uvCoord" if p_attr == "outUV" else ("uvFilterSize" if p_attr == "outUvFilterSize" else p_attr)
                if not cmds.isConnected(f"{p2d}.{src}", f"{fnode}.{dst}"):
                    cmds.connectAttr(f"{p2d}.{src}", f"{fnode}.{dst}", force=True)
        cmds.setAttr(f"{fnode}.fileTextureName", tex_path, type="string")
        if not is_color:
            cmds.setAttr(f"{fnode}.colorSpace", "Raw", type="string")
            cmds.setAttr(f"{fnode}.alphaIsLuminance", 1)
            cmds.connectAttr(f"{fnode}.outAlpha", target_attr, force=True)
        else:
            cmds.connectAttr(f"{fnode}.outColor", target_attr, force=True)
        return fnode

    _wire_file(albedo_path, f"{mat}.baseColor", is_color=True)
    if roughness_path:
        _wire_file(roughness_path, f"{mat}.specularRoughness", is_color=False)
    if metalness_path:
        _wire_file(metalness_path, f"{mat}.metalness", is_color=False)
    if bump_path:
        bnode = cmds.shadingNode("bump2d", asUtility=True, name=f"{name}_BUMP")
        cmds.setAttr(f"{bnode}.bumpDepth", bump_depth)
        _wire_file(bump_path, f"{bnode}.bumpValue", is_color=False)
        cmds.connectAttr(f"{bnode}.outNormal", f"{mat}.normalCamera", force=True)
    if emission_path:
        _wire_file(emission_path, f"{mat}.emissionColor", is_color=True)

    return sg


def _build_and_bake_all_textures(groups: dict[str, list[str]]) -> dict[str, str]:
    """Generate Maya procedural/World-Y shaders per atlas, bake ALL to PNG via convertSolidTx, return baked SGs."""
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    temp_nodes: list[str] = []

    def _p3d_noise(
        name: str,
        col_a: tuple[float, float, float],
        col_b: tuple[float, float, float],
        scale: tuple[float, float, float],
        ratio: float = 0.56,
        depth_max: int = 3,
    ) -> str:
        sf = cmds.shadingNode("solidFractal", asTexture=True, name=name)
        p3d = cmds.shadingNode("place3dTexture", asUtility=True, name=f"{name}_P3D")
        cmds.setAttr(f"{p3d}.scale", scale[0], scale[1], scale[2])
        cmds.connectAttr(f"{p3d}.worldInverseMatrix[0]", f"{sf}.placementMatrix")
        cmds.setAttr(f"{sf}.ratio", ratio)
        cmds.setAttr(f"{sf}.depthMax", depth_max)
        cmds.setAttr(f"{sf}.colorGain", col_a[0] - col_b[0], col_a[1] - col_b[1], col_a[2] - col_b[2], type="double3")
        cmds.setAttr(f"{sf}.colorOffset", col_b[0], col_b[1], col_b[2], type="double3")
        temp_nodes.extend([sf, p3d])
        return sf

    # 1. TruckBody Atlas (1024x1024): Light cool off-white Kei paint + world-Y lower road dirt + soft vertical rain grime!
    samp_y = cmds.shadingNode("samplerInfo", asUtility=True, name="proc_bodySampY")
    rng_y = cmds.shadingNode("setRange", asUtility=True, name="proc_bodyRangeY")
    cmds.setAttr(f"{rng_y}.oldMinX", 0.28)
    cmds.setAttr(f"{rng_y}.oldMaxX", 2.40)
    cmds.setAttr(f"{rng_y}.minX", 0.0)
    cmds.setAttr(f"{rng_y}.maxX", 1.0)
    cmds.connectAttr(f"{samp_y}.pointWorldY", f"{rng_y}.valueX")

    # Clean light cool-grey Kei paint with subtle lower road dirt & smooth top rain streaks (no spotty noise!)
    height_ramp = cmds.shadingNode("ramp", asTexture=True, name="proc_bodyHeightRamp")
    cmds.setAttr(f"{height_ramp}.type", 0)
    cmds.setAttr(f"{height_ramp}.colorEntryList[0].position", 0.0)
    cmds.setAttr(f"{height_ramp}.colorEntryList[0].color", 0.48, 0.40, 0.34, type="double3")  # rocker mud/rust
    cmds.setAttr(f"{height_ramp}.colorEntryList[1].position", 0.17)
    cmds.setAttr(f"{height_ramp}.colorEntryList[1].color", 0.85, 0.86, 0.86, type="double3")  # clean off-white paint
    cmds.setAttr(f"{height_ramp}.colorEntryList[2].position", 0.88)
    cmds.setAttr(f"{height_ramp}.colorEntryList[2].color", 0.86, 0.87, 0.87, type="double3")  # off-white upper panel
    cmds.setAttr(f"{height_ramp}.colorEntryList[3].position", 0.99)
    cmds.setAttr(f"{height_ramp}.colorEntryList[3].color", 0.68, 0.64, 0.60, type="double3")  # weathered roof edge
    cmds.connectAttr(f"{rng_y}.outValueX", f"{height_ramp}.vCoord")

    # Single-octave elongated vertical rain-streak fractal (zero mottled polka-dot stippling!)
    rust_frac = _p3d_noise("proc_bodyStreak", (1.0, 1.0, 1.0), (0.0, 0.0, 0.0), (1.8, 9.0, 1.8), ratio=0.45, depth_max=1)
    cmds.setAttr(f"{rust_frac}.threshold", 0.05)

    streak_ramp = cmds.shadingNode("ramp", asTexture=True, name="proc_streakRamp")
    cmds.setAttr(f"{streak_ramp}.colorEntryList[0].position", 0.0)
    cmds.setAttr(f"{streak_ramp}.colorEntryList[0].color", 0.94, 0.94, 0.93, type="double3")  # clean painted areas
    cmds.setAttr(f"{streak_ramp}.colorEntryList[1].position", 0.72)
    cmds.setAttr(f"{streak_ramp}.colorEntryList[1].color", 0.84, 0.82, 0.80, type="double3")  # gentle rain grime
    cmds.setAttr(f"{streak_ramp}.colorEntryList[2].position", 0.90)
    cmds.setAttr(f"{streak_ramp}.colorEntryList[2].color", 0.54, 0.38, 0.30, type="double3")  # subtle rust streak
    cmds.connectAttr(f"{rust_frac}.outAlpha", f"{streak_ramp}.vCoord")

    body_blend = cmds.shadingNode("blendColors", asUtility=True, name="proc_bodyBlend")
    cmds.setAttr(f"{body_blend}.blender", 0.14)
    cmds.connectAttr(f"{streak_ramp}.outColor", f"{body_blend}.color1")
    cmds.connectAttr(f"{height_ramp}.outColor", f"{body_blend}.color2")

    rough_ramp = cmds.shadingNode("ramp", asTexture=True, name="proc_bodyRoughRamp")
    cmds.setAttr(f"{rough_ramp}.colorEntryList[0].position", 0.0)
    cmds.setAttr(f"{rough_ramp}.colorEntryList[0].color", 0.30, 0.30, 0.30, type="double3")
    cmds.setAttr(f"{rough_ramp}.colorEntryList[1].position", 0.72)
    cmds.setAttr(f"{rough_ramp}.colorEntryList[1].color", 0.78, 0.78, 0.78, type="double3")
    cmds.connectAttr(f"{rust_frac}.outAlpha", f"{rough_ramp}.vCoord")
    temp_nodes.extend([samp_y, rng_y, height_ramp, streak_ramp, body_blend, rough_ramp])

    body_albedo = _bake_shader_attr_to_png(f"{body_blend}.output", groups["body"], f"{TEXTURE_DIR}/truck_body_albedo.png", 1024, 1024)
    body_rough = _bake_shader_attr_to_png(f"{rough_ramp}.outColor", groups["body"], f"{TEXTURE_DIR}/truck_body_roughness.png", 1024, 1024)
    body_bump = _bake_shader_attr_to_png(f"{rust_frac}.outColor", groups["body"], f"{TEXTURE_DIR}/truck_body_bump.png", 1024, 1024)

    # 2. ChassisTrim + Steel Wheel Rims Atlas (U: 0..0.6 dark charcoal trim/tires, U: 0.6..1.0 weathered silver rims)
    trim_ramp = cmds.shadingNode("ramp", asTexture=True, name="proc_trimURamp")
    cmds.setAttr(f"{trim_ramp}.type", 1)  # U Ramp!
    cmds.setAttr(f"{trim_ramp}.interpolation", 0)
    cmds.setAttr(f"{trim_ramp}.colorEntryList[0].position", 0.0)
    cmds.setAttr(f"{trim_ramp}.colorEntryList[0].color", 0.26, 0.27, 0.29, type="double3")  # dark charcoal rubber/trim
    cmds.setAttr(f"{trim_ramp}.colorEntryList[1].position", 0.60)
    cmds.setAttr(f"{trim_ramp}.colorEntryList[1].color", 0.64, 0.65, 0.66, type="double3")  # stamped grey-silver steel rims
    trim_noise = _p3d_noise("proc_trimNoise", (1.05, 1.04, 1.02), (0.78, 0.76, 0.74), (0.55, 0.55, 0.55), ratio=0.58)
    trim_mult = cmds.shadingNode("multiplyDivide", asUtility=True, name="proc_trimMult")
    cmds.connectAttr(f"{trim_ramp}.outColor", f"{trim_mult}.input1")
    cmds.connectAttr(f"{trim_noise}.outColor", f"{trim_mult}.input2")
    trim_rough_r = cmds.shadingNode("ramp", asTexture=True, name="proc_trimRough")
    cmds.setAttr(f"{trim_rough_r}.type", 1)
    cmds.setAttr(f"{trim_rough_r}.interpolation", 0)
    cmds.setAttr(f"{trim_rough_r}.colorEntryList[0].position", 0.0)
    cmds.setAttr(f"{trim_rough_r}.colorEntryList[0].color", 0.58, 0.58, 0.58, type="double3")
    cmds.setAttr(f"{trim_rough_r}.colorEntryList[1].position", 0.60)
    cmds.setAttr(f"{trim_rough_r}.colorEntryList[1].color", 0.34, 0.34, 0.34, type="double3")
    temp_nodes.extend([trim_ramp, trim_mult, trim_rough_r])

    trim_albedo = _bake_shader_attr_to_png(f"{trim_mult}.output", groups["trim_all"], f"{TEXTURE_DIR}/chassis_trim_albedo.png", 1024, 1024)
    trim_rough = _bake_shader_attr_to_png(f"{trim_rough_r}.outColor", groups["trim_all"], f"{TEXTURE_DIR}/chassis_trim_roughness.png", 1024, 1024)

    # 3. Wood + Tan Noren Cloth Atlas (U: 0..0.5 warm timber counter, U: 0.5..1.0 creamy tan canvas noren!)
    wn_ramp = cmds.shadingNode("ramp", asTexture=True, name="proc_woodNorenURamp")
    cmds.setAttr(f"{wn_ramp}.type", 1)
    cmds.setAttr(f"{wn_ramp}.interpolation", 0)
    cmds.setAttr(f"{wn_ramp}.colorEntryList[0].position", 0.0)
    cmds.setAttr(f"{wn_ramp}.colorEntryList[0].color", 0.68, 0.45, 0.26, type="double3")  # warm honey timber
    cmds.setAttr(f"{wn_ramp}.colorEntryList[1].position", 0.50)
    cmds.setAttr(f"{wn_ramp}.colorEntryList[1].color", 0.90, 0.82, 0.68, type="double3")  # creamy tan noren fabric
    wn_noise = _p3d_noise("proc_wnNoise", (1.06, 1.04, 1.0), (0.78, 0.74, 0.70), (0.28, 0.28, 1.15), ratio=0.58)
    wn_mult = cmds.shadingNode("multiplyDivide", asUtility=True, name="proc_wnMult")
    cmds.connectAttr(f"{wn_ramp}.outColor", f"{wn_mult}.input1")
    cmds.connectAttr(f"{wn_noise}.outColor", f"{wn_mult}.input2")
    temp_nodes.extend([wn_ramp, wn_mult])
    wood_albedo = _bake_shader_attr_to_png(f"{wn_mult}.output", groups["wood_all"], f"{TEXTURE_DIR}/wood_noren_albedo.png", 1024, 1024)

    # 4. Props & Stools Atlas (7 U-strips: Steel Pots, Ceramic Bowls, LPG Tanks, 4 Plastic Stool Colors)
    prop_ramp = cmds.shadingNode("ramp", asTexture=True, name="proc_propsURamp")
    cmds.setAttr(f"{prop_ramp}.type", 1)
    cmds.setAttr(f"{prop_ramp}.interpolation", 0)
    for idx, (pos, col) in enumerate([
        (0.00, (0.80, 0.81, 0.82)),  # Brushed steel pots & cups
        (0.20, (0.88, 0.85, 0.79)),  # Cream ceramic bowls
        (0.40, (0.64, 0.62, 0.58)),  # LPG propane tanks
        (0.60, (0.34, 0.44, 0.58)),  # Blue plastic stool
        (0.70, (0.64, 0.52, 0.39)),  # Tan plastic stool
        (0.80, (0.40, 0.48, 0.36)),  # Olive plastic stool
        (0.90, (0.52, 0.50, 0.48)),  # Slate-grey plastic stools
    ]):
        cmds.setAttr(f"{prop_ramp}.colorEntryList[{idx}].position", pos)
        cmds.setAttr(f"{prop_ramp}.colorEntryList[{idx}].color", col[0], col[1], col[2], type="double3")

    prop_noise = _p3d_noise("proc_propNoise", (1.04, 1.04, 1.04), (0.84, 0.83, 0.82), (0.40, 0.40, 0.40), ratio=0.52)
    prop_mult = cmds.shadingNode("multiplyDivide", asUtility=True, name="proc_propMult")
    cmds.connectAttr(f"{prop_ramp}.outColor", f"{prop_mult}.input1")
    cmds.connectAttr(f"{prop_noise}.outColor", f"{prop_mult}.input2")

    prop_metal_r = cmds.shadingNode("ramp", asTexture=True, name="proc_propMetal")
    cmds.setAttr(f"{prop_metal_r}.type", 1)
    cmds.setAttr(f"{prop_metal_r}.interpolation", 0)
    cmds.setAttr(f"{prop_metal_r}.colorEntryList[0].position", 0.00)
    cmds.setAttr(f"{prop_metal_r}.colorEntryList[0].color", 0.85, 0.85, 0.85, type="double3")  # Steel
    cmds.setAttr(f"{prop_metal_r}.colorEntryList[1].position", 0.20)
    cmds.setAttr(f"{prop_metal_r}.colorEntryList[1].color", 0.0, 0.0, 0.0, type="double3")    # Ceramic
    cmds.setAttr(f"{prop_metal_r}.colorEntryList[2].position", 0.40)
    cmds.setAttr(f"{prop_metal_r}.colorEntryList[2].color", 0.22, 0.22, 0.22, type="double3")  # LPG painted metal
    cmds.setAttr(f"{prop_metal_r}.colorEntryList[3].position", 0.60)
    cmds.setAttr(f"{prop_metal_r}.colorEntryList[3].color", 0.0, 0.0, 0.0, type="double3")    # Plastic stools
    temp_nodes.extend([prop_ramp, prop_mult, prop_metal_r])

    props_albedo = _bake_shader_attr_to_png(f"{prop_mult}.output", groups["props_all"], f"{TEXTURE_DIR}/props_kitchen_albedo.png", 1024, 1024)
    props_metal = _bake_shader_attr_to_png(f"{prop_metal_r}.outColor", groups["props_all"], f"{TEXTURE_DIR}/props_kitchen_metalness.png", 512, 512)

    # 5. EmissiveDecals Atlas (1024x1024): Bake BOTH Albedo and selective Emission Mask via Maya convertSolidTx!
    decal_src, emit_src = _generate_decal_images(f"{TEXTURE_DIR}/_decal_source.png", f"{TEXTURE_DIR}/_decal_emit_source.png")
    uv_plane = cmds.polyPlane(name="decal_bake_plane", width=1.0, height=1.0, subdivisionsX=1, subdivisionsY=1, ch=False)[0]

    def _bake_2d_src(src_png: str, dst_png: str, node_name: str) -> str:
        fnode = cmds.shadingNode("file", asTexture=True, isColorManaged=True, name=node_name)
        p2d = cmds.shadingNode("place2dTexture", asUtility=True)
        cmds.connectAttr(f"{p2d}.outUV", f"{fnode}.uvCoord")
        cmds.setAttr(f"{fnode}.fileTextureName", src_png, type="string")
        out_p = _bake_shader_attr_to_png(f"{fnode}.outColor", [uv_plane], dst_png, 1024, 1024)
        temp_nodes.extend([fnode, p2d])
        return out_p

    decal_albedo = _bake_2d_src(decal_src, f"{TEXTURE_DIR}/decals_emissive_albedo.png", "proc_decalSrcFile")
    decal_emit = _bake_2d_src(emit_src, f"{TEXTURE_DIR}/decals_emission_mask.png", "proc_decalEmitFile")
    cmds.delete(uv_plane)
    for tmp_img in (decal_src, emit_src):
        if os.path.exists(tmp_img):
            os.remove(tmp_img)

    # 6. Glass Atlas (512x512): Subtle rain-streaked windshield & door glass
    glass_tex = _p3d_noise("proc_glass", (0.42, 0.45, 0.50), (0.24, 0.27, 0.32), (0.45, 0.85, 0.45))
    glass_albedo = _bake_shader_attr_to_png(f"{glass_tex}.outColor", groups["glass"], f"{TEXTURE_DIR}/glass_albedo.png", 512, 512)

    # 7. WetStreet Atlas (1024x1024): Slate-blue wet asphalt + broad glassy puddles + UV lane stripes!
    st_noise = _p3d_noise("proc_street", (0.30, 0.33, 0.40), (0.16, 0.18, 0.25), (2.6, 0.5, 2.6), ratio=0.50, depth_max=2)
    # Subtle worn white double road lines right along +X customer side (baked via pointWorldX -> convertSolidTx!)
    samp_sx = cmds.shadingNode("samplerInfo", asUtility=True, name="proc_streetSampX")
    rng_sx = cmds.shadingNode("setRange", asUtility=True, name="proc_streetRangeX")
    cmds.setAttr(f"{rng_sx}.oldMinX", 1.76)
    cmds.setAttr(f"{rng_sx}.oldMaxX", 2.08)
    cmds.setAttr(f"{rng_sx}.minX", 0.0)
    cmds.setAttr(f"{rng_sx}.maxX", 1.0)
    cmds.connectAttr(f"{samp_sx}.pointWorldX", f"{rng_sx}.valueX")

    line_ramp = cmds.shadingNode("ramp", asTexture=True, name="proc_streetLines")
    cmds.setAttr(f"{line_ramp}.type", 1)
    for idx, (pos, col) in enumerate([
        (0.00, (0.0, 0.0, 0.0)),
        (0.10, (0.0, 0.0, 0.0)),
        (0.22, (0.46, 0.48, 0.52)),
        (0.36, (0.0, 0.0, 0.0)),
        (0.64, (0.0, 0.0, 0.0)),
        (0.78, (0.46, 0.48, 0.52)),
        (0.90, (0.0, 0.0, 0.0)),
        (1.00, (0.0, 0.0, 0.0)),
    ]):
        cmds.setAttr(f"{line_ramp}.colorEntryList[{idx}].position", pos)
        cmds.setAttr(f"{line_ramp}.colorEntryList[{idx}].color", col[0], col[1], col[2], type="double3")
    cmds.connectAttr(f"{rng_sx}.outValueX", f"{line_ramp}.uCoord")
    st_plus = cmds.shadingNode("plusMinusAverage", asUtility=True, name="proc_streetPlusLine")
    cmds.connectAttr(f"{st_noise}.outColor", f"{st_plus}.input3D[0]")
    cmds.connectAttr(f"{line_ramp}.outColor", f"{st_plus}.input3D[1]")
    temp_nodes.extend([samp_sx, rng_sx])

    puddle_ramp = cmds.shadingNode("ramp", asTexture=True, name="proc_puddleRough")
    cmds.setAttr(f"{puddle_ramp}.colorEntryList[0].position", 0.0)
    cmds.setAttr(f"{puddle_ramp}.colorEntryList[0].color", 0.02, 0.02, 0.02, type="double3")  # glassy mirror puddle
    cmds.setAttr(f"{puddle_ramp}.colorEntryList[1].position", 0.48)
    cmds.setAttr(f"{puddle_ramp}.colorEntryList[1].color", 0.08, 0.08, 0.08, type="double3")
    cmds.setAttr(f"{puddle_ramp}.colorEntryList[2].position", 0.70)
    cmds.setAttr(f"{puddle_ramp}.colorEntryList[2].color", 0.54, 0.54, 0.54, type="double3")  # damp rough asphalt
    cmds.connectAttr(f"{st_noise}.outAlpha", f"{puddle_ramp}.vCoord")
    temp_nodes.extend([line_ramp, st_plus, puddle_ramp])

    street_albedo = _bake_shader_attr_to_png(f"{st_plus}.output3D", groups["street"], f"{TEXTURE_DIR}/street_albedo.png", 1024, 1024)
    street_rough = _bake_shader_attr_to_png(f"{puddle_ramp}.outColor", groups["street"], f"{TEXTURE_DIR}/street_roughness.png", 1024, 1024)
    street_bump = _bake_shader_attr_to_png(f"{st_noise}.outColor", groups["street"], f"{TEXTURE_DIR}/street_bump.png", 1024, 1024)

    # 8. Night Urban Sky Backdrop Atlas (512x512): Deep moody indigo -> twilight violet
    sky_ramp = cmds.shadingNode("ramp", asTexture=True, name="proc_nightSky")
    cmds.setAttr(f"{sky_ramp}.type", 0)
    cmds.setAttr(f"{sky_ramp}.colorEntryList[0].position", 0.0)
    cmds.setAttr(f"{sky_ramp}.colorEntryList[0].color", 0.14, 0.16, 0.28, type="double3")  # twilight alley horizon
    cmds.setAttr(f"{sky_ramp}.colorEntryList[1].position", 0.45)
    cmds.setAttr(f"{sky_ramp}.colorEntryList[1].color", 0.22, 0.22, 0.38, type="double3")  # cool midnight blue-violet
    cmds.setAttr(f"{sky_ramp}.colorEntryList[2].position", 0.90)
    cmds.setAttr(f"{sky_ramp}.colorEntryList[2].color", 0.10, 0.12, 0.22, type="double3")  # upper night zenith
    temp_nodes.append(sky_ramp)
    sky_albedo = _bake_shader_attr_to_png(f"{sky_ramp}.outColor", groups["sky"], f"{TEXTURE_DIR}/night_sky_albedo.png", 512, 512)

    # Clean up temporary procedural bake nodes so final Maya scene uses ONLY lightweight baked file textures!
    for tn in temp_nodes:
        if cmds.objExists(tn):
            cmds.delete(tn)

    # Build clean baked standardSurface shading groups (100% driven by Maya-baked PNGs!)
    sgs = {
        "body": _create_baked_material("TruckBody_BakedMAT", body_albedo, roughness_path=body_rough, bump_path=body_bump, metalness=0.10, bump_depth=0.004),
        "trim_all": _create_baked_material("ChassisTrim_BakedMAT", trim_albedo, roughness_path=trim_rough, metalness=0.22, roughness_val=0.45),
        "wood_all": _create_baked_material("WoodNoren_BakedMAT", wood_albedo, metalness=0.0, roughness_val=0.66),
        "props_all": _create_baked_material("PropsAndStools_BakedMAT", props_albedo, metalness_path=props_metal, roughness_val=0.35),
        "decals": _create_baked_material("EmissiveDecals_BakedMAT", decal_albedo, emission_path=decal_emit, emission_weight=1.20, roughness_val=0.35),
        "glass": _create_baked_material("CabGlass_BakedMAT", glass_albedo, roughness_val=0.08, transmission=0.65),
        "street": _create_baked_material("WetStreet_BakedMAT", street_albedo, roughness_path=street_rough, bump_path=street_bump, roughness_val=0.22, bump_depth=0.008),
        "sky": _create_baked_material("NightSky_BakedMAT", sky_albedo, emission_path=sky_albedo, emission_weight=0.85, roughness_val=1.0),
    }
    return sgs


def setup_lightweight_lighting() -> str:
    """Set up lightweight 5-light night-street rig matching reference cool/warm mood without heavy GI."""
    light_grp = cmds.group(empty=True, name="Lighting_GRP")

    # 1. Cool blue-slate moonlight directional key/rim shining from (+X, +Y, +Z) onto serving side & cab nose
    d_sh = cmds.directionalLight(intensity=1.35, rgb=(0.64, 0.78, 1.0))
    d_tr = cmds.listRelatives(d_sh, parent=True)[0]
    cmds.rename(d_tr, "night_moon_DIR")
    cmds.setAttr("night_moon_DIR.rotate", -32.0, 38.0, 0.0)
    cmds.parent("night_moon_DIR", light_grp)

    # 2. Cool magenta/blue city neon rim fill shining from (-X, +Y, +Z) onto closed cargo wall & ladder (VIEW 04!)
    r_sh = cmds.directionalLight(intensity=1.15, rgb=(0.74, 0.64, 1.0))
    r_tr = cmds.listRelatives(r_sh, parent=True)[0]
    cmds.rename(r_tr, "city_neonRim_DIR")
    cmds.setAttr("city_neonRim_DIR.rotate", -28.0, -50.0, 0.0)
    cmds.parent("city_neonRim_DIR", light_grp)

    # 3. Warm golden stall interior spotLight shining onto pots, noren, serving ledge, stools & wet street
    sp_sh = cmds.spotLight(intensity=2.1, rgb=(1.0, 0.72, 0.34), coneAngle=135.0, penumbra=45.0)
    cmds.setAttr(f"{sp_sh}.decayRate", 0)
    if cmds.attributeQuery("dmapResolution", node=sp_sh, exists=True):
        cmds.setAttr(f"{sp_sh}.dmapResolution", 2048)
        cmds.setAttr(f"{sp_sh}.dmapFilterSize", 6)
    sp_tr = cmds.listRelatives(sp_sh, parent=True)[0]
    cmds.rename(sp_tr, "stall_overhead_SPT")
    cmds.setAttr("stall_overhead_SPT.translate", 0.25, 2.28, -0.78)
    cmds.setAttr("stall_overhead_SPT.rotate", -56.0, 90.0, 0.0)
    cmds.parent("stall_overhead_SPT", light_grp)

    # 4. Warm golden interior fill pointLight illuminating -X pots, shelves, rear window & noren back
    p_in = cmds.pointLight(intensity=1.45, rgb=(1.0, 0.68, 0.32))
    cmds.setAttr(f"{p_in}.decayRate", 0)
    if cmds.attributeQuery("useDepthMapShadows", node=p_in, exists=True):
        cmds.setAttr(f"{p_in}.useDepthMapShadows", 0)
    p_in_tr = cmds.listRelatives(p_in, parent=True)[0]
    cmds.rename(p_in_tr, "stall_interior_PNT")
    cmds.setAttr("stall_interior_PNT.translate", -0.05, 1.75, -0.82)
    cmds.parent("stall_interior_PNT", light_grp)

    # 5. Warm orange lantern bounce light near +X serving side & wet asphalt puddles around stools
    p_lan = cmds.pointLight(intensity=1.45, rgb=(1.0, 0.56, 0.22))
    cmds.setAttr(f"{p_lan}.decayRate", 0)
    p_lan_tr = cmds.listRelatives(p_lan, parent=True)[0]
    cmds.rename(p_lan_tr, "stall_lanternBounce_PNT")
    cmds.setAttr("stall_lanternBounce_PNT.translate", 1.55, 0.85, -0.78)
    cmds.parent("stall_lanternBounce_PNT", light_grp)

    # 6. Soft cool ambient fill so shadow side (-X closed cargo wall & road) remain readable & textured
    amb = cmds.ambientLight(intensity=0.58, ambientShade=0.25, rgb=(0.56, 0.66, 0.88))
    amb_tr = cmds.listRelatives(amb, parent=True)[0]
    cmds.rename(amb_tr, "night_ambient_AMB")
    cmds.parent("night_ambient_AMB", light_grp)

    return light_grp


def build_and_bake(clear_scene: bool = True) -> str:
    """Build low/mid-poly ramen truck, unwrap UVs, bake textures in Maya, and set up lightweight lights."""
    if clear_scene:
        cmds.file(new=True, force=True)

    cmds.currentUnit(linear="m")
    root = cmds.group(empty=True, name="RamenTruck_GRP")

    cab_g = _build_cab(root)
    chas_g = _build_chassis_and_wheels(root)
    box_g = _build_kitchen_box_and_awnings(root)
    prop_g = _build_props_and_interior(root)
    street_meshes, sky_meshes = _build_environment(None)

    all_trim = cab_g["trim"] + chas_g["trim"] + box_g["trim"] + prop_g["trim"]

    # Partition trim/props cleanly into U-strips so 100% of truck/prop surfaces use baked Maya textures!
    trim_base = [
        m for m in all_trim
        if not any(k in m for k in ("_rim", "chimney", "stove_grate", "pot_", "chopstickCup", "bowl_", "stackBowl", "lpg_tank", "lpg_dome", "stool_"))
    ]
    trim_rims = [m for m in all_trim if any(k in m for k in ("_rim", "chimney", "stove_grate"))]
    prop_steel = [m for m in all_trim if any(k in m for k in ("pot_", "chopstickCup"))]
    prop_bowls = [m for m in all_trim if any(k in m for k in ("bowl_", "stackBowl"))]
    prop_lpg = [m for m in all_trim if any(k in m for k in ("lpg_tank", "lpg_dome"))]
    prop_stool0 = [m for m in all_trim if "stool_0" in m]
    prop_stool1 = [m for m in all_trim if "stool_1" in m]
    prop_stool2 = [m for m in all_trim if "stool_2" in m]
    prop_stool3 = [m for m in all_trim if ("stool_3" in m or "stool_4" in m)]

    wood_counter = [m for m in prop_g["wood"] if "noren" not in m and "soup" not in m]
    wood_noren = [m for m in prop_g["wood"] if "noren" in m or "soup" in m]

    groups = {
        "body": cab_g["body"] + box_g["body"],
        "trim_all": trim_base + trim_rims,
        "wood_all": wood_counter + wood_noren,
        "props_all": prop_steel + prop_bowls + prop_lpg + prop_stool0 + prop_stool1 + prop_stool2 + prop_stool3,
        "decals": cab_g["decals"] + box_g["decals"] + prop_g["decals"],
        "glass": cab_g["glass"],
        "street": street_meshes,
        "sky": sky_meshes,
    }

    # Unwrap & pack UVs cleanly (dedicated U-strips for trims/rims, wood/noren, and colored props!)
    _unwrap_and_pack_atlas(groups["body"])
    _pack_u_strips([(0.0, 0.60, trim_base), (0.60, 1.00, trim_rims)])
    _pack_u_strips([(0.0, 0.50, wood_counter), (0.50, 1.00, wood_noren)])
    _pack_u_strips([
        (0.00, 0.20, prop_steel),
        (0.20, 0.40, prop_bowls),
        (0.40, 0.60, prop_lpg),
        (0.60, 0.70, prop_stool0),
        (0.70, 0.80, prop_stool1),
        (0.80, 0.90, prop_stool2),
        (0.90, 1.00, prop_stool3),
    ])
    _assign_decal_uvs(groups["decals"])
    _unwrap_and_pack_atlas(groups["glass"])
    _unwrap_and_pack_atlas(groups["street"])
    _unwrap_and_pack_atlas(groups["sky"])

    # Bake textures inside Maya 2024 using convertSolidTx and assign 100% baked materials
    sgs = _build_and_bake_all_textures(groups)
    for key, sg in sgs.items():
        valid = [m for m in groups[key] if cmds.objExists(m)]
        if valid:
            cmds.sets(valid, edit=True, forceElement=sg)

    setup_lightweight_lighting()

    # Delete construction history across scene
    cmds.select(root, hierarchy=True)
    cmds.delete(constructionHistory=True)
    cmds.select(clear=True)

    truck_meshes = cmds.listRelatives(root, allDescendents=True, type="mesh", fullPath=True) or []
    total_faces = sum(int(cmds.polyEvaluate(m, face=True) or 0) for m in truck_meshes)
    total_verts = sum(int(cmds.polyEvaluate(m, vertex=True) or 0) for m in truck_meshes)
    print(f"Built {root}: meshes={len(truck_meshes)}, faces={total_faces}, vertices={total_verts}")
    return root


def save_scene(ma_path: str | None = None, mb_path: str | None = None) -> None:
    """Save the Maya 2024 scene with baked textures."""
    if ma_path:
        cmds.file(rename=ma_path)
        cmds.file(save=True, type="mayaAscii", force=True)
        print(f"Saved Maya ASCII: {ma_path}")
    if mb_path:
        cmds.file(rename=mb_path)
        cmds.file(save=True, type="mayaBinary", force=True)
        print(f"Saved Maya Binary: {mb_path}")


if __name__ == "__main__":
    import maya.standalone

    try:
        maya.standalone.initialize(name="python")
    except RuntimeError:
        pass
    build_and_bake()
    save_scene(
        ma_path=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scenes", "maya", "ramen_truck.ma"),
        mb_path=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scenes", "maya", "ramen_truck.mb"),
    )
