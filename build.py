"""Writes index.html and compositions/*.html from script.json, the narration and its word times.

python build.py     edit this file, timing.py or script.json, never the generated HTML

Every graphic is cued to a spoken word (capture/words/<line>.json), so a rewritten line needs
new audio (capture/vo.py), then capture/record_rig.py if it is a camera line, then this.
The background is the drifting one from the lighting video (../lighting-practicals/build.mjs).
"""
import json
import subprocess
from pathlib import Path

from timing import layout, seconds, word, PUSH, map_shots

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


def retimed(src, first, last, length, name):
    """The stretch first..last (seconds) of src, slowed or sped to run for `length` seconds."""
    ffmpeg("-ss", first, "-t", last - first, "-i", VIDEO / src, "-an", "-vf",
           f"setpts={length / (last - first):.4f}*(PTS-STARTPTS),fps=30,tpad=stop_mode=clone:stop_duration=0.5",
           "-t", f"{length:.3f}", "-c:v", "libx264", "-crf", "17", "-g", "30", "-pix_fmt", "yuv420p", VIDEO / f"{name}.mp4")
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
cad_a = cue("cad", "cad2", "sliced") - 0.3
video("v-wire-cad", "assets/video/wire-cad.webm", s["start"], cad_a, (640, 170, 1216, 684))  # python wire/render.py cad
video("v-wire-ball", "assets/video/wire-ball.webm", s["start"] + cad_a, s["dur"] - cad_a, (660, 90, 1200, 900), z=3)  # python wire/render.py ball

# -- Blender
s = SC["blender"]
b1 = cue("blender", "sim2") - 0.3
video("v-sim-1", retimed("blender-sim.mp4", 0.0, 7.9, b1, "p-sim-1"), s["start"], b1)
video("v-sim-2", retimed("blender-sim.mp4", 0.8, 4.5, s["dur"] - b1, "p-sim-2"), s["start"] + b1, s["dur"] - b1)

# -- the camera rig: made, flown, keyed, then played by HyperFrames
ffmpeg("-ss", "1", "-i", VIDEO / "rig-fly.mp4", "-frames:v", "1", "-q:v", "2", IMG / "rig-page.jpg")
s = SC["rigmake"]
make_b = cue("rigmake", "rig3") - 0.5
image("i-frame", "assets/img/hero.jpg", s["start"], make_b, (1010, 290, 830, 467), z=6, drift=0.05)
page_at = cue("rigmake", "rig2", "webpage") - 0.2
image("i-rigpage", "assets/img/rig-page.jpg", s["start"] + page_at + 0.25, s["dur"] - page_at - 0.25, (64, 170, 1190, 669), z=6)
drifts.append(f'tl.fromTo("#i-rigpage", {{ opacity: 0, scale: .985 }}, {{ opacity: 1, scale: 1, duration: 1.1, ease: "sine.inOut", immediateRender: false }}, {s["start"] + page_at + 0.25:.3f});')

video("v-rig-fly", "assets/video/rig-fly.mp4", SC["rig"]["start"], SC["rig"]["dur"])
video("v-rig-keys", "assets/video/rig-keys.mp4", SC["rigkeys"]["start"], SC["rigkeys"]["dur"])

s = SC["rigfilm"]
save_end = cue("rigfilm", "film1", "Hyperframes")
pay = cue("rigfilm", "film2") - 0.2
video("v-rig-save", "assets/video/rig-save.mp4", s["start"], save_end)
video("v-pair-rig", "assets/video/pair-rig.mp4", s["start"] + save_end, pay - save_end, (40, 260, 920, 560), fit="contain")
video("v-pair-studio", "assets/video/pair-studio.mp4", s["start"] + save_end, pay - save_end, (980, 260, 900, 510), z=2, fit="contain")
video("v-film-move", retimed("film-move.mp4", 0.0, 9.5, s["dur"] - pay, "p-payoff"), s["start"] + pay, s["dur"] - pay)

