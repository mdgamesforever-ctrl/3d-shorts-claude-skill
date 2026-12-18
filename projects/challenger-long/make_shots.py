"""Writes projects/challenger-long/shots.json - the storyboard of the long video (run: python make_shots.py).

Every script line gets its own camera angle; lines over ~4.8 s are split with "frac" into parts of 2-3 s (cutaways stay
under ~3 s, other shots under ~5 s).  Timing comes from the voice (out/challenger-long/voice/lines.json).  Flight times
(met) always run in real time: a part that shows the same moment again from another angle restarts the clock, it never
slows it.  Coordinates are metres in each set (see hero.py and set_*.py):
  pad      launcher deck z = 0; stack: tank on the z axis, right booster x = -6.55, left x = +6.55, orbiter on +Y;
           aft field joints z = 12.05 (the leak on the right booster's tank side at about (-4.84, -0.8, 12.05)); tower +Y
  flight   the same stack held at the origin, the air streaming down past it; far=True: air-fixed frame, cloud at 0
  joint    10x macro: the joint at the origin, cut face y = 0 seen from -Y; primary ring (0.11, 0, -0.22),
           secondary (0.11, 0, -0.42), pin (0.2, 0, -0.7), putty (-0.2, 0, 0.02); outside of the case toward +X
  booster  segments / cut: booster axis = z axis, 0 .. 45.5 m; joint3d: ring radius 1.84 m, clevis top z = 0, wedge cut
           toward -Y; fuel: 10 cm block, top z = 0
  props    small objects at true scale (oring: ring arc through the origin along X, pencil at y = -0.016)
  sea      float: the booster at the origin; seabed: the case piece at the origin
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
LINES = json.load(open(os.path.join(HERE, "..", "..", "out", "challenger-long", "voice", "lines.json")))["lines"]


def orb(tgt, d, az, el, lens=35, d1=None, az1=None, el1=None, tgt1=None, lens1=None, **kw):
    """Camera on a sphere around tgt: az 0 = from -Y, + toward +X; el up.  The *1 values are where it glides to."""
    def pos(t, d_, a, e):
        a, e = math.radians(a), math.radians(e)
        return [round(t[0] + d_ * math.sin(a) * math.cos(e), 4), round(t[1] - d_ * math.cos(a) * math.cos(e), 4),
                round(t[2] + d_ * math.sin(e), 4)]
    c = {"pos": pos(tgt, d, az, el), "look": [round(v, 4) for v in tgt], "lens": lens}
    if any(v is not None for v in (d1, az1, el1, tgt1)):
        t1 = tgt1 or tgt
        c["pos_to"] = pos(t1, d1 or d, az if az1 is None else az1, el if el1 is None else el1)
        c["look_to"] = [round(v, 4) for v in t1]
    if lens1:
        c["lens_to"] = lens1
    c.update(kw)
    return c


def SHAKE(t, amp=0.01, decay=0.25, hz=12):
    return {"t": t, "amp": amp, "decay": decay, "hz": hz}


def pad(**kw):     return dict({"set": "pad"}, **kw)
def fl(**kw):      return dict({"set": "flight"}, **kw)
def jt(**kw):      return dict({"set": "joint"}, **kw)
def bo(**kw):      return dict({"set": "booster"}, **kw)
def pr(**kw):      return dict({"set": "props"}, **kw)
def sea(**kw):     return dict({"set": "sea"}, **kw)


S = []


def dur(i):
    return LINES[i]["end"] - LINES[i]["start"]


def shot(id_, lines, ha, camera, frac=None, **extra):
    s = {"id": id_, "lines": lines, "hero_args": ha, "camera": camera}
    if frac:
        s["frac"] = frac
    s.update(extra)
    S.append(s)


def card(text, sub="", t=0.15, pos="tl", **kw):
    return dict({"text": text, "sub": sub, "t": t, "pos": pos}, **kw)


def lab(text, at, t=0.3, **kw):
    return dict({"text": text, "t": t, "at": list(at)}, **kw)


def clock(m0, m1, d):
    """The running mission clock (real time) over a shot of d seconds showing met m0 .. m1."""
    return dict(text="", sub="MISSION CLOCK", t=0.0, pos="tr", clock=[m0, m1, 0.0, d], fmt="T+{:.3f} s" if m1 < 3 else "T+{:.1f} s",
                color="amber")


def met_run(m0, d):
    """Real-time flight clock: [[0, m0], [1, m0 + d]] for a part lasting d seconds (the sets read met linearly)."""
    return [[0, round(m0, 3)], [1, round(m0 + d, 3)]]


def j3(u, z, ang=-43.0):
    """booster joint3d: the point u mm outside the case's inner radius, z mm above the clevis top, on the cut face."""
    a, r = math.radians(ang), (1842.0 + u) / 1000.0
    return (round(r * math.cos(a), 4), round(r * math.sin(a), 4), round(z / 1000.0, 4))


def part(i, f0, f1):
    return dur(i) * (f1 - f0)


# ---------------------------------------------------------------- recurring poses
LEAK = (-4.84, -0.8, 12.05)
RING0 = dict(pos=[-0.21, -0.14, 0.085], look=[0.32, 0.21, 0.0], lens=30)        # the O-ring curving away, the pencil beside it
J3 = (1.31, -1.31, 0.0)                                                         # booster joint3d: the cut face at -45 degrees
JFULL = (-0.02, 0.0, -0.42)
JRING = (0.11, 0.0, -0.3)
STACK = (0.0, 0.0, 26.0)
FAR = (0.0, 0.0, -200.0)

