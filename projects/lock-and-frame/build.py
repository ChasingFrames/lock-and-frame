"""Writes index.html and compositions/*.html from script.json, the narration and its word times.

python build.py     edit this file, timing.py or script.json, never the generated HTML

Every graphic is cued to a spoken word (capture/words/<line>.json), so a rewritten line needs
new audio (capture/vo.py), then capture/record_rig.py if it is a camera line, then this.
The background is the drifting one from the lighting video (../lighting-practicals/build.mjs).
"""
import array
import math
import json
import subprocess
from pathlib import Path

from timing import layout, seconds, word, PUSH, map_shots, color_demo

ROOT = Path(__file__).resolve().parent
VIDEO = ROOT / "assets" / "video"
IMG = ROOT / "assets" / "img"
W, H = 1920, 1080

script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
LEN = {l["id"]: seconds(l["id"]) for l in script["lines"]}
SC, TOTAL = layout()
scenes = list(SC.values())
vo = {i: s["start"] + t for s in scenes for i, t in s["vo"].items()}


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def cue(sid, line_id, text=None, nth=0):
    """Scene time at which `text` is spoken (or the line starts)."""
    return SC[sid]["vo"][line_id] + (word(line_id, text, nth) if text else 0.0)


MADE = ROOT / "capture" / "retimed.json"  # what each stretched clip was made from, so unchanged ones are kept
made = json.loads(MADE.read_text(encoding="utf-8")) if MADE.exists() else {}


def retimed(src, first, last, length, name):
    """The stretch first..last (seconds) of src, slowed or sped to run for `length` seconds."""
    out = VIDEO / f"{name}.mp4"
    recipe = [src, first, last, round(length, 3), (VIDEO / src).stat().st_mtime]
    if made.get(name) != recipe or not out.exists():
        ffmpeg("-ss", first, "-t", last - first, "-i", VIDEO / src, "-an", "-vf",
               f"setpts={length / (last - first):.4f}*(PTS-STARTPTS),fps=30,tpad=stop_mode=clone:stop_duration=0.5",
               "-t", f"{length:.3f}", "-c:v", "libx264", "-crf", "17", "-g", "30", "-pix_fmt", "yuv420p", out)
        made[name] = recipe
        MADE.write_text(json.dumps(made, indent=1), encoding="utf-8")
    return f"assets/video/{name}.mp4"


def remap(src, pieces, name):
    """Stretches of src, each slowed or sped to a new length and joined: (from, to, new seconds) for each."""
    out = VIDEO / f"{name}.mp4"
    recipe = [src, [[round(v, 3) for v in p] for p in pieces], (VIDEO / src).stat().st_mtime]
    if made.get(name) != recipe or not out.exists():
        chains = "".join(f"[0:v]trim={a:.3f}:{b:.3f},setpts={n / (b - a):.5f}*(PTS-STARTPTS),fps=30,"
                         f"tpad=stop_mode=clone:stop_duration=1,trim=0:{n:.3f},setpts=PTS-STARTPTS[p{i}];" for i, (a, b, n) in enumerate(pieces))
        ffmpeg("-i", VIDEO / src, "-filter_complex", chains + "".join(f"[p{i}]" for i in range(len(pieces))) + f"concat=n={len(pieces)}:v=1[v]",
               "-map", "[v]", "-c:v", "libx264", "-crf", "17", "-g", "30", "-pix_fmt", "yuv420p", out)
        made[name] = recipe
        MADE.write_text(json.dumps(made, indent=1), encoding="utf-8")
    return f"assets/video/{name}.mp4"


# ---- footage -------------------------------------------------------------------------------
videos, images, drifts = [], [], []


def video(vid, src, start, dur, box=(0, 0, W, H), z=1, fit="cover"):
    x, y, w, h = box
    videos.append(f'<video id="{vid}" class="clip" src="{src}" muted playsinline data-start="{start:.4f}" data-duration="{dur:.4f}" '
                  f'data-media-start="0" data-track-index="{z}" data-track-kind="video" '
                  f'style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;object-fit:{fit};z-index:{z}"></video>')


def image(iid, src, start, dur, box, z=2, drift=0.0, lane=None):
    x, y, w, h = box
    images.append(f'<img id="{iid}" class="clip" src="{src}" alt="" data-start="{start:.4f}" data-duration="{dur:.4f}" data-track-index="{lane or z}" '
                  f'style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;object-fit:contain;z-index:{z}">')
    if drift:
        drifts.append(f'tl.fromTo("#{iid}", {{ scale: 1 }}, {{ scale: {1 + drift}, duration: {dur:.3f}, ease: "none", immediateRender: false }}, {start:.3f});')


# -- open: the answer first
o = SC["open"]
video("v-open", retimed("film-move.mp4", 0.0, 9.5, o["dur"], "p-open"), o["start"], o["dur"])

# four machines (python map/render.py), each pushing the last one out: the catalog's page-slide move
shots = map_shots()
for n, (t0, t1) in enumerate(shots, 1):
    video(f"v-map-{n}", f"assets/video/map-{n}.webm", SC["map"]["start"] + t0, t1 - t0, z=3 + (n + 1) % 2)
    if n > 1:
        drifts.append(f'tl.fromTo("#v-map-{n}", {{ xPercent: 100 }}, {{ xPercent: 0, duration: {PUSH}, ease: "power3.inOut", immediateRender: false }}, {SC["map"]["start"] + t0:.3f});')
    if n < len(shots):
        drifts.append(f'tl.to("#v-map-{n}", {{ xPercent: -28, scale: .94, opacity: 0, duration: {PUSH}, ease: "power3.inOut" }}, {SC["map"]["start"] + shots[n][0]:.3f});')

# -- CAD
s = SC["cad"]
x_at, X = cue("cad", "cad2") - 0.65, 1.0  # the cross dissolve from the pieces to the ball
video("v-wire-cad", "assets/video/wire-cad.webm", s["start"], x_at + X, (640, 170, 1216, 684))  # python wire/render.py cad
# the pieces open the section on their own, centred, then make room for the code box
box_at = cue("cad", "cad1", "code") - 1.1  # after the last piece has filled
drifts.append(f'tl.fromTo("#v-wire-cad", {{ x: -200 }}, {{ x: 0, duration: .9, ease: "power3.inOut" }}, {s["start"] + box_at:.3f});')
video("v-wire-ball", "assets/video/wire-ball.webm", s["start"] + x_at, s["dur"] - x_at, (660, 90, 1200, 900), z=3)  # python wire/render.py ball
for vid, a, b in (("v-wire-cad", 1, 0), ("v-wire-ball", 0, 1)):
    drifts.append(f'tl.fromTo("#{vid}", {{ opacity: {a} }}, {{ opacity: {b}, duration: {X}, ease: "sine.inOut", immediateRender: false }}, {s["start"] + x_at:.3f});')

