# Modelling in text-to-cad

text-to-cad (github.com/earthtojake/text-to-cad) builds models from Python (build123d on the
OpenCascade kernel). Run it through uv, with nothing to install. Its own installer, `cad setup`,
adds itself to every agent app on the machine, so it is not used here.

## Commands

Bash (set the two variables first, every time):

```bash
export CAD_TELEMETRY=0 DO_NOT_TRACK=1
C='uvx --no-config --managed-python --python 3.14 --from cad-server==0.11.7 cad'
cd "<project>/cad"
$C run src/model.py                       # builds, prints "id: <uuid>"
$C model snapshot <id> tmp/front.png --camera front   # also: right, or no flag for iso
$C model export <id> ../assets/models/model.glb --tolerance 0.05 --angle 5
```

The first run in a new environment takes about a minute to load the kernel. Later runs
rebuild only what changed.

## Two traps

1. **`cad run` only runs the script.** With no call at the bottom it prints nothing, builds
   nothing and exits 0. End every source file with:

   ```python
   if __name__ == "__main__":
       my_model()
   ```

2. **The GLB carries transforms.** Mesh data is millimetres with +Z up. The top node adds a
   rotation to Y-up and a 0.001 scale; child nodes carry each part's own placement, and
   repeated parts (spheres, say) share one mesh. So either
   - read one part's raw geometry and ignore every node transform (fine for a single solid
     such as a chess piece: `rotateX(-90 deg)`, scale 0.1 for centimetres), or
   - bake each mesh with its `matrixWorld` and divide out the top node's transform.
   Mixing the two lays the model on its back at the wrong size. `scripts/glbinfo.py file.glb`
   prints the nodes, meshes and bounds so you can see which case you have.

## Source layout

```python
import build123d as bd
from cad import model

@model
def rook():
    return rook_body()          # a Solid, or bd.Compound(children=[...], label="set")
```

Give every part a `label` (it becomes the GLB node name the scene looks up) and a `color`.
One `@model` per thing you want an id for; a compound model can place the others in a row so
one GLB holds the whole set.

## What works

- **Turned shapes** (chess pieces, socles, vases): a profile of line and spline sections
  revolved about Z, then details cut or fused on (crenels with boxes, a slot, a cross).
- **Organic shapes** (a head, a torso): `bd.loft` through closed periodic splines, one per
  horizontal slice. Describe each slice by its half width, front, back and where it is widest,
  and the loft gives a smooth skin. Add features as separate lofts and ellipsoids
  (`bd.scale(bd.Sphere(1), by=(rx, ry, rz))`).
- **Leave overlapping parts unfused** in one Compound when the model is only for rendering.
  Fusing hundreds of solids is slow and can fail; the depth buffer hides the overlaps.
  Fuse only what must be one skin (head, neck and chest).
- **Broken things** (shards): model the pieces as solids that fit together, export, and read
  the GLB directly. An STL export arrives as loose triangles.

Be straight about the limit: a CAD kernel makes smooth surfaces and solids, not a sculpt. A
bust comes out stylised, closer to an archaic statue or a mannequin than a portrait. For a
carved likeness, a scanned model is the right source.

## Checking a model

Look at a front and a side snapshot before exporting. Typical first-pass faults: a flat cut
where a loft starts (add a small closing section), a step where two lofts meet (start one
inside the other), parts floating off the surface. Fix them in the source; do not patch
geometry in the scene.

Keep the source in `<project>/cad/src/` and scratch output in `<project>/cad/tmp/`.
