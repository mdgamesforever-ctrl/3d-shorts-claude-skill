"""Hero: a close-coupled siphon toilet, built for a half-section cutaway.

Modelled in real metres (floor at z = 0, bowl front toward +X, tank at -X), then scaled by K and centred, so the
long-axis / +X-front conventions of the engine still hold.  The cutaway is a full half-section: `hero["cut"]` asks
shots.py to remove the y > 0 half of every shell part (cut plane = the toilet's centre line), so a camera on the +Y side
sees the S-trap, the flush valve and the tank parts in profile, like a plumbing diagram.

Per-shot state comes in as build() arguments (shots.json "hero_args"):
  flap_open   bool   rubber flapper lifted (and the handle lever raised)
  tank_level  0..1   tank water height (the float ball rides on it)
  bowl        "seal" | "high" | "low" | "none"     water in the bowl
  trap        "seal" | "full" | "low" | "none"     water in the S-trap
Water parts are pre-cut to the y <= 0 half (blue section faces), so they read correctly in every cutaway shot and stay
hidden inside the closed shell in uncut shots.
"""
import math
import bmesh
from mathutils import Vector, Matrix
import kit
from kit import mat, lathe, cylinder, sphere, hero_dict
import studio as S

K = 4.0                       # metres -> scene units (toilet ~0.85 m long -> ~3.4 units)
OX, OZ = 0.0, -0.42           # centring offsets (applied before scaling)
YF = 0.014                    # flow lines sit just in front of the cut plane (real metres)
WATER = "#4db8ff"


def P(x, y, z):
    return ((x + OX) * K, y * K, (z + OZ) * K)


# ------------------------------------------------------------------ geometry helpers (real metres)
def vlathe(profile_zr, name, material, cx, sx=1.0, sy=1.0, steps=72, closed=True):
    """Revolve [(z, r), ...] around a vertical axis at x = cx, then squash to an oval (sx along X, sy along Y)."""
    ob = lathe(profile_zr, name, material, steps=steps, closed=closed)
    ob.data.transform(Matrix.Translation((cx, 0, 0)) @ Matrix.Diagonal((sx, sy, 1, 1)) @ Matrix.Rotation(math.radians(-90), 4, "Y"))
    return ob


def rr(cx, cy, hx, hy, rad, seg=4):
    """Rounded rectangle outline (CCW) centred on (cx, cy), half sizes hx, hy."""
    pts = []
    for ox, oy, a0 in ((cx + hx - rad, cy + hy - rad, 0), (cx - hx + rad, cy + hy - rad, 90),
                       (cx - hx + rad, cy - hy + rad, 180), (cx + hx - rad, cy - hy + rad, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((ox + rad * math.cos(a), oy + rad * math.sin(a)))
    return pts


def prism(outline, z0, z1, name, material):
    bm = bmesh.new()
    b = [bm.verts.new((x, y, z0)) for x, y in outline]
    t = [bm.verts.new((x, y, z1)) for x, y in outline]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((b[i], b[j], t[j], t[i]))
    bm.faces.new(b[::-1])
    bm.faces.new(t)
    return kit._finish(bm, name, material, smooth=False)


def cup(outer, inner, z0, z1, wall, name, material):
    """Open-top box with a real wall: its section through the middle is one U-shaped band (clean coral cut)."""
    bm = bmesh.new()
    ob = [bm.verts.new((x, y, z0)) for x, y in outer]
    ot = [bm.verts.new((x, y, z1)) for x, y in outer]
    it = [bm.verts.new((x, y, z1)) for x, y in inner]
    ib = [bm.verts.new((x, y, z0 + wall)) for x, y in inner]
    n = len(outer)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ob[i], ob[j], ot[j], ot[i]))
        bm.faces.new((ot[i], ot[j], it[j], it[i]))
        bm.faces.new((it[i], it[j], ib[j], ib[i]))
    bm.faces.new(ob[::-1])
    bm.faces.new(ib)
    return kit._finish(bm, name, material, smooth=False)


