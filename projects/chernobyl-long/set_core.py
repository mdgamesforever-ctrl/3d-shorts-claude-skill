"""Set "core": RBMK-1000 reactor No. 4 in its concrete vault, under the reactor hall, at true scale (metres).

Geometry (core centre line at x = y = 0, z up, bottom of the active core at z = 0):
  graphite stack   columns of 0.25 x 0.25 m graphite blocks (0.6 m tall each), r <= 6.9 m, z -0.5 .. 7.5 (0.5 m reflector
                   top and bottom); the active core is 11.8-12 m across and 7 m tall
  channels         a 114 mm bore through every column inside r 5.95; zirconium pressure tube 88 mm across; fuel: two
                   bundles of 18 rods end to end; 211 control-rod channels on a regular 1-in-8 pattern
  control rod      boron carbide absorber 5.12 m, telescopic link, graphite displacer 4.5 m; fully withdrawn the
                   displacer sits mid-core with 1.25 m of water below and above it (INSAG-7)
  OR               lower plate z -2.5 .. -0.5, r 7.6, on a cross-shaped support
  L                annular water tank around the stack, r 7.6 .. 9.8, z -2.5 .. 7.8
  E (lid)          upper plate: steel drum 17 m across, 3 m thick, filled with serpentinite; z 7.8 .. 10.8; every channel
                   runs up through it; the steam-water pipes leave from its top
  vault            concrete, inner half-width 10 m, z -9.5 .. 12.8; hall floor z 12.8 with the round field of cap plates
  hall             walls x +-18, y +-14, roof at z 44; refuelling-machine crane bridge
cut: "none" (whole), "half" (everything at y < 0 removed: a straight slice through a row of channels), "quarter" (x < 0
and y < 0 removed).  The section faces show what a real slice would: graphite, the open bores, half tubes, fuel rods,
water, serpentinite fill, concrete.
Physics kept: graphite and steel are rigid (they move only as whole blocks); the lid is a rigid 1000+ t body - lifted by
steam, it turns at a steady rate in flight and falls back under gravity, landing steeply tilted; thrown blocks follow
ballistic arcs; graphite glows by black-body temperature; smoke rises and spreads.
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

P = 0.25                      # lattice pitch
HB = 0.1225                   # half block width (5 mm joint)
R_STACK, R_CORE = 6.9, 5.95
Z0, Z1 = -0.5, 7.5            # graphite column
BORE, TUBE_O, TUBE_I = 0.0575, 0.044, 0.040
OR_Z = (-2.5, -0.5)
E_Z = (7.8, 10.8)
E_R = 8.5
L_R = (7.6, 9.8)
VAULT_IN, VAULT_T = 10.0, 2.5
FLOOR_Z = 12.8
DISP_LEN, ABS_LEN, LINK_LEN = 4.5, 5.12, 1.35
DISP_Z0 = 1.25                # displacer bottom when the rod is fully withdrawn


def mats():
    M = {}
    M["graphite"] = L.graphite("graphite")
    M["graphite_cut"] = L.graphite("graphite_cut", joint=0.6, hexcol="#38383b")
    M["zirc"] = L.metal("zirconium", "#9a9a94", 0.34, 0.05, 30.0)
    M["zirc_cut"] = L.metal("zirconium_cut", "#c9c8c1", 0.22, 0.03, 30.0)
    M["steel"] = L.metal("steel", "#8a8c8a", 0.38, 0.06, 6.0)
    M["steel_cut"] = L.metal("steel_cut", "#bdbdb6", 0.25, 0.04, 6.0)
    M["steel_dark"] = L.metal("steel_dark", "#5c5f60", 0.45, 0.08, 4.0)
    M["fuel"] = L.simple("uo2", "#3b2f27", 0.1, 0.7)
    M["clad"] = L.metal("fuel_clad", "#a9a8a1", 0.3, 0.04, 40.0)
    M["b4c"] = L.metal("b4c", "#2a2b2d", 0.6, 0.15, 90.0, bump=0.4)
    M["glow"] = L.channel_glow("channel_glow", z0=0.0, h=7.0)
    M["rod_water"] = L.water("rod_water", tint="#9fd2f2", deep="#1f78c8", alpha=0.25, emit=0.35)
    M["l_water"] = L.water("tank_water", tint="#a8d4ea", deep="#1d5f88", alpha=0.35, emit=0.08)
    M["serp"] = L.concrete("serpentinite", "#4f5a4c", 3.0, 0.2)
    M["concrete"] = L.concrete("concrete", "#7a7871", 0.5, 0.3)
    M["concrete_cut"] = L.concrete("concrete_cut", "#86837b", 1.2, 0.1)
    M["plate"] = L.metal("cap_plate", "#9d9a8e", 0.42, 0.08, 3.0)
    M["floor"] = L.paint("hall_floor", "#6e6a5f", 0.55, 0.12)
    M["wall"] = L.paint("hall_wall", "#8e9a8c", 0.7, 0.12)
    M["crane"] = L.paint("crane", "#c99a2e", 0.5, 0.18)
    M["pipe"] = L.metal("steam_pipe", "#8f918c", 0.36, 0.06, 5.0)
    M["hot"] = L.red_hot("graphite_hot", "#2c2c2f")
    M["lamp"] = L.emit("hall_lamp", "#fff3dc", 6.0)
    return M


# ---------------------------------------------------------------- lattice
def lattice():
    n = int(R_STACK / P) + 1
    ii, jj = np.meshgrid(np.arange(-n, n + 1), np.arange(-n, n + 1), indexing="ij")
    ii, jj = ii.ravel(), jj.ravel()
    x, y = ii * P, jj * P
    r = np.hypot(x, y)
    keep = r <= R_STACK
    ii, jj, x, y, r = ii[keep], jj[keep], x[keep], y[keep], r[keep]
    chan = r <= R_CORE
    rodpat = (jj % 2 == 0) & (ii % 4 == np.where(jj % 4 == 0, 0, 2)) & chan
    idx = np.where(rodpat)[0]
    idx = idx[np.argsort(r[idx], kind="stable")][:211]
    rod = np.zeros(len(x), bool)
    rod[idx] = True
    return dict(i=ii, j=jj, x=x, y=y, r=r, chan=chan, rod=rod)


def removed(x, y, cut):
    if cut == "half":
        return y < -1e-9
    if cut == "quarter":
        return (x < -1e-9) & (y < -1e-9)
    return np.zeros(np.shape(x), bool)


# ---------------------------------------------------------------- the half column (cut through its channel)
def _half_column_template(bore=True, n=10):
    """Outline (y >= 0 half) of one sliced graphite column; returns verts, faces of the prism z 0..1 (scaled later)."""
    ol = [(-HB, 0.0)]
    if bore:
        ol.append((-BORE, 0.0))
        for k in range(1, n):
            a = math.pi - math.pi * k / n
            ol.append((BORE * math.cos(a), BORE * math.sin(a)))
        ol.append((BORE, 0.0))
    ol += [(HB, 0.0), (HB, HB), (-HB, HB)]
    m = len(ol)
    verts = [(x, y, 0.0) for x, y in ol] + [(x, y, 1.0) for x, y in ol]
    faces = []
    for k in range(m):
        k2 = (k + 1) % m
        faces.append((k, k2, m + k2, m + k))
    # caps: triangulate the (concave) outline by ear clipping
    tri = _earclip(ol)
    for a, b, c in tri:
        faces.append((c, b, a))
        faces.append((m + a, m + b, m + c))
    return np.array(verts), faces


def _earclip(poly):
    idx = list(range(len(poly)))
    P_ = [Vector((p[0], p[1], 0)) for p in poly]

    def area2(a, b, c):
        return (P_[b].x - P_[a].x) * (P_[c].y - P_[a].y) - (P_[c].x - P_[a].x) * (P_[b].y - P_[a].y)
    s = sum(P_[i].x * P_[(i + 1) % len(P_)].y - P_[(i + 1) % len(P_)].x * P_[i].y for i in range(len(P_)))
    sign = 1 if s > 0 else -1
    out = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if area2(a, b, c) * sign <= 1e-12:
                continue
            ok = True
            for o in idx:
                if o in (a, b, c):
                    continue
                if (area2(a, b, o) * sign >= 0 and area2(b, c, o) * sign >= 0 and area2(c, a, o) * sign >= 0):
                    ok = False
                    break
            if ok:
                out.append((a, b, c))
                idx.pop(k)
                break
    out.append(tuple(idx))
    if sign < 0:
        out = [(a, c, b) for a, b, c in out]
    return out


def _tile(name, tv, tf, centers, rot, z0, z1, mat):
    """Copies of a template prism (verts tv in a unit-height prism) at centers, rotated by rot (deg about z)."""
    c = np.asarray(centers, float).reshape(-1, 2)
    if not len(c):
        return None, None
    a = np.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    v = tv.copy()
    v[:, 0], v[:, 1] = tv[:, 0] * ca - tv[:, 1] * sa, tv[:, 0] * sa + tv[:, 1] * ca
    v[:, 2] = z0 + (z1 - z0) * tv[:, 2]
    allv = (v[None, :, :] + np.concatenate([c, np.zeros((len(c), 1))], 1)[:, None, :]).reshape(-1, 3)
    nv = len(tv)
    faces = [tuple(i * nv + q for q in f) for i in range(len(c)) for f in tf]
    ob = L.mesh(name, allv, faces, mat)
    return ob, nv


# ---------------------------------------------------------------- clipped boxes and sweeps
def keep_boxes(c, s, cut):
    """Axis-aligned box minus the removed region -> list of (center, size)."""
    x0, x1 = c[0] - s[0] / 2, c[0] + s[0] / 2
    y0, y1 = c[1] - s[1] / 2, c[1] + s[1] / 2
    out = []

    def add(a0, a1, b0, b1):
        if a1 - a0 > 1e-6 and b1 - b0 > 1e-6:
            out.append((((a0 + a1) / 2, (b0 + b1) / 2, c[2]), (a1 - a0, b1 - b0, s[2])))
    if cut == "half":
        add(x0, x1, max(y0, 0.0), y1)
    elif cut == "quarter":
        add(x0, x1, max(y0, 0.0), y1)
        add(max(x0, 0.0), x1, y0, min(y1, 0.0))
    else:
        add(x0, x1, y0, y1)
    return out


def sweep(cut):
    return {"half": (0.0, 180.0), "quarter": (-90.0, 180.0)}.get(cut, (0.0, 360.0))


def ring(name, r0, r1, z0, z1, mats_, cut, n=128):
    a0, a1 = sweep(cut)
    prof = [(r0, z0), (r1, z0), (r1, z1), (r0, z1), (r0, z0)]
    return L.lathe(name, prof, mats_, a0=a0, a1=a1, n=n, cap=(cut != "none"), cap_mat=1)


# ---------------------------------------------------------------- helpers for the blast
def _tile_var(tv, tf, centers, rot, z0s, z1s):
    c = np.asarray(centers, float).reshape(-1, 2)
    a = np.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    v = tv.copy()
    v[:, 0], v[:, 1] = tv[:, 0] * ca - tv[:, 1] * sa, tv[:, 0] * sa + tv[:, 1] * ca
    z0s, z1s = np.asarray(z0s, float), np.asarray(z1s, float)
    out = np.repeat(v[None, :, :], len(c), 0)
    out[:, :, 0] += c[:, 0:1]
    out[:, :, 1] += c[:, 1:2]
    out[:, :, 2] = z0s[:, None] + (z1s - z0s)[:, None] * v[None, :, 2]
    nv = len(tv)
    faces = [tuple(i * nv + q for q in f) for i in range(len(c)) for f in tf]
    return out, faces


def _rot_mats(axes, angs):
    """Rodrigues: (n, 3) unit axes, (n,) angles -> (n, 3, 3)."""
    k = axes
    c, s = np.cos(angs)[:, None, None], np.sin(angs)[:, None, None]
    K = np.zeros((len(k), 3, 3))
    K[:, 0, 1], K[:, 0, 2], K[:, 1, 0], K[:, 1, 2], K[:, 2, 0], K[:, 2, 1] = -k[:, 2], k[:, 1], k[:, 2], -k[:, 0], -k[:, 1], k[:, 0]
    I = np.eye(3)[None]
    return I + s * K + (1 - c) * (K @ K)


def _rz(a):
    c, s = np.cos(a), np.sin(a)
    R = np.zeros((len(a), 3, 3))
    R[:, 0, 0], R[:, 0, 1], R[:, 1, 0], R[:, 1, 1], R[:, 2, 2] = c, -s, s, c, 1.0
    return R


def _rx(a):
    c, s = np.cos(a), np.sin(a)
    R = np.zeros((len(a), 3, 3))
    R[:, 0, 0], R[:, 1, 1], R[:, 1, 2], R[:, 2, 1], R[:, 2, 2] = 1.0, c, -s, s, c
    return R


T1 = 0.45            # lid starts to rise (s after the first channels burst)
TFLY = 2.55          # its flight
T2 = 2.0             # second explosion
G_ = 9.81
LID_C0 = Vector((0.0, 0.0, (E_Z[0] + E_Z[1]) / 2))
TILT = math.radians(75)


def _lid_points():
    """Points on the lid and what rides on it (heads, pipes), in its rest pose."""
    pts = []
    for a in np.linspace(0, 2 * math.pi, 120, endpoint=False):
        for z in (E_Z[0], E_Z[1]):
            pts.append((E_R * math.cos(a), E_R * math.sin(a), z))
        for rr in (E_R - 0.3, 5.95):
            pts.append((rr * math.cos(a), rr * math.sin(a), E_Z[1] + 1.5))
    for xx in np.linspace(-E_R, E_R, 15):
        for yy in np.linspace(-E_R, E_R, 15):
            if xx * xx + yy * yy <= E_R * E_R:
                pts.append((xx, yy, E_Z[0]))
    return np.array(pts)


def _land_matrix(hcr_at):
    """Lowest resting pose of the tilted lid (75 deg about X, centre at y = 1.5): its parts below the shaft rim must stay
    inside the 7 m casing radius and above the broken columns; it then touches the rim (where it rests)."""
    P = _lid_points()

    def M_of(cz):
        return Matrix.Translation((0.0, 1.5, cz)) @ Matrix.Rotation(TILT, 4, "X") @ Matrix.Translation(-LID_C0)

    def ok(cz):
        M = np.array(M_of(cz))
        W = P @ M[:3, :3].T + M[:3, 3]
        rxy = np.hypot(W[:, 0], W[:, 1])
        if np.any((W[:, 2] < E_Z[0]) & (rxy > 7.02)):
            return False
        if np.any(np.maximum(np.abs(W[:, 0]), np.abs(W[:, 1])) > VAULT_IN - 0.02):
            return False
        inn = rxy < R_STACK
        if np.any(W[inn, 2] < hcr_at(W[inn, 0], W[inn, 1]) + 0.01):
            return False
        return True
    lo, hi = 6.0, 22.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if ok(mid):
            hi = mid
        else:
            lo = mid
    return M_of(hi)


# ---------------------------------------------------------------- build
def build(cut="half", power=1.0, bias=0.0, steam=0.0, steam_low=0.0, rod_d=0.0, rods_in=None, rod_d_in=4.5,
          blast_t=None, wreck=False, fire=0.0, smoke=0.0, hall=True, hall_walls=None, pipes=True, glow_light=True,
          blast_from=None, hold_tb=None, **_):
    """power / bias / steam / steam_low / rod_d / rods_in / fire / smoke: number or [[s, v], ...] keys on shot progress.
    rod_d: metres every cut-row rod has travelled down from fully withdrawn (7 = fully in).  rods_in: how many of the 11
    cut-row rods sit at rod_d_in (the others at rod_d) - they move one after another as the count changes.
    blast_t: video time (s) of the steam explosion: the channels burst bottom-up (0 - 0.5 s), steam lifts the lid
    (0.45 s) which turns in flight and lands tilted (3.0 s); the second explosion (2.0 s) throws the broken upper graphite
    out - most of it out of the building, some back into the shaft as rubble.
    wreck: the same physics long after (everything at rest): the lid leaning in the shaft, a crater of rubble, open sky.
    fire: 0..1 the exposed graphite glows red hot.  smoke: 0..1 smoke rising out of the open core."""
    M = mats()
    parts, anchors, anim, free, embed = {}, {}, [], {}, {}
    G = lattice()
    x, y, r = G["x"], G["y"], G["r"]
    rem = removed(x, y, cut)
    trk = {k: L.track(v) for k, v in dict(power=power, bias=bias, steam=steam, steam_low=steam_low, rod_d=rod_d, fire=fire,
                                           smoke=smoke).items()}
    trk["rods_in"] = L.track(rods_in) if rods_in is not None else None
    if blast_from is not None:                                 # blast_from: time since the explosion at this shot's start
        blast_t = L.T0 - float(blast_from)
    if wreck and blast_t is None:
        blast_t = -1.0e4                                       # long after: everything thrown has landed
    blasting = blast_t is not None
    if blasting:
        hall = False                                           # the roof and the hall floor were destroyed
    # crater: the height each column is broken off at by the second explosion (random, deeper toward the middle)
    rngc = np.random.default_rng(4)
    hcr = np.clip(Z0 + 0.6 * np.round((1.2 + 6.8 * (r / R_STACK) ** 1.6 + rngc.normal(0, 0.9, len(x))) / 0.6), Z0 + 0.6, Z1)
    if not blasting:
        hcr[:] = Z1
    cell_h = {}
    for k in range(len(x)):
        cell_h[(int(G["i"][k]), int(G["j"][k]))] = hcr[k]

    def hcr_at(px, py):
        ii = np.round(np.asarray(px) / P).astype(int)
        jj = np.round(np.asarray(py) / P).astype(int)
        return np.array([cell_h.get((a, b), Z0) for a, b in zip(np.ravel(ii), np.ravel(jj))]).reshape(np.shape(px))
    # ------------------------------------------------ which cells are whole, which are sliced
    full = ~rem
    slice_cells = []
    if cut == "half":
        full &= ~(G["j"] == 0)
        slice_cells = [(k, 0.0) for k in np.where(G["j"] == 0)[0]]
    elif cut == "quarter":
        full &= ~((G["j"] == 0) & (G["i"] <= 0)) & ~((G["i"] == 0) & (G["j"] <= 0))
        slice_cells = [(k, 0.0) for k in np.where((G["j"] == 0) & (G["i"] <= 0))[0]]
        slice_cells += [(k, -90.0) for k in np.where((G["i"] == 0) & (G["j"] <= 0))[0]]
    fidx = np.where(full)[0]
    # ------------------------------------------------ the part of each column that stays
    fx, fy = x[fidx], y[fidx]
    ztop = hcr[fidx]
    stack = L.boxes("graphite_stack", np.stack([fx, fy, (Z0 + ztop) / 2], 1),
                    np.stack([np.full(len(fx), 2 * HB), np.full(len(fx), 2 * HB), ztop - Z0], 1), [M["graphite"], M["hot"]])
    if blasting:                                              # broken-off tops are exposed to the fire
        mi = np.zeros(len(fx) * 6, int)
        mi[np.arange(len(fx)) * 6 + 1] = (ztop < Z1 - 1e-6).astype(int)
        stack.data.polygons.foreach_set("material_index", mi.tolist())
    parts["stack"] = [stack]
    tv, tf = _half_column_template(True)
    tv0, tf0 = _half_column_template(False)
    slice_objs = []
    for rot in sorted(set(rr for _, rr in slice_cells)):
        for chan_, (tvv, tff) in ((True, (tv, tf)), (False, (tv0, tf0))):
            ks = [k for k, rr in slice_cells if rr == rot and G["chan"][k] == chan_]
            if not ks:
                continue
            V, F = _tile_var(tvv, tff, np.stack([x[ks], y[ks]], 1), rot, np.full(len(ks), Z0), hcr[ks])
            slice_objs.append(L.mesh(f"slice_{'ch' if chan_ else 'refl'}_{int(rot)}", V.reshape(-1, 3), F, [M["graphite_cut"], M["hot"]]))
    if slice_objs:
        parts["slice"] = slice_objs
    # ------------------------------------------------ the broken upper graphite (only with a blast)
    thrown = []
    rest_h = {}
    LAND = _land_matrix(hcr_at) if blasting else None

    def lid_M(tb):
        if tb < T1:
            return Matrix.Identity(4)
        u = min(tb - T1, TFLY)
        k = u / TFLY
        c1 = LAND @ LID_C0
        zb = LID_C0.z + 14.0 * u - 0.5 * G_ * u * u
        zb_T = LID_C0.z + 14.0 * TFLY - 0.5 * G_ * TFLY * TFLY
        z = zb + (c1.z - zb_T) * k
        yv = LID_C0.y + (c1.y - LID_C0.y) * k
        return Matrix.Translation((0, yv, z)) @ Matrix.Rotation(TILT * k, 4, "X") @ Matrix.Translation(-LID_C0)
    lid_inv_cache = {}

    def lid_inv(tb):
        key = round(tb, 3)
        if key not in lid_inv_cache:
            lid_inv_cache[key] = np.array(lid_M(tb).inverted())
        return lid_inv_cache[key]

    def inside_lid(p, tb, m=0.45):
        Mi = lid_inv(tb)
        q = p @ Mi[:3, :3].T + Mi[:3, 3]
        rr = np.hypot(q[:, 0], q[:, 1])
        return (rr < E_R + m) & (q[:, 2] > E_Z[0] - m) & (q[:, 2] < E_Z[1] + 1.6 + m)

    def path_ok(c0, v0, T_end, back, rest=None):
        ts = np.arange(0.0, T_end, 0.05)
        if not len(ts):
            return True
        p = c0[None, :] + v0[None, :] * ts[:, None]
        p[:, 2] -= 0.5 * G_ * ts * ts
        r0 = math.hypot(c0[0], c0[1])
        rxy = np.hypot(p[:, 0], p[:, 1])
        if np.any((p[:, 2] < E_Z[0] + 0.3) & (rxy > max(r0, 6.6) + 0.02) & (ts > 0)):
            return False
        if np.any((np.maximum(np.abs(p[:, 0]), np.abs(p[:, 1])) > VAULT_IN - 0.45) & (p[:, 2] < FLOOR_Z + 0.5)):
            return False
        Ms = np.stack([lid_inv(blast_t_rel(tq)) for tq in ts])
        qq = np.einsum("nij,nj->ni", Ms[:, :3, :3], p) + Ms[:, :3, 3]
        rq = np.hypot(qq[:, 0], qq[:, 1])
        if np.any((rq < E_R + 0.45) & (qq[:, 2] > E_Z[0] - 0.45) & (qq[:, 2] < E_Z[1] + 2.05)):
            return False
        if back:                                              # descending into the crater: never through a standing column
            low = (p[:, 2] < Z1 + 0.4) & (ts > 0.3) & (ts < T_end - 0.15)
            if np.any(low):
                if np.any(p[low, 2] - 0.35 < hcr_at(p[low, 0], p[low, 1])):
                    return False
        return True

    def blast_t_rel(t2):
        return T2 + t2
    if blasting:
        rng = np.random.default_rng(17)
        # upper blocks of the whole columns: 0.6 m blocks between hcr and Z1
        bc, bdim = [], []
        for k in fidx:
            z = hcr[k]
            while z < Z1 - 1e-6:
                z1 = min(Z1, z + 0.6)
                bc.append((x[k], y[k], (z + z1) / 2))
                bdim.append(z1 - z)
                z = z1
        bc = np.array(bc).reshape(-1, 3)
        nb = len(bc)
        # heightmap of the rubble heap (starts at the broken column tops)
        hm = dict(cell_h)
        fate = np.ones(nb, int)                               # 1 = thrown out of the building, 2 = falls back as rubble
        v0 = np.zeros((nb, 3))
        T_b = np.zeros(nb)
        rest_p = np.zeros((nb, 3))
        rest_psi = np.zeros(nb)
        for q in range(nb):
            c0 = bc[q]
            back = rng.uniform() < 0.32
            done = False
            for attempt in range(24):
                if back and attempt < 16:
                    rr_ = 5.2 * math.sqrt(rng.uniform(0.02, 1))
                    aa = rng.uniform(0, 2 * math.pi)
                    px_, py_ = rr_ * math.cos(aa), rr_ * math.sin(aa)
                    if removed(np.array([px_]), np.array([py_]), cut)[0] or (cut != "none" and py_ < 0.3 and px_ < 0.3 and cut == "quarter"):
                        continue
                    if cut == "half" and py_ < 0.35:
                        continue
                    psi = rng.uniform(0, math.pi)
                    foot = [(px_ + d * math.cos(psi + math.pi / 2) * 0.3, py_ + d * math.sin(psi + math.pi / 2) * 0.3) for d in (-1, -0.5, 0, 0.5, 1)]
                    cells = {(int(round(a / P)), int(round(b / P))) for a, b in foot}
                    zr = max(hm.get(cc, Z0) for cc in cells) + 0.1225
                    pr = np.array([px_, py_, zr])
                    if inside_lid(pr[None, :], 1e4, 0.25)[0]:
                        continue
                    T = rng.uniform(2.2, 3.6)
                    vv = (pr - c0 + np.array([0, 0, 0.5 * G_ * T * T])) / T
                    if path_ok(c0, vv, T, True):
                        fate[q], v0[q], T_b[q], rest_p[q], rest_psi[q] = 2, vv, T, pr, psi
                        for cc in cells:
                            hm[cc] = zr + 0.1225
                        done = True
                        break
                else:
                    th = math.radians(rng.uniform(8, 70))
                    aa = rng.uniform(0, 2 * math.pi)
                    sp = rng.uniform(16, 42)
                    vv = np.array([math.sin(th) * math.cos(aa), math.sin(th) * math.sin(aa), math.cos(th)]) * sp
                    T = 2 * vv[2] / G_ + 1.0
                    if path_ok(c0, vv, min(T, 4.0), False):
                        fate[q], v0[q], T_b[q] = 1, vv, T
                        done = True
                        break
            if not done:                                       # straight up and away, fast (clears everything)
                fate[q], v0[q], T_b[q] = 1, np.array([0.0, -6.0, 45.0]), 10.0
        ax = rng.normal(0, 1, (nb, 3))
        ax /= np.linalg.norm(ax, axis=1)[:, None]
        wv = rng.uniform(2.0, 9.0, nb)
        hotsel = (rng.uniform(0, 1, nb) < 0.08) | ((fate == 2) & (rng.uniform(0, 1, nb) < 0.5))              # most thrown blocks are dark; some glow
        blk = L.boxes("thrown_graphite", bc, np.stack([np.full(nb, 2 * HB), np.full(nb, 2 * HB), np.array(bdim) - 0.004], 1),
                      [M["graphite"], M["hot"]], mat_index=hotsel.astype(int))
        bbase = (np.array([v.co[:] for v in blk.data.vertices]).reshape(nb, 8, 3) - bc[:, None, :])
        thrown.append(dict(ob=blk, base=bbase, c0=bc, v0=v0, T=T_b, fate=fate, rest=rest_p, psi=rest_psi, ax=ax, w=wv))
        # sliced upper blocks (the row facing the camera): all thrown out toward the open side
        for rot in sorted(set(rr for _, rr in slice_cells)):
            for chan_, (tvv, tff) in ((True, (tv, tf)), (False, (tv0, tf0))):
                ks = [k for k, rr in slice_cells if rr == rot and G["chan"][k] == chan_]
                cc_, z0_, z1_ = [], [], []
                for k in ks:
                    z = hcr[k]
                    while z < Z1 - 1e-6:
                        cc_.append((x[k], y[k]))
                        z0_.append(z)
                        z1_.append(min(Z1, z + 0.6) - 0.004)
                        z = min(Z1, z + 0.6)
                if not cc_:
                    continue
                V, F = _tile_var(tvv, tff, np.array(cc_), rot, z0_, z1_)
                ob = L.mesh(f"thrown_slice_{int(chan_)}_{int(rot)}", V.reshape(-1, 3), F, [M["graphite_cut"], M["hot"]])
                n2 = len(cc_)
                ctr = V.mean(axis=1)
                vv = np.zeros((n2, 3))
                Tq = np.zeros(n2)
                for q in range(n2):
                    for attempt in range(30):
                        th = math.radians(rng.uniform(10, 60))
                        aa = rng.uniform(math.pi * 1.05, math.pi * 1.95) if rot == 0.0 else rng.uniform(-0.45 * math.pi, 0.45 * math.pi)
                        sp = rng.uniform(14, 36)
                        cand = np.array([math.sin(th) * math.cos(aa), math.sin(th) * math.sin(aa), math.cos(th)]) * sp
                        if path_ok(ctr[q], cand, 3.5, False):
                            break
                    vv[q], Tq[q] = cand, 10.0
                ax2 = rng.normal(0, 1, (n2, 3))
                ax2 /= np.linalg.norm(ax2, axis=1)[:, None]
                thrown.append(dict(ob=ob, base=V - ctr[:, None, :], c0=ctr, v0=vv, T=Tq, fate=np.ones(n2, int), rest=np.zeros((n2, 3)),
                                   psi=np.zeros(n2), ax=ax2, w=rng.uniform(2.0, 8.0, n2)))
        parts["thrown"] = [d["ob"] for d in thrown]
        free["thrown"] = "graphite blocks thrown by the second explosion, in flight or lying on the rubble heap"
        embed["thrown"] = "rubble blocks lie heaped on each other and on the broken columns"

    def place_thrown(t2):
        for d in thrown:
            nb_ = len(d["c0"])
            tt = np.full(nb_, max(t2, 0.0))
            back = d["fate"] == 2
            T = d["T"]
            tc = np.where(back, np.minimum(tt, T), tt)
            p = d["c0"] + d["v0"] * tc[:, None]
            p[:, 2] -= 0.5 * G_ * tc * tc
            p[back & (tt >= T)] = d["rest"][back & (tt >= T)]
            u = np.where(back, np.clip(tt / np.maximum(T, 1e-3), 0, 1), 0.0)
            R_tumble = _rot_mats(d["ax"], d["w"] * tt * (~back))
            R_back = _rz(d["psi"] * u) @ _rx((math.pi / 2 + 2 * math.pi) * u)
            R = np.where(back[:, None, None], R_back, R_tumble)
            V = np.einsum("nij,nkj->nki", R, d["base"]) + p[:, None, :]
            gone = (~back) & ((tt > d["T"]) | (np.abs(p[:, 0]) > 60) | (p[:, 2] > 90) | (np.abs(p[:, 1]) > 60))
            V[gone] = np.array([0.0, 0.0, -500.0])
            d["ob"].data.vertices.foreach_set("co", V.reshape(-1).astype(np.float32))
            d["ob"].data.update()
    # ------------------------------------------------ the slice: half tubes, fuel, glow, rods
    tube_objs, fuel_objs, glow_objs, rods = [], [], [], []
    for k, rot in slice_cells:
        if not G["chan"][k]:
            continue
        cx, cy = x[k], y[k]
        a0, a1 = rot, 180.0 + rot
        tube_objs.append(L.lathe(f"tube_{k}", [(TUBE_I, -2.5), (TUBE_O, -2.5), (TUBE_O, E_Z[1] + 0.4), (TUBE_I, E_Z[1] + 0.4), (TUBE_I, -2.5)],
                                 [M["zirc"], M["zirc_cut"]], a0=a0, a1=a1, n=16, cap=True, center=(cx, cy, 0)))
        if G["rod"][k]:
            rods.append((k, rot))
            continue
        glow_objs.append(L.lathe(f"glow_{k}", [(TUBE_I - 0.0005, 0.0), (TUBE_I - 0.0005, 7.0)], [M["glow"]], a0=a0, a1=a1, n=12, cap=False,
                                 center=(cx, cy, 0), smooth=True))
        for off in (-0.032, -0.016, 0.016, 0.032):
            ox, oy = cx + off * math.cos(math.radians(rot)), cy + off * math.sin(math.radians(rot))
            for zb in (0.0, 3.5):
                fuel_objs.append(L.lathe(f"fuel_{k}_{off}_{zb}", [(0.0, zb), (0.0068, zb), (0.0068, zb + 3.5), (0.0, zb + 3.5), (0.0, zb)],
                                         [M["clad"], M["fuel"]], a0=a0, a1=a1, n=8, cap=True, center=(ox, oy, 0)))
        fuel_objs.append(L.lathe(f"carrier_{k}", [(0.0, 0.0), (0.0075, 0.0), (0.0075, 7.0), (0.0, 7.0), (0.0, 0.0)], [M["clad"], M["zirc_cut"]],
                                 a0=a0, a1=a1, n=8, cap=True, center=(cx, cy, 0)))
    inner = []
    if fuel_objs:
        parts["fuel"] = [L.join(fuel_objs, "fuel_rods")]
        inner += parts["fuel"]
    if glow_objs:
        parts["glow"] = [L.join(glow_objs, "channel_water")]
        inner += parts["glow"]
    if tube_objs:
        parts["tubes"] = [L.join(tube_objs, "pressure_tubes")]
        inner += parts["tubes"]
    rod_objs = []
    for k, rot in sorted(rods, key=lambda kr: x[kr[0]]):
        cx, cy = x[k], y[k]
        a0, a1 = rot, rot + 180.0
        rr = 0.0345
        ab = L.lathe(f"absorber_{k}", [(0.0, 0.0), (rr, 0.0), (rr, ABS_LEN), (0.0, ABS_LEN), (0.0, 0.0)], [M["steel"], M["b4c"]],
                     a0=a0, a1=a1, n=12, cap=True, center=(cx, cy, 0))
        lk = L.lathe(f"link_{k}", [(0.0, 0.0), (0.012, 0.0), (0.012, LINK_LEN), (0.0, LINK_LEN), (0.0, 0.0)], [M["steel"], M["steel_cut"]],
                     a0=a0, a1=a1, n=8, cap=True, center=(cx, cy, 0))
        dp = L.lathe(f"displacer_{k}", [(0.0, 0.0), (rr, 0.0), (rr, DISP_LEN), (0.0, DISP_LEN), (0.0, 0.0)], [M["graphite"], M["graphite_cut"]],
                     a0=a0, a1=a1, n=12, cap=True, center=(cx, cy, 0))
        wt = L.lathe(f"rod_water_{k}", [(0.0, 0.0), (TUBE_I - 0.001, 0.0), (TUBE_I - 0.001, 1.0), (0.0, 1.0), (0.0, 0.0)],
                     [M["rod_water"], M["rod_water"]], a0=a0, a1=a1, n=12, cap=True, center=(cx, cy + 0.002, 0))
        rod_objs.append(dict(k=k, ab=ab, lk=lk, dp=dp, wt=wt, cx=cx))
    if rod_objs:
        parts["absorbers"] = [d["ab"] for d in rod_objs]
        parts["links"] = [d["lk"] for d in rod_objs]
        parts["displacers"] = [d["dp"] for d in rod_objs]
        parts["rod_water"] = [d["wt"] for d in rod_objs]
        inner += [o for d in rod_objs for o in (d["ab"], d["lk"], d["dp"], d["wt"])]
        mid = min(rod_objs, key=lambda d: abs(d["cx"] - 1.0))
        anchors["rod"] = (mid["cx"], -0.05, 6.0)
        anchors["tip"] = (mid["cx"], -0.05, DISP_Z0 + 2.0)
        anchors["water_column"] = (mid["cx"], -0.05, 0.6)
        anchors["absorber"] = (mid["cx"], -0.05, 7.6)
    rod_order = np.random.default_rng(21).permutation(max(1, len(rod_objs)))

    def rod_depth(s, n_):
        d = trk["rod_d"](s)
        if trk["rods_in"] is not None:
            w = L.clamp01(trk["rods_in"](s) - rod_order[n_])
            d = d * (1 - w) + rod_d_in * w
        return d
    # ------------------------------------------------ shields, plates, vault
    orp = ring("lower_plate_OR", 0.0, 7.6, OR_Z[0], OR_Z[1], [M["steel"], M["serp"]], cut)
    casing = ring("stack_casing", 7.03, 7.06, Z0, E_Z[0], [M["steel"], M["steel_cut"]], cut)
    ltank = ring("tank_L", L_R[0], L_R[1], OR_Z[0], E_Z[0], [M["steel"], M["l_water"]], cut)
    parts["plate_OR"] = [orp]
    parts["casing"] = [casing]
    parts["tank_L"] = [ltank]
    sup = []
    for c_, s_ in (((0, 0, -6.0), (15.0, 0.5, 7.0)), ((0, 0, -6.0), (0.5, 15.0, 7.0))):
        for cc, ss in keep_boxes(c_, s_, cut):
            sup.append(L.box("support_S", cc, ss, M["steel_dark"]))
    parts["support"] = [L.join(sup, "support_S")]
    vb = []
    VO = VAULT_IN + VAULT_T
    for c_, s_ in (((0, 0, -10.25), (2 * VO, 2 * VO, 1.5)),
                   ((0, VAULT_IN + VAULT_T / 2, 1.65), (2 * VO, VAULT_T, 22.3)),
                   ((0, -VAULT_IN - VAULT_T / 2, 1.65), (2 * VO, VAULT_T, 22.3)),
                   ((VAULT_IN + VAULT_T / 2, 0, 1.65), (VAULT_T, 2 * VAULT_IN, 22.3)),
                   ((-VAULT_IN - VAULT_T / 2, 0, 1.65), (VAULT_T, 2 * VAULT_IN, 22.3))):
        for cc, ss in keep_boxes(c_, s_, cut):
            vb.append(L.box("vault", cc, ss, M["concrete"]))
    parts["vault"] = [L.join(vb, "vault")]
    parts["shelf"] = [ring("tank_shelf", L_R[0], VAULT_IN, OR_Z[0] - 0.4, OR_Z[0], [M["concrete"], M["concrete_cut"]], cut)]
    # ------------------------------------------------ lid E with its channel heads, and the pipes welded to them
    lid = ring("lid_E", 0.0, E_R, E_Z[0], E_Z[1], [M["steel"], M["serp"]], cut if not blasting else "none", n=160)
    keep_top = (~rem if not blasting else np.ones(len(x), bool)) & G["chan"]
    stubs = L.cyls_z("lid_channel_heads", np.stack([x[keep_top], y[keep_top]], 1), 0.05, E_Z[1], E_Z[1] + 0.45, M["steel"], n=8)
    lid_body = L.join([lid, stubs], "lid_E")
    parts["lid"] = [lid_body]
    anchors["lid"] = (0.0, -0.3 if cut != "none" else -E_R, (E_Z[0] + E_Z[1]) / 2)
    pipe_objs = []
    if pipes:
        rngp = np.random.default_rng(7)
        segs = []
        for k in np.where(keep_top)[0]:
            cx, cy = x[k], y[k]
            side = 1.0 if cy >= 0 else -1.0
            hz = E_Z[1] + 0.55 + 0.9 * rngp.uniform(0, 1)
            reach = math.sqrt(max(0.0, (E_R - 0.3) ** 2 - cx * cx))
            segs.append([(cx, cy, E_Z[1] + 0.45), (cx, cy, hz - 0.15), (cx, cy + side * 0.15, hz), (cx, side * max(reach, abs(cy) + 0.3), hz)])
        for b in range(0, len(segs), 140):
            objs = [L.tube_path(f"swp_{b}_{q}", sg, 0.038, M["pipe"], n=6) for q, sg in enumerate(segs[b:b + 140])]
            pipe_objs.append(L.join(objs, f"steam_pipes_{b}"))
        parts["pipes"] = pipe_objs
    rides = [lid_body] + pipe_objs
    # lower water pipes under OR
    if cut != "none":
        low_objs = []
        rngl = np.random.default_rng(8)
        segs = []
        for k in np.where(~rem & G["chan"])[0]:
            cx, cy = x[k], y[k]
            hz = -3.6 - 1.4 * rngl.uniform(0, 1)
            gx = round(cx / 2.0) * 2.0
            segs.append([(cx, cy, OR_Z[0]), (cx, cy, hz + 0.15), (cx + np.sign(gx - cx + 1e-6) * 0.1, cy, hz), (gx, cy, hz)])
        for b in range(0, len(segs), 140):
            objs = [L.tube_path(f"wp_{b}_{q}", sg, 0.028, M["pipe"], n=6) for q, sg in enumerate(segs[b:b + 140])]
            low_objs.append(L.join(objs, f"water_pipes_{b}"))
        hdr = [L.cyl(f"header_{gx}", (gx, 0.0 if cut == "half" else -6.5, -5.2), (gx, 6.5, -5.2), 0.16, M["steel_dark"], n=16)
               for gx in np.arange(-6.0, 6.01, 2.0)]
        low_objs.append(L.join(hdr, "distribution_headers"))
        parts["water_pipes"] = low_objs
    # ------------------------------------------------ floor plates and the hall (before the explosion only)
    if hall:
        pc = np.where(~rem)[0]
        parts["plates"] = [L.boxes("cap_plates", np.stack([x[pc], y[pc], np.full(len(pc), FLOOR_Z - 0.1)], 1), (0.24, 0.24, 0.2), M["plate"])]
        parts["deck"] = [ring("plate_deck", 0.0, 7.0, FLOOR_Z - 0.4, FLOOR_Z - 0.2, [M["steel_dark"], M["steel_cut"]], cut)]
        anchors["plates"] = (0.0, 0.5, FLOOR_Z)
        fl = []
        for cc, ss in keep_boxes((0, 0, FLOOR_Z - 0.4), (36.0, 28.0, 0.8), cut):
            fl.append(L.box("hall_floor", cc, ss, M["floor"]))
        floor = L.join(fl, "hall_floor")
        bo = floor.modifiers.new("hole", "BOOLEAN")
        hole = L.cyl("hole_cutter", (0, 0, FLOOR_Z - 1.0), (0, 0, FLOOR_Z + 0.2), 7.02, M["floor"], n=128)
        bo.object = hole
        bpy.context.view_layer.objects.active = floor
        bpy.ops.object.modifier_apply(modifier="hole")
        bpy.data.objects.remove(hole)
        parts["floor"] = [floor]
        if hall_walls if hall_walls is not None else (cut == "none"):
            W = []
            for c_, s_ in (((0, 14.5, 28.4), (38.0, 1.0, 32.0)), ((18.5, 0, 28.4), (1.0, 30.0, 32.0)), ((-18.5, 0, 28.4), (1.0, 30.0, 32.0)),
                           ((0, -14.5, 28.4), (38.0, 1.0, 32.0)), ((0, 0, 44.9), (38.0, 30.0, 1.0))):
                for cc, ss in keep_boxes(c_, s_, cut):
                    W.append(L.box("hall_wall", cc, ss, M["wall"]))
            parts["walls"] = [L.join(W, "hall_walls")]
            rails = [L.box(f"rail_{sx}", (sx * 17.6, 0, 33.0), (0.8, 29.0, 0.8), M["steel_dark"]) for sx in (-1, 1)]
            brk = [L.box(f"bracket_{sx}_{yy}", (sx * 17.8, yy, 32.2), (0.4, 0.6, 0.8), M["steel_dark"]) for sx in (-1, 1) for yy in (-10, 0, 10)]
            girders = [L.box(f"girder_{gy}", (0, gy, 34.1), (35.2, 0.9, 1.4), M["crane"]) for gy in (5.2, 7.4)]
            ends = [L.box(f"truck_{sx}", (sx * 17.2, 6.3, 33.6), (1.0, 3.6, 0.4), M["crane"]) for sx in (-1, 1)]
            trolley = L.box("trolley", (-3.0, 6.3, 35.2), (3.4, 3.6, 0.8), M["crane"])
            mach = L.cyl("refuelling_machine", (-3.0, 6.3, 34.8), (-3.0, 6.3, 22.0), 1.1, M["crane"], n=32)
            snout = L.cyl("machine_snout", (-3.0, 6.3, 22.0), (-3.0, 6.3, 19.5), 0.45, M["steel"], n=24)
            parts["crane"] = [L.join(rails + brk + girders + ends + [trolley, mach, snout], "crane")]
            lamps = []
            for lx in np.arange(-15, 15.1, 5.0):
                for ly in (-9.0, 0.0, 9.0):
                    if not removed(np.array([lx]), np.array([ly]), cut)[0]:
                        lamps.append(L.cyl(f"lamp_{lx}_{ly}", (lx, ly, 44.4), (lx, ly, 44.3), 0.35, M["lamp"], n=16))
            if lamps:
                parts["lamps"] = [L.join(lamps, "hall_lamps")]
    # ------------------------------------------------ lights from the core (blue water glow; red burning graphite)
    blue = None
    if glow_light and cut != "none":
        blue = L.light("core_light", "AREA", (0.0, -1.2, 3.5), (0.0, 5.0, 3.5), 0.0, "#5f9dff", size=11.0, shadow=False)
        blue.data.shape = "RECTANGLE"
        blue.data.size_y = 7.0
    redl = L.light("fire_light", "AREA", (0.0, 0.5, 3.0), (0.0, 0.5, 12.0), 0.0, "#ff5a1e", size=9.0, shadow=False)
    # ------------------------------------------------ steam, fragments, smoke
    steam_mat = L.puff_mat("steam_cloud", "#e9ecee", 0.6, "#ffd9b0", 0.0)
    smoke_mat = L.puff_mat("smoke", "#34312e", 0.6, "#ff6a24", 0.0)
    NJ, NC = 200, 240
    NS = NJ + NC
    steam_ob = L.sprite_mesh("steam_puffs", NS, steam_mat)
    NSM = 300
    smoke_ob = L.sprite_mesh("smoke_puffs", NSM, smoke_mat)
    parts["steam"] = [steam_ob]
    parts["smoke"] = [smoke_ob]
    rs = np.random.default_rng(5)
    # jets: where the tubes split, bottom first; column: out of the opened shaft and around the rising lid
    j_x, j_z, j_d = rs.uniform(-5.6, 5.6, NJ), rs.uniform(0.2, 7.0, NJ), rs.uniform(0, 1, NJ)
    j_dir = rs.normal(0, 1, (NJ, 3))
    c_r, c_a = np.sqrt(rs.uniform(0, 1, NC)) * 9.5, rs.uniform(0, 2 * math.pi, NC)
    c_t0 = rs.uniform(T1, T1 + 2.2, NC)
    c_v = rs.uniform(12, 26, NC)
    sm_seed = rs.uniform(0, 1, (NSM, 4))
    NF = 45
    frag_m = L.red_hot("fragments", "#3a2f28")
    frag = L.boxes("fuel_fragments", np.zeros((NF, 3)), np.stack([rs.uniform(0.06, 0.22, NF)] * 3, 1) * np.array([1.0, 0.8, 0.6]), frag_m)
    fbase = np.array([v.co[:] for v in frag.data.vertices]).reshape(NF, 8, 3)
    f_r, f_a = rs.uniform(8.6, 9.6, NF), rs.uniform(0, 2 * math.pi, NF)
    f_p0 = np.stack([f_r * np.cos(f_a), f_r * np.sin(f_a), rs.uniform(E_Z[0] + 0.2, E_Z[1], NF)], 1)
    f_v0 = np.stack([np.cos(f_a) * rs.uniform(0, 4, NF), np.sin(f_a) * rs.uniform(0, 4, NF), rs.uniform(16, 34, NF)], 1)
    f_t0 = rs.uniform(T1 + 0.05, T1 + 0.6, NF)
    f_ax = rs.normal(0, 1, (NF, 3))
    f_ax /= np.linalg.norm(f_ax, axis=1)[:, None]
    parts["fragments"] = [frag]
    free["fragments"] = "glowing fuel and graphite fragments carried up by the steam, in flight"
    embed["fragments"] = "in flight"
    state = {}

    def _anim(s, t):
        pw = trk["power"](s)
        for key in ("bias", "steam", "steam_low"):
            L.set_value(M["glow"], key, trk[key](s))
        L.set_value(M["glow"], "power", pw)
        L.set_value(M["glow"], "t", t)
        tb = (t - blast_t) if blasting else -1.0
        if blasting and hold_tb is not None:
            tb = min(tb, float(hold_tb))                              # the flash-forward freezes on this moment
        for n_, d in enumerate(rod_objs):
            dep = rod_depth(s, n_)
            if tb > 0.3:
                dep = min(dep, 2.4)                                       # jammed part-way in
            zd = DISP_Z0 - dep
            d["dp"].matrix_world = Matrix.Translation((0, 0, zd))
            d["lk"].matrix_world = Matrix.Translation((0, 0, zd + DISP_LEN))
            d["ab"].matrix_world = Matrix.Translation((0, 0, zd + DISP_LEN + LINK_LEN))
            wl = max(0.0, zd + 2.5)
            d["wt"].matrix_world = Matrix.Translation((0, 0, -2.5)) @ Matrix.Scale(max(1e-3, wl), 4, Vector((0, 0, 1)))
            d["wt"].hide_render = bool(wl < 1e-3)
        for o in inner:                                                   # the tubes, fuel and rods are shattered
            o.hide_render = bool(tb >= T2)
        if blue:
            blue.data.energy = 320.0 * min(pw, 8.0) * (1.0 - L.clamp01(tb / 1.2) if blasting else 1.0) * (tb < T2 or not blasting)
        fr = trk["fire"](s)
        L.set_value(M["hot"], "temp", 20.0 + 930.0 * fr if not (blasting and 0 <= tb - T2 < 6) else max(20.0 + 930.0 * fr, 640.0))
        L.set_value(M["hot"], "flick", 0.9 if (fr > 0 or blasting) else 0.0)
        L.set_value(M["hot"], "t", t)
        redl.data.energy = 3000.0 * fr
        state["sm"] = trk["smoke"](s)
        state["tb"] = tb
        if blasting:
            for o in rides:
                o.matrix_world = lid_M(tb)
            if thrown:
                place_thrown(tb - T2)
            # fragments
            u = tb - f_t0
            on = (u > 0) & (u < 5.0)
            p = L.gravity_arc(f_p0, f_v0, np.clip(u, 0, None), drag=0.15)
            R = _rot_mats(f_ax, 7.0 * np.clip(u, 0, None))
            V = np.einsum("nij,nkj->nki", R, fbase) + p[:, None, :]
            V[~on] = np.array([0.0, 0.0, -500.0])
            frag.data.vertices.foreach_set("co", V.reshape(-1).astype(np.float32))
            frag.data.update()
            L.set_value(frag_m, "temp", 900.0)
            L.set_value(frag_m, "flick", 0.6)
            L.set_value(frag_m, "t", t)
        else:
            frag.hide_render = True

    def _pc(s, t):
        tb = state.get("tb", -1.0)
        if blasting and -0.1 < tb < 9.0:
            # jets from the cut face, bursting bottom-up over 0.5 s
            age = tb - 0.5 * j_z / 7.0 - 0.06 * j_d
            on = age > 0
            a = np.clip(age, 0, None)
            jx = j_x + j_dir[:, 0] * 0.9 * np.sqrt(a)
            jy = -0.1 - (0.6 + np.abs(j_dir[:, 1])) * 2.2 * np.sqrt(a)
            jz = j_z + 2.5 * a + (a > 0.3) * 4.0 * (a - 0.3) ** 2
            js = (0.35 + 2.8 * np.sqrt(a)) * on
            jf = np.clip(1.15 - a / 2.6, 0, 1) * on
            # the column: out of the open shaft, deflected outward under the lid, decelerating
            ca = np.clip(tb - c_t0, 0, None)
            con = tb > c_t0
            rise = c_v / 0.6 * (1 - np.exp(-0.6 * ca))
            rad = c_r + (2.0 + 3.0 * (c_r > 7.5)) * np.sqrt(ca) * 2.2
            cx_ = rad * np.cos(c_a)
            cy_ = rad * np.sin(c_a)
            cz_ = E_Z[0] + 0.5 + rise
            cs = (1.0 + 3.2 * np.sqrt(ca)) * con
            cf = np.clip(1.25 - ca / 4.0, 0, 1) * con
            pos = np.concatenate([np.stack([jx, jy, jz], 1), np.stack([cx_, cy_, cz_], 1)])
            L.set_sprites(steam_ob, pos, np.concatenate([js, cs]), np.concatenate([jf, cf]), spin=np.arange(NS) * 2.3)
            steam_mat.node_tree.nodes["emit"].outputs[0].default_value = 0.35 * L.clamp01(1.0 - tb / 4.0)
        else:
            L.set_sprites(steam_ob, np.zeros((NS, 3)), np.zeros(NS), np.zeros(NS))
        sm = float(state.get("sm", 0.0))
        if sm > 0:
            ph = (t * 0.055 + sm_seed[:, 0]) % 1.0
            rad = 1.2 + 4.5 * ph
            px = (sm_seed[:, 1] - 0.5) * 9.0 + 3.0 * ph
            py = (sm_seed[:, 2] - 0.5) * 7.0 + 2.0
            pz = 2.0 + 48.0 * ph ** 0.85
            fade = sm * np.sin(np.pi * np.clip(ph * 1.1, 0, 1)) ** 0.6
            L.set_sprites(smoke_ob, np.stack([px, py, pz], 1), 2.0 * rad, fade, spin=sm_seed[:, 3] * 6.28 + t * 0.08)
            smoke_mat.node_tree.nodes["emit"].outputs[0].default_value = 1.2 * trk["fire"](s)
        else:
            L.set_sprites(smoke_ob, np.zeros((NSM, 3)), np.zeros(NSM), np.zeros(NSM))
    anim.append(_anim)
    anchors.update({"core": (0.0, -0.3, 3.5), "stack": (-3.0, -0.2, 5.5), "channel": (0.5, -0.1, 4.0),
                    "fuel": (0.25, -0.06, 2.0), "graphite": (-2.0, -0.12, 1.5), "tank_L": (8.7, 0.0, 3.0),
                    "plate_OR": (-4.0, 0.0, -1.5), "hall": (0.0, 0.0, FLOOR_Z + 2.0), "pipes": (-3.0, 0.2, 11.5)})
    if blasting and LAND is not None and wreck:
        anchors["lid"] = tuple(LAND @ Vector((0, -3.0, E_Z[1])))

    def _env():
        L.hide_studio()
        L.world_grad("#1b2026", "#060708", strength=0.45) if not blasting else L.world_grad("#10141a", "#040405", strength=0.3)
        if cut != "none":
            L.light("key_c", "AREA", (-22, -30, 30), (0, 0, 3), 14000 if not blasting else 7000, "#fff1e2", size=12)
            L.light("fill_c", "AREA", (25, -25, 6), (0, 0, 3), 6000 if not blasting else 2500, "#dce8ff", size=14)
            L.light("rim_c", "AREA", (0, 25, 35), (0, 0, 5), 12000 if not blasting else 6000, "#e8eef8", size=10)
        else:
            L.light("hall_key", "AREA", (0, 0, 43.5), (0, 0, 0), 30000, "#fff3dc", size=24)
            L.light("hall_fill", "AREA", (-12, -12, 30), (0, 0, 12), 5000, "#e6eef8", size=12)
        bpy.context.scene.view_settings.exposure = 0.0
    for k_ in ("absorbers", "links", "displacers", "rod_water"):
        free[k_] = "the rod hangs on its drive cable inside its channel (cable not modelled)"
    free.update({"tubes": "each tube runs through its column's bore, held by the lid and the lower plate",
                 "fuel": "fuel bundles hang inside their tubes from the channel heads", "glow": "the water inside each tube",
                 "steam": "steam (gas)", "smoke": "smoke (gas)", "water_pipes": "hung from the lower plate (hangers not modelled)"})
    if blasting:
        free["lid"] = "thrown by the steam explosion; at rest it leans on the shaft rim"
        free["pipes"] = "torn out with the lid, still welded to it"
    embed.update({"stack": "graphite columns stand on the lower plate inside the casing", "slice": "sliced columns stand side by side",
                  "tubes": "tubes pass through the graphite bores, the plates and the lid", "fuel": "fuel inside the tubes",
                  "glow": "water inside the tubes", "rod_water": "water inside the rod channel", "absorbers": "inside its channel",
                  "links": "inside its channel", "displacers": "inside its channel", "casing": "wraps the stack on the lower plate",
                  "plate_OR": "the stack and the tubes pass into the lower plate", "tank_L": "tank walls meet the plates",
                  "support": "carries the lower plate, stands on the vault floor", "vault": "concrete",
                  "shelf": "cast into the vault", "plates": "cap plates sit on the deck", "deck": "rests on the channel heads",
                  "floor": "floor slab cast onto the vault walls", "walls": "walls on the floor slab",
                  "lid": "the channel heads are welded into the lid's top plate", "pipes": "each pipe is welded onto its channel head",
                  "water_pipes": "welded to the channels and the headers", "crane": "wheels on rails, rails on brackets",
                  "lamps": "hung from the roof", "steam": "gas", "smoke": "gas"})
    return L.finish(parts, anchors, {}, anim, post_camera=[_pc], after=[_env], free=free, ground=["vault"], floor_z=None,
                    embed_ok=embed, self_group={"slice": "sliced columns side by side", "pipes": "a dense bundle of pipes",
                                                "water_pipes": "a dense bundle of pipes", "thrown": "a heap of broken blocks"},
                    clip=(0.05, 900.0))
