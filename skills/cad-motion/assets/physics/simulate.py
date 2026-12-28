"""Rigid-body bake for a cad-motion project.

Run headless from the project folder (or use the skill's scripts/bake.py, which finds
Blender and picks the next free bake name):

    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup ^
        --python blender/simulate.py -- --out assets/physics/bake-01.json

It reads blender/setup.json, builds every body from the same text-to-cad GLB part the scene
draws (raw vertices, read straight from the file, so collision shapes match what is seen),
lets everything settle, releases the held bodies with their velocity and spin, and records
the pose of every body on every simulated frame. It saves the Blender scene beside the bake
to open and play in Blender.

setup.json (centimetres, JS axes: Y up; every key but bodies is optional):

    {
      "fps": 1200, "lateFps": 240, "split": 0.3,   # frames/s stored, before and after split s
      "substeps": 8, "iterations": 40,
      "settle": 0.1,                                # s of settling before the release
      "duration": 2.0,                              # s simulated after the release
      "gravity": 981,
      "ground": { "y": 0, "size": 600, "friction": 0.55, "bounce": 0.3 },   # null: no ground
      "bodies": [
        { "name": "rook", "model": "assets/models/chess_set.glb", "part": "rook",
          "pos": [0, 3.1, 0],            # where the bounding-box centre starts
          "yaw": 0.4,                    # or "quat": [x, y, z, w]
          "type": "active",              # or "passive" (static collider)
          "shape": "CONVEX_HULL",        # MESH for concave colliders, BOX, SPHERE
          "density": 0.45, "mass": null, # g/cm^3; mass in g overrides density
          "friction": 0.5, "bounce": 0.35, "damping": [0.01, 0.05],
          "velocity": [0, 0, 0],         # cm/s at the release: holds the body still till then
          "spin": [0, 0, 0],             # rad/s about JS axes, also held till the release
          "hold": false }                # hold a body with no velocity (dropped from a height)
      ]
    }

A body with neither velocity, spin nor hold is free from the first frame and settles onto
whatever is under it; it starts LIFT cm higher so the collision margins do not overlap.

Units: 1 Blender unit = 1 cm. Blender is Z up; JS (x, y, z) = Blender (x, z, -y).
"""

import argparse
import json
import math
import os
import struct
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

C = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))  # Blender axes to JS axes (a rotation)
CT = C.transposed()
MARGIN = 0.02  # cm
LIFT = 0.03  # cm

WORLD = {"fps": 1200, "lateFps": 240, "split": 0.3, "substeps": 8, "iterations": 40, "settle": 0.1, "duration": 2.0, "gravity": 981.0}
GROUND = {"y": 0.0, "size": 600.0, "friction": 0.55, "bounce": 0.3}
BODY = {"type": "active", "shape": "CONVEX_HULL", "density": 0.45, "mass": None, "friction": 0.5, "bounce": 0.35, "damping": [0.01, 0.05]}


def js_to_bl(v):
    return Vector((v[0], -v[2], v[1]))


def quat_js_to_bl(q):
    r = Quaternion((q[3], q[0], q[1], q[2])).to_matrix()
    return (CT @ r @ C).to_quaternion()


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="bake file to write, relative to the project")
    ap.add_argument("--setup", default="blender/setup.json", help="setup file, relative to the project")
    ap.add_argument("--duration", type=float, default=None, help="override setup duration (s after the release)")
    return ap.parse_args(argv)


# ---- reading text-to-cad GLBs --------------------------------------------------------------
_glb = {}


def read_glb(rel):
    if rel in _glb:
        return _glb[rel]
    data = open(os.path.join(ROOT, rel), "rb").read()
    n = struct.unpack("<I", data[12:16])[0]
    gl = json.loads(data[20 : 20 + n])
    off = 20 + n
    blen = struct.unpack("<I", data[off : off + 4])[0]
    _glb[rel] = (gl, data[off + 8 : off + 8 + blen])
    return _glb[rel]


