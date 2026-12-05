"""Writes projects/gaspump/shots.json from the voice timing (run after the voice stage):

    .venv/bin/python projects/gaspump/make_shots.py

The story times (valve opens, hole covered, click, topping off) come from hero.Story, so the sound events land on
exactly the frames where the hero shows them.  Label times are placed where the voice says the word (by its position
in the line)."""
import json, os, sys, types

HERE = os.path.dirname(os.path.abspath(__file__))
for name in ("bpy", "bmesh", "kit", "studio"):              # hero.py's Story needs none of Blender: stub the imports
    sys.modules.setdefault(name, types.ModuleType(name))
mu = types.ModuleType("mathutils")
mu.Vector = mu.Matrix = object
sys.modules.setdefault("mathutils", mu)
sys.path.insert(0, HERE)
import hero as H

st = H.Story()
LINES = [l.strip() for l in open(os.path.join(HERE, "script.txt")) if l.strip()]
T = st.T

# id, line, frac, view, az, el, orbit, push, labels [(text, anchor-or-part, word in the line)], extra camera
PLAN = [
    ("ff", None, None, "ff", 64, 14, 0, 0.32, [], {"focus": [0.9, 0.0, -0.55], "focus_amount": 0.5, "fit_az": [64], "fit_push": 0}),
    ("s00", 0, None, "all", 118, 17, 16, 0.06, [("Nozzle", "body", "nozzle"), ("Tank", "tank", "tank")], {}),
    ("s01a", 1, (0, 0.36), "body", 38, 22, 14, 0.05, [], {}),
    ("s01b", 1, (0.36, 0.66), "body", 142, 6, 12, 0.08, [], {}),
    ("s01c", 1, (0.66, 1), "nozzle", 92, 10, 10, 0.06, [], {}),
    ("s02", 2, None, "valve", 70, 8, 12, 0.08, [("Spring", "@spring", "spring"), ("Main valve", "main valve", "main valve")], {}),
    ("s03", 3, None, "lever", 106, -4, 12, 0.05, [("Handle", "handle", "handle"), ("Plunger", "plunger", "plunger")], {}),
    ("s04", 4, None, "balls", 80, 20, 12, 0.06, [("Metal balls", "metal balls", "metal balls")], {}),
    ("s05a", 5, (0, 0.5), "pin", 122, 10, 12, 0.06, [("Pin", "pin", "pin")], {}),
    ("s05b", 5, (0.5, 1), "balls", 54, 4, 12, 0.06, [("Ledge", "ledge", "ledge")], {}),
    ("s06a", 6, (0, 0.4), "lever", 72, 12, 12, 0.05, [("Pivot", "pivot", "pivot")], {}),
    ("s06b", 6, (0.4, 1), "body", 100, 18, 12, 0.06, [], {}),
    ("s07a", 7, (0, 0.45), "venturi", 60, 8, 12, 0.06, [], {}),
    ("s07b", 7, (0.45, 1), "throat", 116, 24, 12, 0.05, [("Venturi", "venturi", "venturi")], {}),
    ("s08a", 8, (0, 0.55), "chamber", 94, 30, 12, 0.06, [("Chamber", "chamber", "chamber")], {}),
    ("s08b", 8, (0.55, 1), "diaphragm", 58, 14, 12, 0.06, [("Diaphragm", "diaphragm", "diaphragm")], {}),
    ("s09a", 9, (0, 0.5), "chamber", 126, 14, 12, 0.05, [("Tube", "tube_top", "tube")], {}),
    ("s09b", 9, (0.5, 1), "spout", 72, 6, 12, 0.05, [("Spout", "spout_mid", "spout")], {}),
    ("s10", 10, None, "tip", 96, 12, 12, 0.08, [("Hole", "hole", "hole")], {}),
    ("s11a", 11, (0, 0.5), "tip", 50, 20, 12, 0.05, [("Air", "air", "air")], {}),
    ("s11b", 11, (0.5, 1), "chamber", 136, 4, 12, 0.05, [], {}),
    ("s12", 12, None, "tank", 80, 22, 14, 0.06, [("Tank", "tank", "tank")], {}),
    ("s13", 13, None, "tipwide", 100, 8, 10, 0.1, [("Hole", "hole", "hole")], {}),
    ("s14a", 14, (0, 0.45), "tipwide", 74, 16, 12, 0.05, [], {}),
    ("s14b", 14, (0.45, 1), "chamber", 102, 24, 12, 0.06, [], {}),
    ("s15a", 15, (0, 0.5), "diaphragm", 72, 20, 12, 0.06, [("Diaphragm", "diaphragm", "diaphragm")], {}),
    ("s15b", 15, (0.5, 1), "pin", 110, 8, 12, 0.06, [("Pin", "pin", "pin")], {}),
    ("s16a", 16, (0, 0.42), "pin", 60, 4, 12, 0.06, [("Thinner at one spot", "thin spot", "thinner")], {}),
    ("s16b", 16, (0.42, 1), "balls", 126, 18, 12, 0.06, [("Balls", "metal balls", "balls")], {}),
    ("s17a", 17, (0, 0.52), "latch", 80, 6, 12, 0.05, [("Plunger", "plunger", "plunger")], {}),
    ("s17b", 17, (0.52, 1), "lever", 122, 10, 12, 0.05, [("Pivot", "pivot", "pivot")], {}),
    ("s18", 18, None, "valve", 54, 14, 12, 0.07, [("Spring", "@spring", "spring")], {}),
    ("s19a", 19, (0, 0.5), "lever", 94, -6, 12, 0.05, [("Handle", "handle", "handle")], {}),
    ("s19b", 19, (0.5, 1), "valve", 132, 10, 12, 0.06, [("Valve", "main valve", "valve")], {}),
    ("s20a", 20, (0, 0.52), "latch", 60, 10, 12, 0.05, [("Spring", "@plunger spring", "another spring"), ("Plunger", "plunger", "plunger")], {}),
    ("s20b", 20, (0.52, 1), "balls", 100, 22, 12, 0.06, [("Balls", "metal balls", "balls")], {}),
    ("s21a", 21, (0, 0.3), "nozzle", 76, 12, 12, 0.05, [], {}),
    ("s21b", 21, (0.3, 0.62), "neck", 104, 22, 12, 0.05, [("Fuel", "neck", "fuel")], {}),
    ("s21c", 21, (0.62, 1), "ff", 48, 14, 32, 0.0, [("Vapor system", "vapor system", "vapor system")], {"fit_az": [64]}),
]


