<div align="center">

# Japanese Kei-Truck Ramen Food Stand — 3D Model

*A stylized late-night Japanese Kei ramen food truck with glowing chochin lanterns, kitchen interior, seating stools, and custom PBR decals — built in both **Blender** and **Autodesk Maya 2024** via MCP-assisted AI workflows.*

<img src="renders/kei_ramen_truck_4view.png" width="90%" alt="Japanese Kei Ramen Food Truck 4-View Render">

![Blender](https://img.shields.io/badge/Blender-5.x-F5792A?logo=blender&logoColor=white)
![Autodesk Maya 2024](https://img.shields.io/badge/Autodesk%20Maya-2024-0696D7?logo=autodesk&logoColor=white)
![Workflow](https://img.shields.io/badge/Workflow-Blender%20%26%20Maya%20MCP-6E40C9)
![Formats](https://img.shields.io/badge/Formats-.blend%20%7C%20.glb%20%7C%20.ma%20%7C%20.mb-lightgrey)

</div>

---

## Overview

This repository collects both the **Blender** and **Autodesk Maya 2024** procedural builds of a **Japanese Kei-Truck Ramen Stand**, complete with a shared PBR texture library (`textures/`). Both versions were constructed through **AI-driven Model Context Protocol (MCP) servers**, translating a 4-view reference concept into a detailed real-time/mid-poly environment prop.

### Highlights
- **Blender Pipeline (`scripts/blender/`, `scenes/blender/`):** Built for Blender + EEVEE with lighting, hanging warm chochin lanterns, open serving awning, interior shelves/bowls/pots, stools, roof chimney, external AC unit, rear ladder, and draped cables — exported as `.blend` and `.glb`
- **Maya Pipeline (`scripts/maya/`, `scenes/maya/`):** Low/mid-poly Maya 2024 build (1 unit = 1 m, Y-up) with baked/shared PBR maps referenced cleanly via relative `textures/` paths
- **Shared Texture Maps (`textures/`):** Body albedo/bump/roughness, chassis trim, kitchen props, wood/noren, emissive decals, street asphalt, and night sky maps

---

## Render Showcase

![Kei Ramen Truck 4-View](renders/kei_ramen_truck_4view.png)

*4-view EEVEE render: Front 3/4, Rear 3/4, Left Side Profile, and Opposite Rear 3/4.*

---

## Repository Structure

```text
kei-ramen-food-truck-3d/
├── renders/
│   └── kei_ramen_truck_4view.png   # 4-view Blender EEVEE showcase render
├── scenes/
│   ├── blender/
│   │   ├── kei_ramen_truck.blend   # Final Blender scene
│   │   └── kei_ramen_truck.glb     # Exported glTF 2.0 binary asset
│   └── maya/
│       ├── ramen_truck.ma          # Maya ASCII scene (relative texture paths)
│       └── ramen_truck.mb          # Maya Binary scene
├── scripts/
│   ├── blender/
│   │   └── build_kei_ramen_truck.py# Complete Blender procedural builder
│   └── maya/
│       └── build_ramen_truck.py    # Complete Maya 2024 procedural builder
├── textures/                       # Shared PBR texture maps (.png)
├── .gitignore
└── README.md
```

---

## Usage

### Blender
- Open [`scenes/blender/kei_ramen_truck.blend`](scenes/blender/kei_ramen_truck.blend) or import [`scenes/blender/kei_ramen_truck.glb`](scenes/blender/kei_ramen_truck.glb) directly into Unity, Unreal, Godot, or Three.js.
- To rebuild procedurally, execute [`scripts/blender/build_kei_ramen_truck.py`](scripts/blender/build_kei_ramen_truck.py) via Blender or a Blender MCP server.

### Autodesk Maya 2024
- Set Maya's project directory to this repository root and open [`scenes/maya/ramen_truck.ma`](scenes/maya/ramen_truck.ma) so relative `textures/` links resolve cleanly.
- To rebuild procedurally, run [`scripts/maya/build_ramen_truck.py`](scripts/maya/build_ramen_truck.py) inside Maya 2024 or via a Maya MCP server.

> **Note:** External 4-view reference images used during interactive MCP creation are not bundled in this repository. Arnold `.tx` mipmap caches and Blender `.blend1` backups are excluded via `.gitignore`.
