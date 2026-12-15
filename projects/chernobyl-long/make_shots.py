"""Writes projects/chernobyl-long/shots.json - the storyboard of the long video (run: python make_shots.py).

Every script line gets its own camera angle; lines over ~5 s are split with "frac" into parts of 2-3 s.  Timing comes from
the voice (out/chernobyl-long/voice/lines.json).  Coordinates are metres in each set (see hero.py and set_*.py):
  core     core centre line x = y = 0, bottom of the active core z = 0, top z = 7; lid z 7.8 .. 10.8; hall floor z 12.8;
           cut "half" removes y < 0 (camera on the -Y side looks into the slice)
  channel  fuel channel at x = 0, rod channel at x = 0.25, cut plane y = 0, core bottom z = 0
  atoms    diagram: nuclei ~1 m across around the origin
  plant    floor z = 0: pumps along x -14..14; turbine shaft along x at z 1.9; diesels at x -7.5, 0, 7.5; ECCS valve at z 1.3
  panel    control room, panel wall faces -Y at y = 2; desk top 0.84 - 1.06 m; AZ-5 at (1.5, 0.25, 0.91)
  site     ground z = 0, unit 4 reactor at the origin, x east, y north; buildings to 71 m, stack to 150 m
  city     Pripyat, ground z = 0, square around (0, 60), Ferris wheel at (-10, 100)
  map      Europe map lying flat, 1 unit = 1 degree of latitude; Forsmark (-2.24, 6.40), Chernobyl (4.76, -2.61)
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
LINES = json.load(open(os.path.join(HERE, "..", "..", "out", "chernobyl-long", "voice", "lines.json")))["lines"]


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


def cam(pos, look, pos_to=None, look_to=None, lens=35, **kw):
    c = {"pos": pos, "look": look, "lens": lens}
    if pos_to:
        c["pos_to"] = pos_to
    if look_to:
        c["look_to"] = look_to
    c.update(kw)
    return c


def SHAKE(t, amp=0.01, decay=0.25, hz=12):
    return {"t": t, "amp": amp, "decay": decay, "hz": hz}


def core(**kw):    return dict({"set": "core"}, **kw)
def chan(**kw):    return dict({"set": "channel"}, **kw)
def atoms(**kw):   return dict({"set": "atoms"}, **kw)
def plant(**kw):   return dict({"set": "plant"}, **kw)
def panel(**kw):   return dict({"set": "panel"}, **kw)
def site(**kw):    return dict({"set": "site"}, **kw)
def city(**kw):    return dict({"set": "city"}, **kw)
def map_(**kw):    return dict({"set": "map"}, **kw)


S = []


def shot(id_, lines, ha, camera, frac=None, **extra):
    s = {"id": id_, "lines": lines, "hero_args": ha, "camera": camera}
    if frac:
        s["frac"] = frac
    s.update(extra)
    S.append(s)


def card(text, sub="", t=0.15, pos="tl", **kw):
    return dict({"text": text, "sub": sub, "t": t, "pos": pos}, **kw)


def lab(text, t=0.4, **kw):
    return dict({"text": text, "t": t}, **kw)


# running gauges (the voice's words): POWER in megawatts of heat, RODS IN CORE in rods' worth (INSAG-7 figures, brief.md)
G_POW, G_ROD = [0.77, 0.07], [0.77, 0.21]


def power(a, b=None, t0=0.1, t1=1.6, **kw):
    if isinstance(a, str):
        return dict({"text": a, "sub": "POWER", "t": t0, "pos": G_POW, "color": "coral"}, **kw)
    return dict({"text": "", "sub": "POWER", "t": 0.0, "pos": G_POW, "count": [a, a if b is None else b, t0, t1], "fmt": "{:,} MW"}, **kw)


def rods(a, b=None, t0=0.1, t1=1.6, **kw):
    if isinstance(a, str):
        return dict({"text": a, "sub": "RODS IN CORE", "t": t0, "pos": G_ROD}, **kw)
    return dict({"text": "", "sub": "RODS IN CORE", "t": 0.0, "pos": G_ROD, "count": [a, a if b is None else b, t0, t1], "fmt": "{}"}, **kw)


def dur(i):
    return LINES[i]["end"] - LINES[i]["start"]


# ---------------------------------------------------------------- recurring poses
CORE = (0.0, 0.0, 3.5)
ROD = (1.0, -0.05, 4.0)
TIP = (1.0, -0.05, 2.2)
LID = (0.0, 0.0, 9.3)
FUEL = (0.03, -0.01, 1.2)
CTIP = (0.25, -0.02, 1.4)
AZ5 = (1.5, 0.25, 0.92)
GLOW = dict(power=1.0, bias=0.0)
LOOP_POS, LOOP_LOOK = [15.5, -33.0, 13.0], [0.0, 0.0, 8.5]           # flash-forward start pose = last frame

# ================================================================ CH0 HOOK
S.append({"id": "flash", "flash": True, "seconds": 1.0, "lines": [],
          "hero_args": core(cut="half", power=8.0, bias=1.0, steam=1.0, steam_low=1.0, blast_from=0.55, hold_tb=1.25, rod_d=2.4),
          "camera": cam(LOOP_POS, LOOP_LOOK, [14.8, -31.6, 12.6], LOOP_LOOK, lens=28)})
shot("L00", [0], core(cut="none", power=1.0), cam([13.0, -10.5, 19.5], [0.0, 1.0, 13.2], [11.5, -9.2, 18.6], lens=24))
shot("L01a", [1], panel(power=0.07, rods_in=8), cam([-1.0, -3.6, 1.8], [0.6, 1.9, 1.5], [-0.6, -3.2, 1.75], lens=26), frac=[0, 0.5])
shot("L01b", [1], panel(power=0.07, rods_in=8), orb(AZ5, 0.42, -18, 40, 45, az1=-8, d1=0.36), frac=[0.5, 1],
     labels=[lab("one button", 0.3, at=list(AZ5))])
shot("L02", [2], core(cut="half", **GLOW), orb(CORE, 30, -24, 10, 30, az1=-14, d1=28))
shot("L03", [3], core(cut="quarter", hall=False, **GLOW), orb((0, 0, 5.0), 30, -45, 30, 30, d1=20, el1=20, az1=-40))

# ================================================================ CH1 THE MACHINE
shot("L04a", [4], site(time="night", lights=True), orb((-30, 0, 45), 300, 30, 8, 32, az1=24, d1=280), frac=[0, 0.5],
     cards=[card("APRIL 1986", "SOVIET UKRAINE", 0.3)], labels=[lab("Reactor Number Four", 0.5, at=[0, -35, 60])])
shot("L04b", [4], core(cut="none", **GLOW), orb((0, 0, 13.0), 12, -40, 30, 24, az1=-30), frac=[0.5, 1])
shot("L05a", [5], core(cut="half", **GLOW), orb(CORE, 26, -8, 6, 30, az1=6), frac=[0, 0.5],
     labels=[lab("graphite blocks", 0.3, at=[-3.5, -0.1, 4.0])])
shot("L05b", [5], core(cut="half", **GLOW), orb((-4.0, 0, 3.0), 9, -38, 18, 32, az1=-28), frac=[0.5, 1],
     cards=[card("7 m TALL", "ALMOST 12 m WIDE", 0.2)])
shot("L06a", [6], core(cut="half", **GLOW), orb((0, 0, 8.0), 12, -24, 32, 30, az1=-14), frac=[0, 0.5],
     cards=[card("1,600+", "METAL TUBES", 0.3)])
shot("L06b", [6], chan(power=1.0, neutrons=False), orb((0.0, 0, 1.8), 1.3, -30, 8, 35, az1=-18), frac=[0.5, 1],
     labels=[lab("uranium fuel", 0.4, at=[0.03, -0.01, 1.6])])
shot("L07a", [7], chan(power=0.6, neutrons=False), orb((0.016, -0.005, 1.25), 0.16, -28, 8, 45, az1=-14), frac=[0, 0.5],
     labels=[lab("ceramic pellets", 0.3, at=[0.016, -0.005, 1.25])])
shot("L07b", [7], chan(pellets=[[0.0, 0.0], [1.0, 1.0]]), orb((0.0, 0, 0.18), 0.55, 24, 24, 40, az1=14), frac=[0.5, 1])
shot("L08a", [8], atoms(mode="fission"), orb((0.3, 0, 0.2), 10, -12, 10, 35, az1=-4), frac=[0, 0.5])
shot("L08b", [8], atoms(mode="chain"), orb((0, 0, 0), 16, 20, 24, 35, az1=30, d1=19), frac=[0.5, 1])
shot("L09", [9], atoms(mode="moderate"), orb((0, 0, 1.0), 13, -6, 14, 35, az1=6),
     labels=[lab("graphite", 2.0, at=[0.9, -0.3, 0.6])])
shot("L10a", [10], chan(power=1.0, boil=0.6, neutrons=False), orb((0.0, 0, 3.0), 1.6, 26, 4, 35, az1=16, tgt1=(0.0, 0, 4.2)), frac=[0, 0.5],
     labels=[lab("Water", 0.2, at=[0.0, -0.02, 2.2]), lab("boils", 1.6, at=[0.0, -0.02, 4.0])])
shot("L10b", [10], plant(view="turbine"), orb((0, 0, 3.0), 32, 30, 16, 28, az1=22), frac=[0.5, 1],
     labels=[lab("turbines", 0.3, at=[2.0, -3.5, 4.2])])
shot("L11", [11], atoms(mode="water", steam=0.0), orb((0, -1.3, 1.9), 9, -20, 8, 35, az1=-8),
     labels=[lab("water", 0.3, at=[0.0, -1.3, 2.6])])
shot("L12", [12], atoms(mode="water", steam=[[0.15, 0.0], [0.7, 1.0]]), orb((0, -1.3, 1.9), 10, 22, 12, 35, az1=10),
     labels=[lab("steam", 1.6, at=[0.0, -1.3, 2.6])])
shot("L13a", [13], chan(power=[[0, 1.0], [1, 2.2]], boil=[[0, 0.3], [1, 0.8]]), orb((0.1, 0, 2.2), 1.7, -34, 6, 35, az1=-24), frac=[0, 0.5])
shot("L13b", [13], core(cut="half", power=[[0, 1.2], [1, 2.6]], steam=[[0, 0.2], [1, 0.7]]), orb(CORE, 22, 14, 4, 30, az1=24), frac=[0.5, 1])
shot("L14a", [14], core(cut="half", power=1.4, steam=0.5), orb((2.0, 0, 3.0), 14, 40, 20, 30, az1=30), frac=[0, 0.5],
     cards=[card("POSITIVE VOID COEFFICIENT", "", 0.2)])
shot("L14b", [14], chan(power=[[0, 0.15], [1, 0.4]], boil=[[0, 0.2], [1, 0.7]]), orb((0.1, 0, 1.6), 1.4, 30, 12, 35, az1=20), frac=[0.5, 1],
     labels=[lab("low power", 0.3, at=[0.0, -0.02, 2.2])])
shot("L15a", [15], core(cut="quarter", hall=False, **GLOW), orb((0, 0, 8.0), 20, -50, 34, 30, az1=-40), frac=[0, 0.5],
     cards=[card("211", "CONTROL RODS", 0.2)])
shot("L15b", [15], chan(power=1.0, rod_d=[[0, 0], [1, 0.6]]), orb((0.25, 0, 6.4), 1.3, -20, 10, 35, az1=-10), frac=[0.5, 1],
     labels=[lab("boron carbide", 0.3, at=[0.25, -0.02, 6.6])])
shot("L16", [16], core(cut="half", rod_d=[[0, 0], [0.45, 4.0], [0.55, 4.0], [1.0, 0.5]], power=[[0, 1.0], [0.45, 0.35], [0.55, 0.35], [1.0, 1.3]]),
     orb((1.0, 0, 4.5), 12, -16, 10, 32, az1=-6))
shot("L17", [17], chan(power=0.8, neutrons=False), orb((0.25, 0, 3.2), 2.6, 26, 6, 32, az1=16, tgt1=(0.25, 0, 2.6)),
     labels=[lab("graphite tip", 0.6, at=[0.25, -0.02, 3.4])], cards=[card("4.5 m", "", 1.4, "tr")])
shot("L18a", [18], chan(power=1.0), orb((0.25, 0, 3.4), 2.0, -26, 8, 35, az1=-16), frac=[0, 0.33],
     labels=[lab("graphite", 0.3, at=[0.25, -0.02, 3.4])])
shot("L18b", [18], chan(power=1.0), orb((0.25, 0, 0.6), 1.0, 30, 6, 40, az1=20), frac=[0.33, 0.66],
     labels=[lab("water", 0.3, at=[0.25, -0.02, 0.6])])
shot("L18c", [18], core(cut="half", power=[[0, 1.0], [1, 1.6]]), orb((1.0, 0, 3.0), 10, -40, 14, 32, az1=-30), frac=[0.66, 1])
shot("L19", [19], chan(power=0.6, neutrons=False), orb((0.25, 0, 1.3), 1.0, 30, 2, 35, d1=0.8),
     labels=[lab("this tip", 0.3, at=[0.25, -0.02, 1.35])])

# ================================================================ CH2 THE TEST
shot("L20", [20], panel(power=0.5, rods_in=30), cam([3.5, -3.0, 1.9], [-0.5, 2.0, 1.8], [3.0, -2.6, 1.85], lens=26))
shot("L21a", [21], plant(view="pumps", slow=[[0.2, 0.0], [1.0, 0.5]]), orb((6.0, 0, 3.0), 14, 30, 14, 30, az1=20), frac=[0, 0.33],
     labels=[lab("cooling pumps", 0.3, at=[8.0, -1.3, 6.0])])
shot("L21b", [21], plant(view="diesel", start=[[0.2, 0.0], [1.0, 0.4]], dial=[[0, 0], [1, 10]]), orb((0, 0, 2.5), 17, -26, 14, 28, az1=-16), frac=[0.33, 0.66],
     labels=[lab("diesel generators", 0.3, at=[0.0, 0.0, 3.6])])
shot("L21c", [21], plant(view="diesel", start=[[0, 0.4], [1, 0.9]], dial=[[0, 10], [1, 60]]), orb((0, 4.6, 6.0), 4.5, 10, 6, 35, az1=0),
     frac=[0.66, 1], cards=[card("ABOUT A MINUTE", "", 0.2)])
shot("L22", [22], chan(power=1.0, boil=[[0, 0.4], [1, 1.0]], flow=[[0, 1.0], [0.4, 0.0]], neutrons=False), orb((0.0, 0, 2.6), 1.4, -30, 8, 35, az1=-20))
shot("L23a", [23], plant(view="turbine", coast_=[[0, 0.0], [1, 0.15]]), orb((2.0, 0, 3.0), 24, -30, 14, 28, az1=-22), frac=[0, 0.33],
     labels=[lab("turbine", 0.3, at=[2.0, -3.5, 4.2])])
shot("L23b", [23], plant(view="turbine", coast_=[[0, 0.15], [1, 0.25]]), orb((19.5, 0, 2.5), 10, 30, 10, 30, az1=20), frac=[0.33, 0.66],
     labels=[lab("electricity", 0.3, at=[19.5, -2.2, 4.0])])
shot("L23c", [23], plant(view="pumps", slow=0.0), orb((-6.0, 0, 3.0), 13, -36, 12, 30, az1=-26), frac=[0.66, 1],
     labels=[lab("pumps", 0.3, at=[-6.0, -1.3, 6.0])])
shot("L24", [24], panel(power=[[0, 0.5], [1, 0.3]], rods_in=30), orb((0.4, 2.0, 2.0), 1.6, -20, 4, 35, az1=-10),
     labels=[lab("low power", 0.4, at=[0.4, 1.95, 2.62])])
shot("L25a", [25], site(time="day", stack=True), orb((-40, 20, 30), 320, -30, 6, 32, az1=-22), frac=[0, 0.5],
     cards=[card("APRIL 25", "AFTERNOON", 0.3)], extra_cards=None)
shot("L25b", [25], plant(view="turbine"), orb((19.5, 0, 2.5), 14, -40, 16, 28, az1=-30), frac=[0.5, 1],
     labels=[lab("the grid in Kyiv", 0.3, at=[19.5, -2.2, 4.0])])
shot("L26", [26], panel(power=0.5, rods_in=30, clock="23:10"), orb((3.6, 2.0, 2.9), 1.5, 18, 0, 35, az1=8),
     cards=[card("ABOUT 9 HOURS LATER", "NIGHT SHIFT", 0.3)])
shot("L27a", [27], plant(view="eccs", shut=[[0.1, 0.0], [0.9, 1.0]]), orb((0, 0, 1.6), 3.6, -24, 12, 32, az1=-14), frac=[0, 0.55],
     labels=[lab("emergency core cooling system", 0.2, at=[0.0, -0.45, 2.2])])
shot("L27b", [27], plant(view="eccs", shut=1.0), orb((0, 0, 1.3), 1.8, 30, 8, 38, az1=20), frac=[0.55, 1],
     cards=[card("EMERGENCY COOLING: OFF", "", 0.1, color="coral")])

# ================================================================ CH3 THE DIVE
shot("L28", [28], panel(power=[[0, 0.5], [1, 0.16]], rods_in=30, clock="00:28"), orb((0.4, 2.0, 2.0), 1.9, 24, 6, 32, az1=14),
     cards=[card("00:28", "", 0.1), power(1600, 500, 0.2, 2.6)])
shot("L29", [29], core(cut="half", power=[[0, 0.3], [1, 0.02]]), orb(CORE, 20, 36, 8, 30, az1=26),
     cards=[power(500, 30, 0.1, 2.4)])
shot("L30", [30], atoms(mode="xenon", xenon=[[0, 0.2], [1, 0.7]]), orb((0, -1.3, 1.9), 9, -14, 12, 35, az1=-4),
     labels=[lab("xenon", 0.6, at=[0.0, -1.3, 2.7])])
shot("L31a", [31], atoms(mode="xenon", xenon=0.8), orb((0, -1.3, 1.9), 7, 24, 6, 38, az1=14), frac=[0, 0.5])
shot("L31b", [31], chan(power=0.1, xenon=[[0, 0.5], [1, 1.0]]), orb(FUEL, 0.5, -24, 8, 40, az1=-12), frac=[0.5, 1],
     labels=[lab("xenon", 0.3, at=[0.0, -0.02, 1.3])])
shot("L32a", [32], atoms(mode="xenon", xenon=0.6, burn=1.0), orb((0, -1.3, 1.9), 9, -30, 16, 35, az1=-20), frac=[0, 0.5],
     labels=[lab("full power", 0.2, at=[0.0, -1.3, 2.9])])
shot("L32b", [32], atoms(mode="xenon", xenon=[[0, 0.3], [1, 1.0]], burn=0.0), orb((0, -1.3, 1.9), 9, 30, 6, 35, az1=20), frac=[0.5, 1],
     labels=[lab("low power", 0.2, at=[0.0, -1.3, 2.9])])
shot("L33", [33], chan(power=0.03, xenon=1.0, neutrons=True), orb((0.05, 0, 1.4), 0.9, 12, 14, 38, d1=0.75))
shot("L34", [34], core(cut="half", rod_d=0.0, rods_in=[[0, 9], [0.33, 6], [0.66, 3], [1, 1]], rod_d_in=6.0, power=[[0, 0.03], [1, 0.08]]),
     orb((1.0, 0, 6.0), 14, -20, 22, 30, az1=-10))
shot("L35a", [35], panel(power=0.03, rods_in=[[0.1, 30], [0.9, 8]]), orb((-2.0, 2.0, 2.0), 2.6, -14, 2, 35, az1=-4), frac=[0, 0.5],
     cards=[rods("AT LEAST 15")])
shot("L35b", [35], core(cut="quarter", hall=False, rod_d=0.0, rods_in=1, rod_d_in=6.0, power=0.05), orb((0, 0, 8.0), 18, -34, 36, 30, az1=-48),
     frac=[0.5, 1], cards=[rods(15, 8, 0.1, 1.4, color="coral")])
shot("L36a", [36], panel(power=[[0, 0.01], [1, 0.0625]], rods_in=8), orb((0.4, 2.0, 2.0), 1.7, -26, 0, 35, az1=-16), frac=[0, 0.34],
     cards=[power(30, 200, 0.1, 2.2), rods(8)])
shot("L36b", [36], core(cut="half", power=0.06, bias=0.4, rod_d=0.0), orb(CORE, 18, -36, 14, 30, az1=-26), frac=[0.34, 0.67],
     cards=[power(200), rods(8)])
shot("L36c", [36], chan(power=0.06, bias=0.5, boil=0.15), orb((0.1, 0, 1.0), 1.2, 30, 8, 35, az1=20), frac=[0.67, 1],
     labels=[lab("unstable", 0.3, at=[0.0, -0.02, 1.4])])
shot("L37a", [37], core(cut="half", rod_d=0.0, power=0.06), orb((1.0, 0, 7.5), 15, 20, 24, 30, az1=12), frac=[0, 0.25],
     labels=[lab("almost every brake was now out", 0.2, at=[1.0, -0.05, 9.0])])
shot("L37b", [37], chan(power=0.06, rod_d=0.0), orb((0.25, 0, 2.0), 1.6, -20, 6, 35, az1=-10), frac=[0.25, 0.5],
     labels=[lab("graphite tip", 0.3, at=[0.25, -0.02, 2.4])])
shot("L37c", [37], chan(power=0.06, rod_d=0.0), orb((0.25, 0, 0.5), 0.8, 24, 4, 40, az1=14), frac=[0.5, 0.75],
     labels=[lab("only water", 0.3, at=[0.25, -0.02, 0.5])])
shot("L37d", [37], core(cut="half", rod_d=0.0, power=0.06), orb((1.0, 0, 1.0), 7, -30, -4, 32, az1=-22), frac=[0.75, 1])
shot("L38a", [38], plant(view="pumps"), orb((0, 0, 3.0), 26, 24, 16, 28, az1=16), frac=[0, 0.5],
     labels=[lab("all eight main pumps", 0.3, at=[0.0, -1.3, 7.0])])
shot("L38b", [38], plant(view="pumps", inlet=True), cam([-8.0, 1.3, 2.3], [-7.0, 4.0, 1.4], [-7.6, 1.6, 2.2], [-6.6, 4.0, 1.4], lens=30), frac=[0.5, 1],
     labels=[lab("just below boiling", 0.3, at=[-6.0, 4.0, 1.6])])

# ================================================================ CH4 THE TEST STARTS
shot("L39", [39], panel(power=0.0625, rods_in=8, clock="01:23"), orb((3.6, 2.0, 2.9), 1.2, -16, -4, 38, d1=1.0),
     cards=[card("01:23:04", "", 0.2)])
shot("L40a", [40], plant(view="turbine", valve=[[0.1, 0.0], [0.5, 1.0]]), orb((-22.0, -6.9, 2.6), 5.5, -30, 14, 32, az1=-20), frac=[0, 0.45],
     labels=[lab("steam", 0.2, at=[-22.0, -6.9, 3.0])])
shot("L40b", [40], plant(view="pumps", slow=[[0, 0.0], [1, 0.35]]), orb((8.0, 0, 2.5), 12, 34, 10, 30, az1=26), frac=[0.45, 1],
     labels=[lab("the pumps it powers begin to slow", 0.2, at=[8.0, -1.3, 6.0])])
shot("L41", [41], chan(power=[[0, 0.06], [1, 0.09]], bias=0.8, boil=[[0, 0.1], [1, 0.7]], flow=[[0, 1.0], [1, 0.6]], neutrons=False),
     orb((0.0, 0, 1.0), 1.3, -24, 6, 35, az1=-12, tgt1=(0.0, 0, 1.5)))
shot("L42", [42], core(cut="half", power=[[0, 0.07], [1, 0.12]], bias=0.8, steam=[[0, 0.1], [1, 0.4]]), orb((0, 0, 2.0), 15, 30, 6, 30, az1=20))
shot("L43", [43], core(cut="quarter", hall=False, rod_d=0.0, power=[[0, 0.1], [1, 0.14]], bias=0.8, steam=0.4), orb((0, 0, 6.0), 22, -55, 28, 28, az1=-40))

# ================================================================ CH5 THE BUTTON
shot("L44a", [44], panel(power=0.0625, rods_in=8, clock="01:23"), cam([-1.6, -3.4, 1.7], [0.8, 1.2, 1.2], [-1.2, -3.0, 1.65], lens=26), frac=[0, 0.45],
     cards=[card("01:23:40", "", 0.15), power(200), rods(8)])
shot("L44b", [44], panel(power=0.0625, rods_in=8, press=0.55), orb(AZ5, 0.3, 14, 32, 50, d1=0.26), frac=[0.45, 1],
     labels=[lab("AZ-5", 0.3, at=list(AZ5))])
# the slow-motion cutaway (lines 45-48): one rod channel, the rod entering from the top, its tip pushing the water out
shot("L45", [45], core(cut="half", power=0.08, bias=0.8, rod_d=[[0, 0.0], [1, 0.3]]), orb((1.0, 0, 7.5), 8, -18, 16, 32, az1=-8, tgt1=(1.0, 0, 7.0)),
     cards=[rods("MOVING IN")])
shot("L46", [46], panel(power=0.0625, rods_in=8, rod_d=[[0, 0.0], [1, 0.12]]), orb((-2.0, 2.0, 2.0), 1.4, 18, 0, 38, az1=8),
     cards=[card("18 SECONDS", "ALL THE WAY IN", 0.3)])
shot("L47a", [47], core(cut="half", power=[[0, 0.08], [1, 0.1]], bias=1.0, rod_d=[[0, 0.3], [1, 0.75]]), orb((1.0, 0, 4.5), 7, 26, 6, 32, az1=16),
     frac=[0, 0.5], labels=[lab("not boron", 0.2, at=[1.0, -0.05, 7.4])])
shot("L47b", [47], core(cut="half", power=[[0, 0.1], [1, 0.14]], bias=1.0, rod_d=[[0, 0.75], [1, 1.0]]), orb((1.0, 0, 1.0), 4.0, -24, 4, 35, az1=-14),
     frac=[0.5, 1], labels=[lab("the graphite tip", 0.2, at=[1.0, -0.05, 0.6])])
shot("L48", [48], core(cut="half", power=[[0, 0.14], [1, 0.35]], bias=1.0, rod_d=[[0, 1.0], [1, 1.25]]), orb((1.0, 0, 0.2), 3.2, 16, -6, 35, az1=6),
     labels=[lab("water", 0.2, at=[1.0, -0.05, 0.1])])
shot("L49a", [49], chan(power=[[0, 0.3], [1, 0.6]], bias=1.0, rod_d=1.25), orb((0.1, 0, 0.6), 1.1, -30, 8, 36, az1=-20), frac=[0, 0.5])
shot("L49b", [49], core(cut="half", power=[[0, 0.3], [1, 0.9]], bias=1.0, rod_d=1.25), orb((0, 0, 1.2), 16, 18, 2, 30, az1=8), frac=[0.5, 1])
shot("L50", [50], core(cut="half", power=[[0, 0.9], [1, 2.2]], bias=1.0, rod_d=[[0, 1.25], [1, 1.5]], steam_low=[[0, 0.0], [1, 0.3]]),
     orb((1.0, 0, 3.0), 11, -18, 6, 32, az1=-28), labels=[lab("accelerator", 0.4, at=[1.0, -0.05, 0.8])])
shot("L51a", [51], panel(power=0.0625, rods_in=8, rod_d=0.1), orb(AZ5, 0.55, -30, 22, 42, az1=-20), frac=[0, 0.5])
shot("L51b", [51], core(cut="half", power=1.2, bias=1.0, rod_d=1.4, steam_low=0.3), orb(CORE, 24, 30, 10, 30, az1=22), frac=[0.5, 1])
shot("L52a", [52], panel(power=[[0, 0.0625], [1, 0.166]], rods_in=8, rod_d=0.15, alarm=[[0.0, 0.0], [0.15, 1.0]]), orb((1.9, 2.0, 3.05), 1.8, -10, -6, 35, az1=0),
     frac=[0, 0.5], cards=[card("01:23:43", "", 0.15), power(200, 530, 0.2, 1.8)])
shot("L52b", [52], panel(power=[[0, 0.166], [1, 0.25]], rods_in=8, rod_d=0.2, alarm=1.0), orb((0.4, 2.0, 2.0), 1.4, 20, 2, 38, az1=10), frac=[0.5, 1],
     cards=[power(530)])
shot("L53a", [53], chan(power=[[0, 1.0], [1, 3.0]], bias=1.0, rod_d=1.25, steam_low=[[0, 0.1], [0.6, 1.0]], boil=0.8), orb((0.1, 0, 0.6), 1.3, 26, 6, 36, az1=16),
     frac=[0, 0.5], cards=[power("OFF SCALE")])
shot("L53b", [53], core(cut="half", power=[[0, 2.0], [1, 4.0]], bias=1.0, rod_d=1.5, steam_low=[[0, 0.3], [1, 1.0]]), orb((0, 0, 1.5), 18, -24, 4, 30, az1=-14),
     frac=[0.5, 1], cards=[power("OFF SCALE")])
shot("L54a", [54], core(cut="half", power=8.0, bias=0.6, rod_d=1.7, steam=1.0, steam_low=1.0), orb(CORE, 26, 16, 12, 30, az1=6), frac=[0, 0.5],
     cards=[power("OFF SCALE")], camera_shake=None)
shot("L54b", [54], panel(power=1.2, rods_in=8, rod_d=0.25, alarm=1.0), orb((0.4, 2.0, 2.3), 1.2, -14, -8, 40, az1=-4), frac=[0.5, 1],
     cards=[power("OFF SCALE")])
# the explosion: real time, shown fast and clean from several angles (blast_from = seconds since the steam explosion)
shot("L55a", [55], core(cut="half", power=8.0, bias=0.6, rod_d=1.7, steam=1.0, steam_low=1.0, blast_from=-1.4), orb((0, 0, 2.5), 22, -14, 6, 30, az1=-8,
     shake=SHAKE(1.4, 0.004)), frac=[0, 0.5])
shot("L55b", [55], core(cut="half", power=8.0, rod_d=[[0, 1.7], [1, 2.6]], steam=1.0, steam_low=1.0, blast_from=-0.5), orb((1.0, 0, 5.0), 9, 28, 10, 32, az1=20),
     frac=[0.5, 1], labels=[lab("the rods jam", 0.9, at=[1.0, -0.05, 6.5])])
shot("L56a", [56], core(cut="half", power=8.0, steam=1.0, steam_low=1.0, rod_d=2.4, blast_from=0.0), orb((0, 0, 9.0), 30, -20, 8, 30, az1=-14),
     frac=[0, 0.33], labels=[lab("the reactor's lid", 0.5, at=[0.0, -0.3, 12.0])])
shot("L56b", [56], core(cut="none", power=8.0, steam=1.0, steam_low=1.0, rod_d=2.4, blast_from=0.6), orb((0, 0, 14.0), 40, 40, 4, 26, az1=34), frac=[0.33, 0.66])
shot("L56c", [56], core(cut="half", power=8.0, steam=1.0, steam_low=1.0, rod_d=2.4, blast_from=0.4), orb((0, 0, 11.0), 34, 26, 18, 28, az1=18),
     frac=[0.66, 1], cards=[card("MORE THAN 1,000 TONS", "", 0.2)])
shot("L57a", [57], core(cut="half", rod_d=2.4, steam=1.0, blast_from=1.9), orb((0, 0, 9.0), 28, -34, 14, 30, az1=-26), frac=[0, 0.5])
shot("L57b", [57], core(cut="half", wreck=True, fire=0.2), orb((0, -2.0, 11.0), 16, 18, 24, 30, az1=10), frac=[0.5, 1],
     labels=[lab("ripping out every pipe", 0.2, at=[-3.0, 0.2, 12.5])])
shot("L58a", [58], core(cut="none", rod_d=2.4, steam=1.0, blast_from=1.3), orb((0, 0, 12.0), 46, -40, 12, 28, az1=-34, shake=SHAKE(0.7, 0.006)), frac=[0, 0.5])
shot("L58b", [58], site(time="night", wreck=True, fire=1.0, smoke=0.5), orb((0, 0, 45), 230, 36, 10, 32, az1=30), frac=[0.5, 1])
shot("L59", [59], core(cut="none", wreck=True, fire=[[0, 0.3], [1, 1.0]], smoke=0.3), orb((0, 0, 8.0), 24, -24, 40, 30, az1=-14),
     labels=[lab("red hot", 1.2, at=[0.0, 0.0, 6.0])])
shot("L60", [60], site(time="night", wreck=True, fire=1.0, smoke=1.0), orb((20, 0, 120), 420, -20, 6, 30, az1=-14),
     cards=[card("ABOUT 10 DAYS", "", 0.2)])
shot("L61a", [61], site(time="day", wreck=True, fire=0.6, smoke=0.4, heli=[[0, -60.0], [1, -30.0]], stack=True),
     cam([-10.0, -95.0, 235.0], [-45.0, -2.0, 160.0], [-5.0, -90.0, 232.0], [-30.0, -2.0, 155.0], lens=30), frac=[0, 0.5],
     labels=[lab("Helicopters", 0.3, at=[-45.0, -2.0, 203.0])])
shot("L61b", [61], site(time="day", wreck=True, fire=0.6, smoke=0.3, heli=[[0, -1.5], [1, 1.5]], sacks=-3.4, stack=True),
     cam([45.0, -70.0, 95.0], [0.0, -2.0, 60.0], [40.0, -66.0, 92.0], lens=30), frac=[0.5, 1], cards=[card("5,000 TONS", "SAND, CLAY, BORON, LEAD", 0.3)])
shot("L62a", [62], map_(view="map", line=0.0), orb((-2.24, 6.4, 0), 5.5, -10, 55, 35, az1=-2), frac=[0, 0.4],
     labels=[lab("a nuclear plant in Sweden", 0.3, at=[-2.24, 6.4, 0.55])], cards=[card("TWO DAYS LATER", "", 0.2)])
shot("L62b", [62], map_(view="monitor", alarm=[[0, 0.0], [0.12, 1.0]]), cam([-1.5, -3.2, 1.7], [0.2, 0.3, 1.6], [-1.2, -2.8, 1.7], lens=26), frac=[0.4, 1],
     labels=[lab("radiation alarms", 0.5, at=[0.6, 0.0, 2.5])])
shot("L63", [63], map_(view="map", line=[[0.1, 0.0], [0.9, 1.0]]), orb((1.2, 1.9, 0), 12, 10, 58, 32, az1=18),
     labels=[lab("Chernobyl", 2.4, at=[4.76, -2.61, 0.55])], cards=[card("1,100 km", "", 0.6, "tr")])
shot("L64", [64], map_(view="map", line=1.0), orb((0.5, 0.5, 0), 20, -6, 64, 32, d1=24))

# ================================================================ CH6 THE WARNING
shot("L65", [65], chan(power=0.5, neutrons=False), orb((0.25, 0, 1.6), 0.6, 24, 6, 40, az1=10))
shot("L66a", [66], core(cut="half", rod_d=[[0, 0.0], [1, 1.25]], power=[[0, 1.0], [1, 1.3]], bias=1.0), orb((1.0, 0, 3.0), 13, 30, 10, 32, az1=20),
     frac=[0, 0.5], cards=[card("1983", "A NEW REACTOR OF THE SAME TYPE", 0.2)])
shot("L66b", [66], panel(power=[[0, 0.5], [0.7, 0.62], [1, 0.4]], rods_in=30, rod_d=[[0, 0], [1, 0.3]]), orb((0.4, 2.0, 2.0), 1.5, -20, 4, 35, az1=-10),
     frac=[0.5, 1], labels=[lab("the power rose first", 0.3, at=[0.4, 1.95, 2.3])])
shot("L67", [67], panel(power=0.5, rods_in=30), cam([-3.2, -2.8, 1.5], [0.6, 1.5, 1.1], [-2.8, -2.4, 1.45], lens=28))

# ================================================================ CH7 AFTER
shot("L68a", [68], panel(power=0.0, rods_in=211), cam([-3.4, -3.6, 1.7], [0.0, 1.6, 1.2], [-3.2, -3.35, 1.7], lens=28), frac=[0, 0.5])
shot("L68b", [68], site(time="dawn", wreck=True, fire=0.15, smoke=0.25), orb((0, 0, 40), 380, 20, 4, 35, az1=17), frac=[0.5, 1])
shot("L69a", [69], city(light="dawn"), cam([-20.0, -80.0, 25.0], [20.0, 100.0, 25.0], [-14.0, -74.0, 25.0], lens=28), frac=[0, 0.5],
     cards=[card("PRIPYAT", "ABOUT 49,000 PEOPLE", 0.3)])
shot("L69b", [69], city(light="dawn"), orb((-10.0, 100.0, 13.0), 42, 30, 6, 32, az1=24), frac=[0.5, 1])
shot("L70", [70], core(cut="half", **GLOW), orb(CORE, 26, -36, 16, 30, az1=-28))
shot("L71", [71], core(cut="half", rod_d=[[0, 0.0], [0.7, 6.5]], rods_in=6, rod_d_in=6.5, power=[[0, 1.0], [1, 0.3]]), orb((1.0, 0, 4.0), 13, 24, 14, 32, az1=14),
     cards=[card("12 SECONDS", "ALL THE WAY IN (WAS 18)", 0.3, "tr")])
shot("L72", [72], chan(power=1.0, neutrons=False), orb(FUEL, 0.6, 30, 10, 40, az1=18),
     labels=[lab("the fuel", 0.3, at=[0.03, -0.01, 1.4])])
shot("L73", [73], chan(power=[[0, 1.0], [1, 0.25]], rod_d=[[0, 0.0], [1, 3.0]]), orb((0.25, 0, 2.6), 2.2, -24, 8, 34, az1=-14),
     labels=[lab("the rods", 0.3, at=[0.25, -0.02, 4.6])])
shot("L74a", [74], site(time="day", wreck=True, fire=0.0, smoke=0.0, shelter=[[0, 0.0], [1, 0.55]], stack=True), orb((0, -10, 35), 190, 30, 14, 32, az1=24),
     frac=[0, 0.5], cards=[card("WITHIN 7 MONTHS", "", 0.3)])
shot("L74b", [74], site(time="day", wreck=True, fire=0.0, smoke=0.0, shelter=[[0, 0.55], [1, 1.0]], stack=True), orb((0, -10, 35), 160, -30, 20, 32, az1=-22),
     frac=[0.5, 1], labels=[lab("concrete shell", 0.3, at=[0.0, -42.0, 55.0])])
shot("L75a", [75], site(time="day", wreck=True, shelter=1.0, arch=[[0, 0.55], [1, 1.0]], stack=False), orb((-60, 0, 50), 520, 36, 12, 32, az1=30),
     frac=[0, 0.5], cards=[card("2016", "", 0.3)])
shot("L75b", [75], site(time="day", wreck=True, shelter=1.0, arch=1.0, stack=False), orb((-60, 0, 50), 420, -28, 16, 32, az1=-22), frac=[0.5, 1],
     cards=[card("BUILT TO LAST 100 YEARS", "", 0.3)])
shot("L76", [76], panel(power=0.0, rods_in=211), orb(AZ5, 0.5, 30, 30, 42, az1=18))
# the last shot glides INTO the flash-forward's first pose: same set, same cut, so the video loops
shot("L77", [77], core(cut="half", power=[[0, 1.0], [1, 3.0]], bias=1.0, steam_low=[[0, 0.0], [1, 0.4]], rod_d=[[0, 1.25], [1, 2.0]]),
     cam([21.0, -40.0, 15.5], LOOP_LOOK, LOOP_POS, LOOP_LOOK, lens=28))

# clean up keys that are not shot fields
for _s in S:
    for k in ("extra_cards", "camera_shake"):
        _s.pop(k, None)
    for cd in _s.get("cards", []):
        cd.pop("text_note", None)

# ================================================================ sound: real sounds, subtle; continuous ones quiet
events = []


def ev(sid, t, kind, gain, dur=None):
    e = {"shot": sid, "t": round(t, 3), "kind": kind, "gain": gain}
    if dur:
        e["dur"] = round(dur, 3)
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
    sid, st = s_["id"], s_["hero_args"]["set"]
    d = sec(sid)
    ha = s_["hero_args"]
    if st in ("core", "channel") and not ha.get("blast_from") and not ha.get("wreck"):
        ev(sid, 0.0, "hum", -30, d)                                   # the hall's low hum
    if st == "plant" and ha.get("view") == "pumps":
        slow = ha.get("slow", 0.0)
        ev(sid, 0.0, "drone_down" if isinstance(slow, list) else "drone", -26, d)
    if st == "plant" and ha.get("view") == "turbine":
        if ha.get("coast_") or ha.get("valve") == 1.0:
            ev(sid, 0.0, "spin_down", -26, d)
        else:
            ev(sid, 0.0, "engine", -30, d)
    if st == "plant" and ha.get("view") == "diesel":
        ev(sid, 0.15 * d, "engine", -24, 0.85 * d)
    if st == "panel":
        ev(sid, 0.0, "hum", -34, d)
    if st == "site" and ha.get("fire"):
        ev(sid, 0.0, "fire", -30, d)
    if st == "site" and ha.get("heli") is not None:
        ev(sid, 0.0, "rotor", -24, d)
    if st == "city":
        ev(sid, 0.0, "wind", -28, d)
    if st == "site" and ha.get("time") == "dawn":
        ev(sid, 0.0, "wind", -30, d)
    if st == "core" and ha.get("wreck") and ha.get("fire"):
        ev(sid, 0.0, "fire", -28, d)

# rod drives: rods moving (in or out)
for sid in ("L16", "L34", "L45", "L71"):
    ev(sid, 0.0, "motor", -30, sec(sid))
ev("L55b", 0.0, "motor", -30, 0.5 * sec("L55b"))
# the valve slamming shut
ev("L40a", 0.5 * sec("L40a"), "clunk", -16)
ev("L40a", 0.55 * sec("L40a"), "spin_down", -28, 0.45 * sec("L40a"))
ev("L27a", 0.88 * sec("L27a"), "clunk", -20)
# AZ-5: the button pressed, then the buzzer three seconds later
ev("L44b", 0.55 * sec("L44b"), "click", -14)
ev("L52a", 0.15 * sec("L52a"), "buzzer", -24, 1.6)
ev("L52b", 0.0, "buzzer", -26, 1.2)
# the run-away and the explosion: rumble, then the blast, short and clean
ev("L53b", 0.0, "rumble", -24, sec("L53b"))
ev("L54a", 0.0, "rumble", -22, sec("L54a"))
ev("L55a", 1.4, "blast", -10)
ev("L56a", 0.0, "rumble", -26, sec("L56a"))
ev("L57a", 1.1, "hullbang", -16)                                       # the lid landing (a heavy knock through the structure)
ev("L58a", 0.7, "blast", -12)
ev("flash", 0.0, "rumble", -22, 1.0)
moods = {"CH0": "hook", "CH1": "design", "CH2": "pressure", "CH3": "dive80", "CH4": "warning", "CH5": "dive88", "CH6": "after", "CH7": "learned"}

cfg = {
    "title": "The Button That Blew Up Chernobyl",
    "format": "landscape",
    "max_length": 600,
    "hero": {"script": "hero.py"},
    "render": {"eevee": {"use_raytracing": False, "shadow_ray_count": 1, "shadow_step_count": 4, "shadow_resolution_scale": 0.5},
},
    "keep_frames": True,
    "caption_snap": True,
    "title_card": False,
    "title_card_long": {"line": 3, "kicker": "UNSEALED LAB", "title": "The Button That Blew Up Chernobyl", "sub": "Reactor No. 4, April 26, 1986",
                        "hold": 2.4},
    "voice": {"name": "Charon", "kind": "long documentary video", "chapter_gap": 0.6, "group_gap": 0.5, "gap_max": 0.75},
    "sound": {"cut_whoosh": False, "reveal_fx": False, "label_ticks": False, "music": "doc", "moods": moods, "mood_at": [],
              "music_under_db": 16, "lead": 0.0, "tail": 0.35, "end_fade": 0.25, "fade_out": 0.0, "events": events},
    "shots": S,
}
json.dump(cfg, open(os.path.join(HERE, "shots.json"), "w"), indent=1, ensure_ascii=False)
print(f"shots.json: {len(S)} shots for {len(LINES)} lines")