# -- Blender
s = SC["blender"]
b1 = cue("blender", "sim2") - 0.3
mcp = cue("blender", "sim1b") - 0.25  # the crash plays again under the connector line, so neither pass crawls
# first the two early renders, physics animated by hand in Three.js (chess-title-open v1 and v2), then the bake
jello = cue("blender", "sim0", "jello") - 0.3
locked = cue("blender", "sim0", "figured") - 0.3
video("v-try-1", retimed("try-v1.mp4", 1.0, 7.0, jello, "p-try-1"), s["start"], jello)
video("v-try-2", retimed("try-v2.mp4", 3.4, 8.0, locked - jello, "p-try-2"), s["start"] + jello, locked - jello)
video("v-sim-1", retimed("blender-sim.mp4", 0.0, 7.9, mcp - locked, "p-sim-1"), s["start"] + locked, mcp - locked)
video("v-sim-mcp", retimed("blender-sim.mp4", 0.0, 4.7, b1 - mcp, "p-sim-mcp"), s["start"] + mcp, b1 - mcp)
video("v-sim-2", retimed("blender-sim.mp4", 0.8, 4.5, s["dur"] - b1, "p-sim-2"), s["start"] + b1, s["dur"] - b1)

# -- the camera rig: made, flown, keyed, then played by HyperFrames
ffmpeg("-ss", "1", "-i", VIDEO / "rig-fly.mp4", "-frames:v", "1", "-q:v", "2", IMG / "rig-page.jpg")
s = SC["rigmake"]
make_b = cue("rigmake", "rig3") - 0.5
image("i-frame", "assets/img/hero.jpg", s["start"], make_b, (1010, 290, 830, 467), z=6, drift=0.05)
page_at = cue("rigmake", "rig2", "webpage") - 0.2
image("i-rigpage", "assets/img/rig-page.jpg", s["start"] + page_at + 0.25, s["dur"] - page_at - 0.25, (64, 170, 1190, 669), z=6)
drifts.append(f'tl.fromTo("#i-rigpage", {{ opacity: 0, scale: .985 }}, {{ opacity: 1, scale: 1, duration: 1.1, ease: "sine.inOut", immediateRender: false }}, {s["start"] + page_at + 0.25:.3f});')

# The rig footage was recorded to an earlier wording. It is fitted to these lines piece by piece, so the move that
# was saved in it (and played by the opening and the payoff) stays exactly the same. rig-marks.json: where each action is.
MARK = json.loads((ROOT / "capture" / "rig-marks.json").read_text(encoding="utf-8"))
o, d = MARK["fly"], SC["rig"]["dur"]
# the actions may trail their words a little: locked to them, the swing would play four times too fast
first, scroll = cue("rig", "fly1", "First"), cue("rig", "fly1", "scroll")
lens, focus = cue("rig", "fly1", "set") + .5, cue("rig", "fly1", "focus") + .6
video("v-rig-fly", remap("rig-fly.mp4", [(0, o["drag"], first), (o["drag"], o["swung"], scroll - first),
                                         (o["scroll"], o["scrolled"], lens - scroll), (o["lens"] - .6, o["focus"] - .15, focus - lens),
                                         (o["focus"] - .15, o["end"], d - focus)], "p-fly"), SC["rig"]["start"], d)
o, d = MARK["keys"], SC["rigkeys"]["dur"]
k1, jump, move, other, travel = (cue("rigkeys", "key1", w) for w in ("set", "jump", "move", "another", "travels"))
video("v-rig-keys", remap("rig-keys.mp4", [(0, o["set"], k1), (o["set"], o["jump"], jump - k1), (o["jump"], o["move"], move - jump),
                                           (o["move"], o["another"] + .2, other - move), (o["another"] + .2, o["play"] + .25, travel - other),
                                           (o["play"] + .25, o["end"], d - travel)], "p-keys"), SC["rigkeys"]["start"], d)

s = SC["rigfilm"]
save_at = cue("rigfilm", "film1", "save")
save_end = cue("rigfilm", "film1", "Hyperframes")
pay = cue("rigfilm", "film1", "but") - 0.2
o = MARK["save"]
video("v-rig-save", remap("rig-save.mp4", [(0, o["save"], save_at), (o["save"], o["end"], save_end - save_at)], "p-save"), s["start"], save_end)
# both players cut to the same shape: the 16:9 picture at 880x495 with its own scrub bar under it
for name, picture, bar in (("pair-rig", "1466:826:7:8", "1482:54:0:922"), ("pair-studio", "984:554:48:9,format=rgb24,drawbox=x=880:y=0:w=104:h=34:color=black:t=fill", "1074:48:3:564")):
    out, src = VIDEO / f"p-{name}.mp4", VIDEO / f"{name}.mp4"
    if not out.exists() or out.stat().st_mtime < max(src.stat().st_mtime, Path(__file__).stat().st_mtime):
        ffmpeg("-i", src, "-filter_complex", f"[0]split[a][b];[a]crop={picture},scale=880:495[p];[b]crop={bar},scale=880:-2,pad=880:48:0:(oh-ih)/2:0x14181A[r];[p][r]vstack,pad=880:544:0:0:0x14181A",
               "-c:v", "libx264", "-crf", "16", "-g", "30", "-pix_fmt", "yuv420p", out)
video("v-pair-rig", retimed("p-pair-rig.mp4", 0.0, 5.4, pay - save_end, "p-pair-rig-fit"), s["start"] + save_end, pay - save_end, (50, 250, 880, 544))
video("v-pair-studio", retimed("p-pair-studio.mp4", 0.0, 5.4, pay - save_end, "p-pair-studio-fit"), s["start"] + save_end, pay - save_end, (990, 250, 880, 544), z=2)
video("v-film-move", retimed("film-move.mp4", 0.0, min(9.5, s["dur"] - pay), s["dur"] - pay, "p-payoff"), s["start"] + pay, s["dur"] - pay)

# -- HyperFrames preview, camera control, close
s = SC["hf"]
change = cue("hf", "look", "change")
look_at = cue("hf", "look") - 0.3
image("i-film-1", "assets/img/myfilm-1.jpg", s["start"], look_at, (60, 85, 860, 449), z=6, drift=0.03, lane=8)
image("i-film-2", "assets/img/myfilm-2.jpg", s["start"], look_at, (60, 546, 860, 449), z=6, drift=0.03, lane=9)
video("v-look", retimed("film-move.mp4", 0.0, 9.5, look_at, "p-look"), s["start"], look_at, (950, 282, 920, 518), z=2)
video("v-studio-1", retimed("studio.mp4", 0.0, 3.4, change - look_at, "p-studio-1"), s["start"] + look_at, change - look_at, (160, 45, 1600, 900))
demo_at, demo_len, demo_switch = color_demo()
video("v-studio-2", retimed("studio.mp4", 3.4, 10.7, demo_at - change, "p-studio-2"), s["start"] + change, demo_at - change, (160, 45, 1600, 900))
video("v-colors", "assets/video/colors.mp4", s["start"] + demo_at, demo_len)  # python capture/record_colors.py

# camera control: one simulation from two rig cameras (capture/record_angles.py)
s = SC["control"]
GRID = (54, 344, 1812, 376)
# two of the four cameras, side by side: wide and overhead
two = VIDEO / "angles-two.mp4"
if not two.exists() or two.stat().st_mtime < (VIDEO / "angles.mp4").stat().st_mtime:
    ffmpeg("-i", VIDEO / "angles.mp4", "-filter_complex",
           "[0:v]split[x][y];[x]crop=900:376:0:0,pad=912:376:0:0:color=0x0F1315[a];[y]crop=900:376:0:388[b];[a][b]hstack",
           "-c:v", "libx264", "-crf", "15", "-g", "30", "-pix_fmt", "yuv420p", two)
