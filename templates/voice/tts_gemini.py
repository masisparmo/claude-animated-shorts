#!/usr/bin/env python3
"""Voice-over with Gemini TTS (Google GenAI / Gemini API), Bahasa Indonesia or English.

Writes voice/voice.wav exactly as mix.py wants it: 48 kHz, mono, 24-bit.
Pure Python stdlib + ffmpeg (no pip install needed).

API key: GEMINI_API_KEY (or GEMINI_API_KEYS="key1,key2" to rotate keys on 429 / quota errors),
from the environment or a .env file in the current folder. Get a key at https://aistudio.google.com/apikey.
Never write the key into SCRIPT.md, notes or memory.

Models: GEMINI_TTS_MODEL (default gemini-3.8-flash-tts), then GEMINI_TTS_FALLBACK_MODEL
(default gemini-2.5-flash-preview-tts) if the first one fails.

Usage:
  python3 tts_gemini.py --script voice/script.txt --lang id --out voice/voice.wav
  python3 tts_gemini.py --text "Tujuh puluh empat tentara merobohkan jembatan besi." --lang id --voice Charon
  python3 tts_gemini.py --script voice/script.txt --lang id --style "pencerita santai, cepat, datar" --chunk-words 120

script.txt = ONLY the spoken words (one sentence or paragraph per line), no facts, no headings.
Long scripts (Medium / Long videos) are spoken in chunks of whole sentences and joined with a short gap,
so a 3-minute voice-over keeps one steady tone and never gets cut off.
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
PRIMARY = os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
FALLBACK = os.environ.get("GEMINI_TTS_FALLBACK_MODEL", "gemini-2.5-flash-preview-tts")

# one steady narrator (SKILL.md rule: "Voice: one steady tone"); fast short-form pace
STYLE = {
    "id": "a single adult male narrator for a short animated story video, speaking natural everyday Bahasa Indonesia "
          "(Jakarta pronunciation, not formal news-anchor Indonesian), fast and steady pace with almost no pauses, "
          "one steady deadpan tone, light dry humour",
    "en": "a single adult male narrator for a short animated story video, natural spoken English, fast and steady pace "
          "with almost no pauses, one steady deadpan tone, light dry humour",
}
VOICES = "Charon (male, warm, default), Puck (male, bright), Fenrir (male, deep), Orus (male, firm), Kore (female, clear), Aoede (female, warm), Leda (female, young)"


def load_dotenv():
    p = Path(".env")
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*([A-Z_]+)\s*=\s*(.*)\s*$", line)
            if m and m.group(1) not in os.environ:
                os.environ[m.group(1)] = m.group(2).strip().strip('"').strip("'")


def api_keys():
    raw = os.environ.get("GEMINI_API_KEYS") or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    keys = [k.strip() for k in raw.split(",") if k.strip()]
    if not keys:
        sys.exit("No Gemini API key. Set GEMINI_API_KEY (or put GEMINI_API_KEY=... in .env). Get one at https://aistudio.google.com/apikey")
    return keys


def sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    return [s for s in re.split(r"(?<=[.!?…])\s+", text) if s]


def chunks(text, max_words):
    """Whole sentences, at most max_words words per chunk (0 = one chunk)."""
    if max_words <= 0 or len(text.split()) <= max_words:
        return [re.sub(r"\s+", " ", text).strip()]
    out, cur, n = [], [], 0
    for s in sentences(text):
        w = len(s.split())
        if cur and n + w > max_words:
            out.append(" ".join(cur)); cur, n = [], 0
        cur.append(s); n += w
    if cur: out.append(" ".join(cur))
    return out


def prompt(text, lang, style):
    lang_line = {"id": "Speak in Bahasa Indonesia.", "en": "Speak in English."}.get(lang, "")
    return (f"Read the following text aloud in one continuous take as {style}. {lang_line} "
            f"Say every word exactly as written, add nothing, no sound effects, no intro, no outro:\n\n{text}")


def call(model, key, payload):
    req = urllib.request.Request(API.format(model=model), data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())


def synth(text, lang, style, voice, keys):
    payload = {"contents": [{"parts": [{"text": prompt(text, lang, style)}]}],
               "generationConfig": {"responseModalities": ["AUDIO"],
                                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    errs = []
    for model in dict.fromkeys([PRIMARY, FALLBACK]):
        for attempt in range(len(keys) * 2):
            key = keys[attempt % len(keys)]
            try:
                resp = call(model, key, payload)
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", "replace")[:300]
                errs.append(f"{model} key#{attempt % len(keys) + 1}: HTTP {e.code} {body}")
                if e.code in (429, 500, 503):
                    time.sleep(2 + attempt * 3); continue
                break                                    # 400/403/404: try the fallback model
            except (urllib.error.URLError, TimeoutError) as e:
                errs.append(f"{model}: {e}"); time.sleep(3); continue
            for c in resp.get("candidates") or []:
                for p in (c.get("content") or {}).get("parts") or []:
                    d = p.get("inlineData") or p.get("inline_data")
                    if d and d.get("data"):
                        return base64.b64decode(d["data"]), (d.get("mimeType") or d.get("mime_type") or "audio/L16;rate=24000"), model
            errs.append(f"{model}: no audio in response {json.dumps(resp)[:300]}")
            break
    sys.exit("Gemini TTS failed:\n  " + "\n  ".join(errs))


def to_wav(data, mime, path):
    """Raw PCM (audio/L16;rate=24000) or any encoded audio -> mono WAV at its own rate."""
    low = mime.lower()
    if data[:4] == b"RIFF":
        Path(path).write_bytes(data); return
    if "l16" in low or "pcm" in low:
        m = re.search(r"rate=(\d+)", low)
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(m.group(1)) if m else 24000); w.writeframes(data)
        return
    raw = Path(str(path) + ".bin"); raw.write_bytes(data)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-ac", "1", str(path)], check=True); raw.unlink()


def main():
    ap = argparse.ArgumentParser(description="Gemini TTS voice-over -> voice.wav (48 kHz mono 24-bit)")
    ap.add_argument("--script", help="text file with only the spoken words")
    ap.add_argument("--text", help="spoken words directly (instead of --script)")
    ap.add_argument("--lang", default="id", choices=["id", "en"], help="id = Bahasa Indonesia (default), en = English")
    ap.add_argument("--voice", default="Charon", help="Gemini prebuilt voice: " + VOICES)
    ap.add_argument("--style", help="delivery direction in plain words (default: one steady fast deadpan narrator)")
    ap.add_argument("--chunk-words", type=int, default=130, help="max words per TTS call, whole sentences (0 = one call)")
    ap.add_argument("--gap", type=float, default=0.12, help="seconds of silence between chunks")
    ap.add_argument("--out", default="voice/voice.wav")
    a = ap.parse_args()

    load_dotenv()
    text = a.text if a.text else Path(a.script or "voice/script.txt").read_text(encoding="utf-8")
    text = "\n".join(l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#"))
    style = a.style or STYLE[a.lang]
    keys = api_keys()
    parts = chunks(text, a.chunk_words)
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    words = len(text.split())
    print(f"Gemini TTS: {words} words, {len(parts)} chunk(s), lang={a.lang}, voice={a.voice}", file=sys.stderr)

    with tempfile.TemporaryDirectory() as td:
        wavs = []
        for i, t in enumerate(parts):
            data, mime, model = synth(t, a.lang, style, a.voice, keys)
            p = Path(td) / f"c{i:03d}.wav"; to_wav(data, mime, p); wavs.append(p)
            print(f"  chunk {i + 1}/{len(parts)}: {len(t.split())} words, {model}", file=sys.stderr)
        # trim each chunk's edge silence, join with a fixed gap, resample to 48 kHz mono 24-bit
        trim = "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,areverse," \
               "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.02,areverse"
        inputs, fl = [], []
        for i, p in enumerate(wavs):
            inputs += ["-i", str(p)]
            fl.append(f"[{i}:a]aresample=48000,{trim},apad=pad_dur={a.gap if i < len(wavs) - 1 else 0}[a{i}]")
        fl.append("".join(f"[a{i}]" for i in range(len(wavs))) + f"concat=n={len(wavs)}:v=0:a=1[o]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fl), "-map", "[o]",
                        "-ac", "1", "-ar", "48000", "-c:a", "pcm_s24le", str(out)], check=True)

    with wave.open(str(out)) as w:
        dur = w.getnframes() / w.getframerate()
    print(f"wrote {out}: {dur:.2f} s, {words / dur:.2f} words/s "
          f"(video max 180 s{'  <-- TOO LONG, shorten the script' if dur > 180 else ''})")


if __name__ == "__main__":
    main()
