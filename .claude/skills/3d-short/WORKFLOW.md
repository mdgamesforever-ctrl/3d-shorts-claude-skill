# Workflow - exact steps and commands

Run every command from the repo root. Use the venv python: `.venv/bin/python` (Windows `.venv\Scripts\python.exe`); below it is written `python`.

## 0. Machine check

```bash
python3 engine/setup/doctor.py      # first run: system python3 (no venv yet); afterwards .venv/bin/python
```

Gate: it prints `READY`. If not, ask the user, then `bash engine/setup/install.sh --yes`, then re-run doctor.
The installer takes about 6 minutes and prints little - run it in the background. Blender 4.2 or newer is needed (tested on 5.2; the installer fetches 5.2.5 on Linux - the bloom on flow lines needs 5.x). Set `BLENDER=/path/to/blender` if it is installed somewhere unusual.

## 1. Project folder

```bash
mkdir projects/<slug>            # slug = kebab-case topic, e.g. lithium-battery
```
Files: `brief.md`, `script.txt`, `shots.json`, optional `hero.py`.

`brief.md` (5 lines): topic - the one-sentence promise - your 4 stages in order (jet engine: Fan -> Squeeze -> Burn -> Blast; battery: Charge -> Ions travel -> Store -> Power out) - hero object - the reveal you will use.

## 2. Script

Follow SCRIPT.md. `script.txt` = one narration line per row, usually 9-10 rows and 100-140 words; a script the user supplies is
used exactly, however long (the length follows it). Blank lines and `# comments` ignored.
Gate (your own script): word count 100-140 (`grep -v "^#" projects/<slug>/script.txt | wc -w`) and the read-aloud test from SCRIPT.md. The validate stage checks that shots cover every line.

## 3. Hero

A hero is a Python module with `build()` returning `kit.hero_dict(parts, shell, modules, spin, anchors, flows)`.
Conventions that the camera and reveals rely on:

- Long axis = world **X**, intake/front at **+X**. Centre the object near the origin; units are metres, 1.0 to 8.0 long is fine.
- Meshes are in world space (apply transforms); `parts` maps a name to its objects. Names appear in `shots.json` labels (`"part": "fan"`).
- `shell` = outer casings (cut by `cutaway`, glassy in `xray`, hidden in `explode`). `modules` = axial groups listed from +X to -X, which `explode` slides apart.
- `spin` = `{part: revolutions per second}`; never spin a shell.
- `anchors` = extra label points (`{"fuel": (x, y, z)}`); `flows` = named paths (list of xyz points, +X to -X) that shots draw as glowing lines.
- Helpers in `engine/blender/props/kit.py`: `lathe` (revolved profile), `tube`, `disc`, `box`, `cylinder`, `sphere`, `blade_ring`, `spiral_layers`, `join`, `mat`.
- Material arguments are a `kit.PALETTE` key (string) or the object returned by `mat("name", "#hex", metallic, roughness)`; a custom name as a string raises KeyError.
- A hero may `import studio as S`. To give a thin or inner part (a battery jelly roll) a permanent cut, call `S.cutaway(objs, fill_caps=False)` at build time; `fill_caps=True` on thin sheets gives one big coral wedge.
- Shell casings must be **open tubes** with end plates as separate parts: `cutaway` caps a closed lathe as one huge flat coral wedge that hides everything.
- Fat is better than long for 9:16: a hero whose length is more than about 3x its height fills only a quarter of the frame height. Rotate/pack long things or pick a chunky object.
- A hero that is not round about X (a toilet, a kettle) can ask for a different cut: set `hero["cut"] = {"tilt_deg": 0, "span_deg": 180}` for a half-section that removes the whole y > 0 half (cut plane = the centre line, camera on +Y, `az` 60-90). See `projects/siphon-toilet/hero.py`.
- Put the hero in `projects/<slug>/hero.py` and reference it with `"hero": {"script": "hero.py"}`; copy `engine/blender/props/jet_engine.py` as the template.
- **Objects that really move and change shape**: set `h["animate"] = fn(s, t)` on the hero dict. shots.py calls it before every frame
  (s = shot progress 0..1, t = seconds into the Short). It may move/rotate objects (parent them to an empty), rewrite mesh vertices
  (`mesh.vertices.foreach_set("co", ...)` - keep the vertex count), change material values and update `h["anchors"]` so labels follow.
  It must be a pure function of (s, t). Pass per-shot state through `hero_args` (popcorn passes a story range `p0`/`p1`).
  `h["frame_points"]` (xyz list) replaces the geometry used for camera framing; a shot's camera `"track": "<part>"` follows a moving part.
  Example: `projects/popcorn/hero.py` (morphing starch body, splitting hull, jump and somersault, its own two-piece wedge cut).

