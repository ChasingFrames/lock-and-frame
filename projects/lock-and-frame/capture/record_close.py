"""The closing shot: the film's own camera move, with the window and then the tube dimmed and brought back.

(The move saved in the rig pans the window out of frame after two seconds, so the dimming could not be seen.)

python capture/record_close.py       needs a preview of ../agentic-chess-film-sandbox on port 4211

The browser is handed a copy of the preview page whose scene reads two dimmer values; the sandbox file is never
written. Every frame is drawn at its exact time, so slowing the shot does not repeat pictures.
Writes assets/video/close-dim.mp4, exactly as long as its place in the close.
"""
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from timing import layout  # noqa: E402

SHELL = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe"
PREVIEW = "http://localhost:4211/api/projects/agentic-chess-film-sandbox/preview"
MOVE = {"version": 1, "keys": []}  # no keys: the film's own move, window and tube both in frame
FRAMES = ROOT / "capture" / "frames-close"
FPS = 30
FILM_FROM, FILM_TO = 1.8, 7.2  # seconds of the shot spread over the clip
WINDOW_LOW, TUBE_LOW = 0.0, 0.01  # how far each dimmer goes down
# seconds into the clip: starts down, reaches the bottom, starts back up, is back
WINDOW = (2.0, 3.4, 4.4, 5.6)  # under the question
TUBE = (6.6, 8.0, 9.0, 10.4)   # under "you need a rig to grab it with"


def dimmer(t, points, low):
    a, b, c, d = points
    ease = lambda x: x * x * (3 - 2 * x)
    if t <= a or t >= d:
        return 1.0
    if t < b:
        return 1 - (1 - low) * ease((t - a) / (b - a))
    if t <= c:
        return low
    return low + (1 - low) * ease((t - c) / (d - c))


def patched(html):
    def put(after, extra):
        nonlocal html
        assert html.count(after) == 1, after
        html = html.replace(after, after + extra)

    put("const lvl = tubeLevel(t)", " * window.__dim.tube")
    # The glossy board shows both lights as reflections, baked once at full brightness. Keep the baker alive and
    # bake them again each frame at the dimmed levels, or the board stays lit by a window that has gone dark.
    put("const envLit = pmrem.fromScene(envScene, 0.015, 1, 600).texture;", " window.__env = { pmrem, envScene };")
    assert html.count("pmrem.dispose();") == 1
    html = html.replace("pmrem.dispose();", "")
    put("scene.environmentIntensity = lvl > 0.01 ? 0.25 + 0.75 * lvl : 1;",
        """ winArea.intensity = CFG.windowIntensity * window.__dim.win; winMat.color.setScalar(1.25 * window.__dim.win);
        { const e = window.__env, [tubeInRoom, windowInRoom] = e.envScene.children, t26 = 26 * lvl, w7 = 7 * window.__dim.win;
          tubeInRoom.visible = true; tubeInRoom.material.color.setRGB(teal.r * t26, teal.g * t26, teal.b * t26);
          windowInRoom.material.color.setRGB(amber.r * w7, amber.g * w7, amber.b * w7);
          if (e.baked) e.baked.dispose();
          e.baked = e.pmrem.fromScene(e.envScene, 0.015, 1, 600);
          scene.environment = e.baked.texture; scene.environmentIntensity = 1; }""")
    end = html.index("</script>", html.index('data-hf-inlined-src="assets/scatter-scene.js"')) + 9
    return (html[:end] + "<script>window.__dim={win:1,tube:1};(()=>{const m=window.CFScatter.mount;window.CFScatter.mount=(...a)=>"
            "{const v=m(...a);window.__view=v;return v;};})();</script>" + html[end:])


scene = layout()[0]["close"]
length = scene["vo"]["end2"] - 0.3  # the clip runs until the ending takes over (build.py: `second`)
total = round(length * FPS)
body = patched(urllib.request.urlopen(PREVIEW, timeout=60).read().decode("utf-8"))
shutil.rmtree(FRAMES, ignore_errors=True)
FRAMES.mkdir()
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=str(SHELL), args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.route(PREVIEW, lambda route: route.fulfill(status=200, content_type="text/html; charset=utf-8", body=body))
    page.goto(PREVIEW, wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(14000)
    page.evaluate("doc => window.__view.rig.setKeys(doc)", MOVE)
    for n in range(total):
        now = n / FPS
        page.evaluate("""([t, win, tube]) => { window.__dim = { win, tube }; window.__player.renderSeek(t);
            window.__view.renderAt(t); window.__view.rig.redraw(); }""",
                      [FILM_FROM + (FILM_TO - FILM_FROM) * n / total, dimmer(now, WINDOW, WINDOW_LOW), dimmer(now, TUBE, TUBE_LOW)])
        page.wait_for_timeout(40)
        page.screenshot(path=str(FRAMES / f"{n:04d}.jpg"), type="jpeg", quality=93)
    browser.close()
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(FRAMES / "%04d.jpg"), "-c:v", "libx264", "-crf", "16",
                "-g", "30", "-pix_fmt", "yuv420p", str(ROOT / "assets/video/close-dim.mp4")], check=True)
print("close-dim.mp4", total, "frames")
