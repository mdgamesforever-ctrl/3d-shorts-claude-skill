#!/usr/bin/env python3
"""One command: project folder -> finished 9:16 Short.

  python engine/make_short.py projects/<slug> [--draft] [--from <stage>] [--voice piper|gemini|elevenlabs] [--speaker N]
                              [--only-shot s03] [--res 720x1280] [--samples 8] [--step 1]
                              [--stills] [--clip s08-2:s08+3] [--estimate]

  --stills    one still per shot (frame at 70% of the shot, with overlay) -> out/<slug>/stills/sNN.jpg + contact.jpg
  --clip A:B  render and encode only that window (seconds, or shot-relative like s08-2) -> out/<slug>/clip.mp4
  --estimate  time a few frames at the chosen --res/--samples and print the full-render estimate (renders nothing else)

Stages (each is skipped when its output is newer than its inputs; --from <stage> forces a stage and everything after it):
  validate -> voice -> timing -> render -> audio -> assemble -> verify
Outputs go to out/<slug>/  (voice/, <mode>/frames, <mode>/contact.jpg, draft.mp4 or short.mp4, cover.jpg), mode = draft | final.
Draft = 540x960, 8 samples, every 3rd frame rendered (~10x faster).  Final = 1080x1920, 32 samples, every frame.
Quick = 360x640, 4 samples, every 3rd frame, no contact sheet / verify (fast test renders).
--no-sfx drops whoosh/hit/rise/tick (music bed + voice only); --max-seconds N tightens the voice to fit N seconds.
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import ROOT, find_blender, blender_version, venv_python, MIN_BLENDER

STAGES = ["validate", "voice", "timing", "render", "audio", "assemble", "verify"]
REVEALS = ("none", "cutaway", "xray", "explode")
FLOW_COLORS = ("air", "heat", "fuel", "electric")
LEN_MIN, LEN_MAX = 15, 179         # seconds (up to 2:59); the script decides the length, this only flags extremes


def die(msg, hint=None):
    print(f"\nERROR: {msg}", file=sys.stderr)
    if hint:
        print(f"  -> {hint}  (see .claude/skills/3d-short/TROUBLESHOOTING.md)", file=sys.stderr)
    sys.exit(1)


def newer(out, *ins):
    return os.path.exists(out) and all(os.path.getmtime(out) >= os.path.getmtime(i) for i in ins if os.path.exists(i))


# ------------------------------------------------------------------ stages
def validate(project):
    cfg_path = os.path.join(project, "shots.json")
    script = os.path.join(project, "script.txt")
    if not os.path.exists(cfg_path):
        die(f"{cfg_path} not found")
    if not os.path.exists(script):
        die(f"{script} not found")
    try:
        cfg = json.load(open(cfg_path))
    except json.JSONDecodeError as e:
        die(f"shots.json is not valid JSON: {e}")
    err = []
    if not cfg.get("title"):
        err.append('"title" is missing')
    h = cfg.get("hero", {})
    if not any(k in h for k in ("module", "script", "glb")):
        err.append('"hero" needs one of "module" (props/<name>.py), "script" (a hero.py in the project) or "glb"')
    shots = cfg.get("shots", [])
    if not shots:
        err.append('"shots" is empty')
    nlines = len([l for l in open(script, encoding="utf-8").read().splitlines() if l.strip() and not l.strip().startswith("#")])
    ids, expect, frac_end = set(), 0, None
    for i, s in enumerate(shots):
        sid = s.get("id", "?")
        if sid in ids:
            err.append(f"duplicate shot id {sid}")
        ids.add(sid)
        if s.get("reveal", "none") not in REVEALS:
            err.append(f"{sid}: reveal must be one of {REVEALS}")
        if s.get("flash"):                                  # flash-forward: fixed length, plays over the start of line 0
            if any(not x.get("flash") for x in shots[:i]) or not float(s.get("seconds", 0)) > 0:
                err.append(f'{sid}: "flash" shots must come first (one or more in a row) and give "seconds"')
            continue
        ls = s.get("lines")
        fr = s.get("frac")                                  # [f0, f1]: this shot covers that part of ONE line
        if fr is not None:
            ok = ls and len(ls) == 1 and 0 <= fr[0] < fr[1] <= 1
            if ok and frac_end is not None and frac_end[0] == ls[0]:
                ok = abs(fr[0] - frac_end[1]) < 1e-6
            elif ok:
                ok = ls[0] == expect and fr[0] == 0
            if not ok:
                err.append(f"{sid}: frac {fr} must split one line into consecutive parts starting at 0 (line {ls})")
            frac_end = (ls[0], fr[1]) if fr[1] < 1 else None
            expect = ls[0] + 1 if ok else expect
            continue
        if frac_end is not None:
            err.append(f"{sid}: line {frac_end[0]} is split with frac but its last part does not end at 1")
            frac_end = None
        if not ls or ls != list(range(ls[0], ls[0] + len(ls))) or ls[0] != expect:
            err.append(f"{sid}: lines must be consecutive and continue from line {expect} (got {ls})")
        else:
            expect = ls[-1] + 1
        for fl in s.get("flows", []):
            if "path" not in fl:
                err.append(f"{sid}: a flow needs a path")
            c = fl.get("color", "air")
            if c not in FLOW_COLORS and not str(c).startswith("#"):
                err.append(f"{sid}: flow colour {c!r} must be one of {FLOW_COLORS} or #rrggbb")
        for lb in s.get("labels", []):
            if not lb.get("text") or not any(k in lb for k in ("part", "anchor", "at")):
                err.append(f'{sid}: every label needs "text" and one of "part" / "anchor" / "at"')
    if expect != nlines:
        err.append(f"shots cover {expect} script lines but script.txt has {nlines}")
    if err:
        die("shots.json problems:\n  - " + "\n  - ".join(err))
    print(f"validate: ok ({len(shots)} shots, {nlines} lines)")
    return cfg


def sound_cfg(cfg):
    """shots.json "sound" (all optional): {"cut_whoosh": true, "reveal_fx": true, "label_ticks": true,
    "events": [{"shot": "s08", "t": 0.1, "kind": "pop", "gain": 0}], "music": "full"|"pad", "music_under_db": 17,
    "fade_out": 1.6, "sfx_peak_db": -9, "tail": 0.9, "lead": 0.45, "end_fade": 0.4}
    events may use "at" (seconds into the Short) instead of "shot" + "t", and "dur" for sustained sounds (flow, hiss, gurgle)."""
    d = {"cut_whoosh": True, "reveal_fx": True, "label_ticks": True, "events": [], "music": "full", "music_under_db": 17.0,
         "fade_out": 1.6, "sfx_peak_db": -9.0, "tail": 0.9, "lead": 0.45}
    d.update(cfg.get("sound", {}))
    return d


def do_voice(project, out, a, cfg):
    vdir = os.path.join(out, "voice")
    script = os.path.join(project, "script.txt")
    marker = os.path.join(vdir, "engine.txt")
    tail, lead = float(sound_cfg(cfg)["tail"]), float(sound_cfg(cfg)["lead"])
    vc = cfg.get("voice", {})                         # long videos: {"kind": "...", "chapter_gap": 0.5, "group_gap": 0.3}
    sig = f"{a.voice}|{a.speaker}|{tail}|{lead}|{a.max_seconds}|{json.dumps(vc, sort_keys=True)}"
    same = os.path.exists(marker) and open(marker).read() == sig
    if same and newer(os.path.join(vdir, "lines.json"), script, os.path.join(project, "voice_style.txt"),
                      os.path.join(project, "say.json")):
        print("voice: up to date")
        return
    cmd = [venv_python(), os.path.join(HERE, "voice", "tts.py"), script, vdir, "--engine", a.voice, "--speaker", str(a.speaker),
           "--tail", str(tail), "--lead", str(lead)]
    if a.max_seconds:
        cmd += ["--max-seconds", str(a.max_seconds)]
    if vc.get("kind"):
        cmd += ["--kind", vc["kind"]]
    if vc.get("name"):
        cmd += ["--gemini-voice", vc["name"]]
    for k in ("chapter_gap", "group_gap", "gap_max"):
        if k in vc:
            cmd += ["--" + k.replace("_", "-"), str(vc[k])]
    if subprocess.run(cmd).returncode != 0:
        die("voice synthesis failed", "voice / Piper section")
    open(marker, "w").write(sig)


def do_timing(cfg, out, a):
    lj = json.load(open(os.path.join(out, "voice", "lines.json")))
    lines, total = lj["lines"], lj["duration"]
    timing, t = [], 0.0
    for i, s in enumerate(cfg["shots"]):
        last = i == len(cfg["shots"]) - 1
        fr = s.get("frac")
        if s.get("flash"):                                 # flash shots play back to back from 0 over the start of line 0
            end = round(t + float(s["seconds"]), 3)
        elif last:
            end = total
        elif fr and fr[1] < 1:
            ln = lines[s["lines"][0]]
            end = round(ln["start"] + fr[1] * (ln["end"] - ln["start"]), 3)
        else:
            end = round((lines[s["lines"][-1]]["end"] + lines[s["lines"][-1] + 1]["start"]) / 2, 3)
        timing.append({"id": s["id"], "start": round(t, 3), "end": end, "seconds": round(end - t, 3)})
        t = end
    chapters = [dict(c, start=round(0.0 if c["line"] == 0 else lines[c["line"]]["start"] - 0.25, 3)) for c in lj.get("chapters", [])]
    json.dump({"total": total, "shots": timing, "lines": lines, "chapters": chapters}, open(os.path.join(out, "timing.json"), "w"), indent=1)
    if chapters:                                       # YouTube chapter list: the first must be 0:00
        with open(os.path.join(out, "chapters.txt"), "w") as f:
            for c in chapters:
                sec = int(c["start"]) if c["line"] else 0
                f.write(f"{sec // 60}:{sec % 60:02d} {c['title'].title()}\n")
    short = [s["id"] for s in timing if s["seconds"] < 2.2]
    print(f"timing: {total:.1f}s total, shots {min(s['seconds'] for s in timing):.1f}-{max(s['seconds'] for s in timing):.1f}s")
    if short:
        print(f"  warning: shots under 2.2 s ({short}) - merge them with a neighbour (WORKFLOW.md, Shot length)")
    lmax = float(cfg.get("max_length", LEN_MAX))
    if not (LEN_MIN <= total <= lmax) and not a.max_seconds:
        print(f"  warning: total length {total:.0f}s - the length follows the script, but over {lmax:.0f} s or under {LEN_MIN} s is unusual")
    return timing


def render_mode(a):
    """-> (mode dir name, (W, H), samples, step).  "format": "landscape" in shots.json swaps every default size (1920x1080 final)."""
    land = getattr(a, "cfg", {}).get("format") == "landscape"
    if land:
        if a.stills:
            return "stills", tuple(map(int, (a.res or "960x540").split("x"))), a.samples or 16, 1
        if a.clip:
            return "clip", tuple(map(int, (a.res or "960x540").split("x"))), a.samples or 8, a.step or 1
        if a.res:
            W, H = map(int, a.res.split("x"))
            return f"final_{W}x{H}" + ("_dn" if a.denoise else ""), (W, H), a.samples or 32, a.step or 1
        if a.quick:
            return "quick", (640, 360), a.samples or 4, a.step or 3
        if a.draft:
            return "draft", (960, 540), a.samples or 8, a.step or 3
        return "final", (1920, 1080), a.samples or 32, a.step or 1
    if a.stills:
        return "stills", (540, 960), a.samples or 16, 1
    if a.clip:
        return "clip", tuple(map(int, (a.res or "540x960").split("x"))), a.samples or 8, a.step or 1
    if a.res:
        W, H = map(int, a.res.split("x"))
        return f"final_{W}x{H}" + ("_dn" if a.denoise else ""), (W, H), a.samples or 32, a.step or 1
    if a.quick:
        return "quick", (360, 640), a.samples or 4, a.step or 3
    if a.draft:
        return "draft", (540, 960), a.samples or 8, a.step or 3
    return "final", (1080, 1920), a.samples or 32, a.step or 1


def parse_clip(spec, timing):
    def one(x):
        x = x.strip()
        for tm in timing:
            if x.startswith(tm["id"]):
                rest = x[len(tm["id"]):]
                return tm["start"] + (float(rest) if rest else 0.0)
        return float(x)
    a_, b_ = spec.split(":")
    return max(0.0, one(a_)), min(timing[-1]["end"], one(b_))


def shot_ranges(a, timing):
    """{shot id: (k0, k1)} local frame ranges to render; None = the whole shot."""
    fps = 30
    if a.stills:                       # 70% into the shot, but inside its spoken line and clear of a caption pop-in
        from overlay.draw import caption_chunks
        tj = json.load(open(a.timing_path))
        chunks = caption_chunks(tj["lines"])
        shots = {s["id"]: s for s in a.cfg["shots"]}
        r = {}
        for tm in timing:
            n = max(2, int(round(tm["seconds"] * fps)))
            ls_ = shots[tm["id"]].get("lines") or [0]
            line_end = max(tm["end"], tm["start"] + 0.5) if shots[tm["id"]].get("flash") or shots[tm["id"]].get("frac") else tj["lines"][ls_[-1]]["end"]
            t = min(tm["start"] + 0.7 * tm["seconds"], line_end - 0.3)
            c = next((c for c in chunks if c[0] <= t < c[1]), None)
            if c and t - c[0] < 0.15:
                t = c[0] + 0.15
            if "still_at" in shots[tm["id"]]:                # chosen moment of the shot (fraction)
                t = tm["start"] + float(shots[tm["id"]]["still_at"]) * tm["seconds"]
            k = max(0, min(n - 1, int((t - tm["start"]) * fps)))
            r[tm["id"]] = (k, k + 1)
        return r
    if a.clip:
        c0, c1 = parse_clip(a.clip, timing)
        r = {}
        for tm in timing:
            if tm["end"] <= c0 or tm["start"] >= c1:
                continue
            n = max(2, int(round(tm["seconds"] * fps)))
            r[tm["id"]] = (max(0, int((c0 - tm["start"]) * fps) - 1), min(n, int((c1 - tm["start"]) * fps) + 2))
        return r
    return {tm["id"]: None for tm in timing}


def progress(out, mode, msg):
    """Append a time-stamped line to out/<slug>/<mode>/progress.log (the render's resumable progress record)."""
    os.makedirs(os.path.join(out, mode), exist_ok=True)
    with open(os.path.join(out, mode, "progress.log"), "a") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")


def drop_broken_frames(d):
    """Delete frames an interrupted render left truncated; return how many good frames remain."""
    from PIL import Image
    good = 0
    for f in sorted(os.listdir(d)):
        if not f.endswith(".png"):
            continue
        p = os.path.join(d, f)
        try:
            with Image.open(p) as im:
                im.load()
            good += 1
        except Exception:
            os.remove(p)
    return good


def do_gapcheck(project, cfg, out, a):
    """No floating parts, no clipping: build every shot's scene (start and end of the shot) and refuse to render when
    any object is not resting on / attached to its support, or passes through another object (engine/blender/gapcheck.py:
    gap check + intersection check).  Cached on the hero code + shots.json."""
    blender = find_blender()
    if not blender:
        die("Blender not found", "run python engine/setup/doctor.py")
    files = [os.path.join(project, "shots.json"), os.path.join(HERE, "blender", "gapcheck.py"), os.path.join(HERE, "blender", "studio.py")]
    if "script" in cfg["hero"]:
        files.append(os.path.join(project, cfg["hero"]["script"]))
        files += sorted(os.path.join(project, f) for f in os.listdir(project)
                        if f.endswith(".py") and f != cfg["hero"]["script"] and not f.startswith("make_"))
    if "module" in cfg["hero"]:
        files.append(os.path.join(HERE, "blender", "props", cfg["hero"]["module"] + ".py"))
    sig = "".join(hashlib.sha1(open(f, "rb").read()).hexdigest() for f in files if os.path.exists(f))
    sig += hashlib.sha1(open(a.timing_path, "rb").read()).hexdigest()
    rep = os.path.join(out, "gapcheck.json")
    sp = rep + ".sig"
    want = [x for x in (a.shots or a.only_shot or "").split(",") if x]
    if not want and os.path.exists(sp) and open(sp).read() == sig:
        print("gapcheck: up to date (no floating parts)")
        return
    cmd = [blender, "-b", "--factory-startup", "--python-exit-code", "3", "-P", os.path.join(HERE, "blender", "gapcheck.py"), "--",
           "--project", project, "--timing", a.timing_path, "--out", rep, "--cache", os.path.join(out, "gapcheck_cache.json")] \
        + (["--shots", ",".join(want)] if want else [])
    if os.path.exists(rep):
        os.remove(rep)                                 # a report left from an earlier run must not hide a crash in this one
    r = subprocess.run(cmd, capture_output=True, text=True)
    for ln in r.stdout.splitlines():
        if ln.startswith(("gapcheck", "clipcheck", "    frame")):
            print(ln)
    if r.returncode == 3 or (r.returncode == 0 and not os.path.exists(rep)):     # the check itself crashed (a scene error)
        print("\n".join(l for l in (r.stdout + r.stderr).splitlines()[-30:] if "EGL" not in l))
        die("the gap check crashed while building or animating a shot (traceback above) - nothing was checked past it",
            "fix the scene error, then run --gapcheck again")
    if r.returncode != 0:
        die("floating or clipping parts found (see above and out/<slug>/gapcheck.json) - every object must rest on or be "
            "attached to its support, and no object may pass through another",
            "CLAUDE.md: no floating parts, no clipping; run with --no-gapcheck only to look at a broken scene")
    if not want:
        open(sp, "w").write(sig)


def do_render(project, cfg, timing, out, a):
    blender = find_blender()
    if not blender:
        die("Blender not found", "run python engine/setup/doctor.py")
    v = blender_version(blender)
    if v and v < MIN_BLENDER:
        die(f"Blender {v[0]}.{v[1]} is too old (need {MIN_BLENDER[0]}.{MIN_BLENDER[1]}+)", "Blender section")
    mode, res, samples, step = render_mode(a)
    ranges = shot_ranges(a, timing)
    froot = os.path.join(out, mode, "frames")
    hero_sig = json.dumps(cfg["hero"], sort_keys=True)
    hero_files = []
    if "module" in cfg["hero"]:
        hero_files.append(os.path.join(HERE, "blender", "props", cfg["hero"]["module"] + ".py"))
    if "script" in cfg["hero"]:
        hero_files.append(os.path.join(project, cfg["hero"]["script"]))
        # a hero split over several modules (lib.py, set_*.py): every .py in the project is part of the hero code
        hero_files += sorted(os.path.join(project, f) for f in os.listdir(project)
                             if f.endswith(".py") and f != cfg["hero"]["script"] and not f.startswith("make_"))
    code_sig = "".join(hashlib.sha1(open(p, "rb").read()).hexdigest() for p in sorted(
        [os.path.join(HERE, "blender", n) for n in ("studio.py", "shots.py", "hero_import.py")] + [os.path.join(HERE, "blender", "props", "kit.py")] + hero_files) if os.path.exists(p))
    shots = {s["id"]: s for s in cfg["shots"]}
    # shots.json "keep_frames": true (long videos, hours per shot): a shot whose own spec is unchanged keeps its finished
    # frames when only the engine / hero code changed.  After a code change that does alter a finished shot, delete
    # out/<slug>/<mode>/frames/<id> to render it again.
    keep_frames = bool(cfg.get("keep_frames"))
    for tm in timing:
        if a.only_shot and tm["id"] != a.only_shot:
            continue
        if a.shots and tm["id"] not in a.shots.split(","):
            continue
        sid = tm["id"]
        if sid not in ranges:
            continue
        rng = ranges[sid]
        d = os.path.join(froot, sid)
        spec = json.dumps(shots[sid], sort_keys=True) + hero_sig + f"{tm['seconds']:.2f}|{tm['start']:.3f}|{mode}|{res}|{samples}|{step}|{rng}"
        base = hashlib.sha1(spec.encode()).hexdigest()                 # the shot itself, without the engine / hero code
        sig = hashlib.sha1((spec + f"|{code_sig}").encode()).hexdigest()
        sp, bp = os.path.join(d, "spec.sig"), os.path.join(d, "spec.base.sig")
        same = os.path.exists(sp) and open(sp).read() == sig
        done = os.path.exists(os.path.join(d, "meta.json"))
        if done and not same and keep_frames and os.path.exists(bp) and open(bp).read() == base:
            print(f"render {sid}: up to date (code changed, finished frames kept: \"keep_frames\")")
            open(sp, "w").write(sig)
            continue
        if done and same:
            print(f"render {sid}: up to date")
            continue
        if os.path.isdir(d) and not same:
            shutil.rmtree(d)                                           # spec changed -> stale frames
        os.makedirs(d, exist_ok=True)
        resumed = drop_broken_frames(d) if same else 0               # interrupted earlier: keep the good frames, resume
        open(sp, "w").write(sig)
        open(bp, "w").write(base)
        cmd = [blender, "-b", "--factory-startup", "-P", os.path.join(HERE, "blender", "shots.py"), "--",
               "--project", project, "--shot", sid, "--outdir", d, "--seconds", f"{tm['seconds']:.3f}", "--t0", f"{tm['start']:.3f}",
               "--res", f"{res[0]}x{res[1]}", "--samples", str(samples), "--step", str(step)]
        if rng:
            cmd += ["--range", f"{rng[0]}:{rng[1]}"]
        os.makedirs(os.path.join(out, mode, "logs"), exist_ok=True)
        if a.denoise:
            cmd.append("--denoise")
        log = os.path.join(out, mode, "logs", f"{sid}.log")
        t0 = time.time()
        progress(out, mode, f"{sid} start ({tm['seconds']:.2f} s of video" + (f", resuming after {resumed} good frames" if resumed else "") + ")")
        with open(log, "a" if resumed else "w") as lf:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            for ln in p.stdout:
                lf.write(ln)
                if ln.startswith(f"[{sid}]") and "frame" in ln and "done" not in ln and int(ln.split("frame ")[1].split("/")[0]) % 30 == 0:
                    print("  " + ln.strip(), flush=True)
            rc = p.wait()
        tail = open(log).read().splitlines()[-18:]
        if rc != 0 or not os.path.exists(os.path.join(d, "meta.json")):
            print("\n".join(tail))
            progress(out, mode, f"{sid} FAILED (exit {rc}) after {time.time() - t0:.0f} s - see {log}")
            die(f"Blender failed on shot {sid} (full log: {log})", "Blender render errors")
        nfr = len([f for f in os.listdir(d) if f.endswith(".png")])
        progress(out, mode, f"{sid} done: {nfr} frames in {time.time() - t0:.0f} s")
        print(f"render {sid}: {tm['seconds']:.1f}s of video in {time.time() - t0:.0f}s")


def build_events(cfg, timing, no_sfx=False):
    snd = sound_cfg(cfg)
    if no_sfx:
        return []
    ev = []
    if no_sfx:
        return ev
    for i, (s, tm) in enumerate(zip(cfg["shots"], timing)):
        t0 = tm["start"]
        if i > 0 and snd["cut_whoosh"]:
            ev.append([max(0.0, t0 - 0.12), "whoosh", -3])
        if s.get("reveal", "none") != "none" and snd["reveal_fx"]:
            ev += [[t0 + 0.15, "rise", -6], [t0 + 1.0, "hit", -1]]
        for k, lb in enumerate(s.get("labels", []) if snd["label_ticks"] else []):
            ev.append([t0 + float(lb.get("t", 0.7 + 0.45 * k)), "tick", -8])
    starts = {tm["id"]: tm["start"] for tm in timing}
    for e in snd["events"]:                                  # explicit events, timed relative to a shot
        t_ev = float(e["at"]) if "at" in e else starts.get(e.get("shot"), 0.0) + float(e.get("t", 0.0))
        ev.append([t_ev, e.get("kind", "pop"), float(e.get("gain", 0))] + ([float(e["dur"])] if "dur" in e else []))
    return sorted(ev)


def do_audio(cfg, timing, out, a):
    import audio.mix as MIX
    voice = os.path.join(out, "voice", "voice.wav")
    mixp = os.path.join(out, "mix.wav")
    ev = build_events(cfg, timing, a.no_sfx)
    snd = sound_cfg(cfg)
    opts = dict(music_style=snd["music"], music_under_db=snd["music_under_db"], fade_out=a.fade_out or snd["fade_out"], sfx_peak_db=snd["sfx_peak_db"],
                end_fade=snd.get("end_fade", 0.4), sfx_under_db=snd.get("sfx_under_db"))
    if snd["music"] == "doc":                              # chapter moods: "moods": {"CH0": "hook", ...}, extra [t, mood] in "mood_at"
        tj = json.load(open(os.path.join(out, "timing.json")))
        moods = snd.get("moods", {})
        opts["sections"] = sorted([[c["start"] if c["line"] else 0.0, moods.get(c["tag"], "design")] for c in tj.get("chapters", [])]
                                  + [list(x) for x in snd.get("mood_at", [])])
    sig = hashlib.sha1((json.dumps(ev) + json.dumps(opts, sort_keys=True) + str(os.path.getmtime(voice))).encode()).hexdigest()
    sp = mixp + ".sig"
    if os.path.exists(mixp) and os.path.exists(sp) and open(sp).read() == sig:
        print("audio: up to date")
        return mixp
    res = MIX.build(voice, [tuple(e) for e in ev], mixp, **opts)
    open(sp, "w").write(sig)
    json.dump(res, open(os.path.join(out, "audio_report.json"), "w"))
    return mixp


def do_assemble(project, cfg, timing, out, a):
    import assemble as AS
    from overlay.draw import Overlay
    mode = render_mode(a)[0]
    tj = json.load(open(os.path.join(out, "timing.json")))
    if a.stills:
        sdir = os.path.join(out, "stills")
        paths = []
        for tm in timing:
            if a.shots and tm["id"] not in a.shots.split(","):
                continue
            tl1 = AS.Timeline(cfg, [tm], os.path.join(sdir, "frames"))
            ov = Overlay(cfg, tj["lines"], tl1.W, tl1.H, tj.get("chapters"))
            k = tl1.meta[tm["id"]]["frames"][0]["k"]
            im = AS.frame_at(tl1, ov, tm["start"] + (k + 0.5) / 30.0, first=(tm["id"] == timing[0]["id"]))
            p = os.path.join(sdir, f"{tm['id']}.jpg")
            im.save(p, quality=92)
            paths.append(p)
        AS.grid(paths, os.path.join(sdir, "contact.jpg"))
        print("stills:", sdir)
        return None
    tl = AS.Timeline(cfg, timing if not a.clip else [t for t in timing if t["id"] in shot_ranges(a, timing)], os.path.join(out, mode, "frames"))
    ov = Overlay(cfg, tj["lines"], tl.W, tl.H, tj.get("chapters"))
    if a.clip:
        c0, c1 = parse_clip(a.clip, timing)
        mp4 = os.path.join(out, "clip.mp4")
        AS.encode(tl, ov, c1 - c0, os.path.join(out, "mix.wav"), mp4, draft=True, t_offset=c0, first_id=timing[0]["id"])
        print(f"clip: {c0:.2f}-{c1:.2f} s")
        return mp4
    if not a.quick:
        contact = os.path.join(out, mode, "contact.jpg")
        AS.contact_sheet(tl, ov, contact)
        print("contact sheet:", contact)
    mp4 = os.path.join(out, "quick.mp4" if a.quick else "draft.mp4" if a.draft else "short.mp4")
    AS.encode(tl, ov, tj["total"], os.path.join(out, "mix.wav"), mp4, draft=a.draft or a.quick)
    if not a.quick:
        AS.frame_at(tl, ov, 1.0).save(os.path.join(out, "cover.jpg" if not a.draft else "cover_draft.jpg"), quality=92)
    return mp4


def do_verify(mp4, a):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration",
                        "-of", "json", mp4], capture_output=True, text=True)
    j = json.loads(r.stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    au = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    dur = float(j["format"]["duration"])
    exp = render_mode(a)[1]
    lmax = float(a.cfg.get("max_length", LEN_MAX))
    ok = [(v["width"], v["height"]) == exp, v["r_frame_rate"] == "30/1", au is not None, a.clip or LEN_MIN <= dur <= lmax]
    print(f"verify: {v['width']}x{v['height']} {v['r_frame_rate']} fps, {dur:.1f}s, audio={au['codec_name'] if au else 'MISSING'}  ->  "
          + ("OK" if all(ok) else f"CHECK (length outside {LEN_MIN}-{lmax:.0f} s or format mismatch)"))
    rep = os.path.join(os.path.dirname(mp4), "audio_report.json")
    if os.path.exists(rep):
        print("audio:", open(rep).read())
    return all(ok)


def do_estimate(project, cfg, timing, out, a):
    """Render 3 consecutive frames of 3 shots at the chosen resolution/samples, time the steady frames (from Blender's
    own save timestamps, so start-up and scene build are counted once per shot) and extrapolate to the whole Short."""
    import re
    blender = find_blender()
    mode, res, samples, step = render_mode(a)
    picks = [timing[0], timing[len(timing) // 2], timing[-2]]
    per, setup = [], []
    for tm in picks:
        d = os.path.join(out, "estimate", tm["id"])
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        n = max(2, int(round(tm["seconds"] * 30)))
        k = n // 2
        cmd = [blender, "-b", "--factory-startup", "-P", os.path.join(HERE, "blender", "shots.py"), "--", "--project", project,
               "--shot", tm["id"], "--outdir", d, "--seconds", f"{tm['seconds']:.3f}", "--t0", f"{tm['start']:.3f}",
               "--res", f"{res[0]}x{res[1]}", "--samples", str(samples), "--step", "1", "--range", f"{k}:{k + 3}"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout[-1500:])
            die("estimate render failed")
        ts = []
        for ln in r.stdout.splitlines():
            m = re.match(r"\s*(\d+):(\d+\.\d+)\s+render\s+\|\s+Saved", ln)
            if m:
                ts.append(int(m.group(1)) * 60 + float(m.group(2)))
        if len(ts) >= 3:
            per.append((ts[-1] - ts[0]) / (len(ts) - 1))
            setup.append(ts[0] - per[-1])
        print(f"  {tm['id']}: " + (f"{per[-1]:.1f} s/frame" if len(ts) >= 3 else "no timing"))
    avg = sum(per) / len(per)
    frames = int(round(timing[-1]["end"] * 30))
    nshot = len(timing)
    est = avg * frames / step + (sum(setup) / len(setup)) * nshot
    print(f"estimate: {res[0]}x{res[1]}, {samples} samples, every {step} frame(s): {frames // step} frames x ~{avg:.1f} s "
          f"+ {nshot} shot set-ups = ~{est / 60:.0f} min (~{est / 3600:.1f} h), plus ~3 min audio/encode")
    json.dump({"res": res, "samples": samples, "frames": frames, "sec_per_frame": per, "setup_s": setup,
               "minutes": round(est / 60, 1)}, open(os.path.join(out, "estimate.json"), "w"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--from", dest="from_stage", choices=STAGES)
    ap.add_argument("--voice", default=os.environ.get("SHORTS_VOICE", "piper"))
    ap.add_argument("--speaker", type=int, default=int(os.environ.get("SHORTS_SPEAKER", 0)))
    ap.add_argument("--only-shot")
    ap.add_argument("--shots", help="comma list of shot ids to render (with --stills: key stills of just these shots)")
    ap.add_argument("--res", help="render size WxH, e.g. 720x1280 (final mode)")
    ap.add_argument("--samples", type=int)
    ap.add_argument("--step", type=int)
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--clip")
    ap.add_argument("--estimate", action="store_true")
    ap.add_argument("--denoise", action="store_true", help="OpenImageDenoise in the compositor (for fewer samples)")
    ap.add_argument("--quick", action="store_true", help="360x640, 4 samples, every 3rd frame; skips contact sheet and verify")
    ap.add_argument("--no-sfx", action="store_true", help="no whoosh/hit/rise/tick: voice + quiet music bed only")
    ap.add_argument("--max-seconds", type=float, help="tighten the voice (lead, gaps, tail, inner pauses) to fit this length")
    ap.add_argument("--fade-out", type=float, default=0.0, help="fade the last N seconds of the mix")
    ap.add_argument("--skip-verify", action="store_true")
    ap.add_argument("--gapcheck", action="store_true", help="only run the gap + intersection (clipping) checks and stop")
    ap.add_argument("--no-gapcheck", action="store_true", help="render even if parts float (debugging only)")
    a = ap.parse_args()
    project = os.path.abspath(a.project)
    slug = os.path.basename(project.rstrip("/\\"))
    out = os.path.join(ROOT, "out", slug)
    os.makedirs(out, exist_ok=True)
    cfg = validate(project)
    a.cfg, a.timing_path = cfg, os.path.join(out, "timing.json")
    if a.from_stage in ("voice",):                    # keep voice/takes: content-hash cached, and paid voices cost requests
        for f in ("voice.wav", "lines.json", "engine.txt"):
            if os.path.exists(os.path.join(out, "voice", f)):
                os.remove(os.path.join(out, "voice", f))
    do_voice(project, out, a, cfg)
    timing = do_timing(cfg, out, a)
    if a.estimate:
        do_estimate(project, cfg, timing, out, a)
        return
    if not a.no_gapcheck:
        do_gapcheck(project, cfg, out, a)
    if a.gapcheck:
        return
    do_render(project, cfg, timing, out, a)
    if a.only_shot:
        return
    do_audio(cfg, timing, out, a)
    mp4 = do_assemble(project, cfg, timing, out, a)
    if mp4 is None or a.quick or a.skip_verify:
        if mp4:
            print(f"\nDONE: {mp4}")
        return
    ok = do_verify(mp4, a)
    print(f"\nDONE: {mp4}" + ("" if ok else "   (format check flagged - see above)"))


if __name__ == "__main__":
    main()
