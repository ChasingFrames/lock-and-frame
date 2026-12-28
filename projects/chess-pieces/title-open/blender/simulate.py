"""Rigid-body simulation of the glass ball shattering on the chess board, for version 5.

Run headless from the project folder:

    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup ^
        --python blender/simulate.py -- --out assets/physics/bake-01.json

It reads blender/setup.json (where every piece stands and where every shard sits and is
aimed, exported from the scene by physicsSetup()), the same GLB meshes the scene draws
(assets/models, from text-to-cad, read vertex for vertex so the shapes match), simulates from the instant the ball breaks, and writes the pose of every piece
and shard on every simulated frame. It also saves the Blender scene beside the bake, to open
in Blender (or through the Blender MCP) and play.

Units: 1 Blender unit = 1 cm, gravity 981 cm/s^2. Blender is Z up; the scene file uses the
JS convention (Y up), so positions and rotations are converted on the way out:
    JS (x, y, z) = Blender (x, z, -y)
"""

import argparse
import json
import math
import os
import random
import struct
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# ---- settings ------------------------------------------------------------------------------
FPS = 1200  # simulated frames per second
SPLIT = 0.3  # s after the break: frames are stored at FPS before this, at LATE_FPS after
LATE_FPS = 240
SUBSTEPS = 8  # physics steps per frame: 9,600 Hz
ITERATIONS = 40
DURATION = 0.2  # default seconds of real time after the break; --duration runs it until things settle
IMPACT_FRAME = 121  # the frame the ball breaks on: a tenth of a second for the set to settle first
SHRINK = 0.97  # shards are drawn back from each other a little so they do not start interpenetrating

DENSITY = {"glass": 2.5, "piece": 0.45}  # g/cm^3: glass, and a hollow plastic chess set
FRICTION = {"glass": 0.35, "piece": 0.5, "board": 0.55}
BOUNCE = {"glass": 0.25, "piece": 0.35, "board": 0.3}
MARGIN = 0.02  # cm
# Damping stands in for rolling resistance, which Blender's solver does not model: without it a
# toppled piece rolls across the table like a can. (linear, angular) per second.
DAMPING = {"glass": (0.01, 0.05), "piece": (0.01, 0.05)}
LIFT = 0.03  # cm: pieces start this far above the board, clear of the collision margin, and settle

C = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))  # Blender axes to JS axes
CT = C.transposed()


def js_to_bl(v):
    return Vector((v[0], -v[2], v[1]))


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="bake file to write, relative to the project")
    ap.add_argument("--hero-boost", type=float, default=1.0, help="mass multiplier for the shard aimed at the king")
    ap.add_argument("--glass-density", type=float, default=DENSITY["glass"], help="g/cm^3 for the shards")
    ap.add_argument(
        "--lift",
        action="store_true",
        help="re-aim: each piece is hit by a shard from low in the ball, still rising when it strikes, "
        "so the hit carries the piece up as well as out",
    )
    ap.add_argument(
        "--thump",
        type=float,
        default=0.0,
        help="cm: the board's squares jump this far where the ball lands, less further out, "
        "as a table does when it is struck (0 = a solid board)",
    )
    ap.add_argument("--thump-reach", type=float, default=25.0, help="cm: distance over which the jump falls to about a third")
    ap.add_argument("--hero-thump", type=float, default=None, help="cm: the jump of the king's own square (default: as the shock gives it)")
    ap.add_argument("--hero-speed", type=float, default=330.0, help="cm/s: the speed of the shard that strikes the king (with --lift)")
    ap.add_argument("--duration", type=float, default=DURATION, help="seconds of real time to simulate after the break")
    ap.add_argument("--piece-damping", type=float, nargs=2, default=None, metavar=("LIN", "ANG"), help="linear and angular damping for pieces")
    ap.add_argument("--glass-damping", type=float, nargs=2, default=None, metavar=("LIN", "ANG"), help="linear and angular damping for shards")
    ap.add_argument("--table-friction", type=float, default=None, help="friction of the board and table")
    ap.add_argument("--shard-speed", type=float, nargs=2, default=(260.0, 420.0), metavar=("MIN", "MAX"), help="cm/s range for re-aimed shards (with --lift)")
    ap.add_argument("--near", type=float, default=60.0, help="cm: only objects ending within this distance of the board count for settling")
    ap.add_argument("--seed", type=int, default=20261111)
    return ap.parse_args(argv)