# ================================================================ CH0 HOOK
d0 = 1.0
S.append({"id": "flash", "flash": True, "seconds": 1.0, "lines": [],
          "hero_args": fl(met=[[0.0, 61.4], [0.7, 62.1], [1.0, 62.1]], freeze=0.7, trail=False),
          "camera": orb((-3.8, -1.2, 9.5), 15, -60, -12, 32, d1=14.6)})
shot("L00", [0], pr(prop="oring"), dict(RING0, pos_to=[-0.19, -0.125, 0.078], look_to=[0.34, 0.22, 0.0]))
shot("L01", [1], pad(time="morning", ice=1.0), orb((0, 6, 30), 150, -28, 6, 32, az1=-22, d1=140))
shot("L02", [2], pr(prop="phone", talk=1.0, charts=1.0), orb((0.15, 0.0, 0.0), 1.1, 18, 34, 35, az1=30, d1=0.95),
     cards=[card("THE NIGHT BEFORE", "JANUARY 27, 1986", 0.3)])
shot("L03a", [3], pad(time="morning", ice=1.0), orb(LEAK, 26, -55, 4, 30, d1=12), frac=[0, 0.45])
shot("L03b", [3], jt(pressure=0.0), orb(JFULL, 3.6, -6, 6, 35, d1=2.6, az1=4), frac=[0.45, 1])

# ================================================================ CH1 THE MACHINE
shot("L04a", [4], pad(time="dawn", ice=1.0), orb((0, 0, 28), 260, -40, 3, 30, az1=-34), frac=[0, 0.5],
     cards=[card("JANUARY 28, 1986", "KENNEDY SPACE CENTER, FLORIDA", 0.2)])
shot("L04b", [4], pad(time="morning", ice=1.0), orb((0, 0, 30), 110, 20, 10, 30, az1=12), frac=[0.5, 1])
shot("L05", [5], pad(time="morning", ice=1.0), orb((0, 3, 28), 75, -12, 22, 30, az1=-4, el1=16),
     labels=[lab("Challenger", (0, 8, 40), 0.35)])
shot("L06a", [6], pad(time="morning"), orb((0, 0, 32), 48, 64, 10, 32, az1=72), frac=[0, 0.5],
     labels=[lab("liquid hydrogen", (2.5, -3.8, 24.0), 0.3)])
shot("L06b", [6], pad(time="morning"), orb((0, 0, 48), 30, 40, 18, 32, az1=50), frac=[0.5, 1],
     labels=[lab("liquid oxygen", (2.0, -3.6, 50.0), 0.25)])
shot("L07", [7], pad(time="morning"), orb((0, 7.1, 30), 46, 110, 14, 32, az1=122), labels=[lab("orbiter", (2.0, 10.0, 34.0), 0.3)])
shot("L08a", [8], pr(prop="tv", screen=os.path.join("out", "challenger-long", "tex", "tv_launch.png")), orb((0.2, 0.8, 1.2), 5.8, -20, 8, 30,
     az1=-12, d1=5.2), frac=[0, 0.5])
shot("L08b", [8], pr(prop="tv", screen=os.path.join("out", "challenger-long", "tex", "tv_launch.png")), orb((1.6, 2.0, 1.75), 1.9, -14, 2, 35,
     d1=1.5), frac=[0.5, 1])
shot("L09a", [9], pad(time="morning"), orb((0, 0, 24), 62, -70, 8, 30, az1=-80), frac=[0, 0.36],
     labels=[lab("solid rocket boosters", (-8.5, -2.0, 30.0), 0.2)])
shot("L09b", [9], bo(mode="cut"), orb((0, 0, 8), 30, -45, 4, 28, az1=-38, tgt1=(0, 0, 38)), frac=[0.36, 0.68],
     cards=[card("45 m", "TALL", 0.15)])
shot("L09c", [9], bo(mode="cut"), orb((-0.4, -0.4, 18), 9, -55, 10, 32, az1=-38, d1=7), frac=[0.68, 1],
     labels=[lab("solid fuel", (-1.2, -0.02, 18.5), 0.2)])
shot("L10a", [10], bo(mode="fuel", press=[[0, 0], [0.5, 1], [1, 0.2]]), orb((0, 0, -0.03), 0.3, -30, 24, 45, az1=-20), frac=[0, 0.5],
     labels=[lab("rubbery mix", (0.02, -0.05, -0.02), 0.25)])
shot("L10b", [10], bo(mode="fuel", press=[[0, 0.2], [0.4, 1], [1, 0.0]]), orb((0.02, -0.05, -0.04), 0.09, 20, 8, 50, az1=30),
     frac=[0.5, 1], labels=[lab("oxidizer", (0.03, -0.05, -0.045), 0.15), lab("aluminum powder", (0.0, -0.05, -0.065), 0.5)])
shot("L11", [11], pad(time="morning", met=met_run(-0.4, dur(11)), steam=None, follow=0.5), orb((0, 0, 8), 70, -30, 2, 30, az1=-26),
     cards=[clock(-0.4, -0.4 + dur(11), dur(11))])
