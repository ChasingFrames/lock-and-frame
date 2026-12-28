"""The chess shot with its colour changed, then each of its two lights switched off, as the narration names them.

python capture/record_colors.py     needs a preview of ../agentic-chess-film-sandbox on port 4211

The preview puts scatter-scene.js inside its page, so each browser is handed a copy of that page with the colour
lines edited. The file in the sandbox is never written.
Writes assets/video/colors.mp4: the film slowed to fit, the settings from capture/palettes.json ("window": 0 or "tube": 0 is that light off).
"""
import base64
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
from timing import color_demo, DISSOLVE  # noqa: E402

SHELL = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe"
PREVIEW = "http://localhost:4211/api/projects/agentic-chess-film-sandbox/preview"
PALETTES = json.loads((ROOT / "capture/palettes.json").read_text(encoding="utf-8"))
FRAMES = ROOT / "capture" / "frames-colors"
FPS = 30
# Seconds of the shot: the colours play over its own camera move, the lights over a second angle set here.
# Every frame is drawn at its exact time by the scene itself. The preview's seek snaps to 30 frames a second, so
# slowing the shot through it repeats pictures and looks choppy.
COLOUR_PASS, LIGHT_PASS = (2.5, 5.8), (2.7, 5.3)
ANGLE = {"from": [-46, 6, 57], "to": [-34, 7, 50], "look": [4, 12, -30], "lensMm": 32}  # window left, tube right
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

    def set_(pattern, value):
        nonlocal s
        s, n = re.subn(pattern, value, s, count=1)
        assert n == 1, pattern

    if p.get("window") == 0:  # no light from it, nothing to see but a dark pane, nothing in the reflections
        set_(r"\bwindowIntensity: [\d.]+,", "windowIntensity: 0,")
        set_(r"winMat\.color\.setRGB\([^)]*\);", "winMat.color.setRGB(0.006, 0.006, 0.006);")
        set_(r"\bamber: \[[^\]]*\],", "amber: [0, 0, 0],")
    if p.get("tube") == 0:  # the tube, its key, its highlight, its fill and the glow it puts on the glass
        set_(r"\bteal: \[[^\]]*\],", "teal: [0, 0, 0],")
        set_(r"\bfill: [\d.]+,", "fill: 0.03,")
        set_(r"shardRim\.value = [^;]+;", "shardRim.value = 0.12;")
    return s


HTML = urllib.request.urlopen(PREVIEW, timeout=60).read().decode("utf-8")
start, length, switches = color_demo()
total = round(length * FPS)
which = [sum(n / FPS >= t for t in switches) for n in range(total)]  # palette for each frame
# the two passes overlap by the length of the cross dissolve: the first runs on past its start, the second begins there
split = round((switches[5] - DISSOLVE / 2) * FPS)
over = round(DISSOLVE * FPS)
jobs = [(min(which[n], 5), 0, n) for n in range(split + over)] + [(max(which[n], 6), 1, n) for n in range(split, total)]


def shot_time(n, second):
    (a, b), k = (LIGHT_PASS, (n - split) / (total - split)) if second else (COLOUR_PASS, n / (split + over))
    return a + (b - a) * k


def film(k):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(SHELL), args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        body = variant(PALETTES[k], HTML)
        end = body.index("</script>", body.index('data-hf-inlined-src="assets/scatter-scene.js"')) + 9
        body = body[:end] + "<script>(()=>{const m=window.CFScatter.mount;window.CFScatter.mount=(...a)=>{const v=m(...a);window.__view=v;return v;};})();</script>" + body[end:]
        page.route(PREVIEW, lambda route: route.fulfill(status=200, content_type="text/html; charset=utf-8", body=body))
        page.goto(PREVIEW, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(14000)
        for second, n in ((second, n) for palette, second, n in jobs if palette == k):
            out = FRAMES / str(second) / f"{n - split * second:04d}.jpg"
            if not second:  # the shot's own camera, with its titles
                page.evaluate("t => { window.__player.renderSeek(t); window.__view.renderAt(t); }", shot_time(n, second))
                page.wait_for_timeout(60)
                page.screenshot(path=str(out), type="jpeg", quality=93)
                continue
            u = (n - split) / max(total - split - 1, 1)
            u = u * u * (3 - 2 * u)
            cam = {"pos": [a + (b - a) * u for a, b in zip(ANGLE["from"], ANGLE["to"])], "look": ANGLE["look"],
                   "lensMm": ANGLE["lensMm"], "aperture": 4200, "focus": 60, "autoFocus": True}
            url = page.evaluate("""([cam, t]) => { window.__view.rig.setFree(cam); window.__view.renderAt(t);
                return document.getElementById('scatter-canvas').toDataURL('image/jpeg', 0.93); }""", [cam, shot_time(n, second)])
            out.write_bytes(base64.b64decode(url.split(",")[1]))
        browser.close()
    return k


shutil.rmtree(FRAMES, ignore_errors=True)
for sub_ in ("0", "1"):
    (FRAMES / sub_).mkdir(parents=True)
with ThreadPoolExecutor(2) as pool:  # two browsers: they share the graphics card
    for k in pool.map(film, sorted({palette for palette, _, _ in jobs})):
        print("palette", k, flush=True)
bars = "drawbox=x=0:y=0:w=iw:h=138:color=black:t=fill,drawbox=x=0:y=ih-138:w=iw:h=138:color=black:t=fill"  # 2.39 letterbox
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(FRAMES / "0" / "%04d.jpg"),
                "-framerate", str(FPS), "-i", str(FRAMES / "1" / "%04d.jpg"), "-filter_complex",
                f"[0]format=yuv420p[a];[1]{bars},format=yuv420p[b];[a][b]xfade=transition=fade:duration={DISSOLVE}:offset={split / FPS:.4f}",
                "-c:v", "libx264", "-crf", "16", "-g", "30", "-pix_fmt", "yuv420p", str(ROOT / "assets/video/colors.mp4")], check=True)
print("colors.mp4", total, "frames")