split = cue("control", "ctl3") - 0.35
X_ct = 1.0  # the two shots cross dissolve into the rig footage
video("v-angles-1", retimed("angles-two.mp4", 0.3, 4.5, split, "p-angles-1"), s["start"], split, GRID, z=3)
video("v-angles-2", retimed("angles-two.mp4", 0.3, 4.5, s["dur"] - split + X_ct, "p-angles-2"), s["start"] + split, s["dur"] - split + X_ct, GRID, z=3)
drifts.append(f'tl.fromTo("#v-angles-1", {{ opacity: 0 }}, {{ opacity: 1, duration: .45, immediateRender: false }}, {s["start"]:.3f});')
for vid, a, b in (("v-angles-2", 1, 0), ("v-rig-fly", 0, 1)):
    drifts.append(f'tl.fromTo("#{vid}", {{ opacity: {a} }}, {{ opacity: {b}, duration: {X_ct}, ease: "sine.inOut", immediateRender: false }}, {s["start"] + s["dur"]:.3f});')

s = SC["close"]
second = cue("close", "end2") - 0.3
video("v-close-1", "assets/video/close-dim.mp4", s["start"], second)  # python capture/record_close.py: the window, then the tube, dimmed
# the ending: the user's clip, silent, at its own speed in a letterbox; its empty floor (last 3.4 s) rocks back and
# forth to carry the credits
credits_len = s["dur"] - second
ffmpeg("-i", VIDEO / "ending-raw.mp4", "-filter_complex",
       "[0:v]split=3[a][b][c];[b]trim=6.65:10.05,setpts=PTS-STARTPTS,reverse[r];[c]trim=6.65:10.05,setpts=PTS-STARTPTS[f];"
       "[a][r][f]concat=n=3,fps=30,scale=1920:-2:flags=lanczos,pad=1920:1080:0:(oh-ih)/2:black",
       "-an", "-t", f"{credits_len:.3f}", "-c:v", "libx264", "-crf", "17", "-g", "30", "-pix_fmt", "yuv420p", VIDEO / "p-ending.mp4")
video("v-ending", "assets/video/p-ending.mp4", s["start"] + second, credits_len, z=2)
drifts.append(f'tl.fromTo("#v-ending", {{ opacity: 0 }}, {{ opacity: 1, duration: .5, immediateRender: false }}, {s["start"] + second:.3f});')
card_at = second + 6.9  # the mouse has driven off: the floor is empty

# ---- graphics ------------------------------------------------------------------------------
CSS = """
    @font-face { font-family: "Bebas Neue"; src: url("assets/fonts/BebasNeue-Regular.ttf") format("truetype"); }
    #root { position: absolute; inset: 0; overflow: hidden; color: #ECEFEF; font-family: "Lato", sans-serif; }
    .t { position: absolute; white-space: nowrap; }
    .big { font-family: "Bebas Neue"; line-height: 0.95; letter-spacing: 0.01em; }
    .mono { font-family: "JetBrains Mono", monospace; }
    .kick { left: 64px; top: 40px; display: flex; gap: 18px; align-items: center; background: rgba(20,24,26,.88); padding: 14px 24px;
            border-left: 5px solid #D98A2B; font-family: "Bebas Neue"; font-size: 40px; letter-spacing: .06em; }
    .kick i { font-style: normal; font-family: "Lato", sans-serif; font-size: 28px; color: #9AA4A7; letter-spacing: 0; }
    .low { left: 64px; bottom: 40px; background: rgba(20,24,26,.9); padding: 16px 28px; font-size: 36px; border-left: 5px solid #7FB8C0; }
    .tag { font-size: 30px; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; color: #7FB8C0; }
    .box { position: absolute; border: 6px solid #ECEFEF; border-radius: 14px; box-shadow: 0 0 40px rgba(127,184,192,.7); }
    .panel { background: rgba(16,20,22,.93); border: 1px solid rgba(127,184,192,.35); border-radius: 10px; box-shadow: 0 24px 60px rgba(0,0,0,.55); }
    .chip { background: rgba(20,24,26,.94); border: 2px solid #D98A2B; border-radius: 8px; padding: 12px 26px; font-size: 36px; font-weight: 700; }
    .corner { position: absolute; width: 54px; height: 54px; border-color: #D98A2B; border-style: solid; }
"""


def composition(sid, html, tweens, css=CSS):
    dur = SC[sid]["dur"] if sid in SC else TOTAL
    (ROOT / "compositions").mkdir(exist_ok=True)
    (ROOT / "compositions" / f"{sid}.html").write_text(f"""<template>
  <style>{css}</style>
  <div id="root" data-composition-id="{sid}" data-start="0" data-duration="{dur}" data-width="{W}" data-height="{H}">
{html}
  </div>
  <script>
    (function () {{
      var tl = gsap.timeline({{ paused: true }});
{chr(10).join('      ' + t for t in tweens)}
      window.__timelines = window.__timelines || {{}};
      window.__timelines["{sid}"] = tl;
    }})();
  </script>
</template>
""", encoding="utf-8")


def rise(sel, at, dur=0.6):
    return f'tl.fromTo("{sel}", {{ opacity: 0, y: 26 }}, {{ opacity: 1, y: 0, duration: {dur}, ease: "power3.out" }}, {at:.3f});'


def fade_out(sel, at, dur=0.35):
    return f'tl.to("{sel}", {{ opacity: 0, duration: {dur}, ease: "power2.in" }}, {at:.3f});'


def hidden(sel, at, dur=0.3):
    return f'tl.fromTo("{sel}", {{ opacity: 0 }}, {{ opacity: 1, duration: {dur} }}, {at:.3f});'


def kicker(n, title, note):
    return f'    <div id="{n}-kick" class="t kick">{title} <i>{note}</i></div>'


def chips(sid, items):
    """One label at a time, top left, each replacing the last."""
    html, tw = "", []
    for n, (text, at) in enumerate(items):
        html += f'    <div id="{sid}-c{n}" class="t chip" style="left:48px;top:36px;opacity:0">{text}</div>\n'
        tw.append(hidden(f"#{sid}-c{n}", at, 0.25))
        if n + 1 < len(items):
            tw.append(f'tl.set("#{sid}-c{n}", {{ opacity: 0 }}, {items[n + 1][1]:.3f});')
    composition(sid, html, tw)


