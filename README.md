# Claude Animated Shorts

The free Claude skill from the video **"How to Make Viral Animated Shorts Using Claude (Full Workflow)"**.

It makes vertical animated story videos of up to 3 minutes (classic 55-70 s shorts, or extended 70-180 s): 2D characters in a colourful 3D world, narrated in **Bahasa Indonesia or English**, with ink outlines, a painted town, lens blur, gliding cameras, a march score and sound effects. Everything is rendered with three.js inside Remotion on your own PC, with no AI video generator.

Proven on **The Bridge That Fell for a Song**, a 67 s short about the 1831 Broughton bridge.

## What's inside
| Path | What it is |
|---|---|
| `SKILL.md` | The skill: the full pipeline, every rule, every fix, and the final look values |
| `templates/bridge/` | The full source of the bridge short: world, characters, ink, lens blur, grade, story/camera |
| `templates/audio/` | The synthesized sound: SFX, march music, the mix with ducking and loudness |
| `templates/voice/` | Voice-over with **Gemini TTS** (`tts_gemini.py`, Indonesian or English) and word timings with faster-whisper (`words_whisper.py`) |
| `templates/scripts/` | Stills, side-by-side sheets, shot merge and frame-by-frame QA helpers |
| `references/STYLE_BIBLE.md` | The script and visual formula measured from 20 reference shorts |
| `references/reports/` | Seven measured reports: motion, depth, textures, characters, lighting, outlines, grade |
| `references/frames/` | 38 full-size reference frames (540x960) to compare your frames against |
| `references/sheets/` | 20 contact sheets, one per reference short, 60 frames each (1,200 frames) |

## Install
1. Copy this folder to `~/.claude/skills/cartoon-3d-short/` (clone it there, or download the ZIP).
2. You need [Remotion](https://www.remotion.dev/) with `@remotion/three`, plus Node, Python 3 and ffmpeg. For the Gemini voice-over: a `GEMINI_API_KEY` ([free key](https://aistudio.google.com/apikey)) and `pip install faster-whisper`.
3. In Claude Code, say: *"Use the cartoon short skill and make a short about …"*. For a longer one: *"… make a 2-minute video about …"* (max 3 minutes). In Indonesian: *"Pakai skill cartoon short, buat video 2 menit berbahasa Indonesia tentang …, VO pakai Gemini TTS"*.

Claude then follows `SKILL.md`: topic and facts, then script, then voice, then the shot plan in `story.ts`, then stills, then renders. Agents check your frames against the reports and the frames, and you get the final 2K render and sound mix.

## Notes
- Videos over ~90 s are rendered in parts and joined (see SKILL.md); a 3-minute 2K render takes about 25 minutes.
- Set `REMOTION_TMP` to a folder on a big drive. Every Remotion bundle copies `public/` (~1.3 GB) into the temp folder.
- Story, characters and voice should always be your own. Use the references for the look, not the content.

## License
The code and docs are MIT (see `LICENSE`). The reference frames are included for style study only.
