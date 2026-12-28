"""The camera footage, recorded frame by frame and timed to the narration it was made for (rig-record.json).

python capture/record_rig.py [fly]    ("fly": only rig-fly.mp4) needs a Studio preview of ../agentic-chess-film-sandbox on port 4211

Works on the sandbox copy only. It saves demo keys there, records, then puts the copy's
camera.json back. Writes assets/video/rig-fly.mp4, rig-keys.mp4, rig-save.mp4, pair-rig.mp4,
pair-studio.mp4, film-move.mp4 (the composition itself playing the saved move, full size)
and capture/rig-saved.json (the file the rig wrote).
"""
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
CAPTURE = ROOT / "capture"
SANDBOX = ROOT.parent / "agentic-chess-film-sandbox"
CAMERA = SANDBOX / "assets" / "camera.json"
SHELL = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe"
FPS = 30
SCALE = 1.25  # page pixels -> video pixels
# The footage is timed to the wording it was recorded to, kept in rig-record.json. The video's lines have changed since,
# and build.py fits this footage to them, so recording it again reproduces the same clips and the same saved move.
RECORDED = json.loads((CAPTURE / "rig-record.json").read_text(encoding="utf-8"))
SC = {sid: {"vo": RECORDED["vo"][sid], "dur": RECORDED["dur"][sid]} for sid in RECORDED["vo"]}


def seconds(line_id):
    return RECORDED["seconds"][line_id]


def at(scene, line_id, text=None, nth=0):
    """Scene time of a word (or of the line's start)."""
    if not text:
        return SC[scene]["vo"][line_id]
    hits = [w for w in RECORDED["words"][line_id] if w["text"].strip(".,?!-").lower() == text.lower()]
    return SC[scene]["vo"][line_id] + hits[nth]["start"]


class Recorder:
    """One screenshot per frame into a folder, then a video."""

    def __init__(self, page, name, clip=None):
        self.page, self.name, self.clip, self.n = page, name, clip, 0
        self.dir = CAPTURE / f"frames-{name}"
        shutil.rmtree(self.dir, ignore_errors=True)
        self.dir.mkdir()

    @property
    def t(self):
        return self.n / FPS

    def shot(self):
        args = {"path": str(self.dir / f"f{self.n:04d}.jpg"), "type": "jpeg", "quality": 92}
        if self.clip:
            args["clip"] = self.clip
        self.page.screenshot(**args)
        self.n += 1

    def until(self, t, step=None):
        """Records up to time t; step(k) runs before each frame with k going 0..1, eased."""
        n = max(int(round(t * FPS)) - self.n, 0)
        for i in range(1, n + 1):
            if step:
                step(0.5 - 0.5 * math.cos(math.pi * i / n))
            self.shot()

    def write(self):
        out = ROOT / "assets" / "video" / f"{self.name}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(self.dir / "f%04d.jpg"),
                        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-crf", "17", "-g", "30",
                        "-pix_fmt", "yuv420p", str(out)], check=True)
        print(self.name, self.n, "frames", round(self.t, 2), "s", flush=True)


CURSOR = """() => {
  const c = document.createElement('div'); c.id = 'demo-cursor';
  c.style.cssText = 'position:fixed;left:-50px;top:-50px;z-index:99999;pointer-events:none;width:0;height:0';
  c.innerHTML = '<div id="demo-ring" style="position:absolute;left:-22px;top:-22px;width:40px;height:40px;border-radius:50%;border:3px solid #D98A2B;background:rgba(217,138,43,.25);opacity:0"></div>'
    + '<svg width="30" height="30" viewBox="0 0 24 24" style="position:absolute;left:-4px;top:-2px"><path d="M4 2l15 12h-7l-3.5 7z" fill="#fff" stroke="#000" stroke-width="1.4"/></svg>';
  document.body.appendChild(c);
}"""


class Hand:
    """A visible pointer that does the dragging, sliding and clicking."""

    def __init__(self, page):
        self.page, self.x, self.y = page, 760.0, 700.0
        page.evaluate(CURSOR)
        self.at(self.x, self.y)

    def at(self, x, y, down=False):
        self.x, self.y = x, y
        self.page.evaluate("([x, y, d]) => { const c = document.getElementById('demo-cursor'); c.style.left = x + 'px'; c.style.top = y + 'px';"
                           " document.getElementById('demo-ring').style.opacity = d ? 1 : 0; }", [x, y, down])

    def go(self, rec, t, to, down=False):
        a, b = self.x, self.y
        rec.until(t, lambda k: self.at(a + (to[0] - a) * k, b + (to[1] - b) * k, down))

    def drag(self, rec, t, start, delta, button="left"):
        self.page.mouse.move(*start)
        self.page.mouse.down(button=button)

        def step(k):
            x, y = start[0] + delta[0] * k, start[1] + delta[1] * k
            self.page.mouse.move(x, y)
            self.at(x, y, True)

        rec.until(t, step)
        self.page.mouse.up(button=button)
        self.at(self.x, self.y)