# -- background: aurora, drifting shapes, grid, vignette and grain from the lighting video
BG_CSS = """
    #root { position: absolute; inset: 0; overflow: hidden; background: #0F1315; --teal: #2E6B72; --glow: #7FB8C0; --amber: #D98A2B; --bg: #0F1315; }
    #aurora { position: absolute; inset: 0; overflow: hidden; container-type: size; isolation: isolate; }
    .ad-base { position: absolute; inset: 0; background: radial-gradient(ellipse at 50% 42%, color-mix(in srgb, var(--glow) 7%, var(--bg)) 0%, var(--bg) 68%), var(--bg); }
    .ad-blob { position: absolute; display: block; border-radius: 50%; mix-blend-mode: screen; filter: blur(12cqmin) saturate(.86) opacity(var(--ad-bo, 1)); opacity: .52; }
    .ad-a { --cA: var(--teal); width: 76cqw; height: 72cqh; left: -18cqw; top: -22cqh;
            background: radial-gradient(ellipse at center, color-mix(in srgb, var(--cA) 88%, white) 0%, color-mix(in srgb, var(--cA) 46%, transparent) 48%, transparent 76%); }
    .ad-b { --cB: var(--glow); width: 84cqw; height: 78cqh; right: -28cqw; top: -2cqh; --ad-bo: .84;
            background: radial-gradient(ellipse at center, color-mix(in srgb, var(--cB) 58%, white) 0%, color-mix(in srgb, var(--cB) 24%, transparent) 52%, transparent 78%); }
    .ad-c { --cC: var(--amber); width: 72cqw; height: 74cqh; left: 18cqw; bottom: -34cqh; --ad-bo: .7;
            background: radial-gradient(ellipse at center, color-mix(in srgb, var(--cC) 66%, white) 0%, color-mix(in srgb, var(--cC) 26%, transparent) 50%, transparent 76%); }
    .ad-vig { position: absolute; inset: 0; background: radial-gradient(ellipse at center, transparent 36%, rgb(0 0 0 / .5) 100%); }
    #shapes { position: absolute; inset: 0; overflow: hidden; }
    #shapes i { position: absolute; display: block; border: 1px solid currentColor; border-radius: 3px; }
    #shapes b { position: absolute; display: block; clip-path: polygon(50% 0%, 0% 100%, 100% 100%); background: rgba(242,241,238,.045);
                -webkit-backdrop-filter: blur(7px) saturate(1.15); backdrop-filter: blur(7px) saturate(1.15); }
    #grid { position: absolute; inset: 0; opacity: .055; background-size: 96px 96px;
            background-image: linear-gradient(rgba(127,184,192,.8) 1px, transparent 1px), linear-gradient(90deg, rgba(127,184,192,.8) 1px, transparent 1px); }
    #vig { position: absolute; inset: 0; background: radial-gradient(100% 92% at 50% 50%, transparent 46%, rgba(0,0,0,.72)); }
    #grain { position: absolute; inset: 0; opacity: .05; mix-blend-mode: screen; background-size: 3px 3px;
             background-image: radial-gradient(rgba(255,255,255,.6) .5px, transparent .5px); }
"""
BG_HTML = """    <div id="aurora" aria-hidden="true"><div class="ad-base"></div><div class="ad-blob ad-a"></div><div class="ad-blob ad-b"></div><div class="ad-blob ad-c"></div><div class="ad-vig"></div></div>
    <div id="shapes" aria-hidden="true"></div>
    <div id="grid"></div><div id="vig"></div><div id="grain"></div>"""
BG_JS = r"""var TAU=Math.PI*2, CYC=264, D=__D__;
      var apaths=[{el:document.querySelector('.ad-a'),offset:0,x:4.6,y:3.2},{el:document.querySelector('.ad-b'),offset:TAU/3,x:4.1,y:3.8},{el:document.querySelector('.ad-c'),offset:TAU*2/3,x:3.6,y:3.0}];
      var RING=[[0x2E,0x6B,0x72],[0x7F,0xB8,0xC0],[0xD9,0x8A,0x2B]], cprops=['--cA','--cB','--cC'];
      function ringColor(u){u=u-Math.floor(u);var f=u*3,i=Math.floor(f),k=f-i,a=RING[i%3],b=RING[(i+1)%3],e=k*k*(3-2*k);
        return 'rgb('+Math.round(a[0]+(b[0]-a[0])*e)+','+Math.round(a[1]+(b[1]-a[1])*e)+','+Math.round(a[2]+(b[2]-a[2])*e)+')';}
      var rects=[];
      (function(){
        var host=document.getElementById('shapes'),seed=20260906,rnd=function(){seed=(seed*1103515245+12345)&0x7fffffff;return seed/0x7fffffff;};
        var TINT=['var(--teal)','var(--glow)','var(--amber)'],FREQ=[[1,2],[2,1],[1,3],[3,2],[2,3],[1,1]];
        var SPEC=[{tag:'i',n:14,w:[120,300],h:[70,190],ax:[16,20],ay:[12,16],rot:14},{tag:'b',n:10,w:[44,72],h:[38,62],ax:[20,24],ay:[16,20],rot:34}],idx=0;
        SPEC.forEach(function(sp){for(var k=0;k<sp.n;k++,idx++){
          var el=document.createElement(sp.tag),w=sp.w[0]+rnd()*sp.w[1],h=sp.h[0]+rnd()*sp.h[1];
          el.style.width=w+'px';el.style.height=h+'px';el.style.left=(-10+rnd()*120)+'%';el.style.top=(-10+rnd()*120)+'%';
          if(sp.tag==='i'){el.style.color=TINT[idx%3];el.style.opacity=(0.05+rnd()*0.07).toFixed(3);}else{el.style.opacity=(0.30+rnd()*0.28).toFixed(3);}
          host.appendChild(el);var f=FREQ[idx%FREQ.length];
          rects.push({el:el,off:rnd()*TAU,fx:f[0],fy:f[1],ax:sp.ax[0]+rnd()*sp.ax[1],ay:sp.ay[0]+rnd()*sp.ay[1],rot:-sp.rot/2+rnd()*sp.rot});}});
      })();
      var bgs={t:0};
      function bgpose(){
        var g=bgs.t, p=TAU*g/CYC;
        apaths.forEach(function(t,i){
          gsap.set(t.el,{x:Math.sin(p+t.offset)*t.x+'cqw',y:Math.sin(p+t.offset+Math.PI/2)*t.y+'cqh'});
          gsap.set(t.el,{[cprops[i]]:ringColor(2*g/CYC+i/3)});
        });
        rects.forEach(function(r){gsap.set(r.el,{x:Math.sin(p*r.fx+r.off)*r.ax+'vw',y:Math.cos(p*r.fy+r.off)*r.ay+'vh',rotation:Math.sin(p+r.off)*r.rot});});
      }
      tl.to(bgs,{t:D,duration:D,ease:'none',onUpdate:bgpose},0); bgpose();"""
composition("bg", BG_HTML, [BG_JS.replace("__D__", str(TOTAL))], css=BG_CSS)

# -- open
composition("open", """    <div id="open-q" class="t low">Can you move a camera around GLB objects in HyperFrames?</div>
    <div id="open-a" class="t chip" style="right:64px;bottom:40px;opacity:0">Yes, to a degree.</div>""",
            [rise("#open-q", cue("open", "open", "move")), rise("#open-a", cue("open", "open", "turns"))])

# -- map: a heading and four step dots that stay put while the machines slide
steps = [0.0] + [t0 + PUSH / 2 for t0, _ in shots[1:]]
dots = "".join(f'    <div style="position:absolute;left:{894 + n * 40}px;top:1038px;width:12px;height:12px;border-radius:6px;background:#3e4a4e"></div>\n'
               f'    <div id="map-d{n}" style="position:absolute;left:{894 + n * 40}px;top:1038px;width:12px;height:12px;border-radius:6px;background:#D98A2B;opacity:0"></div>\n' for n in range(4))
