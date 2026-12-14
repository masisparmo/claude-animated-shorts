#!/usr/bin/env python3
"""Word timings for the voice-over -> voice/words.json, for Bahasa Indonesia or English.

Every shot, kick and sound in the short is timed to words.json, so it must hold the SCRIPT's words
(spelled as written) with the times the voice really says them.
1. faster-whisper hears the voice with word timestamps (pip install faster-whisper; the model downloads once).
2. The heard words are matched to the script words, so spelling and numbers follow the script;
   script words whisper missed get times between their neighbours (check those by hand).

Output: [{"w": "Tujuh", "s": 0.12, "e": 0.38}, ...]  (seconds; "s"/"e" are what mix.py and story.ts read)

Usage:
  python3 words_whisper.py voice/voice.wav --script voice/script.txt --lang id
  python3 words_whisper.py voice/voice.wav --script voice/script.txt --lang id --model large-v3
"""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path


def norm(w):
    return re.sub(r"[^\w]", "", w.lower())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--script", help="text file with only the spoken words (recommended)")
    ap.add_argument("--lang", default="id", help="id (default) or en")
    ap.add_argument("--model", default="medium", help="faster-whisper model: small / medium (default) / large-v3")
    ap.add_argument("--out", default=None, help="default: words.json next to the audio")
    a = ap.parse_args()

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("pip install faster-whisper")

    script = Path(a.script).read_text(encoding="utf-8") if a.script else ""
    script = "\n".join(l for l in script.splitlines() if l.strip() and not l.lstrip().startswith("#"))
    model = WhisperModel(a.model, device="auto", compute_type="int8")
    segs, info = model.transcribe(a.audio, language=a.lang, word_timestamps=True, vad_filter=False, beam_size=5,
                                  initial_prompt=script[:800] or None)
    heard = [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)} for s in segs for w in s.words if w.word.strip()]
    if not heard:
        sys.exit("whisper heard no words")

    words = heard
    missed = []
    if script:
        sw = script.split()
        sm = difflib.SequenceMatcher(a=[norm(w) for w in sw], b=[norm(h["w"]) for h in heard], autojunk=False)
        out = [None] * len(sw)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
                for k in range(i2 - i1):
                    out[i1 + k] = {"w": sw[i1 + k], "s": heard[j1 + k]["s"], "e": heard[j1 + k]["e"]}
            elif tag == "replace" and j2 > j1:          # n script words heard as m words: spread over their time
                s0, e0 = heard[j1]["s"], heard[j2 - 1]["e"]
                n = i2 - i1
                for k in range(n):
                    out[i1 + k] = {"w": sw[i1 + k], "s": round(s0 + (e0 - s0) * k / n, 3), "e": round(s0 + (e0 - s0) * (k + 1) / n, 3)}
        for i, w in enumerate(out):                     # deleted: whisper missed it -> between neighbours
            if w is None:
                prev = next((out[k]["e"] for k in range(i - 1, -1, -1) if out[k]), 0.0)
                nxt = next((out[k]["s"] for k in range(i + 1, len(out)) if out[k]), prev + 0.3)
                out[i] = {"w": sw[i], "s": round(prev, 3), "e": round(max(prev + 0.05, nxt), 3)}
                missed.append(i)
        words = out

    dest = Path(a.out) if a.out else Path(a.audio).with_name("words.json")
    dest.write_text(json.dumps(words, ensure_ascii=False, indent=0), encoding="utf-8")
    dur = words[-1]["e"] - words[0]["s"]
    print(f"wrote {dest}: {len(words)} words, {dur:.2f} s spoken, {len(words) / max(dur, 0.01):.2f} words/s, lang={a.lang}")
    if missed:
        print("CHECK BY HAND (not heard, time guessed): " + ", ".join(f"#{i} '{words[i]['w']}' {words[i]['s']:.2f}s" for i in missed[:40]))


if __name__ == "__main__":
    main()
