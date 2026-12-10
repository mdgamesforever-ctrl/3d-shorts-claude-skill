"""Writes projects/apollo13/shots.json - the storyboard of the long video (run: python make_shots.py).

Every script line gets its own camera angle; long lines are split with "frac" so no shot runs past ~5 s.  Timing comes
from the voice (out/apollo13/voice/lines.json).  Coordinates are metres in each set (see hero.py and set_*.py):
  tank    sphere centre at the origin, cut-away half toward -Y, floor at z = -0.62
  space   spacecraft along X (SM aft at -4.4, CM 0..3.2, LM to +9.2), bay 4 faces -Y
  shelf   factory floor z = 0, SM upright, bay 4 toward -Y, oxygen shelf at z ~ 4.8
  switch  can 16 mm across, base at z = 0, contacts at (3.5 mm, 0, 6.6 mm)
  cabin   panel face at y = 0 facing -Y, 1.1 x 0.72 m
  co2     work surface top z = 0
  map     Earth at the origin, Moon at x = 12 (not to scale)
  sea     capsule above (0, 0), sea level z = 0
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
LINES = json.load(open(os.path.join(HERE, "..", "..", "out", "apollo13", "voice", "lines.json")))["lines"]


def orb(tgt, d, az, el, lens=38, d1=None, az1=None, el1=None, tgt1=None, lens1=None, **kw):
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


def cam(pos, look, pos_to=None, look_to=None, lens=38, **kw):
    c = {"pos": pos, "look": look, "lens": lens}
    if pos_to:
        c["pos_to"] = pos_to
    if look_to:
        c["look_to"] = look_to
    c.update(kw)
    return c


def SHAKE(t, amp=0.01, decay=0.25, hz=12):
    return {"t": t, "amp": amp, "decay": decay, "hz": hz}


# ---- sets
def tank(**kw):   return dict({"set": "tank"}, **kw)
def space(**kw):  return dict({"set": "space"}, **kw)
def shelf(**kw):  return dict({"set": "shelf"}, **kw)
def sw(**kw):     return dict({"set": "switch"}, **kw)
def cabin(**kw):  return dict({"set": "cabin"}, **kw)
def co2(**kw):    return dict({"set": "co2"}, **kw)
def map_(**kw):   return dict({"set": "map"}, **kw)
def sea(**kw):    return dict({"set": "sea"}, **kw)


S = []


def shot(id_, lines, ha, camera, frac=None, **extra):
    s = {"id": id_, "lines": lines, "hero_args": ha, "camera": camera}
    if frac:
        s["frac"] = frac
    s.update(extra)
    S.append(s)


def card(text, sub="", t=0.15, pos="tl", **kw):
    return dict({"text": text, "sub": sub, "t": t, "pos": pos}, **kw)


def lab(text, t=0.5, **kw):
    return dict({"text": text, "t": t}, **kw)


# ---------------------------------------------------------------- recurring poses
TC = (0.0, 0.0, 0.0)                                  # tank centre
FILL = (0.004, -0.004, 0.22)                          # fill tube end in its sleeve
TOPFAN = (0.075, -0.02, 0.25)
THERMO = (0.07, -0.03, 0.185)
TOUCH = (0.0735, -0.0215, 0.263)
HEATER = (0.075, -0.02, -0.02)
BAY = (-2.35, -1.75, 0.0)                             # bay 4, just outside the skin
EARTH_FAR = [96, -7, 2.4]                             # Earth from ~200,000 miles: 2.4 deg across, behind the stack
LOOP_POS, LOOP_LOOK = [-0.4, -8.6, 1.9], [-2.3, -1.2, 0.05]          # flash-forward start pose = last frame
# the test lab: two tanks side by side for "tank one / tank two"
PAIR_C = (-0.43, 0.0, 0.0)

# ================================================================ CH0 COLD OPEN
S.append({"id": "flash", "flash": True, "seconds": 1.0, "lines": [],
          "hero_args": space(panel="burst", burst=0.18, earth_at=EARTH_FAR),
          "camera": cam(LOOP_POS, LOOP_LOOK, [-0.5, -8.2, 1.85], LOOP_LOOK, lens=30)})
shot("L00a", [0], space(panel="off", vent=1.0, earth_at=[92, -4, 2.4], moon_at=[-35, 6, 2.0]),
     orb((2.0, 0, 0), 34, -28, 10, 30, d1=30, az1=-22), frac=[0, 0.5],
     cards=[card("200,000 MILES", "FROM EARTH", 0.2)])
shot("L00b", [0], tank(cut="none", tire_=True, env="void", burst=0.78, stand=True),
     cam([0.55, -2.6, 0.15], [0.42, 0, -0.1], [0.5, -2.35, 0.2], lens=34), frac=[0.5, 1],
     labels=[lab("car tire", 0.5, part="tire")])
shot("L01", [1], space(panel="off", vent=1.0, earth_at=[110, -8, 2.4]), orb((0.5, 0, 0), 22, 32, 14, 32, az1=24, d1=19.5))
shot("L02a", [2], space(panel="off", vent=0.8, earth_at=[88, -12, 2.4]), cam([-6.0, -9.5, -1.5], [-2.3, -1.4, 0.0], [-5.0, -8.0, -1.0], lens=30),
     frac=[0, 0.45])
shot("L02b", [2], shelf(lift=[[0.0, 0.0], [0.45, 0.05]], drop=0.62), cam([1.6, -4.4, 5.6], [0.0, -1.35, 5.0], [1.3, -4.0, 5.5], lens=34,
     shake=SHAKE(0.62 * 3.0, 0.004)), frac=[0.45, 1], cards=[card("2 INCHES", "", 1.9, "tr")])
shot("L03", [3], space(earth_at=[200, -10, 2.4], moon_at=[78, -4, 9.0]), orb((1.5, 0, 0), 17, 155, 8, 30, az1=146, d1=15.5))

# ================================================================ CH1 THE TANK
shot("L04", [4], tank(cut="none"), orb((0, 0, -0.05), 2.1, -28, 14, 40, az1=-12), labels=[lab("oxygen tank number two", 0.4, anchor="tank")])
shot("L05", [5], space(panel="cut", earth_at=[100, -8, 2.4]), orb((-1.2, -0.6, 0.1), 11.5, -18, 12, 32, az1=-8),
     labels=[lab("service module", 0.5, part="sm_body"), lab("capsule", 1.6, part="cm"), lab("tank two", 2.6, anchor="o2_tank_2")])
shot("L06a", [6], tank(cut="half", lox=[[0.0, 0.05], [0.85, 0.82]]), orb((0.02, 0, -0.02), 1.75, -10, 8, 40, az1=4),
     frac=[0, 0.5], cards=[card("ABOUT 320 POUNDS", "OF LIQUID OXYGEN", 0.4)])
shot("L06b", [6], tank(cut="half", lox=0.82, bubbles=0.15), cam([0.16, -0.42, 0.22], [0.06, 0, 0.14], [0.12, -0.38, 0.2], lens=45),
     frac=[0.5, 1], cards=[card("COLDER THAN −300 °F", "", 0.3)])
shot("L07a", [7], space(panel="cut", earth_at=[100, -8, 2.4]), orb((-0.8, -0.8, 0.2), 7.5, -28, 14, 30, az1=-18), frac=[0, 0.42],
     flows=[{"path": "o2_to_cm", "color": "air", "radius": 0.05}], labels=[lab("air", 1.0, anchor="cm")])
shot("L07b", [7], space(panel="cut", earth_at=[100, -8, 2.4]), cam([0.6, -5.6, 1.4], [-1.4, -1.4, 0.3], [0.2, -5.2, 1.2], lens=30), frac=[0.42, 1],
     flows=[{"path": "o2_to_cells", "color": "air", "radius": 0.04}, {"path": "power", "color": "electric", "radius": 0.04, "delay": 0.8},
            {"path": "water", "color": "#5fb4ff", "radius": 0.035, "delay": 1.4}],
     labels=[lab("fuel cells", 0.5, part="fuel_cells")])
shot("L08a", [8], tank(cut="half", lox=0.62, heat=[[0, 70], [0.6, 380]]), orb((0.05, 0, 0.0), 1.15, 12, 6, 42, az1=22),
     frac=[0, 0.48], flows=[{"path": "heat", "color": "heat", "radius": 0.006}], labels=[lab("heater", 0.4, part="heater")])
shot("L08b", [8], tank(cut="half", lox=0.62, fans=[[0.1, 0], [0.5, 1]]), cam([0.17, -0.26, 0.31], list(TOPFAN), [0.15, -0.22, 0.29], lens=48),
     frac=[0.48, 1], labels=[lab("fans", 0.4, part="fans")])
shot("L09", [9], tank(cut="half", lox=0.62), cam([0.02, -0.22, 0.24], list(THERMO), [0.05, -0.19, 0.22], lens=50),
     labels=[lab("thermostat switch", 0.3, part="thermostat")])
shot("L10a", [10], tank(cut="half", lox=0.62, heat=[[0, 200], [1, 420]]), orb((0.05, 0, 0.05), 0.95, -24, 10, 42, az1=-34), frac=[0, 0.5],
     cards=[card("60 °F", "INSIDE THE TANK", 0.2, count=[60, 80, 0.4, 2.8], fmt="{} °F")])
shot("L10b", [10], sw(volts=28, snap=0.35), cam([0.012, -0.045, 0.014], [0.001, 0, 0.0062], [0.016, -0.04, 0.013], lens=60), frac=[0.5, 1],
     labels=[lab("switch", 0.4, anchor="switch")])
shot("L11", [11], sw(volts=28, snap=None), cam([-0.03, -0.05, 0.04], [0.0, 0, 0.009], [-0.02, -0.04, 0.03], lens=55))

# ================================================================ CH2 TWO INCHES
shot("L12a", [12], shelf(lift=0.0), cam([6.5, -11.5, 4.2], [0.0, -0.8, 4.4], [5.4, -10.4, 4.6], lens=30), frac=[0, 0.45],
     cards=[card("OCTOBER 1968", "", 0.2)])
shot("L12b", [12], shelf(lift=[[0.5, 0.0], [1.0, 0.012]]), cam([-2.2, -5.6, 6.6], [0.0, -1.3, 5.4], [-1.9, -5.0, 6.4], lens=32), frac=[0.45, 1],
     cards=[card("BUILT FOR APOLLO 10", "", 0.3)], labels=[lab("shelf", 0.6, anchor="shelf")])
shot("L13a", [13], shelf(lift=[[0.15, 0.0], [0.9, 0.05]]), cam([2.4, -4.6, 6.2], [0.0, -1.35, 5.1], [2.2, -4.3, 6.0], lens=34),
     frac=[0, 0.55])
shot("L13b", [13], shelf(lift=0.05, drop=0.3), cam([0.9, -3.1, 5.25], [0.0, -1.45, 5.05], lens=38, shake=SHAKE(0.3 * 2.4, 0.006)),
     frac=[0.55, 1], cards=[card("ABOUT 2 INCHES", "", 0.75, "tr")])
shot("L14", [14], tank(cut="none"), orb((0, 0, 0.05), 1.6, 36, 18, 44, az1=52))
shot("L15", [15], tank(cut="half", fill=[[0.30, 0.0], [0.36, 1.0]]), cam([0.11, -0.2, 0.27], list(FILL), [0.08, -0.17, 0.26], lens=50,
     shake=SHAKE(0.3 * 5.2, 0.002, 0.2)), labels=[lab("fill tube", 0.4, part="fill_tube")])
shot("L16a", [16], tank(cut="none", fill=1.0), orb((0, 0, 0.0), 1.9, -50, 6, 40, az1=-38), frac=[0, 0.45])
shot("L16b", [16], shelf(install=[[0.0, 0.9], [0.85, 0.0]]), cam([-3.0, -7.6, 6.8], [0.0, -1.2, 5.0], [-2.6, -7.0, 6.4], lens=30),
     frac=[0.45, 1], cards=[card("APOLLO 13", "", 0.4)])

# ================================================================ CH3 THE WRONG VOLTAGE
shot("L17a", [17], tank(cut="half", lox=0.6, supplies=True), orb((-0.3, 0.0, -0.1), 3.0, -14, 10, 32, az1=-24), frac=[0, 0.5],
     flows=[{"path": "p28", "color": "electric", "radius": 0.012}], labels=[lab("spacecraft's own power", 0.5, anchor="p28")])
shot("L17b", [17], tank(cut="half", lox=0.6, supplies=True, heat=[[0, 70], [1, 300]]), cam([0.2, -0.3, 0.1], list(HEATER), [0.18, -0.27, 0.05], lens=45),
     frac=[0.5, 1], flows=[{"path": "p28", "color": "electric", "radius": 0.004}], cards=[card("28 VOLTS", "", 0.4)])
shot("L18a", [18], tank(cut="half", lox=0.6, supplies=True), orb((0.4, 0.0, -0.1), 3.0, 20, 8, 32, az1=30), frac=[0, 0.42],
     labels=[lab("ground equipment", 0.6, anchor="p65")])
shot("L18b", [18], tank(cut="half", lox=0.6, supplies=True, heat=[[0, 70], [1, 450]]), orb((0.5, 0, 0.05), 2.4, 38, 14, 34, az1=46),
     frac=[0.42, 1], flows=[{"path": "p65", "color": "electric", "radius": 0.012}], cards=[card("65 VOLTS", "", 0.3, "tr")])
shot("L19", [19], tank(cut="half", lox=0.5, heat=[[0, 300], [1, 520]], supplies=True), cam([-0.02, -0.25, -0.05], list(HEATER), [0.01, -0.22, -0.06], lens=46),
     flows=[{"path": "p65", "color": "electric", "radius": 0.004}], labels=[lab("heaters", 0.4, part="heater")])
shot("L20", [20], sw(volts=28, snap=None), cam([0.04, -0.035, 0.05], [0.0, 0.0, 0.01], [0.03, -0.03, 0.04], lens=50))
shot("L21", [21], tank(cut="half", lox=0.6), cam([0.13, -0.2, 0.22], list(THERMO), [0.11, -0.18, 0.2], lens=50),
     labels=[lab("switches", 0.3, part="thermostat")], cards=[card("BUILT FOR 28 VOLTS", "", 0.6, "tr")])

# ================================================================ CH4 THE TEST
shot("L22a", [22], cabin(panel="cm", lights=[[0.0, 0.3], [0.5, 1.0]], gauges={"bus_volts": [[0.1, 0], [0.6, 28.2]], "o2_press": 880}),
     cam([-0.45, -1.7, 0.75], [-0.1, 0, 0.36], [-0.36, -1.58, 0.72], lens=30), frac=[0, 0.45],
     cards=[card("MARCH 1970", "", 0.2)])
shot("L22b", [22], cabin(panel="cm", lights=1.0, gauges={"o2_press": [[0, 880], [1, 905]], "bus_volts": 28.2, "fc_flow": 0.6}),
     cam([-0.1, -1.4, 0.55], [0.0, 0, 0.38], [0.05, -1.25, 0.52], lens=34), frac=[0.45, 1], cards=[card("PRACTICE COUNTDOWN", "", 0.2)])
shot("L23a", [23], tank(cut="half", pair=True, lox=[[0, 0.02], [1, 0.9]], lox1=[[0, 0.02], [1, 0.9]]), orb(PAIR_C, 3.3, -6, 10, 32, az1=4),
     frac=[0, 0.5])
shot("L23b", [23], tank(cut="half", pair=True, lox=0.9, lox1=0.9), orb(PAIR_C, 3.0, 10, 16, 32, az1=18), frac=[0.5, 1],
     flows=[{"path": "gox_in", "color": "air", "radius": 0.008}])
shot("L24", [24], tank(cut="half", pair=True, lox=0.9, lox1=[[0.05, 0.9], [0.55, 0.06]]), orb(PAIR_C, 2.8, -16, 6, 32, az1=-8),
     labels=[lab("tank one", 0.3, anchor="tank1"), lab("tank two", 2.0, anchor="tank2")])
shot("L25a", [25], tank(cut="half", lox=0.88, fill=1.0), cam([0.05, -0.62, 0.42], [0.0, 0, 0.22], [0.08, -0.55, 0.4], lens=40), frac=[0, 0.5],
     flows=[{"path": "gox_in", "color": "air", "radius": 0.006}])
shot("L25b", [25], tank(cut="half", lox=0.88, fill=1.0), cam([-0.14, -0.4, 0.36], [-0.02, 0, 0.27], [-0.11, -0.36, 0.35], lens=42),
     frac=[0.5, 1], flows=[{"path": "leak", "color": "air", "radius": 0.005}], labels=[lab("fill tube", 0.3, part="fill_tube")])
shot("L26a", [26], tank(cut="half", lox=0.85, fill=1.0, supplies=True), orb((0.4, 0, -0.1), 2.8, 24, 8, 32, az1=16), frac=[0, 0.45],
     flows=[{"path": "p65", "color": "electric", "radius": 0.012, "delay": 0.4}])
shot("L26b", [26], tank(cut="half", lox=0.85, fill=1.0, heat=[[0, 200], [0.6, 700]], bubbles=[[0.1, 0], [0.8, 1]]),
     cam([0.2, -0.46, 0.0], [0.07, 0, -0.03], [0.17, -0.42, -0.01], lens=42), frac=[0.45, 1], labels=[lab("heater", 0.3, part="heater")])
shot("L27", [27], tank(cut="half", lox=[[0, 0.8], [1, 0.32]], fill=1.0, heat=750, bubbles=1.0), orb((0.02, 0, -0.05), 1.7, -20, 12, 40, az1=-6),
     cards=[card("0 HOURS", "", 0.2, count=[0, 8, 0.3, 2.4], fmt="{} HOURS")])
shot("L28a", [28], tank(cut="half", lox=0.25, fill=1.0, heat=760, bubbles=0.6), orb((0.07, 0, 0.12), 0.9, 34, 12, 44, az1=24), frac=[0, 0.45],
     cards=[card("40 °F", "INSIDE THE TANK", 0.1, count=[40, 85, 0.2, 2.2], fmt="{} °F")])
shot("L28b", [28], sw(volts=65, snap=0.78), cam([0.014, -0.044, 0.016], [0.001, 0, 0.0062], [0.012, -0.04, 0.015], lens=60), frac=[0.45, 1])
shot("L29a", [29], sw(volts=65, snap=0.08), cam([0.009, -0.028, 0.01], [0.0035, 0, 0.0066], [0.008, -0.025, 0.0095], lens=70), frac=[0, 0.5],
     cards=[card("65 VOLTS", "", 0.2, "tr")])
shot("L29b", [29], sw(volts=65, snap=-0.5), cam([-0.004, -0.024, 0.012], [0.0035, 0, 0.0066], [-0.002, -0.021, 0.011], lens=70), frac=[0.5, 1],
     labels=[lab("welds them shut", 0.4, anchor="contacts")])
shot("L30", [30], tank(cut="half", lox=0.15, fill=1.0, heat=980, bubbles=0.3), orb((0.06, 0, 0.0), 1.0, -36, 8, 42, az1=-44),
     labels=[lab("heater", 0.3, part="heater")])
shot("L31", [31], tank(cut="half", lox=0.03, fill=1.0, heat=[[0, 400], [1, 1000]], burn=[[0, 0.1], [1, 0.4]]),
     cam([0.26, -0.36, 0.02], list(HEATER), [0.22, -0.31, 0.0], lens=44),
     cards=[card("80 °F", "INSIDE THE TANK", 0.1, count=[80, 1000, 0.2, 3.4], fmt="{:,} °F")])
shot("L32a", [32], tank(cut="none", gauge_at=[0.72, -0.35, -0.05], gauge_temp=1000), orb((0.3, -0.1, -0.15), 2.4, -30, 6, 36, az1=-20),
     frac=[0, 0.4])
shot("L32b", [32], tank(cut="none", gauge_at=[0.72, -0.35, -0.05], gauge_temp=[[0, 70], [0.25, 1000]]), cam([0.62, -1.15, 0.08], [0.72, -0.35, -0.05], [0.66, -1.0, 0.05], lens=46),
     frac=[0.4, 1], labels=[lab("temperature recorder", 0.4, anchor="gauge")],
     cards=[card("80 °F", "INSIDE THE TANK", 0.1, "tr", count=[80, 1000, 0.6, 3.0], fmt="{:,} °F")])
shot("L33a", [33], tank(cut="half", lox=0.03, heat=900, burn=[[0, 0.3], [1, 0.75]]), cam([0.12, -0.17, 0.27], [0.07, -0.02, 0.24], [0.1, -0.15, 0.26], lens=50),
     frac=[0, 0.5], labels=[lab("Teflon insulation", 0.3, part="wires")])
shot("L33b", [33], tank(cut="half", lox=0.03, heat=700, burn=[[0, 0.75], [1, 1.0]]), cam([0.06, -0.1, 0.2], [0.076, -0.0215, 0.17], [0.07, -0.09, 0.19], lens=60),
     frac=[0.5, 1], labels=[lab("bare metal", 0.5, part="wires")])
shot("L34", [34], tank(cut="half", lox=[[0, 0.05], [1, 0.85]], fill=1.0, burn=1.0), orb((0.02, 0, 0.0), 1.6, 18, 16, 40, az1=30),
     cards=[card("READY TO FLY", "", 1.6, "tr")])

# ================================================================ CH5 FIFTY-FIVE HOURS
shot("L35a", [35], space(earth_at=[120, -18, 14.0]), orb((2.0, 0, 0), 26, -48, 4, 32, az1=-40, d1=24), frac=[0, 0.5],
     cards=[card("APRIL 11, 1970", "", 0.2)])
shot("L35b", [35], space(earth_at=[40, 8, 30.0], moon_at=[200, -6, 3.0]), orb((2.0, 0, 0), 18, 120, -8, 32, az1=132), frac=[0.5, 1])
shot("L36", [36], space(roll=3.0, moon_at=[60, 4, 3.4], earth_at=[220, -6, 3.0]), orb((2.0, 0, 0), 20, 25, 10, 32, az1=30))
shot("L37a", [37], space(earth_at=[96, -7, 2.6]), orb((-2.3, 0, 0), 12, -40, 12, 34, az1=-30, d1=10.5), frac=[0, 0.42],
     cards=[card("55 H 54 MIN", "AFTER LAUNCH", 0.3)])
shot("L37b", [37], cabin(panel="cm", fans=0.62), cam([0.22, -0.62, 0.62], [0.27, 0, 0.6], [0.24, -0.5, 0.62], lens=40), frac=[0.42, 1],
     labels=[lab("stir the oxygen tanks", 0.3, anchor="fan_switch")])
shot("L38", [38], tank(cut="half", lox=0.55, burn=1.0, fill=1.0, env="void", fans=[[0.15, 0], [0.55, 1]]),
     cam([0.18, -0.26, 0.28], list(TOPFAN), [0.16, -0.23, 0.27], lens=48), labels=[lab("fans", 0.4, part="fans")])
shot("L39", [39], tank(cut="half", lox=0.55, burn=1.0, fill=1.0, env="void", fans=1.0, touch=[[0.25, 0], [0.7, 1]]),
     cam([0.085, -0.075, 0.275], list(TOUCH), [0.082, -0.068, 0.272], lens=60), labels=[lab("two damaged wires", 0.2, part="wires")])
shot("L40a", [40], tank(cut="half", lox=0.55, burn=1.0, fill=1.0, env="void", fans=1.0, touch=1.0, spark=0.2),
     cam([0.06, -0.08, 0.27], list(TOUCH), [0.064, -0.074, 0.27], lens=60), frac=[0, 0.4])
shot("L40b", [40], tank(cut="half", lox=0.55, burn=1.0, fill=1.0, env="void", fans=1.0, touch=1.0, spark=-5.0, fire=[[0, 0.05], [1, 0.8]]),
     cam([0.2, -0.3, 0.3], [0.07, -0.02, 0.2], [0.17, -0.26, 0.29], lens=44), frac=[0.4, 1])
shot("L41", [41], tank(cut="half", lox=0.55, burn=1.0, fill=1.0, env="void", touch=1.0, spark=-5.0, fire=1.0, burst=0.62),
     orb((0.0, 0, 0.1), 1.9, -16, 12, 38, az1=-8, d1=1.75, shake=SHAKE(0.62 * 3.4 + 0.8, 0.008)),
     cards=[card("887 PSI", "TANK PRESSURE", 0.1, "tr", count=[887, 1008, 0.2, 2.0], fmt="{:,} PSI")])
shot("L42a", [42], space(panel="burst", burst=0.12, earth_at=[96, -7, 2.4]), cam([-6.5, -11.0, 2.6], [-2.4, -1.5, 0.0], [-6.2, -10.4, 2.5], lens=30),
     frac=[0, 0.5])
shot("L42b", [42], space(panel="off", vent=1.0), cam([-1.2, -5.3, 0.4], [-2.45, -1.4, -0.3], [-1.4, -4.9, 0.3], lens=32), frac=[0.5, 1],
     labels=[lab("tank one", 0.4, anchor="o2_tank_1")])
shot("L43", [43], cabin(panel="cm", shake=0.12, alarms={"MASTER ALARM": 0.3, "MAIN BUS B UNDERVOLT": 0.32, "FC 3": 0.45, "CRYO PRESS": 0.55},
                        gauges={"o2_press": [[0.1, 905], [0.3, 0]]}),
     cam([-0.32, -0.95, 0.62], [-0.3, 0, 0.55], [-0.3, -0.88, 0.6], lens=32))
shot("L44", [44], space(panel="off", vent=1.0, earth_at=[60, -10, 2.4]), orb((-1.0, 0, 0), 30, 6, -6, 30, az1=12, d1=27))

# ================================================================ CH6 A DYING SHIP
shot("L45", [45], space(panel="off", vent=1.0, show=["sm", "cm"]), cam([-4.6, -7.4, -1.6], [-2.3, -1.6, 0.0], [-4.2, -7.0, -1.5], lens=30),
     labels=[lab("oxygen tanks", 0.3, anchor="o2_tank_2")])
shot("L46a", [46], space(panel="off", vent=0.7), cam([0.6, -6.8, 1.9], [-1.3, -1.3, 0.2], [0.3, -6.3, 1.8], lens=30), frac=[0, 0.5],
     labels=[lab("fuel cells", 0.2, part="fuel_cells")])
shot("L46b", [46], cabin(panel="cm", alarms={"MASTER ALARM": 0.0, "MAIN BUS B UNDERVOLT": 0.0, "FC 1": 0.25, "FC 3": 0.0, "FC 2": 0.55,
                                              "MAIN BUS A UNDERVOLT": 0.7},
                         gauges={"fc_flow": [[0.1, 0.7], [0.7, 0.0]], "bus_volts": [[0.3, 26], [0.95, 3]], "o2_press": 0}),
     cam([0.25, -0.95, 0.4], [0.12, 0, 0.32], [0.2, -0.85, 0.4], lens=34), frac=[0.5, 1], labels=[lab("main power", 0.6, anchor="bus_volts")])
shot("L47a", [47], space(panel="off", vent=0.5, earth_at=[140, -10, 2.6]), orb((1.2, 0, 0), 8.2, 40, 16, 34, az1=52), frac=[0, 0.48],
     labels=[lab("capsule", 0.3, part="cm")])
shot("L47b", [47], cabin(panel="cm", lights=0.7, alarms={"MAIN BUS B UNDERVOLT": 0.0}, gauges={"bus_volts": [[0, 3], [0.5, 25.5]], "o2_press": 0, "fc_flow": 0}),
     cam([0.42, -0.6, 0.38], [0.4, 0, 0.3], [0.4, -0.52, 0.36], lens=40), frac=[0.48, 1], labels=[lab("batteries", 0.5, anchor="bus_volts")])
shot("L48", [48], cabin(panel="cm", lights=[[0.05, 1.0], [0.9, 0.04]], gauges={"bus_volts": [[0.6, 25.5], [0.9, 0]], "o2_press": 0, "fc_flow": 0}),
     cam([0.05, -1.45, 0.5], [0.0, 0, 0.38], [0.0, -1.3, 0.48], lens=32))

# ================================================================ CH7 THE LIFEBOAT
shot("L49a", [49], space(panel="off", vent=0.3, earth_at=[100, -8, 2.6]), orb((5.0, 0, 0), 15, -38, 12, 30, az1=-26), frac=[0, 0.5],
     labels=[lab("lunar module", 0.5, part="lm")])
shot("L49b", [49], space(panel="off", vent=0.2, moon_at=[80, 10, 4.0]), orb((6.5, 0, 0), 9.5, 50, 6, 32, az1=40), frac=[0.5, 1],
     cards=[card("AQUARIUS", "", 0.3)])
shot("L50", [50], cabin(panel="lm", lights=[[0.1, 0.0], [0.7, 1.0]], gauges={"co2": 1.0, "cabin_temp": 66, "water": 85}),
     cam([0.1, -1.2, 0.5], [0.1, 0, 0.4], [0.12, -1.1, 0.48], lens=34))
shot("L51a", [51], cabin(panel="lm", gauges={"water": [[0, 85], [1, 76]], "co2": 1.5, "cabin_temp": 64}),
     cam([0.45, -0.75, 0.35], [0.36, 0, 0.3], [0.42, -0.68, 0.34], lens=38), frac=[0, 0.5], cards=[card("2 PEOPLE", "2 DAYS", 0.2)])
shot("L51b", [51], cabin(panel="lm", gauges={"water": [[0, 76], [1, 60]], "co2": 2.5, "cabin_temp": 62}),
     cam([-0.2, -0.9, 0.55], [0.0, 0, 0.45], [-0.15, -0.82, 0.52], lens=36), frac=[0.5, 1], cards=[card("3 PEOPLE", "4 DAYS", 0.2)])
shot("L52a", [52], cabin(panel="lm", lights=[[0.0, 1.0], [0.85, 0.15]], gauges={"cabin_temp": [[0.2, 62], [1, 50]], "co2": 3.0, "water": 60}),
     cam([0.25, -1.3, 0.5], [0.25, 0, 0.4], [0.2, -1.2, 0.48], lens=32), frac=[0, 0.5])
shot("L52b", [52], cabin(panel="lm", lights=0.15, frost=[[0.0, 0.1], [1.0, 0.9]], gauges={"cabin_temp": [[0, 50], [1, 38]], "co2": 3.2}),
     cam([0.62, -0.75, 0.5], [0.72, 0, 0.44], [0.64, -0.68, 0.48], lens=36), frac=[0.5, 1],
     cards=[card("50 °F", "CABIN", 0.1, "tr", count=[50, 38, 0.2, 2.2], fmt="{} °F")])
shot("L53", [53], cabin(panel="lm", lights=0.2, frost=0.9, water=True, gauges={"water": 45, "co2": 3.4, "cabin_temp": 38}),
     cam([-0.25, -0.55, 0.45], [-0.05, -0.25, 0.42], [-0.22, -0.5, 0.44], lens=42))
shot("L54a", [54], map_(draw=[[0.0, 0.0], [1.0, 0.44]]), cam([5.0, -12.5, 11.0], [6.0, 0, 0], [5.5, -11.5, 10.0], lens=30), frac=[0, 0.45],
     cards=[card("NOT TO SCALE", "", 0.1, "br")])
shot("L54b", [54], map_(draw=[[0.0, 0.44], [1.0, 1.0]]), cam([9.0, -9.0, 12.0], [7.0, 0, 0], [8.0, -8.5, 12.5], lens=30), frac=[0.45, 1],
     cards=[card("NOT TO SCALE", "", 0.0, "br")], labels=[lab("Moon", 0.2, part="moon"), lab("Earth", 1.6, part="earth")])
shot("L55a", [55], map_(draw=1.0), cam([12.0, -3.6, 1.2], [12.0, 0, 0], [13.2, -3.2, 1.0], lens=34), frac=[0, 0.42],
     labels=[lab("behind the Moon", 0.3, anchor="far_side")])
shot("L55b", [55], space(panel="off", vent=0.1, moon_at=[90, -32, 60.0], earth_at=[100, 22, 1.8]), orb((2.5, 0, 0), 22, -6, 14, 30, az1=4),
     frac=[0.42, 1], cards=[card("248,655 MILES", "FROM EARTH", 0.3, count=[240000, 248655, 0.3, 3.0], fmt="{:,} MILES")])

# ================================================================ CH8 SQUARE AND ROUND
shot("L56a", [56], cabin(panel="lm", lights=0.2, frost=0.8, gauges={"co2": 3.5, "cabin_temp": 38}),
     cam([-0.3, -1.25, 0.6], [0.05, 0, 0.42], [-0.22, -1.12, 0.58], lens=32), frac=[0, 0.4])
shot("L56b", [56], cabin(panel="lm", lights=0.2, frost=0.8, gauges={"co2": [[0.0, 3.5], [1.0, 9.5]], "cabin_temp": 38}),
     cam([0.15, -0.55, 0.5], [0.12, 0, 0.42], [0.13, -0.45, 0.46], lens=42), frac=[0.4, 1], labels=[lab("carbon dioxide", 0.3, anchor="co2")])
shot("L57a", [57], co2(show=["lm_cart"], cut=True, front=[[0.0, 0.2], [1.0, 0.45]]), cam([-0.15, -0.65, 0.28], [-0.22, 0, 0.12], [-0.2, -0.55, 0.24], lens=42),
     frac=[0, 0.45], labels=[lab("filters", 0.3, part="lm_cart")])
shot("L57b", [57], co2(show=["lm_cart"], cut=True, front=[[0.0, 0.45], [1.0, 0.9]]), cam([-0.42, -0.36, 0.2], [-0.22, 0, 0.1], [-0.38, -0.3, 0.18], lens=46),
     frac=[0.45, 1], cards=[card("SIZED FOR 2 PEOPLE", "", 0.2, "tr")])
shot("L58", [58], co2(show=["spares"], spares=4), orb((-0.13, 0.22, 0.12), 1.3, -20, 22, 38, az1=-8), labels=[lab("spare filters", 0.3, part="spares")])
shot("L59", [59], co2(show=["cm_cart", "socket", "lm_cart"], try_fit=0.15), cam([0.55, -0.85, 0.45], [0.1, 0.02, 0.18], [0.5, -0.78, 0.42], lens=40),
     labels=[lab("square", 0.3, part="cm_cart"), lab("round", 1.6, anchor="socket")])
shot("L60a", [60], co2(show=["kit"], kit=0.15), orb((0.05, 0, 0.12), 1.4, 18, 24, 36, az1=6), frac=[0, 0.4],
     cards=[card("ON THE GROUND", "", 0.2)])
shot("L60b", [60], co2(show=["kit"], kit=-1.0), orb((0.05, 0, 0.12), 1.2, -24, 20, 38, az1=-34), frac=[0.4, 1],
     labels=[lab("plastic bags", 0.2, part="bag"), lab("cardboard", 1.0, part="cardboard"), lab("hoses", 1.8, part="hose"),
             lab("tape", 2.6, part="tape")])
shot("L61", [61], co2(show=["kit"], build=[[0.05, 0.0], [0.95, 3.0]]), orb((0.0, 0, 0.15), 1.1, 30, 22, 38, az1=18),
     cards=[card("STEP 1", "", 0.1, "tr", count=[1, 3, 0.3, 3.4], fmt="STEP {}")])
shot("L62a", [62], co2(show=["kit"], build=[[0.0, 3.0], [0.6, 4.0]]), orb((0.05, 0, 0.18), 1.05, -30, 16, 38, az1=-20), frac=[0, 0.5],
     labels=[lab("adapter", 1.2, part="bag")])
shot("L62b", [62], cabin(panel="lm", lights=0.2, frost=0.8, gauges={"co2": [[0.1, 15.0], [1.0, 6.0]], "cabin_temp": 40}),
     cam([0.18, -0.4, 0.46], [0.12, 0, 0.42], [0.16, -0.34, 0.44], lens=45), frac=[0.5, 1], labels=[lab("carbon dioxide", 0.2, anchor="co2")])

# ================================================================ CH9 HOME
shot("L63a", [63], cabin(panel="cm", lights=[[0.15, 0.0], [0.9, 1.0]], condense=[[0.0, 0.3], [1.0, 1.0]], frost=0.6,
                         gauges={"bus_volts": [[0.2, 0], [0.7, 27]]}), cam([0.0, -1.0, 0.46], [0.0, 0, 0.38], [0.0, -0.9, 0.45], lens=34), frac=[0, 0.5])
shot("L63b", [63], space(panel="off", earth_at=[95, -8, 16.0]), orb((1.0, 0, 0), 24, -20, 6, 30, az1=-10), frac=[0.5, 1],
     cards=[card("NEAR EARTH", "", 0.2)])
shot("L64a", [64], space(panel="off", sep_sm=[[0.1, 0.0], [1.0, 9.0]], earth_at=[100, -18, 18.0]), cam([3.4, -1.6, 1.6], [-3.0, -0.6, 0.0], [3.6, -1.7, 1.7], lens=34),
     frac=[0, 0.45])
shot("L64b", [64], space(panel="off", sep_sm=[[0.0, 9.0], [1.0, 16.0]], earth_at=[100, -18, 18.0]), cam([2.0, -3.2, 1.0], [-11.0, -1.4, 0.0], [2.1, -3.0, 1.0], lens=44),
     frac=[0.45, 1], labels=[lab("a whole side panel missing", 0.5, anchor="bay4")])
shot("L65", [65], space(show=["cm", "lm"], sep_lm=[[0.1, 0.0], [1.0, 7.0]], earth_at=[80, -25, 26.0]), orb((3.5, 0, 0), 15, -58, 8, 30, az1=-48),
     labels=[lab("Aquarius", 0.4, part="lm")])
shot("L66a", [66], space(show=["cm"], glow=[[0, 0.3], [1, 1.0]], earth_at=[100, -85, 60.0]), cam([2.6, -10.5, 2.2], [1.6, 0, 0.0], [2.2, -9.6, 1.9], lens=32),
     frac=[0, 0.5], cards=[card("APRIL 17, 1970", "", 0.1)])
shot("L66b", [66], sea(open_=[[0.0, 0.25], [0.8, 1.0]], alt=[[0, 420], [1, 400]]), cam([60, -110, 380], [0, 0, 440], [55, -100, 382], lens=32),
     frac=[0.5, 1])
shot("L67", [67], sea(splash=0.25), cam([14, -32, 4.0], [0, 0, 2.5], [13, -30, 3.8], lens=36))

# ================================================================ CH10 THE CHAIN
shot("L68", [68], tank(cut="half", lox=0.0, burn=1.0, fill=1.0, env="void"), orb((0.03, 0, 0.0), 1.7, -40, 14, 38, az1=-24))
shot("L69a", [69], shelf(lift=0.05, drop=0.25), cam([1.0, -3.3, 5.3], [0.0, -1.45, 5.05], lens=38, shake=SHAKE(0.25 * 1.66, 0.006)), frac=[0, 0.2])
shot("L69b", [69], tank(cut="half", fill=1.0), cam([0.1, -0.19, 0.26], list(FILL), lens=52), frac=[0.2, 0.4], labels=[lab("a loose tube", 0.15, part="fill_tube")])
shot("L69c", [69], sw(volts=28, snap=None), cam([0.025, -0.04, 0.03], [0.0, 0.0, 0.009], lens=55), frac=[0.4, 0.6])
shot("L69d", [69], tank(cut="none", gauge_at=[0.72, -0.35, -0.05], gauge_temp=1000), cam([0.6, -1.1, 0.1], [0.72, -0.35, -0.05], lens=46), frac=[0.6, 0.8])
shot("L69e", [69], tank(cut="half", lox=0.1, heat=950, burn=0.6), cam([0.22, -0.3, 0.0], list(HEATER), lens=44), frac=[0.8, 1])
shot("L70", [70], space(panel="off", vent=1.0, earth_at=[100, -8, 2.4]), orb((0.5, 0, 0), 20, -20, 6, 30, d1=26, az1=-26))
shot("L71", [71], tank(cut="half", pair=True, lox=0.0, lox1=0.0, burn=1.0, fill=1.0), orb(PAIR_C, 3.0, 26, 18, 32, az1=14),
     cards=[card("APOLLO 13 REVIEW BOARD", "AN UNUSUAL COMBINATION OF MISTAKES", 0.2)])
shot("L72a", [72], tank(cut="half", lox=0.6, remove=[[0.2, 0.0], [0.85, 1.0]]), orb((0.05, 0, 0.05), 1.5, -10, 10, 40, az1=-20), frac=[0, 0.5],
     labels=[lab("no thermostat switches", 0.3, part="heater_tube"), lab("no stirring fans", 1.6, part="probe")])
shot("L72b", [72], tank(three=True), orb((0.4, 0, -0.1), 4.2, -16, 12, 30, az1=-6), frac=[0.5, 1],
     labels=[lab("a third tank", 0.3, anchor="tank3"), lab("an extra battery", 1.6, anchor="battery")])
shot("L73", [73], space(panel="off", moon_at=[95, -30, 48.0]), orb((2.5, 0, 0), 24, 30, 16, 30, az1=36))
shot("L74a", [74], co2(show=["adapter"]), orb((0.05, 0, 0.18), 1.0, 40, 18, 40, az1=26), frac=[0, 0.5])
shot("L74b", [74], shelf(lift=0.05, drop=0.45), cam([1.4, -3.9, 5.5], [0.0, -1.4, 5.05], lens=36, shake=SHAKE(0.45 * 3.0, 0.006)), frac=[0.5, 1])
# the last shot glides INTO the flash-forward's first pose: same set, same Earth, panel still on, so the video loops
shot("L75", [75], space(earth_at=EARTH_FAR), cam([2.2, -11.6, 2.9], LOOP_LOOK, LOOP_POS, LOOP_LOOK, lens=30))

# ---- close-ups inside the tank: keep enough of the surroundings in frame to read what the part is
def _widen(c, dmin, k):
    import math as _m
    for pk, lk in (("pos", "look"), ("pos_to", "look_to")):
        if pk not in c:
            continue
        lo = c.get(lk) or c["look"]
        v = [c[pk][i] - lo[i] for i in range(3)]
        d = _m.sqrt(sum(x * x for x in v))
        if d < dmin:
            f = max(dmin, d * k) / d
            c[pk] = [round(lo[i] + v[i] * f, 4) for i in range(3)]
    c["lens"] = min(c.get("lens", 38), 46)
    if "lens_to" in c:
        c["lens_to"] = min(c["lens_to"], 46)


for _s in S:
    st = _s["hero_args"]["set"]
    if st == "tank":
        _widen(_s["camera"], 0.5, 1.9)


# ================================================================ sound (real, subtle; nothing outside the hull in vacuum)
events = []


def ev(sid, t, kind, gain, dur=None):
    e = {"shot": sid, "t": t, "kind": kind, "gain": gain}
    if dur:
        e["dur"] = dur
    events.append(e)


# switch clicks: the bimetal disc snapping and the fan toggles
ev("L10b", 0.35 * 3.3, "click", -16)
ev("L28b", 0.78 * 3.0, "click", -16)
ev("L29a", 0.08 * 2.6, "click", -18)
ev("L29a", 0.1 * 2.6, "crackle", -20, 0.35)
for k in range(2):
    ev("L37b", 0.62 * 4.9 + 0.25 * k, "click", -14)
# lox boiling in the test
ev("L26b", 0.4, "gurgle", -24, 2.6)
ev("L27", 0.0, "gurgle", -24, 3.2)
# the shelf drop: a short metal knock when it lands (structure-borne, in air - the factory)
for sid, frac_t, dur in (("L02b", 0.62 * 3.2 + 0.1, None), ("L13b", 0.3 * 2.4 + 0.1, None), ("L69a", 0.25 * 1.66 + 0.1, None),
                         ("L74b", 0.45 * 3.0 + 0.1, None)):
    ev(sid, frac_t, "hullbang", -18)
# in flight: what the crew heard - a muffled bang through the structure, and the master alarm tone is left out (not real enough)
ev("L43", 0.12 * 3.5, "hullbang", -8)
# gas leaking in the test lab (air)
ev("L25b", 0.2, "hiss", -26, 2.4)
# splashdown
ev("L67", 0.25 * 2.6, "sea", -10, 2.2)
ev("L66b", 0.0, "wind", -24, 2.4)
moods = {"CH0": "hook", "CH1": "design", "CH2": "joint", "CH3": "warning", "CH4": "pressure", "CH5": "dive80", "CH6": "after",
         "CH7": "winter", "CH8": "dive88", "CH9": "learned", "CH10": "learned"}

cfg = {
    "title": "Apollo 13: The 2-Inch Drop That Almost Killed Three Astronauts",
    "format": "landscape",
    "max_length": 600,
    "hero": {"script": "hero.py"},
    "render": {"eevee": {"use_raytracing": False, "shadow_ray_count": 1, "shadow_step_count": 4, "shadow_resolution_scale": 0.5}},
    "keep_frames": True,
    "caption_snap": True,
    "title_card": False,
    "title_card_long": {"line": 3, "kicker": "UNSEALED LAB", "title": "Apollo 13", "sub": "The 2-inch drop that almost killed three astronauts",
                        "hold": 3.2},
    "voice": {"name": "Charon", "kind": "long documentary video", "chapter_gap": 0.6, "group_gap": 0.5, "gap_max": 0.75},
    "sound": {"cut_whoosh": False, "reveal_fx": False, "label_ticks": False, "music": "doc", "moods": moods, "mood_at": [],
              "music_under_db": 16, "lead": 0.0, "tail": 0.35, "end_fade": 0.25, "fade_out": 0.0, "events": events},
    "shots": S,
}
json.dump(cfg, open(os.path.join(HERE, "shots.json"), "w"), indent=1, ensure_ascii=False)
print(f"shots.json: {len(S)} shots for {len(LINES)} lines")
