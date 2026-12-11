---
name: lirik-coding
description: Create 9:16 vertical VS Code / TypeScript coding lyric videos as MP4 (H.264 + AAC) for any song - character-by-character typing synced to the vocals, a spring-smoothed macro camera with whip pans and motion blur, depth of field by line distance, neon word glow, autocomplete popups, inline diagnostics and a terminal at the climax, with automatic QC. Use whenever the user asks for a coding lyric video, VS Code lyric edit, programmer-style kinetic typography video, or mentions "lirik coding".
---

# lirik-coding

Build 9:16 vertical (1080x1920) VS Code / TypeScript coding lyric videos for whatever song the user brings. The agent writes a small **score** (code lines plus times) from the user's audio, and the bundled renderer turns it into a smooth **MP4** (Python: Pillow, OpenCV, NumPy, SciPy, piped into FFmpeg) and runs QC on it.

Nothing in this skill belongs to one song. Lyrics, titles and times always come from the user's audio and request.

## When to Use

  - The user asks for a coding-themed lyric video, a VS Code lyric edit, a TypeScript / IDE kinetic typography video, or says "lirik coding".
  - The user gives an audio track or a song segment and wants the words typed out as realistic syntax-highlighted code, with diagnostics and terminal logs.

## Hard Rules

  1. The deliverable is always an `.mp4` (H.264, `yuv420p`, AAC audio, `+faststart`). `scripts/render.py` refuses any other extension. Never hand over webm, html, gif or an image sequence.
  2. Never put lyrics, timestamps or song titles into the skill files. They live only in the job's own `work/score.json`. `assets/score.example.json` only shows the format with neutral code; never reuse its content or times.
  3. Do not present the video before QC passes (Step 4).

## Setup (once per session)

Needs `python3`, `ffmpeg` and `ffprobe` (with libx264 and aac), and the packages in `scripts/requirements.txt`.

```
pip install -r scripts/requirements.txt
python3 scripts/selftest.py
```

`selftest.py` makes a synthetic tone and a neutral code score, renders a short draft and prints `selftest passed` only if the MP4 and QC checks all pass (about 25 s on 2 CPUs). If it fails, fix the environment first. The usual causes are a missing font (point `LIRIK_FONT_MONO_BOLD`, `LIRIK_FONT_MONO_ITALIC`, `LIRIK_FONT_UI_BOLD`, `LIRIK_FONT_UI_REGULAR` at a `.ttf` file) or an ffmpeg without libx264.

## Steps

### 1. Audio Extraction and Center-Vocal Timing

  - Inspect the uploaded audio with `ffprobe` and cut the requested segment to AAC. Score times are relative to the start of this segment.

```
mkdir -p work output
ffprobe -v error -show_entries format=duration:stream=codec_name,sample_rate,channels -of default=nw=1 INPUT_AUDIO
ffmpeg -y -ss START -t LENGTH -i INPUT_AUDIO -vn -c:a aac -b:a 192k work/segment.m4a
python3 scripts/analyze_audio.py work/segment.m4a --out work/analysis.json
```

  - `analyze_audio.py` isolates the center vocal (350-3200 Hz bandpass on `(L+R)/2` minus `0.5 * |(L-R)/2|`) so drums and wide stereo synths do not move the cues. The JSON printed on stdout has `onsets` (candidate word starts), `phrases` (vocal spans as `[start, end]`) and `climax.t` (loudest stretch). The climax is only a suggestion: copy it into the score yourself if it fits, because the renderer never applies it automatically.
  - Onsets are syllable-level and heuristic. Treat them as strong hints, then check them in the draft.

### 2. Write the Score

Map each lyric phrase to one realistic TypeScript/JS statement and write `work/score.json` (full field list in `references/score-schema.md`, format example in `assets/score.example.json`).

  - Statement shapes that read well: function declarations, chained method calls, `const x = call("string")`, arrow callbacks, comments, `return`. The sung words must stay readable as identifiers, string contents or comments.
  - `t0` is the vocal onset of the phrase and `t1` is when its last word ends. Typing speed is set by `t1 - t0`, so a line that is too short for its length looks like a jump (the validator warns above 30 chars/s).
  - Keep each line at about 36 columns or fewer. The camera shows at most 44 columns even when zoomed out, and the tests only covered lines up to 35 columns.
  - Leave a gap of about 0.3 s or more between one line's `t1` and the next line's `t0` whenever the vocal allows it. The camera whips to the next line during that gap. Without a gap the whip happens while the first characters are typing, and the cursor may leave the frame for a few frames. If phrases are back to back, end the earlier line a little before its phrase ends.
  - Add `anchors` (`[char index, seconds]`) only for words that must land exactly on a beat.
  - Add details sparingly and only where the song supports them: `squiggles` and `badge` on a line that "fails", `popup` for an autocomplete on a call, a `terminal` block near the climax, and `climax.t` where the camera should pull back.
  - Run the validator, and optionally snap times to detected onsets:

```
python3 scripts/validate_score.py work/score.json --analysis work/analysis.json
python3 scripts/validate_score.py work/score.json --analysis work/analysis.json --snap 0.15 --write work/score.snapped.json
```

