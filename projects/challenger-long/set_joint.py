"""Set "joint": a macro cutaway of one field joint of a booster (the right booster's aft joint, STS-51-L).

A sector 6 degrees wide of the joint ring, cut through the middle of one of the 177 pins (so the cut face shows the pin
in section).  Built at 10x scale: 1 scene metre = 100 mm of the real joint (so the gap and intersection checks, 1 cm and
2 cm in the scene, mean 1 mm and 2 mm of the real part).  Sizes from the Rogers report (vol. 1, ch. IV, figures of the
joint) and the NASA propulsion description: case wall 12.7 mm (0.5 in) of D6AC steel, O-rings 7.1 mm (0.280 in) Viton
in grooves in the clevis inner leg, pins 25 mm (1 in), joint rotation opening the O-ring gap by up to about 1 mm.

Local coordinates (real mm): u = outward from the inner surface of the steel case, z = up from the top of the clevis.
Scene: the booster's axis is the line x = -R_IN, y = 0; the joint sits at the origin; the cut face is the plane y = 0 and
the sector extends to y > 0 (a camera on the -Y side looks into the cut, outside on the right).  Up is +z.

Args (numbers or [[s, v], ...] tracks):
  design   "old" (1986: two O-rings, putty) or "new" (1988: capture lip, third O-ring, J-leg insulation, heater strip)
  gap      opening of the O-ring gap at the primary ring, true mm (0 at rest, about 1 at peak rotation)
  exag     how much the rotation is drawn exaggerated (1 = true scale)
  follow   how far each ring has sprung out to fill the gap (0 = stays squashed, 1 = fills it) - warm rubber 1, cold 0
  push     pressure pushing the primary ring down against the far side of its groove (0..1)
  gas      hot gas front along the leak path, 0 = none .. 1 = out through the outside of the joint
  erode    bite burned out of the primary ring (0..1); soot = black soot on the secondary ring and the gap (0..1)
  slag     the aluminium-oxide plug growing in the gap (0..1); slag_loose = the plug knocked loose (0..1)
  flame    the burn-through flame out of the joint (0..1)
  pressure glow of the burning propellant surface in the bore (0..1)
  cut      True: the cutaway as described; False: the outside of the joint only (no cut face visible from +Y)
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

K = 0.01                       # scene metres per real mm (10x model)
R_IN = 1842.0                  # inner radius of the steel case, mm (146 in outer diameter, 0.5 in wall)
A0, A1 = 0.0, 6.0              # sector, degrees (the cut face is at 0)
PIN_PITCH = 360.0 / 177
PIN_Z, PIN_R = -70.0, 12.7
Z_PRI, Z_SEC, Z_3RD = -22.0, -42.0, -20.0
GROOVE_W, GROOVE_FLOOR = 9.0, 8.7
INNER_FACE = 14.0              # outer face of the clevis inner leg
TANG_IN, TANG_OUT = 14.5, 27.0
OUTER_LEG_IN, OUTER_LEG_OUT = 27.5, 39.0
Z_TIP, Z_SLOT, Z_SHOULDER = -97.0, -100.0, 4.0
Z_LO, Z_HI = -260.0, 220.0     # where the cutaway ends below and above
U_BORE = -560.0                # the cut ends inside the propellant
RING_D = 7.1


def S(u, z):
    """(u, z) real mm -> (r, h) scene profile for the lathe about the booster axis."""
    return ((R_IN + u) * K, z * K)


def W(u, z, ang=0.0):
    """World position of the point (u, z) on the plane at angle ang (degrees)."""
    a = math.radians(ang)
    r = (R_IN + u) * K
    return (r * math.cos(a) - R_IN * K, r * math.sin(a), z * K)


def sweep(name, loop, mats, mat_of_edge=None, a0=A0, a1=A1, n=None, cap_mat=0, smooth=False):
    """Revolve a closed (u, z) loop (real mm) between angles a0..a1 about the booster axis, caps on both cut planes.
    mat_of_edge(i) gives the material index of the swept face of loop edge i -> i+1."""
    n = n or max(4, int(abs(a1 - a0) * 6))
    m = len(loop)
    V, F, MI = [], [], []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        ca, sa = math.cos(a), math.sin(a)
        for u, z in loop:
            r = (R_IN + u) * K
            V.append((r * ca - R_IN * K, r * sa, z * K))
    for i in range(n):
        for j in range(m):
            j2 = (j + 1) % m
            F.append((i * m + j, i * m + j2, (i + 1) * m + j2, (i + 1) * m + j))
            MI.append(mat_of_edge(j) if mat_of_edge else 0)
    F.append(tuple(range(m - 1, -1, -1)))
    MI.append(cap_mat)
    F.append(tuple(n * m + j for j in range(m)))
    MI.append(cap_mat)
    ob = L.mesh(name, V, F, mats, mat_index=MI)
    if smooth:
        for pg in ob.data.polygons:
            pg.use_smooth = len(pg.vertices) == 4
    return ob


def _fix_normals(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()


def pin_cyl(name, ang, z, r, u0, u1, mat, n=28):
    """A radial cylinder (a pin or a drilled hole) at angle ang."""
    a = math.radians(ang)
    d = Vector((math.cos(a), math.sin(a), 0.0))
    c0 = Vector((-R_IN * K, 0, 0)) + d * (R_IN + u0) * K + Vector((0, 0, z * K))
    c1 = Vector((-R_IN * K, 0, 0)) + d * (R_IN + u1) * K + Vector((0, 0, z * K))
    return L.cyl(name, c0, c1, r * K, mat, n=n)


def boolean_cut(ob, cutters):
    for k, c in enumerate(cutters):
        md = ob.modifiers.new(f"hole{k}", "BOOLEAN")
        md.operation = "DIFFERENCE"
        md.object = c
        try:
            md.solver = "EXACT"
        except Exception:
            pass
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    for c in cutters:
        bpy.data.objects.remove(c)


# ------------------------------------------------------------------------------------------------ materials
def mats():
    M = {}
    M["steel"] = L.metal("d6ac_steel", "#8d8f92", rough=0.34, var=0.05, scale=40.0)
    M["cut"] = L.metal("steel_cut", "#9a9da1", rough=0.42, var=0.05, scale=60.0, brushed=(1.0, 40.0, 1.0))
    M["cut2"] = L.metal("steel_cut_upper", "#8b8f94", rough=0.38, var=0.05, scale=60.0, brushed=(40.0, 1.0, 1.0))
    M["paint"] = L.paint("case_paint", "#e6e4dd", 0.55, 0.06, 20.0)
    M["pin"] = L.metal("pin_steel", "#9a9b9c", rough=0.28, var=0.04, scale=80.0)
    m, p = L.principled("viton", "#16161a", 0.0, 0.48, **{"Coat Weight": 0.15, "Coat Roughness": 0.35})
    nt = m.node_tree
    L._value(nt, "soot", 0.0, -1100, -600)
    L._value(nt, "char", 0.0, -1100, -700)
    M["viton"] = m
    M["viton2"] = L.principled("viton_secondary", "#16161a", 0.0, 0.48, **{"Coat Weight": 0.15, "Coat Roughness": 0.35})[0]
    M["viton3"] = L.principled("viton_third", "#16161a", 0.0, 0.48, **{"Coat Weight": 0.15, "Coat Roughness": 0.35})[0]
    m, p = L.principled("insulation", "#3a3d36", 0.0, 0.8)
    nt = m.node_tree
    vec = L._coords(nt, (60, 60, 60))
    nz = L._noise(nt, vec, 1.0, 6.0, 0.6)
    nt.links.new(L._bump(nt, nz.outputs["Fac"], 0.12, 0.002), p.inputs["Normal"])
    M["insul"] = m
    # zinc chromate putty: a soft yellow-ochre clay, finger-worked surface
    m, p = L.principled("putty", "#b99a3c", 0.0, 0.72)
    nt = m.node_tree
    vec = L._coords(nt, (40, 40, 40))
    nz = L._noise(nt, vec, 1.0, 5.0, 0.7)
    nt.links.new(L._bump(nt, nz.outputs["Fac"], 0.3, 0.004), p.inputs["Normal"])
    M["putty"] = m
    # PBAN propellant: a rubbery grey-tan solid (ammonium perchlorate + aluminium powder in a rubber binder)
    m, p = L.principled("propellant", "#6f675d", 0.0, 0.82)
    nt = m.node_tree
    vec = L._coords(nt, (20, 20, 20))
    nz = L._noise(nt, vec, 4.0, 8.0, 0.75)
    nt.links.new(L._maprange(nt, nz.outputs["Fac"], 0.0, 1.0, fa=0.35, fb=0.7), p.inputs["Roughness"])
    nt.links.new(L._bump(nt, nz.outputs["Fac"], 0.25, 0.003), p.inputs["Normal"])
    M["prop"] = m
    M["burn"] = L.emit("bore_burn", "#ffb24a", 0.0)
    m, p = L.principled("slag", "#d9d6cc", 0.0, 0.18, **{"Transmission Weight": 0.35, "Coat Weight": 0.6, "Emission Color": L.hexlin("#ff8a30")})
    L._value(m.node_tree, "hot", 0.0, -1100, -600)
    M["slag"] = m
    M["heater"] = L.principled("heater", "#2a2622", 0.0, 0.6)[0]
    M["cable"] = L.principled("cable", "#111111", 0.0, 0.45)[0]
    M["gas"] = L.puff_mat("hot_gas", "#ffcf8a", 0.9, "#ff9a3a", 6.0, soft=1.2)
    M["smoke"] = L.puff_mat("joint_smoke_m", "#2c2a28", 0.85, "#000000", 0.0, soft=1.4)
    M["fire"] = L.puff_mat("joint_fire", "#ffe2a8", 0.9, "#ff8c2a", 14.0, soft=1.0)
    return M


def set_rubber(m, soot, char=0.0):
    """Darken and roughen the rubber with soot (matte black) and char (brown-black, cracked)."""
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    base = np.array([0.0085, 0.0085, 0.0105])
    sootc = np.array([0.004, 0.0035, 0.003])
    charc = np.array([0.02, 0.009, 0.004])
    c = base * (1 - soot) + sootc * soot
    c = c * (1 - char) + charc * char
    p.inputs["Base Color"].default_value = (*c, 1.0)
    p.inputs["Roughness"].default_value = 0.48 + 0.45 * max(soot, char)
    try:
        p.inputs["Coat Weight"].default_value = 0.15 * (1 - max(soot, char))
    except Exception:
        pass


# ------------------------------------------------------------------------------------------------ profiles
def clevis_loop(design):
    """The lower segment's case wall ending in the clevis (inner leg with the two O-ring grooves, slot, outer leg)."""
    g = GROOVE_W / 2
    pts = [(0.0, Z_LO), (12.7, Z_LO), (12.7, -170.0), (OUTER_LEG_OUT, -128.0), (OUTER_LEG_OUT, 0.0),
           (OUTER_LEG_IN, 0.0), (OUTER_LEG_IN, Z_SLOT), (INNER_FACE, Z_SLOT)]
    # inner leg outer face, going up, with the two grooves
    for zc in (Z_SEC, Z_PRI):
        pts += [(INNER_FACE, zc - g), (GROOVE_FLOOR, zc - g), (GROOVE_FLOOR, zc + g), (INNER_FACE, zc + g)]
    pts += [(INNER_FACE, 0.0)]
    if design == "new":
        pts += [(0.0, 0.0)]          # same leg; the capture lip wraps its inner face (tang_loop)
    else:
        pts += [(0.0, 0.0)]
    return pts


