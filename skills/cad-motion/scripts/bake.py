"""Run a project's blender/simulate.py headless and write the next free bake.

    python bake.py "path/to/<name>" [--out assets/physics/bake-03.json] [--trial] [-- extra simulate.py args]

Finds Blender (5.x under Program Files, newest first; BLENDER env var wins), picks the next
free bake-NN.json (or trial-NNa.json with --trial), runs the simulation from the project
folder, and prints the BAKE report lines. Earlier bakes are never overwritten.
"""
import glob
import os
import re
import subprocess
import sys


def blender_exe():
    if os.environ.get("BLENDER") and os.path.isfile(os.environ["BLENDER"]):
        return os.environ["BLENDER"]
    found = glob.glob(r"C:\Program Files\Blender Foundation\Blender *\blender.exe")
    key = lambda p: [int(x) for x in re.findall(r"\d+", os.path.basename(os.path.dirname(p)))]
    found.sort(key=key, reverse=True)
    if not found:
        sys.exit("Blender not found: set BLENDER to blender.exe")
    return found[0]


def next_name(root, trial):
    folder = os.path.join(root, "assets", "physics")
    os.makedirs(folder, exist_ok=True)
    have = os.listdir(folder)
    nums = [int(m.group(1)) for f in have for m in [re.match(r"bake-(\d+)\.json$", f)] if m]
    n = max(nums, default=0)
    if not trial:
        return "assets/physics/bake-%02d.json" % (n + 1)
    for letter in "abcdefghijklmnopqrstuvwxyz":
        name = "trial-%02d%s.json" % (n + 1, letter)
        if name not in have:
            return "assets/physics/" + name
    sys.exit("too many trials for bake %d" % (n + 1))


def main():
    argv = sys.argv[1:]
    extra = []
    if "--" in argv:
        extra = argv[argv.index("--") + 1 :]
        argv = argv[: argv.index("--")]
    if not argv:
        sys.exit(__doc__)
    root = os.path.abspath(argv[0])
    trial = "--trial" in argv
    out = argv[argv.index("--out") + 1] if "--out" in argv else next_name(root, trial)
    if not os.path.isfile(os.path.join(root, "blender", "simulate.py")):
        sys.exit("no blender/simulate.py in the project: run add_physics.py first")
    if os.path.exists(os.path.join(root, out)):
        sys.exit("refusing: %s already exists" % out)
    cmd = [blender_exe(), "-b", "--factory-startup", "--python", "blender/simulate.py", "--", "--out", out] + extra
    print("running", " ".join('"%s"' % c if " " in c else c for c in cmd))
    p = subprocess.run(cmd, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = (p.stdout + p.stderr).splitlines()
    report = [ln for ln in lines if ln.startswith("BAKE") or "Error" in ln or "refusing" in ln or ln.startswith("Traceback") or ln.startswith("  File")]
    print("\n".join(report).encode("ascii", "replace").decode("ascii"))
    if p.returncode != 0 or not os.path.exists(os.path.join(root, out)):
        print("\n".join(lines[-30:]).encode("ascii", "replace").decode("ascii"))
        sys.exit("bake failed (exit %d)" % p.returncode)
    print("bake    %s  ->  set CFG.physics = \"%s\" in the scene" % (out, out))


if __name__ == "__main__":
    main()