shot("L12", [12], bo(mode="cut", burn=1.0), orb((0, 0, 24), 16, -60, 6, 32, az1=-46, d1=13))
shot("L13", [13], bo(mode="segments", stack=[[0, 0.0], [1, 0.6]]), orb((0, 0, 16), 52, -32, 8, 30, az1=-26))
shot("L14a", [14], bo(mode="segments", stack=[[0, 0.6], [1, 2.3]]), orb((0, 0, 20), 56, 28, 6, 30, az1=20), frac=[0, 0.5])
shot("L14b", [14], bo(mode="segments", stack=[[0, 2.3], [1, 3.85]]), orb((0, 0, 24), 60, -10, 14, 30, az1=-2), frac=[0.5, 1])
shot("L15", [15], bo(mode="segments", stack=[[0, 3.85], [0.6, 4.0], [1, 4.0]]), orb((0, 0, 30.9), 13, -36, 4, 32, az1=-26, d1=11),
     labels=[lab("field joint", (1.25, -1.45, 30.9), 0.65)])
shot("L16", [16], pad(time="morning", rings=[[0, 0], [0.55, 6.0], [1, 6.0]], bad=[[0, 0], [0.7, 0], [0.9, 1]]),
     orb((0, 0, 22), 70, -6, 6, 30, az1=4), labels=[lab("only one failed", (-8.6, -1.0, 12.05), 0.78)])
shot("L17a", [17], bo(mode="joint3d", mate=[[0, 0.0], [1, 0.5]], pins=0.0), orb((J3[0], J3[1], 0.15), 2.2, -4, 18, 35, az1=6),
     frac=[0, 0.5], labels=[lab("tang", j3(20, 330), 0.3)])
shot("L17b", [17], bo(mode="joint3d", mate=[[0, 0.5], [1, 1.0]], pins=0.0), orb((J3[0], J3[1], -0.05), 0.95, 12, 8, 35, az1=20),
     frac=[0.5, 1], labels=[lab("clevis", j3(33, -110), 0.3)])
shot("L18", [18], bo(mode="joint3d", mate=1.0, pins=[[0, 0], [1, 1]]), orb((J3[0], J3[1], -0.07), 1.4, -8, 12, 35, az1=4, d1=1.2),
     cards=[card("177", "STEEL PINS", 0.2)])
shot("L19a", [19], jt(pressure=[[0, 0], [1, 1]]), orb(JFULL, 2.6, -4, 4, 35, az1=4), frac=[0, 0.5])
shot("L19b", [19], jt(pressure=1.0), orb(JRING, 0.95, 8, 8, 40, az1=-4, d1=0.8), frac=[0.5, 1],
     labels=[lab("O-rings", (0.11, -0.02, -0.32), 0.15)])
shot("L20a", [20], jt(pressure=0.0), orb((0.11, 0, -0.22), 0.34, -12, 4, 45, az1=-4, d1=0.3), frac=[0, 0.45],
     cards=[card("7 mm", "THICK", 0.3)], labels=[lab("O-ring", (0.11, -0.02, -0.22), 0.2)])
shot("L20b", [20], pr(prop="oring", wide=True), orb((0.0, 1.86, 0.0), 1.2, -20, 50, 28, d1=4.6, el1=62), frac=[0.45, 1],
     cards=[card("ALMOST 12 m", "AROUND", 0.2)])
shot("L21", [21], jt(pressure=1.0), orb((0.11, 0, -0.32), 0.7, -14, 4, 40, az1=-2),
     labels=[lab("first ring", (0.11, -0.02, -0.22), 0.05), lab("backup", (0.11, -0.02, -0.42), 0.6)])

# ================================================================ CH2 THE FLAW
shot("L22", [22], bo(mode="cut", burn=[[0, 0], [0.25, 0], [0.4, 1], [1, 1]]), orb((0, 0, 20), 30, -28, 10, 32, az1=-42, d1=27))
shot("L23a", [23], bo(mode="cut", burn=1.0, bulge=[[0, 0], [1, 1]]), orb((0, 0, 21), 34, -62, 6, 32, az1=-54), frac=[0, 0.5],
     cards=[card("EXAGGERATED", "", 0.1, pos="tr")])
shot("L23b", [23], jt(pressure=1.0, gap=[[0, 0], [0.8, 1.0], [1, 1.0]], exag=6.0, follow=1.0), orb(JFULL, 2.3, 10, 6, 35, az1=0),
     frac=[0.5, 1], labels=[lab("joint rotation", (0.2, -0.02, -0.05), 0.4)], cards=[card("EXAGGERATED", "", 0.1, pos="tr")])
shot("L24", [24], jt(pressure=1.0, gap=[[0, 0], [0.4, 1.0], [0.6, 1.0], [1, 0]], exag=6.0), orb((0.1, 0, -0.35), 1.6, -18, -6, 35, az1=-8),
     cards=[card("EXAGGERATED", "", 0.1, pos="tr")])
shot("L25", [25], jt(pressure=1.0, gap=[[0, 0], [0.7, 1.0], [1, 1.0]], exag=1.0, follow=1.0), orb((0.13, 0, -0.22), 0.45, 6, 4, 45, d1=0.38),
     cards=[card("TRUE SCALE", "", 0.1, pos="tr")], labels=[lab("gap", (0.145, -0.02, -0.12), 0.5)])
