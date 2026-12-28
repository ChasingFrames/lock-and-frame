"""Add the camera rig to a cad-motion project.

    python add_camera_rig.py "path/to/<name>"

Copies tools/camera-rig/ (server.mjs, index.html) and "Camera Rig.cmd" into the project,
and assets/camera-track.js and an empty assets/camera.json when they are missing. A file that
already exists is left alone and reported: nothing on D is ever overwritten.

Then it checks the scene: the rig drives the hooks the scene returns from mount() as `rig`
(setKeys, setFree, pathCamera, builtInCamera, autoFocus, redraw). Projects made from the
starter have them; older ones need wiring (references/physics-and-camera.md says how).
"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
RIG = os.path.join(SKILL, "assets", "rig")
STARTER = os.path.join(SKILL, "assets", "starter", "assets")


def place(src, dst, made, kept):
    if os.path.exists(dst):
        kept.append(dst)
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    made.append(dst)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = os.path.abspath(sys.argv[1])
    if not os.path.isfile(os.path.join(root, "index.html")):
        sys.exit("not a HyperFrames project (no index.html): " + root)
    made, kept = [], []
    place(os.path.join(RIG, "server.mjs"), os.path.join(root, "tools", "camera-rig", "server.mjs"), made, kept)
    place(os.path.join(RIG, "index.html"), os.path.join(root, "tools", "camera-rig", "index.html"), made, kept)
    place(os.path.join(RIG, "Camera Rig.cmd"), os.path.join(root, "Camera Rig.cmd"), made, kept)
    place(os.path.join(STARTER, "camera-track.js"), os.path.join(root, "assets", "camera-track.js"), made, kept)
    place(os.path.join(STARTER, "camera.json"), os.path.join(root, "assets", "camera.json"), made, kept)
    for p in made:
        print("added  ", os.path.relpath(p, root))
    for p in kept:
        print("kept   ", os.path.relpath(p, root), "(already there, not touched)")

    html = open(os.path.join(root, "index.html"), encoding="utf-8").read()
    scripts = re.findall(r'<script[^>]+src="(assets/[^"]+\.js)"', html)
    print("scripts the rig will load:", ", ".join(scripts) or "(none found: it falls back to assets/scene.js)")
    if "assets/camera-track.js" not in scripts:
        print("TODO   index.html does not load assets/camera-track.js; add it before the scene script if the scene uses CameraTrack")
    hooked = False
    for s in scripts:
        p = os.path.join(root, s)
        if os.path.isfile(p):
            src = open(p, encoding="utf-8").read()
            if "setFree" in src or "cam.rig" in src:
                hooked = True
                g = re.search(r"window\.(\w+)\s*=\s*\{\s*mount", src)
                if g:
                    print("scene   %s exposes window.%s with rig hooks" % (s, g.group(1)))
    if not hooked:
        print("TODO   no scene script returns rig hooks yet: wire CameraTrack into mount() (see references/physics-and-camera.md)")
    print('run    double-click "Camera Rig.cmd", or: node tools/camera-rig/server.mjs  ->  http://localhost:4175/rig')


if __name__ == "__main__":
    main()
