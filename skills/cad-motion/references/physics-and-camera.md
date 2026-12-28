# Blender physics and the camera rig

Both are bundled in this skill and work on any project made from the starter. Units
everywhere are centimetres with +Y up (JS axes); a text-to-cad part goes from millimetres,
+Z up, to that with `PhysicsBake.fromCad()` (rotate -90 deg about X, scale 0.1).

## Physics: stage it, bake it in Blender, play it back

### Setting up

```
python <skill>/scripts/add_physics.py <project> --model assets/models/chess_set.glb --parts king,pawn,rook
```

Copies `blender/simulate.py` (and `assets/physics-playback.js` if missing) and writes a first
`blender/setup.json`: the parts standing in a row, the first one tipped and thrown into the
others. That template exists so the first bake shows a chain of hits; replace it with the
real staging. Every key is documented in the docstring at the top of `simulate.py`. The
essentials per body:

- `model` + `part`: the same GLB part the scene draws. The whole name is matched in any case
  (`shard_05` is that shard); a name with no digits also matches by letters (`pawn` finds `pawn_3`).
  Node transforms are ignored on both sides.
- `pos`: where the part's **bounding-box centre** starts. A part standing on the ground has
  `pos[1]` = half its height. `yaw` (radians about +Y) or `quat` [x, y, z, w].
- `type`: `active` (simulated) or `passive` (a static collider: a board, a wall, a ramp).
  `shape`: `CONVEX_HULL` by default; `MESH` for concave colliders (passive only, it is slow
  and unstable on moving bodies); `BOX`, `SPHERE`.
- `velocity` (cm/s) and `spin` (rad/s about JS axes): the body is held still until the
  release and leaves with them. `hold: true` holds a body with no velocity (a drop from a
  height). Everything else is free from frame one and settles during `settle` seconds.
- `density` g/cm^3 (0.45 is a hollow plastic chess piece, 2.5 glass) or `mass` in grams;
  `friction`, `bounce`, `damping` [linear, angular].

### A shatter

A broken object is one body per shard. Cut the object into shards in text-to-cad, each a named node
(`shard_00`, `shard_01`, ...) with its vertices left where it sits in the whole object, then:

```
python <skill>/scripts/add_shatter.py <project> --model assets/models/glass_shards.glb --at 0 2.8 0 --velocity 0 -40 0 --burst 250
```

`--at` is the object's centre at the moment it breaks (cm, Y up), `--velocity` is how it was moving and
`--burst` is how fast the shards fly out from that centre. It adds the shards to `blender/setup.json`
(making the file if there is none) and leaves the other bodies alone. Bake as below. The chess title uses
its own hand-aimed version, one shard per piece: `projects/chess-pieces/title-open/blender/simulate.py`
in the repository.

### Baking

```
python <skill>/scripts/bake.py <project>                 # next bake-NN.json
python <skill>/scripts/bake.py <project> --trial -- --duration 0.5   # trial-NNa.json, a quick look
```

`bake.py` finds Blender (newest 5.x under Program Files, or the `BLENDER` env var), runs
`simulate.py` headless from the project folder, never overwrites a bake, and prints one line
per body: when it first moved, how far it travelled and rose, when it settled, and
**STILL MOVING at the end** when the bake is too short or damping too low. It saves a `.blend`
beside the bake to open in Blender (or through the Blender MCP) and scrub. The same setup
always gives the same bake.

Keep every bake. Name trials `trial-NNx.json`; promote the chosen one by baking it again as
the next `bake-NN`.

### Playing it back

In the starter scene set:

```js
physics: "assets/physics/bake-01.json",
releaseAt: 1.5, // the film second the release lands on
slowmo: 0.5,    // bake seconds per film second
```

Every body in the bake is drawn from its own part and posed from the bake; the single object
is left out. Before `releaseAt` bodies hold their settled pose, after the end of the bake they
hold the last one. Auto focus holds the first moving body where it comes to rest.

For a speed ramp (v5 ran x8 slow motion, ramping to x40 through the impact and back out),
replace `tau = (t - releaseAt) * slowmo` with the integral of a rate curve, precomputed into a
table so it stays a pure function of t: see `TAU` in
`projects/chess-pieces/title-open/assets/scatter-scene.js` in this repository. The bake does not change
with the ramp; only its playback does.