def tang_loop(design):
    """The upper segment's case wall, its thickened shoulder and the tang reaching down into the clevis slot.
    design "new": the capture lip hangs down inside the clevis inner leg."""
    pts = [(0.0, Z_HI), (0.0, Z_SHOULDER + 60.0)]
    if design == "new":
        pts += [(-11.0, Z_SHOULDER + 40.0), (-11.0, -48.0), (-1.0, -48.0)]
        # groove for the third O-ring in the capture lip's outer face (facing the inner leg)
        pts += [(-1.0, Z_3RD - 4.5), (-6.4, Z_3RD - 4.5), (-6.4, Z_3RD + 4.5), (-1.0, Z_3RD + 4.5), (-1.0, Z_SHOULDER)]
    else:
        pts += [(0.0, Z_SHOULDER)]
    pts += [(TANG_IN, Z_SHOULDER), (TANG_IN, Z_TIP + 3.0), (TANG_IN + 3.0, Z_TIP), (TANG_OUT - 3.0, Z_TIP), (TANG_OUT, Z_TIP + 3.0),
            (TANG_OUT, Z_SHOULDER), (OUTER_LEG_OUT, Z_SHOULDER), (OUTER_LEG_OUT, Z_SHOULDER + 28.0), (12.7, Z_SHOULDER + 75.0),
            (12.7, Z_HI)]
    return pts


