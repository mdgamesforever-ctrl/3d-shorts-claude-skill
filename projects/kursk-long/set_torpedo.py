"""Set "torpedo": the Kursk's torpedo room and the practice torpedo (true scale, metres).

Frame: x forward (toward the bow), the room's floor at z = 0, its aft bulkhead (the wall to the control room) at x = 0, the
forward bulkhead at x = 13; the pressure hull is a cylinder of radius 4.6 m around the axis z = 2.4.  Eight torpedo tubes:
four 650 mm (upper row, z = 3.1) and four 533 mm (lower row, z = 1.6); their breeches (inner doors) stand in the room at
x = 7.0 and the tubes run forward through the bulkhead to the outer doors at x = 19.4 in the bow.  Tube 4 (650 mm,
starboard, y = -2.15) holds the 65-76A practice torpedo: 11 m long, 0.65 m wide, tail at x = 7.6.  Racks of torpedoes
(three levels, two columns) line both sides.

The 65-76A (Type 65) from the tail: contra-rotating propellers and cruciform fins (0 - 1.2 m), the turbine engine
(1.2 - 3.0), the combustion chamber where the peroxide's oxygen burns the kerosene (3.0 - 3.8), the kerosene tank
(3.8 - 4.8), the high-test peroxide (HTP) tank (4.8 - 7.8, ~1 t; its welded seam at 5.15), the control section
(7.8 - 9.0), the practice head (instruments in place of a warhead, 9.0 - 11.0).

args (numbers or [[s, v], ...] tracks):
  view      "room" (camera inside the room) | "tube" (the bow cut open on the starboard side: tube 4 and its torpedo
            sliced lengthwise) | "torpedo" (the torpedo alone on a cradle in a dark studio, cut open)
  cut       torpedo cut open lengthwise (True in "tube" / "torpedo" views)
  glow      {"htp"|"kero"|"engine"|"props"|"seam": track} tint the named part (what the voice is talking about)
  flow      track 0..1: HTP running from its tank to the engine, hot gas to the turbine (diagram particles)
  props     propeller turns per second
  leak      track 0..1: HTP seeping from the seam; fizz: track 0..1 decomposition (steam and oxygen fizzing off the seam
            and the tube wall); gas: track 0..1 the tube filling with steam; kero: track 0..1 the kerosene tank bursting
  blast_at  shot seconds of the explosion: flash, fireball out of the breech, both doors blown off; then fire
  fire      track 0..1 fire in the room; smoke: track; heat: track 0..1 the racked torpedoes heating (to a dull red at 1)
  wall      track 0..1 the aft bulkhead torn open; doors: "closed" | "open" (after the blast: both gone)
  flood     track 0..1 sea water on the floor (level up to 2 m); inflow: track 0..1 the jet pouring in at tube 4
  lights    track 0..1 the room's lights
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L
import sub as K

R_HULL, AX_Z = 4.6, 2.4
X_AFT, X_FWD = 0.0, 13.0
X_BREECH, X_MUZZLE = 7.0, 19.4
TUBES = [(-2.15, 3.1, 0.335), (-0.75, 3.1, 0.335), (0.75, 3.1, 0.335), (2.15, 3.1, 0.335),
         (-1.8, 1.6, 0.272), (-0.65, 1.6, 0.272), (0.65, 1.6, 0.272), (1.8, 1.6, 0.272)]
T4Y, T4Z, T4R = TUBES[0]
TORP_X0, TORP_L, TORP_R = 7.6, 11.0, 0.325
SEAM_X = TORP_X0 + 5.15
FIRE_PATCHES = [(6.3, -2.0), (5.2, -0.6), (4.0, 1.2), (8.5, -2.9), (2.5, -2.6), (9.5, 2.6), (3.0, 2.8), (7.2, 0.4)]
SECTIONS = {"props": (0.0, 1.2), "engine": (1.2, 3.0), "comb": (3.0, 3.8), "kero": (3.8, 4.8), "htp": (4.8, 7.8),
            "ctrl": (7.8, 9.0), "head": (9.0, 11.0)}


def rev(name, prof, mats, cut=False, n=48, center=(0.0, 0.0), inner=None, mat_idx=None):
    """Surface of revolution about the x axis through (y, z) = center.  prof: [(x, r)].  inner: [(x, r)] for a thick wall
    (slot 1 = inner face, slot 2 = cut faces).  cut: keep only y >= center (a camera on -Y sees inside)."""
    bm = bmesh.new()
    if cut:
        ths = np.linspace(-math.pi / 2, math.pi / 2, n // 2 + 1)
    else:
        ths = np.linspace(0, 2 * math.pi, n, endpoint=False)
    cy, cz = center

    def ring(x, r):
        return [bm.verts.new((x, cy + r * math.cos(t), cz + r * math.sin(t))) for t in ths]
    O = [ring(x, r) for x, r in prof]
    m = len(ths)
    seg = m - 1 if cut else m
    for i in range(len(prof) - 1):
        for j in range(seg):
            j2 = (j + 1) % m
            f = bm.faces.new((O[i][j], O[i + 1][j], O[i + 1][j2], O[i][j2]))
            f.material_index = 0
    if inner:
        I = [ring(x, r) for x, r in inner]
        for i in range(len(inner) - 1):
            for j in range(seg):
                j2 = (j + 1) % m
                f = bm.faces.new((I[i][j], I[i][j2], I[i + 1][j2], I[i + 1][j]))
                f.material_index = 1
        if cut and len(inner) == len(prof):
            for i in range(len(prof) - 1):
                for j in (0, m - 1):
                    f = bm.faces.new((O[i][j], I[i][j], I[i + 1][j], O[i + 1][j]) if j == 0 else (O[i][j], O[i + 1][j], I[i + 1][j], I[i][j]))
                    f.material_index = 2
        if len(inner) == len(prof):
            for k in (0, len(prof) - 1):
                for j in range(seg):
                    j2 = (j + 1) % m
                    f = bm.faces.new((O[k][j], O[k][j2], I[k][j2], I[k][j]) if k == 0 else (O[k][j], I[k][j], I[k][j2], O[k][j2]))
                    f.material_index = 2
    elif cut:                                            # a solid cut open: close the slice with a flat face
        for i in range(len(prof) - 1):
            a, b = O[i], O[i + 1]
            f = bm.faces.new((a[0], b[0], bm.verts.new((prof[i + 1][0], cy, cz)), bm.verts.new((prof[i][0], cy, cz))))
            f.material_index = min(2, len(mats) - 1)
            f = bm.faces.new((a[-1], bm.verts.new((prof[i][0], cy, cz)), bm.verts.new((prof[i + 1][0], cy, cz)), b[-1]))
            f.material_index = min(2, len(mats) - 1)
    bm.normal_update()
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    return L.from_bm(name, bm, mats, smooth=True)


def mats():
    M = {}
    M["hull_in"] = L.paint("room_paint", "#9aa596", 0.55, 0.07, 2.5)
    M["hull_cut"] = L.metal("room_cut", "#b4b8b6", 0.3, 0.05, 20.0)
    M["hull_out"] = L.paint("room_hull_out", "#3c3330", 0.6, 0.1, 2.0)
    M["deck"] = L.metal("room_deck", "#6b6e68", 0.5, 0.12, 6.0, bump=0.08)
    M["bulk"] = L.paint("room_bulkhead", "#a3ab9c", 0.55, 0.06, 3.0)
    M["tube"] = L.metal("tube_steel", "#7b807d", 0.38, 0.06, 8.0)
    M["tube_in"] = L.metal("tube_bore", "#8f8a7c", 0.3, 0.05, 12.0)
    M["bronze"] = L.bronze("breech_bronze", "#8a6a3e", 0.32)
    M["door"] = L.metal("door_steel", "#6c706d", 0.4, 0.08, 6.0)
    M["rack"] = L.paint("rack_paint", "#4a514c", 0.5, 0.1, 3.0)
    M["torp"] = L.red_hot("rack_torpedo")                 # dark green paint that can heat to a dull red
    _tint(M["torp"], "#33402f")
    M["war"] = L.red_hot("rack_warhead")
    _tint(M["war"], "#5b4c2a")
    M["t_body"] = L.paint("t65_body", "#3a473d", 0.42, 0.08, 2.0)
    M["t_head"] = L.paint("t65_head", "#b9bcb4", 0.42, 0.06, 2.0)
    M["t_cut"] = L.metal("t65_cut", "#c3c5c2", 0.28, 0.04, 20.0)
    M["t_inner"] = L.metal("t65_inner", "#8d918c", 0.35, 0.06, 6.0)
    M["htp"] = L.water("htp_liquid", "#e9f3f6", "#9fb8c4", 0.25)      # clear, colourless (a faint blue in bulk)
    M["kero"] = L.water("kerosene", "#f1e4b8", "#b99b4c", 0.35)       # pale straw yellow
    M["engine"] = L.metal("turbine_steel", "#a7a49c", 0.3, 0.05, 10.0)
    M["comb"] = L.metal("chamber_steel", "#857e74", 0.35, 0.08, 8.0)
    M["ctrl"] = L.paint("gyro_box", "#4b5a52", 0.5, 0.05, 3.0)
    M["wire"] = L.paint("wire_red", "#8f2a22", 0.5, 0.05, 3.0)
    M["weld"] = L.metal("weld_bead", "#9a958c", 0.45, 0.2, 40.0, bump=0.4)
    M["glow_htp"] = L.emit("glow_htp", "#7fe0ff", 0.0)
    M["lamp"] = L.emit("room_lamp", "#fff1d6", 8.0)
    M["sea"] = L.water("inflow_sea", "#cfe6e2", "#2a5a58", 0.25)
    M["rubber"] = L.rubber_hull("bow_rubber")
    return M


def _tint(m, hexcol):
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = L.hexlin(hexcol)


def hull_y(z, r=R_HULL):
    return math.sqrt(max(0.0, r * r - (z - AX_Z) ** 2))


def torpedo(M, name, x0, y, z, cut, glow_mats):
    """The 65-76A: body shell, internal parts (only seen when cut), fins and two propellers.  Returns (objs, refs)."""
    R = TORP_R
    prof = [(x0 + 0.0, 0.16), (x0 + 0.35, 0.24), (x0 + 1.2, R * 0.97), (x0 + 1.6, R)] + \
           [(x0 + v, R) for v in (3.0, 4.8, 7.8, 9.0, 9.6)] + [(x0 + 9.6 + 1.4 * u, R * math.sqrt(max(0.0, 1 - u ** 2.2)) + 1e-3) for u in np.linspace(0.08, 1.0, 10)]
    inner = [(x, max(0.002, r - 0.012)) for x, r in prof]
    body_mats = [M["t_body"], M["t_inner"], M["t_cut"]]
    objs = {}
    # body in two pieces so the head can carry its own paint
    nb = 9
    objs["body"] = rev(f"{name}_body", prof[:nb], body_mats, cut=cut, n=64, center=(y, z), inner=inner[:nb])
    objs["head"] = rev(f"{name}_head", prof[nb - 1:], [M["t_head"], M["t_inner"], M["t_cut"]], cut=cut, n=64, center=(y, z), inner=inner[nb - 1:])
    ri = R - 0.03
    if cut:
        # HTP tank: a cylinder with domed ends, the liquid inside, the girth weld that failed
        a, b = x0 + 4.85, x0 + 7.75
        tank_p = [(a, 0.02), (a + 0.08, ri * 0.8), (a + 0.2, ri)] + [(b - 0.2, ri), (b - 0.08, ri * 0.8), (b, 0.02)]
        objs["htp_tank"] = rev(f"{name}_htp_tank", tank_p, [M["t_inner"], M["t_inner"], M["t_cut"]], cut=True, n=48, center=(y, z),
                               inner=[(x, max(0.005, r - 0.008)) for x, r in tank_p])
        liq = [(a + 0.03, 0.02), (a + 0.1, ri * 0.78), (a + 0.21, ri - 0.012)] + [(b - 0.21, ri - 0.012), (b - 0.1, ri * 0.78), (b - 0.03, 0.02)]
        objs["htp"] = rev(f"{name}_htp", liq, [glow_mats["htp"], glow_mats["htp"], glow_mats["htp"]], cut=True, n=48, center=(y, z))
        objs["seam"] = rev(f"{name}_seam", [(SEAM_X - TORP_X0 + x0 - 0.02, R + 0.002), (SEAM_X - TORP_X0 + x0 + 0.02, R + 0.002)],
                           [glow_mats["seam"]], cut=True, n=64, center=(y, z),
                           inner=[(SEAM_X - TORP_X0 + x0 - 0.02, R - 0.02), (SEAM_X - TORP_X0 + x0 + 0.02, R - 0.02)])
        # kerosene tank
        a, b = x0 + 3.85, x0 + 4.75
        kp = [(a, 0.02), (a + 0.06, ri * 0.85), (a + 0.15, ri), (b - 0.15, ri), (b - 0.06, ri * 0.85), (b, 0.02)]
        objs["kero_tank"] = rev(f"{name}_kero_tank", kp, [M["t_inner"], M["t_inner"], M["t_cut"]], cut=True, n=48, center=(y, z),
                                inner=[(x, max(0.005, r - 0.008)) for x, r in kp])
        kl = [(a + 0.03, 0.02), (a + 0.08, ri * 0.8), (a + 0.16, ri - 0.012), (b - 0.16, ri - 0.012), (b - 0.08, ri * 0.8), (b - 0.03, 0.02)]
        objs["kero"] = rev(f"{name}_kero", kl, [glow_mats["kero"]] * 3, cut=True, n=48, center=(y, z))
        # combustion chamber with the catalyst pack; turbine engine; shafts
        objs["comb"] = rev(f"{name}_comb", [(x0 + 3.05, 0.05), (x0 + 3.15, 0.19), (x0 + 3.7, 0.19), (x0 + 3.78, 0.08)],
                           [glow_mats["comb"], M["t_inner"], M["t_cut"]], cut=True, n=40, center=(y, z))
        eng = [(x0 + 1.25, 0.06), (x0 + 1.35, 0.22), (x0 + 1.8, 0.27), (x0 + 2.6, 0.27), (x0 + 2.95, 0.15)]
        objs["engine"] = rev(f"{name}_engine", eng, [glow_mats["engine"], M["t_inner"], M["t_cut"]], cut=True, n=40, center=(y, z))
        objs["pipes"] = L.join([L.cyl(f"{name}_feed_htp", (x0 + 4.85, y + 0.12, z - 0.18), (x0 + 3.7, y + 0.12, z - 0.18), 0.03, M["wire"], n=10),
                                L.cyl(f"{name}_feed_kero", (x0 + 3.85, y + 0.12, z + 0.15), (x0 + 3.7, y + 0.12, z + 0.15), 0.025, M["comb"], n=10),
                                L.cyl(f"{name}_shaft", (x0 + 0.3, y, z), (x0 + 1.3, y, z), 0.045, M["engine"], n=12)], f"{name}_pipes")
        objs["ctrl"] = L.box(f"{name}_gyro", (x0 + 8.4, y + 0.08, z), (0.9, 0.3, 0.42), M["ctrl"], bevel=0.02)
        objs["inst"] = L.join([L.box(f"{name}_instruments", (x0 + 9.7, y + 0.06, z), (0.9, 0.26, 0.36), M["ctrl"], bevel=0.02),
                               L.box(f"{name}_inst_mount", (x0 + 9.7, y + 0.06, z - 0.245), (0.5, 0.06, 0.15), M["ctrl"])], f"{name}_instruments")
    # fins (cruciform) and the two contra-rotating propellers
    fins = []
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        if cut and math.cos(a) < -0.1:
            continue
        f = L.box(f"{name}_fin_{k}", (x0 + 0.7, 0, 0.28), (0.7, 0.025, 0.24), M["t_body"])
        f.data.transform(Matrix.Translation((0, y, z)) @ Matrix.Rotation(a - math.pi / 2, 4, "X"))
        fins.append(f)
    objs["fins"] = L.join(fins, f"{name}_fins")
    props = []
    for k, (xp, nbl, tw) in enumerate(((x0 + 0.12, 4, 25), (x0 + 0.32, 4, -25))):
        bl = []
        for j in range(nbl):
            b_ = L.box(f"{name}_pb{k}{j}", (0, 0, 0.17), (0.09, 0.012, 0.2), M["bronze"])
            b_.data.transform(Matrix.Rotation(math.radians(tw), 4, "Z"))
            b_.data.transform(Matrix.Rotation(j * 2 * math.pi / nbl + k * 0.4, 4, "X"))
            bl.append(b_)
        bl.append(L.cyl(f"{name}_ph{k}", (-0.06, 0, 0), (0.06, 0, 0), 0.07, M["bronze"], n=16))
        p = L.join(bl, f"{name}_prop_{k}")
        p.location = (xp, y, z)
        props.append(p)
    objs["props"] = props
    return objs


def build(view="room", cut=None, glow=None, flow=0.0, props=0.0, leak=0.0, fizz=0.0, gas=0.0, kero=0.0, blast_at=None,
          fire=0.0, smoke=0.0, heat=0.0, wall=0.0, doors="closed", flood=0.0, inflow=0.0, lights=1.0, torp_in=True, **_):
    if cut is None:
        cut = view in ("tube", "torpedo")
    T = {k: L.track(v) for k, v in dict(flow=flow, leak=leak, fizz=fizz, gas=gas, kero=kero, fire=fire, smoke=smoke,
                                         heat=heat, wall=wall, flood=flood, inflow=inflow, lights=lights).items()}
    G = {k: L.track(v) for k, v in (glow or {}).items()}
    TPr = L.track(props)
    M = mats()
    parts, anchors, anims, posts, free, embed, sg = {}, {}, [], [], {}, {}, {}
    ground = []
    # glow-able copies of materials (emission added on the part the voice names)
    gm = {}
    for key, base, col in (("htp", M["htp"], "#8fe6ff"), ("kero", M["kero"], "#ffd27a"), ("engine", M["engine"], "#ffb070"),
                           ("comb", M["comb"], "#ff9a4a"), ("seam", M["weld"], "#ff6a3a")):
        gm[key] = base
        p = next((n for n in base.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if p is not None:
            p.inputs["Emission Color"].default_value = L.hexlin(col)
    blasted = blast_at is not None
    if view == "torpedo":
        tx0, ty, tz = -5.5, 0.0, 0.0
    else:
        tx0, ty, tz = TORP_X0, T4Y, T4Z - 0.01
    # ---------------------------------------------------------------- the torpedo
    tobj = torpedo(M, "t65", tx0, ty, tz, cut, gm) if torp_in else {}
    for k_, v in tobj.items():
        parts["torp_" + k_] = v if isinstance(v, list) else [v]
    anchors.update({"htp": (tx0 + 6.3, ty, tz), "kero": (tx0 + 4.3, ty, tz), "engine": (tx0 + 2.1, ty, tz),
                    "props": (tx0 + 0.2, ty, tz), "seam": (tx0 + 5.15, ty, tz + TORP_R), "head": (tx0 + 10.0, ty, tz),
                    "comb": (tx0 + 3.4, ty, tz)})
    tparts = [k_ for k_ in parts if k_.startswith("torp_")]
    if view == "torpedo":
        # a cradle: two saddles on a dark floor
        st = L.paint("cradle", "#2e3332", 0.5, 0.06, 3.0)
        cr = [L.box(f"cradle_{k}", (tx0 + xx, 0.0, -TORP_R - 0.3), (0.35, 0.7, 0.6), st) for k, xx in enumerate((2.4, 8.4))]
        floor = L.box("studio_floor", (0.0, 0.0, -TORP_R - 0.62), (40.0, 40.0, 0.04), L.paint("studio_floor", "#121516", 0.7, 0.05, 2.0))
        parts["cradle"] = cr
        parts["floor"] = [floor]
        ground.append("floor")
        sg.update({k_: "one torpedo" for k_ in tparts})
        embed.update({k_: "parts nested inside the torpedo's body" for k_ in tparts})
    else:
        sg.update({k_: "one torpedo" for k_ in tparts})
        embed.update({k_: "the torpedo lies in its tube" for k_ in tparts})
        # ------------------------------------------------------------ room: pressure hull, floor, bulkheads
        hull_cut = view == "tube"
        hp = [(X_AFT - 0.2, R_HULL), (X_FWD + 0.2, R_HULL)]
        hull = rev("room_hull", hp, [M["hull_out"], M["hull_in"], M["hull_cut"]], cut=False, n=96, center=(0.0, AX_Z),
                   inner=[(X_AFT - 0.2, R_HULL - 0.05), (X_FWD + 0.2, R_HULL - 0.05)])
        if hull_cut:                                        # starboard half removed so the camera sees in
            _keep_side(hull, y_min=-0.0)
        parts["room_hull"] = [hull]
        w = hull_y(0.0, R_HULL - 0.05)
        deck = L.box("room_deck", ((X_AFT + X_FWD) / 2, (0.0 if not hull_cut else w / 2), -0.03), (X_FWD - X_AFT, 2 * w if not hull_cut else w, 0.06), M["deck"])
        parts["room_deck"] = [deck]
        ground.append("room_deck")
        aft = K.disc_x("aft_bulkhead", X_AFT, R_HULL - 0.06, 0.2, "half" if hull_cut else "none", M["bulk"], n=96)
        aft.data.transform(Matrix.Translation((0, 0, AX_Z)))
        fwd = K.disc_x("fwd_bulkhead", X_FWD, R_HULL - 0.06, 0.25, "half" if hull_cut else "none", M["bulk"], n=96)
        fwd.data.transform(Matrix.Translation((0, 0, AX_Z)))
        parts["bulkheads"] = [aft, fwd]
        sg["bulkheads"] = "welded into the hull"
        embed["bulkheads"] = "bulkheads welded through the deck plating to the hull"
        embed["room_hull"] = "the deck plating is welded into the hull"
        wall_tear = K.tearable(aft, Vector((X_AFT, 0.8, 2.4)), 4.2, petal=-1.6, seed=5, crumple=0.5)
        # ------------------------------------------------------------ tubes, breeches, inner and outer doors
        tubes, breeches = [], []
        for i, (yy, zz, rr) in enumerate(TUBES):
            if hull_cut and yy < -0.5 and i != 0:
                pass
            ccut = hull_cut and i == 0
            tubes.append(rev(f"tube_{i}", [(X_BREECH, rr + 0.045), (X_MUZZLE, rr + 0.045)], [M["tube"], M["tube_in"], M["hull_cut"]],
                             cut=ccut, n=40, center=(yy, zz), inner=[(X_BREECH, rr), (X_MUZZLE, rr)]))
            breeches.append(rev(f"breech_{i}", [(X_BREECH - 0.12, rr + 0.11), (X_BREECH + 0.35, rr + 0.11)], [M["bronze"], M["tube_in"], M["hull_cut"]],
                                cut=ccut, n=40, center=(yy, zz), inner=[(X_BREECH - 0.12, rr + 0.02), (X_BREECH + 0.35, rr + 0.02)]))
        parts["tubes"] = [L.join(tubes, "tubes")]
        parts["breeches"] = [L.join(breeches, "breeches")]
        # tube supports down to the floor
        sup = [L.box(f"tube_stand_{i}_{xx}", (xx, yy, (zz - rr - 0.05) / 2), (0.2, 0.2, zz - rr - 0.05), M["rack"])
               for i, (yy, zz, rr) in enumerate(TUBES) if zz < 2.0 for xx in (X_BREECH + 1.0, X_FWD - 1.0)]
        sup += [L.box(f"tube_hanger_{i}", (X_BREECH + 1.0, yy, zz - rr - 0.6), (0.16, 0.16, 1.2), M["rack"]) for i, (yy, zz, rr) in enumerate(TUBES) if zz > 2.0]
        parts["tube_stands"] = [L.join(sup, "tube_stands")]
        embed["tube_stands"] = "welded to the tubes and the deck"
        doors_in, doors_out = [], []
        for i, (yy, zz, rr) in enumerate(TUBES):
            d = L.cyl(f"inner_door_{i}", (X_BREECH - 0.12, yy, zz), (X_BREECH - 0.24, yy, zz), rr + 0.12, M["door"], n=40)
            hub = L.cyl(f"inner_door_hub_{i}", (X_BREECH - 0.24, yy, zz), (X_BREECH - 0.34, yy, zz), 0.1, M["bronze"], n=16)
            dd = L.join([d, hub], f"inner_door_{i}")
            doors_in.append(dd)
            if not (hull_cut and i == 0):
                od = L.cyl(f"outer_door_{i}", (X_MUZZLE, yy, zz), (X_MUZZLE + 0.1, yy, zz), rr + 0.06, M["door"], n=40)
                doors_out.append(od)
            else:
                od = rev(f"outer_door_{i}", [(X_MUZZLE, rr + 0.06), (X_MUZZLE + 0.1, rr + 0.06)], [M["door"], M["door"], M["hull_cut"]],
                         cut=True, n=40, center=(yy, zz))
                doors_out.append(od)
        parts["inner_doors"] = doors_in
        parts["outer_doors"] = doors_out
        embed["inner_doors"] = "shut on the breech ring"
        embed["outer_doors"] = "shut on the muzzle"
        embed["tubes"] = "the tubes pass through the forward bulkhead"
        embed["breeches"] = "the breech ring is part of the tube"
        sg["tubes"] = "eight tubes in one bank"
        # the bow casing around the tubes beyond the bulkhead (seen in the tube view)
        if hull_cut:
            def bsec(x):
                u = (x - X_FWD) / (X_MUZZLE + 0.6 - X_FWD)
                f = 1.0 - 0.55 * u ** 1.6
                return (R_HULL + 0.6) * f, (R_HULL + 0.4) * f, AX_Z
            xs = np.linspace(X_FWD, X_MUZZLE + 0.6, 24)
            bow = K.loft("bow_casing", xs, bsec, 0.06, "half", [M["rubber"], M["hull_in"], M["hull_cut"]], p=2.2)
            parts["bow_casing"] = [bow]
            embed["bow_casing"] = "the free-flooding bow casing around the tubes"
        # ------------------------------------------------------------ racks of torpedoes along both sides
        rk, war, tor = [], [], []
        for sy in (-1, 1):
            if hull_cut and sy < 0:
                continue
            for lvl, zc in enumerate((0.55, 1.35, 2.15)):
                for col, yc in enumerate((3.0, 3.72)):
                    if lvl == 2 and col == 1:
                        continue
                    yv = sy * yc
                    big = col == 0
                    rr = 0.325 if big else 0.267
                    xa, xb = 0.6, 0.6 + (11.0 if big else 8.0)
                    xb = min(xb, X_FWD - 0.4)
                    body = L.cyl(f"rack_t_{sy}_{lvl}_{col}", (xa + 0.9, yv, zc), (xb, yv, zc), rr, M["torp"], n=28)
                    head = L.cyl(f"rack_w_{sy}_{lvl}_{col}", (xa, yv, zc), (xa + 0.9, yv, zc), rr, M["war"], n=28, r1=rr * 0.98)
                    nose = L.uv_sphere(f"rack_n_{sy}_{lvl}_{col}", (xa, yv, zc), rr * 0.98, M["war"], seg=28, rings=10)
                    nose.data.transform(Matrix.Translation((xa, yv, zc)) @ Matrix.Diagonal((1.3, 1, 1, 1)) @ Matrix.Translation((-xa, -yv, -zc)))
                    tor.append(body)
                    war += [head, nose]
                    for xx in (xa + 1.6, xb - 1.4):
                        rk.append(L.box(f"rack_saddle_{sy}_{lvl}_{col}_{xx:.0f}", (xx, yv, zc - rr - 0.06), (0.16, 0.5, 0.12), M["rack"]))
            for xx in (2.2, 6.0, 10.0):
                rk.append(L.box(f"rack_post_{sy}_{xx}", (xx, sy * 3.35, 1.25), (0.12, 1.25, 2.5), M["rack"]))
                for zc in (0.55, 1.35, 2.15):
                    rk.append(L.box(f"rack_beam_{sy}_{xx}_{zc}", (xx, sy * 3.35, zc - 0.39), (0.14, 1.45, 0.1), M["rack"]))
        parts["racks"] = [L.join(rk, "racks")]
        parts["rack_torpedoes"] = [L.join(tor, "rack_torpedoes")]
        parts["rack_warheads"] = [L.join(war, "rack_warheads")]
        embed["racks"] = "rack frames bolted to the deck and hull"
        embed["rack_torpedoes"] = "torpedoes lie in the rack saddles"
        embed["rack_warheads"] = "warheads are part of the torpedoes"
        sg["rack_torpedoes"] = "racked torpedoes"
        sg["racks"] = "one welded rack"
        # ------------------------------------------------------------ lamps
        lamps = [L.box(f"lamp_{k}", (xx, yy, AX_Z + hull_y(0, R_HULL) * 0 + 4.2), (1.2, 0.2, 0.06), M["lamp"])
                 for k, (xx, yy) in enumerate(((2.5, -1.2), (2.5, 1.2), (6.5, -1.2), (6.5, 1.2), (10.5, -1.2), (10.5, 1.2)))]
        for lp in lamps:
            lp.location.z = 0.0
            lp.data.transform(Matrix.Translation((0, 0, AX_Z + math.sqrt(R_HULL ** 2 - 1.2 ** 2) - 0.12 - (AX_Z + 4.2))))
        parts["lamps"] = [L.join(lamps, "lamps")]
        embed["lamps"] = "fitted to the deckhead"
        room_lights = []
        for k, xx in enumerate((2.5, 6.5, 10.5)):
            lt = bpy.data.lights.new(f"room_light_{k}", "AREA")
            lt.size, lt.color = 0.5, (1.0, 0.95, 0.86)
            lo = bpy.data.objects.new(f"room_light_{k}", lt)
            L.link(lo)
            lo.location = (xx, 0.0, AX_Z + R_HULL - 0.35)
            lt.use_shadow = k == 1
            room_lights.append(lt)
        # ------------------------------------------------------------ flood water and the jet through tube 4
        fw = L.mesh("room_flood", [(0, 0, 0)] * 3, [(0, 1, 2)], M["sea"])
        parts["flood_water"] = [fw]
        free["flood_water"] = "sea water on the floor"
        embed["flood_water"] = "sea water around everything on the floor"
        jet_m = L.puff_mat("inflow_foam", "#e8f2f0", 0.6, "#000000", 0.0, soft=1.3)
        NJ = 70
        jet = L.sprite_mesh("inflow_jet", NJ, jet_m)
        parts["inflow"] = [jet]
        free["inflow"] = "water pouring in"
        embed["inflow"] = "water pouring in"
        rngj = np.random.default_rng(3)
        jseed = rngj.random((NJ, 4))

        def _room(s, t, tl):
            lt_ = T["lights"](s)
            for e in [n for n in M["lamp"].node_tree.nodes if n.type == "EMISSION"]:
                e.inputs["Strength"].default_value = 8.0 * lt_
            for lt in room_lights:
                lt.energy = 900.0 * lt_
            wall_tear[1](T["wall"](s))
            lv = 2.0 * T["flood"](s)
            if lv < 0.02:
                fw.hide_render = True
            else:
                fw.hide_render = False
                yw = hull_y(lv, R_HULL - 0.06)
                y0 = 0.0 if hull_cut else -yw
                verts = [(X_AFT + 0.12, y0, -0.02), (X_FWD - 0.14, y0, -0.02), (X_FWD - 0.14, yw, -0.02), (X_AFT + 0.12, yw, -0.02),
                         (X_AFT + 0.12, y0, lv), (X_FWD - 0.14, y0, lv), (X_FWD - 0.14, yw, lv), (X_AFT + 0.12, yw, lv)]
                faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
                fw.data.clear_geometry()
                fw.data.from_pydata(verts, [], faces)
                fw.data.update()
        anims.append(_room)

        def _jet(s, t):
            f = T["inflow"](s)
            if f < 0.01:
                L.set_sprites(jet, np.zeros((NJ, 3)), np.zeros(NJ), np.zeros(NJ))
                return
            pos, size, fade = [], [], []
            for i in range(NJ):
                a, b, c, d = jseed[i]
                age = (t * 1.6 + a) % 1.0
                v0 = 9.0 * f                      # ~ sqrt(2 g h) for 100 m of water would be 44 m/s: a hard white jet
                x = X_BREECH - 0.4 - v0 * 0.35 * age
                zz = T4Z - 4.9 * (0.35 * age) ** 2 * 4.0
                if zz < 2.0 * T["flood"](s) + 0.05:
                    zz = 2.0 * T["flood"](s) + 0.05
                pos.append((x, T4Y + (b - 0.5) * 0.4 * (1 + 2 * age), zz + (c - 0.5) * 0.3))
                size.append(0.5 + 1.4 * age * (0.6 + 0.4 * d))
                fade.append(0.85 * f * (1 - age * 0.5))
            L.set_sprites(jet, np.array(pos), np.array(size), np.array(fade), spin=jseed[:, 3] * 6.28 + t)
        posts.append(_jet)
        # ------------------------------------------------------------ heat soaking into the racked torpedoes
        tvals = [n for m in (M["torp"], M["war"]) for n in m.node_tree.nodes if n.type == "VALUE" and n.name in ("temp", "flick")]

        def _heat(s, t, tl):
            h = T["heat"](s)
            for n in tvals:
                n.outputs[0].default_value = (20.0 + 560.0 * h) if n.name == "temp" else 0.06 * h
        anims.append(_heat)
        # ------------------------------------------------------------ doors: shut, or blown off by the blast
        din, dout = doors_in[0], doors_out[0]
        pin, pout = Vector((X_BREECH - 0.2, T4Y, T4Z)), Vector((X_MUZZLE + 0.05, T4Y, T4Z))

        def _doors(s, t, tl):
            if blasted:
                tau = tl - blast_at
            elif doors == "open":
                tau = 99.0
            else:
                tau = -1.0
            for ob, piv, dirn, dist, spin in ((din, pin, Vector((-1.0, 0.25, -0.1)), 6.2, 9.0), (dout, pout, Vector((1.0, -0.3, 0.0)), 9.0, 6.0)):
                if tau <= 0:
                    ob.matrix_world = Matrix.Identity(4)
                    ob.hide_render = False
                    continue
                # thrown off at ~60 m/s, stopped within metres (by the room's far wall / the water)
                k = 1.0 - math.exp(-tau / 0.06)
                d = dirn.normalized() * dist * k
                if ob is din:
                    d.z -= min(3.0, 4.9 * max(0.0, tau - 0.1) ** 2)
                    d.z = max(d.z, -(T4Z - 0.15))
                rot = Matrix.Rotation(spin * k, 4, "Z") @ Matrix.Rotation(spin * 0.6 * k, 4, "Y")
                ob.matrix_world = Matrix.Translation(piv + d) @ rot @ Matrix.Translation(-piv)
                ob.hide_render = ob is dout and view == "room"
        anims.append(_doors)
        free["inner_doors"] = "blown off the breech by the blast (in flight)" if blasted else "shut on the breech ring"
        free["outer_doors"] = "blown off the muzzle into the sea" if blasted else "shut on the muzzle"
        embed["torp_props"] = "propellers on their shafts in the tube"
        sg["breeches"] = "one tube bank"
        sg["inner_doors"] = "door and hub"
    # ---------------------------------------------------------------- the leak, the fizz, the gas, the bursts, the blast
    steam_m = L.puff_mat("htp_steam", "#f3f5f6", 0.6, "#ffd2a0", 0.0, soft=1.5)
    NS = 140
    steam = L.sprite_mesh("htp_steam", NS, steam_m)
    parts["steam"] = [steam]
    free["steam"] = "steam and oxygen"
    embed["steam"] = "steam and oxygen"
    drops_m = L.water("htp_drops", "#eef6f8", "#a9c1c9", 0.35)
    drops, dbase = L.particle_mesh("htp_drops", 60, drops_m, size=1.0, kind="ico")
    parts["drops"] = [drops]
    free["drops"] = "drops of peroxide running from the seam"
    embed["drops"] = "drops of peroxide on the tube wall"
    fire_m = L.flame_mat("t_fire", 1.0)
    smoke_m = L.puff_mat("t_smoke", "#2a2624", 0.7, "#ff6a24", 0.15)
    NFI, NSM = 70, 30
    fire_o = L.sprite_mesh("room_fire", NFI, fire_m)
    smoke_o = L.sprite_mesh("room_smoke", NSM, smoke_m)
    parts["fire"] = [fire_o, smoke_o]
    free["fire"] = "flames and smoke"
    embed["fire"] = "flames and smoke"
    flash = bpy.data.lights.new("blast_flash", "POINT")
    flash.color = (1.0, 0.8, 0.55)
    flash.shadow_soft_size = 0.5
    flo = bpy.data.objects.new("blast_flash", flash)
    L.link(flo)
    firel = bpy.data.lights.new("room_fire_light", "POINT")
    firel.color = (1.0, 0.55, 0.22)
    firel.shadow_soft_size = 2.0
    firel.use_shadow = False
    flash.use_shadow = False
    fll = bpy.data.objects.new("room_fire_light", firel)
    L.link(fll)
    fll.location = (5.0, 0.5, 1.2)
    rng = np.random.default_rng(9)
    ss = rng.random((NS, 5))
    fs = rng.random((NFI, 5))
    ms = rng.random((NSM, 5))
    dr = rng.random((60, 3))
    seam_p = np.array([tx0 + 5.15, ty, tz])
    kero_tank = tobj.get("kero_tank")
    kero_tear = K.tearable(kero_tank, Vector((tx0 + 4.3, ty, tz)), 0.7, petal=0.25, seed=6, crumple=0.05) if kero_tank else None
    hide_after = [o for k_ in tparts for o in parts[k_]]

    def _events(s, t, tl):
        tau = (tl - blast_at) if blasted else -1.0
        if kero_tear:
            kero_tear[1](T["kero"](s))
        for o in hide_after:
            o.hide_render = tau > 0.03
        flo.location = (tx0 + 5.0, ty, tz)
        flash.energy = 0.0 if tau < 0 else 2.5e5 * math.exp(-tau / 0.05)
        f = T["fire"](s)
        firel.energy = 450.0 * f * (0.8 + 0.2 * math.sin(19 * t) * math.sin(5.3 * t)) + (0.0 if tau < 0 else 2e4 * math.exp(-tau / 0.25))
        # droplets: run down the tube wall from the seam
        lk = T["leak"](s)
        P = []
        for i in range(60):
            a, b, c = dr[i]
            age = (t * 0.5 + a) % 1.0
            on = b < lk
            ang = -math.pi / 2 + (c - 0.5) * 1.6
            zz = tz - (TORP_R + 0.004) * min(1.0, 0.3 + age)
            P.append((seam_p[0] + (b - 0.5) * 0.2 + age * 0.05 * (c - 0.5), ty + (TORP_R + 0.004) * math.cos(ang) * (1 - age), zz if on else tz))
        sz = np.where(dr[:, 1] < lk, 0.006 + 0.008 * dr[:, 2], 0.0)
        if tau > 0:
            sz = sz * 0
        L.set_particles(drops, dbase, np.array(P), sz)
    anims.append(_events)

    def _puffs(s, t):
        tau = (t - L.T0 - blast_at) if blasted else -1.0
        fz, gs = T["fizz"](s), T["gas"](s)
        pos, size, fade = [], [], []
        for i in range(NS):
            a, b, c, d, e = ss[i]
            if i < NS // 2:                                    # fizz: small fast puffs off the seam and the tube wall
                age = (t * 1.4 + a) % 1.0
                p = seam_p + np.array([(b - 0.5) * 0.5, (c - 0.5) * 0.5, TORP_R * 0.6]) + np.array([0, 0, 0.15]) * age
                pos.append(p)
                size.append(0.08 + 0.25 * age * (0.5 + d))
                fade.append(fz * (1 - age) * 0.9 * (tau < 0))
            else:                                              # the gas filling the tube from the seam outward
                spread = 0.6 + 5.5 * gs
                x = seam_p[0] + (b - 0.5) * 2 * spread
                x = min(X_MUZZLE - 0.2, max(X_BREECH + 0.2, x)) if view != "torpedo" else x
                rr_ = (T4R if view != "torpedo" else TORP_R + 0.3) * 0.75 * math.sqrt(c)
                ang = d * 6.28
                pos.append((x, ty + rr_ * math.cos(ang), tz + rr_ * math.sin(ang)))
                size.append(0.3 + 0.25 * e)
                fade.append(gs * 0.7 * (tau < 0) * (1 if abs(x - seam_p[0]) < spread else 0))
        L.set_sprites(steam, np.array(pos), np.array(size), np.array(fade), spin=ss[:, 4] * 6.28 + 0.4 * t)
        # fire: the fireball out of the breech, then fire across the floor and up the racks
        f = T["fire"](s)
        pos, size, fade = [], [], []
        for i in range(NFI):
            a, b, c, d, e = fs[i]
            if tau > 0 and tau < 1.2 and i < NFI // 2:            # fireball: expanding out of the breech into the room
                k = 1.0 - math.exp(-tau / 0.12)
                dirv = np.array([-1.0 - b, (c - 0.5) * 2.2, (d - 0.5) * 1.4])
                p = np.array([X_BREECH - 0.2, T4Y, T4Z]) + dirv * 4.5 * k * (0.4 + 0.6 * e)
                pos.append(p)
                size.append(1.0 + 2.5 * k)
                fade.append(min(1.0, (1.2 - tau) * 2.0))
                continue
            age = (t * (0.8 + 0.5 * e) + a) % 1.0
            px, py = FIRE_PATCHES[i % len(FIRE_PATCHES)]
            if view == "tube" and py < 0:
                py = -py
            x = px + (b - 0.5) * 1.6
            yv = py + (c - 0.5) * 1.2
            base = 0.05
            pos.append((x, yv, base + 1.3 * age * (0.6 + 0.4 * d)))
            size.append((0.8 + 0.9 * e) * (1.0 - 0.4 * age) * (0.4 + 0.6 * f))
            fade.append(f * math.sin(math.pi * age) * 0.8)
        L.set_sprites(fire_o, np.array(pos), np.array(size), np.array(fade), spin=fs[:, 4] * 6.28 + 0.6 * t)
        sm = max(T["smoke"](s), 0.8 * f)
        pos, size, fade = [], [], []
        for i in range(NSM):
            a, b, c, d, e = ms[i]
            age = (t / 4.0 + a) % 1.0
            pos.append((0.6 + 11.8 * b, (c - 0.5) * 6.0 if view != "tube" else c * 3.0, AX_Z + 1.0 + 2.6 * (0.3 + 0.7 * age) * (0.6 + 0.4 * d)))
            size.append(2.0 + 2.0 * e)
            fade.append(sm * 0.85 * math.sin(math.pi * min(1.0, 0.2 + age)))
        L.set_sprites(smoke_o, np.array(pos), np.array(size), np.array(fade), spin=ms[:, 4] * 6.28)
    posts.append(_puffs)

    # ---------------------------------------------------------------- glow (what the voice names) and flow particles
    glow_nodes = {}
    for key in ("htp", "kero", "engine", "comb", "seam"):
        p = next((n for n in gm[key].node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        glow_nodes[key] = p
    flow_m = L.emit("flow_dots", "#9fe8ff", 6.0)
    NFL = 90
    fd, fbase = L.particle_mesh("flow_dots", NFL, flow_m, size=1.0, kind="ico")
    parts["flow"] = [fd]
    free["flow"] = "diagram particles: the flow of peroxide and hot gas"
    embed["flow"] = "diagram particles inside the torpedo"
    path = np.array([[tx0 + 4.9, ty + 0.12, tz - 0.18], [tx0 + 3.75, ty + 0.12, tz - 0.18], [tx0 + 3.4, ty + 0.1, tz], [tx0 + 2.9, ty + 0.1, tz],
                     [tx0 + 1.4, ty + 0.1, tz], [tx0 + 0.4, ty + 0.05, tz]])
    seglen = np.linalg.norm(np.diff(path, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seglen)])
    fu = np.random.default_rng(2).random(NFL)
    tsp = []
    for k_, pr in enumerate(parts.get("torp_props", [])):
        tsp.append((pr, 1 if k_ == 0 else -1))

    def _glow(s, t, tl):
        for key, p in glow_nodes.items():
            if p is None:
                continue
            g = G[key](s) if key in G else 0.0
            if key == "seam" and T["leak"](s) > 0:
                g = max(g, 0.5 + 0.5 * math.sin(6 * t))
            L._set(p, "Emission Strength", 10.0 * g)
        fl = T["flow"](s)
        u = (fu + t * 0.45) % 1.0
        dist = u * cum[-1]
        P = np.array([np.interp(dist, cum, path[:, j]) for j in range(3)]).T
        P += np.random.default_rng(1).normal(0, 0.02, P.shape)
        L.set_particles(fd, fbase, P, np.full(NFL, 0.018 * (1 if fl > 0.02 else 0)))
        for pr, sgn in tsp:
            # turns = integral of the rate track over the shot (exact for a linear ramp)
            pr.rotation_euler = (sgn * 2 * math.pi * 0.5 * (TPr(0.0) + TPr(s)) * tl, 0.0, 0.0)
    anims.append(_glow)

    mats_t = list(bpy.data.materials)

    def _anim(s, t):
        tl = t - L.T0
        for f in anims:
            f(s, t, tl)
        L.set_time_nodes(mats_t, t)

    def _env():
        L.hide_studio()
        if view == "torpedo":
            L.world_grad("#1a2427", "#050708", strength=0.35)
            L.light("key", "AREA", (-3.0, -6.0, 5.0), (0.0, 0.0, 0.0), 1800.0, "#fff2e0", size=6.0)
            L.light("rim", "AREA", (6.0, 5.0, 3.0), (0.0, 0.0, 0.0), 900.0, "#bfe0ff", size=4.0)
        elif view == "tube":
            L.world_grad("#0e2427", "#020506", strength=0.3)
            L.light("key", "AREA", (14.0, -9.0, 7.0), (13.0, -2.0, 3.0), 3500.0, "#eef6ff", size=6.0)
            L.light("fill", "AREA", (6.0, -8.0, 1.0), (10.0, 0.0, 2.5), 900.0, "#ffe7cc", size=5.0)
        else:
            L.world_grad("#0b0f10", "#030404", strength=0.2)
        L.exposure(0.6 if view == "room" else 0.9)
    return L.finish(parts, anchors, {}, [_anim], post_camera=posts, after=[_env], free=free, ground=ground,
                    embed_ok=embed, self_group=sg, clip=(0.02, 300.0), mist=None)


def _keep_side(ob, y_min=0.0):
    """Delete the faces of ob on the y < y_min side (the camera's side), leaving the hull open toward it."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    dead = [f for f in bm.faces if f.calc_center_median().y < y_min]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