# ---- the film's clock ---------------------------------------------------------------------------
# The scene ramps from x8 to x40 slow motion across the break (see TAU in scatter-scene.js).
# Here only to say when things happen, in seconds of the finished film.
FILM = {"slowmo": 0.025, "hitAt": 0.75, "rateIn": 0.12, "rampFrom": 0.45, "rampTo": 0.95,
        "outFrom": 5.4, "outTo": 6.6, "rateOut": 0.6, "duration": 9.5}


def film_time(tau):
    def smooth(a, b, v):
        u = min(1.0, max(0.0, (v - a) / (b - a)))
        return u * u * (3 - 2 * u)

    def rate(t):
        return (
            FILM["slowmo"]
            + (FILM["rateIn"] - FILM["slowmo"]) * (1 - smooth(FILM["rampFrom"], FILM["rampTo"], t))
            + (FILM["rateOut"] - FILM["slowmo"]) * smooth(FILM["outFrom"], FILM["outTo"], t)
        )

    n = 8000
    dt = FILM["duration"] / n
    acc = [0.0]
    for i in range(n):
        acc.append(acc[-1] + 0.5 * (rate(i * dt) + rate((i + 1) * dt)) * dt)
    hit = acc[int(round(FILM["hitAt"] / dt))]
    for i, a in enumerate(acc):
        if a - hit >= tau:
            return i * dt
    return FILM["duration"]


# ---- aiming for lift --------------------------------------------------------------------------
G = 981.0


def lift_aims(setup, piece_heights, seed, hero_speed=330.0, speeds=(260.0, 420.0)):
    """One shard per piece, nearest pieces first, each taken from as low in the ball as the
    direction allows and aimed to strike about 45% up the piece while still rising.

    Returns {shard index: (velocity in JS axes, target piece index)}.
    """
    rng = random.Random(seed)
    impact = setup["impact"]
    shards = setup["shards"]
    pieces = setup["pieces"]
    taken = set()
    aims = {}

    def azimuth(x, z):
        return math.atan2(z - impact[1], x - impact[0])

    order = sorted(range(len(pieces)), key=lambda i: math.hypot(pieces[i]["x0"] - impact[0], pieces[i]["z0"] - impact[1]))
    for i in order:
        pc = pieces[i]
        want = azimuth(pc["x0"], pc["z0"])
        best, best_score = None, 1e9
        for k, sh in enumerate(shards):
            if k in taken:
                continue
            a = math.atan2(sh["off"][2], sh["off"][0])
            da = abs((a - want + math.pi) % (2 * math.pi) - math.pi)
            flat = math.hypot(sh["off"][0], sh["off"][2])
            if flat < 0.3:
                da = 0.9  # a shard on the axis faces everywhere a little
            score = da * 3.0 + sh["start"][1] * 0.45  # face the piece, and come from low
            if score < best_score:
                best, best_score = k, score
        taken.add(best)
        sh = shards[best]
        h = piece_heights[pc["type"]]
        target_y = 0.45 * h
        dx = pc["x0"] - sh["start"][0]
        dz = pc["z0"] - sh["start"][2]
        reach = max(0.5, math.hypot(dx, dz) - 1.2)
        speed = hero_speed if pc.get("hero") else rng.uniform(speeds[0], speeds[1])
        speed = max(speed, reach / 0.12)  # every piece is struck well inside the shot
        tt = reach / speed
        vy = (target_y - sh["start"][1] + 0.5 * G * tt * tt) / tt
        ux, uz = dx / math.hypot(dx, dz), dz / math.hypot(dx, dz)
        aims[best] = ((ux * speed, vy, uz * speed), i, vy - G * tt)
    return aims