def sweep(path_xz, r_out, r_in, name, material, y=0.0, sides=32, n_per=8):
    """Pipe along a planar (x, z) path at depth y.  r_in > 0 = hollow pipe with a real wall, r_in = 0 = solid rod."""
    pts = S.catmull([Vector((x, y, z)) for x, z in path_xz], n_per)
    bm = bmesh.new()
    ro, ri = [], []
    b = Vector((0, 1, 0))
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        nrm = b.cross(t).normalized()
        o, q = [], []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            d = nrm * math.cos(a) + b * math.sin(a)
            o.append(bm.verts.new(p + d * r_out))
            if r_in > 0:
                q.append(bm.verts.new(p + d * r_in))
        ro.append(o)
        ri.append(q)
    for i in range(len(pts) - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            bm.faces.new((ro[i][k], ro[i][k2], ro[i + 1][k2], ro[i + 1][k]))
            if r_in > 0:
                bm.faces.new((ri[i][k], ri[i + 1][k], ri[i + 1][k2], ri[i][k2]))
    for i in (0, len(pts) - 1):
        if r_in > 0:
            for k in range(sides):
                k2 = (k + 1) % sides
                bm.faces.new((ro[i][k], ri[i][k], ri[i][k2], ro[i][k2]))
        else:
            bm.faces.new(ro[i])
    return kit._finish(bm, name, material)


def half(ob):
    """Keep the y <= 0 half of a solid and close the section with its own material (used for water)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-7,
                           plane_co=(0, 0, 0), plane_no=(0, 1, 0), clear_outer=True)
    edges = [e for e in bm.edges if e.is_boundary]
    if edges:
        bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def water_mat():
    m = mat("toilet_water", WATER, 0.0, 0.08)
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = kit.hexlin("#1f86c9")
    p.inputs["Alpha"].default_value = 0.62
    p.inputs["Emission Color"].default_value = kit.hexlin(WATER)
    p.inputs["Emission Strength"].default_value = 0.22
    m.use_backface_culling = False
    return m


# ------------------------------------------------------------------ the toilet (real metres)
XB = 0.12                      # bowl axis
BSX, BSY = 1.15, 0.88          # bowl oval
BOWL_INNER = [(0.225, 0.045), (0.25, 0.085), (0.285, 0.13), (0.32, 0.165), (0.36, 0.195), (0.395, 0.212)]
SEAL_Z = 0.265                 # water level in the bowl = lowest point inside the top of the S-bend
R_OUT, R_IN = 0.043, 0.034     # trapway
TRAP = [(0.12, 0.235), (0.12, 0.19), (0.108, 0.14), (0.078, 0.105), (0.03, 0.095), (-0.03, 0.12), (-0.085, 0.17),
        (-0.125, 0.23), (-0.152, 0.278), (-0.185, 0.300), (-0.218, 0.285), (-0.236, 0.24), (-0.24, 0.17),
        (-0.24, 0.08), (-0.24, -0.005)]
CREST_I = 9                    # index of the top of the bend in TRAP
TANK = (-0.47, -0.17, 0.44, 0.80)            # x0, x1, z0, z1
TANK_HY, WALL = 0.22, 0.013
TANK_WATER_Z = (TANK[2] + WALL, 0.70)        # empty .. full
FLUSH_X, FILL_X, FILL_Y = -0.265, -0.43, -0.12
OVERFLOW_X = -0.345
INLET = [(FLUSH_X, 0.47), (FLUSH_X, 0.425), (-0.24, 0.402), (-0.19, 0.39), (-0.145, 0.383), (-0.105, 0.38)]


def bowl_r(z):
    """Inner bowl radius (before the oval squash) at height z."""
    pts = BOWL_INNER
    if z <= pts[0][0]:
        return pts[0][1]
    for (z0, r0), (z1, r1) in zip(pts, pts[1:]):
        if z <= z1:
            return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
    return pts[-1][1]


def build(flap_open=False, tank_level=1.0, bowl="seal", trap="seal"):
    ceramic, ceramic_dark = "steel", "steel_mid"
    wm = water_mat()

    # ---- bowl, skirt, seat (shell: cut by the half-section)
    bowl_o = BOWL_INNER + [(0.412, 0.222), (0.418, 0.24), (0.41, 0.258), (0.38, 0.262), (0.34, 0.245), (0.30, 0.215),
                           (0.265, 0.17), (0.24, 0.12), (0.22, 0.08), (0.205, 0.06), (0.205, 0.045)]
    bowl_ob = vlathe(bowl_o, "bowl", ceramic, XB, BSX, BSY)
    skirt = vlathe([(0.0, 0.272), (0.18, 0.262), (0.36, 0.25), (0.36, 0.238), (0.18, 0.25), (0.0, 0.26)],
                   "skirt", ceramic, 0.035, 1.15, 0.84)
    seat = vlathe([(0.414, 0.15), (0.414, 0.25), (0.427, 0.254), (0.437, 0.205), (0.428, 0.15)], "seat", "steel_dark", XB, BSX, BSY)

    # ---- tank (open-top box with walls) + lid + support deck
    x0, x1, z0, z1 = TANK
    cx, hx = (x0 + x1) / 2, (x1 - x0) / 2
    tank = cup(rr(cx, 0, hx, TANK_HY, 0.035), rr(cx, 0, hx - WALL, TANK_HY - WALL, 0.035 - WALL), z0, z1, WALL, "tank", ceramic)
    lid = prism(rr(cx, 0, hx + 0.012, TANK_HY + 0.012, 0.04), z1, z1 + 0.03, "lid", ceramic)
    deck = prism(rr(-0.39, 0, 0.05, 0.13, 0.02), 0.355, z0, "deck", ceramic_dark)

    # ---- pipes inside the china: S-trap and the inlet from the flush valve into the bowl
    trap_ob = sweep(TRAP, R_OUT, R_IN, "trap", ceramic_dark)
    inlet = sweep(INLET, 0.036, 0.028, "inlet", ceramic_dark)

    # ---- tank parts
    flush_valve = lathe([(z0 + 0.003, 0.03), (z0 + 0.003, 0.046), (0.495, 0.046), (0.495, 0.03)], "flush_valve", "steel_mid", steps=48)
    flush_valve.data.transform(Matrix.Translation((FLUSH_X, 0, 0)) @ Matrix.Rotation(math.radians(-90), 4, "Y"))
    overflow = [cylinder((OVERFLOW_X, 0, z0), (OVERFLOW_X, 0, 0.745), 0.017, "overflow", "steel_mid"),
                cylinder((OVERFLOW_X, 0, 0.465), (FLUSH_X - 0.04, 0, 0.465), 0.014, "overflow_link", "steel_mid")]

    # flapper: rubber disc + dome hinged at its back edge
    hinge = Vector((FLUSH_X - 0.052, 0, 0.50))
    ang = -68 if flap_open else 0
    rot = Matrix.Translation(hinge) @ Matrix.Rotation(math.radians(ang), 4, "Y") @ Matrix.Translation(-hinge)
    fl_disc = cylinder((FLUSH_X, 0, 0.495), (FLUSH_X, 0, 0.509), 0.052, "flapper_disc", "rubber")
    fl_dome = sphere((FLUSH_X, 0, 0.505), 0.036, "flapper_dome", "rubber")
    fl_arm = cylinder((FLUSH_X - 0.03, 0, 0.505), (hinge.x - 0.01, 0, 0.505), 0.008, "flapper_arm", "rubber")
    flapper = [fl_disc, fl_dome, fl_arm]
    for o in flapper:
        o.data.transform(rot)
    flap_tip = rot @ Vector((FLUSH_X + 0.045, 0, 0.51))

    # handle: outside lever on the tank front + trip arm inside + chain to the flapper
    hy, hz = -0.15, 0.735
    lift = 0.05 if flap_open else 0.0
    arm_tip = Vector((FLUSH_X + 0.03, -0.01, hz + lift))
    handle = [cylinder((x1 - 0.01, hy, hz), (x1 + 0.03, hy, hz), 0.018, "handle_hub", "steel_mid"),
              cylinder((x1 + 0.03, hy, hz), (x1 + 0.045, hy + 0.09, hz - (0.03 if flap_open else 0.0)), 0.011, "handle_lever", "steel_mid"),
              cylinder((x1 - 0.005, hy, hz), tuple(arm_tip), 0.008, "trip_arm", "steel_mid"),
              cylinder(tuple(arm_tip), tuple(flap_tip), 0.004, "chain", "steel_dark")]

    # fill valve (ballcock) with float ball on an arm, and the supply pipe under the tank
    wz = TANK_WATER_Z[0] + (TANK_WATER_Z[1] - TANK_WATER_Z[0]) * max(0.0, min(1.0, tank_level))
    top = Vector((FILL_X, FILL_Y, 0.705))
    ball_z = max(z0 + 0.06, wz)
    L = 0.17
    dz = max(-L * 0.9, ball_z - top.z)
    ball = Vector((top.x + math.sqrt(L * L - dz * dz), FILL_Y, top.z + dz))
    fill_valve = [cylinder((FILL_X, FILL_Y, z0), tuple(top), 0.02, "fill_valve_body", "steel_mid"),
                  cylinder(tuple(top + Vector((-0.012, 0, 0))), tuple(top + Vector((0.025, 0, 0.012))), 0.03, "fill_valve_head", "steel_mid")]
    float_ = [sphere(tuple(ball), 0.042, "float_ball", "teal"), cylinder(tuple(top), tuple(ball), 0.006, "float_arm", "steel_mid")]
    supply = [cylinder((FILL_X, FILL_Y, 0.12), (FILL_X, FILL_Y, z0), 0.012, "supply_pipe", "steel_mid"),
              cylinder((FILL_X - 0.02, FILL_Y, 0.15), (FILL_X + 0.03, FILL_Y, 0.15), 0.02, "shutoff", "steel_mid")]

    # ---- water (pre-cut halves)
    water = {}
    if tank_level > 0.02:
        water["tank_water"] = half(prism(rr(cx, 0, hx - WALL - 0.002, TANK_HY - WALL - 0.002, 0.02), TANK_WATER_Z[0], wz, "tank_water", wm))
    bz = {"seal": SEAL_Z, "high": 0.335, "low": 0.238}.get(bowl)
    if bz:
        prof = [(0.226, 0.0), (0.226, 0.043)] + [(z, r - 0.003) for z, r in BOWL_INNER if 0.226 < z < bz] + [(bz, bowl_r(bz) - 0.003), (bz, 0.0)]
        water["bowl_water"] = half(vlathe(prof, "bowl_water", wm, XB, BSX, BSY, steps=64))
    if trap != "none":
        dense = [Vector((x, 0, z)) for x, z in TRAP]
        if trap == "full":
            seg = TRAP
        else:
            limit = SEAL_Z if trap == "seal" else 0.15
            seg = []
            for i, (x, z) in enumerate(TRAP):
                if i > 2 and z > limit:
                    break
                seg.append((x, z))
            if trap == "seal":                          # finish exactly at the water level inside the rising leg
                (xa, za), (xb, zb) = TRAP[len(seg) - 1], TRAP[len(seg)]
                f = (limit - za) / (zb - za)
                seg.append((xa + (xb - xa) * f, limit))
        water["trap_water"] = half(sweep(seg, R_IN - 0.002, 0.0, "trap_water", wm, n_per=6))
        del dense

    # ---- move everything to scene units
    G = Matrix.Translation((OX * K, 0, OZ * K)) @ Matrix.Scale(K, 4)
    parts = {"bowl": bowl_ob, "skirt": skirt, "seat": seat, "tank": tank, "lid": lid, "deck": deck, "trap": trap_ob,
             "inlet": inlet, "flush_valve": flush_valve, "overflow": overflow, "flapper": flapper, "handle": handle,
             "fill_valve": fill_valve, "float": float_, "supply": supply, **water}
    for v in parts.values():
        for o in (v if isinstance(v, list) else [v]):
            o.data.transform(G)

    def path(pts, y=YF):
        return [P(x, y, z) for x, z in pts]

    tw = (TANK_WATER_Z[0] + TANK_WATER_Z[1]) / 2
    flows = {
        # tank -> flush valve -> inlet -> down the back of the bowl -> sump
        "dump": path([(-0.40, 0.66), (-0.33, 0.60), (-0.285, 0.54), (FLUSH_X, 0.48), (FLUSH_X, 0.43), (-0.24, 0.402), (-0.19, 0.39),
                      (-0.14, 0.384), (-0.09, 0.37), (-0.02, 0.33), (0.06, 0.285), (0.11, 0.25), (0.12, 0.215)]),
        # bowl -> S-trap -> out of the floor
        "siphon": path([(0.33, 0.30), (0.25, 0.28), (0.16, 0.255)] + TRAP[:-1] + [(-0.24, -0.06)]),
        "trap": path(TRAP[1:-1]),
        # air pulled in from above the bowl once the bowl is empty (the gurgle)
        "air": path([(0.16, 0.52), (0.14, 0.40), (0.125, 0.30)] + TRAP[1:CREST_I + 1]),
        # supply -> up the fill valve -> spills into the tank
        "refill": [P(FILL_X, FILL_Y + 0.0, z) for z in (0.13, 0.30, 0.50, 0.68)] +
                  [P(FILL_X + 0.02, FILL_Y + 0.02, 0.735), P(FILL_X + 0.06, FILL_Y + 0.05, 0.70), P(FILL_X + 0.08, FILL_Y + 0.07, 0.62),
                   P(FILL_X + 0.09, FILL_Y + 0.08, tw)],
        # sewer gas rising from the drain is stopped by the water in the bend
        "gas": path([(-0.24, -0.05), (-0.24, 0.10), (-0.236, 0.22), (-0.215, 0.282), (-0.185, 0.296), (-0.155, 0.283)]),
    }
    anchors = {"toilet": P(cx, 0, z1 + 0.03), "crest": P(-0.185, 0, 0.345), "outlet": P(-0.24, 0, 0.02),
               "seal": P(-0.01, 0, 0.11), "bowl_in": P(0.20, 0, 0.30), "flap": tuple(G @ flap_tip),
               "tank_in": P(-0.36, 0, 0.62), "float_ball": tuple(G @ ball)}

    h = hero_dict(parts=parts, shell=["bowl", "skirt", "seat", "tank", "lid", "deck", "trap", "inlet", "flush_valve", "overflow"],
                  modules=[["bowl", "seat", "skirt", "trap"], ["tank", "lid", "deck", "inlet", "flush_valve", "overflow", "flapper",
                                                              "handle", "fill_valve", "float", "supply"]],
                  anchors=anchors, flows=flows, notes="half-section cutaway; camera on +Y")
    h["cut"] = {"tilt_deg": 0.0, "span_deg": 180.0}
    return h