shot("L26", [26], jt(pressure=1.0, gap=1.0, exag=3.0, follow=[[0, 0], [0.5, 0], [0.62, 1], [1, 1]]),
     orb((0.12, 0, -0.22), 0.36, -10, 6, 45, az1=0), cards=[card("EXAGGERATED", "", 0.1, pos="tr")])
shot("L27a", [27], pr(prop="compare", press=1.0, release=[[0, 0], [0.25, 0], [0.4, 1], [1, 1]]), orb((0, 0, 0.004), 0.3, -14, 24, 50, az1=-6),
     frac=[0, 0.5], labels=[lab("warm rubber", (-0.07, 0.0, 0.03), 0.3), lab("cold rubber", (0.07, 0.0, 0.03), 0.65)])
shot("L27b", [27], pr(prop="compare", press=1.0, release=[[0, 1], [1, 1]]), orb((0.07, -0.03, 0.004), 0.1, 18, 10, 50, az1=26),
     frac=[0.5, 1], labels=[lab("cold rubber", (0.07, 0.0, 0.016), 0.1)])
shot("L28", [28], sea(mode="float"), orb((0, 0, 5), 46, -30, 3, 32, az1=-24))
shot("L29a", [29], pad(time="dawn"), orb((0, 0, 28), 130, 34, 4, 30, az1=28), frac=[0, 0.5], cards=[card("JANUARY 1985", "AN EARLIER FLIGHT", 0.2)])
shot("L29b", [29], pr(prop="thermo", temp=[[0, 62], [1, 53]]), orb((0, -0.03, 0.0), 0.75, -12, 4, 45, az1=-4), frac=[0.5, 1],
     cards=[card("53 °F (12 °C)", "O-RINGS", 0.3)])
shot("L30a", [30], sea(mode="float"), orb((0, 0, 4), 32, 48, 6, 32, az1=40), frac=[0, 0.45])
shot("L30b", [30], jt(erode=[[0, 0], [0.5, 0.7], [1, 0.7]], soot=[[0, 0], [0.5, 0], [1, 1]], gas=[[0, 0.55], [1, 0.8]], gap=0.3, follow=0.6),
     orb((0.11, 0, -0.32), 0.6, 8, 6, 40, az1=0), frac=[0.45, 1],
     labels=[lab("first ring", (0.11, -0.02, -0.22), 0.1), lab("backup", (0.11, -0.02, -0.42), 0.6)])
shot("L31", [31], jt(erode=0.7, soot=1.0), orb((0.11, 0, -0.27), 0.42, -16, -4, 45, az1=-8))
shot("L32a", [32], pr(prop="memo", hl=0.0), orb((0, 0, 0), 0.55, -16, 52, 35, az1=-8, d1=0.48), frac=[0, 0.33],
     cards=[card("JULY 1985", "", 0.15)])
shot("L32b", [32], pr(prop="memo", hl=[[0, 0], [0.9, 1]]), orb((-0.01, 0.0, 0.0), 0.3, 6, 58, 40, az1=10), frac=[0.33, 0.66])
shot("L32c", [32], pr(prop="memo", hl=1.0), orb((-0.01, 0.016, 0.0), 0.2, 0, 62, 45, d1=0.17), frac=[0.66, 1])
shot("L33", [33], fl(met=met_run(20.0, dur(33))), orb(STACK, 120, -60, -8, 32, az1=-54))

# ================================================================ CH3 THE NIGHT BEFORE
shot("L34a", [34], pad(time="night", ice=0.6), orb((0, 6, 30), 140, 30, 4, 30, az1=24), frac=[0, 0.5])
shot("L34b", [34], pr(prop="thermo", temp=[[0, 40], [1, 28]]), orb((0, -0.03, 0.0), 0.8, 14, 6, 45, az1=6), frac=[0.5, 1])
shot("L35", [35], pad(time="dawn", ice=1.0), orb((-10.0, 17.0, 36.0), 7.5, -116, 6, 35, az1=-104, d1=6.5),
     labels=[lab("ice", (-10.0, 15.0, 35.6), 0.2)])
shot("L36", [36], pr(prop="thermo", temp=[[0, 53], [1, 36]]), orb((0, -0.03, 0.0), 0.62, -18, -4, 45, az1=-8),
     cards=[card("FORECAST", "COLDER THAN ANY LAUNCH", 0.15)])
shot("L37", [37], pr(prop="phone", talk=1.0, charts=0.0), orb((0, 0.05, 0.03), 0.75, -26, 30, 40, az1=-16))
shot("L38a", [38], pr(prop="phone", talk=0.5, charts=[[0, 0], [1, 3]]), orb((0.3, -0.05, 0.0), 0.7, 14, 50, 35, az1=20), frac=[0, 0.5])
shot("L38b", [38], pr(prop="phone", talk=0.0, charts=3.0), orb((0.34, -0.09, 0.0), 0.3, 0, 70, 40, d1=0.26), frac=[0.5, 1])
shot("L39", [39], pr(prop="phone", talk=1.0, charts=3.0), orb((0.0, 0.05, 0.04), 0.45, 30, 24, 45, az1=20))
shot("L40a", [40], pr(prop="phone", talk=0.0, mute=[[0, 0], [0.3, 1], [1, 1]], charts=3.0), orb((0.08, -0.03, 0.06), 0.3, -20, 40, 45, az1=-10),
     frac=[0, 0.5])