# ---- scene -----------------------------------------------------------------------------------
def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def read_glb(name):
    """Every mesh in a text-to-cad GLB, as (node name, vertices, triangles).

    The vertices are the file's raw positions (millimetres, Z up), the same data the scene
    reads with GLTFLoader, scaled to centimetres. Node transforms are ignored, as the scene
    ignores them.
    """
    path = os.path.join(ROOT, "assets", "models", name + ".glb")
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[12:16])[0]
    gl = json.loads(data[20 : 20 + n])
    off = 20 + n
    blen = struct.unpack("<I", data[off : off + 4])[0]
    binary = data[off + 8 : off + 8 + blen]
    sizes = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}
    comps = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def accessor(i):
        a = gl["accessors"][i]
        view = gl["bufferViews"][a["bufferView"]]
        fmt = sizes[a["componentType"]]
        k = comps[a["type"]]
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        width = struct.calcsize(fmt) * k
        stride = view.get("byteStride", width)
        out = []
        for j in range(a["count"]):
            out.append(struct.unpack_from("<" + fmt * k, binary, start + j * stride))
        return out

    meshes = []
    for node in gl["nodes"]:
        if "mesh" not in node:
            continue
        for prim in gl["meshes"][node["mesh"]]["primitives"]:
            verts = [(x * 0.1, y * 0.1, z * 0.1) for x, y, z in accessor(prim["attributes"]["POSITION"])]
            idx = [t[0] for t in accessor(prim["indices"])]
            tris = [tuple(idx[k : k + 3]) for k in range(0, len(idx), 3)]
            meshes.append((node.get("name", ""), verts, tris))
    return meshes


