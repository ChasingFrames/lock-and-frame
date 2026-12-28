"""Add a Blender rigid-body bake to a cad-motion project.

    python add_physics.py "path/to/<name>" --model assets/models/chess_set.glb --parts rook,king,pawn

Copies the skill's blender/simulate.py into the project, and assets/physics-playback.js when
it is missing, and writes a first blender/setup.json with one body per part: standing in a
row on the ground, the first one held up, tipped and thrown into the others so the first bake
shows something. Edit setup.json to stage the real shot, then bake with scripts/bake.py.
Existing files are left alone: nothing on D is ever overwritten.
"""
import argparse
import json
import math
import os
import shutil
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def part_sizes(glb, parts):
    """Bounding-box height (cm, scene Y) of each named part, from the raw mesh data."""
    data = open(glb, "rb").read()
    n = struct.unpack("<I", data[12:16])[0]
    gl = json.loads(data[20 : 20 + n])
    letters = lambda s: "".join(ch for ch in str(s).lower() if ch.isalpha())
    out = {}
    for want in parts:
        nodes = [n for n in gl.get("nodes", []) if "mesh" in n]
        found = [n for n in nodes if n.get("name", "").lower() == want.lower()]
        if not found and not any(ch.isdigit() for ch in want):
            found = [n for n in nodes if letters(n.get("name", "")) == letters(want)]
        for node in found[:1]:
                acc = gl["accessors"][gl["meshes"][node["mesh"]]["primitives"][0]["attributes"]["POSITION"]]
                lo, hi = acc["min"], acc["max"]
                out[want] = {"height": (hi[2] - lo[2]) * 0.1, "width": max(hi[0] - lo[0], hi[1] - lo[1]) * 0.1}
                break
        else:
            names = sorted({nd.get("name", "") for nd in gl.get("nodes", []) if "mesh" in nd})
            sys.exit("%s has no part named %r. Parts: %s" % (glb, want, ", ".join(names[:40])))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--model", required=True, help="GLB inside the project, e.g. assets/models/chess_set.glb")
    ap.add_argument("--parts", required=True, help="comma-separated part names, e.g. rook,king,pawn")
    a = ap.parse_args()
    root = os.path.abspath(a.project)
    glb = os.path.join(root, a.model)
    if not os.path.isfile(glb):
        sys.exit("no GLB at " + glb)
    parts = [p.strip() for p in a.parts.split(",") if p.strip()]
    sizes = part_sizes(glb, parts)

    for src, dst in (
        (os.path.join(SKILL, "assets", "physics", "simulate.py"), os.path.join(root, "blender", "simulate.py")),
        (os.path.join(SKILL, "assets", "starter", "assets", "physics-playback.js"), os.path.join(root, "assets", "physics-playback.js")),
    ):
        if os.path.exists(dst):
            print("kept   ", os.path.relpath(dst, root), "(already there, not touched)")
        else:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            print("added  ", os.path.relpath(dst, root))
    os.makedirs(os.path.join(root, "assets", "physics"), exist_ok=True)

    setup_path = os.path.join(root, "blender", "setup.json")
    if os.path.exists(setup_path):
        print("kept    blender/setup.json (already there, not touched)")
        return
    gap = max(s["width"] for s in sizes.values()) * 1.6
    bodies = []
    x = 0.0
    for i, p in enumerate(parts):
        h = sizes[p]["height"]
        body = {"name": "%s_%02d" % ("".join(ch for ch in p.lower() if ch.isalnum()), i), "model": a.model.replace("\\", "/"), "part": p, "pos": [round(x, 3), round(h / 2, 3), 0], "yaw": 0}
        if i == 0:
            # held just off the ground, tipped towards the row and thrown along +X into it
            body.update(pos=[round(x, 3), round(h / 2 + h * 0.15, 3), 0], quat=[0, 0, round(-math.sin(0.12), 4), round(math.cos(0.12), 4)], velocity=[120, 20, 0], spin=[0, 0, -5])
            body.pop("yaw")
        bodies.append(body)
        x += gap
    setup = {
        "note": "cm, JS axes (y up). See the docstring at the top of blender/simulate.py for every key.",
        "fps": 1200,
        "lateFps": 240,
        "split": 0.3,
        "substeps": 8,
        "iterations": 40,
        "settle": 0.1,
        "duration": 2.0,
        "gravity": 981,
        "ground": {"y": 0, "size": 600, "friction": 0.55, "bounce": 0.3},
        "bodies": bodies,
    }
    with open(setup_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(setup, indent=2) + "\n")
    print("added   blender/setup.json (%d bodies: %s)" % (len(bodies), ", ".join(b["name"] for b in bodies)))
    print("next    python bake.py \"%s\"   then set CFG.physics in the scene to the bake it writes" % root)


if __name__ == "__main__":
    main()
