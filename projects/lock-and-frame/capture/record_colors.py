"""The chess shot with the tube and window recoloured as the narration names them.

python capture/record_colors.py     needs a preview of ../agentic-chess-film-sandbox on port 4211

The preview puts scatter-scene.js inside its page, so each browser is handed a copy of that page with the colour
lines edited. The file in the sandbox is never written.
Writes assets/video/colors.mp4: the film slowed to fit, the colours from capture/palettes.json.
"""
import json
import re
import shutil
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from timing import color_demo  # noqa: E402

SHELL = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe"
PREVIEW = "http://localhost:4211/api/projects/agentic-chess-film-sandbox/preview"
PALETTES = json.loads((ROOT / "capture/palettes.json").read_text(encoding="utf-8"))
FRAMES = ROOT / "capture" / "frames-colors"
FPS = 30
FILM_FROM, FILM_TO = 3.0, 7.0  # seconds of the shot, spread over the demo
# the pane you see in the window is painted on a canvas: its three tones, the folds and the bars
PANES = {
    "#d98a2b": ("#e7a03a", "#d98a2b", "#a85a16", "60,20,0", "30,10,0"),
    "#2b7fe0": ("#4aa8ff", "#2b7fe0", "#1557a8", "0,15,60", "0,8,30"),
    "#2bb7b0": ("#4fe0d4", "#2bb7b0", "#157a78", "0,40,40", "0,20,20"),
}


def variant(p, page_html):
    top, mid, low, fold, bar = PANES[p["amber_css"]]
    swaps = [('"#e7a03a"', f'"{top}"'), ('"#d98a2b"', f'"{mid}"'), ('"#a85a16"', f'"{low}"'),
             ("rgba(60,20,0,", f"rgba({fold},"), ("rgba(30,10,0,0.55)", f"rgba({bar},0.55)")]
    s = page_html
    for a, b in swaps:
        assert a in s, a
        s = s.replace(a, b)
    # the served page writes 1.0 as 1, so match the two lines by name
    for name in ("teal", "amber"):
        s, n = re.subn(rf"\b{name}: \[[^\]]*\],", f"{name}: {p[name]},", s, count=1)
        assert n == 1, name
    return s


HTML = urllib.request.urlopen(PREVIEW, timeout=60).read().decode("utf-8")
start, length, switches = color_demo()
total = round(length * FPS)
which = [sum(n / FPS >= t for t in switches) for n in range(total)]  # palette for each frame


def film(k):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(SHELL), args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        body = variant(PALETTES[k], HTML)
        page.route(PREVIEW, lambda route: route.fulfill(status=200, content_type="text/html; charset=utf-8", body=body))
        page.goto(PREVIEW, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(14000)
        for n in (i for i in range(total) if which[i] == k):
            page.evaluate("t => window.__player.renderSeek(t)", FILM_FROM + (FILM_TO - FILM_FROM) * n / total)
            page.wait_for_timeout(60)
            page.screenshot(path=str(FRAMES / f"{n:04d}.jpg"), type="jpeg", quality=93)
        browser.close()
    return k


shutil.rmtree(FRAMES, ignore_errors=True)
FRAMES.mkdir()
with ThreadPoolExecutor(2) as pool:  # two browsers: they share the graphics card
    for k in pool.map(film, sorted(set(which))):
        print("palette", k, flush=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(FRAMES / "%04d.jpg"), "-c:v", "libx264", "-crf", "16",
                "-g", "30", "-pix_fmt", "yuv420p", str(ROOT / "assets/video/colors.mp4")], check=True)
print("colors.mp4", total, "frames")
