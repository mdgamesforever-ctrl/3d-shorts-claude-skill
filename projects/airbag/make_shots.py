"""Writes projects/airbag/shots.json from the voice timing (run after the voice stage):

    .venv/bin/python projects/airbag/make_shots.py

All story times (impact, ignition, seam split, full bag, venting) come from story.Story, so the sound events and the
millisecond timer land on exactly the frames where the hero shows them.  Labels appear when the voice says the word.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import story as SY

st = SY.Story()
LINES = [l.strip() for l in open(os.path.join(HERE, "script.txt")) if l.strip()]
T = st.T
Ls, Le, fr = st.Ls, st.Le, st.fr

W = {"set": "wheel"}
CAR = {"set": "car"}
ACU = {"set": "acu"}
FF_AZ = 62.0

# id, line, frac, hero_args, az, el, orbit, push, labels [(text, anchor, word in the line)], extra camera
PLAN = [
    ("ff", None, None, dict(W, view="burst"), FF_AZ, 9, 0, 0.0, [], {"fit_az": [FF_AZ]}),
    ("s00a", 0, (0, 0.45), dict(W, view="wheel"), 104, 7, 14, 0.04, [("Steering wheel", "wheel", "steering wheel")], {}),
    ("s00b", 0, (0.45, 1), dict(W, view="module", cut=True), 20, 12, 12, 0.08, [("Small explosive", "propellant", "explosive")], {}),
    ("s01a", 1, (0, 0.45), dict(CAR, view="crash"), 106, 9, 8, 0.03, [], {}),
    ("s01b", 1, (0.45, 1), dict(CAR, view="front"), 128, 32, 12, 0.06, [], {}),
    ("s02", 2, None, dict(ACU, view="mems"), -68, 40, 16, 0.08, [("Sensor", "sensor", "sensor")], {}),
    ("s03a", 3, (0, 0.72), dict(ACU, view="board"), -42, 36, 14, 0.06, [("Computer", "computer", "computer")], {}),
    ("s03b", 3, (0.72, 1), dict(CAR, view="xray", xray=True), 110, 22, 10, 0.05, [("Signal", "harness", "signal")], {}),
    ("s04a", 4, (0, 0.5), dict(W, view="module", cut=True), 30, 8, 12, 0.05, [("Igniter", "igniter", "igniter")], {}),
    ("s04b", 4, (0.5, 1), dict(W, view="igniter", cut=True), 8, 20, 10, 0.06, [("Propellant", "propellant", "propellant")], {}),
    ("s05a", 5, (0, 0.5), dict(W, view="pellets", cut=True), 24, 32, 12, 0.06, [], {}),
    ("s05b", 5, (0.5, 1), dict(W, view="inflator", cut=True), -4, 6, 12, 0.05, [("Nitrogen gas", "ports", "nitrogen")], {}),
    ("s06a", 6, (0, 0.48), dict(W, view="pellets", cut=True, pellets="azide"), -12, 24, 12, 0.05, [("Sodium azide", "propellant", "sodium azide")], {}),
    ("s06b", 6, (0.48, 1), dict(W, view="pellets", cut=True), 34, 14, 12, 0.05, [("Guanidine nitrate", "propellant", "guanidine")], {}),
    ("s07a", 7, (0, 0.5), dict(W, view="filter", cut=True), 14, 18, 12, 0.05, [("Metal filter", "filter", "metal filter")], {}),
    ("s07b", 7, (0.5, 1), dict(W, view="filter", cut=True), -22, 34, 10, 0.08, [], {}),
    ("s08a", 8, (0, 0.5), dict(W, view="pack", cut=True), 22, 10, 12, 0.05, [("Folded nylon bag", "bag_pack", "nylon bag")], {}),
    ("s08b", 8, (0.5, 1), dict(W, view="cover_full"), 66, 12, 12, 0.05, [("Wheel cover", "cover", "wheel cover")], {}),
    ("s09a", 9, (0, 0.55), dict(W, view="cover", cut=True), 6, 6, 10, 0.06, [("Hidden weak line", "weak line", "weak line")], {}),
    ("s09b", 9, (0.55, 1), dict(W, view="front"), 80, 16, 12, 0.05, [], {}),
    ("s10a", 10, (0, 0.45), dict(W, view="burst"), 48, 7, 14, 0.04, [], {}),
    ("s10b", 10, (0.45, 1), dict(W, view="bag"), 104, 14, 12, 0.04, [], {}),
    ("s11", 11, None, dict(W, view="bag"), 146, 18, 14, 0.05, [], {}),
    ("s12a", 12, (0, 0.5), dict(W, view="press"), 72, 10, 12, 0.04, [], {}),
    ("s12b", 12, (0.5, 1), dict(W, view="back"), -96, 50, 12, 0.05, [("Holes", "vent0", "holes")], {}),
    ("s13a", 13, (0, 0.5), dict(W, view="press"), 28, 9, 12, 0.04, [], {}),
    ("s13b", 13, (0.5, 1), dict(W, view="vent"), -128, 46, 10, 0.06, [("Gas escapes", "vent1", "gas escapes")], {}),
    ("s14", 14, None, dict(W, view="press"), 6, 12, 14, 0.04, [], {}),
    ("s15a", 15, (0, 0.45), dict(W, view="powder"), 168, 14, 12, 0.04, [], {}),
    ("s15b", 15, (0.45, 1), dict(W, view="bagclose"), 24, 22, 10, 0.06, [("Cornstarch or talc", "dust", "cornstarch")], {}),
    ("s16a", 16, (0, 0.55), dict(W, view="powder"), -172, 12, 16, 0.05, [], {}),
    ("s16b", 16, (0.55, 1), dict(W, view="burst", loop=True), FF_AZ - 6, 9, 12, 0.0, [], {"fit_az": [FF_AZ]}),
]


def word_time(k, word):
    line = LINES[k]
    i = line.lower().find(word.lower())
    if i < 0:
        raise SystemExit(f"label word {word!r} not in line {k}: {line}")
    f = (i + 0.3 * len(word)) / len(line)
    return Ls[k] + f * (Le[k] - Ls[k])


shots, t_prev, starts = [], 0.0, {}
for (sid, k, frac, args, az, el, orbit, push, labels, extra) in PLAN:
    sh = {"id": sid, "lines": [k] if k is not None else [], "reveal": "none", "hero_args": dict(args)}
    if sid == "ff":
        sh.update({"flash": True, "seconds": 1.0})
        sh["hero_args"]["tau_offset"] = round(T, 4)
        start, end = 0.0, 1.0
    else:
        if frac:
            sh["frac"] = list(frac)
        start = t_prev
        ln_s, ln_e = Ls[k], Le[k]
        if frac and frac[1] < 1:
            end = ln_s + frac[1] * (ln_e - ln_s)
        elif k + 1 < len(Ls):
            end = (ln_e + Ls[k + 1]) / 2
        else:
            end = T
    starts[sid] = (start, end)
    cam = {"az": az, "el": el, "orbit": orbit, "push": push, "vcenter": 0.675, "v_floor": 0.43, "v_top": 0.92}
    cam.update(extra)
    sh["camera"] = cam
    lbs = []
    for text, anc, word in labels:
        t_in = max(0.12, word_time(k, word) - start)
        lbs.append({"text": text, "t": round(t_in, 2), "anchor": anc})
    sh["labels"] = lbs
    shots.append(sh)
    t_prev = end
    assert end - start < 3.05 or sid == "ff", (sid, end - start)


def tau_of_ms(m):
    """First Short time at which the story clock reaches m milliseconds."""
    for (t0, v0), (t1, v1) in zip(st.ms_k, st.ms_k[1:]):
        if v0 <= m <= v1:
            return t0 + (t1 - t0) * (m - v0) / (v1 - v0) if v1 > v0 else t0
    return st.ms_k[-1][0]


ev = []


def add(at, kind, gain, dur=None):
    e = {"at": round(at, 3), "kind": kind, "gain": gain}
    if dur is not None:
        e["dur"] = round(dur, 3)
    ev.append(e)


t_ign = tau_of_ms(0.0)
t_split = tau_of_ms(9.6)
t_full = tau_of_ms(30.0)
t_vent0, t_vent1 = tau_of_ms(36.0), tau_of_ms(110.0)
# flash-forward (story 8.6 -> 24 ms): the seam splits and the bag bursts out
add(0.0, "whump", -5, 1.0)
add(st.t_impact - 0.01, "crunch", -3)                           # the car hits the barrier on "Crash"
add(t_ign, "crack", -5)                                          # the igniter fires
add(t_ign + 0.15, "vent", -19, tau_of_ms(26.0) - t_ign - 0.15)   # hot gas rushing out of the burning tablets (soft)
add(t_split, "whump", -2, t_full - t_split + 0.8)                # the cover splits and the bag fills
add(t_vent0, "vent", -9, t_vent1 - t_vent0)                      # gas pushed out through the vents

timer_keys = [(round(t, 3), round(v, 3)) for t, v in st.ms_k if Ls[4] - 0.5 <= t <= starts["s12a"][0] + 0.5]
timer_keys = [(round(Ls[4] - 0.5, 3), 0.0)] + timer_keys + [(round(starts["s12a"][0] + 0.5, 3), round(st.ms(starts["s12a"][0] + 0.5), 3))]

cfg = {
    "title": "How an airbag works",
    "hero": {"script": "hero.py", "deps": ["lib.py", "geo.py", "story.py", "set_wheel.py", "set_car.py", "set_acu.py",
                                          "../../out/airbag/cache/bag.npz"]},
    "render": {"engine": "cycles", "denoise": True, "adaptive": 0.05, "persistent": True},
    "caption_y": 0.65, "caption_snap": True, "title_card": False, "label_px": 58, "label_right": 0.85,
    "timer": {"from": round(starts["s04a"][0], 3), "to": round(starts["s12a"][0], 3), "keys": timer_keys, "unit": "ms",
              "x": 0.06, "y": 0.1},
    "sound": {"cut_whoosh": False, "reveal_fx": False, "label_ticks": False, "events": ev, "music": "full",
              "music_under_db": 17, "sfx_under_db": 6, "sfx_peak_db": -4, "fade_out": 1.2, "lead": 0.0, "tail": 0.05,
              "end_fade": 0.03},
    "shots": shots,
}
json.dump(cfg, open(os.path.join(HERE, "shots.json"), "w"), indent=1)
print(f"shots.json: {len(shots)} shots, T={T:.2f}s, impact {st.t_impact:.2f}, ignition {t_ign:.2f}, split {t_split:.2f}, "
      f"full {t_full:.2f}, vent {t_vent0:.2f}-{t_vent1:.2f}")
