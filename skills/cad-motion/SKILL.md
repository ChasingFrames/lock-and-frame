---
name: cad-motion
description: Build 3D motion graphics from objects modelled in text-to-cad (Python CAD), drawn as a deterministic Three.js scene inside a HyperFrames project - title opens, look tests, displacement looks (LED dots, ASCII, chrome wave, point-and-line web), lens-distorted menu loops, with Blender rigid-body physics and a camera rig when the shot needs them. Load this whenever someone asks for a title sequence, intro, opener, look test, menu or idle loop, or any shot built around a 3D object (chess pieces, a statue or bust, a ball, a product), says "text to cad", "model a ...", "copy v1 and make v2", "simulate the physics in Blender", "can I control the camera", "displacement", "hologram", "shatter", or wants a new version of the chess title open - even if they do not name the tools.
---

# CAD motion: text-to-cad objects as HyperFrames 3D scenes

A shot here is three things joined: a **model** made in text-to-cad, a **scene** that draws it
with Three.js so that every frame depends only on the film time, and a **HyperFrames project**
that plays that scene in Studio and (only when asked) exports it. This skill holds what was
worked out across the chess title opens (v1 to v5), the statue displacement test and the rook
menu loop, so the next shot starts from a working base instead of from zero.

Load the `hyperframes` skill as well for anything about the HyperFrames contract itself
(`npx hyperframes skills update` installs it). This skill covers the 3D side and the house rules.

## Setting up

**To use it as a Claude Code skill:** copy this whole folder to `~/.claude/skills/cad-motion/`,
then ask for a shot in plain words. It also reads fine as a plain guide. `<skill>` in the
commands below means wherever this folder is.

**Needs:** Node.js 22+ (HyperFrames runs through `npx`), Python 3 with Pillow and numpy for the
scripts, [uv](https://docs.astral.sh/uv/) to run text-to-cad, FFmpeg to export, and Blender 5.x
for physics.

## House rules (they come from real corrections)

- **Never overwrite a finished version.** A new idea is a new folder (`-v2`, `-v3`). Do not
  delete or overwrite the user's files; keep a copy before rewriting one of your own.
- **Preview first.** Finish at the Studio URL. Export only when asked. On an NVIDIA card:
  `npx hyperframes render --gpu --browser-gpu --quality delivery --fps 30 -o renders/<name>.mp4`.
- **The look these projects share** (swap in your own). Low light, practicals you can see in
  frame (a teal tube, an amber window), 2.39 letterbox and grain for film shots. Ink `#14181A`,
  teal `#2E6B72`, glow `#7FB8C0`, amber `#D98A2B`. Bebas Neue for titles, Lato for labels,
  JetBrains Mono for small captions.
- **A person frames the camera keys.** Give them the rig (see below) rather than guessing an
  end frame for them. Easing, timing and layout tweaks are yours to do.
- **Keep the work on this machine.** Snapshots pass `--describe false` so frames are not sent
  to a vision API. text-to-cad runs with telemetry off.
- **Say what was not checked.** A look judged from stills has not been watched in motion; a
  variable you did not try has not been tested.

## The loop

1. **Decide the shot in one line** (object, what moves, how long, what it ends on). Copy an
   earlier project when the new shot is a variation: copy the folder to a new name, never edit
   the old one. Otherwise scaffold:
   `python <skill>/scripts/new_project.py "path/to/<name>" --duration 8`
2. **Model the object** in text-to-cad. Read `references/cad-modelling.md` first: the command
   line, the two traps that cost an hour, and how to get organic shapes out of a CAD kernel.
   Look at a snapshot before exporting; export a GLB into `assets/models/`.
3. **Write the scene** in `assets/<scene>.js`. Read `references/scene-contract.md`: the pure
   `renderAt(t)` contract, loading GLBs, the post passes, variables, and loops. Start from the
   starter the scaffold copies in: it already plays saved camera keys (`assets/camera.json`
   through `assets/camera-track.js`) and physics bakes (`assets/physics-playback.js`), and
   returns the hooks the camera rig drives. Keep those when you rewrite it.
4. **Look at frames.** `python <skill>/scripts/shot.py <project> <outdir> 1.5,4,7 key=value`
   takes stills at exact times with variables overridden, then puts `index.html` back. Read the
   images; fix what is wrong before going on. Most first frames are wrong in a way one look
   finds (model lying down, black frame, a practical crossing the title).
5. **Prove it is deterministic.** Take the same time twice and compare with
   `scripts/frame_diff.py`: zero differing pixels is the bar, because the renderer seeks frames
   out of order across several workers. For a loop, compare the step across the seam with an
   ordinary one-frame step.
6. **Check and hand over.** `npx hyperframes check .` then
   `npx hyperframes preview --background`, confirm with `--status`, and hand over the
   Studio URL with a sheet of stills, so people can react without opening anything.

## What exists to copy from

One finished project is in this repository:
[`projects/chess-pieces/title-open`](https://github.com/ChasingFrames/lock-and-frame/tree/main/projects/chess-pieces/title-open). A glass ball
shatters on a chess board, simulated in Blender. Take from it the film post chain (depth of
field, bloom, grade, letterbox titles), the shard-to-piece aiming, the slow-motion speed ramp
and the automatic focus. [Its write-up](https://github.com/ChasingFrames/lock-and-frame/tree/main/projects/chess-pieces) explains each step.

The notes also mention projects that are **not** in the repository. What they taught is written
down in `references/looks.md`, but their code cannot be copied from here:

| Project | What it is |
| --- | --- |
| `chess-title-open`, `-v2`, `-v3`, `-v4` | Earlier versions: scatter, bowling ball on a long lens, wireframe holograms, hand-aimed shards. `title-open` above is v5 |
| `led-statue-test` | A marble bust turning into marks, six looks on a dark or paper ground |
| `rook-menu` | A 12 second seamless menu loop seen through a heavy lens |

## Picking the technique

- **A new look on an object** (dots, characters, stripes, a net): a screen-space pass over the
  rendered picture and its depth, or geometry sampled from the mesh. `references/looks.md`
  describes each look that has been built and what made it work.
- **Things that must fall, roll or collide believably**: bake it in Blender and play the bake
  back. Hand-aimed flights are fine for a scatter seen briefly; they look wrong once pieces
  have to land and settle.
  `python <skill>/scripts/add_physics.py <project> --model assets/models/x.glb --parts a,b,c`
  sets it up, `python <skill>/scripts/bake.py <project>` runs Blender and writes the next
  `bake-NN.json`, and `CFG.physics` in the starter scene plays it. Read
  `references/physics-and-camera.md` before staging the real shot.
- **Someone wants to move the camera by hand**: `python <skill>/scripts/add_camera_rig.py <project>`
  adds the rig page and `Camera Rig.cmd`; they frame and save keys to `assets/camera.json`,
  which the scene plays. Same reference.
- **A loop** (menu, idle, background): every motion a whole number of cycles in the duration,
  and any symmetry of the object used so a part-turn closes the loop. `scene-contract.md`.

## Offering options

People like choices they can flip. Put looks, grounds, the object and strengths in the root
`data-composition-variables` so Studio's Variables panel switches them, default to the one
you would pick, and send one sheet showing every combination. Remember a scene file cannot
see the root's variables: `index.html` reads them and hands them over (see the contract).

## Reporting

Lead with what can be opened (the Studio URL) and what it shows. Then what each control
does, anything that departs from what was asked, and what was not checked. State plainly that
nothing is exported unless an export was asked for.
