"""The Kursk (K-141, Project 949A "Antey", NATO Oscar II) at true scale, built in its own frame (runs inside Blender).

Frame: metres, x along the hull with the bow at +X (x = +77) and the propellers at -X (x = -77), z up, hull axis z = 0,
starboard = -Y.  Everything is parented to one empty (the boat moves as one rigid body: sinking, pitching, resting
on the seabed).  Numbers (Wikipedia "Kursk explosion", "Oscar-class submarine"; see brief.md): length 154 m, beam about
18 m, outer hull 8 mm steel under up to 80 mm of black rubber tiles, pressure hull 50 mm steel, 1-2 m between the hulls,
nine compartments, two OK-650 reactors in compartment 5, torpedo tubes in the bow (No. 4 on the starboard side).

kursk(...) returns a dict of parts (name -> objects), anchors (xyz in the boat frame), the root empty and an animate
function f(s, t, tl).  Options:
  cut       "none" | "half" (y < 0 removed: a camera on -Y looks into the slice) | "pressure" (outer hull hidden on
            y < 0 only, pressure hull whole: the double hull reads as two layers)
  interior  True: decks, machinery and fittings of the nine compartments (only drawn when cut != "none")
  wreck     0..1 track: the second blast tearing the bow open (0 intact, 1 torn: front ~18 m a mass of torn plates)
  tube_open True: the No. 4 tube's doors are gone (after the first blast)
  flood     {compartment number: track of fill 0..1}; "ballast": track 0..1 water in the main ballast tanks
  blow      track 0..1: compressed air pushing the water out of the ballast tanks (a demonstration of what nobody did)
  lights    track 0..1 the compartments' own lights (warm); fire1 / fire2 tracks: fire in compartments 1 / 1-2
  props     propeller turns per second (the boat under way)
  x_range   (x0, x1): only this part of the boat (the salvage: the bow cut off at x = 56)
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

BOW_X, STERN_X = 77.0, -72.0
HB, HH, SP = 9.1, 6.9, 2.5           # outer hull half-beam, half-height, superellipse power
PH_R = 4.6                            # pressure hull radius
PH_FWD, PH_AFT = 61.0, -50.0
BULK = [48.0, 37.0, 28.0, 16.0, 2.0, -10.0, -24.0, -38.0]       # 8 bulkheads -> 9 compartments (1 = torpedo room)
COMP_X = [(PH_FWD, 48.0), (48.0, 37.0), (37.0, 28.0), (28.0, 16.0), (16.0, 2.0), (2.0, -10.0), (-10.0, -24.0),
          (-24.0, -38.0), (-38.0, PH_AFT)]
COMP_NAME = {1: "torpedo room", 2: "control room", 3: "radio room", 4: "living quarters", 5: "reactors",
             6: "auxiliary machinery", 7: "turbines", 8: "turbines", 9: "ninth compartment"}
DECK_Z = (-2.2, 0.9)
SAIL = (9.0, 35.0)                    # sail from x .. x
T4 = Vector((66.5, -3.6, 1.2))        # No. 4 torpedo tube muzzle area (starboard) - where the first blast vented
BLAST2 = Vector((58.0, -1.0, 0.0))    # centre of the warheads that went off (torpedo room, forward)
SPLIT = 42.0                          # the hull is built in two pieces here: the bow piece can be torn by the second blast
TEAR_C = Vector((59.0, -2.5, 0.3))    # centre of the tearing (the second blast opened the bow, worst on the starboard side)


def outer_sec(x):
    """(a, b, zc) of the outer hull at x."""
    if x > 56.0:
        u = min(1.0, (x - 56.0) / (BOW_X - 56.0))
        f = max(0.0, 1.0 - u ** 2.3) ** 0.5
        return HB * f, HH * f, -0.9 * u ** 1.5
    if x < -36.0:
        u = min(1.0, (-36.0 - x) / (-36.0 - STERN_X))
        f = 1.0 - 0.8 * u ** 1.25
        return HB * f * (1.0 - 0.15 * u), HH * f, 0.0
    return HB, HH, 0.0


def ph_r(x):
    """Pressure-hull radius at x (cylinder with a tapered aft section and a dished forward end)."""
    if x > 57.0:
        u = (x - 57.0) / (PH_FWD - 57.0)
        return PH_R * (1.0 - 0.32 * u ** 2)
    if x < -38.0:
        u = (-38.0 - x) / (-38.0 - PH_AFT)
        return PH_R * (1.0 - 0.24 * u)
    return PH_R


def sec_pt(a, b, zc, th, p=SP):
    c, s = math.cos(th), math.sin(th)
    return (a * math.copysign(abs(c) ** (2.0 / p), c), zc + b * math.copysign(abs(s) ** (2.0 / p), s))


def _ang(cut, na):
    if cut == "half":
        return np.linspace(-math.pi / 2, math.pi / 2, na // 2 + 1), False
    return np.linspace(-math.pi, math.pi, na, endpoint=False), True


def loft(name, xs, sec, thick, cut, mats, na=128, cap_ends=(False, False), p=SP):
    """A thick shell lofted along x: sec(x) -> (a, b, zc).  Slots: 0 outside, 1 inside, 2 cut faces / end rims."""
    ths, closed = _ang(cut, na)
    bm = bmesh.new()
    O, I = [], []
    for x in xs:
        a, b, zc = sec(x)
        ro, ri = [], []
        for th in ths:
            y, z = sec_pt(a, b, zc, th, p)
            ro.append(bm.verts.new((x, y, z)))
            y2, z2 = sec_pt(max(1e-3, a - thick), max(1e-3, b - thick), zc, th, p)
            ri.append(bm.verts.new((x, y2, z2)))
        O.append(ro)
        I.append(ri)
    n = len(ths)
    m = n if closed else n - 1
    for i in range(len(xs) - 1):
        for j in range(m):
            j2 = (j + 1) % n
            f = bm.faces.new((O[i][j], O[i][j2], O[i + 1][j2], O[i + 1][j]))
            f.material_index = 0
            f = bm.faces.new((I[i][j], I[i + 1][j], I[i + 1][j2], I[i][j2]))
            f.material_index = 1
        if not closed:                                  # the slice: faces along both cut edges
            for j in (0, n - 1):
                f = bm.faces.new((O[i][j], O[i + 1][j], I[i + 1][j], I[i][j]) if j == 0 else (O[i][j], I[i][j], I[i + 1][j], O[i + 1][j]))
                f.material_index = 2
    for k, cap in ((0, cap_ends[0]), (len(xs) - 1, cap_ends[1])):
        if not cap:
            continue
        for j in range(m):
            j2 = (j + 1) % n
            f = bm.faces.new((O[k][j], O[k][j2], I[k][j2], I[k][j]) if k == 0 else (O[k][j], I[k][j], I[k][j2], O[k][j2]))
            f.material_index = 2
    bm.normal_update()
    return L.from_bm(name, bm, mats, smooth=True)


def disc_x(name, x, r, thick, cut, mat, n=96, hole=None):
    """A bulkhead: a disc of radius r across the hull at x (thickness along x); hole=(r_h, zc) a round door."""
    ths, closed = _ang(cut, n)
    bm = bmesh.new()
    rings = []
    for dx in (-thick / 2, thick / 2):
        ring = []
        for th in ths:
            ring.append(bm.verts.new((x + dx, r * math.cos(th), r * math.sin(th))))
        c = bm.verts.new((x + dx, 0.0, 0.0))
        rings.append((ring, c))
    m = len(ths) if closed else len(ths) - 1
    for side, (ring, c) in enumerate(rings):
        for j in range(m):
            j2 = (j + 1) % len(ths)
            bm.faces.new((c, ring[j], ring[j2]) if side == 0 else (c, ring[j2], ring[j]))
    (r0, _), (r1, _) = rings
    for j in range(m):
        j2 = (j + 1) % len(ths)
        bm.faces.new((r0[j], r1[j], r1[j2], r0[j2]))
    if not closed:
        bm.faces.new((rings[0][1], rings[1][1], r1[0], r0[0]))
        bm.faces.new((rings[0][1], r0[-1], r1[-1], rings[1][1]))
    bm.normal_update()
    return L.from_bm(name, bm, [mat], smooth=False)


def mats():
    M = {}
    M["rubber"] = L.rubber_hull("hull_rubber", caus=0.0)
    M["rubber_c"] = L.rubber_hull("hull_rubber_caus", caus=0.06, surface_z=-3.0)
    M["steel_in"] = L.metal("hull_inside", "#4b4f4f", 0.55, 0.08, 3.0)
    M["cut"] = L.metal("cut_steel", "#b9bcbc", 0.3, 0.05, 20.0)
    M["ph"] = L.paint("pressure_hull_paint", "#3c3330", 0.6, 0.12, 2.0)          # red-oxide primer gone dark
    M["ph_in"] = L.paint("pressure_hull_in", "#8f9a8e", 0.6, 0.05, 2.0)          # pale grey-green interior paint
    M["bulk"] = L.paint("bulkhead_paint", "#9aa496", 0.55, 0.06, 3.0)
    M["deck"] = L.metal("deck_plate", "#6d706b", 0.45, 0.1, 5.0, bump=0.05)
    M["mach"] = L.paint("machinery_grey", "#7d8682", 0.45, 0.08, 2.0)
    M["mach_d"] = L.paint("machinery_dark", "#3e4442", 0.5, 0.06, 2.0)
    M["pipe"] = L.metal("pipes", "#8a8e8a", 0.35, 0.06, 6.0)
    M["air"] = L.paint("hp_air_bottle", "#56604f", 0.5, 0.08, 3.0)
    M["valve"] = L.paint("valve_red", "#8c2219", 0.45, 0.05, 3.0)
    M["bronze"] = L.bronze("prop_bronze", "#8f6a3c", 0.3)
    M["reactor"] = L.metal("reactor_steel", "#9da2a0", 0.32, 0.05, 6.0)
    M["bunk"] = L.paint("bunk_frame", "#b7bcb4", 0.5, 0.04, 2.0)
    M["mattress"] = L.simple("mattress", "#5b6a74", 0.0, 0.85)
    M["torp"] = L.paint("torpedo_paint", "#3d4a3f", 0.45, 0.08, 2.0)
    M["torp_war"] = L.paint("warhead_paint", "#6d5a2c", 0.45, 0.08, 2.0)
    M["console"] = L.paint("console_paint", "#7f8d88", 0.5, 0.05, 2.0)
    M["screen"] = L.simple("console_glass", "#0d1514", 0.0, 0.15, Emission_Color=L.hexlin("#7fd8b0"), Emission_Strength=0.0)
    M["water_in"] = L.water("flood_water", "#9fc9c0", "#1f4a48", 0.35)
    M["ballast_w"] = L.water("ballast_water", "#9fc9c0", "#1f4a48", 0.3)
    M["lamp"] = L.emit("compartment_lamp", "#fff3dc", 6.0)
    M["glow"] = L.emit("hot_glow", "#ff7a2a", 0.0)
    M["bore"] = L.simple("tube_bore", "#030404", 0.0, 0.9)
    M["torn"] = L.metal("torn_steel", "#6f6a63", 0.5, 0.15, 9.0, bump=0.2)
    return M


def _band(x0, x1, step):
    n = max(2, int(math.ceil(abs(x1 - x0) / step)) + 1)
    return np.linspace(x0, x1, n)


def outer_xs(x0, x1):
    xs = np.concatenate([_band(STERN_X, -36.0, 1.5), _band(-36.0, 56.0, 3.0)[1:], _band(56.0, BOW_X - 0.02, 0.8)[1:]])
    xs = xs[(xs >= x0 - 1e-6) & (xs <= x1 + 1e-6)]
    edges = [v for v in (x0, x1) if STERN_X <= v <= BOW_X]
    return np.unique(np.concatenate([xs, edges]))


def sail(M, cut):
    """The fin: long, low, rounded, with the masts and the rescue-capsule hatch on top."""
    x0, x1 = SAIL
    zt = HH - 0.3

    def sec(x):
        u = (x - x0) / (x1 - x0)
        w = 2.7 * (max(0.0, 1 - (2 * u - 1) ** 6)) ** 0.25 * (0.55 + 0.45 * math.sin(math.pi * min(1.0, u * 1.25)) ** 0.4)
        h = 7.6 * (0.9 + 0.1 * u) * max(0.0, 1 - ((u - 0.45) / 0.56) ** 8) ** 0.2
        return w, h
    bm = bmesh.new()
    ths, closed = _ang(cut, 48)
    rows = []
    xs = np.linspace(x0, x1, 40)
    for x in xs:
        w, h = sec(x)
        row = []
        for th in ths:
            c, s = math.cos(th), math.sin(th)
            # section: a tall rounded rectangle above the deck (only the upper half of the angle range is used)
            yy = max(0.02, w) * math.copysign(abs(c) ** 0.4, c)
            zz = zt + max(0.05, h) * (0.5 + 0.5 * math.copysign(abs(s) ** 0.4, s))
            row.append(bm.verts.new((x, yy, zz)))
        rows.append(row)
    n = len(ths)
    m = n if closed else n - 1
    for i in range(len(xs) - 1):
        for j in range(m):
            bm.faces.new((rows[i][j], rows[i][(j + 1) % n], rows[i + 1][(j + 1) % n], rows[i + 1][j]))
    ob = L.from_bm("sail", bm, [M["rubber"]], smooth=True)
    masts = [L.cyl(f"mast_{k}", (x0 + 9 + 2.2 * k, 0.0, zt + 6.0), (x0 + 9 + 2.2 * k, 0.0, zt + 9.5 + 0.8 * k), 0.22, M["mach_d"], n=12)
             for k in range(3)]
    return ob, masts


def stern(M, props_angle=0.0):
    """Twin shafts with seven-blade bronze propellers, horizontal planes and upper/lower rudders."""
    objs, props = [], []
    for sy in (1, -1):
        y = 3.4 * sy
        objs.append(L.cyl(f"shaft_fairing_{sy}", (-60.0, y * 0.55, -0.6), (-72.5, y, -0.6), 1.25, M["rubber"], n=24, r1=0.55))
        objs.append(L.cyl(f"shaft_{sy}", (-72.4, y, -0.6), (-74.4, y, -0.6), 0.42, M["pipe"], n=16))
        hub = L.cyl(f"prop_hub_{sy}", (-73.6, y, -0.6), (-75.6, y, -0.6), 0.8, M["bronze"], n=24, r1=0.35)
        blades = []
        for k in range(7):
            a = 2 * math.pi * k / 7
            bl = L.box(f"blade_{sy}_{k}", (0, 0, 1.85), (0.9, 0.09, 2.3), M["bronze"])
            bl.data.transform(Matrix.Rotation(math.radians(28), 4, "Z") @ Matrix.Translation((0, 0, 0)))
            bl.data.transform(Matrix.Rotation(a, 4, "X"))
            bl.data.transform(Matrix.Translation((-74.6, y, -0.6)))
            blades.append(bl)
        p = L.join([hub] + blades, f"propeller_{sy}")
        p.data.transform(Matrix.Translation((74.6, -y, 0.6)))
        p.location = (-74.6, y, -0.6)
        props.append(p)
    # planes and rudders (thin foils)
    objs.append(L.box("stern_planes", (-64.5, 0.0, -0.2), (7.0, 22.0, 0.45), M["rubber"], bevel=0.15))
    for sy in (1, -1):
        objs.append(L.box(f"plane_endfin_{sy}", (-64.5, 10.8 * sy, -0.2), (6.0, 0.35, 3.4), M["rubber"], bevel=0.1))
    objs.append(L.box("upper_rudder", (-66.0, 0.0, 4.1), (6.5, 0.45, 5.6), M["rubber"], bevel=0.15))
    objs.append(L.box("lower_rudder", (-66.0, 0.0, -4.0), (6.0, 0.45, 4.6), M["rubber"], bevel=0.15))
    return objs, props


def tube_muzzles(M):
    """Eight torpedo-tube openings in the bow (4 large 650 mm, 4 smaller 533 mm), shutters flush with the rubber."""
    pts = []
    for k, (y, z, r) in enumerate(((3.6, 1.2, 0.36), (1.9, 1.9, 0.36), (-1.9, 1.9, 0.36), (-3.6, 1.2, 0.36),
                                   (3.2, -1.2, 0.3), (1.6, -1.8, 0.3), (-1.6, -1.8, 0.3), (-3.2, -1.2, 0.3))):
        pts.append((k + 1, y, z, r))
    return pts


def kursk(M=None, cut="none", interior=True, wreck=0.0, tube_open=False, flood=None, ballast=0.0, blow=0.0, lights=0.0,
          fire1=0.0, fire2=0.0, props=0.0, x_range=(STERN_X - 6, BOW_X + 1), name="kursk", caus=False, wreck_fn=None,
          debris_n=0, seabed_local=-95.0):
    M = M or mats()
    T = {k: L.track(v) for k, v in dict(wreck=wreck, ballast=ballast, blow=blow, lights=lights, fire1=fire1, fire2=fire2).items()}
    flood = {int(k): L.track(v) for k, v in (flood or {}).items()}
    parts, anchors, anims = {}, {}, []
    xr0, xr1 = x_range
    rub = M["rubber_c"] if caus else M["rubber"]
    # ---------------------------------------------------------------- outer hull (light hull) and pressure hull
    ocut = "half" if cut in ("half", "pressure") else "none"
    pcut = "half" if cut == "half" else "none"
    tears = []                                       # (object, update(w)) - rebuilt when the wreck value changes
    parts["outer_hull"], parts["pressure_hull"] = [], []
    for lo, hi, key in ((STERN_X, SPLIT, "main"), (SPLIT, BOW_X - 0.02, "bow")):
        a0, a1 = max(lo, xr0), min(hi, xr1)
        if a1 - a0 < 0.5:
            continue
        xs = outer_xs(a0, a1)
        cap0 = xs[0] > STERN_X + 0.1 and (key == "main" or xs[0] > SPLIT + 1e-3)
        cap1 = xs[-1] < BOW_X - 0.5 and (key == "bow" or xs[-1] < SPLIT - 1e-3)
        ob = loft(f"{name}_outer_hull_{key}", xs, outer_sec, 0.09, ocut, [rub, M["steel_in"], M["cut"]], cap_ends=(cap0, cap1))
        parts["outer_hull"].append(ob)
        if key == "bow":
            tears.append(tearable(ob, TEAR_C, 10.5, petal=3.2, seed=1, crumple=0.8))
    stern_cap = None
    if xr0 <= STERN_X + 0.1:
        a, b, zc = outer_sec(STERN_X)
        stern_cap = L.cyl(f"{name}_stern_cap", (STERN_X + 0.05, 0, zc), (STERN_X - 0.6, 0, zc), min(a, b) * 0.95, rub, n=32, r1=0.6)
        parts["outer_hull"].append(stern_cap)
    ph = None
    for lo, hi, key in ((PH_AFT, SPLIT, "main"), (SPLIT, PH_FWD, "bow")):
        a0, a1 = max(lo, xr0), min(hi, xr1)
        if a1 - a0 < 0.5:
            continue
        pxs = np.unique(np.concatenate([_band(PH_AFT, -38.0, 1.0), _band(-38.0, 57.0, 1.5), _band(57.0, PH_FWD, 0.5), [a0, a1]]))
        pxs = pxs[(pxs >= a0 - 1e-6) & (pxs <= a1 + 1e-6)]
        cap0 = pxs[0] > PH_AFT + 0.1 and (key == "main" or pxs[0] > SPLIT + 1e-3)
        cap1 = pxs[-1] < PH_FWD - 0.1 and (key == "bow" or pxs[-1] < SPLIT - 1e-3)
        ph = loft(f"{name}_pressure_hull_{key}", pxs, lambda x: (ph_r(x), ph_r(x), 0.0), 0.05, pcut, [M["ph"], M["ph_in"], M["cut"]],
                  na=96, p=2.0, cap_ends=(cap0, cap1))
        parts["pressure_hull"].append(ph)
        if key == "bow":
            tears.append(tearable(ph, TEAR_C, 9.0, petal=1.8, seed=2, crumple=0.9))
    # end bulkheads of the pressure hull and the 8 internal bulkheads (heavier around the reactors)
    bks = []
    for k, bx in enumerate([PH_FWD - 0.1] + BULK + [PH_AFT + 0.1]):
        if not (xr0 <= bx <= xr1):
            continue
        th = 0.3 if bx in (16.0, 2.0) else 0.16
        bk = disc_x(f"{name}_bulkhead_{k}", bx, ph_r(bx) - 0.04, th, pcut, M["bulk"])
        bks.append(bk)
        if bx > 36.0:                                  # the walls of compartments 1-3 were wrecked
            tears.append(tearable(bk, TEAR_C, 10.0, petal=1.2, seed=3 + k, crumple=0.6))
    parts["bulkheads"] = bks
    # frames joining the two hulls (ribs every ~6 m) - the outer hull hangs on them
    ribs = []
    for xk in np.arange(-34.0, 56.0, 6.0):
        if not (xr0 < xk < xr1):
            continue
        a, b, zc = outer_sec(xk)
        for th in (_ang(pcut, 12)[0] if cut != "none" else np.linspace(-math.pi, math.pi, 12, endpoint=False)):
            if cut in ("half", "pressure") and math.cos(th) < -1e-6:
                continue
            p0 = Vector((xk, PH_R * math.cos(th), PH_R * math.sin(th)))
            y1, z1 = sec_pt(a - 0.08, b - 0.08, zc, th)
            p1 = Vector((xk, y1, z1))
            d = (p1 - p0)
            if d.length < 0.3:
                continue
            ribs.append(L.box(f"rib_{xk:.0f}_{th:.2f}", tuple((p0 + p1) / 2), (0.08, 0.08, d.length + 0.08), M["steel_in"]))
            R = d.normalized().to_track_quat("Z", "X").to_matrix().to_4x4()
            ribs[-1].data.transform(Matrix.Translation(-(p0 + p1) / 2))
            ribs[-1].data.transform(R)
            ribs[-1].data.transform(Matrix.Translation((p0 + p1) / 2))
    rib_bow = [r for r in ribs if float(r.name.split("_")[1]) > SPLIT]
    ribs = [r for r in ribs if r not in rib_bow]
    if ribs:
        parts["ribs"] = [L.join(ribs, f"{name}_ribs")]
    if rib_bow:
        parts["ribs_bow"] = [L.join(rib_bow, f"{name}_ribs_bow")]
    # ---------------------------------------------------------------- sail, stern, muzzles
    if xr0 <= SAIL[0] and SAIL[1] <= xr1:
        so, masts = sail(M, "none" if cut == "none" else "none")
        parts["sail"] = [so] + masts
        anchors["sail"] = ((SAIL[0] + SAIL[1]) / 2, 0.0, HH + 8.0)
    prop_objs = []
    if xr0 <= -60.0:
        so, prop_objs = stern(M)
        parts["stern"] = so
        parts["propellers"] = prop_objs
        anchors["propellers"] = (-74.6, -3.4, -0.6)
    muz = []
    if xr1 >= 70.0:
        for k, y, z, r in tube_muzzles(M):
            if cut in ("half", "pressure") and y < 0:
                continue
            x = BOW_X - 9.5 + 0.6 * abs(z)
            a, b, zc = outer_sec(x)
            # put the shutter on the hull surface (outward along y)
            ys = math.copysign(abs(y) + 0.0, y)
            if k == 4 and tube_open:                    # No. 4: the outer door blown off - a dark open bore with a torn rim
                muz.append(L.cyl(f"tube_bore_{k}", (x + 0.02, ys * 1.0, z), (x - 0.25, ys * 0.9, z), r - 0.02, M["bore"], n=24))
                muz.append(L.cyl(f"tube_rim_{k}", (x + 0.02, ys * 1.0, z), (x - 0.25, ys * 0.9, z), r + 0.09, M["cut"], n=24))
                continue
            muz.append(L.cyl(f"tube_shutter_{k}", (x, ys * 1.0, z), (x - 0.3, ys * 0.9, z), r + 0.05, M["mach_d"], n=24))
        anchors["tube4"] = tuple(T4)
    anchors["torpedo_room"] = ((COMP_X[0][0] + COMP_X[0][1]) / 2, 0.0, 0.5)
    anchors["control_room"] = (42.5, 0.0, 1.5)
    anchors["reactors"] = (9.0, 0.0, 0.5)
    anchors["turbines"] = (-17.0, 0.0, 0.5)
    anchors["ninth"] = (-44.0, 0.0, 0.0)
    anchors["outer_hull"] = (20.0, -HB * 0.72, HH * 0.6)
    anchors["pressure_hull"] = (20.0, -0.3, -PH_R * 0.9)
    anchors["bow"] = (70.0, 0.0, 2.0)
    anchors["escape_hatch"] = (-45.0, 0.0, HH + 0.3)
    if muz:
        parts["muzzles"] = muz
    # aft escape hatch over compartment 9 (a round hatch ring on the deck) - the rescue target
    if xr0 <= -45.0:
        a, b, zc = outer_sec(-45.0)
        parts["aft_hatch"] = [L.cyl(f"{name}_aft_hatch_ring", (-45.0, 0, b - 0.35), (-45.0, 0, b + 0.25), 0.9, M["mach_d"], n=32),
                              L.cyl(f"{name}_aft_hatch_lid", (-45.0, 0, b + 0.25), (-45.0, 0, b + 0.33), 0.72, M["pipe"], n=32)]
    # ---------------------------------------------------------------- interior (only seen in a cut)
    if interior and cut in ("half",):
        parts.update(interior_parts(M, name, xr0, xr1))
    # ---------------------------------------------------------------- ballast tanks, air bottles (between the hulls)
    bal = []
    if cut in ("half", "pressure"):
        bal_parts, bal_anim = ballast_parts(M, name, T, xr0, xr1)
        parts.update(bal_parts)
        anims.append(bal_anim)
    # ---------------------------------------------------------------- flood water in compartments
    if flood and cut == "half":
        fp, fa = flood_parts(M, name, flood, xr0, xr1)
        parts.update(fp)
        anims.append(fa)
    # ---------------------------------------------------------------- torn pieces inside the bow
    for key in ("decks_bow", "ribs_bow"):
        for ob in parts.get(key, []):
            tears.append(tearable(ob, TEAR_C, 9.5, petal=1.0, seed=11 + len(tears), crumple=0.7))
    room1 = parts.get("torpedo_room", [])
    # debris: torn plates of hull and casing thrown out by the second blast; they settle on the seabed around the bow
    debris, deb_path = [], None
    if xr1 > 50.0 and debris_n:
        debris, deb_path = make_debris(M, name, debris_n, seabed_local)
        parts["debris"] = debris
    # ---------------------------------------------------------------- the root: everything moves as one boat
    root = bpy.data.objects.new(f"{name}_root", None)
    L.link(root)
    for objs in parts.values():
        for o in objs:
            if o.parent is None:
                o.parent = root
    for p in prop_objs:                                 # propellers spin about their own hub
        p.rotation_mode = "XYZ"
    lamp_em = [n for n in M["lamp"].node_tree.nodes if n.type == "EMISSION"]
    W = {"w": None}

    def anim(s, t, tl):
        for a_ in anims:
            a_(s, t, tl)
        for p in prop_objs:
            p.rotation_euler = (2 * math.pi * float(props) * t * (1 if p.name.endswith("_1") else -1), 0.0, 0.0)
        for e in lamp_em:
            e.inputs["Strength"].default_value = 6.0 * T["lights"](s)
        w = max(0.0, min(1.0, wreck_fn(s, tl) if wreck_fn else T["wreck"](s)))
        if W["w"] is None or abs(w - W["w"]) > 1e-4:
            for ob, upd in tears:
                upd(w)
            for ob in room1 + muz:
                ob.hide_render = w > 0.3
            W["w"] = w
        if deb_path:
            deb_path(w)
    return {"parts": parts, "anchors": anchors, "root": root, "anim": anim, "M": M}


def tearable(ob, center, radius, petal=2.5, seed=1, crumple=0.4):
    """Make a shell mesh tear open around center as w goes 0 -> 1: faces inside a jagged, growing radius vanish (the
    plating blown away), faces on the rim turn to bare torn steel, and the plating around the hole is peeled outward
    in petals (away from the blast) and crumpled.  Returns (ob, update(w)); update rebuilds the mesh."""
    from mathutils import noise
    me = ob.data
    nv = len(me.vertices)
    V0 = np.zeros(nv * 3)
    me.vertices.foreach_get("co", V0)
    V0 = V0.reshape(-1, 3)
    F = [tuple(pg.vertices) for pg in me.polygons]
    MI = np.array([pg.material_index for pg in me.polygons])
    C = np.array(center)
    off = Vector((seed * 17.3, seed * 5.1, seed * 2.7))
    jag = np.array([noise.noise(Vector(v) * 0.22 + off) for v in V0])           # -1..1, smooth, ~4 m features
    fine = np.array([noise.noise(Vector(v) * 0.9 + off * 2) for v in V0])
    D = np.linalg.norm(V0 - C, axis=1) * (1.0 + 0.32 * jag + 0.08 * fine)
    Fv = [np.array(f) for f in F]
    DF = np.array([D[f].mean() for f in Fv])
    rad = V0 - C
    rad /= np.maximum(1e-6, np.linalg.norm(rad, axis=1))[:, None]
    radial = V0.copy()
    radial[:, 0] = 0.0
    radial /= np.maximum(1e-6, np.linalg.norm(radial, axis=1))[:, None]
    outd = 0.6 * rad + 0.4 * radial
    cr = np.stack([[noise.noise(Vector(v) * 0.5 + off * 3 + Vector((k * 31.0, 0, 0))) for k in range(3)] for v in V0])
    has_cut_slot = len(ob.material_slots) >= 3
    state = {"w": -1.0}
    faces_all = F

    def update(w):
        if abs(w - state["w"]) < 1e-5:
            return
        state["w"] = w
        R = radius * w
        if w <= 1e-4:
            keep = np.ones(len(F), bool)
            V = V0
            mi = MI
        else:
            keep = DF > R
            e = np.exp(-np.maximum(0.0, D - R) / 2.2)
            V = V0 + outd * (petal * w * e)[:, None] + cr * (crumple * w * np.exp(-np.maximum(0.0, D - R) / 4.0))[:, None]
            mi = MI.copy()
            if has_cut_slot:
                mi[(DF > R) & (DF < R + 0.9)] = 2
        me.clear_geometry()
        fk = [faces_all[i] for i in np.nonzero(keep)[0]]
        me.from_pydata(V.tolist(), [], fk)
        me.polygons.foreach_set("material_index", mi[keep].astype(np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(len(fk), bool))
        me.update()
        ob.hide_render = len(fk) == 0
    update(0.0)
    return ob, update


def make_debris(M, name, n, seabed_local):
    """n torn plates (bent, jagged) that fly out of the bow when the second blast opens it, slowed hard by the water,
    and come to rest half-buried in the clay around the bow.  Returns (objects, path(w))."""
    rng = np.random.default_rng(7)
    obs, starts, ends, rots = [], [], [], []
    for i in range(n):
        w_, h_ = rng.uniform(0.8, 3.2), rng.uniform(0.6, 2.2)
        bm = bmesh.new()
        nx, ny = 5, 4
        vs = []
        for a in range(nx):
            for b in range(ny):
                x = (a / (nx - 1) - 0.5) * w_
                y = (b / (ny - 1) - 0.5) * h_
                z = 0.25 * math.sin(1.7 * x + i) * w_ * 0.25 + rng.normal(0, 0.06)
                x += rng.normal(0, 0.12) if a in (0, nx - 1) else 0
                y += rng.normal(0, 0.12) if b in (0, ny - 1) else 0
                vs.append(bm.verts.new((x, y, z)))
        for a in range(nx - 1):
            for b in range(ny - 1):
                bm.faces.new((vs[a * ny + b], vs[(a + 1) * ny + b], vs[(a + 1) * ny + b + 1], vs[a * ny + b + 1]))
        sol = bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.06)
        ob = L.from_bm(f"{name}_debris_{i}", bm, [M["rubber"] if i % 3 else M["torn"]], smooth=False)
        obs.append(ob)
        p0 = np.array(TEAR_C) + rng.normal(0, 1.5, 3)
        ang = rng.uniform(-math.pi * 0.95, -math.pi * 0.05)        # thrown mostly out of the starboard side and down
        dist = rng.uniform(4.0, 22.0)
        p1 = np.array([TEAR_C.x + rng.normal(4, 7), TEAR_C.y + math.cos(ang) * 2 - dist * abs(math.sin(ang)) * 0.9 * (1 if i % 4 else -0.7),
                       seabed_local + 0.02])
        starts.append(p0)
        ends.append(p1)
        rots.append((rng.uniform(-1, 1, 3) * 6.0, np.array([rng.normal(0, 0.25), rng.normal(0, 0.25), rng.uniform(0, 6.28)])))

    def path(w):
        # w = 0: inside the hull (hidden); the plates fly while the bow tears (w 0.05..0.6), slow down, sink and settle
        for ob, p0, p1, (spin, rest) in zip(obs, starts, ends, rots):
            if w < 0.04:
                ob.hide_render = True
                continue
            ob.hide_render = False
            u = min(1.0, (w - 0.04) / 0.96)
            k = 1.0 - (1.0 - u) ** 3                       # fast out, slowing in the water
            arc = 3.0 * math.sin(math.pi * k) * (1 - u)
            pos = p0 + (p1 - p0) * k + np.array([0, 0, arc])
            r = rest + spin * (1.0 - k)
            ob.matrix_basis = Matrix.Translation(Vector(pos)) @ Matrix.Rotation(r[2], 4, "Z") @ Matrix.Rotation(r[1], 4, "Y") @ Matrix.Rotation(r[0], 4, "X")
    path(0.0)
    return obs, path


def interior_parts(M, name, xr0, xr1):
    """Decks and the main contents of the nine compartments (simplified but at true size), for the half section.
    Only objects on the y >= 0 side or straddling the centre line are built (the y < 0 half is cut away)."""
    P = {}
    decks = []
    for (x0, x1) in COMP_X:
        if x1 < xr0 or x0 > xr1:
            continue
        for zd in DECK_Z:
            xa, xb = max(x1, xr0) + 0.12, min(x0, xr1) - 0.12
            r = min(ph_r(xa), ph_r(xb)) - 0.05
            w = math.sqrt(max(0.0, r * r - zd * zd))
            decks.append(L.box(f"deck_{x0:.0f}_{zd}", ((xa + xb) / 2, w / 2, zd), (xb - xa, w, 0.06), M["deck"]))
    fwd = [d for d in decks if float(d.name.split("_")[1]) > SPLIT]
    decks = [d for d in decks if d not in fwd]
    P["decks"] = [L.join(decks, f"{name}_decks")] if decks else []
    P["decks_bow"] = [L.join(fwd, f"{name}_decks_bow")] if fwd else []
    content = []

    def inside(x):
        return xr0 < x < xr1
    # 1: torpedo room - racks of torpedoes on both sides, two levels; the tube breeches at the front
    room1 = []
    x0, x1 = COMP_X[0]
    if inside((x0 + x1) / 2):
        for lvl, zc in enumerate((-1.45, 1.65)):
            for k, y in enumerate((0.9, 1.9, 2.9)):
                war = (lvl + k) % 2 == 0
                c = L.cyl(f"rack_torp_{lvl}_{k}", (x1 + 1.0, y, zc), (x1 + 11.2, y, zc), 0.325 if k < 2 else 0.267,
                          M["torp_war"] if war else M["torp"], n=20)
                room1.append(c)
            room1.append(L.box(f"rack_{lvl}", (x1 + 6.0, 1.9, zc - 0.42), (10.5, 3.0, 0.12), M["mach_d"]))
            for xx in np.arange(x1 + 1.5, x1 + 11.0, 2.5):
                room1.append(L.box(f"rack_post_{lvl}_{xx:.0f}", (xx, 1.9, zc - 0.21), (0.12, 3.0, 0.3), M["mach_d"]))
        for k, y, z, r in tube_muzzles(M):
            if y < 0:
                continue
            room1.append(L.cyl(f"tube_breech_{k}", (x0 - 0.2, y * 0.5, z * 0.6), (x0 - 1.6, y * 0.5, z * 0.6), r + 0.12, M["bronze"], n=24))
    # 2: control room - consoles, periscope wells
    x0, x1 = COMP_X[1]
    if inside((x0 + x1) / 2):
        for k, xx in enumerate(np.arange(x1 + 1.5, x0 - 1.0, 1.6)):
            content.append(L.box(f"console_{k}", (xx, 3.0, DECK_Z[1] + 0.75), (1.2, 0.7, 1.5), M["console"]))
            content.append(L.box(f"console_scr_{k}", (xx, 2.64, DECK_Z[1] + 1.15), (0.8, 0.02, 0.5), M["screen"]))
        for k, xx in enumerate((41.0, 43.0)):
            content.append(L.cyl(f"periscope_{k}", (xx, 0.4 + 0.6 * k, DECK_Z[1] + 0.03), (xx, 0.4 + 0.6 * k, ph_r(xx) - 0.06), 0.28, M["pipe"], n=16))
    # 3-4: radio room and living quarters - cabinets, bunks
    x0, x1 = COMP_X[2]
    if inside((x0 + x1) / 2):
        for k, xx in enumerate(np.arange(x1 + 1.0, x0 - 0.5, 1.1)):
            content.append(L.box(f"radio_cab_{k}", (xx, 3.2, DECK_Z[1] + 0.95), (0.9, 0.6, 1.9), M["console"]))
    x0, x1 = COMP_X[3]
    if inside((x0 + x1) / 2):
        for k, xx in enumerate(np.arange(x1 + 1.2, x0 - 1.0, 2.2)):
            for zb in (DECK_Z[0] + 0.5, DECK_Z[0] + 1.4, DECK_Z[1] + 0.5, DECK_Z[1] + 1.4):
                content.append(L.box(f"bunk_{k}_{zb:.1f}", (xx, 3.0, zb), (1.95, 0.75, 0.06), M["bunk"]))
                content.append(L.box(f"mattress_{k}_{zb:.1f}", (xx, 3.0, zb + 0.09), (1.85, 0.68, 0.12), M["mattress"]))
            content.append(L.box(f"bunk_post_{k}", (xx - 0.99, 3.0, (DECK_Z[0] + DECK_Z[1]) / 2 + 0.6), (0.05, 0.75, 4.1), M["bunk"]))
    # 5: two reactors in their shielding tanks
    x0, x1 = COMP_X[4]
    if inside((x0 + x1) / 2):
        for k, xx in enumerate((x1 + 3.6, x0 - 3.6)):
            content.append(L.cyl(f"reactor_shield_{k}", (xx, 0.0, DECK_Z[0] + 0.03), (xx, 0.0, 2.9), 2.1, M["mach_d"], n=40))
            content.append(L.cyl(f"reactor_vessel_{k}", (xx, 0.0, 2.9), (xx, 0.0, 3.6), 1.3, M["reactor"], n=40))
            content.append(L.cyl(f"steam_gen_{k}", (xx + 1.0, 2.75, DECK_Z[0] + 0.03), (xx + 1.0, 2.75, 2.6), 0.75, M["reactor"], n=24))
        P["reactors"] = []
    # 6: auxiliary machinery
    x0, x1 = COMP_X[5]
    if inside((x0 + x1) / 2):
        for k, xx in enumerate(np.arange(x1 + 1.5, x0 - 1.0, 2.5)):
            content.append(L.box(f"aux_{k}", (xx, 2.4, DECK_Z[0] + 0.7), (1.8, 1.4, 1.35), M["mach"]))
    # 7-8: main turbines, reduction gear, generators; the two shafts run aft along the floor
    for ci in (6, 7):
        x0, x1 = COMP_X[ci]
        if inside((x0 + x1) / 2):
            content.append(L.cyl(f"turbine_{ci}", (x1 + 1.5, 1.8, -0.8), (x0 - 3.5, 1.8, -0.8), 1.25, M["mach"], n=32))
            content.append(L.box(f"gearbox_{ci}", (x0 - 2.0, 1.8, -1.0), (2.4, 2.4, 2.3), M["mach_d"]))
            content.append(L.cyl(f"condenser_{ci}", (x1 + 2.0, 0.2, -1.6), (x0 - 4.0, 0.2, -1.6), 0.6, M["mach_d"], n=20))
    # 9: shafts, steering hydraulics, pumps (detail in the "ninth" set)
    x0, x1 = COMP_X[8]
    if inside((x0 + x1) / 2):
        content.append(L.cyl("shaft_line_9", (x0 - 0.2, 1.6, -1.7), (x1 + 0.2, 1.6, -1.7), 0.25, M["pipe"], n=16))
        for k, xx in enumerate(np.arange(x1 + 1.5, x0 - 1.0, 2.6)):
            content.append(L.box(f"pump9_{k}", (xx, 2.3, DECK_Z[0] + 0.55), (1.4, 1.0, 1.05), M["mach"]))
    P["interior"] = [L.join(content, f"{name}_interior")] if content else []
    P["torpedo_room"] = [L.join(room1, f"{name}_torpedo_room")] if room1 else []
    # lamps along the deckheads (the compartments' own lights)
    lamps = []
    for (x0, x1) in COMP_X:
        cx = (x0 + x1) / 2
        if not inside(cx):
            continue
        for zd in DECK_Z:
            lamps.append(L.box(f"lamp_{cx:.0f}_{zd}", (cx, 1.2, zd + 2.25 if zd < 0 else 3.95), (2.0, 0.25, 0.06), M["lamp"]))
    P["lamps"] = [L.join(lamps, f"{name}_lamps")] if lamps else []
    return P


def ballast_parts(M, name, T, xr0, xr1):
    """Main ballast tanks: the space between the hulls fore and aft, split by tank walls; seawater in them (a level
    that drops when they are blown); a bank of high-pressure air bottles on top of the pressure hull with a pipe to the
    blow valves (closed - nobody opened them)."""
    P = {}
    walls, bottles, pipes, valves = [], [], [], []
    tanks = [(48.0, 56.0), (-36.0, -42.0)]
    for (xa, xb) in tanks:
        for xw in (xa, xb):
            if not (xr0 < xw < xr1):
                continue
            a, b, zc = outer_sec(xw)
            # a tank wall: ring between the hulls (approximated by a thick disc minus the pressure hull)
            ths = np.linspace(-math.pi / 2, math.pi / 2, 33)
            bm = bmesh.new()
            vi = [bm.verts.new((xw, PH_R * math.cos(t) + 0.01, PH_R * math.sin(t))) for t in ths]
            vo = [bm.verts.new((xw, sec_pt(a - 0.1, b - 0.1, zc, t)[0], sec_pt(a - 0.1, b - 0.1, zc, t)[1])) for t in ths]
            for j in range(len(ths) - 1):
                bm.faces.new((vi[j], vi[j + 1], vo[j + 1], vo[j]))
            walls.append(L.from_bm(f"tank_wall_{xw:.0f}", bm, [M["steel_in"]]))
    # air bottles: horizontal cylinders lying on top of the pressure hull between the hulls, forward of the sail
    for k, (xb_, yb) in enumerate(((44.0, 0.9), (44.0, 2.0), (44.0, 3.0))):
        if not (xr0 < xb_ < xr1):
            continue
        zb = math.sqrt(max(0.0, (PH_R + 0.45) ** 2 - yb ** 2)) + 0.05
        bottles.append(L.cyl(f"air_bottle_{k}", (xb_ - 3.0, yb, zb), (xb_ + 3.0, yb, zb), 0.4, M["air"], n=24))
        bottles.append(L.uv_sphere(f"air_bottle_end_a{k}", (xb_ - 3.0, yb, zb), 0.4, M["air"], seg=16, rings=8))
        bottles.append(L.uv_sphere(f"air_bottle_end_b{k}", (xb_ + 3.0, yb, zb), 0.4, M["air"], seg=16, rings=8))
        pipes.append(L.cyl(f"air_pipe_{k}", (xb_ + 3.4, yb, zb), (49.5, yb, zb), 0.06, M["pipe"], n=10))
        valves.append(L.cyl(f"blow_valve_{k}", (49.5, yb - 0.2, zb), (49.5, yb + 0.2, zb), 0.18, M["valve"], n=16))
    if walls:
        P["tank_walls"] = walls
    if bottles:
        P["air_bottles"] = [L.join(bottles, f"{name}_air_bottles")]
        P["air_pipes"] = [L.join(pipes + valves, f"{name}_blow_valves")]
    # tank water: a band of water between the hulls in each tank, its level a track
    wobjs = []
    for (xa, xb) in tanks:
        x_lo, x_hi = min(xa, xb) + 0.1, max(xa, xb) - 0.1
        if x_hi < xr0 or x_lo > xr1:
            continue
        ob = L.mesh(f"ballast_water_{xa:.0f}", [(0, 0, 0)] * 3, [(0, 1, 2)], M["ballast_w"])
        wobjs.append((ob, x_lo, x_hi))
    if wobjs:
        P["ballast_water"] = [w[0] for w in wobjs]

    def anim(s, t, tl):
        lvl = T["ballast"](s) * (1.0 - T["blow"](s))
        for ob, x_lo, x_hi in wobjs:
            _set_gap_water(ob, x_lo, x_hi, lvl)
    return P, anim


def _set_gap_water(ob, x0, x1, lvl, n=40):
    """Water between the hulls (y >= 0 half) from the keel up to a level (fraction 0..1 of the hull height)."""
    a, b, zc = outer_sec((x0 + x1) / 2)
    zl = -b + 2 * b * max(0.0, min(1.0, lvl))
    ths = np.linspace(-math.pi / 2, math.pi / 2, n)
    out_pts, in_pts = [], []
    for t in ths:
        y, z = sec_pt(a - 0.1, b - 0.1, zc, t)
        out_pts.append((max(0.0, y), min(z, zl)))
        yi, zi = (PH_R + 0.02) * math.cos(t), (PH_R + 0.02) * math.sin(t)
        in_pts.append((max(0.0, yi), min(zi, zl)))
    verts, faces = [], []
    for x in (x0, x1):
        for (y, z) in out_pts:
            verts.append((x, y, z))
        for (y, z) in in_pts:
            verts.append((x, y, z))
    m = len(ths)
    for side in (0, 1):
        o = side * 2 * m
        for j in range(m - 1):
            faces.append((o + j, o + j + 1, o + m + j + 1, o + m + j))
    for j in range(m - 1):
        for (aa, bb) in ((0, 0), (m, m)):
            faces.append((aa + j, 2 * m + aa + j, 2 * m + aa + j + 1, aa + j + 1))
    me = ob.data
    bm = bmesh.new()
    vv = [bm.verts.new(v) for v in verts]
    for f in faces:
        try:
            bm.faces.new([vv[i] for i in f])
        except ValueError:
            pass
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob.hide_render = lvl <= 0.01


def flood_parts(M, name, flood, xr0, xr1):
    """Sea water filling compartments (half section): a prism inside the pressure hull up to a level."""
    P, wob = {}, []
    for ci, tr in flood.items():
        x0, x1 = COMP_X[ci - 1]
        xa, xb = max(x1, xr0) + 0.2, min(x0, xr1) - 0.2
        if xb <= xa:
            continue
        ob = L.mesh(f"flood_{ci}", [(0, 0, 0)] * 3, [(0, 1, 2)], M["water_in"])
        wob.append((ob, xa, xb, tr))
    P["flood_water"] = [w[0] for w in wob]

    def anim(s, t, tl):
        for ob, xa, xb, tr in wob:
            f = tr(s)
            r = min(ph_r(xa), ph_r(xb)) - 0.06
            zl = -r + 2 * r * max(0.0, min(1.0, f))
            ths = np.linspace(-math.pi / 2, math.pi / 2, 40)
            pts = [(max(0.0, r * math.cos(t_)), min(r * math.sin(t_), zl)) for t_ in ths]
            pts = [(0.0, -r)] + pts + [(0.0, zl)]
            bm = bmesh.new()
            ra = [bm.verts.new((xa, y, z)) for y, z in pts]
            rb = [bm.verts.new((xb, y, z)) for y, z in pts]
            n = len(pts)
            for j in range(n):
                j2 = (j + 1) % n
                try:
                    bm.faces.new((ra[j], ra[j2], rb[j2], rb[j]))
                except ValueError:
                    pass
            try:
                bm.faces.new(ra[::-1])
                bm.faces.new(rb)
            except ValueError:
                pass
            bm.to_mesh(ob.data)
            bm.free()
            ob.data.update()
            ob.hide_render = f <= 0.01
    return P, anim