def centre(page, selector):
    b = page.locator(selector).bounding_box()
    return (b["x"] + b["width"] / 2, b["y"] + b["height"] / 2)


def set_input(page, selector, value):
    page.eval_on_selector(selector, "(el, v) => { el.value = v; el.dispatchEvent(new Event('input', {bubbles: true})); }", value)


def slide(page, rec, hand, t, selector, to):
    """Moves a slider to a value with the pointer riding its knob."""
    start = float(page.eval_on_selector(selector, "el => el.value"))
    lo, hi = [float(page.eval_on_selector(selector, f"el => el.{k}")) for k in ("min", "max")]
    b = page.locator(selector).bounding_box()

    def step(k):
        v = start + (to - start) * k
        set_input(page, selector, v)
        hand.at(b["x"] + 8 + (b["width"] - 16) * (v - lo) / (hi - lo), b["y"] + b["height"] / 2, True)

    rec.until(t, step)
    hand.at(hand.x, hand.y)


def scrubber(page, a, b):
    return lambda k: set_input(page, "#scrub", a + (b - a) * k)


def open_rig(browser):
    page = browser.new_page(viewport={"width": 1536, "height": 864}, device_scale_factor=SCALE)
    page.goto("http://localhost:4199/rig")
    page.wait_for_selector("#loading", state="hidden", timeout=90000)
    page.wait_for_timeout(2500)
    return page