composition("map", '    <div id="map-title" class="t big" style="left:0;width:1920px;top:44px;text-align:center;font-size:88px">How it works</div>\n'
            '    <div id="map-three" class="t panel" style="left:64px;top:430px;padding:28px 34px;opacity:0"><div class="tag">Lights and colors</div><div style="font-size:34px;line-height:1.45;margin-top:12px">One Three.js scene file.<br>That file is my set.</div></div>\n'
            '    <div id="map-name" class="t big" style="left:0;width:1920px;top:30px;text-align:center;font-size:116px;color:#D98A2B;opacity:0">Lock &amp; Frame</div>\n' + dots,
            [rise("#map-three", cue("map", "three", "lights") - 0.2), rise("#map-title", 0.1), fade_out("#map-title", cue("map", "name", "lock") - 0.45), rise("#map-name", cue("map", "name", "lock") - 0.15)] + [f'tl.set("#map-d{n}", {{ opacity: {1 if n == m else 0} }}, {t:.3f});' for m, t in enumerate(steps) for n in range(4)])

# -- CAD
code = [("def rook_body():", 0), ("    body = lathe(", 0), ("        foot(r) + [ ... ])", 0), ("", 0),
        ("    # hollow the top", 1), ("    body = body - cup", 0), ("", 0), ("    # six battlements", 1),
        ("    slots = [", 0), ("        bd.Rot(0, 0, 60 * i) *", 0), ("        (bd.Pos(11.0, 0, 48.5)", 0),
        ("         * bd.Box(8.0, 4.4, 6.0))", 0), ("        for i in range(6)]", 0), ("    body = body - slots", 0)]
lines = "".join(f'<div class="cl" style="color:{"#8C9CA0" if c else "#ECEFEF"};height:40px">{t.replace("<", "&lt;") or "&nbsp;"}</div>' for t, c in code)
composition("cad", f"""{kicker("cad", "1 · GLB objects", "made with text-to-cad by earthtojake")}
    <div id="cad-code" class="t mono panel" style="opacity:0;left:64px;top:170px;width:552px;height:684px;padding:34px 14px;font-size:28px;white-space:pre;overflow:hidden">{lines}</div>
    <div id="cad-note" class="t" style="opacity:0;left:64px;top:880px;font-size:28px;color:#9AA4A7">From cad/src/chess_set.py (shortened)</div>
    <div id="cad-glb" class="t chip mono" style="left:640px;top:890px;font-size:32px;opacity:0">chess_set.glb · glass_shards.glb</div>
    <div id="cad-shards" class="t" style="left:430px;top:300px;opacity:0"><div class="big" style="font-size:300px;color:#D98A2B">47</div><div class="big" style="font-size:92px">shards</div>
      <div style="font-size:36px;color:#9AA4A7;margin-top:24px">one solid ball,<br>until it breaks</div></div>""",
            [rise("#cad-kick", 0.2), rise("#cad-code", box_at), rise("#cad-note", box_at),
             f'tl.fromTo("#cad-code .cl", {{ opacity: 0, x: -14 }}, {{ opacity: 1, x: 0, duration: .25, stagger: .6 }}, {cue("cad", "cad1", "code") - 1.0:.3f});',
             rise("#cad-glb", cue("cad", "cad1", "GLB")),
             fade_out("#cad-code", x_at, X), fade_out("#cad-note", x_at, X), fade_out("#cad-glb", x_at, X),
             rise("#cad-shards", cue("cad", "cad2", "47"))])

# -- Blender
composition("blender", f"""{kicker("try", "First tries", "physics animated by hand in Three.js")}
    <div id="try-1" class="t chip" style="right:64px;top:40px">Version 1</div>
    <div id="try-2" class="t chip" style="right:64px;top:40px;opacity:0">Version 2</div>
    <div id="try-say" class="t big" style="left:0;width:1920px;top:955px;text-align:center;font-size:84px;opacity:0">Looked like jello. <span style="color:#D98A2B">No weight.</span></div>
{kicker("bl", "2 · Blender physics", "how the objects move")}
    <div id="bl-stats" class="t low">24 pieces · 47 shards · simulated at 1,200 frames a second</div>
    <div id="bl-lock" class="t chip" style="left:64px;top:170px;opacity:0">Blender locks in the physics. I move the camera.</div>
    <div id="bl-mcp" class="t" style="left:64px;top:170px;display:flex;align-items:center;gap:18px;opacity:0"><div class="chip">Claude Code</div><div style="font-size:44px;color:#D98A2B">&rarr;</div><div class="chip">Blender MCP</div><div style="font-size:44px;color:#D98A2B">&rarr;</div><div class="chip">Blender</div></div>
    <div id="bl-p1" class="t low" style="bottom:148px;opacity:0">Pieces popped apart → start them 0.03 cm up and let them settle</div>
    <div id="bl-p2" class="t low" style="opacity:0">Fallen pieces rolled forever → more damping</div>""",
            [rise("#try-kick", 0.2), f'tl.set("#try-1", {{ opacity: 0 }}, {jello:.3f});', f'tl.set("#try-2", {{ opacity: 1 }}, {jello:.3f});', rise("#try-say", jello + 0.3),
             f'tl.set(["#try-kick", "#try-2", "#try-say"], {{ opacity: 0 }}, {locked:.3f});', f'tl.set("#bl-kick", {{ opacity: 0 }}, 0);', rise("#bl-kick", locked + 0.1), rise("#bl-mcp", cue("blender", "sim1b", "connected") - 0.2), fade_out("#bl-mcp", b1 - 0.3), rise("#bl-lock", cue("blender", "sim0", "Blender")), fade_out("#bl-lock", cue("blender", "sim1") - 0.3), rise("#bl-stats", cue("blender", "sim1", "writes")), fade_out("#bl-stats", b1 - 0.35),
             rise("#bl-p1", cue("blender", "sim2", "popped")), rise("#bl-p2", cue("blender", "sim2", "rolling"))])

# -- rig: how it is made
TERM = [r"> python add_camera_rig.py chess-title-open-v5",
        r"added   tools\camera-rig\server.mjs",
        r"added   tools\camera-rig\index.html",
        r"added   Camera Rig.cmd",
        r"added   assets\camera-track.js",
        r"kept    assets\camera.json  (not touched)",
        r"scene   scatter-scene.js exposes rig hooks",
        r"run     node tools/camera-rig/server.mjs",
        r"        http://localhost:4175/rig"]
term = "".join(f'<div id="tm-{n}" class="tl" style="height:52px;color:{"#D98A2B" if n == 0 else "#7FB8C0" if n == 6 else "#ECEFEF"}">{t.replace(">", "&gt;")}</div>'
               for n, t in enumerate(TERM))
