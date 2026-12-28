# The scene contract

How a Three.js scene lives inside a HyperFrames project so that Studio can scrub it and the
renderer can capture any frame in any order.

## Files

```
<project>/
  index.html                  root: variables, loads the libraries, mounts the composition
  compositions/<scene>.html   <template>: a canvas clip, any type over it, the timeline
  assets/<scene>.js           the scene: window.<Name> = { mount }
  assets/lib/three-r170.cf.min.js   Three.js r170 in one local file
  assets/models/*.glb         from text-to-cad
  assets/fonts/               Bebas Neue (Lato and JetBrains Mono resolve on their own)
  cad/src/*.py                model sources
```

The library file exposes `window.CF3D = { THREE, GLTFLoader, RectAreaLightUniformsLib }`.
It was made by bundling a three-line entry file with esbuild
(`npx esbuild entry.js --bundle --format=iife --minify --legal-comments=none --outfile=...`).
Rebuild it only if another Three.js addon is needed.

## Every frame is a function of t

The renderer seeks frames out of order across several workers, and Studio scrubs backwards.
So the scene exposes one function, `renderAt(t)`, and nothing in it reads a clock, keeps
state from the last frame, or calls `Math.random()`.

- Randomness: a seeded generator (mulberry32) used once at build time, or a hash of position
  in the shader. Grain is a hash of pixel and frame number.
- Simulation: never step it live. Bake it (Blender) or write the motion in closed form.
- Speed ramps: map film time to scene time with one function and use it everywhere.

The composition wires it up like this (the starter has the full file):

```js
const view = window.Scene.mount(canvas, vars);
window.__hf.buildReady["<composition id>"] = view.ready;   // holds the first seek until loaded
window.addEventListener("hf-seek", (e) => view.renderAt(e.detail.time));
const tl = gsap.timeline({ paused: true });
const clock = { t: 0 };
tl.fromTo(clock, { t: 0 }, { t: D, duration: D, ease: "none", onUpdate: () => view.renderAt(clock.t) }, 0);
window.__timelines["<composition id>"] = tl;
```

`view.ready` is a promise that resolves after the mesh has loaded and
`renderer.compileAsync` has finished. Without it the first captured frames are black.

Renderer settings that matter: `preserveDrawingBuffer: true` (frames are read back),
`setPixelRatio(1)` and a fixed 1920 x 1080 size, `toneMapping: NoToneMapping` with ACES done
in the last pass so the look is in one place.

## Variables

Declare them on the root `<html data-composition-variables='[...]'>` (enum, number). Studio's
Variables panel edits them. **A scene file only sees its own variables**, so the root script
reads them and leaves them on `window` for the composition:

```js
let vars = window.__hyperframes?.getVariables?.() || null;
if (!vars || !Object.keys(vars).length) { /* fall back to the declared defaults */ }
window.__sceneVars = vars;
```

In `mount`, copy only values that were supplied. `Object.assign({}, DEFAULTS, vars)` lets an
`undefined` wipe a default, and the usual result is a black frame because the mesh name is
empty.

## Passes

The pattern that every project uses:

1. Draw the 3D scene into a half-float target with 4x MSAA and a depth texture.
2. One or more full-screen passes read that picture (and its depth) and write the look.
3. A last pass does bloom, grade, vignette, gamma and grain.

Depth is worth keeping: it gives a mask of where the object is, relief for displacement, and
the surface direction from how depth changes between neighbouring pixels.

Things that bit:
- A cube camera for reflections resets the shadow map; set
  `renderer.shadowMap.needsUpdate = true` again after it.
- For a second 3D layer over the first (a wireframe net over the statue), draw it into its own
  target with the object in black first so the far side is hidden.
- On a white ground bloom does nothing. Let lights tint the wall by multiplying instead.
- When the last pass magnifies the picture (a lens), draw the 3D target larger than the frame
  and wider than the field of view, or the centre goes soft and the edges run out.

## Type over the scene

HTML elements with `class="clip"`, `data-start`, `data-duration`, a track index, and
`data-hold` when they stay still. Text people should read is at least 28 px; smaller text
that is only texture gets `data-layout-ignore`. Keep type clear of the object and of the
practicals: check it in a still, because a light drifting behind a title is easy to miss.
Run `npx hyperframes check .` and clear its warnings before handing over.

## Loops

A loop of duration D closes when every motion completes a whole number of cycles in D:

- drift: move a repeating pattern by exactly one period (or a whole number of them);
- sway and breathing: `sin(2 pi k t / D)` with whole k;
- turning: use the object's symmetry. A rook with six crenels needs only a sixth of a turn;
- anything keyed to a cell's index in a drifting pattern breaks the loop, because the cells
  have shifted by one at the seam. Key such effects to position on screen instead;
- grain: wrap the frame number at D.

Test it: stills at `0`, one frame later, and one frame before D. The change across the seam
should be about the size of the ordinary one-frame change (`scripts/frame_diff.py`).

## Tools

- `scripts/shot.py <project> <outdir> <times> [key=value ...]` - stills at exact times with
  variable defaults overridden for that run; `index.html` is restored afterwards.
- `scripts/frame_diff.py a.png b.png` - how many pixels differ and by how much.
- `npx hyperframes snapshot . -o <dir> --at 1,2,3 --no-end --describe false --browser-gpu`
  is what `shot.py` runs. `--browser-gpu` matters: the software renderer is slow on these
  shaders and can time out.
