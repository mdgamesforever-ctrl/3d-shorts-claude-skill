# CLAUDE.md

This repo makes vertical 3D explainer Shorts with Blender (see `.claude/skills/3d-short/`). Every Short made here follows
the channel rules below, whatever the topic.

## Unsealed Lab rules

1. HOOK: voice and motion start on frame 0, with no silent lead-in. Open with a 1-second flash-forward of the most dramatic moment, then cut to the start for line 1. The main object must be recognizable immediately, without a label.
2. OBJECTS ONLY: no people, hands or faces. Things move on their own.
3. SHOW, DON'T SAY: every line causes a visible change in the object. Every part that's mentioned must really move. Never hold the same shot for more than about 3 seconds. Change the camera angle on every line. Each stage must look clearly different from the one before.
4. REAL MATERIALS: textures and materials must look like the real thing (metal, rubber, liquid, glass and so on). No plastic or toy look. Cutaways look like the real object sliced open.
5. REAL PHYSICS: every material behaves the way it really does. Things crack where they would crack, tear where they would tear and bend only if they really bend. Metal stays rigid, springs compress and rebound, liquids flow, splash and refract light, and air moves visibly when it matters. Sizes and amounts change at their true scale.
6. SOUND: curious music with a light beat, turned down whenever the voice speaks. Add subtle real-world sounds timed exactly to the action. If a sound can't be made to sound real, leave it out and list which sounds you made and how. No whoosh, hit, rise or tick effects. Loudness -14 LUFS, true peak -1 dB. After encoding, measure the final mp4: no clipping, no clicks, crackles or stray sounds, nothing after the last word.
7. VOICE: Gemini, voice Charon, model from env, whole script in ONE request, no long pauses. Unsealed Lab voice = Charon for ALL videos, Shorts and long. Shorts style: curious and lively but clear. Long/disaster style: calm and serious.
8. CAPTIONS AND LABELS: captions centred at about 65% of the screen height. They snap in with no grey fades. Labels are big enough to read easily on a phone, use the same words as the voice, never overlap captions, and stay out of the right 15% of the screen.
9. ENDING: end on the last word with no silent tail. The final shot is the best-looking shot, and the last frame matches the first shot so the video loops.
10. QUALITY OVER LENGTH: no filler, but the story sets the length (up to 2:59). Never skip a step to save time.
11. Render at 1080x1920.
12. No floating parts — every object rests on or is attached to its support. Run the gap check before rendering. Objects that move are checked every 10 frames, not only on the first and last frame.
13. No clipping — objects never pass through each other. Run the intersection check together with the gap check before rendering. Objects that move are checked every 10 frames, not only on the first and last frame.

### How the engine supports these rules