# -- HyperFrames preview, speed, close
s = SC["hf"]
change = cue("hf", "look", "change")
look_at = cue("hf", "look") - 0.3
image("i-film-1", "assets/img/myfilm-1.jpg", s["start"], look_at, (60, 85, 860, 449), z=6, drift=0.03, lane=8)
image("i-film-2", "assets/img/myfilm-2.jpg", s["start"], look_at, (60, 546, 860, 449), z=6, drift=0.03, lane=9)
video("v-look", retimed("film-move.mp4", 0.0, 9.5, look_at, "p-look"), s["start"], look_at, (950, 282, 920, 518), z=2)
video("v-studio-1", retimed("studio.mp4", 0.0, 3.4, change - look_at, "p-studio-1"), s["start"] + look_at, change - look_at, (160, 45, 1600, 900))
video("v-studio-2", retimed("studio.mp4", 3.4, 10.7, s["dur"] - change, "p-studio-2"), s["start"] + change, s["dur"] - change, (160, 45, 1600, 900))

s = SC["speed"]
image("i-cycles", "assets/img/cycles-test.png", s["start"], s["dur"], (1240, 190, 600, 338), drift=0.06)
image("i-hero", "assets/img/hero.jpg", s["start"], s["dur"], (1240, 560, 600, 338), z=3, drift=0.06)

s = SC["close"]
second = cue("close", "end2") - 0.3
video("v-close-1", retimed("film-move.mp4", 0.0, 9.5, second, "p-close"), s["start"], second)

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
composition("open", """    <div id="open-q" class="t low">Can you move a camera around GLB objects in HyperFrames?</div>""",
            [rise("#open-q", cue("open", "open", "move"))])

# -- map: a heading and four step dots that stay put while the machines slide
steps = [0.0] + [t0 + PUSH / 2 for t0, _ in shots[1:]]
dots = "".join(f'    <div style="position:absolute;left:{894 + n * 40}px;top:1038px;width:12px;height:12px;border-radius:6px;background:#3e4a4e"></div>\n'
               f'    <div id="map-d{n}" style="position:absolute;left:{894 + n * 40}px;top:1038px;width:12px;height:12px;border-radius:6px;background:#D98A2B;opacity:0"></div>\n' for n in range(4))
composition("map", '    <div id="map-title" class="t big" style="left:0;width:1920px;top:44px;text-align:center;font-size:88px">How it works</div>\n'
            '    <div id="map-name" class="t big" style="left:0;width:1920px;top:30px;text-align:center;font-size:116px;color:#D98A2B;opacity:0">Lock &amp; Frame</div>\n' + dots,
            [rise("#map-title", 0.1), fade_out("#map-title", cue("map", "name", "lock") - 0.45), rise("#map-name", cue("map", "name", "lock") - 0.15)] + [f'tl.set("#map-d{n}", {{ opacity: {1 if n == m else 0} }}, {t:.3f});' for m, t in enumerate(steps) for n in range(4)])

# -- CAD
code = [("def rook_body():", 0), ("    body = lathe(", 0), ("        foot(r) + [ ... ])", 0), ("", 0),
        ("    # hollow the top", 1), ("    body = body - cup", 0), ("", 0), ("    # six battlements", 1),
        ("    slots = [", 0), ("        bd.Rot(0, 0, 60 * i) *", 0), ("        (bd.Pos(11.0, 0, 48.5)", 0),
        ("         * bd.Box(8.0, 4.4, 6.0))", 0), ("        for i in range(6)]", 0), ("    body = body - slots", 0)]
