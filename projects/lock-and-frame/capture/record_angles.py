"""The same break seen by four cameras set in the rig, for the "camera control" section.

python capture/record_angles.py       uses the rig in ../agentic-chess-film-sandbox

One key is set for each camera and nothing is saved: the sandbox's camera.json is never written.
Writes assets/video/angles.mp4, the four pictures in a 2 x 2 grid.
"""
import os
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SANDBOX = ROOT.parent / "agentic-chess-film-sandbox"
SHELL = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe"
FRAMES = ROOT / "capture" / "frames-angles"
FIRST, LAST, COUNT = 0.9, 5.4, 135  # film seconds, frames
# drags: button, dx, dy. wheel: ticks toward the scene
CAMERAS = {
    "wide": [],
    "behind": [("left", -320, 0), ("left", -310, 0)],
    "above": [("left", -320, 0), ("left", -310, 0), ("left", 0, 230)],
    "close": [("left", -320, 0), ("left", -310, 0), ("wheel", 7, -70), ("right", 150, 20)],
}


def scrub(page, t):
    page.eval_on_selector("#scrub", "(el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); }", t)


def film(name):
    """One camera: frame it at 1.0 s as in the rig-fly footage, key it, then step through the film."""
    (FRAMES / name).mkdir(parents=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(SHELL), args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        page = browser.new_page(viewport={"width": 1536, "height": 864})  # the page size of the rig-fly footage
        # start from no keys, and refuse to save
        page.route("**/api/camera", lambda r: r.fulfill(json={"version": 1, "keys": []}) if r.request.method == "GET" else r.abort())
        page.goto("http://localhost:4199/rig")
        page.wait_for_selector("#loading", state="hidden", timeout=90000)
        page.wait_for_timeout(1500)
        scrub(page, 1.0)
        box = page.locator("#frame").bounding_box()
        mid = (box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.55)
        for kind, a, b in CAMERAS[name]:
            if kind == "wheel":
                page.mouse.move(*mid)
                for _ in range(a):
                    page.mouse.wheel(0, b)
                continue
            page.mouse.move(mid[0] - a / 2, mid[1] - b / 2)
            page.mouse.down(button=kind)
            for i in range(1, 21):
                page.mouse.move(mid[0] - a / 2 + a * i / 20, mid[1] - b / 2 + b * i / 20)
            page.mouse.up(button=kind)
        if CAMERAS[name]:
            page.click("#add")
        # the picture without the page's labels, cut to its 2.39 shape
        h = box["width"] / 2.388
        clip = {"x": box["x"], "y": box["y"] + (box["height"] - h) / 2 + 2, "width": box["width"], "height": h - 4}
        page.mouse.move(5, 860)
        page.add_style_tag(content="#frame > :not(#view):not(canvas) { opacity: 0 !important }")
        for n in range(COUNT):
            scrub(page, FIRST + (LAST - FIRST) * n / (COUNT - 1))
            page.screenshot(path=str(FRAMES / name / f"{n:04d}.jpg"), type="jpeg", quality=92, clip=clip)
        browser.close()
    return name


shutil.rmtree(FRAMES, ignore_errors=True)
server = subprocess.Popen(["node", "tools/camera-rig/server.mjs"], cwd=SANDBOX, env={**os.environ, "RIG_PORT": "4199"})
try:
    time.sleep(1.5)
    with ThreadPoolExecutor(2) as pool:  # two browsers at once: the graphics card is shared
        for done in pool.map(film, CAMERAS):
            print(done, flush=True)
finally:
    server.terminate()

inputs = [a for name in CAMERAS for a in ("-framerate", "30", "-i", str(FRAMES / name / "%04d.jpg"))]
grid = ";".join(f"[{i}]scale=900:376:flags=lanczos[v{i}]" for i in range(4)) + ";[v0][v1][v2][v3]xstack=inputs=4:layout=0_0|912_0|0_388|912_388:fill=0x0F1315"
subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", grid, "-c:v", "libx264", "-crf", "15", "-g", "30",
                "-pix_fmt", "yuv420p", str(ROOT / "assets/video/angles.mp4")], check=True)
print("angles.mp4")
