"""The Space Shuttle stack at true scale (metres), built Z-up with the bottom of the boosters' aft skirts at z = 0.

Frame: +Z up (nose), the orbiter on the +Y side of the External Tank with its belly facing the tank, so the orbiter's
right wing points to -X.  The RIGHT booster (the one that failed) is therefore at x = -XS, the left one at x = +XS.

Dimensions (NASA "Space Shuttle Propulsion"; Rogers ch. I):
  External Tank   154 ft (47 m) long, 27.5 ft (8.4 m) across; LO2 tank on top, intertank, LH2 tank below
  Boosters        149.2 ft (45.5 m) tall, 12 ft (3.71 m) across; four casting segments -> three field joints each
  Orbiter         37.2 m long, 23.8 m wingspan
The aft field joint sits just above the booster's External Tank attach ring, close to the lower strut P12.
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

R_ET, Z_ET0, Z_ET1 = 4.2, 8.0, 55.6          # tank radius, aft dome bottom, nose tip
Z_LH2_TOP, Z_IT_TOP = 38.0, 44.9             # LH2 tank / intertank / LO2 tank boundaries
R_SRB, XS = 1.855, 6.55                      # booster radius, booster centre line |x|
Z_SRB_TOP = 45.5
Z_RING = 11.0                                # booster ET-attach ring (aft struts)
FIELD_JOINTS = (12.05, 21.5, 30.9)           # aft, centre, forward field joints (z)
Z_FWD_ATTACH = 39.0                          # forward attach (booster forward skirt -> intertank)
OY = R_ET + 0.62 + 2.55                      # orbiter fuselage centre line y
Z_ORB0, Z_ORB1 = 9.6, 46.0                   # orbiter aft end (base heat shield) and nose tip


def mats():
    M = {}
    M["foam"] = et_foam()
    M["foam_dark"] = et_foam("et_foam_it", "#a95a26", rib=True)
    M["srb"] = L.paint("srb_white", "#e9e7e1", rough=0.5, dirt=0.06, scale=0.6)
    M["srb_band"] = L.paint("srb_band", "#d8d5cd", rough=0.6, dirt=0.1, scale=0.8)
    M["srb_dark"] = L.metal("srb_nozzle", "#3c3b39", rough=0.55, var=0.1)
    M["strut"] = L.metal("strut_steel", "#8d8f92", rough=0.4)
    M["tile_w"], M["tile_b"] = tiles("tile_white", "#e8e7e2", "#c9c8c2"), tiles("tile_black", "#1b1b1d", "#2a2a2c", rough=0.75)
    M["rcc"] = L.principled("rcc", "#3a3b3d", 0.0, 0.6)[0]
    M["window"] = L.principled("orb_window", "#0b0f14", 0.2, 0.05)[0]
    M["ssme"] = L.metal("ssme_bell", "#6d6a66", rough=0.35, var=0.12)
    M["oms"] = M["tile_w"]
    return M


def et_foam(name="et_foam", hexcol="#c06b2c", rib=False):
    """Spray-on foam insulation: orange-brown, matte, uneven (lumpy bump and colour mottling); the intertank is ribbed."""
    m, p = L.principled(name, hexcol, 0.0, 0.82)
    nt = m.node_tree
    vec = L._coords(nt, (1.0, 1.0, 1.0))
    nz = L._noise(nt, vec, 0.9, 6.0, 0.62)
    col = L._mixc(nt, L._maprange(nt, nz.outputs["Fac"], 0.3, 0.7), "#9a5222", hexcol, x=-100, y=250)
    nt.links.new(col, p.inputs["Base Color"])
    nz2 = L._noise(nt, vec, 7.0, 8.0, 0.65, x=-500, y=-300)
    bump = L._bump(nt, nz2.outputs["Fac"], 0.35, 0.02)
    if rib:
        sep = L._sep(nt, vec, -700, -500)
        at = L._math(nt, "ARCTAN2", sep.outputs["Y"], sep.outputs["X"], -550, -500)
        w = L._math(nt, "SINE", L._math(nt, "MULTIPLY", at, 108.0, -420, -500), None, -300, -500)
        bump2 = L._node(nt, "ShaderNodeBump", -150, -500)
        bump2.inputs["Strength"].default_value = 0.6
        bump2.inputs["Distance"].default_value = 0.03
        nt.links.new(w, bump2.inputs["Height"])
        nt.links.new(bump.outputs["Normal"] if hasattr(bump, "outputs") else bump, bump2.inputs["Normal"])
        bump = bump2
    nt.links.new(bump.outputs["Normal"] if hasattr(bump, "outputs") else bump, p.inputs["Normal"])
    return m


def tiles(name, hexcol, gap_col, rough=0.62, size=0.2):
    """Thermal protection tiles: a grid of ~20 cm tiles with darker gaps and slight tile-to-tile shade."""
    m, p = L.principled(name, hexcol, 0.0, rough)
    nt = m.node_tree
    vec = L._coords(nt, (1.0 / size, 1.0 / size, 1.0 / size))
    br = L._node(nt, "ShaderNodeTexBrick", -500, 100)
    br.offset = 0.0
    br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.03
    br.inputs["Brick Width"].default_value = 1.0
    br.inputs["Row Height"].default_value = 1.0
    br.inputs["Color1"].default_value = L.hexlin(hexcol)
    br.inputs["Color2"].default_value = L.hexlin(gap_col if "black" in name else "#f1f0ec")
    br.inputs["Mortar"].default_value = L.hexlin(gap_col)
    nt.links.new(vec, br.inputs["Vector"])
    nt.links.new(br.outputs["Color"], p.inputs["Base Color"])
    return m


# ------------------------------------------------------------------ parts
def build_et(M):
    """External Tank: lathe profile along z (aft dome, LH2 barrel, intertank, LO2 barrel, ogive, nose spike)."""
    prof = []
    for i in range(9):                                     # aft dome (shallow ellipsoid)
        a = math.pi / 2 * i / 8
        prof.append((R_ET * math.sin(a) + 1e-3, Z_ET0 + 1.6 * (1 - math.cos(a))))
    prof += [(R_ET, Z_LH2_TOP)]
    lh2 = L.lathe("et_lh2", prof, M["foam"], n=72, smooth=True)
    it = L.lathe("et_intertank", [(R_ET - 0.005, Z_LH2_TOP - 0.02), (R_ET + 0.01, Z_LH2_TOP), (R_ET + 0.01, Z_IT_TOP),
                                  (R_ET - 0.005, Z_IT_TOP + 0.02)], M["foam_dark"], n=72, smooth=True)
    Lo = Z_ET1 - 0.5 - 46.2                                # tangent ogive from the end of the LO2 barrel to the nose
    rho = (R_ET ** 2 + Lo ** 2) / (2 * R_ET)
    ogive = [(R_ET, Z_IT_TOP), (R_ET, 46.2)]
    for i in range(1, 15):
        x = Lo * i / 14                                    # distance up from the barrel
        r = math.sqrt(max(0.0, rho ** 2 - x ** 2)) + R_ET - rho
        ogive.append((max(0.14, r), 46.2 + x))
    ogive.append((0.001, Z_ET1 - 0.42))
    lo2 = L.lathe("et_lo2", ogive, M["foam"], n=72, smooth=True)
    spike = L.cyl("et_spike", (0, 0, Z_ET1 - 0.5), (0, 0, Z_ET1), 0.06, M["strut"], n=12, r1=0.01)
    # LO2 feedline down the right side of the tank, and the cable tray
    fl = L.cyl("et_feedline", (-R_ET * 0.42, R_ET * 0.93, 9.2), (-R_ET * 0.42, R_ET * 0.93, 47.0), 0.22, M["foam"], n=16)
    tray = L.box("et_cabletray", (R_ET * 0.38, R_ET * 0.94, 28.0), (0.28, 0.28, 36.0), M["foam"])
    return {"et_lh2": [lh2], "et_intertank": [it], "et_lo2": [lo2, spike], "et_lines": [fl, tray]}


def srb_profile():
    p = [(2.10, 0.05), (2.62, 0.12), (2.55, 0.6), (R_SRB + 0.04, 3.2), (R_SRB, 3.3), (R_SRB, 38.4),
         (R_SRB + 0.02, 38.5), (R_SRB + 0.02, 39.6), (R_SRB, 39.7)]
    for i in range(1, 9):                                  # frustum + ogive nose cap
        u = i / 8
        p.append((R_SRB - (R_SRB - 0.98) * u, 39.7 + 3.8 * u))
    for i in range(1, 7):
        a = math.pi / 2 * i / 6
        p.append((0.98 * math.cos(a) + 1e-3, 43.5 + 2.0 * math.sin(a)))
    return p


def build_srb(M, side, x, name):
    """One booster at (x, 0).  Returns its parts: case (+ skirt and nose), field-joint bands, attach ring, nozzle."""
    body = L.lathe(f"{name}_case", srb_profile(), M["srb"], n=64, smooth=True, center=(x, 0, 0))
    bands = []
    for k, z in enumerate(FIELD_JOINTS):                   # field joints: case bands (pin retainer + weather seal)
        bands.append(L.lathe(f"{name}_joint{k}", [(R_SRB - 0.01, z - 0.22), (R_SRB + 0.022, z - 0.2), (R_SRB + 0.022, z + 0.2),
                                                   (R_SRB - 0.01, z + 0.22)], M["srb_band"], n=64, smooth=True, center=(x, 0, 0)))
    for k, z in enumerate((7.2, 16.6, 26.2, 35.4)):         # factory joints: thin painted seams
        bands.append(L.lathe(f"{name}_fj{k}", [(R_SRB - 0.01, z - 0.04), (R_SRB + 0.008, z - 0.03), (R_SRB + 0.008, z + 0.03),
                                                (R_SRB - 0.01, z + 0.04)], M["srb_band"], n=64, smooth=True, center=(x, 0, 0)))
    ring = L.lathe(f"{name}_ring", [(R_SRB - 0.01, Z_RING - 0.3), (R_SRB + 0.09, Z_RING - 0.28), (R_SRB + 0.09, Z_RING + 0.28),
                                    (R_SRB - 0.01, Z_RING + 0.3)], M["srb_band"], n=64, smooth=True, center=(x, 0, 0))
    bands.append(ring)
    noz = L.lathe(f"{name}_nozzle", [(1.86, 0.25), (1.45, 1.1), (0.92, 2.0), (0.62, 2.9), (0.95, 3.2), (R_SRB - 0.004, 3.3)], M["srb_dark"], n=48,
                  smooth=True, center=(x, 0, 0))
    # tunnel (systems tunnel) on the outboard side
    s = 1 if x > 0 else -1
    tun = L.box(f"{name}_tunnel", (x + s * (R_SRB + 0.05), 0.0, 22.0), (0.16, 0.36, 33.0), M["srb_band"])
    return {f"{name}_case": [body], f"{name}_bands": bands, f"{name}_nozzle": [noz], f"{name}_tunnel": [tun]}


def strut(name, p0, p1, r, M):
    return L.cyl(name, p0, p1, r, M["strut"], n=12)


def build_struts(M, x, name):
    """Three aft struts (P10, P11, P12) from the booster attach ring to the tank's aft ring frame, and the forward attach."""
    s = 1 if x > 0 else -1
    xb = x - s * (R_SRB + 0.06)                            # ring surface on the tank side
    xe = s * (R_ET - 0.02)
    out = {}
    out[f"{name}_p12"] = [strut(f"{name}_p12", (xb, 0.0, Z_RING + 0.15), (xe, 0.0, Z_RING - 1.2), 0.13, M)]          # upper diagonal
    out[f"{name}_p11"] = [strut(f"{name}_p11", (xb, 0.55, Z_RING - 0.1), (xe * 0.97, 1.1, Z_RING - 1.2), 0.11, M)]
    out[f"{name}_p10"] = [strut(f"{name}_p10", (xb, -0.55, Z_RING - 0.1), (xe * 0.97, -1.1, Z_RING - 1.2), 0.11, M)]
    fwd = L.box(f"{name}_fwd", ((xb + xe) / 2, 0.0, Z_FWD_ATTACH), (abs(xe - xb) + 0.12, 0.5, 0.5), M["strut"])
    out[f"{name}_fwd"] = [fwd]
    return out