Look at one still of the hero before writing shots:

```bash
python engine/make_short.py projects/<slug> --draft --only-shot s01
```
(the first shot renders in seconds; open `out/<slug>/draft/frames/s01/f_00000.png`).

### Hero from a GLB
If a free CC0/CC-BY model exists, use `"hero": {"glb": "model.glb", "length": 4.0, "groups": {"body": ["Mesh.001", "Mesh.002"]}, "shell": ["body"], "modules": 4}`
(`glb` path relative to the project; `groups` merges mesh names into named parts, `shell` lists casing parts, `modules` = how many axial groups `explode` makes).
`engine/blender/hero_import.py` orients the long axis to X, scales it to `length`, centres it, darkens flat black materials and prints every part name and size on the first run -
re-run once you know them. A GLB hero has no named flow paths and no spin, so use `reveal`, labels and camera moves only (or write a small `hero.py` that wraps the import and adds `flows`). Record the source URL and licence in `assets/LICENSES.md`. Skip NC (non-commercial) licences.

## 4. shots.json

```json
{
  "title": "How a jet engine works",
  "hero": {"module": "jet_engine"},
  "shots": [
    {"id": "s01", "lines": [0], "reveal": "none",
     "camera": {"az": 35, "el": 9, "orbit": 22, "push": 0.05},
     "labels": [{"text": "Turbofan engine", "anchor": "nacelle", "t": 1.6}]},
    {"id": "s02", "lines": [1], "reveal": "cutaway", "badge": {"n": 1, "text": "Fan"},
     "camera": {"az": 42, "el": 12, "orbit": 16, "push": 0.1},
     "flows": [{"path": "bypass", "color": "air", "copies": [-10, 20, 50], "swirl": 30}],
     "labels": [{"text": "Fan", "part": "fan", "t": 0.9}]}
  ]
}
```