def ring_profile(uc, zc, au, az, n=28, bite=0.0, extrude=0.0):
    """O-ring section: an ellipse (semi-axes au radial, az vertical) centred (uc, zc).  bite: a burned-away notch on the
    upper outer side (where the hot gas hits); extrude: the bottom outer corner pushed into the gap below."""
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        du, dz = math.cos(a), math.sin(a)
        rr = 1.0
        # notch centred at 45 deg (up and out): the gas jet arrives there
        d = math.atan2(math.sin(a - math.radians(50)), math.cos(a - math.radians(50)))
        rr -= bite * 0.55 * math.exp(-(d / 0.55) ** 2)
        u = uc + au * du * rr
        z = zc + az * dz * rr
        d2 = math.atan2(math.sin(a + math.radians(35)), math.cos(a + math.radians(35)))
        u += extrude * 0.9 * math.exp(-(d2 / 0.5) ** 2)
        pts.append((u, z))
    return pts


# ------------------------------------------------------------------------------------------------ build
def build(design="old", gap=0.0, exag=1.0, follow=1.0, follow2=None, push=0.0, gas=0.0, erode=0.0, soot=0.0, slag=0.0,
          slag_loose=0.0, flame=0.0, pressure=0.0, cut=True, heater_on=0.0, **_):
    M = mats()
    parts, anchors, free, embed = {}, {}, {}, {}
    gapf, exf = L.track(gap), L.track(exag, 1.0)
    folf = L.track(follow, 1.0)
    fol2f = L.track(follow2, 1.0) if follow2 is not None else folf
    pushf, gasf, erf, sootf = L.track(push), L.track(gas), L.track(erode), L.track(soot)
    slagf, loosef, flamef, presf = L.track(slag), L.track(slag_loose), L.track(flame), L.track(pressure)
    heatf = L.track(heater_on)

    steel_mats = [M["steel"], M["cut"], M["paint"]]

    OUTER = {(12.7, Z_LO), (12.7, -170.0), (OUTER_LEG_OUT, -128.0), (OUTER_LEG_OUT, 0.0), (OUTER_LEG_OUT, Z_SHOULDER),
             (OUTER_LEG_OUT, Z_SHOULDER + 28.0), (12.7, Z_SHOULDER + 75.0), (12.7, Z_HI)}

    def mat_edge(loop):
        def f(j):
            p0, p1 = tuple(map(float, loop[j])), tuple(map(float, loop[(j + 1) % len(loop)]))
            if p0[1] == p1[1] and p0[1] in (Z_LO, Z_HI):
                return 1                                   # where the cutaway ends: machined section
            return 2 if (p0 in OUTER and p1 in OUTER) else 0
        return f

    cl = clevis_loop(design)
    clevis = sweep("clevis", cl, steel_mats, mat_edge(cl), cap_mat=1)
    tl = tang_loop(design)
    tang = sweep("tang", tl, [M["steel"], M["cut2"], M["paint"]], mat_edge(tl), cap_mat=1)
    pin_angles = [0.0, PIN_PITCH, 2 * PIN_PITCH]
    cut_c = [pin_cyl(f"hole_c{k}", a, PIN_Z, PIN_R + 0.15, 4.0, OUTER_LEG_OUT + 5, M["steel"]) for k, a in enumerate(pin_angles)]
    boolean_cut(clevis, cut_c)
    cut_t = [pin_cyl(f"hole_t{k}", a, PIN_Z, PIN_R + 1.6, TANG_IN - 3, TANG_OUT + 3, M["steel"]) for k, a in enumerate(pin_angles)]
    boolean_cut(tang, cut_t)
    _fix_normals(clevis)
    _fix_normals(tang)
    parts["clevis"] = [clevis]
    parts["tang"] = [tang]
    # pins: the one on the cut plane is cut in half with it
    pins = []
    for k, a in enumerate(pin_angles):
        if k == 0:
            pins.append(sweep_pin_half("pin0", M))
        else:
            pins.append(pin_cyl(f"pin{k}", a, PIN_Z, PIN_R, 4.2, OUTER_LEG_OUT - 0.3, M["pin"]))
    parts["pins"] = pins
    # pin retainer band over the pin heads
    band = sweep("retainer_band", [(OUTER_LEG_OUT, PIN_Z - 16), (OUTER_LEG_OUT + 2.4, PIN_Z - 16), (OUTER_LEG_OUT + 2.4, PIN_Z + 16),
                                   (OUTER_LEG_OUT, PIN_Z + 16)], [M["steel"], M["cut"]], cap_mat=1)
    parts["band"] = [band]
    embed["band"] = "the retainer band is strapped tight on the clevis"
    # insulation, putty, propellant
    if design == "new":
        lo_ins = [(-38, Z_LO), (0, Z_LO), (0, -48 - 2), (-11.0, -50.0), (-11.0, -1.0), (-38, -1.0)]
        up_ins = [(-38, Z_SHOULDER + 1.0), (-11.0, Z_SHOULDER + 1.0), (-11.0, Z_SHOULDER + 40.0), (0, Z_SHOULDER + 60.0), (0, Z_HI), (-38, Z_HI)]
        jleg = [(-38, -1.0), (-11.2, -1.0), (-11.2, Z_SHOULDER + 1.0), (-38, Z_SHOULDER + 1.0)]
    else:
        lo_ins = [(-38, Z_LO), (0, Z_LO), (0, -0.0), (-38, -0.0)]
        up_ins = [(-38, Z_SHOULDER), (0, Z_SHOULDER), (0, Z_HI), (-38, Z_HI)]
        jleg = None
    ins_lo = sweep("insul_lo", lo_ins, [M["insul"]])
    ins_up = sweep("insul_up", up_ins, [M["insul"]])
    parts["insul_lo"] = [ins_lo]
    parts["insul_up"] = [ins_up]
    embed["insul_lo"] = "insulation is bonded to the inside of the case"
    embed["insul_up"] = "insulation is bonded to the inside of the case"
    if jleg:
        jl = sweep("j_leg", jleg, [M["insul"]])
        parts["j_leg"] = [jl]
        embed["j_leg"] = "the J-leg is part of the bonded insulation, pressed shut"
    else:
        # zinc chromate putty packed into the slit between the two insulation faces and the top of the clevis
        pl = [(-46, -14.0), (-38, -2.0), (-38, 0.0), (0.0, 0.0), (INNER_FACE, 0.0), (INNER_FACE + 0.4, 1.0),
              (INNER_FACE + 0.4, Z_SHOULDER), (0, Z_SHOULDER), (-38, Z_SHOULDER), (-38, Z_SHOULDER + 2.0), (-46, 18.0), (-60, 4.0)]
        pt = sweep("putty", pl, [M["putty"]], smooth=True)
        parts["putty"] = [pt]
        embed["putty"] = "putty is pressed into the slit between the parts"
    prop_lo = sweep("prop_lo", [(U_BORE, Z_LO), (-38, Z_LO), (-38, -2.0), (-46, -14.0), (-120, -22.0), (U_BORE, -30.0)],
                    [M["prop"]])
    prop_up = sweep("prop_up", [(U_BORE, 40.0), (-120, 30.0), (-46, 18.0), (-38, Z_SHOULDER + 2.0), (-38, Z_HI), (U_BORE, Z_HI)],
                    [M["prop"]])
    parts["prop_lo"] = [prop_lo]
    parts["prop_up"] = [prop_up]
    embed["prop_lo"] = "propellant is cast against the insulation"
    embed["prop_up"] = "propellant is cast against the insulation"
    # the burning surfaces inside the slot between the grains (lit when the booster burns)
    burn = sweep("bore_burn", [(U_BORE + 2, 39.0), (-120, 29.0), (-50, 17.0), (-50, -13.0), (-120, -21.0), (U_BORE + 2, -29.0)],
                 [M["burn"]], a0=A0 + 0.05, a1=A1 - 0.05)
    burn.hide_render = True
    parts["burn"] = [burn]
    free["burn"] = "glow of the burning slot (light, not a part)"
    # O-rings
    rings = {}
    zs = [("primary", Z_PRI, M["viton"]), ("secondary", Z_SEC, M["viton2"])]
    if design == "new":
        zs.append(("third", Z_3RD, M["viton3"]))
    au0 = (TANG_IN - GROOVE_FLOOR) / 2

    def ring_shape(name, gap_here, fol, pu, bite):
        if name == "third":
            # sits in the capture lip's groove (floor at u = -6.4), sealing against the inner leg's inner face u = 0
            au = (6.4 - 0.0) / 2
            az = (RING_D / 2) ** 2 / au
            return ring_profile(-6.4 + au, Z_3RD, au, min(az, 4.4), bite=0.0)
        zc = Z_PRI if name == "primary" else Z_SEC
        h = (TANG_IN + gap_here - GROOVE_FLOOR) * fol + (TANG_IN - GROOVE_FLOOR) * (1 - fol)
        au = min(RING_D / 2, h / 2)
        az = min(GROOVE_W / 2 - 0.05, (RING_D / 2) ** 2 / au)
        zc_ = zc - pu * (GROOVE_W / 2 - az)
        return ring_profile(GROOVE_FLOOR + au, zc_, au, az, bite=bite, extrude=pu * 0.6 * min(1.0, gap_here))

    for name, zc, mat in zs:
        loop = ring_shape(name, 0.0, 1.0, 0.0, 0.0)
        ob = sweep("oring_" + name, loop, [mat], smooth=True, n=48)
        rings[name] = ob
        parts["oring_" + name] = [ob]
        embed["oring_" + name] = "the O-ring is squeezed into its groove (that is how it seals)"
    # slag plug (aluminium oxide): glassy lumps jammed in the slit above the primary ring
    rng = np.random.default_rng(7)
    lumps = []
    for i in range(14):                                    # glassy lumps packed into the burned slit (z 0..4 mm)
        a = A1 * (0.02 + 0.9 * rng.uniform())
        if i < 6:
            a = 0.25 + 0.1 * i                            # several right at the cut face, so the plug reads in section
        u = rng.uniform(-26.0, 12.0)
        z = rng.uniform(1.2, 2.8)
        p = W(u, z, a)
        ob = L.uv_sphere(f"slag{i}", p, 1.0, M["slag"], seg=14, rings=7)
        ob.scale = (rng.uniform(3.0, 5.5) * K, rng.uniform(2.5, 4.0) * K, rng.uniform(1.4, 1.9) * K)
        ob.rotation_euler = (0.0, 0.0, rng.uniform(0, math.pi))
        ob["base"] = p
        lumps.append(ob)
    film = sweep("slag_film", [(INNER_FACE + 0.05, -16.0), (INNER_FACE + 0.45, -16.0), (INNER_FACE + 0.45, 0.5), (INNER_FACE + 0.05, 0.5)],
                 [M["slag"]], smooth=True)
    film["base"] = (0.0, 0.0, 0.0)
    lumps.append(film)
    parts["slag"] = lumps
    embed["slag"] = "the plug fills the slit where the putty burned away and jams the gap"
    # heater strip (redesign): a rubber-covered heating band around the outside of the joint, with its cable
    if design == "new":
        ht = sweep("heater", [(OUTER_LEG_OUT + 0.0, -50.0), (OUTER_LEG_OUT + 4.0, -50.0), (OUTER_LEG_OUT + 4.0, -2.0), (OUTER_LEG_OUT, -2.0)],
                   [M["heater"]], smooth=True)
        parts["heater"] = [ht]
        embed["heater"] = "the heater is bonded to the outside of the case"
        p0 = W(OUTER_LEG_OUT + 5.5, -26.0, 1.0)
        p1 = W(OUTER_LEG_OUT + 5.5, -26.0, 5.0)
        cb = L.tube_path("heater_cable", [p0, p1], 1.6 * K, M["cable"])
        parts["cable"] = [cb]
        embed["cable"] = "cable lies on the heater"
    # gas, smoke and fire sprites
    NG = 90
    gas_ob = L.sprite_mesh("hot_gas", NG, M["gas"])
    smoke_ob = L.sprite_mesh("joint_smoke", 40, M["smoke"])
    fire_ob = L.sprite_mesh("joint_fire", 60, M["fire"])
    parts["gas"] = [gas_ob, smoke_ob, fire_ob]
    free["gas"] = "hot gas, smoke and flame (gas)"
    # leak path (real mm, on the cut plane): bore slot -> putty -> down the O-ring gap -> past the pin -> up the outer gap -> out
    path_uz = [(-400, 6.0), (-120, 4.0), (-50, 2.0), (-38, 2.0), (0.0, 2.0), (INNER_FACE + 0.2, 1.0), (INNER_FACE + 0.3, -12.0),
               (INNER_FACE + 0.3, Z_PRI), (INNER_FACE + 0.3, Z_SEC), (INNER_FACE + 0.3, -58.0), (20.0, -60.0),
               (TANG_OUT + 0.25, -58.0), (TANG_OUT + 0.25, -20.0), (TANG_OUT + 0.25, Z_SHOULDER - 1.0), (OUTER_LEG_OUT, 2.0),
               (OUTER_LEG_OUT + 30.0, 6.0)]
    P = np.array(path_uz, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1) * np.where(P[:-1, 0] < -40, 0.12, 1.0)   # the bore part counts less
    cum = np.concatenate([[0], np.cumsum(seg)])
    # where the stages sit along the path (fractions), for the shots: primary ring, secondary ring, outside
    f_pri = cum[7] / cum[-1]
    f_sec = cum[8] / cum[-1]
    anchors.update({"primary": W(11.0, Z_PRI, 0), "secondary": W(11.0, Z_SEC, 0), "pin": W(20.0, PIN_Z, 0),
                    "tang": W(20.0, -30.0, 0), "clevis": W(33.0, -100.0, 0), "putty": W(-20.0, 2.0, 0),
                    "insulation": W(-20.0, 60.0, 0), "propellant": W(-250.0, -120.0, 0), "gap": W(INNER_FACE, -10.0, 0),
                    "outside": W(OUTER_LEG_OUT + 10, 2.0, 0), "joint": W(14.0, -40.0, 0), "third": W(-3.2, Z_3RD, 0),
                    "lip": W(-6.0, -40.0, 0), "heater": W(OUTER_LEG_OUT + 4.0, -26.0, 1.0), "slag": W(7.0, -6.0, 0),
                    "f_pri": (f_pri, 0, 0), "f_sec": (f_sec, 0, 0)})

    def along(f):
        """Point (u, z) at fraction f of the leak path."""
        d = np.clip(f, 0, 1) * cum[-1]
        i = int(np.clip(np.searchsorted(cum, d) - 1, 0, len(seg) - 1))
        w = (d - cum[i]) / max(seg[i], 1e-9)
        return P[i] * (1 - w) + P[i + 1] * w

    # vertex bases for the animated parts
    base = {}
    for ob in (tang, ins_up, prop_up, band) + tuple(parts.get("putty", [])) + tuple(parts.get("j_leg", [])) + tuple(parts.get("heater", [])):
        co = np.zeros(len(ob.data.vertices) * 3)
        ob.data.vertices.foreach_get("co", co)
        base[ob.name] = co.reshape(-1, 3)
    ring_n = {k: len(v.data.vertices) for k, v in rings.items()}
    gas_seed = np.random.default_rng(5).uniform(0, 1, (NG, 4))
    sm_seed = np.random.default_rng(9).uniform(0, 1, (40, 4))
    fi_seed = np.random.default_rng(13).uniform(0, 1, (60, 4))
    state = {}
    scale0 = {ob.name: tuple(ob.scale) for ob in lumps}

    def radial(co, du_mm):
        """Move vertices outward by du_mm (per vertex) along the radius from the booster axis."""
        x = co[:, 0] + R_IN * K
        y = co[:, 1]
        r = np.hypot(x, y)
        f = (r + du_mm * K) / np.maximum(r, 1e-9)
        out = co.copy()
        out[:, 0] = x * f - R_IN * K
        out[:, 1] = y * f
        return out

    def delta_u(z_mm, d):
        """Outward displacement of the upper segment at height z: the tang pivots at its tip, the rest moves out by d."""
        return d * np.clip((z_mm - Z_TIP) / (Z_SHOULDER - Z_TIP), 0.0, 1.0)

    def anim(s, t):
        g = max(0.0, gapf(s)) * exf(s)
        d = g / ((Z_PRI - Z_TIP) / (Z_SHOULDER - Z_TIP))
        state["d"] = d
        for ob in (tang, ins_up, prop_up):
            co = base[ob.name]
            ob.data.vertices.foreach_set("co", radial(co, delta_u(co[:, 2] / K, d)).astype(np.float32).ravel())
            ob.data.update()
        if "putty" in parts:
            ob = parts["putty"][0]
            co = base[ob.name]
            ob.data.vertices.foreach_set("co", radial(co, delta_u(co[:, 2] / K, d) * (co[:, 2] / K > 0.5)).astype(np.float32).ravel())
            ob.data.update()
        if "j_leg" in parts:
            ob = parts["j_leg"][0]
            co = base[ob.name]
            ob.data.vertices.foreach_set("co", radial(co, delta_u(co[:, 2] / K, d) * (co[:, 2] / K > 0.5)).astype(np.float32).ravel())
            ob.data.update()
        # rings
        pu = pushf(s)
        for name, ob in rings.items():
            if name == "third":
                continue
            zc = Z_PRI if name == "primary" else Z_SEC
            gh = float(delta_u(np.array([zc]), d)[0])
            fol = folf(s) if name == "primary" else fol2f(s)
            loop = ring_shape(name, gh, fol, pu if name == "primary" else pu * 0.6,
                              erf(s) if name == "primary" else 0.0)
            n_ = len(loop)
            nseg = ring_n[name] // n_ - 1
            V = []
            for i in range(nseg + 1):
                a = math.radians(A0 + (A1 - A0) * i / nseg)
                ca, sa = math.cos(a), math.sin(a)
                for u, z in loop:
                    r = (R_IN + u) * K
                    V.append((r * ca - R_IN * K, r * sa, z * K))
            ob.data.vertices.foreach_set("co", np.array(V, np.float32).ravel())
            ob.data.update()
        set_rubber(M["viton"], 0.6 * sootf(s), erf(s))
        set_rubber(M["viton2"], sootf(s))
        # slag
        sl, lo = slagf(s), loosef(s)
        for i, ob in enumerate(lumps):
            k_ = L.clamp01(sl * 1.6 - (i % 5) * 0.12) if ob.name != "slag_film" else L.clamp01(sl * 1.4 - 0.3)
            ob.hide_render = k_ <= 0.01
            b = Vector(ob["base"])
            # knocked loose: the lumps crack apart and are blown outward and down the gap
            ob.location = b + Vector((lo * (0.03 + 0.02 * (i % 3)), 0.0, -lo * (0.08 + 0.03 * (i % 4))))
            if ob.name == "slag_film":
                ob.scale = (1.0, 1.0, 1.0)
                ob.location = Vector((lo * 0.03, 0.0, -lo * 0.12))
                continue
            ob.scale = tuple(max(1e-4, v * (0.35 + 0.65 * k_)) for v in scale0[ob.name])
        hot = 1.0 - L.clamp01((sl - 0.6) / 0.4) * 0.85
        L.set_value(M["slag"], "hot", hot)
        sp = next(n for n in M["slag"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        sp.inputs["Emission Strength"].default_value = 3.0 * hot * L.clamp01(sl * 3)
        pr = presf(s)
        burn.hide_render = pr <= 0.01
        M["burn"].node_tree.nodes["Emission"].inputs["Strength"].default_value = 2.2 * pr * (0.9 + 0.1 * math.sin(t * 37.0))
        # band/heater stay with the clevis (no change)

    def post(s, t):
        f = gasf(s)
        fl = flamef(s)
        d = state.get("d", 0.0)
        # hot gas: glowing sprites streaming along the leak path up to the front f, thin in the gap
        if f > 0:
            k = gas_seed[:, 0]
            ff = (k * 1.0 + (t * 0.8 + gas_seed[:, 1]) % 1.0 * 0.0)
            pos_f = (gas_seed[:, 0] + t * 0.9) % 1.0 * f
            pts = []
            sz = []
            fd = []
            for i in range(NG):
                u, z = along(pos_f[i])
                if INNER_FACE < u < OUTER_LEG_OUT and z < Z_SHOULDER:
                    u += float(delta_u(np.array([z]), d)[0]) * (0.5 if u < 20 else 1.0)
                a = 0.0
                p = np.array(W(u, z, a)) - np.array([0, 0.004 + 0.01 * gas_seed[i, 3], 0])
                pts.append(p)
                wide = 1.0 if u < -40 else 0.35
                sz.append((0.02 + 0.03 * gas_seed[i, 3]) * (1.0 if u < -40 else 0.6) * (1 + 1.5 * fl))
                fd.append(0.9 * min(1.0, (f - pos_f[i]) * 20 + 0.3))
            L.set_sprites(gas_ob, np.array(pts), np.array(sz), np.array(fd), spin=gas_seed[:, 1] * 6.28)
        else:
            L.set_sprites(gas_ob, np.zeros((NG, 3)), np.zeros(NG), np.zeros(NG))
        # smoke out of the joint once the gas gets out (f > 0.97): puffs leaving the outside
        if f > 0.96 and fl < 0.5:
            age = (t * 0.7 + sm_seed[:, 0]) % 1.0
            pos = [np.array(W(OUTER_LEG_OUT + 10 + 180 * a_ * (0.5 + sm_seed[i, 1]), 6 + 60 * a_ * sm_seed[i, 2], 0.5 + 4 * sm_seed[i, 3]))
                   for i, a_ in enumerate(age)]
            L.set_sprites(smoke_ob, np.array(pos), 0.12 + 0.9 * age, (1 - age) * 0.8 * L.clamp01((f - 0.96) * 25))
        else:
            L.set_sprites(smoke_ob, np.zeros((40, 3)), np.zeros(40), np.zeros(40))
        if fl > 0:
            age = (t * 1.6 + fi_seed[:, 0]) % 1.0
            pos = [np.array(W(OUTER_LEG_OUT + 5 + 420 * fl * a_ * (0.6 + 0.4 * fi_seed[i, 1]), 2 + 30 * a_ * (fi_seed[i, 2] - 0.3),
                              0.3 + 5.0 * fi_seed[i, 3])) for i, a_ in enumerate(age)]
            L.set_sprites(fire_ob, np.array(pos), (0.15 + 1.0 * age) * (0.4 + 0.6 * fl), (1 - age ** 2) * fl)
        else:
            L.set_sprites(fire_ob, np.zeros((60, 3)), np.zeros(60), np.zeros(60))

    def env():
        L.hide_studio()
        L.world_grad("#15181c", "#08090a", strength=0.6)
        # a big soft box behind and above the camera: the machined section faces it and shows its real steel sheen
        L.light("softbox", "AREA", (0.6, -7.0, 2.5), (0.0, 0.0, -0.4), 380, "#fff6ec", size=5.0)
        L.light("key", "AREA", (4.0, -3.0, 3.5), (0.0, 0.0, -0.4), 260, "#fff3e6", size=2.5)
        L.light("fill", "AREA", (-4.5, -3.0, 0.5), (0.0, 0.0, -0.4), 90, "#dce8f5", size=3.0)
        L.light("rim", "AREA", (2.0, 4.0, 3.0), (0.0, 0.0, 0.0), 500, "#cfe0ff", size=2.0)
        L.light("glow", "POINT", (-2.0, -0.6, 0.05), (0, 0, 0), 0.0, "#ffa040", size=0.5)

    def glow(s, t):
        lo = bpy.data.objects.get("glow")
        if lo:
            lo.data.energy = 60.0 * max(presf(s), gasf(s) * 0.5) + 400.0 * flamef(s)

    parts_all = parts
    self_group = {"slag": "lumps fused into one plug"}
    embed.update({"pins": "each pin sits in its drilled hole", "clevis": "pins pass through the clevis",
                  "tang": "the tang sits in the clevis slot; pins pass through it", "burn": "glow surface on the propellant",
                  "gas": "gas fills the gap"})
    return L.finish(parts_all, anchors=anchors, animate=[anim, glow], post_camera=[post], free=free,
                    ground=["clevis"], floor_z=None, embed_ok=embed, self_group=self_group, clip=(0.02, 200.0),
                    after=[env])


def sweep_pin_half(name, M):
    """The pin on the cut plane, cut in half lengthwise (the half on the +Y side)."""
    V, F, MI = [], [], []
    n = 24
    for i in range(n + 1):
        a = math.pi * i / n                           # y = r sin(a) >= 0
        for j, u in enumerate((4.2, OUTER_LEG_OUT - 0.3)):
            V.append(((R_IN + u) * K - R_IN * K, PIN_R * K * math.sin(a), PIN_Z * K + PIN_R * K * math.cos(a)))
    for i in range(n):
        F.append((2 * i, 2 * (i + 1), 2 * (i + 1) + 1, 2 * i + 1))
        MI.append(0)
    F.append(tuple(2 * i for i in range(n + 1)))          # the cut face (y = 0 plane) at the end caps
    MI.append(1)
    F.append(tuple(2 * i + 1 for i in range(n, -1, -1)))
    MI.append(1)
    F.append((0, 1, 2 * n + 1, 2 * n))                    # the flat face on the cut plane
    MI.append(1)
    ob = L.mesh(name, V, F, [M["pin"], M["cut"]], mat_index=MI)
    _fix_normals(ob)
    for pg in ob.data.polygons:
        pg.use_smooth = pg.material_index == 0
    return ob