lines = "".join(f'<div class="cl" style="color:{"#8C9CA0" if c else "#ECEFEF"};height:40px">{t.replace("<", "&lt;") or "&nbsp;"}</div>' for t, c in code)
composition("cad", f"""{kicker("cad", "1 · GLB objects", "made with text-to-cad by earthtojake")}
    <div id="cad-code" class="t mono panel" style="left:64px;top:170px;width:552px;height:684px;padding:34px 14px;font-size:28px;white-space:pre;overflow:hidden">{lines}</div>
    <div id="cad-note" class="t" style="left:64px;top:880px;font-size:28px;color:#9AA4A7">From cad/src/chess_set.py (shortened)</div>
    <div id="cad-glb" class="t chip mono" style="left:640px;top:890px;font-size:32px;opacity:0">chess_set.glb · glass_shards.glb</div>
    <div id="cad-shards" class="t" style="left:430px;top:300px;opacity:0"><div class="big" style="font-size:300px;color:#D98A2B">47</div><div class="big" style="font-size:92px">shards</div>
      <div style="font-size:36px;color:#9AA4A7;margin-top:24px">one solid ball,<br>until it breaks</div></div>""",
            [rise("#cad-kick", 0.2),
             f'tl.fromTo("#cad-code .cl", {{ opacity: 0, x: -14 }}, {{ opacity: 1, x: 0, duration: .25, stagger: .6 }}, {cue("cad", "cad1", "code") - 1.0:.3f});',
             rise("#cad-glb", cue("cad", "cad1", "GLB")),
             fade_out("#cad-code", cad_a - 0.35), fade_out("#cad-note", cad_a - 0.35), fade_out("#cad-glb", cad_a - 0.35),
             rise("#cad-shards", cue("cad", "cad2", "47"))])