| Field | Meaning |
|---|---|
| `title` | shown in the first 1.9 s |
| `hero` | `{"module": name}` (in `engine/blender/props/`), `{"script": "hero.py"}` (in the project) or `{"glb": ...}`; `"args": {...}` is passed to `build()`; `"deps": ["lib.py", ...]` lists other files the hero script imports or reads (paths relative to the project) so editing them re-renders the shots |
| `shots[].lines` | consecutive script line numbers (0-based) this shot narrates; all lines must be covered in order |
| `reveal` | `none`, `cutaway` (a wedge cut out, coral cut faces), `xray` (see-through shell), `explode` (modules slide apart; `explode_gap` 0.3-0.8) |
| `camera` | `az`/`el` degrees, `orbit` = degrees swept during the shot (10-22), `push` 0-0.15 dolly-in, `focus` = part/anchor to drift towards with `focus_amount` <= 0.6, `open_side` for cutaway (`+Y` default), `width` (frame fill, 0.86), `vcenter` (0.54; the hero's height is always kept above the caption band), `track` + `track_amount` (follow a moving part) |
| `hero_args` | per-shot arguments merged over `hero.args` and passed to `build()` |
| `sound` (top level) | `{"cut_whoosh": true, "reveal_fx": true, "label_ticks": true, "events": [{"shot": "s08", "t": 1.0, "kind": "pop", "gain": 0}], "music": "full" or "pad", "music_under_db": 17, "fade_out": 1.6, "sfx_peak_db": -9, "tail": 0.9}` - every key optional; kinds `whoosh`, `hit`, `tick`, `rise`, `pop`, `click`, `crunch` (muffled car crash), `crack` (igniter / small charge), and sustained kinds with `"dur"`: `flow`, `hiss`, `gurgle`, `whump` (bag inflating), `vent` (gas jet); `tail` = silence after the last line so the music fades out cleanly |
| `timer` (top level) | `{"from": t0, "to": t1, "keys": [[t, value], ...], "unit": "ms"}`: a running clock in the top-left between t0 and t1 (Short time), value interpolated between keys (slow-motion events) |
| `badge` | `{"n": 1, "text": "Fan"}` step badge top-left (not in the first shot) |
| `flows[]` | `path` (a name in the hero's `flows`), `color` (`air` mint, `heat` orange, `fuel` yellow, `electric` violet, or `#rrggbb`), `copies` = list of rotation angles about X (one line each), `swirl` degrees of twist, `radius`, `delay` s |
| `hero_args` | optional per-shot arguments merged over `hero.args` and passed to `build()`: one hero can change state between shots (a valve open or shut, a water level). Example: `projects/siphon-toilet` |
| `labels[]` | `text` (<= 18 chars), one of `part` / `anchor` / `at: [x,y,z]`, `t` seconds into the shot, optional `side` (left/right), `above` (false = below the point), `offset` |

Flow copies are rotations about X; a cutaway opens roughly 0-70 degrees from +Y, so only copies in that range are visible, and opaque parts hide flows entirely (use `xray` or keep flows outside solid parts).

### Shot length
Aim for 3-5 s per shot (one idea per line); shots under 2.2 s feel like glitches - merge them with a neighbour (`"lines": [3, 4]`). `make_short` warns about them.

Rules: 1 shot per 3-5 s; max 3 labels per shot (4 only in an explode finale, staggered by 0.6 s); one reveal change per shot; vary `az` between neighbours by at least 8 degrees.

## 5. Make it

```bash
python engine/make_short.py projects/<slug> --draft     # 540x960, ~2 min, writes out/<slug>/draft.mp4 + draft/contact.jpg
```
Open `out/<slug>/draft/contact.jpg`, run QA.md, fix, repeat (re-runs only redo what changed: voice, timing, render per shot, audio, assemble).

Gemini voice (`--voice gemini`): the whole script is recorded in ONE request (free keys allow ~10 a day), then split into the
script lines at its pauses and cached in `out/<slug>/voice/takes/` - re-runs, `--from voice` and timing changes never call the API
again; only a script or `voice_style.txt` edit does. Delivery notes go in `projects/<slug>/voice_style.txt`. Check
`out/<slug>/voice/split_report.json`: every `cut_pauses_s` should be longer than `longest_unused_pause_s`, and `rate_ratio`
should stay within about 0.8-1.2; per-line clips are in `out/<slug>/voice/lines/`.

Useful options: `--from render` (force a stage and later), `--only-shot s04` (render one shot), `--voice gemini|elevenlabs`,
`--stills` (one still per shot with overlay -> `out/<slug>/stills/sNN.jpg` + `contact.jpg`, ~20 s a still on a 4-core CPU),
`--clip s08-1.5:s08+3.5` (render and encode only that window, every frame, with its voice -> `out/<slug>/clip.mp4`),
`--res 720x1280 --samples 8` (custom final size/quality), `--estimate` (times a few frames at those settings and prints the full-render time), `--speaker N` (Piper voice number 0-903; `python engine/voice/tts.py projects/<slug>/script.txt out/<slug>/voice --audition` writes 12 samples).

```bash
python engine/make_short.py projects/<slug>              # final 1080x1920, every frame, ~40 min on an M4 - run in the background
```
Final output: `out/<slug>/short.mp4`, `out/<slug>/cover.jpg`, `out/<slug>/audio_report.json`. The last stage (`verify`) checks size, fps, length and loudness and prints PASS or the problem.

Stages: `validate -> voice -> timing -> render -> audio -> assemble -> verify`. A failed stage prints the reason; fix it and run the same command again (it resumes).

## 6. Hand over
Run QA.md. Give the user the path of `short.mp4`.