def build_orbiter(M):
    """Orbiter, nose up, belly toward the tank (-Y).  Fuselage as a lofted rounded box, double-delta wings, tail fin on
    +Y, OMS pods, three main engines, body flap.  Black tiles on the belly and leading edges, white elsewhere."""
    bm = bmesh.new()
    W, D = 2.6, 2.55                                       # half width (x), half depth (y)
    zs = [Z_ORB0, 10.2, 30.0, 36.0, 39.0, 41.5, 43.2, 44.6, 45.5, Z_ORB1]
    sc = [1.0, 1.0, 1.0, 1.0, 0.96, 0.88, 0.74, 0.55, 0.36, 0.06]
    rings = []
    n = 28
    for z, k in zip(zs, sc):
        ring = []
        for i in range(n):
            a = 2 * math.pi * i / n
            cx, cy = math.cos(a), math.sin(a)
            # superellipse cross-section (boxy), the belly side (-y) flatter
            ex = 4.0
            r = (abs(cx) ** ex + abs(cy) ** ex) ** (-1 / ex)
            px = W * k * cx * r
            py = D * k * cy * r * (0.95 if cy < 0 else 1.0)
            nose_drop = (1 - k) * -1.2                      # the nose sits low toward the belly
            ring.append(bm.verts.new((px, OY + py + nose_drop * 0.0 - (1 - k) * 0.8, z)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((r0[i], r0[(i + 1) % n], r1[(i + 1) % n], r1[i]))
    bm.faces.new(list(reversed(rings[0])))
    tip = bm.verts.new((0.0, OY - 0.8 * 0.94, Z_ORB1 + 0.05))
    for i in range(n):
        bm.faces.new((rings[-1][i], rings[-1][(i + 1) % n], tip))
    fus = L.from_bm("orbiter_fuselage", bm, [M["tile_w"], M["tile_b"]], smooth=True)
    _belly_black(fus, OY - D * 0.55, nose_z=44.2)

    # wings: a thin slab in the x-z plane near the belly side
    yw = OY - D * 0.72
    outline = [(2.4, 10.0), (11.9, 10.6), (12.0, 11.4), (5.8, 21.5), (3.3, 27.0), (2.4, 31.5)]
    wings = []
    for sgn in (1, -1):
        pts = [(sgn * x_, z_) for x_, z_ in outline]
        top = [(x_, yw + 0.42 * (1 - abs(x_) / 13.5), z_) for x_, z_ in pts]
        bot = [(x_, yw - 0.32 * (1 - abs(x_) / 13.5), z_) for x_, z_ in pts]
        verts = top + bot
        nn = len(pts)
        faces = [tuple(range(nn)), tuple(range(2 * nn - 1, nn - 1, -1))]
        for i in range(nn - 1):
            faces.append((i, i + 1, nn + i + 1, nn + i))
        faces.append((nn - 1, 0, nn, 2 * nn - 1))
        w = L.mesh(f"orbiter_wing_{'l' if sgn > 0 else 'r'}", verts, faces, [M["tile_w"], M["tile_b"]])
        _belly_black(w, yw - 0.02)
        wings.append(w)
    # tail fin on the top (+Y) side, swept, at the aft end
    yt0 = OY + D * 0.9
    fin_o = [(Z_ORB0 + 1.0, 0.0), (Z_ORB0 + 9.5, 0.0), (Z_ORB0 + 4.6, 7.6), (Z_ORB0 + 2.0, 7.8), (Z_ORB0 + 0.4, 1.2)]
    fv = [(0.17, yt0 + h, z) for z, h in fin_o] + [(-0.17, yt0 + h, z) for z, h in fin_o]
    nn = len(fin_o)
    ff = [tuple(range(nn)), tuple(range(2 * nn - 1, nn - 1, -1))] + [(i, (i + 1) % nn, nn + (i + 1) % nn, nn + i) for i in range(nn)]
    fin = L.mesh("orbiter_fin", fv, ff, M["tile_w"])
    # OMS pods
    pods = [L.lathe(f"orbiter_oms{k}", [(0.001, Z_ORB0 + 0.2), (0.95, Z_ORB0 + 0.5), (1.05, Z_ORB0 + 3.5), (0.7, Z_ORB0 + 6.5),
                                         (0.001, Z_ORB0 + 7.8)], M["tile_w"], n=24, center=(sg * 1.75, OY + D * 0.75, 0))
            for k, sg in enumerate((1, -1))]
    # main engines (three bells pointing down) and body flap
    eng = []
    for k, (ex_, ey_) in enumerate(((0.0, OY + 1.25), (1.35, OY - 0.95), (-1.35, OY - 0.95))):
        eng.append(L.lathe(f"ssme{k}", [(1.15, Z_ORB0 - 2.9), (0.95, Z_ORB0 - 2.0), (0.62, Z_ORB0 - 0.9), (0.35, Z_ORB0 - 0.1),
                                        (0.45, Z_ORB0 + 0.04)], M["ssme"], n=32, smooth=True, center=(ex_, ey_, 0)))
    flap = L.box("orbiter_bodyflap", (0.0, OY - D * 0.6, Z_ORB0 - 0.55), (4.6, 0.32, 1.25), M["tile_b"])
    # cockpit windows on the top side behind the nose
    wins = []
    for k, xx in enumerate((-1.0, -0.35, 0.35, 1.0)):
        wins.append(L.box(f"orbiter_win{k}", (xx, OY + D * 0.62, 42.6 - abs(xx) * 0.25), (0.55, 0.09, 0.62), M["window"]))
    # tank attach: forward bipod and two aft attach struts (belly to tank)
    att = [L.cyl("orb_att_f", (0.0, R_ET - 0.08, 40.3), (0.0, OY - D * 0.9, 40.3), 0.16, M["strut"], n=12),
           L.cyl("orb_att_l", (1.25, R_ET - 0.12, 11.4), (1.25, OY - D * 0.92, 11.4), 0.22, M["strut"], n=12),
           L.cyl("orb_att_r", (-1.25, R_ET - 0.12, 11.4), (-1.25, OY - D * 0.92, 11.4), 0.22, M["strut"], n=12)]
    fus = L.join([fus] + wins, "orbiter_fuselage")      # the windows are part of the forward fuselage skin
    return {"orbiter": [fus] + wings + [fin] + pods + [flap], "ssme": eng, "orb_attach": att}


def _belly_black(ob, y_cut, nose_z=None):
    """Faces facing the tank (-Y normal) or below y_cut get the black tile material (index 1)."""
    me = ob.data
    for f in me.polygons:
        c = f.center
        black = f.normal.y < -0.35 or (nose_z is not None and c.z > nose_z and f.normal.y < 0.3)
        f.material_index = 1 if black else 0


def build(M=None):
    """-> (parts dict, anchors dict).  Parts named so shots and labels can address them."""
    M = M or mats()
    parts = {}
    parts.update(build_et(M))
    parts.update(build_srb(M, "right", -XS, "srb_r"))
    parts.update(build_srb(M, "left", XS, "srb_l"))
    parts.update(build_struts(M, -XS, "srb_r"))
    parts.update(build_struts(M, XS, "srb_l"))
    parts.update(build_orbiter(M))
    # the leak point: on the right booster's aft field joint, on the side facing the tank (Rogers: about the 305-degree
    # position), on the open side of the gap away from the orbiter, where the flame was filmed
    lx = -XS + (R_SRB + 0.03) * math.cos(math.radians(-25))
    ly = (R_SRB + 0.03) * math.sin(math.radians(-25))
    anchors = {"leak": (lx, ly, FIELD_JOINTS[0]), "srb_r_joint": (-XS, 0, FIELD_JOINTS[0]), "et": (0, 0, 30.0),
               "orbiter": (0, OY, 32.0), "srb_r": (-XS, 0, 25.0), "srb_l": (XS, 0, 25.0), "et_lo2": (0, 0, 50.0),
               "et_lh2": (0, 0, 24.0), "intertank": (0, 0, 41.5), "p12": (-XS + R_SRB + 1.0, 0, Z_RING - 0.5),
               "cockpit": (0.0, OY + 2.0, 42.6), "field_joints": [(-XS, 0, z) for z in FIELD_JOINTS]}
    return parts, anchors


def all_objs(parts):
    return [o for v in parts.values() for o in v]


def stack_group(parts):
    """Every stack object parented to one empty (so a set can lift, tilt or fly the whole vehicle)."""
    return L.parent_to(all_objs(parts), "stack_root")
