"""Draws the four "how it works" machines and writes assets/video/map-1.webm .. map-4.webm (transparent), timed to the narration.
    python map/render.py                  the clip
    python map/render.py 4                only that machine
    python map/render.py <stills_dir>     only a few stills
"""
import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from timing import layout, map_shots, word  # noqa: E402

SHELL = Path.home() / ".cache/hyperframes/chrome/chrome-headless-shell/win64-152.0.7977.30/chrome-headless-shell-win64/chrome-headless-shell.exe"
FONT = ROOT / "assets/fonts/BebasNeue-Regular.ttf"

scene = layout()[0]["map"]
at = lambda text: scene["vo"]["map"] + word("map", text)
cues = {"fps": 30, "shots": map_shots(), "said": [at("Text"), at("Blender"), at("frame") - 0.3, at("Hyperframes"), at("makes")]}
arg = sys.argv[1] if len(sys.argv) > 1 else ""
only = int(arg) if arg.isdigit() else None
stills = Path(arg) if arg and not only else None

with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / "cues.json").write_text(json.dumps(cues))
    subprocess.run(["node", str(HERE / "build.mjs"), str(Path(tmp) / "cues.json"), str(Path(tmp) / "map.json")], check=True)
    F = json.loads((Path(tmp) / "map.json").read_text(encoding="utf-8"))

W, H = F["width"], F["height"]
font = base64.b64encode(FONT.read_bytes()).decode()
PAGE = f"""<!doctype html><meta charset="utf-8"><style>{F["css"]}
@font-face{{font-family:Bebas;src:url(data:font/ttf;base64,{font})}}
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden;background:transparent!important}}
body.iso{{--anatomy-card:#1c262a;--anatomy-paper:#1c262a;--anatomy-face:#2c393e;--anatomy-top:#3a4a50;
  --anatomy-shade-0:#35444a;--anatomy-shade-1:#2b373c;--anatomy-shade-2:#222c30;--anatomy-shade-3:#1a2225;
  --anatomy-hi:#e3eeef;--anatomy-mid:#86a0a5;--anatomy-lo:#54686e;--anatomy-faint:#394a50;--anatomy-lit:#ffffff}}
svg{{display:block;width:{W}px;height:{H}px}}
.iso-svg path:not([stroke-width]){{stroke-width:1.5px}}
.ivory{{--anatomy-paper:#c3cfd1;--anatomy-face:#d5e0e1;--anatomy-top:#eef5f6;--anatomy-shade-0:#dbe5e6;--anatomy-shade-1:#c3cfd1;--anatomy-shade-2:#a3b2b5;--anatomy-shade-3:#829397;
  --anatomy-hi:#3f5055;--anatomy-mid:#5b6d72;--anatomy-lo:#77898e;--anatomy-faint:#8fa0a4}}
.title{{font:96px Bebas,sans-serif;fill:#ecf0f0;letter-spacing:.04em}}
.name{{font:66px Bebas,sans-serif;letter-spacing:.04em}}
.sub{{font:34px Lato,"Segoe UI",sans-serif;fill:#aab6b9}}</style>
<body class="iso" data-theme="dark"><svg class="iso-svg" viewBox="0 0 {W} {H}" id="s"></svg>
<canvas id="film" width="960" height="540" style="position:absolute;left:0;top:0;transform-origin:0 0"></canvas>"""

# the finished shot, whole 16:9 frames, for the monitor in step 4
with tempfile.TemporaryDirectory() as tmp:
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(ROOT / "assets/video/film.mp4"), "-vf", "scale=960:540",
                    "-q:v", "2", str(Path(tmp) / "%04d.jpg")], check=True)
    FILM = ["data:image/jpeg;base64," + base64.b64encode(f.read_bytes()).decode() for f in sorted(Path(tmp).glob("*.jpg"))]

SHOW = """f => {
  document.getElementById('s').innerHTML = f.svg;
  const c = document.getElementById('film');
  c.style.display = f.film ? 'block' : 'none';
  if (!f.film) return;
  const { frame, open, origin: o, right: r, down: d } = f.film;
  c.getContext('2d').drawImage(window.film[Math.min(frame, window.film.length - 1)], 0, 0);
  c.style.transform = `matrix(${r[0] / 960},${r[1] / 960},${d[0] / 540},${d[1] / 540},${o[0]},${o[1]})`;
  c.style.clipPath = `inset(${50 * (1 - open)}% 0)`;
  c.style.filter = `brightness(${1 + 1.6 * (1 - open)})`;
}"""

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=str(SHELL))
    page = browser.new_page(viewport={"width": W, "height": H})
    page.set_content(PAGE)
    page.evaluate("document.fonts.load('66px Bebas')")
    page.evaluate("""async list => { window.film = await Promise.all(list.map(async src => { const i = new Image(); i.src = src; await i.decode(); return i; })); }""", FILM)

    def shot(frame, **kw):
        page.evaluate(SHOW, frame)
        return page.screenshot(omit_background=True, **kw)

    for k, frames in enumerate(F["shots"], 1):
        if only and k != only:
            continue
        if stills:
            for part in (0.25, 0.35, 0.8):
                shot(frames[int(len(frames) * part)], path=str(stills / f"map-{k}-{int(part * 100)}.png"))
            continue
        enc = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", "30", "-i", "-",
                                "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "20", "-g", "30", "-auto-alt-ref", "0",
                                "-row-mt", "1", str(ROOT / "assets/video" / f"map-{k}.webm")], stdin=subprocess.PIPE)
        for frame in frames:
            enc.stdin.write(shot(frame))
        enc.stdin.close()
        if enc.wait():
            sys.exit("ffmpeg failed")
    browser.close()
print("done")