type_at = make_b + 0.3
out_at = cue("rigmake", "rig3", "rig")
html = f"""{kicker("mk", "3 · The camera rig", "camera control")}
    <div id="mk-a1" class="t big" style="left:64px;top:350px;font-size:110px;color:#9AA4A7">HyperFrames shows</div>
    <div id="mk-a2" class="t big" style="left:64px;top:456px;font-size:110px;color:#9AA4A7">me the video.</div>
    <div id="mk-a3" class="t big" style="left:64px;top:610px;font-size:110px;color:#D98A2B">I wanted the camera.</div>
    <div id="mk-v1" class="t big" style="left:64px;top:330px;font-size:120px;opacity:0">I'm a visual person.</div>
    <div id="mk-v2" class="t big" style="left:64px;top:500px;font-size:80px;color:#9AA4A7;opacity:0">Waiting on a Blender render<br>takes too long.</div>
    <div id="mk-v3" class="t big" style="left:64px;top:730px;font-size:100px;color:#D98A2B;opacity:0">So I built it in Three.js.</div>
    <div id="mk-view" style="position:absolute;left:980px;top:260px;width:890px;height:527px">
      <div class="corner" style="left:0;top:0;border-width:6px 0 0 6px"></div><div class="corner" style="right:0;top:0;border-width:6px 6px 0 0"></div>
      <div class="corner" style="left:0;bottom:0;border-width:0 0 6px 6px"></div><div class="corner" style="right:0;bottom:0;border-width:0 6px 6px 0"></div></div>
    <div id="mk-term" class="t mono panel" style="left:64px;top:170px;width:1190px;height:560px;padding:44px 40px;font-size:30px;white-space:pre;opacity:0">{term}</div>
    <div id="mk-note" class="t" style="left:64px;top:752px;font-size:28px;color:#9AA4A7;opacity:0">Real output from a throwaway copy of the project, shortened</div>
    <div id="mk-s1" class="t chip" style="left:1304px;top:520px;opacity:0">Same GLB files</div>
    <div id="mk-s2" class="t chip" style="left:1304px;top:612px;opacity:0">Same lights</div>
    <div id="mk-s3" class="t chip" style="left:1304px;top:704px;opacity:0">Same lens</div>
    <div id="mk-play" class="t low" style="opacity:0">My playground. Nothing changes in the video until I hit save.</div>
    <div id="mk-by" class="t chip" style="left:1304px;top:400px;opacity:0">Built with Claude Fable 5.1</div>"""
tw = [rise("#mk-kick", 0.2), rise("#mk-a1", cue("rigmake", "rig1", "Hyperframe")), rise("#mk-a2", cue("rigmake", "rig1", "shows")),
      rise("#mk-a3", cue("rigmake", "rig1", "wanted"))]
why = SC["rigmake"]["vo"]["rig0"]
tw += [fade_out(f"#mk-{k}", why - 0.3, 0.25) for k in ("a1", "a2", "a3")] + [fade_out("#mk-view", make_b - 0.3, 0.3)]
tw += [rise("#mk-v1", cue("rigmake", "rig0", "visual") - 0.3), rise("#mk-v2", cue("rigmake", "rig0", "waiting")),
       rise("#mk-v3", cue("rigmake", "rig0", "why"))] + [fade_out(f"#mk-v{n}", make_b - 0.3, 0.3) for n in (1, 2, 3)]
tw += [rise("#mk-term", make_b), 'tl.set(".tl", { opacity: 0 }, 0);',
       f'tl.set("#tm-0", {{ opacity: 1 }}, {type_at:.3f});',
       f'tl.fromTo("#tm-0", {{ clipPath: "inset(0 100% 0 0)" }}, {{ clipPath: "inset(0 0% 0 0)", duration: {max(out_at - type_at - 0.2, 0.6):.3f}, ease: "none" }}, {type_at:.3f});']
line_times = [out_at + 0.3 * n for n in range(5)] + [cue("rigmake", "rig2", "loads"), cue("rigmake", "rig2", "same"), cue("rigmake", "rig2", "same") + 0.3]
tw += [f'tl.to("#tm-{n}", {{ opacity: 1, duration: .15 }}, {t:.3f});' for n, t in enumerate(line_times, 1)]
tw += [hidden("#mk-note", out_at + 1.2), rise("#mk-s1", cue("rigmake", "rig2", "same")), rise("#mk-s2", cue("rigmake", "rig2", "same", 1)),
       rise("#mk-s3", cue("rigmake", "rig2", "same", 2))]
tw += [f'tl.to("#mk-term", {{ x: 1240, scale: {552 / 1190:.4f}, transformOrigin: "left top", duration: 1.2, ease: "sine.inOut" }}, {page_at - 0.8:.3f});',
       f'tl.to("#mk-note", {{ x: 1240, y: -312, scale: .72, transformOrigin: "left top", duration: 1.2, ease: "sine.inOut" }}, {page_at - 0.8:.3f});']
tw += [rise("#mk-play", cue("rigmake", "rig4", "playground")), rise("#mk-by", cue("rigmake", "rig3", "built")), fade_out("#mk-by", page_at - 0.9)]
tw += [fade_out(f"#mk-{k}", SC["rigmake"]["dur"] - 0.35, 0.3) for k in ("term", "note", "s1", "s2", "s3", "play")]
drifts.append(f'tl.to("#i-rigpage", {{ opacity: 0, duration: .3 }}, {SC["control"]["start"] - 0.35:.3f});')
composition("rigmake", html, tw)

# -- rig: flying it, then keys
def step(sid, badge, items):
    """A numbered step that stays put, with one action label at a time beside it."""
    html, tw = f'    <div id="{sid}-step" class="t kick" style="left:48px;top:36px">{badge}</div>\n', [rise(f"#{sid}-step", 0.2)]
    for n, (text, at) in enumerate(items):
        html += f'    <div id="{sid}-c{n}" class="t chip" style="left:340px;top:36px;opacity:0">{text}</div>\n'
        tw.append(hidden(f"#{sid}-c{n}", at, 0.25))
        if n + 1 < len(items):
            tw.append(f'tl.set("#{sid}-c{n}", {{ opacity: 0 }}, {items[n + 1][1]:.3f});')
    composition(sid, html, tw)


step("rig", "1 · Frame it", [("Drag: swing around the board", cue("rig", "fly1", "drag")),
                             ("Scroll: push in", cue("rig", "fly1", "scroll")),
                             ("Lens and focus", cue("rig", "fly1", "lens"))])
step("rigkeys", "2 · Set keys", [("Set a key", cue("rigkeys", "key1", "set")), ("Jump ahead", cue("rigkeys", "key1", "jump")),
                                 ("Move the camera", cue("rigkeys", "key1", "move")), ("Set another", cue("rigkeys", "key1", "another")),
                                 ("The camera travels between them", cue("rigkeys", "key1", "travels"))])

# -- rig into HyperFrames
saved = json.loads((ROOT / "capture" / "rig-saved.json").read_text(encoding="utf-8"))
doc = "".join(f'<div style="display:flex;gap:60px;margin-bottom:22px"><span style="color:#7FB8C0">key {n}</span><span>{k["t"]:.2f} s</span><span>{k["lensMm"]:.0f} mm</span></div>'
              for n, k in enumerate(saved["keys"], 1))
