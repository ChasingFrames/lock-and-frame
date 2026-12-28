# Start here (for AI coding agents)

This repository shows **Lock & Frame**: a way to make a 3D shot where no video model draws any frame.

1. Model the objects in Python with [text-to-cad](https://github.com/earthtojake/text-to-cad) and export GLB.
2. Build the scene in Three.js inside a HyperFrames project. It must draw any frame from the time alone.
3. **Lock** the physics: simulate in Blender and bake every object's position and rotation to JSON.
4. **Frame** the camera: a person moves it in a local web page (the camera rig) and saves keys to `camera.json`.
5. HyperFrames plays the bake and the keys, and renders.

**Read [`skills/cad-motion/SKILL.md`](skills/cad-motion/SKILL.md) before building anything.** It is the workflow in
full, with a starter project and scripts.

## What to install

Built and tested on **Windows 11** only. The scripts are Python and Node, but the `.cmd` launcher and the Blender
auto-detection are Windows-specific; macOS and Linux are untested.

| Tool | Used for | Check |
| --- | --- | --- |
| Git | cloning | `git --version` |
| Node.js 22 or newer | HyperFrames and the camera rig | `node --version` |
| Python 3 with `pip install pillow numpy playwright` | the skill's scripts and the recorders | `python -c "import PIL, numpy, playwright"` |
| FFmpeg | stills, clips, export | `ffmpeg -version` |
| [uv](https://docs.astral.sh/uv/) | running text-to-cad | `uv --version` |
| Blender 5.x | physics only | set `BLENDER` to its path if it is not found |

HyperFrames' own headless Chrome: `npx --yes hyperframes@0.8.190 browser ensure`. Use version 0.8.190, the one the
projects were built with.

To install the skill for Claude Code, copy `skills/cad-motion/` into `~/.claude/skills/`.

## Try the finished shot first

```
cd projects/chess-pieces/title-open
npm run dev            # HyperFrames Studio preview
npm run rig            # the camera rig, then open http://localhost:4175/rig
```

Re-run its physics (writes a new bake, never over an old one):

```
blender -b --factory-startup --python blender/simulate.py -- --out assets/physics/bake-05.json --lift --duration 2.3 --glass-density 3.0 --shard-speed 200 330 --hero-speed 210 --thump 0.3 --hero-thump 0.27 --table-friction 0.75 --piece-damping 0.3 0.9 --glass-damping 0.3 0.6
```

`blender/simulate.py` reads `blender/setup.json`, the state everything starts from. The rig's **Export physics
setup** button writes it again from the scene. The shipped file is the one `bake-04` came from; today's scene turns
16 of the 24 pieces a different way, so exporting and re-baking will not match `bake-04` exactly.

The settings and the problems we hit are in [the write-up](projects/chess-pieces/README.md).

## Make a new shot

```
python <skill>/scripts/new_project.py "path/to/my-shot" --duration 8
python <skill>/scripts/add_camera_rig.py "path/to/my-shot"
python <skill>/scripts/add_physics.py "path/to/my-shot" --model assets/models/my.glb --parts a,b,c
python <skill>/scripts/add_shatter.py "path/to/my-shot" --model assets/models/shards.glb --at 0 3 0 --velocity 0 -40 0 --burst 250
python <skill>/scripts/bake.py "path/to/my-shot"
```

`add_shatter.py` is only for something that breaks. Then set `physics` in the scene to the bake's file name.

Optional: the official Blender MCP lets an agent open a bake inside Blender and look at it. The bake itself needs
no MCP. See [`skills/cad-motion/references/physics-and-camera.md`](skills/cad-motion/references/physics-and-camera.md).

## What cannot be reproduced from here

[`projects/lock-and-frame/`](projects/lock-and-frame/README.md) is the video about this workflow. It previews
silent: the narration (a voice clone), the music and two film frames are not included. Its own README says what is
needed to rebuild it.