original = CAMERA.read_text(encoding="utf-8")
(CAPTURE / "camera-sandbox.json").write_text(original, encoding="utf-8")
CAMERA.write_text('{ "version": 1, "keys": [] }\n', encoding="utf-8")
server = subprocess.Popen(["node", "tools/camera-rig/server.mjs"], cwd=SANDBOX, env={**os.environ, "RIG_PORT": "4199"})
try:
    time.sleep(1.5)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=str(SHELL), args=["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"])
        page = open_rig(browser)
        set_input(page, "#scrub", 1.0)
        hand = Hand(page)
        box = page.locator("#frame").bounding_box()
        mid = (box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.55)

        def wheel_in(rec, t, ticks, delta):
            done = []

            def step(k):
                hand.at(*mid, True)
                while len(done) < int(k * ticks + 0.001):
                    page.mouse.move(*mid)
                    page.mouse.wheel(0, delta)
                    done.append(1)

            rec.until(t, step)
            hand.at(*mid)

        def drag_from(rec, start_at, end_at, delta, button="left"):
            """Moves to where the drag should begin, then drags between the two times."""
            start = (mid[0] - delta[0] / 2, mid[1] - delta[1] / 2)
            hand.go(rec, start_at, start)
            hand.drag(rec, end_at, start, delta, button)

        # ---- flying around (scene "rig") ----
        rec = Recorder(page, "rig-fly")
        drag_from(rec, at("rig", "fly1", "drag"), at("rig", "fly1", "keep") - 0.2, (-320, 0))
        drag_from(rec, at("rig", "fly1", "keep") + 0.3, at("rig", "fly1") + seconds("fly1") + 0.2, (-310, 0))
        drag_from(rec, at("rig", "fly2", "drag"), at("rig", "fly2", "drag", 1) - 0.4, (0, 230))
        drag_from(rec, at("rig", "fly2", "drag", 1), at("rig", "fly2") + seconds("fly2") + 0.2, (0, -215))
        hand.go(rec, at("rig", "fly3", "scroll"), mid)
        wheel_in(rec, at("rig", "fly3") + seconds("fly3") + 0.2, 7, -70)
        hand.go(rec, at("rig", "fly4", "lens") - 0.1, centre(page, "#lens"))
        slide(page, rec, hand, at("rig", "fly4", "blur") - 0.15, "#lens", 44)
        slide(page, rec, hand, at("rig", "fly4", "focus") - 0.15, "#blur", 9000)
        hand.go(rec, at("rig", "fly4", "focus") + 0.2, centre(page, "#auto"))
        page.click("#auto")
        slide(page, rec, hand, at("rig", "fly4", "focus") + 1.3, "#focus", 90)
        rec.until(SC["rig"]["dur"])
        rec.write()
        page.click("#auto")
        set_input(page, "#blur", 4200)
        if "fly" in sys.argv[1:]:  # only the flying clip was asked for
            raise SystemExit

        # ---- keys and playback (scene "rigkeys") ----
        set_input(page, "#lens", 36)
        hand.at(hand.x, hand.y)
        rec = Recorder(page, "rig-keys")
        rec.until(at("rigkeys", "key1"), scrubber(page, 1.0, 0.07))
        drag_from(rec, at("rigkeys", "key1", "find"), at("rigkeys", "key1", "set") - 0.3, (270, -40))
        hand.go(rec, at("rigkeys", "key1", "set"), centre(page, "#add"))
        page.click("#add")
        hand.go(rec, at("rigkeys", "key1", "jump"), centre(page, "#scrub"))
        rec.until(at("rigkeys", "key1", "move"), scrubber(page, 0.07, 3.0))
        drag_from(rec, at("rigkeys", "key1", "move") + 0.3, at("rigkeys", "key1", "set", 1) - 0.3, (250, 45))
        wheel_in(rec, at("rigkeys", "key1", "set", 1) - 0.1, 3, -70)
        hand.go(rec, at("rigkeys", "key1", "another"), centre(page, "#add"))
        page.click("#add")
        rec.until(at("rigkeys", "key1", "one", 1), scrubber(page, 3.0, 5.8))
        drag_from(rec, at("rigkeys", "key1", "one", 1) + 0.2, at("rigkeys", "key1", "more") + 0.6, (200, -50))
        hand.go(rec, at("rigkeys", "key2") - 0.5, centre(page, "#add"))
        page.click("#add")
        hand.go(rec, at("rigkeys", "key2", "play"), centre(page, "#play"))
        set_input(page, "#scrub", 0.07)
        hand.at(hand.x, hand.y, True)
        rec.until(at("rigkeys", "key2", "play") + 0.25)
        hand.at(hand.x, hand.y)
        run_from, run_to = rec.t, SC["rigkeys"]["dur"] - 0.6
        rec.until(run_to, lambda k: set_input(page, "#scrub", 0.07 + (6.0 - 0.07) * min((rec.t - run_from) / (run_to - run_from), 1)))
        rec.until(SC["rigkeys"]["dur"])
        rec.write()

        # ---- save (scene "rigfilm", until "Hyperframes") ----
        rec = Recorder(page, "rig-save")
        save_end = at("rigfilm", "film1", "Hyperframes")
        rec.until(at("rigfilm", "film1"), scrubber(page, 6.0, 2.0))
        hand.go(rec, at("rigfilm", "film1", "save"), centre(page, "#save"))
        hand.at(*centre(page, "#save"), True)
        page.click("#save")
        rec.until(rec.t + 0.2)
        hand.at(hand.x, hand.y)
        rec.until(save_end)
        rec.write()
        page.close()

        saved = CAMERA.read_text(encoding="utf-8")
        (CAPTURE / "rig-saved.json").write_text(saved, encoding="utf-8")
        assert len(json.loads(saved)["keys"]) == 3, saved

        # ---- the same move in both, until film2 starts ----
        length = round((at("rigfilm", "film2") - 0.2 - save_end) * 30) / 30
        run = length - 0.4

        def shot_time(rec):
            return 0.07 + (6.0 - 0.07) * min(rec.t / run, 1.0)

        page = open_rig(browser)
        frame, bar = page.locator("#frame").bounding_box(), page.locator("#scrub").bounding_box()
        left, top = frame["x"] - 6, frame["y"] - 6
        clip = {"x": left, "y": top, "width": frame["width"] + 12, "height": bar["y"] + bar["height"] + 10 - top}
        set_input(page, "#scrub", 0.07)
        page.wait_for_timeout(500)
        rec = Recorder(page, "pair-rig", clip)
        for _ in range(int(round(length * FPS))):
            set_input(page, "#scrub", shot_time(rec))
            page.wait_for_timeout(40)
            rec.shot()
        rec.write()
        page.close()

        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto("http://localhost:4211/#project/agentic-chess-film-sandbox")
        page.wait_for_timeout(15000)

        def bar_x(t):
            return 421 + 1044 * t / 9.5

        page.mouse.move(bar_x(0.07), 669)
        page.mouse.down()
        page.wait_for_timeout(1500)
        rec = Recorder(page, "pair-studio", {"x": 400, "y": 92, "width": 1080, "height": 612})
        for _ in range(int(round(length * FPS))):
            page.mouse.move(bar_x(shot_time(rec)), 669)
            page.wait_for_timeout(120)
            rec.shot()
        page.mouse.up()
        rec.write()
        page.close()

        # ---- the composition itself, full size, playing the saved move ----
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto("http://localhost:4211/api/projects/agentic-chess-film-sandbox/preview")
        page.wait_for_timeout(14000)
        rec = Recorder(page, "film-move")
        for n in range(285):
            page.evaluate("t => window.__player.renderSeek(t)", n / FPS)
            page.wait_for_timeout(60)
            rec.shot()
        rec.write()
        browser.close()
finally:
    server.terminate()
    CAMERA.write_text(original, encoding="utf-8")
