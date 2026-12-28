"""Records the browser-based steps with a headless browser, one screenshot per frame.

python capture/record.py cad <viewer urls>  the pieces in text-to-cad's CAD Viewer, orbiting
python capture/record.py studio               the HyperFrames preview of ../agentic-chess-film-sandbox (port 4211), with one light recoloured
python capture/record.py rig                the camera rig, on the sandbox copy in ../agentic-chess-film-sandbox

The rig is only looked at and moved; Save is never pressed.
"""
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
CAPTURE = ROOT / "capture"
SANDBOX = CAPTURE.parent.parent / "agentic-chess-film-sandbox"
SHELL = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe"
FPS = 30
mode = sys.argv[1]
frames = CAPTURE / f"frames-{mode}"
shutil.rmtree(frames, ignore_errors=True)
frames.mkdir()
count = 0


def shoot(page, n=1):
    global count
    for _ in range(n):
        page.screenshot(path=str(frames / f"f{count:04d}.jpg"), type="jpeg", quality=92)
        count += 1


def ease(x):
    return 0.5 - 0.5 * math.cos(math.pi * x)


def drag(page, start, end, seconds, button="left"):
    page.mouse.move(*start)
    page.mouse.down(button=button)
    n = int(seconds * FPS)
    for i in range(1, n + 1):
        k = ease(i / n)
        page.mouse.move(start[0] + (end[0] - start[0]) * k, start[1] + (end[1] - start[1]) * k)
        shoot(page)
    page.mouse.up(button=button)


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=str(SHELL), args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    if mode == "cad":
        for url in sys.argv[2:]:  # one model each: open, turn it, a small push in
            page.goto(url)
            page.wait_for_timeout(7000)
            shoot(page, 8)
            drag(page, (900, 560), (1250, 545), 1.8)
            for _ in range(8):
                page.mouse.move(960, 540)
                page.mouse.wheel(0, -20)
                shoot(page, 2)
            shoot(page, 8)
    elif mode == "studio":
        scene_js = SANDBOX / "assets" / "scatter-scene.js"
        original = scene_js.read_text(encoding="utf-8")
        line = "teal: [0.16, 0.74, 0.86],"
        assert line in original

        def seek(a, b, seconds):  # drag the player's scrub bar between two times
            drag(page, (421 + 1044 * a / 9.5, 669), (421 + 1044 * b / 9.5, 669), seconds)

        # Studio's lint reads the camera rig's own page as a video file; set it aside so the badge is honest
        rig_page = SANDBOX / "tools" / "camera-rig" / "index.html"
        aside = rig_page.with_suffix(".aside")
        try:
            rig_page.rename(aside)
            page.goto("http://localhost:4211/#project/agentic-chess-film-sandbox")
            page.wait_for_timeout(12000)
            page.get_by_role("button", name="Switch to dark theme").click()  # no white window in the video
            page.wait_for_timeout(2500)
            seek(0.0, 3.2, 1.6)
            seek(3.2, 2.2, 0.8)
            shoot(page, 30)
            scene_js.write_text(original.replace(line, "teal: [0.90, 0.10, 0.62],"), encoding="utf-8")
            for _ in range(75):
                shoot(page)
            page.wait_for_timeout(5000)
            seek(0.0, 2.2, 1.4)
            seek(2.2, 4.4, 2.4)
            shoot(page, 30)
        finally:
            scene_js.write_text(original, encoding="utf-8")
            if aside.exists():
                aside.rename(rig_page)
    else:
        server = subprocess.Popen(["node", "tools/camera-rig/server.mjs"], cwd=SANDBOX, env={**__import__("os").environ, "RIG_PORT": "4199"})
        try:
            time.sleep(1.5)
            page.goto("http://localhost:4199/rig")
            page.wait_for_selector("#loading", state="hidden", timeout=90000)
            time.sleep(2)

            def scrub(a, b, seconds):
                n = int(seconds * FPS)
                for i in range(1, n + 1):
                    page.eval_on_selector("#scrub", "(el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); }", a + (b - a) * ease(i / n))
                    shoot(page)

            box = page.locator("#frame").bounding_box()
            mid = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            shoot(page, 10)
            scrub(0.07, 2.13, 1.6)
            drag(page, mid, (mid[0] + 45, mid[1] + 6), 1.8)
            page.keyboard.press("k")
            shoot(page, 20)
            scrub(2.13, 5.2, 1.8)
            drag(page, mid, (mid[0] - 35, mid[1] - 5), 1.8)
            page.keyboard.press("k")
            shoot(page, 20)
            scrub(5.2, 1.2, 1.2)
            page.click("#play")
            start = time.time()
            while time.time() - start < 7:
                shoot(page)
        finally:
            server.terminate()
    browser.close()

out = ROOT / "assets" / "video" / f"{mode}.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(frames / "f%04d.jpg"), "-c:v", "libx264",
                "-crf", "17", "-g", "30", "-pix_fmt", "yuv420p", str(out)], check=True)
print(mode, count, "frames ->", out.name, "errors:", errors[:3])