def read_part(rel, part):
    """One part's raw mesh: millimetres, Z up, node transforms ignored (as the scene does),
    scaled to centimetres. Names match the way the scene matches them: the whole name in any case, so shard_05 is
    shard_05; a name with no digits also matches by letters alone ("pawn" finds "pawn_3")."""
    gl, binary = read_glb(rel)
    sizes = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}
    comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def accessor(i):
        a = gl["accessors"][i]
        view = gl["bufferViews"][a["bufferView"]]
        fmt = sizes[a["componentType"]]
        k = comps[a["type"]]
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = view.get("byteStride", struct.calcsize(fmt) * k)
        return [struct.unpack_from("<" + fmt * k, binary, start + j * stride) for j in range(a["count"])]

    nodes = [n for n in gl.get("nodes", []) if "mesh" in n]
    if part:
        want = str(part).lower()
        found = [n for n in nodes if n.get("name", "").lower() == want]
        if not found and not any(ch.isdigit() for ch in want):
            letters = lambda s: "".join(ch for ch in s.lower() if ch.isalpha())
            found = [n for n in nodes if letters(n.get("name", "")) == letters(want)]
        nodes = found
    for node in nodes[:1]:
        verts, tris = [], []
        for prim in gl["meshes"][node["mesh"]]["primitives"]:
            base = len(verts)
            verts.extend((x * 0.1, y * 0.1, z * 0.1) for x, y, z in accessor(prim["attributes"]["POSITION"]))
            idx = [t[0] for t in accessor(prim["indices"])]
            tris.extend(tuple(base + i for i in idx[k : k + 3]) for k in range(0, len(idx), 3))
        return verts, tris
    names = sorted({nd.get("name", "") for nd in gl.get("nodes", []) if "mesh" in nd})
    raise SystemExit("%s has no part named %r. Parts: %s" % (rel, part, ", ".join(names[:40])))


# ---- building -------------------------------------------------------------------------------
def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def add_rigid(obj, spec, passive):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.rigidbody.object_add(type="PASSIVE" if passive else "ACTIVE")
    rb = obj.rigid_body
    rb.collision_shape = spec.get("shape", "CONVEX_HULL")
    rb.friction = spec["friction"]
    rb.restitution = spec["bounce"]
    rb.use_margin = True
    rb.collision_margin = MARGIN
    if not passive:
        rb.linear_damping, rb.angular_damping = spec["damping"]
        rb.use_deactivation = False
    return rb


def volume(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    v = abs(bm.calc_volume(signed=True))
    bm.free()
    return v


def linear_keys(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    act = ad.action
    curves = list(getattr(act, "fcurves", []) or [])
    if not curves and hasattr(act, "layers"):
        for layer in act.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    curves.extend(bag.fcurves)
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def build(setup, world):
    scn = bpy.context.scene
    fps = world["fps"]
    scn.render.fps = 120
    scn.render.fps_base = 120 / fps
    release = int(round(world["settle"] * fps)) + 1
    end = release + int(round(world["duration"] * fps)) + 1
    scn.frame_start, scn.frame_end = 1, end
    scn.unit_settings.system = "NONE"
    bpy.ops.rigidbody.world_add()
    rw = scn.rigidbody_world
    rw.substeps_per_frame = world["substeps"]
    rw.solver_iterations = world["iterations"]
    rw.use_split_impulse = True
    rw.point_cache.frame_start, rw.point_cache.frame_end = 1, end
    scn.gravity = (0, 0, -world["gravity"])

    ground = setup.get("ground", {})
    if ground is not None:
        g = dict(GROUND, **ground)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, g["y"] - 1.0))
        o = bpy.context.active_object
        o.name = "ground"
        o.scale = (g["size"], g["size"], 2.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        add_rigid(o, dict(g, shape="BOX"), passive=True)

    dt = 1.0 / fps
    bodies = []
    for i, raw in enumerate(setup["bodies"]):
        spec = dict(BODY, **raw)
        name = spec.get("name") or "body_%02d" % i
        verts, tris = read_part(spec["model"], spec.get("part"))
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], tris)
        me.validate()
        me.update()
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        # The origin is the bounding-box centre, as PhysicsBake.centre() makes it in the scene.
        lo = Vector((min(v[0] for v in verts), min(v[1] for v in verts), min(v[2] for v in verts)))
        hi = Vector((max(v[0] for v in verts), max(v[1] for v in verts), max(v[2] for v in verts)))
        me.transform(Matrix.Translation(-(lo + hi) / 2))

        passive = spec["type"] == "passive"
        vel = spec.get("velocity")
        spin = spec.get("spin")
        held = not passive and (vel is not None or spin is not None or spec.get("hold"))
        q = spec.get("quat")
        if q is None:
            y = spec.get("yaw", 0.0)
            q = [0.0, math.sin(y / 2), 0.0, math.cos(y / 2)]
        o.rotation_mode = "QUATERNION"
        q0 = quat_js_to_bl(q)
        p0 = js_to_bl(spec["pos"]) + Vector((0, 0, 0 if (held or passive) else LIFT))
        o.location = p0
        o.rotation_quaternion = q0

        rb = add_rigid(o, spec, passive)
        if not passive:
            rb.mass = spec["mass"] if spec.get("mass") else max(0.001, volume(o) * spec["density"])
        if held:
            v = js_to_bl(vel or [0, 0, 0])
            w = js_to_bl(spin or [0, 0, 0])
            for f, kin in ((release - 2, True), (release, True), (release + 1, False)):
                s = (f - release) * dt
                o.location = p0 + v * s
                o.rotation_quaternion = (Quaternion(w.normalized(), w.length * s) @ q0) if w.length > 0 else q0
                o.keyframe_insert("location", frame=f)
                o.keyframe_insert("rotation_quaternion", frame=f)
                rb.kinematic = kin
                rb.keyframe_insert("kinematic", frame=f)
            o.location = p0
            o.rotation_quaternion = q0
            linear_keys(o)
        bodies.append((o, spec, passive))
    return bodies, release


