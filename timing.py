"""Where every line sits. Shared by build.py and capture/record_rig.py so footage and graphics agree."""
import json
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEAD, GAP, TAIL = 0.7, 0.85, 1.0

#        scene       lines                              extra
SCENES = [("open", ["open"], {"lead": 1.0, "at_least": 9.5}),
          ("map", ["map", "name"], {"tail": 1.6}),
          ("cad", ["cad1", "cad2"], {"tail": 4.0}),
          ("blender", ["sim0", "sim1", "sim2"], {}),
          ("rigmake", ["rig1", "rig3", "rig2"], {"tail": 1.4}),
          ("rig", ["fly1", "fly2", "fly3", "fly4"], {"lead": 0.9, "gap": 1.1, "tail": 1.8}),
          ("rigkeys", ["key1", "key2"], {"lead": 0.9, "tail": 3.6}),
          ("rigfilm", ["film1", "film2"], {"gap": 3.8, "tail": 3.2}),
          ("hf", ["look0", "look"], {}),
          ("speed", ["speed1", "speed2"], {"tail": 1.6}),
          ("close", ["end1", "end2"], {"tail": 6.0})]


def seconds(line_id):
    with wave.open(str(ROOT / "assets" / "vo" / f"{line_id}.wav")) as w:
        return w.getnframes() / w.getframerate()


def word(line_id, text, nth=0):
    """Time of `text` inside its line."""
    data = json.loads((ROOT / "capture" / "words" / f"{line_id}.json").read_text(encoding="utf-8"))
    hits = [w for w in data if w["text"].strip(".,?!-").lower() == text.lower()]
    if len(hits) <= nth:
        raise SystemExit(f"{line_id}: no word {text!r} #{nth}; the line changed, so update its cue")
    return hits[nth]["start"]


def layout():
    scenes, clock = {}, 0.0
    for sid, lines, extra in SCENES:
        t, starts = extra.get("lead", LEAD), {}
        for i in lines:
            starts[i] = t
            t += seconds(i) + extra.get("gap", GAP)
        dur = round(max(t - extra.get("gap", GAP) + extra.get("tail", TAIL), extra.get("at_least", 0)) * 30) / 30
        scenes[sid] = {"id": sid, "start": round(clock, 4), "dur": round(dur, 4), "vo": starts}
        clock = round(clock + dur, 4)
    return scenes, clock


PUSH = 0.74  # the catalog's page-slide: seconds for one machine to push the last one out


def map_shots():
    """(from, to) of each "how it works" machine inside the map scene: each arrives as its step is named."""
    scene = layout()[0]["map"]
    at = lambda text: scene["vo"]["map"] + word("map", text)
    starts = [0.0] + [round(x - 0.6, 3) for x in (at("Blender"), at("frame") - 0.3, at("Hyperframes"))]
    return [[start, round(starts[i + 1] + PUSH, 3) if i < 3 else scene["dur"]] for i, start in enumerate(starts)]
