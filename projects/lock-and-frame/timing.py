"""Where every line sits. Shared by build.py and capture/record_rig.py so footage and graphics agree."""
import json
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEAD, GAP, TAIL = 0.7, 0.85, 1.0

#        scene       lines                              extra
SCENES = [("open", ["open"], {"lead": 1.0, "at_least": 9.5}),
          ("map", ["map", "name", "three"], {"tail": 1.4}),
          ("cad", ["cad1", "cad2"], {"tail": 1.5}),
          ("blender", ["sim0", "sim1", "sim1b", "sim2"], {}),
          ("rigmake", ["rig1", "rig0", "rig3", "rig2", "rig4"], {"tail": 1.7}),
          ("control", ["ctl1", "ctl3"], {"lead": 0.3, "tail": 1.4}),
          ("rig", ["fly1"], {"lead": 0.9, "tail": 0.4}),  # step 1, frame it
          ("rigkeys", ["key1"], {"lead": 0.9, "tail": 3.0}),  # step 2, set keys
          ("rigfilm", ["film1"], {"tail": 3.2}),  # step 3, save
          ("hf", ["look0", "look", "code1", "code2", "code3"], {"tail": 2.2}),
          ("close", ["end1", "end2"], {"tail": 5.0})]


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
            t += extra.get("hold", {}).get(i, 0)  # extra breath before this line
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


DISSOLVE = 1.0  # cross dissolve from the colour pass to the second angle, seconds


def color_demo():
    """(start, length, switch times) of the colour-change shot, scene time of "hf"; switch times are from its start."""
    scene = layout()[0]["hf"]
    start = scene["vo"]["code2"] - 0.3
    said = json.loads((ROOT / "capture" / "words" / "code3.json").read_text(encoding="utf-8"))
    lights = scene["vo"]["code3"] - start  # seconds into the demo where the lighting line begins
    # five colour changes on their words, then the original look, the window off, the tube off, and both back
    switches = [round(0.3 + word("code2", w), 3) for w in ("color", "tube", "window", "many", "want")]
    switches += [round(lights + t, 3) for t in (DISSOLVE / 2 - 0.84, word("code3", "off"), word("code3", "kill"), said[-1]["end"] + 0.15)]  # the dissolve starts 0.84 s before the line
    return round(start, 3), round(scene["dur"] - start, 3), switches