def mesh_object(name, verts, tris):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], tris)
    me.validate()
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def volume(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    v = abs(bm.calc_volume(signed=True))
    bm.free()
    return v


def add_rigid(obj, kind, passive=False, mass=None, shape="CONVEX_HULL"):
    bpy.context.view_layer.objects.active = obj
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.ops.rigidbody.object_add(type="PASSIVE" if passive else "ACTIVE")
    rb = obj.rigid_body
    rb.collision_shape = shape
    rb.friction = FRICTION[kind]
    rb.restitution = BOUNCE[kind]
    rb.use_margin = True
    rb.collision_margin = MARGIN
    if not passive:
        rb.mass = mass
        rb.linear_damping, rb.angular_damping = DAMPING.get(kind, (0.01, 0.05))
        rb.use_deactivation = False
    return rb


def box(name, size, centre):
    bpy.ops.mesh.primitive_cube_add(size=1, location=centre)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return o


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


# ---- build --------------------------------------------------------------------------------------
def build(setup, args):
    hero_boost = args.hero_boost
    scn = bpy.context.scene
    scn.render.fps = 120
    scn.render.fps_base = 120 / FPS
    end = IMPACT_FRAME + int(round(args.duration * FPS)) + 1
    scn.frame_start = 1
    scn.frame_end = end
    scn.unit_settings.system = "NONE"

    bpy.ops.rigidbody.world_add()
    world = scn.rigidbody_world
    world.substeps_per_frame = SUBSTEPS
    world.solver_iterations = ITERATIONS
    world.use_split_impulse = True
    world.point_cache.frame_start = 1
    world.point_cache.frame_end = end
    scn.gravity = (0, 0, -981)

    hero = next((p for p in setup["pieces"] if p.get("hero")), None)

    # The board, its plinth and the table, as in the scene file. With a thump, the board is its
    # 64 squares, each keyed to jump and drop back as the shock of the impact passes under it.
    thumps = []
    if args.thump > 0:
        sq = 5.5
        impact = setup["impact"]
        for i in range(8):
            for j in range(8):
                xj, zj = (i - 3.5) * sq, (j - 3.5) * sq
                o = box("square_%d%d" % (i, j), (sq - 0.07, sq - 0.07, 0.4), js_to_bl((xj, -0.2, zj)))
                add_rigid(o, "board", passive=True, shape="BOX")
                d = math.hypot(xj - impact[0], zj - impact[1])
                lift = args.thump * math.exp(-d / args.thump_reach)
                on_king = hero is not None and abs(xj - hero["x0"]) < 0.1 and abs(zj - hero["z0"]) < 0.1
                if on_king and args.hero_thump is not None:
                    lift = args.hero_thump  # the one nudge: the king's square kicks a little harder
                start = IMPACT_FRAME + d / 3000.0 * FPS  # the shock crosses the board at 30 m/s
                rb = o.rigid_body
                rb.kinematic = True
                base = o.location.copy()
                for f, dz in ((start, 0.0), (start + 2, lift), (start + 6, 0.0)):
                    o.location = base + Vector((0, 0, dz))
                    o.keyframe_insert("location", frame=f)
                o.location = base
                linear_keys(o)
                thumps.append((o, d, lift))
        print("BAKE thump: squares jump %.3f cm at the impact, %.3f cm at the far corner" % (max(t[2] for t in thumps), min(t[2] for t in thumps)))
    else:
        add_rigid(box("board", (44, 44, 0.4), (0, 0, -0.2)), "board", passive=True, shape="BOX")
    add_rigid(box("plinth", (48.4, 48.4, 1.1), (0, 0, -0.75)), "board", passive=True, shape="BOX")
    add_rigid(box("table", (600, 600, 2), (0, 0, -2.3)), "board", passive=True, shape="BOX")

    # One template per piece type, its origin at the scene's pivot: 40% of its height.
    templates = {}
    for nm, verts, tris in read_glb("chess_set"):
        kind = "".join(ch for ch in nm.lower() if ch.isalpha())
        if kind not in ("pawn", "rook", "knight", "bishop", "queen", "king") or kind in templates:
            continue
        t = mesh_object("template_" + kind, verts, tris)
        zs = [v.co.z for v in t.data.vertices]
        low, high = min(zs), max(zs)
        pivot = 0.4 * (high - low)
        t.data.transform(Matrix.Translation((0, 0, -(low + pivot))))
        templates[kind] = (t.data, pivot, volume(t), high - low)
        bpy.data.objects.remove(t, do_unlink=True)

    pieces = []
    for i, spec in enumerate(setup["pieces"]):
        mesh, pivot, vol, _ = templates[spec["type"]]
        o = bpy.data.objects.new("piece_%02d_%s" % (i, spec["type"]), mesh)
        bpy.context.collection.objects.link(o)
        o.location = js_to_bl((spec["x0"], pivot + LIFT, spec["z0"]))
        o.rotation_euler = (0, 0, spec["yaw"])  # a turn about JS +Y is a turn about Blender +Z
        add_rigid(o, "piece", mass=vol * DENSITY["piece"])
        pieces.append(o)

    if len(templates) != 6:
        raise RuntimeError("chess_set.glb is missing piece types: " + ", ".join(sorted(templates)))

    # The shards: one object per mesh in the GLB, centred, matched to the setup.
    parts = [mesh_object("shard_%02d" % k, v, t) for k, (_, v, t) in enumerate(read_glb("glass_shards"))]

    hero = next((p for p in setup["pieces"] if p.get("hero")), None)
    aims = {}
    if args.lift:
        aims = lift_aims(setup, {k: v[3] for k, v in templates.items()}, args.seed, args.hero_speed, tuple(args.shard_speed))
        rising = sum(1 for a in aims.values() if a[2] > 0)
        print("BAKE lift: %d shards re-aimed, %d of them still rising when they strike" % (len(aims), rising))
    used = set()
    shards = []
    for o in parts:
        corners = [Vector(c) for c in o.bound_box]
        centre = sum(corners, Vector()) / 8
        cj = C @ centre  # where it sat in the ball, in JS axes
        best, best_d = None, 1e9
        for k, s in enumerate(setup["shards"]):
            if k in used:
                continue
            d = (Vector(s["off"]) - cj).length
            if d < best_d:
                best, best_d = k, d
        if best is None or best_d > 0.05:
            raise RuntimeError("a shard did not match the setup (%.3f cm)" % best_d)
        used.add(best)
        spec = setup["shards"][best]

        o.data.transform(Matrix.Translation(-centre))
        o.data.transform(Matrix.Scale(SHRINK, 4))
        o.location = js_to_bl(spec["start"])
        mass = volume(o) * args.glass_density
        aim = aims.get(best)
        if aim is not None:
            spec = dict(spec, v=list(aim[0]), aimed=True)
            if setup["pieces"][aim[1]].get("hero"):
                mass *= hero_boost
        elif not args.lift and hero and spec.get("aimed") and hero_boost != 1.0:
            # The shard aimed at the king is the one whose path ends nearest him.
            v = Vector(spec["v"])
            to_king = Vector((hero["x0"] - spec["start"][0], 0, hero["z0"] - spec["start"][2]))
            flat = Vector((v.x, 0, v.z))
            if flat.length > 0 and to_king.length > 0 and flat.angle(to_king) < 0.06:
                mass *= hero_boost
        add_rigid(o, "glass", mass=mass)

        # Released from keyframed motion at the moment of impact: it leaves with spec.v.
        vel = js_to_bl(spec["v"])
        dt = 1.0 / FPS
        rb = o.rigid_body
        for f, kin in ((IMPACT_FRAME - 2, True), (IMPACT_FRAME, True), (IMPACT_FRAME + 1, False)):
            o.location = js_to_bl(spec["start"]) + vel * ((f - IMPACT_FRAME) * dt)
            o.keyframe_insert("location", frame=f)
            rb.kinematic = kin
            rb.keyframe_insert("kinematic", frame=f)
        linear_keys(o)
        shards.append((o, spec))

    return pieces, shards


# ---- run and record -------------------------------------------------------------------------
def pose(obj):
    m = obj.matrix_world
    p = m.translation
    r = C @ m.to_3x3().normalized() @ CT
    q = r.to_quaternion()
    return [p.x, p.z, -p.y, q.x, q.y, q.z, q.w]


def main():
    args = parse_args()
    if args.piece_damping:
        DAMPING["piece"] = tuple(args.piece_damping)
    if args.glass_damping:
        DAMPING["glass"] = tuple(args.glass_damping)
    if args.table_friction is not None:
        FRICTION["board"] = args.table_friction
    with open(os.path.join(HERE, "setup.json"), encoding="utf-8") as fh:
        setup = json.load(fh)

    clear_scene()
    pieces, shards = build(setup, args)
    scn = bpy.context.scene

    piece_frames = [[] for _ in pieces]
    shard_frames = [[] for _ in shards]
    count = 0
    settle = [0.0, 0.0]  # the most any piece moves before the ball breaks: rise, slide
    rest = None
    for f in range(scn.frame_start, scn.frame_end + 1):
        scn.frame_set(f)
        if f < IMPACT_FRAME:
            if f == IMPACT_FRAME - 60:
                rest = [o.matrix_world.translation.copy() for o in pieces]
            elif rest is not None:
                for o, r in zip(pieces, rest):
                    d = o.matrix_world.translation - r
                    settle[0] = max(settle[0], abs(d.z))
                    settle[1] = max(settle[1], math.hypot(d.x, d.y))
            continue
        for i, o in enumerate(pieces):
            piece_frames[i].extend(pose(o))
        for i, (o, _) in enumerate(shards):
            shard_frames[i].extend(pose(o))
        count += 1

    rnd = lambda vals: [round(v, 4) for v in vals]

    # Two segments: every frame up to SPLIT, then every (FPS / LATE_FPS)th frame, the second
    # starting on the first's last frame so there is no gap between them.
    step = FPS // LATE_FPS
    n1 = min(count, int(round(SPLIT * FPS)) + 1)
    keep = list(range(n1))
    late = list(range(n1 - 1, count, step))
    if late and late[-1] != count - 1:
        late.append(count - 1)
    segments = [{"start": 0.0, "fps": FPS, "offset": 0, "count": n1}]
    if count > n1:
        segments.append({"start": (n1 - 1) / FPS, "fps": FPS / step, "offset": n1, "count": len(late)})
    else:
        late = []

    def thin(fr):
        out = []
        for k in keep + late:
            out.extend(fr[k * 7 : k * 7 + 7])
        return out

    doc = {
        "source": "blender/simulate.py",
        "blender": bpy.app.version_string,
        "fps": FPS,
        "frames": count,
        "segments": segments,
        "units": "cm, JS axes (y up); seconds since the ball broke = frame / fps",
        "layout": "per stored frame: px, py, pz, qx, qy, qz, qw; segments say which time each stored frame is",
        "heroBoost": args.hero_boost,
        "glassDensity": args.glass_density,
        "lift": args.lift,
        "duration": args.duration,
        "shardSpeed": list(args.shard_speed),
        "damping": DAMPING,
        "tableFriction": FRICTION["board"],
        "thump": args.thump,
        "thumpReach": args.thump_reach,
        "heroThump": args.hero_thump,
        "heroSpeed": args.hero_speed,
        "pieces": [{"type": s["type"], "frames": rnd(thin(fr))} for s, fr in zip(setup["pieces"], piece_frames)],
        "shards": [{"off": spec["off"], "frames": rnd(thin(fr))} for (_, spec), fr in zip(shards, shard_frames)],
    }

    out = os.path.join(ROOT, args.out)
    if os.path.exists(out):
        raise SystemExit("refusing to overwrite " + out + ": pass a new --out name")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, separators=(",", ":"))

    # A short report: how far and how fast each piece went, and when it first moved.
    print("BAKE wrote %s: %d frames, %d pieces, %d shards" % (args.out, count, len(pieces), len(shards)))
    print("BAKE settled: in the last 0.05 s before the break no piece rose more than %.4f cm or slid more than %.4f cm" % (settle[0], settle[1]))
    for s, fr in zip(setup["pieces"], piece_frames):
        p0 = Vector(fr[0:3])
        first = None
        top = 0.0
        far = 0.0
        for k in range(count):
            p = Vector(fr[k * 7 : k * 7 + 3])
            d = (p - p0).length
            if first is None and d > 0.05:
                first = k / FPS
            top = max(top, p.y - p0.y)
            far = max(far, d)
        when = "film %.2f s" % film_time(first) if first is not None else "never      "
        print(
            "BAKE %-6s %s moved at %s, travelled %5.1f cm, rose %4.1f cm"
            % (s["type"], "HERO " if s.get("hero") else "     ", when, far, top)
        )

    # When does everything come to rest? An object is moving while it covers more than
    # 1.5 cm/s; the last frame it does is when it settled.
    def settled_at(fr):
        last = 0
        for k in range(1, count):
            a = fr[(k - 1) * 7 : (k - 1) * 7 + 3]
            b = fr[k * 7 : k * 7 + 3]
            if math.dist(a, b) * FPS > 1.5:
                last = k
        return last / FPS, last >= count - 1

    def near(fr):
        x, _, z = fr[(count - 1) * 7 : (count - 1) * 7 + 3]
        return math.hypot(x, z) < args.near

    off_p = sum(1 for fr in piece_frames if not near(fr))
    off_s = sum(1 for fr in shard_frames if not near(fr))
    print("BAKE settle: %d pieces and %d shards end more than %.0f cm from the board (out of frame, not counted)" % (off_p, off_s, args.near))
    ps = [settled_at(fr) for fr in piece_frames if near(fr)] or [(0.0, False)]
    ss = [settled_at(fr) for fr in shard_frames if near(fr)] or [(0.0, False)]
    print("BAKE settle: last piece stops at %.3f s, last shard at %.3f s; still moving at the end: %d pieces, %d shards"
          % (max(t for t, _ in ps), max(t for t, _ in ss), sum(1 for _, m in ps if m), sum(1 for _, m in ss if m)))
    for spec, fr in zip(setup["pieces"], piece_frames):
        if spec.get("hero"):
            t, moving = settled_at(fr)
            x, _, z = fr[(count - 1) * 7 : (count - 1) * 7 + 3]
            print("BAKE settle: the king stops at %.3f s%s, %.0f cm from the board centre" % (t, " (still moving)" if moving else "", math.hypot(x, z)))
    srt = sorted(t for t, _ in ps + ss)
    print("BAKE settle: 90%% of everything is still by %.3f s, 98%% by %.3f s" % (srt[int(0.9 * len(srt))], srt[int(0.98 * len(srt))]))

    blend = os.path.splitext(out)[0] + ".blend"
    if not os.path.exists(blend):
        bpy.ops.wm.save_as_mainfile(filepath=blend.replace("\\", "/"))
        print("BAKE saved scene " + blend)


main()