composition("rigfilm", f"""    <div id="ln-step" class="t kick" style="left:48px;top:36px">3 · Save</div>
    <div id="ln-save" class="t chip" style="left:340px;top:36px;opacity:0">Save to the project</div>
    <div id="ln-file" class="t panel" style="left:560px;top:250px;width:800px;height:500px;opacity:0">
      <div class="big" style="position:absolute;left:44px;top:34px;font-size:58px;color:#D98A2B">assets/camera.json</div>
      <div class="mono" style="position:absolute;left:44px;top:146px;font-size:44px">{doc}<div style="font-size:32px;color:#9AA4A7;margin-top:14px">position · aim · focus</div></div></div>
    <div id="ln-h1" class="t big" style="left:50px;width:880px;top:146px;text-align:center;font-size:72px;opacity:0">Camera rig</div>
    <div id="ln-h2" class="t big" style="left:990px;width:880px;top:146px;text-align:center;font-size:72px;opacity:0">HyperFrames preview</div>
    <div id="ln-pill" class="t chip mono" style="left:0;right:0;margin:0 auto;width:max-content;top:850px;font-size:34px;opacity:0">both read assets/camera.json</div>
    <div id="ln-play" class="t low" style="opacity:0">HyperFrames playing the camera move saved in the rig</div>""",
            [rise("#ln-step", 0.2), fade_out("#ln-step", pay - 0.3, 0.25), hidden("#ln-save", save_at, 0.2), rise("#ln-file", save_at + 0.3),
             fade_out("#ln-save", save_end - 0.35), fade_out("#ln-file", save_end - 0.35),
             rise("#ln-h1", save_end + 0.1), rise("#ln-h2", save_end + 0.25), rise("#ln-pill", cue("rigfilm", "film1", "reads")),
             fade_out("#ln-h1", pay - 0.3, 0.25), fade_out("#ln-h2", pay - 0.3, 0.25), fade_out("#ln-pill", pay - 0.3, 0.25),
             rise("#ln-play", pay + 0.3)])

# -- HyperFrames, camera control, end
# the colour demo's code strip: the two values as they are written in the sandbox's scene file
demo_at, demo_len, demo_switch = color_demo()
PALETTES = json.loads((ROOT / "capture" / "palettes.json").read_text(encoding="utf-8"))
demo_html = """
    <div id="cd-head" class="t kick" style="opacity:0">4 · Live lights and colors <i>changing the Three.js scene file</i></div>
    <div id="cd-file" class="t mono" style="left:64px;top:980px;font-size:28px;color:#D98A2B;opacity:0">assets/scatter-scene.js</div>"""
demo_tw = [hidden("#cd-head", demo_at, 0.3), hidden("#cd-file", demo_at, 0.3)]
for n, p in enumerate(PALETTES):
    lines = p.get("rows") or [{"css": p[k + "_css"], "code": f'{k}: [{", ".join(f"{v:.2f}" for v in p[k])}],', "what": what}
                              for k, what in (("teal", "the tube"), ("amber", "the window"))]
    rows = "".join(f'<div style="display:flex;align-items:center;gap:18px;height:46px"><span style="width:34px;height:34px;border-radius:6px;background:{r["css"]}"></span>'
                   f'<span>{r["code"]}</span><span style="color:#8C9CA0">// {r["what"]}</span></div>' for r in lines)
    demo_html += f'\n    <div id="cd-{n}" class="t mono" style="left:560px;top:956px;font-size:30px;opacity:0">{rows}</div>'
    on = demo_at + (demo_switch[n - 1] if n else 0.0)
    off = demo_at + (demo_switch[n] if n < len(demo_switch) else demo_len + 1)
    demo_tw += [f'tl.set("#cd-{n}", {{ opacity: 1 }}, {on:.3f});', f'tl.set("#cd-{n}", {{ opacity: 0 }}, {off:.3f});']

composition("hf", """    <div id="lk-title" class="t big" style="left:950px;top:130px;width:920px;text-align:center;font-size:110px;color:#D98A2B">Same look</div>
    <div id="lk-a" class="t chip" style="left:84px;top:450px">My film</div>
    <div id="lk-b" class="t chip" style="left:950px;top:830px">This video</div>
    <div id="lk-what" class="t" style="left:950px;top:920px;width:920px;text-align:center;font-size:40px;color:#C3CBCD;opacity:0">color · light · halation</div>
    <div id="hf-cap" class="t" style="left:0;width:1920px;top:975px;text-align:center;opacity:0"><span class="big" style="font-size:58px">4 · HyperFrames preview</span>
      <span style="display:inline-grid;text-align:left;margin-left:24px;font-size:30px;color:#9AA4A7"><span id="hf-note" style="grid-area:1/1">tube light changed from teal to magenta, then reloaded</span><span id="hf-note2" style="grid-area:1/1;opacity:0;color:#D98A2B">Claude Code edits the Three.js scene file</span></span></div>
""" + demo_html,
            [rise("#lk-title", cue("hf", "look0", "same")), rise("#lk-what", cue("hf", "look0", "color"))] +
            [f'tl.set("#lk-{k}", {{ opacity: 0 }}, {look_at:.3f});' for k in ("title", "a", "b", "what")] +
            [rise("#hf-cap", look_at + 0.2), rise("#hf-note", change),
             f'tl.set("#hf-note", {{ opacity: 0 }}, {cue("hf", "code1"):.3f});', hidden("#hf-note2", cue("hf", "code1")),
             f'tl.set("#hf-cap", {{ opacity: 0 }}, {demo_at:.3f});'] + demo_tw)

TILES = [("wide", "Wide", 0, 0), ("above", "Overhead", 912, 0)]
html = kicker("ct", "3 · The camera rig", "camera control") + "\n"
for k, name, x, y in TILES:
    html += (f'    <div id="ct-{k}" class="t ct-name" style="left:{GRID[0] + x + 18}px;top:{GRID[1] + y + 16}px;background:rgba(20,24,26,.88);padding:8px 18px;font-size:28px;font-weight:700">{name}</div>\n'
             f'    <div id="ct-{k}-on" style="position:absolute;left:{GRID[0] + x}px;top:{GRID[1] + y}px;width:900px;height:376px;border:6px solid #D98A2B;opacity:0"></div>\n')
html += ('    <div id="ct-one" class="t big" style="left:0;width:1920px;top:946px;text-align:center;font-size:92px;opacity:0">One simulation. <span style="color:#D98A2B">Any camera.</span></div>\n'
         '    <div id="ct-same" class="t big" style="left:0;width:1920px;top:946px;text-align:center;font-size:92px;opacity:0">The camera moves. <span style="color:#7FB8C0">The physics is picture locked.</span></div>\n')
stop = cue("control", "ctl3", "physics") - 0.2
gone = SC["control"]["dur"] - 0.35
tw = [rise("#ct-one", cue("control", "ctl1", "camera")), f'tl.set("#ct-one", {{ opacity: 0 }}, {stop:.3f});', rise("#ct-same", stop),
      f'tl.set("#ct-wide-on", {{ opacity: 1 }}, {cue("control", "ctl1", "camera"):.3f});', f'tl.set("#ct-wide-on", {{ opacity: 0 }}, {stop:.3f});',
      f'tl.set("#ct-above-on", {{ opacity: 1 }}, {stop:.3f});', fade_out("#ct-above-on", gone), fade_out("#ct-same", gone), fade_out(".ct-name", gone)]
composition("control", html, tw)