shot("L40b", [40], pr(prop="phone", talk=0.0, mute=1.0, charts=3.0, fax=[[0, 0], [1, 1]]), orb((-0.45, 0.0, 0.0), 0.7, 10, 40, 40, az1=0),
     frac=[0.5, 1])
shot("L41", [41], pr(prop="phone", talk=0.0, mute=0.0, charts=3.0, fax=1.0), orb((0.34, -0.09, 0.0), 0.42, -24, 44, 40, az1=-32))

# ================================================================ CH4 LAUNCH
shot("L42", [42], pad(time="morning", ice=1.0), orb((-4.0, 14.0, 30), 40, -50, 6, 30, az1=-40), cards=[card("JANUARY 28, 1986", "", 0.15)])
shot("L43a", [43], pr(prop="thermo", temp=36.0), orb((0, -0.03, 0.0), 0.7, 20, 8, 45, az1=12), frac=[0, 0.4],
     cards=[card("11:38 AM", "", 0.1)])
shot("L43b", [43], pad(time="morning", ice=1.0), orb((0, 0, 26), 160, -14, 4, 30, az1=-8, d1=150), frac=[0.4, 1],
     cards=[card("36 °F (2 °C)", "15 °F (8 °C) COLDER THAN ANY LAUNCH", 0.1)])
shot("L44a", [44], pad(time="morning", ice=1.0), orb((-5.5, 0, 12.5), 20, -40, 4, 32, az1=-30), frac=[0, 0.5],
     labels=[lab("lower joint", LEAK, 0.25)])
shot("L44b", [44], pad(time="morning", ice=1.0), orb((-4.0, 0.2, 13.0), 8.5, 4, 14, 32, az1=14), frac=[0.5, 1],
     labels=[lab("super-cold fuel tank", (-0.5, -4.5, 16.0), 0.2)])
shot("L45", [45], pad(time="morning", met=met_run(-0.3, dur(45))), orb((-6.5, 0, 2.0), 22, -24, -4, 30, az1=-20),
     cards=[clock(-0.3, -0.3 + dur(45), dur(45))])
shot("L46a", [46], bo(mode="cut", burn=[[0, 0], [0.35, 1], [1, 1]]), orb((0, 0, 20), 26, -20, 10, 32, az1=-30), frac=[0, 0.5],
     cards=[card("≈ 60 ×", "SEA-LEVEL AIR PRESSURE", 0.4)])
shot("L46b", [46], jt(pressure=[[0, 0.3], [1, 1]]), orb(JFULL, 2.9, 14, 10, 35, az1=6), frac=[0.5, 1])
shot("L47", [47], bo(mode="cut", burn=1.0), orb((-0.3, -0.3, 30), 6.5, -52, 6, 35, az1=-40), cards=[card("OVER 3,000 °C", "5,400 °F", 0.2)])
shot("L48a", [48], jt(pressure=1.0, gap=[[0, 0], [0.5, 1.0], [1, 1.0]], exag=6.0, follow=0.0), orb(JFULL, 2.2, -12, 2, 35, az1=-2), frac=[0, 0.5],
     cards=[card("EXAGGERATED", "", 0.1, pos="tr")])
shot("L48b", [48], jt(pressure=1.0, gap=1.0, exag=6.0, follow=0.0), orb((0.13, 0, -0.22), 0.42, 10, 4, 45, az1=2), frac=[0.5, 1],
     labels=[lab("frozen O-ring", (0.11, -0.02, -0.22), 0.2)])
shot("L49", [49], jt(pressure=1.0, gap=1.0, exag=3.0, follow=0.0, gas=[[0, 0.2], [1, 1.0]]), orb((0.12, 0, -0.3), 0.8, -6, 2, 40, az1=4))
P0 = dur(50)
shot("L50", [50], pad(time="morning", met=met_run(0.0, P0), puffs=True, follow=0.6), orb(LEAK, 14, -20, 6, 35, az1=-12),
     cards=[clock(0.0, P0, P0)])
shot("L51", [51], pad(time="morning", met=met_run(0.8, dur(51)), puffs=True, follow=0.85), orb((-3.9, -1.2, 13.0), 9, -20, 12, 35, az1=-28),
     cards=[clock(0.8, 0.8 + dur(51), dur(51))])
shot("L52", [52], pad(time="morning", met=met_run(0.5, dur(52)), puffs=True, follow=0.7), orb((-4.2, -1.0, 14.0), 22, -50, -6, 32, az1=-44),
     cards=[clock(0.5, 0.5 + dur(52), dur(52))])
shot("L53", [53], jt(pressure=1.0, gap=1.0, exag=3.0, follow=0.0, gas=1.0, erode=[[0, 0.2], [1, 0.9]], soot=[[0, 0.2], [1, 1]]),
     orb((0.0, 0, -0.1), 1.0, 18, 8, 40, az1=10), labels=[lab("putty", (-0.2, -0.02, 0.02), 0.2)])
shot("L54", [54], jt(pressure=1.0, gap=0.6, exag=3.0, follow=0.0, gas=1.0, erode=0.9, soot=1.0, slag=[[0, 0], [1, 0.15]]),
     orb((0.05, 0, -0.08), 0.7, -14, 6, 40, az1=-6))
