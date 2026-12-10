"""Writes projects/titan_long/shots.json - the full storyboard of the long video (run: python make_shots.py).

Every script line gets its own camera angle; long lines are split with "frac" so no shot runs past ~5 s.  Shot timing
comes from the voice (out/titan_long/voice/lines.json), so splits fall at roughly the right words.  Coordinates are
metres in the hero's sets (hero.py): the pressure vessel lies along X with its bow at +X; a quarter cutaway opens toward
-Y (a camera on the -Y side looks into it); the cut faces sit at 115 deg (top) and 205 deg (low) around the axis.
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
LINES = json.load(open(os.path.join(HERE, "..", "..", "out", "titan_long", "voice", "lines.json")))["lines"]


def orb(tgt, d, az, el, lens=38, d1=None, az1=None, el1=None, tgt1=None, lens1=None, **kw):
    """Camera on a sphere around tgt: az 0 = from -Y, + toward +X; el up.  The *1 values are where it glides to."""
    def pos(t, d_, a, e):
        a, e = math.radians(a), math.radians(e)
        return [round(t[0] + d_ * math.sin(a) * math.cos(e), 3), round(t[1] - d_ * math.cos(a) * math.cos(e), 3),
                round(t[2] + d_ * math.sin(e), 3)]
    c = {"pos": pos(tgt, d, az, el), "look": list(tgt), "lens": lens}
    if any(v is not None for v in (d1, az1, el1, tgt1)):
        t1 = tgt1 or tgt
        c["pos_to"] = pos(t1, d1 or d, az if az1 is None else az1, el if el1 is None else el1)
        c["look_to"] = list(t1)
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


# ---- sets (hero_args)
def lab(**kw):        return dict({"set": "vessel"}, **kw)                       # vessel on its stands, dark studio
def deepv(**kw):      return dict({"set": "vessel", "env": "deep"}, **kw)        # vessel alone in deep water
def sub(**kw):        return dict({"set": "sub", "env": "deep"}, **kw)
def lot(**kw):        return dict({"set": "sub", "env": "lot"}, **kw)
def sea(**kw):        return dict({"set": "surface"}, **kw)
def floor_(**kw):     return dict({"set": "seafloor"}, **kw)
def car(**kw):        return dict({"set": "car"}, **kw)
def cmp_(**kw):       return dict({"set": "compare"}, **kw)


VC = (0.0, 0.0, -0.05)                 # vessel centre
SC = (-0.5, 0.0, -0.1)                 # sub centre
FACE = lambda x: (x, -0.3275, 0.7024)  # a point on the top cut face (115 deg) at x, mid-wall
CRACK = lambda x: (x, -0.331, 0.711)   # the delamination line on that face
JOINT = (1.17, -0.325, 0.698)          # carbon / glue / titanium on the top cut face
SEA_POS, SEA_LOOK = [-150.0, -232.0, 6.5], [4.0, 0.0, 5.0]      # the loop pose: first frame = last frame
DUSK = {"sky_top": "#3b5468", "sky_bot": "#16242c", "horizon": "#d7b38e", "sun": 2.4, "sun_col": "#ffd9aa",
        "haze": "#8a98a2", "haze_max": 0.5, "swell": 0.7}
HALF_HOT = [0, 3, 4, 7]                # the 4 gauges on the wall a half cut keeps (illustrative choice of "four of eight")
PANEL_R = [0.50, 0.08, 0.95, 0.70]     # data panel on the right; the 3D view is shifted left (shift_x)
PANEL_L = [0.05, 0.08, 0.50, 0.70]

S = []                                  # the storyboard


def shot(id_, lines, ha, camera, frac=None, **extra):
    s = {"id": id_, "lines": lines, "hero_args": ha, "camera": camera}
    if frac:
        s["frac"] = frac
    s.update(extra)
    S.append(s)


def card(text, sub="", t=0.15, pos="tl", **kw):
    return dict({"text": text, "sub": sub, "t": t, "pos": pos}, **kw)


# ======================================================================= CH0 HOOK
S.append({"id": "f_sea", "flash": True, "seconds": 0.33, "lines": [], "hero_args": sea(**DUSK),
          "camera": cam(SEA_POS, SEA_LOOK, lens=35)})
S.append({"id": "f_collapse", "flash": True, "seconds": 0.67, "lines": [],
          "hero_args": deepv(collapse=[0.06, 0.26], rewind=[0.40, 0.64]),
          "camera": orb(VC, 6.2, -35, 8, 40, shake={"t": 0.12, "amp": 0.03, "decay": 0.15, "hz": 11})})
shot("L00", [0], sub(rise=-0.3), orb(SC, 9.5, -42, -8, 35, d1=7.2, az1=-30, el1=-4), still_at=0.6)
shot("L01", [1], deepv(cut="quarter", delam=1.0, delam_grow=[0.15, 0.7], delam_glow=0.8),
     cam([0.05, -0.86, 0.52], list(FACE(0.25)), [0.35, -0.88, 0.5], list(FACE(0.45)), lens=42))
shot("L02a", [2], lab(cut="half", gauge_seq=[0.3, 1.6]), cam([-1.6, -2.2, 0.2], [0.4, 0.3, 0.2], [-1.2, -2.3, 0.3], lens=28),
     frac=[0, 0.5], cards=[card("JULY 2022", "DIVE 80")])
shot("L02b", [2], lab(cut="half", gauge_hot=HALF_HOT, acoustic_hot_at=0.2),
     cam([1.7, -2.0, -0.2], [-0.3, 0.35, 0.25], [1.5, -2.2, 0.0], lens=28, shift_x=0.2), frac=[0.5, 1],
     panel={"type": "event_trace", "rect": PANEL_R, "title": "RECORDED", "at": 0.25, "offset": 0.0, "t": 0.1})
shot("L03a", [3], lab(assemble=[0.15, 1.6]), orb(VC, 7.2, 28, 14, 38, az1=40), frac=[0, 0.36])
shot("L03b", [3], lab(cut="quarter", delam=1.0, delam_grow=[0.1, 1.3]), orb((0.2, -0.3, 0.55), 2.2, -12, 22, 40, d1=1.8),
     frac=[0.36, 0.62])
shot("L03c", [3], deepv(arrows=True, arrows_from=0.0, arrows_to=1.0, arrows_pulse=0.06), orb(VC, 7.5, 35, -6, 36, d1=6.4),
     frac=[0.62, 1])

# ======================================================================= CH1 THE PRESSURE
shot("L04a", [4], sub(cut=True, fill=1.6), cam([1.8, -3.4, 0.6], [-0.6, 0, -0.2], [0.4, -3.6, 0.5], lens=30), frac=[0, 0.55])
shot("L04b", [4], sub(rise=-0.9), cam([3.4, -4.2, 6.4], [-0.5, 0, -0.5], [3.0, -3.8, 5.8], lens=32, shift_x=-0.18),
     frac=[0.55, 1], panel={"type": "pressure", "rect": [0.05, 0.10, 0.42, 0.62], "from": 0, "to": 3800, "rows": 1, "t": 0.1})
shot("L05", [5], deepv(arrows=True, arrows_from=0.15, arrows_to=0.6), orb(VC, 6.8, -60, 6, 38, az1=-48, shift_x=-0.16),
     panel={"type": "pressure", "rect": [0.56, 0.10, 0.95, 0.62], "from": 0, "to": 40, "rows": 2, "t": 0.2})
shot("L06", [6], car(load="kg"), cam([0.30, -0.36, 0.24], [0, 0, 0.14], [0.24, -0.29, 0.21], lens=55),
     cards=[card("1 kg", "ON 1 cm²", 0.5, "tr")])
shot("L07", [7], car(load="plates"), cam([0.45, -0.55, 0.30], [0, 0, 0.2], [1.5, -1.9, 0.95], [0, 0, 0.45], lens=45),
     cards=[card("1 kg", "ON 1 cm²", 0.2, "tr", count=[1, 400, 0.3, 3.4], fmt="{} kg")])
shot("L08", [8], car(load="car"), cam([6.0, -7.2, 1.3], [0, 0, 1.45], [5.2, -6.4, 1.25], lens=32),
     labels=[{"text": "a small car", "part": "car", "t": 0.6}, {"text": "your thumbnail", "anchor": "patch", "t": 1.4, "above": False}])
shot("L09", [9], deepv(arrows=True, arrows_from=0.3, arrows_to=1.0), orb(VC, 8.0, -30, 12, 36, az1=10),
     cards=[card("TENS OF THOUSANDS", "OF TONS", 1.6, "tr")])
shot("L10", [10], deepv(arrows=True, arrows_from=1.0, arrows_to=1.0, arrows_pulse=0.18), cam([6.0, -1.2, 0.6], [0, 0, 0], [5.4, -1.6, 0.9], lens=40))

# ======================================================================= CH2 THE DESIGN
SPH = (0.0, -3.2, -0.1)
shot("L11a", [11], cmp_(hide_vessel=True, sphere_cut=True), orb(SPH, 5.6, 22, 16, 40, az1=32), frac=[0, 0.5])
shot("L11b", [11], cmp_(hide_vessel=True, sphere_cut=True), orb(SPH, 4.8, 64, 5, 45, az1=74), frac=[0.5, 1])
shot("L12", [12], cmp_(hide_vessel=True, sphere_arrows=True, arrows_from=0.1, arrows_to=1.0, arrows_pulse=0.08),
     orb(SPH, 6.2, -35, 10, 40, az1=-22))
shot("L13", [13], cmp_(), cam([5.6, -9.4, 2.4], [0, -1.6, -0.15], [5.0, -9.0, 2.2], lens=35))
shot("L14", [14], lab(cut="half"), cam([-1.5, -2.6, 0.45], [0.6, 0.3, -0.1], [-0.9, -2.2, 0.3], lens=28),
     labels=[{"text": "cylinder", "at": [0.0, 0.0, 0.84], "t": 0.6}])
shot("L15a", [15], lab(), cam([0.6, -1.75, 0.5], [0.0, -0.6, 0.3], [-0.4, -1.75, 0.5], [-1.0, -0.6, 0.3], lens=40), frac=[0, 0.4])
shot("L15b", [15], lab(cut="quarter"), cam([-0.7, -1.0, 0.72], list(FACE(-0.5)), [-0.55, -0.92, 0.66], lens=42), frac=[0.4, 1],
     cards=[card("13 cm", "THICK", 0.2, "tr", count=[0, 13, 0.3, 1.4], fmt="{} cm")],
     labels=[{"text": "carbon fiber", "at": list(FACE(-0.5)), "t": 0.4}])
shot("L16", [16], lab(cut="quarter"), cam([0.05, -0.64, 0.56], list(FACE(0.25)), [0.45, -0.64, 0.56], list(FACE(0.65)), lens=60),
     labels=[{"text": "resin", "at": [0.4, -0.322, 0.69], "t": 1.6}])
shot("L17", [17], lab(arrows=True, arrows_dir="out", arrows_from=0.0, arrows_to=0.8), orb(VC, 7.0, 50, 12, 38, az1=62))
shot("L18a", [18], lab(cut="quarter", arrows=True, arrows_from=0.0, arrows_to=1.0), orb(VC, 6.6, -22, 20, 38, az1=-10),
     frac=[0, 0.58])
shot("L18b", [18], lab(cut="quarter", delam=1.0, delam_grow=[0.1, 1.6]), cam([0.12, -0.84, 0.54], list(FACE(0.3)), lens=42),
     frac=[0.58, 1])
shot("L19", [19], lab(cut="quarter", delam=1.0, delam_glow=1.0, delam_grow=[0.0, 0.3]),
     cam([0.28, -0.62, 0.6], list(CRACK(0.3)), [0.33, -0.58, 0.62], lens=60),
     labels=[{"text": "delamination", "at": list(CRACK(0.32)), "t": 0.9}])

# ======================================================================= CH3 THE JOINT
shot("L20", [20], lab(cut="quarter", assemble=[0.2, 2.2]), orb(VC, 7.2, 34, 15, 38, az1=24),
     labels=[{"text": "titanium ring", "part": "ring_fwd", "t": 2.4}, {"text": "titanium dome", "part": "dome_aft", "t": 2.8}])
shot("L21", [21], lab(cut="quarter", glue_glow=[0.3, 1.3]), cam([1.05, -1.005, 0.431], list(JOINT), [1.12, -0.95, 0.47], lens=45),
     labels=[{"text": "glued", "at": [1.18, -0.355, 0.762], "t": 1.0}], still_at=0.75)
shot("L22", [22], lab(cut="quarter", breathe={"c": 0.012, "ti": 0.002, "period": 2.2}),
     cam([1.6, -1.25, 1.55], [1.2, -0.3, 0.75], [1.45, -1.3, 1.4], lens=42), cards=[card("MOTION EXAGGERATED", "", 0.3, "tr", px=30)])
shot("L23a", [23], lab(cut="quarter", breathe={"c": 0.012, "ti": 0.002, "period": 1.6}),
     cam([1.36, -0.96, 0.42], list(JOINT), [1.3, -0.9, 0.46], lens=50), frac=[0, 0.5], cards=[card("MOTION EXAGGERATED", "", 0.2, "tr", px=30)])
shot("L23b", [23], lab(cut="quarter", breathe={"c": 0.012, "ti": 0.002, "period": 1.6}),
     cam([JOINT[0] - 0.5, JOINT[1] - 0.75, JOINT[2] + 0.3], list(JOINT), [JOINT[0] - 0.42, JOINT[1] - 0.7, JOINT[2] + 0.26], lens=55),
     frac=[0.5, 1], cards=[card("MOTION EXAGGERATED", "", 0.0, "tr", px=30)])
shot("L24", [24], deepv(arrows=True, arrows_from=0.05, arrows_to=1.0, arrows_curve="updown", breathe={"c": 0.008, "ti": 0.0015, "period": 1.25}),
     orb(VC, 7.0, 62, 8, 38, az1=52), cards=[card("DIVE 1", "", 0.1, "tr", count=[1, 80, 0.2, 3.3], fmt="DIVE {}")])

# ======================================================================= CH4 THE WARNING SYSTEM
shot("L25", [25], lab(), orb(VC, 6.6, -52, 10, 38, az1=-30))
shot("L26", [26], lab(cut="half", sensors_in=[0.2, 2.0]), cam([-1.6, -2.2, 0.2], [0.4, 0.3, 0.2], [-1.3, -2.1, 0.25], lens=28))
shot("L27a", [27], lab(cut="half", acoustic_hot_at=0.9), cam([0.25, -0.62, 0.05], [0.95, 0.06, 0.66], [0.4, -0.55, 0.1], lens=40),
     frac=[0, 0.5], labels=[{"text": "acoustic sensors", "anchor": "acoustic1", "t": 0.5}])
shot("L27b", [27], lab(cut="half", acoustic_hot_at=0.0), cam([1.75, -1.3, 0.2], [0.95, 0.06, 0.6], [1.65, -1.2, 0.25], lens=38),
     frac=[0.5, 1], labels=[{"text": "acoustic sensors", "anchor": "acoustic1", "t": 0.1}])
shot("L28", [28], lab(cut="half", gauge_seq=[0.3, 2.6]), cam([-1.6, -1.0, -0.3], [0.3, 0.4, 0.3], [-1.35, -1.15, -0.2], lens=30),
     labels=[{"text": "strain gauges", "anchor": "gauge1", "t": 0.6}])
shot("L29a", [29], deepv(arrows=True, arrows_from=0.0, arrows_to=1.0, arrows_curve="updown"), orb(VC, 7.4, 30, 10, 38, az1=38, shift_x=0.2),
     frac=[0, 0.52], panel={"type": "strain_single", "rect": PANEL_L, "title": "ONE STRAIN GAUGE", "history": 6, "t": 0.1,
                            "note": "ILLUSTRATIVE"})
shot("L29b", [29], deepv(arrows=True, arrows_from=0.0, arrows_to=1.0, arrows_curve="updown"), orb(VC, 7.0, -40, 14, 38, az1=-30, shift_x=-0.2),
     frac=[0.52, 1], panel={"type": "strain_single", "rect": PANEL_R, "title": "ONE STRAIN GAUGE", "history": 6, "t": 0.0,
                            "note": "ILLUSTRATIVE"})
shot("L30", [30], lab(cut="half", gauge_hot=HALF_HOT), cam([1.7, -2.0, -0.2], [-0.3, 0.35, 0.25], lens=28, shift_x=-0.2),
     panel={"type": "strain_single", "rect": PANEL_L, "title": "IF THE CURVE CHANGES", "history": 6, "shifted": 1.0, "t": 0.1,
            "note": "ILLUSTRATIVE"})

# ======================================================================= CH5 DIVE 80
BANG_T = 1.12                           # "...a loud bang" - seconds into shot L32
shot("L31a", [31], sub(rise=0.5), cam([2.6, -4.6, -3.0], [-0.3, 0, 0], [2.2, -4.2, -2.6], lens=32), frac=[0, 0.5],
     cards=[card("JULY 15, 2022", "", 0.15)])
shot("L31b", [31], sub(rise=1.0, bubbles=0.8), cam([1.5, -7.2, -0.5], [-0.5, 0, 0.2], [0.5, -7.0, 0.6], lens=34), frac=[0.5, 1])
shot("L32", [32], deepv(cut="half", rise=0.5, bang=BANG_T, gauge_hot_at=[[BANG_T, HALF_HOT]], acoustic_hot_at=BANG_T, fill=1.4),
     cam([-1.5, -2.3, 0.25], [0.4, 0.3, 0.2], lens=28, shake={"t": BANG_T, "amp": 0.012, "decay": 0.2, "hz": 9}), still_at=0.7)
shot("L33", [33], deepv(cut="half", gauge_hot=HALF_HOT, acoustic_hot_at=0.0, fill=1.4),
     cam([1.7, -2.0, -0.2], [-0.3, 0.35, 0.25], [1.5, -2.15, -0.05], lens=28, shift_x=0.2),
     panel={"type": "event_trace", "rect": PANEL_R, "title": "DIVE 80 - BOTH SYSTEMS", "at": 0.3, "t": 0.1})
shot("L34a", [34], sub(cut=True, fill=1.8, move=[[0, 0, 0], [0.9, 0.0, -0.003], [2.4, 0.0, -0.003]]),
     cam([2.5, -3.7, -0.15], [0.6, 0, -0.75], [2.3, -3.5, -0.1], lens=36), frac=[0, 0.68],
     labels=[{"text": "cradle", "part": "cradle", "t": 0.6}])
shot("L34b", [34], sub(cut=True, fill=1.8, move=[[0, 0.0, -0.003], [0.35, 0.0, 0.0]]),
     cam([-0.2, -3.0, 0.2], [0.5, 0, -0.6], lens=36), frac=[0.68, 1])
shot("L35", [35], deepv(cut="half", fill=1.1), orb((0.2, 0.2, 0.0), 3.4, -48, 12, 30, az1=-40, shift_x=-0.22),
     panel={"type": "strain_grid", "rect": [0.42, 0.08, 0.96, 0.70], "title": "8 STRAIN GAUGES", "shift": [], "t": 0.1,
            "note": "ILLUSTRATIVE"})
shot("L36", [36], deepv(cut="half", gauge_hot_at=[[1.25, HALF_HOT]], fill=1.3), cam([-1.5, -2.3, 0.25], [0.4, 0.3, 0.2], lens=28, shift_x=-0.22),
     panel={"type": "strain_grid", "rect": [0.42, 0.08, 0.96, 0.70], "title": "AFTER THE BANG", "shift": HALF_HOT,
            "shift_at": 0.3, "t": 0.0, "note": "ILLUSTRATIVE"})
shot("L37", [37], deepv(cut="half", gauge_hot=HALF_HOT, fill=1.3), cam([1.7, -2.0, -0.2], [-0.3, 0.35, 0.25], lens=28, shift_x=0.22),
     panel={"type": "strain_grid", "rect": [0.04, 0.08, 0.58, 0.70], "title": "DIVE AFTER DIVE", "shift": HALF_HOT,
            "shift_at": 0.0, "after": 3, "t": 0.0, "note": "ILLUSTRATIVE"})
shot("L38a", [38], deepv(cut="quarter", delam=1.0, delam_grow=[0.2, 2.4]), orb(VC, 6.4, -18, 16, 38, az1=-6), frac=[0, 0.45])
shot("L38b", [38], deepv(cut="quarter", delam=1.0, delam_glow=0.7), cam([0.14, -0.85, 0.53], list(FACE(0.3)), [0.2, -0.8, 0.56], lens=44),
     frac=[0.45, 1], labels=[{"text": "delaminations", "at": list(CRACK(0.35)), "t": 0.4}])
LAM = lambda **kw: dict({"set": "laminate"}, **kw)   # macro: the inner 4 cm of the wall, sawn open
shot("L39a", [39], LAM(a1=[0.012, 0.06], o1=[0.0003, 0.0016]),
     cam([-0.06, -0.28, -0.035], [0.0, 0.0, 0.02], [-0.02, -0.26, -0.03], [0.01, 0.0, 0.02], lens=100),
     frac=[0, 0.5], samples=24, cards=[card("ILLUSTRATIVE", "OPENING EXAGGERATED", 0.2, "tr", px=30, sub_px=24)])
shot("L39b", [39], LAM(a1=[0.06, 0.088], o1=[0.0016, 0.0024], a2=[0.0, 0.05], o2=[0.0, 0.00035], focus=[0.075, 0.0, 0.011], fstop=32),
     cam([0.125, -0.15, -0.012], [0.072, 0.0, 0.014], [0.118, -0.138, -0.01], [0.078, 0.0, 0.014], lens=100),
     frac=[0.5, 1], samples=24, still_at=0.7, cards=[card("ILLUSTRATIVE", "OPENING EXAGGERATED", 0.0, "tr", px=30, sub_px=24)])
shot("L40", [40], sub(rise=0.4), orb(SC, 7.5, 40, 6, 35, az1=55))

# ======================================================================= CH6 THE WINTER
shot("L41a", [41], lab(cut="quarter", delam=1.0, delam_grow=[0.3, 3.4], delam_glow=0.4), orb((0.2, -0.3, 0.55), 2.4, -24, 18, 40, d1=2.0),
     frac=[0, 0.55], cards=[card("DIVE 82 → 88", "", 0.2, "tr")])
shot("L41b", [41], lab(), orb(VC, 6.8, -58, 4, 38, d1=6.0), frac=[0.55, 1])
shot("L42a", [42], lot(), cam([9.0, -9.0, 1.0], [0, 0, -0.8], [8.2, -9.4, 0.9], lens=32), frac=[0, 0.58],
     cards=[card("WINTER 2022–23", "", 0.2)])
shot("L42b", [42], lot(), cam([-7.5, -6.2, -1.2], [0, 0, -0.6], [-7.0, -6.8, -1.1], lens=34), frac=[0.58, 1],
     cards=[card("ST. JOHN'S", "NEWFOUNDLAND", 0.2)])
shot("L43", [43], lot(daynight=2.1), cam([3.6, -3.6, 0.3], [0, 0, -0.2], [3.2, -3.9, 0.35], lens=35))
shot("L44", [44], lab(cut="half"), cam([-1.5, -2.3, 0.25], [0.4, 0.3, 0.2], lens=28, shift_x=-0.22),
     panel={"type": "no_data", "rect": [0.42, 0.08, 0.96, 0.70], "title": "2023 DIVES", "dives": ["2023"] * 3, "t": 0.1})

# ======================================================================= CH7 DIVE 88
shot("L45", [45], sea(), cam([-80.0, -112.0, 8.0], [5.0, 0, 6.0], [-74.0, -116.0, 7.5], lens=38),
     cards=[card("JUNE 18, 2023", "DIVE 88", 0.15)])
shot("L46", [46], sub(rise=-0.6), cam([2.0, -2.5, 4.2], [-0.5, 0, -0.4], [1.6, -2.2, 3.6], lens=32))
shot("L47a", [47], sub(rise=-0.6), orb(SC, 8.0, -70, 4, 35, az1=-60), frac=[0, 0.45], cards=[card("ABOUT 1.5 HOURS", "INTO THE DESCENT", 0.2, "tr")])
shot("L47b", [47], sub(rise=-0.6), orb(SC, 7.0, 30, -6, 35, az1=20, shift_x=-0.16), frac=[0.45, 1],
     panel={"type": "pressure", "rect": [0.56, 0.10, 0.95, 0.62], "from": 3000, "to": 3346, "rows": 1, "t": 0.3})
shot("L48a", [48], deepv(arrows=True, arrows_from=0.3, arrows_to=1.0), orb(VC, 7.0, -40, 10, 38, az1=-30), frac=[0, 0.5])
shot("L48b", [48], deepv(arrows=True, arrows_from=1.0, arrows_to=1.0, arrows_pulse=0.12), orb(VC, 6.4, 45, -4, 38, az1=38), frac=[0.5, 1],
     cards=[card("× 1", "THE PRESSURE AT THE SURFACE", 0.1, "tr", count=[1, 330, 0.2, 1.6], fmt="× {}")])
shot("L49", [49], deepv(cut="quarter", delam=1.0, delam_glow=0.9, delam_grow=[0.0, 0.8]),
     cam([0.1, -0.9, 0.5], list(FACE(0.3)), [0.22, -0.82, 0.54], lens=44))
DENT = (0.25, -0.073, 0.834)
shot("L50", [50], deepv(collapse=[0.5, 0.62, 0.0, 0.33]), cam([2.6, -4.0, 2.7], [0.25, 0, 0.3], [2.3, -3.6, 2.4], lens=38),
     labels=[{"text": "local buckling", "at": list(DENT), "t": 1.2}])
shot("L51", [51], deepv(collapse=[0.0, 0.01, 0.33, 0.33], arrows=True, arrows_from=0.6, arrows_to=1.0, arrows_pulse=0.1),
     orb(VC, 7.0, 42, 8, 38, az1=32))
shot("L52a", [52], deepv(collapse=[0.55, 0.75, 0.33, 1.0]), orb(VC, 7.0, -30, 8, 38, shake={"t": 0.62, "amp": 0.02, "decay": 0.18, "hz": 10}),
     frac=[0, 0.45])
shot("L52b", [52], deepv(collapse=[0.0, 0.01, 1.0, 1.0], fill=0.7), orb(VC, 7.0, 15, 4, 38, d1=11.0), frac=[0.45, 1])
shot("L53", [53], sea(), cam([42.0, -62.0, 3.0], [5.0, 0, 6.0], [38.0, -64.0, 3.2], lens=38))
shot("L54a", [54], floor_(), cam([9.0, -8.0, 3.4], [0, 0, 0.4], [7.2, -9.0, 3.0], lens=30), frac=[0, 0.55],
     cards=[card("FOUR DAYS LATER", "", 0.2)], still_at=0.5)
shot("L54b", [54], floor_(), cam([5.6, -2.6, 1.6], [3.0, 0.5, 0.8], [5.2, -2.9, 1.5], lens=36), frac=[0.55, 1],
     cards=[card("ABOUT 500 m", "FROM THE TITANIC'S BOW", 0.2)])

# ======================================================================= CH8 WHAT WE LEARNED
shot("L55", [55], floor_(), cam([-0.5, -5.6, 1.5], [-2.5, -2.8, 0.5], [-0.9, -5.4, 1.4], lens=38),
     cards=[card("U.S. COAST GUARD, 2025", "PREVENTABLE", 0.3)])
shot("L56a", [56], lab(), orb(VC, 7.0, 25, 12, 38, az1=12), frac=[0, 0.5],
     cards=[card("NTSB", "INADEQUATE ENGINEERING PROCESS", 0.3)])
shot("L56b", [56], lab(arrows=True, arrows_from=0.0, arrows_to=1.0, arrows_curve="updown"), orb(VC, 6.6, -45, 6, 38, az1=-35), frac=[0.5, 1])
shot("L57", [57], lab(cut="half", gauge_hot=HALF_HOT), cam([-1.5, -2.3, 0.25], [0.4, 0.3, 0.2], lens=28, shift_x=-0.22),
     panel={"type": "strain_grid", "rect": [0.42, 0.08, 0.96, 0.70], "title": "AFTER DIVE 80", "shift": HALF_HOT,
            "shift_at": 0.0, "after": 3, "t": 0.0, "note": "ILLUSTRATIVE"})
shot("L58a", [58], lab(cut="half", gauge_seq=[0.2, 1.4], acoustic_hot_at=0.3), cam([1.7, -2.0, -0.2], [-0.3, 0.35, 0.25], [1.5, -2.2, 0.0], lens=28),
     frac=[0, 0.45])
shot("L58b", [58], lab(cut="half", gauge_hot=HALF_HOT), cam([-1.6, -1.0, -0.3], [0.3, 0.4, 0.3], lens=30, shift_x=-0.22), frac=[0.45, 1],
     panel={"type": "event_trace", "rect": [0.42, 0.08, 0.96, 0.70], "title": "JULY 2022", "at": 0.2, "t": 0.0})
shot("L59", [59], sea(ship=False, **DUSK), cam([0.0, -60.0, 2.6], [0.0, 200.0, 1.5], [0.0, -56.0, 2.5], lens=35))
shot("L60a", [60], deepv(cut="quarter", delam=1.0, delam_glow=0.5), cam([0.1, -0.95, 0.5], list(CRACK(0.3)), [0.2, -0.8, 0.56], lens=48),
     frac=[0, 0.42])
shot("L60b", [60], sea(**DUSK), cam([-118.0, -205.0, 11.0], [4.0, 0.0, 6.5], SEA_POS, SEA_LOOK, lens=35), frac=[0.42, 1])

# ======================================================================= sound
shots_by = {s["id"]: s for s in S}
events = [{"at": 0.0, "kind": "ocean", "gain": -16, "dur": 292.0}]
for sid in ("f_sea", "L45", "L53", "L59", "L60b"):
    events.append({"shot": sid, "t": 0.0, "kind": "sea", "gain": -12, "dur": 8.0 if sid != "f_sea" else 0.33})
for sid in ("L45", "L53"):
    events.append({"shot": sid, "t": 0.0, "kind": "engine", "gain": -20, "dur": 6.0})
for sid in ("L42a", "L42b", "L43"):
    events.append({"shot": sid, "t": 0.0, "kind": "wind", "gain": -16, "dur": 6.0})
events += [{"shot": "f_collapse", "t": 0.06, "kind": "collapse", "gain": -5},
           {"shot": "L32", "t": BANG_T, "kind": "hullbang", "gain": -3},
           {"shot": "L27a", "t": 0.9, "kind": "crackle", "gain": -12, "dur": 1.6},
           {"shot": "L52a", "t": 0.55, "kind": "collapse", "gain": -4},
           {"shot": "L53", "t": 1.6, "kind": "farbang", "gain": -6}]
moods = {"CH0": "hook", "CH1": "pressure", "CH2": "design", "CH3": "joint", "CH4": "warning", "CH5": "dive80",
         "CH6": "winter", "CH7": "dive88", "CH8": "learned"}

cfg = {
    "title": "Why the Titan Sub Imploded — Shown From the Inside",
    "format": "landscape",
    "max_length": 600,
    "hero": {"script": "hero.py"},
    # EEVEE tuned for this CPU-only machine: 8 samples, no screen-space raytracing, lighter shadows (~14 s a 1080p frame,
    # as clean as Cycles 16 + denoise on these sets at a third of the time)
    "render": {"eevee": {"use_raytracing": False, "shadow_ray_count": 1, "shadow_step_count": 4, "shadow_resolution_scale": 0.5}},
    "keep_frames": True,          # hours per shot: a code fix elsewhere must not throw away finished shots
    "caption_snap": True,
    "title_card": False,
    "title_card_long": {"line": 3, "kicker": "UNSEALED LAB", "title": "Why the Titan Sub Imploded",
                        "sub": "Shown from the inside", "hold": 3.4},
    "voice": {"name": "Charon", "kind": "long documentary video", "chapter_gap": 0.45, "group_gap": 0.3},
    "sound": {"cut_whoosh": False, "reveal_fx": False, "label_ticks": False, "music": "doc", "moods": moods,
              "mood_at": [], "music_under_db": 16, "lead": 0.0, "tail": 0.35, "end_fade": 0.25, "fade_out": 0.0,
              "events": events},
    "shots": S,
}
# the "after" mood starts with the collapse: L52a starts at about line 52's start
cfg["sound"]["mood_at"] = [[round(LINES[52]["start"] - 0.2, 2), "after"]]
json.dump(cfg, open(os.path.join(HERE, "shots.json"), "w"), indent=1, ensure_ascii=False)
print(f"shots.json: {len(S)} shots for {len(LINES)} lines")
