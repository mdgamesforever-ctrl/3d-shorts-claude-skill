"""Writes projects/kursk-long/shots.json - the storyboard of the long video (run: python make_shots.py).

Every script line gets its own camera angle; lines over ~4.6 s are split with "frac" into parts of 2-3 s.  Timing comes from
the voice (out/kursk-long/voice/lines.json).  Coordinates are metres in each set (see hero.py and set_*.py):
  sea      sea surface z = 0, seabed z = -108; the Kursk's frame: bow +X (x = +77), stern -72, hull axis at (x, 0, -depth),
           starboard -Y; cut "half" removes y < 0 (the camera on -Y looks in); on the seabed ("rest") the axis is at z = -101.6
           compartments (boat x): 1 torpedo room 61..48, 2 control room 48..37, reactors ~9, turbines ~-17, ninth -38..-50
  torpedo  room: x 0..13, floor z 0, hull axis z 2.4; tube 4 at y -2.15, z 3.1 from the breech x 7 to the muzzle x 19.4,
           the practice torpedo x 7.6..18.6 (its weld seam at 12.75); view "torpedo": the torpedo alone, x -5.5..5.5 at z 0
  chem     bottle: dish at the origin on a counter (z 0); molecules: copper plate z 0 (1 nm drawn 1 m); tank: axis x, z 0
  control  x 0..10 (forward wall at 10), floor z 0; depth gauge (7.6, 2.62, 1.75) facing -Y; blow valves (5.6, 2.9, 1.35)
  ninth    x 0 (aft end) .. 12 (forward door), floor z 0; escape trunk at x 6; shelf (11.55, -1.1, 1.25); clock (11.85, -2, 2.4)
  data     seismo: drum axis along x at z 0.26 on a bench; map: north-polar map, 1 unit = 1 degree from the pole,
           the Kursk (2.7, -20.2), NORSAR (-9.4, -27.4), Britain (-19.4, -27.9), Alaska (-1.0, 25.2)
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
VOICE = json.load(open(os.path.join(HERE, "..", "..", "out", "kursk-long", "voice", "lines.json")))
LINES = VOICE["lines"]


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
    c = {"pos": list(pos), "look": list(look), "lens": lens}
    if pos_to:
        c["pos_to"] = list(pos_to)
    if look_to:
        c["look_to"] = list(look_to)
    c.update(kw)
    return c


def sea(**kw):     return dict({"set": "sea"}, **kw)
def torp(**kw):    return dict({"set": "torpedo"}, **kw)
def chem(**kw):    return dict({"set": "chem"}, **kw)
def ctrl(**kw):    return dict({"set": "control"}, **kw)
def ninth(**kw):   return dict({"set": "ninth"}, **kw)
def data(**kw):    return dict({"set": "data"}, **kw)


S = []


def shot(id_, lines, ha, camera, frac=None, **extra):
    s = {"id": id_, "lines": lines, "hero_args": ha, "camera": camera}
    if frac:
        s["frac"] = frac
    s.update({k: v for k, v in extra.items() if v})
    S.append(s)


def P(line, *items):
    """One script line in len(items) consecutive parts (equal fractions), each its own camera angle.
    item = (hero_args, camera) or (hero_args, camera, {extra shot fields})."""
    fixed = []
    for it in items:                                   # a bare dict after an item = that item's extra fields
        if isinstance(it, dict):
            fixed[-1] = (fixed[-1][0], fixed[-1][1], X(fixed[-1][2] if len(fixed[-1]) > 2 else {}, it))
        else:
            fixed.append(it)
    items = fixed
    n = len(items)
    for k, it in enumerate(items):
        ex = it[2] if len(it) > 2 else {}
        sid = f"L{line:02d}" + ("abcd"[k] if n > 1 else "")
        shot(sid, [line], it[0], it[1], frac=[round(k / n, 4), round((k + 1) / n, 4)] if n > 1 else None, **ex)


def card(text, sub="", t=0.15, pos="tr", **kw):
    return dict({"text": text, "sub": sub, "t": t, "pos": pos}, **kw)


def lab(text, at, t=0.3, **kw):
    return dict({"text": text, "t": t, "at": [round(v, 3) for v in at]}, **kw)


def C(*cards):  return {"cards": list(cards)}
def Lb(*labs):  return {"labels": list(labs)}
def X(*ds):
    out = {}
    for d in ds:
        for k, v in d.items():
            out.setdefault(k, []).extend(v)
    return out


def dur(i):
    return LINES[i]["end"] - LINES[i]["start"]


def sec(line, n=1):
    return dur(line) / n


# ---------------------------------------------------------------- recurring poses (sea frame)
REST = 101.6
D_UW = 13.0                                        # under way at periscope depth (the exercise)
def B(x, y=0.0, z=0.0, d=D_UW):                    # a point of the boat (boat frame) in the sea frame at depth d
    return (x, y, z - d)


def run(sec_, v=5.0, x0=0.0):
    """The boat under way: x moves at about 10 knots over the shot."""
    return [[0, x0], [1, x0 + v * sec_]]


UNDER = dict(env="under", depth=D_UW, props=1.6)
VOID = dict(env="void", depth=40.0)
DEEP = dict(env="deep", depth="rest")
WRECK = dict(env="deep", depth="rest", wreck=1.0, tube_open=True)
TUBE4 = (12.0, -2.15, 3.1)
SEAM = (12.75, -2.15, 3.42)
BREECH = (7.0, -2.15, 3.1)
GAUGE = (7.6, 2.62, 1.75)
BLOWV = (5.6, 2.9, 1.35)
SHELF = (11.55, -1.1, 1.25)
NOTE = (11.54, -0.85, 1.28)
CLOCK = (11.85, -2.0, 2.4)
HATCH = (6.0, 0.0, 5.4)
SITE = (2.7, -20.2, 0.3)
LOOP_POS, LOOP_LOOK = [92.0, -48.0, -97.0], [40.0, 0.0, -101.0]       # flash-forward start pose = last frame
N9 = dict(lights=0.0, lamp=0.8, water=0.35)                            # the ninth compartment after the blasts

# ================================================================ CH0 HOOK
# flash-forward: the second blast's gas bubble tearing the bow open on the seabed; the event clock holds briefly
S.append({"id": "flash", "flash": True, "seconds": 1.0, "lines": [],
          "hero_args": sea(**DEEP, blast2_at=0.12, freeze=[0.32, 0.62], tube_open=True),
          "camera": cam(LOOP_POS, LOOP_LOOK, [89.0, -45.5, -97.6], [40.0, 0.0, -101.0], lens=30)})
P(0,
  (chem(mode="bottle", pour=[[0, 0.35], [1, 1.0]], stream=[[0, 0.0], [0.35, 1.0]], fizz=[[0, 0.0], [1, 0.35]]),
   orb((0.04, 0.0, 0.06), 0.42, -22, 18, 45, az1=-14, d1=0.38)),
  (sea(**UNDER, x=run(sec(0, 3))), orb(B(10, 0, 0), 110, -40, -6, 30, az1=-30, tgt1=B(18, 0, 0))),
  (chem(mode="bottle", pour=1.0, stream=1.0, fizz=[[0, 0.35], [1, 0.8]]), orb((0.0, 0.0, 0.02), 0.26, 20, 32, 50, az1=28, d1=0.23)))
P(1,
  (chem(mode="bottle", pour=[[0, 0.0], [1, 0.25]], fizz=0.8), orb((0.12, 0.0, 0.1), 0.34, -36, 10, 50, az1=-26),
   Lb(lab("hydrogen peroxide", (0.12, -0.03, 0.2), 0.2))),
  (torp(view="torpedo", glow={"htp": [[0, 0.0], [0.4, 1.0]]}), orb((0.8, 0.0, 0.0), 9.5, -12, 12, 30, az1=-4),
   Lb(lab("torpedo", (-3.5, 0.0, 0.5), 0.3))))
P(2, (sea(**UNDER, x=run(sec(2))), orb(B(30, 0, 0), 70, 70, -14, 28, az1=58, tgt1=B(45, 0, 0))))
P(3, (sea(**VOID, cut="half", lights=1.0), orb(B(20, 0, 0, 40), 120, -18, 12, 30, d1=80, az1=-10)))

# ================================================================ CH1 THE GIANT
P(4,
  (data(mode="map"), orb(SITE, 70, 0, 62, 35, d1=40, tgt1=(2.7, -18.0, 0.3)), C(card("AUGUST 12, 2000", "", 0.2))),
  (sea(env="surface", depth=D_UW, props=1.6, x=run(sec(4, 2))), orb((0, 0, 3), 230, -50, 9, 32, az1=-42), C(card("BARENTS SEA", "", 0.15))))
P(5,
  (sea(**UNDER, x=run(sec(5, 2))), orb(B(5, 0, 0), 105, -6, 2, 24, tgt1=B(15, 0, 0), az1=2)),
  (sea(**UNDER, x=run(sec(5, 2), x0=15.0)), orb(B(20, 0, 0), 110, -60, -3, 28, az1=-50, tgt1=B(30, 0, 0)), C(card("154 METERS", "", 0.3))))
P(6, (sea(env="surface", depth=8.0, props=1.6, x=run(sec(6))), orb((0, 0, -4), 200, -20, 55, 32, az1=-10)),
  C(card("1.5 FOOTBALL FIELDS", "", 0.2)))
P(7,
  (sea(env="under", depth=30.0, props=1.6, x=run(sec(7, 2)), warship={"x": 120.0, "y": 40.0, "heading": 15}),
   cam([-90, -60, -40], [60, 20, -8], [-80, -56, -38], [70, 20, -8], lens=26)),
  (sea(**UNDER, x=run(sec(7, 2), x0=8.0)), orb(B(85, 0, 0), 60, 40, 6, 30, az1=26, tgt1=B(95, 0, 0))))
P(8,
  (sea(**VOID), orb(B(10, 0, 0, 40), 105, -30, 14, 30, az1=-22)),
  (sea(**VOID, cut="pressure"), orb(B(20, 0, 0, 40), 60, -26, 16, 30, az1=-16),
   Lb(lab("light outer hull", B(20, -9.0, 5.0, 40), 0.3))),
  (sea(**VOID, cut="half"), orb(B(25, 0, 0, 40), 34, -14, 20, 30, az1=-6),
   Lb(lab("pressure hull", B(25, -1.0, -4.6, 40), 0.3))))
P(9,
  (sea(**VOID, cut="half", lights=1.0), orb(B(0, 0, 0, 40), 110, -6, 26, 28, az1=4),
   Lb(lab("heavy steel walls", B(16, 0, 4.0, 40), 0.4))),
  (sea(**VOID, cut="half", lights=1.0, flood={"3": [[0, 0.0], [1, 0.7]]}), orb(B(32, 0, 0, 40), 38, -20, 14, 30, az1=-10),
   Lb(lab("sealed off", B(37, 0, 4.0, 40), 0.6))))
P(10,
  (sea(**VOID, cut="half", lights=1.0), orb(B(9, 0, 0, 40), 30, -18, 16, 30, az1=-8),
   Lb(lab("two nuclear reactors", B(9, 0, 3.5, 40), 0.2))),
  (sea(**VOID, cut="half", lights=1.0, props=1.6), orb(B(-45, 0, 0, 40), 55, -34, 10, 30, az1=-24, tgt1=B(-55, 0, 0, 40)),
   Lb(lab("the turbines", B(-17, 0, 3.0, 40), 0.2), lab("propellers", B(-74, -3.4, -0.6, 40), 0.9))))
P(11, (sea(**VOID, cut="half", lights=1.0), orb(B(54, 0, 0, 40), 32, -30, 14, 30, az1=-20),
       Lb(lab("the torpedo room", B(54, 0, 3.5, 40), 0.25))))
P(12,
  (sea(env="surface", depth=D_UW, props=1.6, x=run(sec(12, 2)), warship={"x": -450.0, "y": 650.0, "heading": 30}),
   cam([150, -160, 16], [-300, 500, 0], [140, -150, 15], [-320, 500, 0], lens=38)),
  (sea(env="under", depth=25.0, props=1.6, x=run(sec(12, 2))), orb(B(40, 0, 0, 25), 50, -110, -10, 28, az1=-120)))
P(13,
  (ctrl(depth=20.0), cam([1.0, -1.2, 1.7], [8.0, 1.0, 1.5], [1.4, -1.1, 1.7], [8.0, 1.2, 1.5], lens=22)),
  (sea(**UNDER, x=run(sec(13, 2))), orb(B(22, 0, 9, D_UW), 46, -40, 10, 30, az1=-30, tgt1=B(30, 0, 9, D_UW))))
P(14, (sea(env="under", depth=20.0, props=1.6, x=run(sec(14)), warship={"x": 420.0, "y": 60.0, "heading": 5}),
       cam([-60, -50, -26], [300, 50, -6], [-50, -48, -26], [310, 50, -6], lens=30),
       Lb(lab("a warship on the surface", (330, 60, -4), 0.4))))
P(15,
  (torp(view="room"), cam([1.2, 1.5, 2.2], [9.0, -2.6, 1.9], [1.6, 1.4, 2.2], [9.0, -2.4, 1.9], lens=20)),
  (torp(view="room"), cam([3.5, -0.6, 1.3], [1.2, -3.2, 1.6], [3.7, -0.4, 1.4], [1.4, -3.2, 1.6], lens=26),
   Lb(lab("real combat weapons", (1.0, -3.1, 2.4), 0.3))))

# ================================================================ CH2 THE TORPEDO
P(16, (torp(view="torpedo"), orb((0, 0, 0), 12.0, 0, 8, 30, az1=8),
       Lb(lab("eleven meters long", (0.0, 0.0, 0.9), 0.3), lab("sixty-five centimeters wide", (5.5, 0.0, -0.6), 1.6))))
P(17, (torp(view="torpedo", glow={"htp": [[0.5, 0.0], [1, 0.6]], "kero": [[0.5, 0.0], [1, 0.6]]}),
       orb((4.5, 0.0, 0.0), 4.2, 40, 12, 32, az1=30, tgt1=(3.0, 0, 0)), Lb(lab("no warhead", (4.6, 0.0, 0.5), 0.2))))
P(18, (torp(view="torpedo", glow={"kero": [[0, 0.0], [0.12, 1.0], [0.5, 1.0], [0.62, 0.2]], "htp": [[0, 0.0], [0.5, 0.0], [0.65, 1.0]]}),
       orb((-0.5, 0.0, 0.0), 4.6, -20, 14, 32, az1=-8, tgt1=(1.0, 0, 0)),
       Lb(lab("kerosene", (-1.2, 0.0, 0.5), 0.15), lab("high-test peroxide", (1.3, 0.0, 0.5), 1.8))))
P(19,
  (chem(mode="bottle", fizz=0.5), orb((0.1, 0.0, 0.1), 0.45, 30, 14, 45, az1=22), Lb(lab("a first aid bottle", (0.12, -0.03, 0.22), 0.3))),
  (torp(view="torpedo", glow={"htp": 1.0}), orb((1.3, 0.0, 0.0), 3.0, -36, 18, 32, az1=-24), Lb(lab("many times stronger", (1.3, 0.0, 0.5), 0.4))))
P(20, (torp(view="torpedo", glow={"htp": 1.0}), orb((1.3, 0.0, 0.0), 5.5, 24, 30, 32, az1=16), Lb(lab("about a ton", (1.3, 0.0, 0.5), 0.2))))
P(21,
  (chem(mode="bottle", pour=1.0, stream=1.0, fizz=[[0, 0.5], [1, 0.9]]), orb((0.0, 0.0, 0.02), 0.3, -10, 40, 50, az1=0),
   Lb(lab("the weak kind fizzes", (0.0, -0.04, 0.06), 0.3))),
  (chem(mode="molecules", rate=[[0, 0.2], [1, 1.0]], heat=[[0, 0.0], [1, 0.5]]), orb((0, 0, 1.2), 11.0, 0, 24, 35, az1=10),
   Lb(lab("steam and pure oxygen", (1.5, -1.0, 3.6), 0.9))),
  (chem(mode="molecules", rate=1.0, heat=[[0, 0.5], [1, 1.0]]), orb((0, 0, 0.8), 7.0, -30, 16, 35, az1=-20),
   Lb(lab("extremely hot", (0.0, -1.5, 0.3), 0.4))))
P(22,
  (chem(mode="molecules", rate=0.6, heat=0.6), orb((0, 0, 0.6), 9.0, 30, 30, 35, az1=20), Lb(lab("copper and brass", (2.5, -2.0, 0.2), 0.3))),
  (chem(mode="molecules", rate=1.0, heat=0.6), orb((0, 0, 1.4), 6.0, -10, 8, 35, az1=0), Lb(lab("not used up", (0.0, -2.0, 0.1), 0.5))))
P(23,
  (torp(view="torpedo", glow={"htp": 0.6}, flow=[[0, 0.0], [0.3, 1.0]]), orb((-0.2, 0.0, 0.0), 6.0, -14, 14, 32, az1=-4),
   Lb(lab("its own oxygen", (1.3, 0.0, 0.5), 0.3))),
  (torp(view="torpedo", flow=1.0, glow={"comb": [[0, 0.0], [0.4, 1.0]]}), orb((-2.1, 0.0, 0.0), 3.2, 20, 16, 32, az1=10),
   Lb(lab("burn fuel underwater", (-2.1, 0.0, 0.5), 0.4))))
P(24,
  (torp(view="torpedo", flow=1.0, glow={"engine": 1.0, "comb": 1.0}, props=[[0, 0.0], [1, 6.0]]), orb((-3.4, 0.0, 0.0), 3.6, -30, 12, 32, az1=-20),
   Lb(lab("hot gas", (-2.1, 0.0, 0.5), 0.2), lab("engine", (-3.4, 0.0, 0.5), 1.0))),
  (torp(view="torpedo", flow=1.0, glow={"engine": 1.0}, props=8.0), orb((-5.2, 0.0, 0.0), 3.0, -70, 8, 32, az1=-58),
   Lb(lab("propellers", (-5.3, 0.0, 0.5), 0.3))))
P(25, (torp(view="torpedo", glow={"htp": 1.0, "seam": [[0, 0.0], [1, 0.5]]}), orb((0.0, 0.0, 0.2), 2.4, 12, 22, 35, az1=4, d1=2.0),
       Lb(lab("inside its tank", (1.0, 0.0, 0.5), 0.2))))
P(26,
  (data(mode="map"), orb((-12.0, -26.0, 0.3), 46, -30, 58, 35, az1=-20, d1=34), C(card("1955", "", 0.3))),
  (data(mode="map"), orb((-19.4, -27.9, 0.3), 22, 14, 66, 35, az1=6), Lb(lab("Britain", (-19.4, -27.9, 0.3), 0.2))))
P(27, (torp(view="torpedo", glow={"htp": 0.8}), orb((0.0, 0.0, 0.0), 10.0, 160, 14, 30, az1=168)))

# ================================================================ CH3 THE LEAK
P(28,
  (torp(view="room"), cam([2.0, -0.6, 2.4], [7.0, -2.15, 3.0], [2.6, -0.8, 2.5], [7.0, -2.15, 3.1], lens=24), C(card("11:28 AM", "", 0.2))),
  (torp(view="tube"), orb((12.6, -2.15, 3.1), 9.5, -4, 14, 28, az1=6), Lb(lab("in its tube", (14.0, -2.4, 3.6), 0.4))))
P(29,
  (torp(view="tube", glow={"seam": [[0, 0.0], [0.5, 1.0]]}), orb(SEAM, 2.6, -16, 12, 35, az1=-6),
   Lb(lab("a faulty weld", (12.75, -2.15, 3.5), 0.4))),
  (torp(view="tube", glow={"seam": 1.0}, leak=[[0, 0.0], [1, 0.5]]), orb(SEAM, 1.3, 20, 8, 40, az1=10, d1=1.1),
   Lb(lab("peroxide tank", (13.6, -2.15, 3.5), 0.3))))
P(30, (torp(view="tube", leak=[[0, 0.5], [1, 1.0]], fizz=[[0, 0.0], [1, 0.6]]), orb((12.9, -2.15, 2.9), 1.9, -36, -6, 35, az1=-26),
       Lb(lab("touches the metal", (12.9, -2.15, 2.78), 0.6))))
P(31,
  (chem(mode="molecules", rate=1.0, heat=[[0, 0.3], [1, 0.9]]), orb((0, 0, 1.0), 8.0, 40, 18, 35, az1=30),
   Lb(lab("steam, oxygen and heat", (0.0, -1.0, 3.2), 0.3))),
  (torp(view="tube", leak=1.0, fizz=1.0, gas=[[0, 0.1], [1, 0.6]]), orb((12.5, -2.15, 3.1), 3.6, 10, 14, 32, az1=18)))
P(32, (chem(mode="tank", pressure=[[0, 0.2], [1, 0.9]]), orb((0.2, 0.0, 0.3), 3.6, -10, 14, 35, az1=0),
       Lb(lab("nowhere to go", (0.0, 0.0, 0.85), 0.5))))
P(33,
  (torp(view="tube", fizz=1.0, gas=1.0, kero=[[0, 0.0], [0.55, 1.0]]), orb((11.9, -2.15, 3.1), 2.4, -20, 10, 35, az1=-10),
   Lb(lab("the kerosene tank", (11.9, -2.15, 3.55), 0.2))),
  (torp(view="tube", fizz=1.0, gas=1.0, kero=1.0, glow={"kero": [[0, 0.3], [1, 1.0]], "comb": [[0, 0.0], [1, 0.8]]}),
   orb((11.6, -2.15, 3.1), 1.8, 26, 18, 38, az1=34)))
P(34,
  (torp(view="room", lights=[[0, 1.0], [0.3, 1.0], [0.36, 0.3]], blast_at=0.35, fire=[[0, 0.0], [0.25, 0.0], [0.3, 1.0]], doors="closed"),
   cam([1.4, 0.8, 2.0], [7.0, -2.0, 2.8], [1.3, 0.9, 2.0], [7.0, -2.0, 2.8], lens=22), C(card("UP TO 250 kg TNT", "", 0.6))),
  (sea(env="under", depth=25.0, props=0.5, blast1_at=0.15, tube_open=True), orb(B(66, -4, 1, 25), 70, -60, 4, 30, az1=-52)))
P(35,
  (torp(view="tube", doors="open", fire=1.0, smoke=0.4, torp_in=False), orb(BREECH, 3.6, -40, 10, 30, az1=-30),
   Lb(lab("the inner one", (7.0, -2.15, 3.6), 0.2))),
  (torp(view="tube", doors="open", fire=0.6, torp_in=False), orb((19.4, -2.15, 3.1), 4.0, 30, 6, 30, az1=40),
   Lb(lab("the outer one", (19.4, -2.15, 3.6), 0.2))))
P(36,
  (torp(view="room", lights=0.3, doors="open", fire=1.0, smoke=0.5), cam([1.0, 2.6, 1.8], [10.0, -1.0, 1.5], [1.3, 2.4, 1.9], [10.0, -1.2, 1.5], lens=20)),
  (torp(view="room", lights=0.3, doors="open", fire=1.0, smoke=0.6, wall=[[0, 0.0], [0.7, 1.0]]), cam([9.0, 1.6, 2.6], [0.0, -0.4, 2.1], [8.6, 1.5, 2.6], [0.0, -0.4, 2.1], lens=20),
   Lb(lab("the steel wall", (0.1, 0.0, 3.2), 0.3))),
  (ctrl(depth=25.0, lights=0.5, red=0.6, smoke=[[0, 0.3], [1, 0.8]], wall=1.0, flicker=1), cam([0.8, -1.0, 2.0], [10.0, 0.5, 1.6], [1.2, -0.9, 2.0], [10.0, 0.5, 1.6], lens=22),
   Lb(lab("the control room", (9.6, -1.0, 2.6), 0.3))))
P(37,
  (ctrl(depth=25.0, lights=0.45, red=0.6, smoke=0.8, wall=1.0, flicker=1), cam([8.6, -1.6, 1.6], [3.0, 1.0, 0.8], [8.4, -1.5, 1.6], [3.0, 1.0, 0.8], lens=24)),
  (ctrl(depth=25.0, lights=0.45, red=0.6, smoke=0.8, wall=1.0), orb((5.6, 2.9, 1.3), 1.6, 20, 14, 32, az1=10)))
P(38,
  (sea(**VOID, cut="pressure", ballast=1.0), orb(B(20, 0, 3, 40), 75, -24, 18, 30, az1=-16),
   Lb(lab("ballast tanks", B(55, -6.0, 2.0, 40), 0.3))),
  (sea(**VOID, cut="pressure", ballast=1.0, blow=[[0, 0.0], [1, 1.0]]), orb(B(52, 0, 2, 40), 34, -40, 14, 30, az1=-30),
   Lb(lab("compressed air", B(50, 0.0, 6.5, 40), 0.3))),
  (ctrl(depth=30.0, lights=0.45, red=0.5, smoke=0.7), orb((5.6, 2.9, 1.35), 1.9, -20, 10, 35, az1=-12),
   Lb(lab("no one is left to do it", (5.6, 2.9, 1.75), 0.3))))
P(39, (torp(view="room", lights=0.3, doors="open", fire=0.4, smoke=0.6, inflow=1.0, flood=[[0, 0.05], [1, 0.3]]), cam([2.0, 1.8, 1.6], [7.0, -2.15, 2.6], [2.2, 1.6, 1.5], [7.0, -2.15, 2.4], lens=22)))
P(40,
  (sea(env="under", depth=[[0, 25.0], [1, 46.0]], pitch=[[0, -2.0], [1, -9.0]], tube_open=True), orb(B(10, 0, 0, 34), 140, -70, -4, 28, az1=-62, tgt1=B(10, 0, 0, 40))),
  (ctrl(depth=[[0, 46.0], [1, 98.0]], lights=0.5, red=0.5, smoke=0.4), orb(GAUGE, 1.3, -8, 4, 38, az1=0, d1=1.1),
   C(card("", "DEPTH", 0.0, count=[46, 98, 0.1, 1.0], fmt="{} m"))))
P(41,
  (sea(env="deep", depth=[[0, 92.0], [1, REST]], pitch=[[0, -6.0], [1, 0.0]], tube_open=True), orb(B(10, 0, 0, 100), 120, -30, 4, 28, az1=-22),
   C(card("~100 m", "DEPTH", 0.2))),
  (sea(**DEEP, tube_open=True), orb(B(20, -6, 2, REST), 62, -14, 10, 30, az1=-6),
   C(card("~100 t per m²", "PRESSURE", 0.2))))

# ================================================================ CH4 THE SECOND BLAST
P(42, (torp(view="room", lights=0.3, doors="open", fire=0.7, smoke=0.6, flood=0.3), cam([2.0, 1.6, 1.4], [1.0, -3.2, 1.7], [2.2, 1.2, 1.4], [1.6, -3.2, 1.8], lens=22),
       Lb(lab("real warheads", (1.2, -3.1, 2.3), 0.4))))
P(43, (torp(view="room", lights=0.3, doors="open", fire=1.0, smoke=0.7, flood=0.3), cam([6.0, 2.4, 2.6], [3.0, -2.4, 1.0], [5.8, 2.5, 2.5], [3.2, -2.4, 1.0], lens=22)))
P(44,
  (torp(view="room", lights=0.3, doors="open", fire=1.0, smoke=0.6, flood=0.3, heat=[[0, 0.0], [1, 0.5]]), cam([3.0, -0.4, 1.0], [1.0, -3.2, 1.9], [3.2, -0.5, 1.1], [1.0, -3.2, 1.9], lens=26),
   Lb(lab("heat soaks in", (2.0, -3.1, 2.4), 0.4))),
  (torp(view="room", lights=0.3, doors="open", fire=1.0, smoke=0.6, flood=0.3, heat=[[0, 0.5], [1, 1.0]]), cam([4.5, 2.0, 2.4], [2.0, -3.0, 1.2], [4.3, 2.0, 2.4], [2.0, -3.0, 1.2], lens=24),
   C(card("~2 MINUTES", "", 0.3))))
P(45,
  (torp(view="room", lights=0.3, doors="open", fire=1.0, smoke=0.7, flood=0.3, heat=1.0), cam([8.5, 1.4, 2.8], [2.0, -2.6, 1.4], [8.3, 1.2, 2.7], [2.0, -2.6, 1.4], lens=22),
   C(card("2 MIN 15 S", "AFTER THE FIRST EXPLOSION", 0.2))),
  (sea(**DEEP, tube_open=True, blast2_at=0.45), orb(B(50, 0, 0, REST), 90, -48, 8, 30, az1=-44)))
P(46,
  (sea(**DEEP, tube_open=True, blast2_at=-0.25), orb(B(58, 0, 4, REST), 120, 40, 12, 30, az1=34), C(card("~250×", "THE FIRST BLAST", 0.3))),
  (sea(**DEEP, tube_open=True, blast2_at=-1.0), orb(B(55, 0, 20, REST), 110, -20, 16, 28, az1=-14, tgt1=B(55, 0, 30, REST)),
   Lb(lab("several tons of TNT", B(58, 0, 30, REST), 0.3))))
P(47,
  (data(mode="seismo", events=[[-200.0, 0.0], [0.25, 1.0]], drum_speed=0.3), orb((0.0, -0.05, 0.3), 0.6, -24, 26, 40, az1=-14),
   C(card("NORSAR, NORWAY", "SEISMIC STATION", 0.2))),
  (data(mode="map", ring=[[0, 0.15], [1, 0.75]], line=[[0, 0.0], [1, 1.0]]), orb((0.0, 0.0, 0.3), 95, 0, 70, 35, az1=8),
   Lb(lab("Alaska", (-1.0, 25.2, 0.3), 1.2))))
P(48,
  (sea(**WRECK), orb(B(66, -4, 1, REST), 40, -40, 12, 30, az1=-30), Lb(lab("a huge hole", B(60, -9.0, 3.0, REST), 0.3))),
  (sea(**WRECK), orb(B(55, 0, 0, REST), 60, -80, 18, 30, az1=-72)))
P(49, (sea(**WRECK), orb(B(30, 0, 0, REST), 120, -20, 14, 28, az1=-15, d1=112)))
P(50, (sea(env="void", depth=40.0, cut="half", lights=0.0, wreck=1.0, tube_open=True), orb(B(9, 0, 0, 40), 34, -24, 14, 30, az1=-16),
       Lb(lab("the two reactors shut down", B(9, 0, 3.5, 40), 0.3))))
P(51, (sea(**WRECK), orb(B(35, 0, 0, REST), 95, 20, 34, 28, az1=26)))

# ================================================================ CH5 THE NINTH COMPARTMENT (respectful: slow, quiet)
P(52,
  (sea(env="void", depth=40.0, cut="half", wreck=1.0, tube_open=True, flood={"1": 1.0, "2": 1.0, "3": 1.0}), orb(B(20, 0, 0, 40), 100, -12, 20, 28, az1=-6),
   Lb(lab("the steel walls", B(37, 0, 4.0, 40), 0.3))),
  (sea(env="void", depth=40.0, cut="half", wreck=1.0, tube_open=True, flood={"1": 1.0, "2": 1.0, "3": 1.0}, lights=0.2), orb(B(-30, 0, 0, 40), 60, -16, 14, 28, az1=-10)))
P(53, (sea(env="void", depth=40.0, cut="half", wreck=1.0, tube_open=True, lights=[[0, 0.0], [1, 0.3]]), orb(B(-44, 0, 0, 40), 30, -20, 12, 30, az1=-12),
       Lb(lab("the ninth compartment", B(-44, 0, 3.8, 40), 0.3))))
P(54, (ninth(**N9), cam([1.0, 0.8, 2.0], [10.0, -0.4, 1.0], [1.4, 0.7, 2.0], [10.0, -0.4, 1.0], lens=22)))
P(55, (ninth(**N9), cam([8.0, 1.2, 1.6], [12.0, 0.0, 1.2], [8.3, 1.1, 1.6], [12.0, 0.0, 1.2], lens=26)))
P(56,
  (ninth(**N9), orb(NOTE, 0.9, -50, 30, 38, az1=-40)),
  (ninth(**N9), orb(NOTE, 0.36, -20, 60, 45, az1=-12), Lb(lab("twenty-three men", (11.54, -0.82, 1.32), 0.4))))
P(57,
  (ninth(**N9), orb(CLOCK, 0.9, -70, 4, 40, az1=-62), C(card("15:45", "", 0.3))),
  (ninth(lights=0.0, lamp=[[0, 0.8], [1, 0.4]], water=0.35), orb(NOTE, 0.6, 30, 40, 40, az1=20)))
P(58,
  (ninth(**N9), cam([6.6, -0.9, 1.3], [6.0, 0.0, 5.0], [6.5, -0.8, 1.3], [6.0, 0.0, 5.2], lens=22), Lb(lab("an escape hatch", (6.0, 0.0, 5.0), 0.4))),
  (sea(**WRECK), orb(B(-45, 0, 7.2, REST), 22, -30, 26, 30, az1=-22)))
P(59,
  (ninth(lights=0.0, lamp=[[0, 0.8], [1, 0.6]], water=[[0, 0.35], [1, 0.5]], frost=0.4), cam([2.0, -1.2, 1.5], [9.0, 0.6, 0.6], [2.3, -1.2, 1.5], [9.0, 0.6, 0.6], lens=22)),
  (ninth(lights=0.0, lamp=0.6, water=0.5, frost=0.5), orb((4.0, -1.8, 0.2), 1.6, 160, 24, 35, az1=150),
   Lb(lab("seawater", (4.0, -1.8, 0.25), 0.3))))
P(60, (ninth(lights=0.0, lamp=[[0, 0.6], [1, 0.45]], water=0.5, frost=0.5), cam([10.6, 1.5, 2.2], [1.0, -0.6, 1.0], [10.4, 1.4, 2.2], [1.0, -0.6, 1.0], lens=22)))
P(61, (ninth(lights=0.0, lamp=0.45, water=0.5, frost=0.5), orb((11.55, -1.05, 1.4), 0.8, -40, 16, 40, az1=-30)))
P(62,
  (ninth(lights=0.0, lamp=0.45, water=0.5, frost=0.5), orb((11.55, -1.05, 1.4), 0.95, -58, 20, 40, az1=-50), Lb(lab("chemical cartridges", (11.55, -1.05, 1.55), 0.3))),
  (ninth(lights=0.0, lamp=0.45, water=0.5, frost=0.5), orb((11.55, -1.05, 1.45), 0.45, -60, 30, 45, az1=-50), Lb(lab("releases oxygen", (11.55, -1.05, 1.6), 0.3))),
  (ninth(lights=0.0, lamp=0.45, water=0.5, frost=0.5), orb((11.55, -1.05, 1.45), 0.7, 50, 20, 40, az1=40), Lb(lab("soaks up the carbon dioxide", (11.55, -1.05, 1.6), 0.3))))
P(63,
  (ninth(lights=0.0, lamp=0.45, water=0.5, frost=0.5), orb((11.55, -1.05, 1.42), 0.5, 30, 6, 45, az1=20)),
  (ninth(lights=0.0, lamp=0.45, water=0.5, frost=0.5), orb((10.9, -1.25, 0.5), 1.3, -30, 24, 38, az1=-20), Lb(lab("water", (10.9, -1.25, 0.5), 0.4))))
P(64, (ninth(lights=0.0, lamp=0.45, water=0.5, frost=0.5, cartridge=[[0, 0.0], [1, 1.0]], react=[[0, 0.0], [0.7, 0.0], [1, 0.6]]),
       orb((11.2, -1.2, 0.8), 1.8, -50, 12, 35, az1=-44), Lb(lab("the oily seawater", (10.6, -1.6, 0.5), 0.3))))
P(65,
  (ninth(lights=0.0, lamp=0.45, water=0.5, cartridge=1.0, react=1.0, flash=[[0, 0.0], [0.35, 0.0], [1, 1.0]]),
   cam([2.0, 0.6, 1.6], [10.5, -1.0, 0.6], [2.1, 0.6, 1.6], [10.5, -1.0, 0.6], lens=22)),
  (ninth(lights=0.0, lamp=[[0, 0.45], [0.6, 0.0]], water=0.5, cartridge=1.0, flash=[[0, 1.0], [0.6, 0.0]]),
   cam([10.0, 1.4, 2.0], [1.0, -0.4, 1.0], [9.8, 1.4, 2.0], [1.0, -0.4, 1.0], lens=22)))
P(66, (ninth(lights=0.0, lamp=0.0, water=0.5, cartridge=1.0, frost=0.6), orb(CLOCK, 1.2, -60, 0, 38, az1=-54), C(card("MORE THAN 6 HOURS", "", 0.3))))

# ================================================================ CH6 THE RESCUE
P(67,
  (sea(env="surface", depth=REST, seabed=False, warship={"x": 0.0, "y": 300.0, "heading": 70}), orb((0.0, 300.0, 6.0), 520, -30, 8, 35, az1=-24)),
  (sea(env="surface", depth=REST, seabed=False), orb((0.0, 0.0, 0.0), 300, 40, 14, 30, az1=50)),
  (sea(env="surface", depth=REST, seabed=False, warship={"x": 600.0, "y": 550.0, "heading": 200}), cam([0, -150, 20], [600, 550, 8], [0, -140, 20], [600, 550, 8], lens=45),
   C(card("MORE THAN 6 HOURS", "AFTER THE EXPLOSIONS", 0.3))))
P(68,
  (sea(**WRECK, rescue=[[0, 0.0], [1, 0.55]]), orb(B(-45, 0, 7, REST), 30, -50, 12, 30, az1=-40), Lb(lab("the rear hatch", B(-45, 0, 7.2, REST), 0.4))),
  (sea(**WRECK, rescue=[[0, 0.55], [1, 1.0]]), orb(B(-45, 0, 7, REST), 24, 40, 18, 30, az1=30), Lb(lab("they failed", B(-45, -4, 12, REST), 0.6))))
P(69, (data(mode="map", help=[[0, 0.0], [1, 1.0]], hold=1.0), orb((-8.0, -24.0, 0.3), 40, -10, 60, 35, az1=0),
       Lb(lab("Britain", (-19.4, -27.9, 0.3), 0.2), lab("Norway", (-8.9, -25.1, 0.3), 0.6))))
P(70, (data(mode="map", help=1.0, hold=1.0), orb((-3.0, -22.0, 0.3), 26, 30, 50, 35, az1=22)))
P(71,
  (sea(**WRECK), orb(B(-45, 0, 7, REST), 18, 140, 22, 30, az1=150)),
  (ninth(lights=0.0, lamp=0.0, flooded=1.0, hatch=[[0, 0.0], [1, 1.0]]), cam([2.0, -0.8, 1.6], [6.0, 0.0, 4.2], [2.2, -0.8, 1.6], [6.0, 0.0, 4.4], lens=22)))
P(72, (ninth(lights=0.0, lamp=0.0, flooded=1.0, hatch=1.0), cam([2.0, 0.8, 2.0], [9.0, -0.4, 1.2], [2.2, 0.7, 2.0], [9.0, -0.4, 1.2], lens=22)))
P(73, (sea(**WRECK), orb(B(0, 0, 0, REST), 150, 10, 20, 28, az1=14), C(card("9 DAYS", "AFTER THE SINKING", 0.2))))

# ================================================================ CH7 AFTER
P(74,
  (sea(**WRECK, saw=[[0, 0.0], [1, 1.0]]), orb(B(42, 0, 0, REST), 50, -40, 18, 30, az1=-30), C(card("OCTOBER 2001", "", 0.2))),
  (sea(env="under", depth=REST, wreck=1.0, tube_open=True, barge=[[0, 0.0], [1, 0.35]], seabed=True), orb(B(0, 0, 0, REST), 150, -30, 6, 28, az1=-24, tgt1=B(0, 0, 0, 80)),
   Lb(lab("the shattered bow", B(60, 0, 6, REST), 0.3))),
  (sea(env="under", depth=REST, wreck=1.0, tube_open=True, barge=[[0, 0.35], [1, 1.0]], seabed=True), orb((0.0, 0.0, -30.0), 170, -60, -4, 26, az1=-52, tgt1=(0.0, 0.0, -18.0))))
P(75,
  (torp(view="torpedo", glow={"htp": 0.6, "seam": [[0, 0.0], [0.5, 1.0]]}), orb((0.0, 0.0, 0.0), 6.0, -20, 18, 30, az1=-10)),
  (torp(view="tube", glow={"seam": 1.0}), orb(SEAM, 2.2, 30, 16, 35, az1=20), Lb(lab("the middle of the practice torpedo", (12.75, -2.15, 3.5), 0.3))))
P(76,
  (sea(**WRECK, ghost=[[0, 0.0], [1, 0.8]]), orb(B(20, 0, 0, REST), 150, -50, 16, 28, az1=-44), Lb(lab("a foreign submarine", B(-20, -60, 10, REST), 0.6))),
  (sea(**WRECK, ghost=0.8), orb(B(40, -30, 4, REST), 70, 60, 10, 30, az1=52)))
P(77,
  (sea(**WRECK, ghost=[[0, 0.8], [1, 0.0]]), orb(B(20, -20, 0, REST), 130, -20, 22, 28, az1=-14), Lb(lab("no sign of one", B(-20, -60, 10, REST), 0.3))),
  (torp(view="tube", leak=[[0, 0.0], [1, 0.7]], glow={"seam": 1.0}), orb(SEAM, 1.6, -30, 10, 38, az1=-20), Lb(lab("a peroxide leak", (12.75, -2.15, 3.5), 0.3))))
P(78, (sea(env="surface", depth=REST, seabed=False, warship={"x": -400.0, "y": 500.0, "heading": 120}), orb((-400.0, 500.0, 8.0), 700, 30, 4, 40, az1=36)))
P(79, (torp(view="torpedo"), orb((0.0, 0.0, 0.0), 8.0, -150, 20, 30, az1=-160, d1=11.0)))
P(80, (sea(**WRECK), orb(B(20, 0, 0, REST), 70, 200, 16, 28, az1=206)))
P(81,
  (sea(**UNDER, x=run(sec(81, 2))), orb(B(0, 0, 0), 115, -58, -2, 24, az1=-50, tgt1=B(10, 0, 0))),
  (sea(**UNDER, x=run(sec(81, 2), x0=10.0)), orb(B(80, 0, 0), 55, 50, 2, 30, az1=36, tgt1=B(92, 0, 0)),
   Lb(lab("made to sink aircraft carriers", B(90, 0, 8), 0.3))))
# the last shot glides INTO the flash-forward's first pose: same set and view, so the video loops
P(82,
  (chem(mode="bottle", pour=1.0, stream=1.0, fizz=0.9), orb((0.0, 0.0, 0.02), 0.32, -40, 30, 45, az1=-30),
   Lb(lab("the same chemical you put on a cut", (0.0, -0.05, 0.08), 0.4))),
  (sea(**DEEP, tube_open=True), cam([112.0, -66.0, -94.0], LOOP_LOOK, LOOP_POS, LOOP_LOOK, lens=30)))

# ================================================================ sound: real sounds, subtle; continuous ones quiet
events = []


def ev(sid, t, kind, gain, dur=None):
    e = {"shot": sid, "t": round(t, 3), "kind": kind, "gain": gain}
    if dur:
        e["dur"] = round(dur, 3)
    events.append(e)


def ssec(sid):
    for s_ in S:
        if s_["id"] == sid:
            if s_.get("flash"):
                return s_["seconds"]
            f = s_.get("frac", [0, 1])
            return sum(dur(i) for i in s_["lines"]) * (f[1] - f[0])
    raise KeyError(sid)


for s_ in S:
    sid, ha = s_["id"], s_["hero_args"]
    st, d = ha["set"], ssec(sid)
    if st == "sea":
        env = ha.get("env")
        if env in ("under", "deep", "void"):
            ev(sid, 0.0, "ocean", -36, d)                         # the low wash of deep water
        if env == "surface":
            ev(sid, 0.0, "sea", -30, d)
            ev(sid, 0.0, "wind", -36, d)
        if ha.get("props") and env != "surface" and not ha.get("blast1_at"):
            ev(sid, 0.0, "engine", -34, d)                         # the boat's machinery, heard through the water
        if ha.get("rescue") is not None:
            ev(sid, 0.0, "motor", -32, d)                          # the rescue submersible's thrusters
        if ha.get("barge") is not None or ha.get("saw") is not None:
            ev(sid, 0.0, "rumble", -32, d)
    if st == "torpedo":
        if ha.get("view") == "room":
            ev(sid, 0.0, "hum", -36, d)
        if ha.get("fire"):
            ev(sid, 0.0, "fire", -30, d)
        if ha.get("fizz"):
            ev(sid, 0.0, "fizz", -30, d)
        if ha.get("inflow"):
            ev(sid, 0.0, "flow", -22, d)
    if st == "control":
        ev(sid, 0.0, "hum", -36, d)
        if ha.get("smoke"):
            ev(sid, 0.0, "crackle", -36, d)
    if st == "chem" and ha.get("mode") == "bottle":
        if ha.get("fizz"):
            ev(sid, 0.0, "fizz", -30, d)
        if ha.get("stream"):
            ev(sid, 0.0, "flow", -36, d)
    if st == "ninth":
        if ha.get("water") or ha.get("flooded"):
            ev(sid, 0.15 * d, "drip", -32, 0.85 * d)

# sonar pings while the Kursk is under way; hull creaks at depth
ev("L02", 0.3, "ping", -28)
ev("L05a", 0.4, "ping", -30)
ev("L14", 0.6, "ping", -30)
ev("L81a", 0.5, "ping", -32)
ev("L40a", 0.2, "creak", -24)
ev("L41a", 0.4, "creak", -22)
ev("L41b", 0.8, "creak", -26)
ev("L49", 1.0, "creak", -30)
ev("L74c", 0.6, "creak", -26)
# the first explosion: a muffled boom inside; outside, a distant thud through the water
ev("L34a", 0.35 * ssec("L34a"), "hullbang", -14)
ev("L34b", 0.15, "farbang", -18)
ev("L33b", 0.0, "hiss", -30, ssec("L33b"))
# the sea rushing in, the boat going down
ev("L39", 0.0, "gurgle", -28, ssec("L39"))
ev("L40a", 0.0, "flow", -30, ssec("L40a"))
# the second explosion: one huge boom (the flash-forward and the real moment)
ev("flash", 0.12, "blast", -10)
ev("L45b", 0.45, "blast", -8)
ev("L46a", 0.0, "rumble", -24, ssec("L46a"))
# the rescue submersible touching the hatch and failing to seal
ev("L68b", 0.25 * ssec("L68b"), "clunk", -26)
# the cartridge: a splash-fizz, then the flash (quiet; no drama)
ev("L64", 0.7 * ssec("L64"), "fizz", -26, 0.3 * ssec("L64"))
ev("L65a", 0.35 * ssec("L65a"), "fire", -26, 0.65 * ssec("L65a"))
ev("L65b", 0.0, "fire", -30, 0.5 * ssec("L65b"))
# the hatch opening into the flooded compartment
ev("L71b", 0.2, "clunk", -28)

moods = {"CH0": "hook", "CH1": "design", "CH2": "joint", "CH3": "pressure", "CH4": "dive88", "CH5": "after", "CH6": "winter", "CH7": "learned"}

cfg = {
    "title": "The First Aid Chemical That Sank a Nuclear Submarine",
    "format": "landscape",
    "max_length": 600,
    "hero": {"script": "hero.py"},
    "render": {"eevee": {"use_raytracing": False, "shadow_ray_count": 1, "shadow_step_count": 4, "shadow_resolution_scale": 0.5}},
    "keep_frames": True,
    "caption_snap": True,
    "title_card": False,
    "label_px": 48,
    "title_card_long": {"line": 3, "kicker": "UNSEALED LAB", "title": "The First Aid Chemical That Sank a Nuclear Submarine",
                        "sub": "K-141 Kursk, August 12, 2000", "hold": 2.2},
    "voice": {"name": "Charon", "kind": "long documentary video", "chapter_gap": 0.6, "group_gap": 0.5, "gap_max": 0.75},
    "sound": {"cut_whoosh": False, "reveal_fx": False, "label_ticks": False, "music": "doc", "moods": moods, "mood_at": [],
              "music_under_db": 16, "lead": 0.0, "tail": 0.35, "end_fade": 0.25, "fade_out": 0.0, "events": events},
    "shots": S,
}
json.dump(cfg, open(os.path.join(HERE, "shots.json"), "w"), indent=1, ensure_ascii=False)
print(f"shots.json: {len(S)} shots for {len(LINES)} lines")