shot("L55a", [55], jt(pressure=1.0, gap=0.5, exag=3.0, follow=0.0, gas=[[0, 1.0], [1, 0.55]], erode=0.9, soot=1.0, slag=[[0, 0.15], [1, 0.7]]),
     orb((0.06, 0, -0.04), 0.5, 8, 10, 45, az1=0), frac=[0, 0.5], labels=[lab("aluminum oxide", (0.07, -0.02, -0.04), 0.3)])
shot("L55b", [55], jt(pressure=1.0, gap=0.4, exag=3.0, follow=0.0, gas=[[0, 0.55], [0.6, 0.0], [1, 0.0]], erode=0.9, soot=1.0,
                      slag=[[0, 0.7], [1, 1.0]]), orb((0.02, 0, -0.1), 1.1, -10, 6, 40, az1=-2), frac=[0.5, 1])
shot("L56", [56], pad(time="morning", met=met_run(4.5, dur(56)), follow=0.9), orb((0, 0, 40), 120, -40, 8, 30, az1=-36),
     cards=[clock(4.5, 4.5 + dur(56), dur(56))])

# ================================================================ CH5 THE BREACH
h = dur(57) / 2
shot("L57a", [57], fl(met=met_run(37.0, h)), orb(STACK, 90, -110, 8, 32, az1=-104), frac=[0, 0.5], cards=[clock(37.0, 37.0 + h, h)])
shot("L57b", [57], fl(met=met_run(37.0 + h, h)), orb((-6.5, 0, 4.0), 30, -150, -10, 32, az1=-140), frac=[0.5, 1],
     cards=[clock(37.0 + h, 37.0 + 2 * h, h)], labels=[lab("steering", (-6.5, -2.5, 1.5), 0.3)])
shot("L58", [58], fl(met=met_run(45.0, dur(58))), orb((0, 0, 30), 55, 60, 6, 30, az1=66), cards=[clock(45.0, 45.0 + dur(58), dur(58))])
shot("L59", [59], jt(pressure=1.0, gap=[[0, 0.4], [0.3, 1.0], [1, 1.0]], exag=3.0, follow=0.0, erode=0.9, soot=1.0, slag=1.0,
                     slag_loose=[[0, 0], [0.3, 0], [0.8, 1], [1, 1]]), orb((0.04, 0, -0.06), 0.8, 12, 8, 40, az1=4),
     labels=[lab("plug", (0.07, -0.02, -0.03), 0.1)])
shot("L60", [60], fl(met=met_run(51.5, dur(60)), throttle=[[0, 0], [0.12, 0], [0.4, 1], [1, 1]]), orb((0, 7.0, 6.0), 34, 160, -16, 32, az1=150),
     cards=[clock(51.5, 51.5 + dur(60), dur(60))], labels=[lab("main engines", (0.0, 9.0, 3.0), 0.2)])
shot("L61", [61], fl(met=met_run(58.5, dur(61))), orb((-4.6, -1.2, 10.0), 13, -40, 6, 32, az1=-32), cards=[clock(58.5, 58.5 + dur(61), dur(61))])
h = dur(62) / 2
shot("L62a", [62], fl(met=met_run(60.0, h)), orb((-3.8, -1.2, 9.5), 15, -60, -12, 32, az1=-52), frac=[0, 0.5], cards=[clock(60.0, 60.0 + h, h)],
     labels=[lab("strut", (-2.5, -0.3, 10.2), 0.3)])
shot("L62b", [62], fl(met=met_run(60.0 + h, h)), orb((-3.0, 0.4, 9.0), 22, 30, 4, 32, az1=36), frac=[0.5, 1],
     cards=[clock(60.0 + h, 60.0 + 2 * h, h)])
shot("L63", [63], jt(pressure=[[0, 1], [1, 0.6]], gap=1.0, exag=3.0, gas=1.0, erode=1.0, soot=1.0, flame=[[0, 0.3], [1, 1.0]]),
     orb((0.3, 0, -0.05), 2.2, 30, 10, 35, az1=24))
shot("L64", [64], fl(met=met_run(64.3, dur(64))), orb((-2.5, 0, 9.0), 26, -100, -8, 32, az1=-92), cards=[clock(64.3, 64.3 + dur(64), dur(64))],
     labels=[lab("hydrogen tank", (-2.0, -3.6, 20.0), 0.2)])
shot("L65", [65], fl(met=met_run(73.06 - dur(65), dur(65))), orb((-3.5, 0, 11.0), 18, -40, 4, 32, az1=-34),
     cards=[clock(73.06 - dur(65), 73.06, dur(65))], labels=[lab("lower strut", (-2.5, -0.3, 10.2), 0.1)])
h = dur(66) / 2
shot("L66a", [66], fl(met=met_run(73.1 - h, h)), orb((-3.0, 0, 30), 80, -80, 6, 30, az1=-74), frac=[0, 0.5], cards=[clock(73.1 - h, 73.1, h)])
shot("L66b", [66], fl(met=met_run(73.1 - h, h)), orb((-4.5, 0, 40), 26, -40, 10, 32, az1=-34), frac=[0.5, 1], cards=[clock(73.1 - h, 73.1, h)],
     labels=[lab("top mount", (-5.0, -1.0, 39.0), 0.2)])
