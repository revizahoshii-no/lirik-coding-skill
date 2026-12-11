# Score schema

The score is one JSON file the agent writes for each job. All times are seconds from the start of the audio segment that is passed to `--audio`. A working format example (neutral code, not a template to copy) is `assets/score.example.json`.

## Top level

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `duration` | number | yes | Video length in seconds. No line may end after it. |
| `lines` | array | yes | Code lines in the order they are typed. |
| `meta` | object | no | Text shown in the window chrome. |
| `terminal` | object | no | Terminal panel that appears near the climax. |
| `climax` | object | no | `{ "t": seconds }`, when the camera starts pulling back. |
| `camera` | object | no | `{ "cues": [...] }` manual zoom adjustments. |

## meta

| Field | Default | Shown as |
| --- | --- | --- |
| `file` | `lyrics.ts` | First tab name and breadcrumb file |
| `project` | file name without extension | Sidebar project name |
| `folder` | `src` | Breadcrumb folder |
| `title` | empty | Window bar text, shown before the file and project names |
| `symbol` | first `function`/`class` name found in the code | Last breadcrumb item |
| `branch` | `main` | Status bar branch |
| `tabs` | none | Extra inactive tab names (array of strings) |

Use what the user asked for. Do not invent a title.

## lines[]

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `code` | string | yes | One line of code. Tabs become two spaces. Leading spaces are indentation and appear instantly. |
| `t0` | number | yes | When typing starts (vocal onset of the phrase). |
| `t1` | number | yes | When typing ends (end of the last word). Must be greater than `t0`. |
| `anchors` | array | no | `[[char index, seconds], ...]`. The character at that index appears at that time. Indices must rise and times must not go backwards, all inside `t0..t1`. |
| `types` | array | no | `[[start, end, label], ...]` overrides the highlighter for a character range (`end` exclusive). |
| `squiggles` | array | no | `{ "from": c0, "to": c1, "severity": "error" or "warning" or "info" or "ok", "t": seconds }`. `t` defaults to the line end plus 0.12 s. |
| `badge` | object | no | `{ "text": "...", "kind": "ok" or "warn" or "err" or "info", "t": seconds }`. A small chip at the line end. `t` defaults to the line end plus 0.15 s. |
| `popup` | object | no | `{ "at": char index, "items": [up to 6 strings], "select": 0, "t0": seconds, "t1": seconds }`. Autocomplete list under the cursor. `t0`/`t1` default to the line start and end. |
| `lyric` | string | no | Your own note about which phrase this line carries. It is never drawn. |

Token labels for `types`: `keyword`, `function`, `property`, `string`, `param`, `variable`, `number`, `constant`, `value`, `comment`, `operator`, `plain`, `bracket0`, `bracket1`, `bracket2`.

How typing is timed: characters are spread between `t0` and `t1` by weight (spaces 0.5, punctuation 0.75, everything else 1) with a small deterministic jitter (`typing_jitter`). Each anchor pins its character to its time and the spread restarts from there.

## terminal

| Field | Default | Meaning |
| --- | --- | --- |
| `t` | required | When the panel appears. Must not be after `duration`. |
| `title` | `TERMINAL` | Panel title. |
| `cps` | 26 | Typing speed for `cmd` entries (chars per second). |
| `out_cps` | 150 | Reveal speed for output entries. |
| `gap` | 0.22 | Pause between entries (seconds). |
| `entries` | required | `{ "text": "...", "kind": "cmd" or "ok" or "warn" or "err" or "dim", "t": seconds }`. `t` is optional. Without it an entry starts right after the previous one. |

## climax

If `climax.t` is missing the pullback starts at `terminal.t - 0.9`, or at the last line's `t1 + 0.5` when there is no terminal. The value is always kept at least 0.8 s before `duration` so the pullback has time to settle. Audio analysis suggests a time (`analysis.json` -> `climax.t`) but never applies it by itself.

## camera.cues

`{ "t0": seconds, "t1": seconds, "zoom": factor }`. While `t0 <= t <= t1` the zoom is multiplied by `factor` (below 1 pulls back a little, above 1 pushes in). The spring smooths the change, so a cue can be abrupt in the score and still look gentle.

## What the validator checks

Errors (exit code 1, render refuses to start):

  - no `lines`, or no `duration`
  - a line without `code`, `t0` or `t1`
  - `t1` not greater than `t0`, or `t1` past `duration`
  - a line that starts more than 0.05 s before the previous line ends
  - an anchor outside the code, out of order, or outside `t0..t1`
  - a terminal without `t` or `entries`, or one that starts after the video ends

Warnings:

  - typing faster than 30 characters per second
  - brackets that do not balance over the whole code
  - with `--analysis`: a line start or anchor more than `--far` seconds (default 0.35) from the nearest vocal onset
