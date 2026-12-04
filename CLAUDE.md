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
7. VOICE: Gemini, voice and model from env, whole script in ONE request, quick, curious, no long pauses.
8. CAPTIONS AND LABELS: captions centred at about 65% of the screen height. They snap in with no grey fades. Labels are big enough to read easily on a phone, use the same words as the voice, never overlap captions, and stay out of the right 15% of the screen.
9. ENDING: end on the last word with no silent tail. The final shot is the best-looking shot, and the last frame matches the first shot so the video loops.
10. QUALITY OVER LENGTH: no filler, but the story sets the length (up to 2:59). Never skip a step to save time.
11. Render at 1080x1920.

### How the engine supports these rules

- Flash-forward: a first shot with `"flash": true, "seconds": 1.0` (lines may be empty); the hero shows a later moment through its `hero_args`.
- Several camera angles per line: shots with `"frac": [f0, f1]` split one line into consecutive parts.
- Seamless loop: give the last shot and the flash-forward the same view and the same camera `"fit_az"`, with the last shot ending (az + orbit/2, push 0) at the flash-forward's start pose.
- Sound in `shots.json` `"sound"`: `cut_whoosh`, `reveal_fx` and `label_ticks` set to false; real sounds as events (`flow`, `hiss`, `gurgle`, `click`, ...) with `"at"` and `"dur"`; `"lead": 0`, a short `"tail"` and `"end_fade"` so the video ends on the last word.
- Voice: `--voice gemini` (`GEMINI_API_KEY`, and `GEMINI_VOICE` / `GEMINI_TTS_MODEL` from the environment); the whole script goes in one request and the take is cached.
- Captions: `"caption_y": 0.65`, `"caption_snap": true`, `"title_card": false`; labels: `"label_px"` (58 by default) and `"label_right": 0.85`.
- Real materials: `"render": {"engine": "cycles", "denoise": true}` (Cycles with OpenImageDenoise) when liquids, glass or metal must look real.
- Never commit videos, audio, `.blend` files or keys; renders stay in `out/` (git-ignored).