# from here: far, quiet, respectful.  No close-up of the failure, nothing of the crew cabin.
m = 73.0
shot("L67", [67], fl(far=True, met=met_run(m, dur(67))), orb(FAR, 4200, -20, 6, 50, d1=4400), cards=[clock(m, m + dur(67), dur(67))])
m += dur(67)
shot("L68", [68], fl(far=True, met=met_run(m, dur(68))), orb((0, 0, 0), 4600, 14, 4, 45, d1=4900, az1=16))
m += dur(68)
shot("L69", [69], fl(far=True, met=met_run(m, dur(69))), orb((0, 0, 200), 5200, -40, 2, 45, d1=5500))
m += dur(69)
h = dur(70) / 2
shot("L70a", [70], fl(far=True, met=met_run(m, h)), orb((0, 0, -100), 4400, 30, 0, 50, d1=4700), frac=[0, 0.5])
shot("L70b", [70], fl(far=True, met=met_run(m + h, h)), orb((0, 0, -200), 5800, -10, 3, 45, d1=6100), frac=[0.5, 1])
m += dur(70)
h = dur(71) / 2
shot("L71a", [71], fl(far=True, met=met_run(m, h)), orb((0, 0, 600), 7000, 10, 4, 40, d1=7400), frac=[0, 0.5])
shot("L71b", [71], fl(far=True, met=met_run(109.6, h)), orb((0, 0, 1200), 12000, 0, 4, 35, d1=12400), frac=[0.5, 1],
     cards=[clock(109.6, 109.6 + h, h)])
shot("L72", [72], fl(far=True, met=met_run(118.0, dur(72))), orb((0, 0, 400), 9000, -6, 4, 40, d1=9600))
h = dur(73) / 2
shot("L73a", [73], sea(mode="seabed", lift=0.0), orb((0.0, 0.0, 0.1), 4.6, -28, 44, 32, az1=-16, d1=3.8), frac=[0, 0.5],
     labels=[lab("burned hole", (0.05, 0.0, 0.1), 0.4)])
shot("L73b", [73], sea(mode="seabed", lift=[[0, 0], [1, 0.6]]), orb((0, 0, 0.8), 7.0, 20, 6, 32, az1=28), frac=[0.5, 1])

# ================================================================ CH6 AFTER
shot("L74a", [74], pr(prop="clamp", phase="drop", dip=[[0, 0], [0.35, 0], [0.55, 1], [1, 1]]), orb((0.0, 0, 0.09), 0.55, -20, 12, 40, az1=-14),
     frac=[0, 0.5], cards=[card("1986", "THE INVESTIGATION", 0.15)])
shot("L74b", [74], pr(prop="clamp", phase="drop", dip=1.0), orb((0.0, 0, 0.06), 0.3, 20, 4, 45, az1=12), frac=[0.5, 1],
     labels=[lab("ice water", (0.0, -0.04, 0.07), 0.2)])
shot("L75", [75], pr(prop="clamp", phase="out", open=[[0, 0], [0.5, 1], [1, 1]]), orb((0.12, 0, 0.03), 0.25, -24, 30, 45, az1=-16),
     labels=[lab("stayed squashed", (0.12, -0.02, 0.03), 0.6)])
shot("L76", [76], pr(prop="compare", press=1.0, release=1.0), orb((0.07, 0, 0.005), 0.14, -30, 14, 50, az1=-20))
shot("L77", [77], pr(prop="report", open=[[0, 0], [0.6, 1], [1, 1]]), orb((0.0, 0.0, 0.02), 0.75, -10, 50, 35, az1=0, d1=0.22, el1=64, tgt1=(-0.01, 0.07, 0.02)),
     labels=[lab("design flawed", (0.07, 0.035, 0.03), 0.7)])
t3 = 1 / 3
shot("L78a", [78], jt(design="new", pressure=1.0), orb((0.0, 0, -0.2), 0.9, -10, 4, 40, az1=-2), frac=[0, t3],
     labels=[lab("third O-ring", (-0.03, -0.02, -0.2), 0.3)])
shot("L78b", [78], jt(design="new", pressure=1.0, gap=[[0, 0], [1, 0.0]]), orb((-0.04, 0, -0.32), 1.1, 14, 6, 40, az1=6), frac=[t3, 2 * t3],
     labels=[lab("extra lip", (-0.06, -0.02, -0.4), 0.2)])
shot("L78c", [78], jt(design="new", pressure=0.0), orb((0.38, 0, -0.26), 1.0, 40, 10, 40, az1=30), frac=[2 * t3, 1],
     labels=[lab("heaters", (0.43, -0.02, -0.26), 0.2)])
shot("L79", [79], pr(prop="calendar", flip=[[0, 0], [0.05, 0], [0.95, 32], [1, 32]]), orb((0, 0, 0), 1.5, -12, 4, 40, az1=-4),
     cards=[card("SEPTEMBER 1988", "RETURN TO FLIGHT", 0.85)])
h = dur(80) / 2
shot("L80a", [80], pad(time="dawn"), orb((0, 0, 26), 120, 40, 4, 30, az1=34), frac=[0, 0.5], cards=[card("1988 – 2011", "", 0.2)])
shot("L80b", [80], fl(met=met_run(30.0, h)), orb(STACK, 140, 60, -10, 30, az1=54), frac=[0.5, 1])
# the last shot ends exactly on the opening O-ring pose (the loop): it glides back to RING0
shot("L81", [81], pr(prop="oring", frost=[[0, 0], [0.6, 1.0], [1, 1.0]]),
     dict(pos=[-0.26, -0.18, 0.11], look=[0.3, 0.2, 0.0], lens=30, pos_to=RING0["pos"], look_to=RING0["look"]))

