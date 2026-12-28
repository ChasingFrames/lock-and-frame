"""Print what is inside a GLB: nodes (and whether they carry a transform), meshes, bounds.

    python glbinfo.py model.glb

Use it to see which case of references/cad-modelling.md "The GLB carries transforms" applies.
"""
import json
import struct
import sys


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    data = open(sys.argv[1], "rb").read()
    n = struct.unpack("<I", data[12:16])[0]
    doc = json.loads(data[20 : 20 + n])
    acc = doc["accessors"]
    nodes = doc.get("nodes", [])
    moved = [nd for nd in nodes if any(k in nd for k in ("matrix", "translation", "rotation", "scale"))]
    print("generator:", doc["asset"].get("generator"), "| nodes:", len(nodes), "| with a transform:", len(moved), "| meshes:", len(doc["meshes"]))
    for i, nd in enumerate(nodes[:12]):
        t = {k: nd[k] for k in ("translation", "rotation", "scale") if k in nd}
        if "matrix" in nd:
            t["matrix"] = "yes"
        kids = len(nd.get("children", []))
        print("  node %d %-14s mesh=%s children=%d %s" % (i, nd.get("name"), nd.get("mesh"), kids, t or ""))
    if len(nodes) > 12:
        print("  ... %d more nodes" % (len(nodes) - 12))
    total = 0
    for i, m in enumerate(doc["meshes"]):
        tris = sum(acc[p["indices"]]["count"] // 3 for p in m["primitives"])
        total += tris
        pos = acc[m["primitives"][0]["attributes"]["POSITION"]]
        print("  mesh %d %-14s tris=%d min=%s max=%s" % (i, m.get("name"), tris, [round(v, 1) for v in pos["min"]], [round(v, 1) for v in pos["max"]]))
    print("triangles in mesh data:", total, "(shared meshes are counted once)")


if __name__ == "__main__":
    main()
