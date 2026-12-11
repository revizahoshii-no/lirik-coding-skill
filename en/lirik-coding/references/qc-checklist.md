# QC checklist

Run it on the draft first, then again on the final. `render.py` exits with 0 when every automatic check passes, 1 when QC fails, 2 for bad input (not `.mp4`, invalid score, missing audio), 3 when ffmpeg is missing and 4 when ffmpeg fails.

## Automatic checks (`<out>_qc/qc_report.json`)

| Check | Pass rule | If it fails |
| --- | --- | --- |
| File: container, codec, pixel format | `mp4`, `h264`, `yuv420p` | Do not edit the encoder command. Re-run on a machine whose ffmpeg has libx264. |
| File: size, fps, duration | Match the preset, duration within tolerance | Check `--window` and the audio length. |
| File: audio | AAC stream present when `--audio` was given | Check the audio path and that the file has an audio stream. |
| File: faststart | `moov` atom before media data | Encoder flags were changed. |
| File: extension | `.mp4` | Use an `.mp4` output name. |
| `cursor_visible_ratio` | At least 0.97 of typing frames have the cursor inside 4 % to 96 % across and 8 % to 92 % down | Leave a gap before the line (shorten the previous `t1`), shorten the line, or lower `whip_omega` / `lead`. |
| `min_glyph_px` | At least 34 px tall at 1080 wide (scaled for other widths) | Lower `wide_chars` or `grow`, or shorten very long lines. |
| Black frames | None outside the fade windows | Something zoomed or panned off the plate. Check `camera.cues`. |
| `camera` | Reported only: speed, acceleration and jerk of the pan path | Compare between runs when tuning. |

The report also lists `cursor_y_std_px` (how steadily the cursor holds its height, lower is steadier) and `motion_blur_samples_max`.

## Visual checklist (contact sheet, via `view_file`)

  - [ ] Text inside the glow is crisp and readable on the active line
  - [ ] Neighbouring lines blur and dim progressively, not as one hard band
  - [ ] Tilt alternates from line to line, with perspective but no flipped or clipped text
  - [ ] Frames during a whip show directional blur, never two sharp copies of the text
  - [ ] Autocomplete popup and badge do not cover the characters being typed
  - [ ] Squiggles sit under the right characters
  - [ ] The first frames fade in from black and the last frames fade out to black
  - [ ] The pullback frame shows the whole function and the terminal, sharp enough to read
  - [ ] The terminal text is readable and in the right order
  - [ ] No frame shows an empty plate or a cut-off window chrome

## Common problems

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Cursor leaves the frame at line starts | Next line starts right after the previous one ends | Add a gap of 0.3 s or more, or raise `lead_max` slightly |
| Text feels small | Long lines make the camera widen | Shorten the line, lower `wide_chars` |
| Camera feels slow or floaty | Low `pan_omega` | Raise `pan_omega` to 6.5 or 7 |
| Whip feels violent | High `whip_omega` or low `pre_omega` | Lower `whip_omega` to 8, or `pre_omega` to 14 |
| Double images during a whip | Too few motion blur samples | Use the `final` preset, or raise `motion_samples` |
| File is huge | High grain or low crf | Keep `grain` at 0.003 or lower, `crf` at 20 or higher |
| Typing looks like it jumps | `t1 - t0` too short for the line | Widen the window or shorten the code (the validator warns above 30 chars/s) |
| Font or glyph error at start | No suitable font found | Set `LIRIK_FONT_MONO_BOLD`, `LIRIK_FONT_MONO_ITALIC`, `LIRIK_FONT_UI_BOLD`, `LIRIK_FONT_UI_REGULAR` to `.ttf` / `.otf` paths |