# ---------------------------------------------------------------- sound: real sounds, timed to the action
events = []


def ev(sid, t, kind, gain, dur_=None):
    e = {"shot": sid, "t": round(t, 3), "kind": kind, "gain": gain}
    if dur_:
        e["dur"] = round(dur_, 3)
    events.append(e)


def sec(sid):
    for s_ in S:
        if s_["id"] == sid:
            if s_.get("flash"):
                return s_["seconds"]
            f = s_.get("frac", [0, 1])
            return sum(dur(i) for i in s_["lines"]) * (f[1] - f[0])
    raise KeyError(sid)


for s_ in S:
    sid, ha = s_["id"], s_["hero_args"]
    st, d = ha["set"], sec(sid)
    if st == "pad" and ha.get("met") is None:
        ev(sid, 0.0, "wind", -36, d)                                   # cold sea breeze at the pad
        if ha.get("time") in ("night", "morning") and ha.get("ice"):
            ev(sid, 0.3 * d, "creak", -30, 1.4)                        # the tower's steel creaking in the cold
    if st == "pad" and ha.get("met") is not None:
        m0 = ha["met"][0][1]
        t_ign = max(0.0, -m0)
        ev(sid, t_ign, "rumble", -16, max(0.5, d - t_ign))           # booster ignition: the deep roar
    if st == "flight" and not ha.get("far"):
        ev(sid, 0.0, "rumble", -24, d)                                 # the climb, heard from the ground
        m0 = ha["met"][0][1]
        if 37.0 <= m0 < 64.0:
            ev(sid, 0.0, "wind", -22, d)                               # buffeting in the wind shear
    if st == "sea" and ha.get("mode") == "float":
        ev(sid, 0.0, "sea", -28, d)
    if st == "booster" and ha.get("mode") == "segments":
        ev(sid, 0.0, "motor", -32, d)                                  # the crane's hoist
    if st == "booster" and ha.get("mode") == "cut" and ha.get("burn"):
        ev(sid, 0.0, "rumble", -26, d)
    if st == "joint" and (ha.get("gas") or ha.get("flame")):
        g = ha.get("gas")
        ev(sid, 0.0, "hiss", -24, d)                                   # hot gas forced through the gap
    if st == "props" and ha.get("prop") == "phone" and ha.get("talk"):
        ev(sid, 0.0, "hum", -36, d)                                    # the line's faint hum
    if st == "props" and ha.get("prop") == "clamp" and ha.get("phase") == "drop" and isinstance(ha.get("dip"), list):
        ev(sid, 0.45 * d, "gurgle", -26, 0.8)                          # the clamp going into the water
ev("flash", 0.0, "rumble", -18, 0.7)
ev("L18", 0.1 * sec("L18"), "click", -26)
ev("L18", 0.5 * sec("L18"), "click", -28)
ev("L32b", 0.1 * sec("L32b"), "hiss", -40, 0.6 * sec("L32b"))       # the highlighter's soft stroke
ev("L40a", 0.3 * sec("L40a"), "click", -22)                           # the mute key
ev("L40b", 0.0, "motor", -30, sec("L40b"))                            # the fax feeding its page
ev("L75", 0.2 * sec("L75"), "click", -24)
ev("L77", 0.05 * sec("L77"), "click", -32)
ev("L67", 0.0, "roar", -12, 3.2)                                      # 73 s: the deep, muffled roar from far away
ev("L68", 0.0, "roar", -18, 3.5)
moods = {"CH0": "hook", "CH1": "design", "CH2": "joint", "CH3": "winter", "CH4": "pressure", "CH5": "dive80", "CH6": "learned"}
t67, t72, t73 = LINES[67]["start"], LINES[72]["start"], LINES[73]["start"]
mood_at = [[t67 - 0.3, "respect"], [t72 - 0.6, "silent"], [LINES[72]["end"] + 0.3, "respect"]]

cfg = {
    "title": "The Rubber Ring That Destroyed Challenger",
    "format": "landscape",
    "max_length": 600,
    "hero": {"script": "hero.py"},
    "render": {"eevee": {"use_raytracing": False, "shadow_ray_count": 1, "shadow_step_count": 4, "shadow_resolution_scale": 0.5}},
    "keep_frames": True,
    "caption_snap": True,
    "title_card": False,
    "title_card_long": {"line": 3, "kicker": "UNSEALED LAB", "title": "The Rubber Ring That Destroyed Challenger",
                        "sub": "STS-51-L, January 28, 1986", "hold": 2.4},
    "voice": {"name": "Charon", "kind": "long documentary video", "chapter_gap": 0.6, "group_gap": 0.5, "gap_max": 0.75},
    "sound": {"cut_whoosh": False, "reveal_fx": False, "label_ticks": False, "music": "doc", "moods": moods, "mood_at": mood_at,
              "music_under_db": 16, "lead": 0.0, "tail": 0.35, "end_fade": 0.25, "fade_out": 0.0, "events": events},
    "shots": S,
}
json.dump(cfg, open(os.path.join(HERE, "shots.json"), "w"), indent=1, ensure_ascii=False)
longest = max(((sec(s_["id"]), s_["id"]) for s_ in S if not s_.get("flash")))
print(f"shots.json: {len(S)} shots for {len(LINES)} lines; longest shot {longest[1]} {longest[0]:.2f} s")
