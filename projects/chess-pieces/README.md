# Chess pieces: a glass ball shatters on a chess board

A 9.5 second title sequence. A glass ball drops onto a chess board and breaks, and the shards
scatter 24 pieces in slow motion. The models come from code, the physics from Blender, and
the picture and title from HyperFrames.

![The finished shot, 3 seconds in](images/hero.jpg)

![The finished sequence, no sound](images/title-open-v5.mp4)

The full-quality 1080p video is [`video/title-open-1080p.mp4`](video/title-open-1080p.mp4), and
the whole working project is in [`title-open/`](title-open/). To run it, see
[Run it yourself](#run-it-yourself).

## How the parts fit together

| Tool | Its job | What it hands on |
| --- | --- | --- |
| text-to-cad (build123d) | Models the chess set and the broken ball from Python | `chess_set.glb`, `glass_shards.glb` |
| Blender 5.3 | Simulates the break and the falling pieces | `bake-04.json`: every object's position and rotation over time |
| Camera rig (a local web page) | Lets a person frame the shot and set camera keys | `camera.json` |
| Three.js inside HyperFrames | Lights and draws each frame, adds the title, exports the video | the MP4 |

Blender does not render the final picture, and it does not hold the final camera. It works out
how things move. HyperFrames reads that motion back and does the lighting, lens and titles.

![How the parts connect. CAD models go to Blender and HyperFrames. Blender and HyperFrames trade setup.json and bake-04.json in the physics loop. The camera rig and HyperFrames trade the live picture and camera.json in the camera loop. HyperFrames exports the finished film.](images/workflow.png)

The numbers match the sections below. The physics loop and the camera loop are where most of
the work happened.

## 1. Model the pieces

Each piece is a profile spun around its centre line, with details cut or added: the rook's
battlements, the bishop's slot, the king's cross. The knight's head is a flat outline given
thickness and tapered. The ball is a 56 mm sphere cut along seven crack planes, most of them
fanning out from the point of impact. That gives 47 shards that fit back together exactly, so
the ball looks whole until it breaks.

![The chess set and the shattered ball in CAD](images/cad-models.jpg)

## 2. Simulate the break in Blender

An earlier version had no physics: each shard and piece followed a calculated arc. That looked
fine for a moment, but nothing collided and nothing landed. Blender's rigid-body simulation
replaced it.

1. **Export the starting state.** The scene writes `blender/setup.json`: where each piece
   stands, where each shard sits, and how the shards leave the ball.
2. **Build and run the simulation.** `blender/simulate.py` runs Blender without its window. It
   loads the same GLB models the film draws, so what collides is what you see.
3. **Write the bake.** The script saves the position and rotation of all 24 pieces and 47
   shards, plus a `.blend` file to open and scrub (the
   `.blend` files are not in this copy; `simulate.py` makes them).
4. **Play it back.** The scene looks up each object's pose for the current moment and blends
   between the two nearest stored frames.

![The simulation from above, at 0.8, 1.6, 3.0 and 7.0 seconds of the film](images/simulation-overview.jpg)

These are the settings of the bake used in the film, `bake-04`. Run it from `title-open/`:

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup `
  --python blender/simulate.py -- --out assets/physics/bake-05.json `
  --lift --duration 2.3 --glass-density 3.0 --shard-speed 200 330 --hero-speed 210 `
  --thump 0.3 --hero-thump 0.27 --table-friction 0.75 `
  --piece-damping 0.3 0.9 --glass-damping 0.3 0.6
```

The script refuses to overwrite an existing bake, so use a new `--out` name for each run. To see
a new bake in the film, set `physics` near the top of `assets/scatter-scene.js` to its file name.

### What we had to work out

- **Slow motion needs many frames.** The film slows to 1/40 speed, so Blender simulates 1,200
  frames per second. The bake keeps all of them for the first 0.3 seconds, then 240 per second.
- **The slow motion is not in the bake.** The scene decides how fast to play it, so the timing
  can change without running Blender again.
- **Pieces popped apart on the first frame.** Shapes that touch exactly are treated as
  overlapping. Starting each piece 0.03 cm up and letting it settle for a tenth of a second
  fixed it.
- **Fallen pieces rolled forever.** Blender does not model rolling resistance. Higher damping
  stands in for it.
- **The physics is art-directed.** `--lift` aims one shard at each piece, and `--thump` makes
  the board's squares jump slightly at impact. A strict simulation was less dramatic.
- **Units and axes differ.** The simulation uses 1 Blender unit = 1 cm with gravity at 981.
  Blender's up axis is Z and Three.js uses Y, so film `(x, y, z)` is Blender `(x, z, -y)`.

## 3. Frame the shot with the camera rig

The rig is a small web page that shows the real scene, with its lights, blur and physics, and
lets you move the camera by hand.

![The camera rig, with two keys set](images/camera-rig.jpg)

1. Run `Camera Rig.cmd`, or `node tools/camera-rig/server.mjs`, and open
   `http://localhost:4175/rig`.
2. Scrub to a moment. Drag to orbit, right-drag to slide, and use the wheel to push in.
3. Set the lens, then press **K** to set a key.
4. Press **Save to the project**. This writes `assets/camera.json`.

HyperFrames plays the same file. If the move feels wrong in the preview, go back to the rig,
adjust a key and save again. The scene draws a smooth curve through the keys.

The finished move has only two keys, at 0.07 and 6.33 seconds, on a lens of about 33 mm. It
eases to a stop on the second one. Focus follows the action automatically, from the point of
impact to the king.

## 4. Light it and finish it in HyperFrames

HyperFrames turns a web page into video by asking for one frame at a time, sometimes out of
order. The scene must therefore draw any frame from its time alone. That is why the physics is
baked first: a live simulation would need every earlier frame before it could draw the next.

The scene adds the teal tube and amber window, depth of field, glow, film grain, the 2.39
letterbox and the title. Below, Blender is on the left and the film is on the right, from the
same camera at 1.6, 3.0, 4.6 and 7.0 seconds.

![Blender's simulation beside the finished film](images/blender-vs-film.jpg)

To preview and export:

```powershell
npm run dev
npx hyperframes@0.8.190 render --gpu --browser-gpu --quality delivery --fps 30 -o renders/title-open.mp4
```

## Working back and forth

| To change | Edit | Run Blender again? |
| --- | --- | --- |
| Camera, lens or focus | Keys in the camera rig | No |
| Slow-motion timing | The speed settings in the scene | No |
| Lights, title or grade | The HyperFrames scene | No |
| How hard things hit, or where they land | `simulate.py` options | Yes |
| Where the pieces start | The scene, then export `setup.json` again | Yes |
| The shape of a piece | The CAD script, then export the GLB again | Yes |

## Where an AI agent did the work

Claude Code wrote the CAD scripts, the Blender script, the scene and the rig from plain-language
direction, and checked its work by looking at still frames. A person chose the look, judged
each version, and set the final camera keys in the rig.

## Run it yourself

You need Node.js for the preview and the rig, and an internet connection the first time. Blender 5.3 is only needed to run the physics again.

```powershell
cd projects/chess-pieces/title-open
npm run dev
```

`npm run dev` opens the film in HyperFrames Studio. There is nothing to install first. For the
camera rig, double-click `Camera Rig.cmd` or run `npm run rig`.

To change a model, edit the scripts in `cad/src/`. They use
[text-to-cad](https://github.com/earthtojake/text-to-cad), and the export command is at the top
of each file.

## Make your own

The same workflow is packaged as a reusable skill in
[`skills/cad-motion/`](../../skills/cad-motion/SKILL.md). It has a starter project, a general
version of the Blender script, the camera rig, and notes on the looks built so far.

## Project files

All in [`title-open/`](title-open/):

| File | What it is |
| --- | --- |
| `cad/src/chess_set.py`, `cad/src/glass_shards.py` | The models, as code |
| `assets/models/` | The models exported as GLB, used by both Blender and the film |
| `blender/meshes/` | The same models as STL. The film and the simulation do not use them |
| `blender/setup.json` | The starting state for the simulation |
| `blender/simulate.py` | Builds, runs and bakes the simulation |
| `assets/physics/bake-04.json` | The motion used in the film |
| `assets/physics/bake-01` to `bake-03` | Earlier attempts, kept for comparison |
| `tools/camera-rig/` | The camera rig page and its server |
| `assets/camera.json` | The saved camera keys |
| `assets/scatter-scene.js` | The scene: lights, materials, lens, slow motion |
| `index.html`, `compositions/` | The HyperFrames timeline and the titles |

Two files come from other people, with their licences beside them: Three.js (MIT) in
`assets/lib/` and the Bebas Neue font (SIL Open Font License) in `assets/fonts/`.