def word_time(k, word):
    line = LINES[k]
    i = line.lower().find(word.lower())
    if i < 0:
        raise SystemExit(f"label word {word!r} not in line {k}: {line}")
    f = (i + 0.3 * len(word)) / len(line)
    return st.Ls[k] + f * (st.Le[k] - st.Ls[k])


# The story clock is frozen in out/gaspump/story_timing.json (see hero.Story).  If the voice was re-split since
# (e.g. junk trimmed from the end of the take), the last line is shorter in the video than in the story: its split
# points keep their absolute times (fractions of the new line), and the last shot plays its story span slightly
# faster so it still ends on the last word and on the moment the flash-forward starts from.
_vl = os.path.join(H.ROOT, "out", "gaspump", "voice", "lines.json")
VL = json.load(open(_vl)) if os.path.exists(_vl) else {"duration": st.T, "lines": [{"end": e} for e in st.Le]}
K_LAST = len(st.Ls) - 1
LE_VOICE = VL["lines"][K_LAST]["end"]

shots, t_prev = [], 0.0
for (sid, k, frac, view, az, el, orbit, push, labels, extra) in PLAN:
    sh = {"id": sid, "lines": [k] if k is not None else [], "reveal": "none", "hero_args": {"view": view}}
    if sid == "ff":
        sh.update({"flash": True, "seconds": 1.0, "hero_args": {"view": view, "tau_offset": round(T, 4)}})
        start, end = 0.0, 1.0
    else:
        if frac:
            sh["frac"] = list(frac)
        start = t_prev
        ln_s, ln_e = st.Ls[k], st.Le[k]
        if frac and k == K_LAST:                             # same absolute split times in the (shorter) voice line
            fv = lambda x: 0 if x <= 0 else (1 if x >= 1 else round(x * (ln_e - ln_s) / (LE_VOICE - ln_s), 5))
            sh["frac"] = [fv(frac[0]), fv(frac[1])]
        if frac and frac[1] < 1:
            end = ln_s + frac[1] * (ln_e - ln_s)
        elif k + 1 < len(st.Ls):
            end = (ln_e + st.Ls[k + 1]) / 2
        else:
            end = T
    if k == K_LAST and not (frac and frac[1] < 1):
        sh["hero_args"]["tau_map"] = [round(start, 4), None, round(start, 4), round(T, 4)]   # video end filled in below
    cam = {"az": az, "el": el, "orbit": orbit, "push": push, "vcenter": 0.67, "v_floor": 0.43, "v_top": 0.92}
    cam.update(extra)
    sh["camera"] = cam
    lbs = []
    for text, anc, word in labels:
        t_in = max(0.12, word_time(k, word) - start)
        lb = {"text": text, "t": round(t_in, 2)}
        if anc.startswith("@"):
            lb["part"] = anc[1:]
        else:
            lb["anchor"] = anc
        lbs.append(lb)
    sh["labels"] = lbs
    shots.append(sh)
    t_prev = end