`PhysicsBake.attach(doc).pose(i, tau, vec3, quat)` is all a custom scene needs: build each
body with `fromCad()` then `centre()` (the bake poses the bounding-box centre), and pose it.

### What mattered in the chess bakes

- 1,200 frames a second with 8 substeps, stored at 1,200 fps for the first 0.3 s and 240 after
  (`fps`, `substeps`, `split`, `lateFps`). Slow motion needs frames to interpolate between.
- Bodies popped apart on frame one until they started 0.03 cm up and were given a short
  settle: collision margins overlap when shapes touch exactly. `simulate.py` does both.
- Velocities handed over from animation need LINEAR keys, or the release speed is wrong.
  `simulate.py` sets them.
- Pieces rolled forever like cans until damping stood in for rolling resistance. Raise
  `damping` when the report says STILL MOVING and the object should have stopped.
- Let everything land: lengthen `duration` (and the film) rather than cutting objects off in
  mid-air.
- Aim through the setup, not by luck: work out the velocity that reaches a target
  (`v = (target - start + 0.5 g t^2) / t`); v5's `lift_aims` did this for every shard.

## Camera rig: a person frames, the scene plays it

```
python <skill>/scripts/add_camera_rig.py <project>
```

Adds `tools/camera-rig/server.mjs`, `tools/camera-rig/index.html` and `Camera Rig.cmd` (and
`assets/camera-track.js` and an empty `assets/camera.json` if missing), leaves anything that
exists alone, and reports whether the scene already returns rig hooks.

Double-click `Camera Rig.cmd` (or run `node tools/camera-rig/server.mjs`). It opens
`http://localhost:4175/rig`, listens on this machine only, serves the project's files and
writes one file, `assets/camera.json`. `RIG_PORT=4176` for a second project at once. The page
loads the same scripts the project's `index.html` loads, in order, so the rig shows exactly
what the film shows, physics included. Drag orbits, right-drag slides, wheel pushes in; lens,
blur and focus when the scene has depth of field; keys, ease in and out, thirds and
title-safe guides. After changing the scene, refresh the page.

```json
{ "version": 1, "autoFocus": true, "easeStart": false, "easeEnd": true,
  "keys": [ { "t": 0.067, "pos": [x, y, z], "look": [x, y, z], "lensMm": 32.7, "focus": 55.3, "aperture": 4200 } ] }
```

The scene runs a Hermite curve through the keys (`CameraTrack`). `easeStart` / `easeEnd` set
the slope to zero at the first / last key so the move settles. `autoFocus` follows the
scene's subject instead of the keyed focus. No keys: the scene's own built-in move.

### The scene side

The starter does this already. For another scene (rook-menu, an older chess version):

```js
const cam = window.CameraTrack.create({ sensorMm: CFG.sensorMm, builtIn, autoFocus });
// builtIn(t) -> { pos, look, lensMm, aperture, focus, autoFocus: true }: the scene's own move
// autoFocus(t, pos, look) -> distance to the subject along the view
fetch("assets/camera.json").then((r) => (r.ok ? r.json() : null)).catch(() => null).then((d) => cam.load(d));
// every frame:   cam.apply(camera, t)   (sets position, lookAt, fov from lensMm)
// from mount():  return { ..., config: CFG, rig: Object.assign({}, cam.rig, { redraw }) };
```

`redraw()` re-draws the last wanted time even when it has not changed (the free camera moved).
`CFG` needs `duration`, `width`, `height`, `sensorMm` (13.9 for the 16:9 frame), and
`dof: true` plus `aperture` when the scene has a depth-of-field pass. Load
`assets/camera-track.js` in `index.html` before the scene script. A scene whose global is not
`window.Scene` is found on its own; `/rig?scene=MenuScene` names it when there are two.

When someone says they will frame a key themselves, stop framing it for them. Offer easing,
timing and anything that follows from the keys they saved.

### Blender MCP

The official Blender Lab MCP (needs Blender 5.1 or later, localhost:9876) is optional. Use it to open a bake's `.blend` and look. It runs Python in Blender
with no guard: use it for looking and for changes that were asked for, and never delete or overwrite
objects in an open scene without asking. The headless bake needs no MCP and is the
reliable path.
