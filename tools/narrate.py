#!/usr/bin/env python3
"""Record one Waypoint edition with the Kokoro neural voice.

Usage: python3 tools/narrate.py --date YYYY-MM-DD --site /path/to/waypoint --out /path/to/audio-checkout
Writes <out>/audio/<date>/<card-id>.mp3 plus manifest.json with per-paragraph timestamps,
so the app can highlight the paragraph being read. Needs: pip install kokoro-onnx soundfile, and ffmpeg.
"""
import argparse, json, os, re, subprocess, sys, tempfile, time, urllib.request
import numpy as np, soundfile as sf

MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = {"kokoro-v1.0.onnx": 300_000_000, "voices-v1.0.bin": 25_000_000}
GAP = 0.45  # seconds of silence between paragraphs

def fetch_models(cache):
    os.makedirs(cache, exist_ok=True)
    for name, min_size in FILES.items():
        path = os.path.join(cache, name)
        if not os.path.exists(path) or os.path.getsize(path) < min_size:
            print(f"downloading {name}…", flush=True)
            subprocess.run(["curl", "-sSLf", "-o", path, MODEL_URL + name], check=True)
    return os.path.join(cache, "kokoro-v1.0.onnx"), os.path.join(cache, "voices-v1.0.bin")

def speakable(s):
    s = re.sub(r"\[([^\]]+)\]\(https://[^)\s]+\)", r"\1", s)   # markdown links -> text
    s = s.replace("`", "").replace("...", "…")
    s = re.sub(r"\s+", " ", s).strip()
    return s

def lines_for(card):
    """Mirror the app: l=0 title+dek, l=i+1 body[i] (strings only), l=len(body)+1 key."""
    body = card.get("body") or []
    out = [(0, f"{speakable(card['title'])}. {speakable(card.get('dek', ''))}")]
    out += [(i + 1, speakable(p)) for i, p in enumerate(body) if isinstance(p, str) and p.strip()]
    if card.get("key"):
        out.append((len(body) + 1, "Takeaway. " + speakable(card["key"])))
    return out

def chunks(text, limit=400):
    """Kokoro is happiest with sentence-sized input; split long paragraphs on sentence ends."""
    parts, cur = [], ""
    for sent in re.split(r"(?<=[.!?…])\s+", text):
        if cur and len(cur) + len(sent) > limit:
            parts.append(cur); cur = sent
        else:
            cur = f"{cur} {sent}".strip()
    if cur: parts.append(cur)
    return parts

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--site", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--bitrate", default="48k")
    ap.add_argument("--cache", default=os.path.expanduser("~/.cache/waypoint-tts"))
    a = ap.parse_args()

    from kokoro_onnx import Kokoro
    model, voices = fetch_models(a.cache)
    k = Kokoro(model, voices)
    lang = "en-gb" if a.voice.startswith("b") else "en-us"
    edition = json.load(open(os.path.join(a.site, "feed", f"{a.date}.json")))
    outdir = os.path.join(a.out, "audio", a.date)
    os.makedirs(outdir, exist_ok=True)
    manifest = {"date": a.date, "voice": a.voice, "engine": "kokoro-v1.0", "cards": {}}
    t0 = time.time()
    for card in edition["cards"]:
        if card.get("quiz"): continue
        pieces, marks, sr, pos = [], [], 24000, 0.0
        for l, text in lines_for(card):
            marks.append({"l": l, "t": round(pos, 2)})
            for part in chunks(text):
                samples, sr = k.create(part, voice=a.voice, speed=a.speed, lang=lang)
                pieces.append(samples); pos += len(samples) / sr
            pieces.append(np.zeros(int(sr * GAP), dtype=np.float32)); pos += GAP
        audio = np.concatenate(pieces)
        with tempfile.NamedTemporaryFile(suffix=".wav") as wav:
            sf.write(wav.name, audio, sr)
            mp3 = os.path.join(outdir, f"{card['id']}.mp3")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav.name, "-ac", "1",
                            "-c:a", "libmp3lame", "-b:a", a.bitrate, mp3], check=True)
        manifest["cards"][card["id"]] = {"file": f"{card['id']}.mp3", "duration": round(len(audio) / sr, 2), "marks": marks}
        print(f"{card['id']}: {len(audio)/sr:.0f}s", flush=True)
    json.dump(manifest, open(os.path.join(outdir, "manifest.json"), "w"), indent=1)
    total = sum(c["duration"] for c in manifest["cards"].values())
    print(f"done: {len(manifest['cards'])} cards, {total/60:.1f} min of audio in {(time.time()-t0)/60:.1f} min")

if __name__ == "__main__":
    main()