VT = VL["duration"]                                          # video length = voice length (no extra tail)
shots[-1]["hero_args"]["tau_map"][1] = round(VT, 4)
# the last shot's label comes in with "damage your car's vapor system" and is gone 0.3 s before the end, so the last
# frame is clean like the flash-forward's first frame (seamless loop)
_ln = LINES[K_LAST]
_t_word = st.Ls[K_LAST] + (_ln.lower().find("damage") / len(_ln)) * (LE_VOICE - st.Ls[K_LAST])
_s0 = shots[-1]["hero_args"]["tau_map"][0]
for lb in shots[-1]["labels"]:
    lb["t"] = round(max(0.12, _t_word - _s0), 2)
    lb["until"] = round(VT - _s0 - 0.3, 2)
ev = []


def add(at, kind, gain, dur=None):
    if dur is not None and dur <= 0.05:
        return
    e = {"at": round(at, 3), "kind": kind, "gain": gain}
    if dur is not None:
        e["dur"] = round(dur, 3)
    ev.append(e)


ff = st.ff
# flash-forward (timeline 0..1 = story T..T+1): topping off, the hole is covered, the valve snaps shut (no click here:
# the click is saved for the word "Click")
add(0.0, "flow", -6, ff["shut"] - T)
add(0.0, "hiss", -14, ff["cov"] - T)
add(0.0, "gurgle", -9, ff["shut"] - T + 0.2)
# main fill: valve opens -> click
add(st.t_first_open, "flow", -6, st.t_click - st.t_first_open)
add(st.Ls[10], "hiss", -14, st.t_cov - st.Ls[10])
add(st.t_stream, "gurgle", -9, st.t_click + 1.6 - st.t_stream)
add(st.t_click, "click", 0)
# topping off at the end (runs into the loop)
add(st.t_refill, "flow", -7, T - st.t_refill)
add(st.t_refill + 0.1, "hiss", -15, T - st.t_refill - 0.1)
add(st.t_refill + 0.35, "gurgle", -10, T - st.t_refill - 0.35)

cfg = {
    "title": "How a gas pump knows your tank is full",
    "hero": {"script": "hero.py"},
    "render": {"engine": "cycles", "denoise": True, "adaptive": 0.05, "persistent": True},
    "caption_y": 0.65, "caption_snap": True, "title_card": False, "label_px": 58, "label_right": 0.85,
    "sound": {"cut_whoosh": False, "reveal_fx": False, "label_ticks": False, "events": ev, "music": "full",
              "music_under_db": 17, "sfx_under_db": 9, "sfx_peak_db": -6, "fade_out": 1.2, "lead": 0.0, "tail": 0.0,
              "end_fade": 0.03},
    "shots": shots,
}
json.dump(cfg, open(os.path.join(HERE, "shots.json"), "w"), indent=1)
print(f"shots.json: {len(shots)} shots, T={T:.2f}s, open {st.t_first_open:.2f}, cover {st.t_cov:.2f}, click {st.t_click:.2f}, "
      f"refill {st.t_refill:.2f}")
