# Lock & Frame

**Lock the physics in Blender. Frame the camera by hand. Let HyperFrames render.**
No video model draws any frame. This is the project behind a Chasing Frames video, 1920x1080, about 4 min 8 s.

![Lock and Frame: CAD models go to Blender and HyperFrames, Blender locks in the physics, a person frames the camera in the rig sandbox, lights and colors come from a Three.js scene file, and HyperFrames renders.](../../docs/map.png)

## Preview

Needs Node.js.

```
git clone https://github.com/ChasingFrames/lock-and-frame.git
cd lock-and-frame/projects/lock-and-frame
npx hyperframes preview
```

## What is left out

This public copy is **silent**. The narration (a clone of my voice), the music and the two frames from my film are
not included: silent files of the same length and two plain cards stand in for them, so the timing still works.

## What is in it

| Part | Where |
|---|---|
| Narration, line by line | `SCRIPT.md`, `script.json` |
| Builds `index.html` and `compositions/` from the script and word times | `build.py`, `timing.py` |
| Speaks and paces the lines (VoiceStudio) | `capture/vo.py`, `capture/quiet.py` |
| Records the camera rig footage | `capture/record_rig.py`, `capture/rig-record.json` |
| Records the two camera angles side by side | `capture/record_angles.py` |
| Records the color changes, then the lights switching off from a second angle | `capture/record_colors.py`, `capture/palettes.json` |
| Records the closing shot with the window and tube dimmed | `capture/record_close.py` |
| The four "how it works" machines, drawn as isometric figures | `map/` |
| Wireframes of the GLB files and the glass ball breaking | `wire/` |

`index.html` and `compositions/` are generated: change the script or `build.py`, not the HTML.

## Building it again

The recorders work on a practice copy of the chess project that has to sit beside this folder:

```
cp -r ../chess-pieces/title-open ../agentic-chess-film-sandbox
cd ../agentic-chess-film-sandbox && npx --yes hyperframes@0.8.190 preview --port 4211
```

Then, from this folder, in this order: `capture/record_rig.py`, `capture/record_angles.py`,
`capture/record_colors.py`, `capture/record_close.py`, `map/render.py`, `wire/render.py`, `build.py`. `capture/record.py studio` re-records
Studio. The narration step (`capture/vo.py`) only runs on the author's PC, and the headless Chrome path in the
recorders is the Windows one. `blender-sim.mp4`, `try-v1.mp4`, `try-v2.mp4` and `ending-raw.mp4` are used as they
are: no script here makes them.

The rig footage was recorded to an earlier wording of the narration. `capture/rig-record.json` keeps that timing, so
`record_rig.py` makes the same clips again, and `build.py` fits them to the current lines (`capture/rig-marks.json`). This sequence was not run from a clean clone.


- `python build.py` needs FFmpeg.
- `python wire/render.py` needs Playwright for Python and the headless Chrome HyperFrames downloads.
- `python map/render.py` also needs the [anatomy](https://github.com/wheresryan22/anatomy) skill
  (set `ANATOMY_SKILL` if it is not in `~/.claude/skills/anatomy`).
- `capture/vo.py` has my VoiceStudio paths in it, and `capture/record_rig.py` needs a copy of
  [`../chess-pieces/title-open`](../chess-pieces/title-open/) set up beside this folder.

## Credits

CAD models made with [text-to-cad](https://github.com/earthtojake/text-to-cad). Three.js (MIT) and Bebas Neue (OFL)
licences are next to their files. Speed figures in the video are ballpark.
