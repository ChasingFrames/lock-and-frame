"""Stills from a HyperFrames project at exact times, with variable defaults overridden.

    python shot.py <project> <outdir> <times> [key=value ...]
    python shot.py path/to/project path/to/stills 5,6.2,7.6 style=web ground=dark

The snapshot command has no way to pass variables, so this rewrites the defaults in the
project's index.html for one run and always puts the file back. Frames are not sent to any
vision service (--describe false), and the hardware GPU is used because these shaders are
slow or time out in the software renderer.
"""
import json
import os
import re
import subprocess
import sys


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    project, out, times = sys.argv[1], sys.argv[2], sys.argv[3]
    sets = dict(a.split("=", 1) for a in sys.argv[4:])
    index = os.path.join(project, "index.html")
    original = open(index, encoding="utf-8").read()
    patched = original
    if sets:
        m = re.search(r"data-composition-variables='(\[.*?\])'", original, re.S)
        if not m:
            sys.exit("index.html declares no data-composition-variables to override")
        declared = json.loads(m.group(1))
        known = {v["id"] for v in declared}
        unknown = set(sets) - known
        if unknown:
            sys.exit("no such variable: " + ", ".join(sorted(unknown)) + " (have: " + ", ".join(sorted(known)) + ")")
        for v in declared:
            if v["id"] in sets:
                v["default"] = float(sets[v["id"]]) if v.get("type") == "number" else sets[v["id"]]
        text = json.dumps(declared, ensure_ascii=False, separators=(",", ":"))
        if "'" in text:
            sys.exit("a variable value contains a single quote; it would break the attribute")
        patched = original[: m.start(1)] + text + original[m.end(1):]
    os.makedirs(out, exist_ok=True)
    try:
        if patched != original:
            open(index, "w", encoding="utf-8").write(patched)
        r = subprocess.run(
            f'npx hyperframes snapshot . -o "{out}" --at {times} --no-end --describe false --browser-gpu --timeout 40000',
            cwd=project, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
    finally:
        if patched != original:
            open(index, "w", encoding="utf-8").write(original)
    lines = [l for l in (r.stdout + r.stderr).splitlines() if re.search(r"error|warn|saved|fail", l, re.I)]
    print("\n".join(lines[-8:]).encode("ascii", "replace").decode())
    stills = sorted(f for f in os.listdir(out) if f.endswith(".png"))
    print("stills:", ", ".join(stills) if stills else "none (the snapshot failed; run the command by hand to see why)")
    sys.exit(0 if stills else 1)


if __name__ == "__main__":
    main()
