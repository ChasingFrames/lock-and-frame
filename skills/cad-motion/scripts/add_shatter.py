"""Adds a shattered object to blender/setup.json: one body per shard, all flying out from its centre.

    python add_shatter.py "path/to/<name>" --model assets/models/glass_shards.glb --at 0 2.8 0 --velocity 0 -40 0 --burst 250

The GLB holds one mesh per shard, named shard_00, shard_01, ..., each left where it sits in the whole object
(millimetres, Z up, as text-to-cad writes them). Positions here are centimetres, Y up.
"""
import argparse
import json
import math
import struct
import sys
from pathlib import Path


def shards(glb, prefix):
    """(name, centre of the shard's box from the object's centre, in cm Y up) for each shard."""
    data = glb.read_bytes()
    gl = json.loads(data[20 : 20 + struct.unpack("<I", data[12:16])[0]])
    out = []
    for node in gl.get("nodes", []):
        if "mesh" not in node or not node.get("name", "").startswith(prefix):
            continue
        boxes = [gl["accessors"][p["attributes"]["POSITION"]] for p in gl["meshes"][node["mesh"]]["primitives"]]
        lo = [min(b["min"][i] for b in boxes) for i in range(3)]
        hi = [max(b["max"][i] for b in boxes) for i in range(3)]
        x, y, z = [(lo[i] + hi[i]) * 0.05 for i in range(3)]
        out.append((node["name"], (x, z, -y)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--model", required=True, help="GLB inside the project")
    ap.add_argument("--prefix", default="shard_", help="shard node names start with this")
    ap.add_argument("--at", type=float, nargs=3, required=True, metavar=("X", "Y", "Z"), help="object's centre when it breaks")
    ap.add_argument("--velocity", type=float, nargs=3, default=[0, 0, 0], help="how the object was moving, cm/s")
    ap.add_argument("--burst", type=float, default=200.0, help="speed of the shards away from the centre, cm/s")
    a = ap.parse_args()
    root = Path(a.project)
    found = shards(root / a.model, a.prefix)
    if not found:
        sys.exit("%s has no meshes named %s*" % (a.model, a.prefix))
    path = root / "blender" / "setup.json"
    setup = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"duration": 2.0, "bodies": []}
    setup["bodies"] = [b for b in setup.get("bodies", []) if not str(b.get("part", "")).startswith(a.prefix)]
    for name, c in found:
        length = math.sqrt(sum(v * v for v in c)) or 1.0
        setup["bodies"].append({
            "name": name, "model": a.model.replace("\\", "/"), "part": name,
            "pos": [round(a.at[i] + c[i], 4) for i in range(3)],
            "velocity": [round(a.velocity[i] + a.burst * c[i] / length, 2) for i in range(3)],
            "density": 2.5, "friction": 0.4, "bounce": 0.3, "damping": [0.05, 0.1],
        })
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(setup, indent=1) + "\n", encoding="utf-8")
    print("%d shards added to %s" % (len(found), path))


if __name__ == "__main__":
    main()