composition("close", """    <div id="cl-q" class="t low">Can you move a camera around GLB objects in HyperFrames?</div>
    <div id="cl-a" class="t chip" style="right:64px;bottom:40px;opacity:0">Yes, with a rig to grab it.</div>
    <div id="cl-repo" class="t mono chip" style="left:0;right:0;margin:auto;width:max-content;top:968px;font-size:34px;opacity:0">github.com/ChasingFrames/lock-and-frame</div>
    <div id="end" data-hold style="position:absolute;inset:0;opacity:0">
      <div style="position:absolute;inset:0;background:rgba(5,9,11,.62)"></div>
      <div class="t big" style="left:0;width:1920px;top:160px;text-align:center;font-size:170px">CHASING <span style="color:#7FB8C0">FRAMES.</span></div>
      <div class="t tag" style="left:0;width:1920px;top:400px;text-align:center">The skill, the workflow and the project</div>
      <div class="t mono" style="left:0;width:1920px;top:458px;text-align:center;font-size:44px">github.com/ChasingFrames/lock-and-frame</div>
      <div class="t tag" style="left:0;width:960px;top:590px;text-align:center">CAD models</div>
      <div class="t mono" style="left:0;width:960px;top:648px;text-align:center;font-size:34px">github.com/earthtojake/text-to-cad</div>
      <div class="t tag" style="left:960px;width:960px;top:590px;text-align:center">Animations</div>
      <div class="t mono" style="left:960px;width:960px;top:648px;text-align:center;font-size:34px">github.com/wheresryan22/anatomy</div>
      <div class="t big" style="left:0;width:1920px;top:790px;text-align:center;font-size:72px">Know a better way? <span style="color:#D98A2B">Tell me in the comments.</span></div>
    </div>""",
            [rise("#cl-q", cue("close", "end1", "move")), rise("#cl-a", cue("close", "end1", "Yes")),
             fade_out("#cl-q", second - 0.3, 0.25), fade_out("#cl-a", second - 0.3, 0.25),
             rise("#cl-repo", cue("close", "end2", "repo")), fade_out("#cl-repo", card_at - 0.3, 0.3),
             f'tl.to("#end", {{ opacity: 1, duration: .9 }}, {card_at:.3f});'])

# ---- the root ------------------------------------------------------------------------------
hosts = (f'      <div id="bg" data-composition-id="bg" data-composition-src="compositions/bg.html" data-start="0" data-duration="{TOTAL}" '
         f'data-track-index="0" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index:0"></div>\n')
hosts += "".join(
    f'      <div id="{s["id"]}" data-composition-id="{s["id"]}" data-composition-src="compositions/{s["id"]}.html" data-start="{s["start"]}" '
    f'data-duration="{s["dur"]}" data-track-index="10" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index:10"></div>\n'
    for s in scenes)
audio = "".join(
    f'      <audio id="vo-{i}" class="clip" src="assets/vo/{i}.wav" data-start="{t:.4f}" data-duration="{LEN[i]:.4f}" data-track-index="20" data-track-kind="voice"></audio>\n'
    for i, t in vo.items())
# music, the user's track: looped once with an 8 s equal-power crossfade, faded out at the end, kept lossless.
# Level chosen by the user: 22 dB under the file, one steady gain.
MUSIC = ROOT / "assets" / "music" / "solitude-style-take2.flac"
MUSIC_DB = -22
# It comes up wherever there is a real breath between two lines, and after the last one. The file is turned down and
# the clip turned up by the same amount, so a lift cannot clip and the level under the voice stays where it was.
LIFT_DB, LIFT_MAX, BREATH = -28, 16, 1.6  # level heard in a breath, the most it may rise, shortest breath used
spoken = []
for sid, scene in SC.items():
    for i, t in scene["vo"].items():
        said = json.loads((ROOT / "capture" / "words" / f"{i}.json").read_text(encoding="utf-8"))
        spoken.append((scene["start"] + t + said[0]["start"], scene["start"] + t + said[-1]["end"]))
spoken.sort()
breaths = [(end, nxt) for (_, end), (nxt, _) in zip(spoken, spoken[1:]) if nxt - end >= BREATH] + [(spoken[-1][1], TOTAL + 9)]
LOOP = f"[0][1]acrossfade=d=8:c1=qsin:c2=qsin,atrim=0:{TOTAL}"
flat = array.array("f", subprocess.run(["ffmpeg", "-v", "error", "-i", str(MUSIC), "-i", str(MUSIC), "-filter_complex", LOOP,
                                        "-ac", "2", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout)
low = 10 ** (-LIFT_MAX / 20)
lift, lifts = f"{low:.4f}", []
for up_at, down_by in breaths:
    part = flat[int(up_at * 16000) * 2:int(min(down_by, TOTAL) * 16000) * 2]
    level = 10 * math.log10(sum(v * v for v in part) / len(part) + 1e-12) + MUSIC_DB
    rise_db = min(LIFT_MAX, max(0.0, LIFT_DB - level))
    lift += f"+{10 ** ((rise_db - LIFT_MAX) / 20) - low:.4f}*clip((t-{up_at:.2f})/0.7,0,1)*clip(({down_by + 0.1:.2f}-t)/0.6,0,1)"
    lifts.append([round(up_at, 2), round(min(down_by, TOTAL), 2), round(rise_db, 1)])
(ROOT / "capture" / "lifts.json").write_text(json.dumps(lifts), encoding="utf-8")
ffmpeg("-i", MUSIC, "-i", MUSIC, "-filter_complex",
       f"{LOOP},asetnsamples=n=480,volume='{lift}':eval=frame,afade=t=out:st={TOTAL - 4}:d=4",
       "-c:a", "flac", "-sample_fmt", "s16", ROOT / "assets" / "music" / "bed.flac")
audio += (f'      <audio id="music" class="clip" src="assets/music/bed.flac" data-start="0" data-duration="{TOTAL}" '
          f'data-volume="{10 ** ((MUSIC_DB + LIFT_MAX) / 20):.4f}" data-track-index="21" data-track-kind="music"></audio>\n')

# a short dip through the ground colour at every scene change, and at the rig's two handovers
rf = SC["rigfilm"]["start"]
cuts = [s["start"] for s in scenes[1:] if s["id"] not in ("control", "rig")] + [rf + save_end, rf + pay]
dips = "".join(
    f'      tl.fromTo("#dip", {{ opacity: 0 }}, {{ opacity: 1, duration: .3, ease: "power1.in", immediateRender: false }}, {t - .3:.3f});\n'
    f'      tl.to("#dip", {{ opacity: 0, duration: .35, ease: "power1.out" }}, {t:.3f});\n'
    for t in sorted(cuts))
drift = "".join(f"      {d}\n" for d in drifts)

(ROOT / "index.html").write_text(f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <title>Agentic chess film</title>
    <script src="assets/vendor/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: #0F1315; }}
      #root {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: #0F1315; }}
      #dip {{ position: absolute; inset: 0; background: #0F1315; opacity: 0; z-index: 30; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="{W}" data-height="{H}">
      {(chr(10) + '      ').join(videos + images)}
{hosts}{audio}      <div id="dip" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="30" data-layout-allow-overlap></div>
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      var tl = gsap.timeline({{ paused: true }});
{dips}{drift}      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
""", encoding="utf-8")

print("total", TOTAL, "s")
for s in scenes:
    print(f'  {s["id"]:8} {s["start"]:8.2f}  {s["dur"]:6.2f}')