# -- Blender
composition("blender", f"""{kicker("bl", "2 · Blender physics", "how the objects move")}
    <div id="bl-stats" class="t low">24 pieces · 47 shards · simulated at 1,200 frames a second</div>
    <div id="bl-lock" class="t chip" style="left:64px;top:170px;opacity:0">Blender locks in the physics. I move the camera.</div>
    <div id="bl-p1" class="t low" style="bottom:148px;opacity:0">Pieces popped apart → start them 0.03 cm up and let them settle</div>
    <div id="bl-p2" class="t low" style="opacity:0">Fallen pieces rolled forever → more damping</div>""",
            [rise("#bl-kick", 0.2), rise("#bl-lock", cue("blender", "sim0", "Blender")), fade_out("#bl-lock", cue("blender", "sim1") - 0.3), rise("#bl-stats", cue("blender", "sim1", "writes")), fade_out("#bl-stats", b1 - 0.35),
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
html = f"""{kicker("mk", "3 · The camera rig", "how it gets made")}
    <div id="mk-a1" class="t big" style="left:64px;top:350px;font-size:110px;color:#9AA4A7">HyperFrames shows</div>
    <div id="mk-a2" class="t big" style="left:64px;top:456px;font-size:110px;color:#9AA4A7">me the video.</div>
    <div id="mk-a3" class="t big" style="left:64px;top:610px;font-size:110px;color:#D98A2B">I wanted the camera.</div>
    <div id="mk-view" style="position:absolute;left:980px;top:260px;width:890px;height:527px">
      <div class="corner" style="left:0;top:0;border-width:6px 0 0 6px"></div><div class="corner" style="right:0;top:0;border-width:6px 6px 0 0"></div>
      <div class="corner" style="left:0;bottom:0;border-width:0 0 6px 6px"></div><div class="corner" style="right:0;bottom:0;border-width:0 6px 6px 0"></div></div>
    <div id="mk-term" class="t mono panel" style="left:64px;top:170px;width:1190px;height:560px;padding:44px 40px;font-size:30px;white-space:pre;opacity:0">{term}</div>
    <div id="mk-note" class="t" style="left:64px;top:752px;font-size:28px;color:#9AA4A7;opacity:0">Real output from a throwaway copy of the project, shortened</div>
    <div id="mk-s1" class="t chip" style="left:1304px;top:520px;opacity:0">Same GLB files</div>
    <div id="mk-s2" class="t chip" style="left:1304px;top:612px;opacity:0">Same lights</div>
    <div id="mk-s3" class="t chip" style="left:1304px;top:704px;opacity:0">Same lens</div>
    <div id="mk-by" class="t chip" style="left:1304px;top:400px;opacity:0">Built with Claude Fable 5.1</div>"""
tw = [rise("#mk-kick", 0.2), rise("#mk-a1", cue("rigmake", "rig1", "Hyperframe")), rise("#mk-a2", cue("rigmake", "rig1", "shows")),
      rise("#mk-a3", cue("rigmake", "rig1", "wanted"))]
tw += [fade_out(f"#mk-{k}", make_b - 0.3, 0.3) for k in ("a1", "a2", "a3", "view")]
tw += [rise("#mk-term", make_b), 'tl.set(".tl", { opacity: 0 }, 0);',
       f'tl.set("#tm-0", {{ opacity: 1 }}, {type_at:.3f});',
       f'tl.fromTo("#tm-0", {{ clipPath: "inset(0 100% 0 0)" }}, {{ clipPath: "inset(0 0% 0 0)", duration: {max(out_at - type_at - 0.2, 0.6):.3f}, ease: "none" }}, {type_at:.3f});']
line_times = [out_at + 0.3 * n for n in range(5)] + [cue("rigmake", "rig2", "loads"), cue("rigmake", "rig2", "same"), cue("rigmake", "rig2", "same") + 0.3]
tw += [f'tl.to("#tm-{n}", {{ opacity: 1, duration: .15 }}, {t:.3f});' for n, t in enumerate(line_times, 1)]
tw += [hidden("#mk-note", out_at + 1.2), rise("#mk-s1", cue("rigmake", "rig2", "same")), rise("#mk-s2", cue("rigmake", "rig2", "same", 1)),
       rise("#mk-s3", cue("rigmake", "rig2", "same", 2))]
tw += [f'tl.to("#mk-term", {{ x: 1240, scale: {552 / 1190:.4f}, transformOrigin: "left top", duration: 1.2, ease: "sine.inOut" }}, {page_at - 0.8:.3f});',
       f'tl.to("#mk-note", {{ x: 1240, y: -312, scale: .72, transformOrigin: "left top", duration: 1.2, ease: "sine.inOut" }}, {page_at - 0.8:.3f});']
tw += [rise("#mk-by", cue("rigmake", "rig3", "built")), fade_out("#mk-by", page_at - 0.9)]
composition("rigmake", html, tw)

# -- rig: flying it, then keys
chips("rig", [("Drag: swing around the board", cue("rig", "fly1", "drag")),
              ("All the way to the other side", cue("rig", "fly1", "keep")),
              ("Drag down: look from up top", cue("rig", "fly2", "Drag")),
              ("Drag up: low on the table", cue("rig", "fly2", "Drag", 1)),
              ("Scroll: push in", cue("rig", "fly3", "Scroll")),
              ("Right drag: slide", cue("rig", "fly3", "Right", 1)),
              ("Lens", cue("rig", "fly4", "lens")), ("Blur", cue("rig", "fly4", "blur")), ("Focus", cue("rig", "fly4", "focus"))])
chips("rigkeys", [("Set a key", cue("rigkeys", "key1", "set")), ("Jump ahead", cue("rigkeys", "key1", "jump")),
                  ("Move somewhere new", cue("rigkeys", "key1", "move")), ("Set another", cue("rigkeys", "key1", "set", 1)),
                  ("And one more", cue("rigkeys", "key1", "one", 1)),
                  ("Play: the camera travels between the keys", cue("rigkeys", "key2", "play"))])

# -- rig into HyperFrames
saved = json.loads((ROOT / "capture" / "rig-saved.json").read_text(encoding="utf-8"))
doc = "".join(f'<div style="display:flex;gap:60px;margin-bottom:22px"><span style="color:#7FB8C0">key {n}</span><span>{k["t"]:.2f} s</span><span>{k["lensMm"]:.0f} mm</span></div>'
              for n, k in enumerate(saved["keys"], 1))
save_at = cue("rigfilm", "film1", "save")
composition("rigfilm", f"""    <div id="ln-save" class="t chip" style="left:48px;top:36px;opacity:0">Save to the project</div>
    <div id="ln-file" class="t panel" style="left:560px;top:250px;width:800px;height:500px;opacity:0">
      <div class="big" style="position:absolute;left:44px;top:34px;font-size:58px;color:#D98A2B">assets/camera.json</div>
      <div class="mono" style="position:absolute;left:44px;top:146px;font-size:44px">{doc}<div style="font-size:32px;color:#9AA4A7;margin-top:14px">position · aim · focus</div></div></div>
    <div id="ln-h1" class="t big" style="left:40px;width:920px;top:150px;text-align:center;font-size:72px;opacity:0">Camera rig</div>
    <div id="ln-h2" class="t big" style="left:980px;width:900px;top:150px;text-align:center;font-size:72px;opacity:0">HyperFrames preview</div>
    <div id="ln-pill" class="t chip mono" style="left:0;right:0;margin:0 auto;width:max-content;top:850px;font-size:34px;opacity:0">both read assets/camera.json</div>
    <div id="ln-play" class="t low" style="opacity:0">HyperFrames playing the camera move saved in the rig</div>
    <div id="ln-new" class="t chip" style="right:64px;bottom:40px;opacity:0">Same objects. New angles.</div>""",
            [hidden("#ln-save", save_at, 0.2), rise("#ln-file", save_at + 0.3),
             fade_out("#ln-save", save_end - 0.35), fade_out("#ln-file", save_end - 0.35),
             rise("#ln-h1", save_end + 0.1), rise("#ln-h2", save_end + 0.25), rise("#ln-pill", cue("rigfilm", "film1", "same")),
             fade_out("#ln-h1", pay - 0.3, 0.25), fade_out("#ln-h2", pay - 0.3, 0.25), fade_out("#ln-pill", pay - 0.3, 0.25),
             rise("#ln-play", cue("rigfilm", "film2", "Hyperframes")), rise("#ln-new", cue("rigfilm", "film2", "Same"))])

# -- HyperFrames, speed, end
composition("hf", """    <div id="lk-title" class="t big" style="left:950px;top:130px;width:920px;text-align:center;font-size:110px;color:#D98A2B">Same look</div>
    <div id="lk-a" class="t chip" style="left:84px;top:450px">My film</div>
    <div id="lk-b" class="t chip" style="left:950px;top:830px">This video</div>
    <div id="lk-what" class="t" style="left:950px;top:920px;width:920px;text-align:center;font-size:40px;color:#C3CBCD;opacity:0">color · light · halation</div>
    <div id="hf-cap" class="t" style="left:0;width:1920px;top:975px;text-align:center;opacity:0"><span class="big" style="font-size:58px">4 · HyperFrames preview</span>
      <span id="hf-note" style="font-size:30px;color:#9AA4A7;margin-left:24px">tube light changed from teal to magenta, then reloaded</span></div>""",
            [rise("#lk-title", cue("hf", "look0", "same")), rise("#lk-what", cue("hf", "look0", "color"))] +
            [f'tl.set("#lk-{k}", {{ opacity: 0 }}, {look_at:.3f});' for k in ("title", "a", "b", "what")] +
            [rise("#hf-cap", look_at + 0.2), rise("#hf-note", change)])

bars = [("cy", "Blender Cycles", "about 40 min", 1000, "#9AA4A7", cue("speed", "speed1", "cycle's")),
        ("ee", "Blender EEVEE", "about 3 min", 75, "#7FB8C0", cue("speed", "speed2", "Eevee")),
        ("hf", "HyperFrames", "33 s", 14, "#D98A2B", cue("speed", "speed2", "Hyperframes"))]
html = '    <div id="sp-title" class="t big" style="left:80px;top:70px;font-size:96px">Time to get the 9.5 second shot out</div>\n'
tw = [rise("#sp-title", 0.3)]
for i, (bid, name, val, width, colour, at) in enumerate(bars):
    y = 260 + i * 190
    html += (f'    <div id="sp-{bid}" class="t" style="left:80px;top:{y}px"><div class="tag" style="color:#ECEFEF">{name}</div>'
             f'<div style="display:flex;align-items:center;gap:26px;margin-top:16px"><div id="sp-{bid}-bar" style="width:{width * .78:.0f}px;height:64px;background:{colour};transform-origin:left center"></div>'
             f'<div class="big" style="font-size:76px;color:{colour}">{val}</div></div></div>\n')
    tw += [rise(f"#sp-{bid}", at), f'tl.fromTo("#sp-{bid}-bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: 1.1, ease: "power3.out" }}, {at:.3f});']
html += """    <div class="t" style="left:1240px;top:150px;font-size:28px;color:#9AA4A7">my Blender test scene (Cycles)</div>
    <div class="t" style="left:1240px;top:908px;font-size:28px;color:#9AA4A7">the finished shot (HyperFrames)</div>
    <div id="sp-foot" class="t" style="left:80px;top:880px;font-size:28px;line-height:1.6;color:#C3CBCD">285 frames at 1080p on an RTX 4080 SUPER. Blender: 3 frames timed, then multiplied out<br>(Cycles 512 samples with denoise). HyperFrames: the whole export, measured.<br>The two looks are not matched. Ballpark only.</div>"""
tw.append(rise("#sp-foot", cue("speed", "speed1", "machine")))
composition("speed", html, tw)

composition("close", """    <div id="cl-q" class="t low">Can you move a camera around GLB objects in HyperFrames?</div>
    <div id="cl-a" class="t chip" style="right:64px;bottom:40px;opacity:0">Yes, with a rig to grab it.</div>
    <div id="end" data-hold style="position:absolute;inset:0;opacity:0">
      <div class="t big" style="left:0;width:1920px;top:210px;text-align:center;font-size:190px">CHASING <span style="color:#7FB8C0">FRAMES.</span></div>
      <div class="t tag" style="left:0;width:1920px;top:480px;text-align:center">Write-up and whole project</div>
      <div class="t mono" style="left:0;width:1920px;top:540px;text-align:center;font-size:36px">git.york.cuny.edu/yorktv/blender-agentic-modeling-animation</div>
      <div class="t tag" style="left:0;width:1920px;top:670px;text-align:center">CAD models</div>
      <div class="t mono" style="left:0;width:1920px;top:730px;text-align:center;font-size:36px">github.com/earthtojake/text-to-cad</div>
      <div class="t" style="left:0;width:1920px;top:900px;text-align:center;font-size:42px;color:#D98A2B">What should I smash next?</div>
    </div>""",
            [rise("#cl-q", cue("close", "end1", "move")), rise("#cl-a", cue("close", "end1", "Yes")),
             fade_out("#cl-q", second - 0.3, 0.25), fade_out("#cl-a", second - 0.3, 0.25),
             f'tl.to("#end", {{ opacity: 1, duration: .6 }}, {cue("close", "end2", "The") - 0.2:.3f});'])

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
ffmpeg("-i", MUSIC, "-i", MUSIC, "-filter_complex",
       f"[0][1]acrossfade=d=8:c1=qsin:c2=qsin,atrim=0:{TOTAL},afade=t=out:st={TOTAL - 4}:d=4",
       "-c:a", "flac", "-sample_fmt", "s16", ROOT / "assets" / "music" / "bed.flac")
audio += (f'      <audio id="music" class="clip" src="assets/music/bed.flac" data-start="0" data-duration="{TOTAL}" '
          f'data-volume="{10 ** (MUSIC_DB / 20):.4f}" data-track-index="21" data-track-kind="music"></audio>\n')

# a short dip through the ground colour at every scene change, and at the rig's two handovers
rf = SC["rigfilm"]["start"]
cuts = [s["start"] for s in scenes[1:]] + [rf + save_end, rf + pay]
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
