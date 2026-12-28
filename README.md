# Lock & Frame

**Lock the physics in Blender. Frame the camera by hand. Let HyperFrames render.**

A way to make 3D shots with an AI agent (Claude Code) where no video model draws any frame. The models come from
code, Blender works out how things move, a person frames the camera in a small web page, and HyperFrames draws every
frame the same way each time.

![Lock and Frame: CAD models go to Blender and HyperFrames, Blender locks in the physics, a person frames the camera in the rig sandbox, lights and colors come from a Three.js scene file, and HyperFrames renders.](docs/map.png)

![The Lock & Frame heading in the video](docs/lock-and-frame.jpg)

## How the parts fit together

| Tool | Its job | What it hands on |
| --- | --- | --- |
| [text-to-cad](https://github.com/earthtojake/text-to-cad) | Models the pieces from Python | GLB files |
| Blender 5.3 | Simulates the break and the falling pieces | A bake: every object's position and rotation over time |
| Camera rig (a local web page) | A person frames the shot and sets camera keys | `camera.json` |
| Three.js inside [HyperFrames](https://github.com/heygen-com/hyperframes) | Lights and draws each frame, adds the title, exports | The MP4 |

The lights and colors are written in the sandbox's Three.js scene file, so changing a light means changing that
file: Claude Code edits it and HyperFrames reloads the picture.

Blender does not render the final picture and does not hold the final camera. That is the point: **lock** the physics
once, then **frame** it as many times as you like without simulating again.

## The camera rig

![The camera rig, with two keys set](projects/chess-pieces/images/camera-rig.jpg)

Drag to orbit, right-drag to slide, wheel to push in, set the lens and press **K** to set a key. Save, and HyperFrames
plays the same move.

```
cd projects/chess-pieces/title-open
npm run rig
```

Then open `http://localhost:4175/rig`.

## Start here

Using an AI coding agent? Point it at this repository: [`AGENTS.md`](AGENTS.md) has the steps, what to install and
what cannot be reproduced.

## Make your own

The workflow is packaged as a Claude Code skill in [`skills/cad-motion/`](skills/cad-motion/SKILL.md), with a starter
project, a general Blender bake script, the camera rig and notes on the looks built so far. To install it:

```
git clone https://github.com/ChasingFrames/lock-and-frame.git
```

Copy `skills/cad-motion` into `~/.claude/skills/`, then ask for a shot in plain words. It also reads fine as a guide.

## What is here

| Where | What |
| --- | --- |
| [`projects/chess-pieces/`](projects/chess-pieces/README.md) | The full write-up and working project: a glass ball shatters on a chess board |
| [`projects/lock-and-frame/`](projects/lock-and-frame/README.md) | The video about the workflow (silent in this public copy) |
| [`skills/cad-motion/`](skills/cad-motion/SKILL.md) | The skill: how to build the scene, the physics and the rig |

![The glass ball as wireframes, broken into 47 shards](docs/shards.jpg)

## Where an AI agent did the work

Claude Code wrote the CAD scripts, the Blender script, the scenes and the rig from plain-language direction, and
checked its work by looking at still frames. A person chose the look, judged each version and set the camera keys.

## Credits

Models made with [text-to-cad](https://github.com/earthtojake/text-to-cad) by earthtojake. The figures in the video
use the [anatomy](https://github.com/wheresryan22/anatomy) skill. Three.js (MIT) and Bebas Neue (SIL OFL) licences
are next to their files.

## Licence

[MIT](LICENSE). Third-party files keep their own licences (Three.js, GSAP, Bebas Neue), and the character in the
ending clip of the video is not covered.
