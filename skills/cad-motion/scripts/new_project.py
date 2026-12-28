"""Scaffold a new CAD motion project from the starter.

    python new_project.py "path/to/<name>" [--duration 8]

Creates the folder (it must not exist: nothing is ever overwritten), copies the starter
scene, the Three.js bundle and the title font, and fills in the name and duration. The result
runs as is: a placeholder solid under one warm key light, ready to swap for a GLB.
"""
import argparse
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STARTER = os.path.join(os.path.dirname(HERE), "assets", "starter")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--duration", type=float, default=8.0)
    a = ap.parse_args()
    target = os.path.abspath(a.target)
    name = os.path.basename(target.rstrip("/\\"))
    if os.path.exists(target):
        sys.exit("refusing: %s already exists. Pick a new name (for a variation, add -v2)." % target)
    shutil.copytree(STARTER, target)
    dur = ("%g" % a.duration)
    for rel in ("index.html", os.path.join("compositions", "scene.html"), os.path.join("assets", "scene.js")):
        p = os.path.join(target, rel)
        s = open(p, encoding="utf-8").read().replace("__NAME__", name).replace("__DURATION__", dur).replace("__LABEL__", "%g" % max(0.5, a.duration - 0.6))
        open(p, "w", encoding="utf-8").write(s)
    for d in (os.path.join("assets", "models"), os.path.join("cad", "src"), os.path.join("cad", "tmp"), "renders"):
        os.makedirs(os.path.join(target, d), exist_ok=True)
    pkg = {
        "name": name,
        "private": True,
        "type": "module",
        "scripts": {"dev": "npx --yes hyperframes preview", "check": "npx --yes hyperframes check", "render": "npx --yes hyperframes render"},
    }
    hf = {
        "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
        "registry": "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry",
        "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
        "media": {"autoProxy": True},
        "authoringSkill": "hyperframes",
    }
    meta = {"id": name, "name": name, "createdAt": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")}
    for fname, doc in (("package.json", pkg), ("hyperframes.json", hf), ("meta.json", meta)):
        open(os.path.join(target, fname), "w", encoding="utf-8").write(json.dumps(doc, indent=2) + "\n")
    print("created", target)
    print("next: model in cad/src, export a GLB to assets/models, set CFG.model in assets/scene.js")


if __name__ == "__main__":
    main()