Errors (exit code 1) must be fixed. Warnings are advice.

### 3. Render: Draft First, Then Final

```
python3 scripts/render.py --score work/score.json --audio work/segment.m4a --analysis work/analysis.json --out work/draft.mp4 --preset draft
python3 scripts/render.py --score work/score.json --audio work/segment.m4a --analysis work/analysis.json --out output/video.mp4 --preset final
```

  - `draft` is 540x960 at 24 fps and renders close to real time. `final` is 1080x1920 at 30 fps and takes roughly 8 to 10 seconds of wall time per second of video on 2 CPUs (a 40 s clip is about 5 to 7 minutes). Start it in the background (`nohup ... > work/final.log 2>&1 &`) and poll the log.
  - Preview part of the timeline at final quality with `--window FROM TO`, or single frames with `--stills 3.2,7.5`.
  - Tweak the look with `--set key=value` (for example `--set pan_omega=5`). The keys and their effect are in `references/camera-and-smoothness.md`.
  - The renderer writes `<out>_qc/contact_sheet.png` and `<out>_qc/qc_report.json` next to the video.

### 4. Mandatory Self-QC Before Delivery

  - Inspect `<out>_qc/contact_sheet.png` (16 labeled keyframes in a 4x4 sheet) with `view_file`. Go through the visual checklist in `references/qc-checklist.md`: readable text inside the glow, visible depth-of-field falloff, alternating tilt, whip blur without double images, popups not covering the active text, fade in and out, and a clean final pullback that shows the whole function and the terminal.
  - Read `qc_report.json`. `passed` must be `true`. Failures are written in plain words, and `references/qc-checklist.md` maps each one to a fix.
  - Fix, re-render the draft, and only then re-render the final. Present the final `.mp4` with `google:show_file`.

## Why It Looks Smooth

  - The camera is a two-stage critically damped spring rather than an exponential average, so velocity and acceleration both stay continuous. It looks about 0.26 s ahead of the cursor and starts the whip into a new line during the gap.
  - Each new line gets a fast whip with velocity-dependent motion blur, then settles. Zoom breathes out slightly at line starts and follows how much of the line is typed.
  - Depth of field comes from the distance to the active line, so neighbours blur and dim progressively instead of one fixed band.
  - Letters fade in over about two frames, the first letter of a token pops, and the active word gets a neon glow and a coloured cursor halo.
  - The video fades in from black and out to black. At `climax.t` the camera pulls back to show the whole function, and the terminal and status bar appear.

Measured on the neutral test score with the pan path only (see `references/camera-and-smoothness.md`): the spring camera's jerk RMS is about 7.6x lower than an exponential-average camera with 0.89 inertia, and its p99 acceleration is about 2.2x lower.

## Gotchas

  - Do not guess word timings from mono RMS energy. Use the center-band vocal result, or drums will shift the cues.
  - Always run `validate_score.py` before rendering. A score with errors is rejected by `render.py` with exit code 2.
  - Keep text above the QC glyph-size limit (about 34 px tall at 1080 wide). Lowering `macro_chars` or raising `wide_chars` too far shrinks the text and QC will fail.
  - Grain costs a lot of bitrate. The default is `grain=0.003` with `crf=20` (about 4 Mbps at 1080x1920). With `grain=0.012` the same clip came out near 15 Mbps even at crf 22.
  - If you edit plate or effect code, composite translucent layers with premultiplied alpha (`lirik/blend.py`) and never draw semi-transparent fills straight onto an RGBA plate.
  - Keep `--audio-start 0` for a pre-cut segment. Use `--audio-start` only if you pass the full track.
  - Only TypeScript / JavaScript syntax is highlighted. Other languages render as plain text unless you give `types` ranges (see `references/score-schema.md`).

## Known Limits

  - Verified on a Linux sandbox (Python 3.13, ffmpeg 6.1) with neutral synthetic content only. It has not been run on Termux or on real songs by the author of this package, so check the first real draft carefully.
  - Audio onsets are heuristic and work best on songs with a clear lead vocal.
  - The 7.6x and 2.2x figures compare against a reconstruction of an exponential-average camera, not against any specific earlier renderer.

## Files

| Path | Purpose |
| --- | --- |
| `scripts/render.py` | Score + audio to MP4, contact sheet and QC report |
| `scripts/analyze_audio.py` | Center-vocal onsets, phrases, climax, envelopes |
| `scripts/validate_score.py` | Score checks, onset distance warnings, `--snap` |
| `scripts/selftest.py` | End-to-end check with synthetic data |
| `scripts/bench_camera.py` | Camera smoothness metrics against an exponential-average baseline |
| `scripts/lirik/` | Renderer modules (config, camera, plate, effects, lens, qc, ...) |
| `references/score-schema.md` | Every score field |
| `references/camera-and-smoothness.md` | Camera model, tuning keys, measured numbers |
| `references/qc-checklist.md` | Automatic checks, visual checklist, fixes |
| `assets/theme.default.json` | Default colors, copy and pass with `--theme` |
| `assets/score.example.json` | Format example with neutral code |