- Flash-forward: a first shot with `"flash": true, "seconds": 1.0` (lines may be empty); the hero shows a later moment through its `hero_args`.
- Several camera angles per line: shots with `"frac": [f0, f1]` split one line into consecutive parts.
- Seamless loop: give the last shot and the flash-forward the same view and the same camera `"fit_az"`, with the last shot ending (az + orbit/2, push 0) at the flash-forward's start pose.
- Sound in `shots.json` `"sound"`: `cut_whoosh`, `reveal_fx` and `label_ticks` set to false; real sounds as events (`flow`, `hiss`, `gurgle`, `click`, ...) with `"at"` and `"dur"`; `"lead": 0`, a short `"tail"` and `"end_fade"` so the video ends on the last word.
- Voice: `--voice gemini` (`GEMINI_API_KEY`, and `GEMINI_TTS_MODEL` from the environment; the voice is always Charon, set in `shots.json` `"voice": {"name": "Charon"}` and the engine default; delivery style in `projects/<slug>/voice_style.txt`); the whole script goes in one request and the take is cached.
- Captions: `"caption_y": 0.65`, `"caption_snap": true`, `"title_card": false`; labels: `"label_px"` (58 by default) and `"label_right": 0.85`.
- Real materials: `"render": {"engine": "cycles", "denoise": true}` (Cycles with OpenImageDenoise) when liquids, glass or metal must look real.
- Never commit videos, audio, `.blend` files or keys; renders stay in `out/` (git-ignored).
- Gap check: `make_short.py` runs `engine/blender/gapcheck.py` before every render and refuses to start if anything floats (`--gapcheck` runs only the check). It checks every object on the first and last frame of each shot, and in between, every 10th frame, it re-checks only the objects that move in that shot. Parts that move together as one rigid body (a ship riding the swell) are not re-checked against each other. Results are cached per shot, so an unchanged shot is not checked again. It flags any part more than 1 cm from everything else, and any group of parts not connected to a ground (floor, deck, sea, seafloor). For each one it reports the gap from its lowest point to the surface below. Parts that really are free (a submerged sub, drifting particles, diagram arrows) must be listed in the hero's `"free"` with a reason, and ground surfaces in `"ground"`.
- Intersection check: the same script, on the same scenes, samples every pair of separate objects whose bounds overlap and measures how deep one sits inside the other. More than 2 cm is clipping (walls through a hull, a deckhouse sunk into a deck), and the render does not start. Shallow contact, such as a window set 1 cm into its wall or a foot on the floor, is attachment. Welded assemblies (a crane's post and jib) are joined into one object. Parts that are meant to be inside something (a hull in the sea surface, wreckage in sediment) must be listed in the hero's `"embed_ok"` with a reason. A part that deforms on purpose (carbon layers separating, a hull collapsing) is listed in `"self_group"` with a reason: it is checked against other objects only, never against itself.

## LONG VIDEO RULES

These apply to long videos (landscape explainers of several minutes). Every Unsealed Lab rule above still applies except where this section replaces it.

1. FORMAT: landscape 1920x1080, 30 fps (`"format": "landscape"` in `shots.json`). The story sets the length; no filler.
2. CHAPTERS: the script is split into chapters with `# [CHn TITLE]` markers. Each chapter opens with a title card that snaps in. The video ships with YouTube chapter timestamps (`out/<slug>/chapters.txt`, first chapter at 0:00).
3. RESPECT FOR REAL DISASTERS: no people, faces or bodies, no gore, no sensationalism, no slow motion of the moment of failure; the failure is shown clean and fast. Facts are checked against the official reports, and sources are listed in `brief.md`. If the script disagrees with a source, stop and ask before changing a word.
4. CAMERA: documentary moves; no shot is held longer than about 5 seconds, and the angle changes on every line.
5. VOICE: the same Gemini voice as the Shorts (Charon), in the calm, serious long/disaster style, split into about 5 requests by chapter group (`# voice-group` markers in `script.txt`; the free tier allows 10 requests a day). Takes are cached.
6. CAPTIONS AND LABELS: captions in the lower third, snapping in; labels never overlap captions.
7. SOUND: a different music mood per chapter, ducked under the voice; quiet real ambience; -14 LUFS, true peak -1 dB, clipping check on the final mp4.
8. THUMBNAIL: 1280x720, the hero object at its most telling moment, with at most 4 big words.

### Long videos

Settings that every long video uses (first made for `projects/apollo13`); they add to the LONG VIDEO RULES above.

- Long videos: 7–10 minutes, set by the script, landscape 1920x1080, objects-only disaster documentaries shown from the inside, Charon calm serious voice.

- Landscape 1920x1080 at 30 fps: `"format": "landscape"` in `shots.json`. The script sets the length; never pad it.
- Chapters: each `[CHAPTER]` / `# [CHn TITLE]` line in the script is a marker and is never spoken. Each chapter gets a short on-screen title that snaps in over the action (no black title cards), and the same titles with their start times go into the description's chapter list (`out/<slug>/chapters.txt`, first chapter at 0:00).
- Voice: Gemini, voice Charon, in a calm, serious documentary style (`voice_style.txt`, `"voice": {"name": "Charon", "kind": "long documentary video"}`). Use as few requests as possible: about one per 4 minutes of script (whole chapter groups via `# voice-group`), never one per line, and at least 25 s between requests. Takes are cached; never re-request a take that is already cached.
- Vacuum physics: in space there is no air. Fire cannot billow outside a spacecraft and there is no boom; escaping gas expands fast into a thin, glittering cloud that freezes into ice crystals, and debris keeps flying in straight lines while spinning steadily. Only structure-borne sound (a muffled bang through the hull, as the crew would hear it) may be used, never an explosion outside. Fire and glowing air are shown only where there is gas: inside a tank, or in the atmosphere during re-entry.
- Render-time check: before the final render, render 3 typical shots at the final settings and estimate the total time. If it is over 72 hours, stop and offer options (faster engine, fewer samples plus the denoiser, static background plates, and so on) with the stills of every shot. Otherwise render shot by shot with resume (finished shots are skipped on restart, with a progress log).
- Facts: fix small wrong details yourself and log them in brief.md; stop only if a line's main claim is wrong.
- Long scripts: about 1,200+ words for 7:00+ with Charon; keep reserve lines for when the voice comes out short.
- Renders: background jobs stop at 2 h. Use send_later to wake the session and restart from the last finished frame, without asking.
