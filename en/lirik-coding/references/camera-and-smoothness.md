# Camera and smoothness

## How the camera is built

  1. **Targets.** For every instant the renderer works out where the camera wants to be: the point on the code plate that is `lead` seconds ahead of the cursor on the current line, a zoom, and a roll / yaw / pitch that alternates sign on each line.
  2. **Look-ahead trigger.** The camera switches to line *i* at `max(end of line i-1 + 0.04 s, t0 of line i - lead_max)`, never later than `t0`. That is why a gap between lines gives the whip room to finish before typing starts.
  3. **Two springs in series.** A fast pre-filter (`pre_omega`) removes the hard step of the target, then a critically damped spring (`damping` near 0.92) follows it. Position uses `pan_omega`, and `whip_omega` during the whip window (`whip_time` seconds after the switch). Zoom uses `zoom_omega`, rotation `rot_omega`. The springs are integrated at 240 Hz (`sim_hz`) and sampled per frame, so velocity and acceleration stay continuous. A plain exponential average only keeps position continuous.
  4. **Zoom follows the line.** Visible columns are `clip(grow * typed + 5, macro_chars, wide_chars)`. Short stretches stay in macro view, long lines widen gradually. A short dip (`breath`) at each line start makes the camera pull back a little before it pushes in.
  5. **Screen lock.** The cursor is held near `cursor_x` / `cursor_y` of the frame (default 60 % across, 52 % down). The camera lag means it drifts toward the edge during a whip and catches up.
  6. **Projection.** The plate is warped with a pinhole homography (focal length `focal` times frame width), so roll, yaw and pitch give real perspective instead of a flat rotation.
  7. **Motion blur.** Each frame is rendered at several sub-frame times (up to `motion_samples`, shutter fraction `shutter`) and a directional smear fills the gaps. The sample count scales with how far the plate moves on screen, so still moments stay sharp and whips blur.
  8. **Depth of field.** Each line gets a blur and dim level from its distance to the active line, then a soft screen-space mask is applied. During the pullback DOF is reduced so the full function stays readable.
  9. **Finishing.** Bloom, vignette, light grain, fade in from black and fade out to black.

## Tuning keys

Pass with `--set key=value`, repeatable. Change one at a time and compare drafts.

| Key | Default | What it does |
| --- | --- | --- |
| `macro_chars` | 15 | Columns across the frame at closest zoom. Higher means smaller text and more context. |
| `wide_chars` | 44 | Most columns the camera shows while following a long line. |
| `grow` | 0.7 | Extra visible columns per typed character. |
| `cursor_x`, `cursor_y` | 0.60, 0.52 | Where the cursor sits on screen (fractions). |
| `roll_deg`, `yaw_deg`, `pitch_deg` | 4.5, 7, 2 | Tilt amplitude. Roll and yaw swap sign every line. |
| `focal` | 1.15 | Perspective strength. Lower looks more dramatic. |
| `pan_omega` | 6.0 | Pan stiffness. Lower is floatier, higher is tighter. |
| `whip_omega`, `whip_time` | 9.0, 0.38 | Stiffness and length of the whip into a new line. |
| `zoom_omega`, `rot_omega`, `pull_omega` | 3.4, 3.0, 2.1 | Zoom, tilt and pullback speed. |
| `pre_omega` | 18 | Pre-filter. Lower rounds off the whip start more. |
| `lead`, `lead_max` | 0.26, 0.6 | Look-ahead on the cursor, and the earliest the whip may start before `t0`. |
| `damping` | 0.92 | Spring damping ratio (1 is critical). |
| `breath` | 0.16 | Depth of the zoom dip at line starts. |
| `sway` | 1 | Slow idle drift of the tilt. 0 turns it off. |
| `dof`, `bloom`, `vignette`, `grain` | 1, 0.55, 0.35, 0.003 | Look strengths. Keep grain small: it is the biggest bitrate cost. |
| `pulse` | 0.35 | How much glow and cursor brightness follow the audio energy. |
| `particles` | 1 | Density of drifting particles. 0 turns them off. |
| `pop_scale`, `char_fade` | 1.55, 0.075 | First-letter pop size and letter fade-in time (seconds). |
| `typing_jitter` | 0.16 | Randomness of typing rhythm between anchors. |
| `motion_samples`, `shutter` | 9 (5 in draft), 0.5 | Motion blur quality and strength. |
| `fade_in`, `fade_out` | 0.6, 1.0 | Fade durations (seconds). |
| `crf`, `x264_preset`, `fps`, `width`, `height` | preset | Encoder and size. `final`: crf 20, `medium`, 30 fps, 1080x1920. `draft`: crf 27, `veryfast`, 24 fps, 540x960. |
| `seed` | 7 | Seed for jitter and particles. The same score and seed gives the same video. |

Recipes (each one was rendered as a draft on the neutral 18 s test score and passed QC):

| Goal | Settings | Cursor visible | Pan jerk RMS (draft preset) |
| --- | --- | --- | --- |
| Default | none | 100 % | 684 |
| Dreamier, slower song | `--set pan_omega=4.5 --set whip_omega=7 --set breath=0.2` | 98.6 % | 467 |
| Punchy, fast song | `--set pan_omega=7 --set whip_omega=11` | 100 % | 916 |
| Gentler whip | `--set whip_omega=8 --set pre_omega=14` | 98.6 % | 454 |
| Less tilt | `--set roll_deg=3 --set yaw_deg=4` | 100 % | 684 |

Softer settings let the cursor drift farther at line starts, so the cursor-visible ratio drops toward the 97 % limit. On a score with tighter gaps between lines the dreamy and gentle-whip recipes may fail QC; widen the gaps or go back toward the defaults.

## Measuring smoothness

```
python3 scripts/bench_camera.py --score work/score.json --preset final
```

It prints speed, acceleration and jerk of the camera's pan path (in font-size units per second, so it does not depend on resolution) for the spring camera and for an exponential-average camera with 0.89 inertia (`--inertia`). The baseline is a reconstruction of that kind of camera, not a specific earlier renderer.

On the neutral 18 s test score with the final preset:

| Metric | Spring | Exponential average | Ratio |
| --- | --- | --- | --- |
| Speed p99 | 42.3 | 47.6 | 1.13x |
| Acceleration p99 | 380 | 828 | 2.18x |
| Jerk RMS | 712 | 5404 | 7.59x |

The numbers cover the pan path only. They do not measure zoom, tilt or motion blur, and they come from one synthetic score.