def pose(obj):
    m = obj.matrix_world
    p = m.translation
    q = (C @ m.to_3x3().normalized() @ CT).to_quaternion()
    return [p.x, p.z, -p.y, q.x, q.y, q.z, q.w]


def main():
    args = parse_args()
    with open(os.path.join(ROOT, args.setup), encoding="utf-8") as fh:
        setup = json.load(fh)
    world = {k: setup.get(k, v) for k, v in WORLD.items()}
    if args.duration is not None:
        world["duration"] = args.duration
    out = os.path.join(ROOT, args.out)
    if os.path.exists(out):
        raise SystemExit("refusing to overwrite " + out + ": pass a new --out name")

    clear_scene()
    bodies, release = build(setup, world)
    scn = bpy.context.scene
    fps = world["fps"]

    frames = [[] for _ in bodies]
    count = 0
    for f in range(scn.frame_start, scn.frame_end + 1):
        scn.frame_set(f)
        if f < release:
            continue
        for i, (o, _, _) in enumerate(bodies):
            frames[i].extend(pose(o))
        count += 1

    # Two segments: every frame up to split, then every (fps / lateFps)th frame; the second
    # starts on the first's last frame so there is no gap between them.
    step = max(1, int(round(fps / world["lateFps"])))
    n1 = min(count, int(round(world["split"] * fps)) + 1)
    keep = list(range(n1))
    late = list(range(n1 - 1, count, step)) if count > n1 else []
    if late and late[-1] != count - 1:
        late.append(count - 1)
    segments = [{"start": 0.0, "fps": fps, "offset": 0, "count": n1}]
    if late:
        segments.append({"start": (n1 - 1) / fps, "fps": fps / step, "offset": n1, "count": len(late)})

    def thin(fr):
        res = []
        for k in keep + late:
            res.extend(fr[k * 7 : k * 7 + 7])
        return [round(v, 4) for v in res]

    doc = {
        "source": "blender/simulate.py",
        "blender": bpy.app.version_string,
        "units": "cm, JS axes (y up); seconds since the release",
        "layout": "per stored frame: px, py, pz, qx, qy, qz, qw of the bounding-box centre",
        "world": world,
        "segments": segments,
        "bodies": [
            {
                "name": o.name,
                "model": spec["model"],
                "part": spec.get("part"),
                "static": passive,
                "frames": [round(v, 4) for v in fr[:7]] if passive else thin(fr),
            }
            for (o, spec, passive), fr in zip(bodies, frames)
        ],
    }
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, separators=(",", ":"))

    print("BAKE wrote %s: %d frames at %d fps after a %.2f s settle, %d bodies" % (args.out, count, fps, world["settle"], len(bodies)))
    for (o, spec, passive), fr in zip(bodies, frames):
        if passive:
            continue
        p0 = Vector(fr[0:3])
        first, top, far, last = None, 0.0, 0.0, 0
        for k in range(count):
            p = Vector(fr[k * 7 : k * 7 + 3])
            d = (p - p0).length
            if first is None and d > 0.05:
                first = k / fps
            top = max(top, p.y - p0.y)
            far = max(far, d)
            if k and math.dist(fr[(k - 1) * 7 : (k - 1) * 7 + 3], fr[k * 7 : k * 7 + 3]) * fps > 1.5:
                last = k
        moved = "moved at %.3f s" % first if first is not None else "never moved  "
        still = " STILL MOVING at the end" if last >= count - 1 else ""
        print("BAKE %-14s %s, travelled %6.1f cm, rose %5.1f cm, settled at %.3f s%s" % (o.name, moved, far, top, last / fps, still))

    blend = os.path.splitext(out)[0] + ".blend"
    if not os.path.exists(blend):
        bpy.ops.wm.save_as_mainfile(filepath=blend.replace("\\", "/"))
        print("BAKE saved scene " + blend)


main()
