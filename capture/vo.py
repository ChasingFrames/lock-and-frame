"""Speaks each line of script.json, then gives it room to breathe.

python capture/vo.py [line ids...]   (no ids: every line with no take yet)
Run with the VoiceStudio venv python, which has the GPU Whisper.

The take as VoiceStudio gave it goes to assets/vo/raw. The paced copy (a longer pause after each
sentence) goes to assets/vo, and its word times to capture/words.
"""
import array, difflib, glob, json, os, re, sys, urllib.request, uuid, wave
from pathlib import Path

from quiet import quiet_point

ROOT = Path(__file__).resolve().parent.parent
API = "http://127.0.0.1:3900"
script = json.loads((ROOT / "script.json").read_text(encoding="utf-8"))
voice = script["voice"]
RAW = ROOT / "assets" / "vo" / "raw"
RAW.mkdir(parents=True, exist_ok=True)


def speak(text):
    edge = uuid.uuid4().hex
    fields = {"text": text, "language": "English", "profile_id": voice["profile_id"], "speed": voice["speed"]}
    body = "".join(
        f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in fields.items()
    ) + f"--{edge}--\r\n"
    req = urllib.request.Request(f"{API}/generate", body.encode("utf-8"),
                                 {"Content-Type": f"multipart/form-data; boundary={edge}"})
    with urllib.request.urlopen(req, timeout=900) as r:
        return r.read()


dll = r"D:\Ai\VoiceStudio\project\.venv\Lib\site-packages\cudnn8_compat\nvidia\cudnn\bin"
os.add_dll_directory(dll)
os.environ["PATH"] = dll + os.pathsep + os.environ["PATH"]
from faster_whisper import WhisperModel

model = WhisperModel(glob.glob("D:/Ai/VoiceStudio/models--Systran--faster-whisper-large-v3/snapshots/*")[0],
                     device="cuda", compute_type="float16")


def words_of(path):
    segs, _ = model.transcribe(str(path), language="en", word_timestamps=True, vad_filter=False,
                               condition_on_previous_text=False, beam_size=5,
                               initial_prompt="Waz, cinematographer, Hyperframes, GLB, Blender, Eevee, Cycles, text to CAD.")
    return [{"text": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)} for s in segs for w in s.words]


def sentence_ends(text, words):
    """Indexes of the heard words that end a sentence in the script (the transcriber's own punctuation is loose)."""
    norm = lambda w: re.sub(r"[^a-z0-9]", "", w.lower())
    said = text.split()
    match = difflib.SequenceMatcher(None, [norm(w) for w in said], [norm(w["text"]) for w in words], autojunk=False)
    heard = {a + k: b + k for a, b, n in match.get_matching_blocks() for k in range(n)}
    return {heard[n] for n, w in enumerate(said) if w.endswith((".", "?", "!")) and n in heard}


def pace(i, text):
    """Lengthens the gap after every sentence, cutting at the quietest point in it."""
    with wave.open(str(RAW / f"{i}.wav")) as w:
        params, rate = w.getparams(), w.getframerate()
        assert w.getnchannels() == 1 and w.getsampwidth() == 2, params
        pcm = array.array("h", w.readframes(w.getnframes()))
    words = words_of(RAW / f"{i}.wav")
    cuts = []  # (sample, seconds of silence to add)
    ends = sentence_ends(text, words)
    for n, (a, b) in enumerate(zip(words, words[1:])):
        if n not in ends:
            continue
        add = voice["sentence_pause"] - (b["start"] - a["end"])
        if add <= 0.02:
            continue
        best = quiet_point(pcm, rate, int((a["end"] - 0.1) * rate), int((max(b["start"], a["end"]) + 0.5) * rate))
        cuts.append((best, add))
    out, last, fade = array.array("h"), 0, int(0.008 * rate)
    for n, (at, add) in enumerate(cuts + [(len(pcm), 0)]):
        piece = pcm[last:at]
        for k in range(min(fade, len(piece))):
            if n > 0:
                piece[k] = int(piece[k] * k / fade)
            if n < len(cuts):
                piece[-1 - k] = int(piece[-1 - k] * k / fade)
        out += piece
        out += array.array("h", [0]) * int(add * rate)
        last = at
    with wave.open(str(ROOT / "assets" / "vo" / f"{i}.wav"), "wb") as w:
        w.setparams(params)
        w.writeframes(out.tobytes())
    for wd in words:
        shift = sum(add for at, add in cuts if at / rate <= wd["start"] + 0.05)
        wd["start"], wd["end"] = round(wd["start"] + shift, 3), round(wd["end"] + shift, 3)
    (ROOT / "capture" / "words" / f"{i}.json").write_text(json.dumps(words), encoding="utf-8")
    return len(out) / rate, " ".join(w["text"] for w in words)


for line in script["lines"]:
    i = line["id"]
    if sys.argv[1:] and i not in sys.argv[1:]:
        continue
    if sys.argv[1:] or not (RAW / f"{i}.wav").exists():
        (RAW / f"{i}.wav").write_bytes(speak(line["text"]))
    seconds, heard = pace(i, line["text"])
    print(i, round(seconds, 2), "s |", heard, flush=True)
