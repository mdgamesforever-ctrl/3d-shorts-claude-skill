"""Set "tank": Apollo service-module cryogenic oxygen tank no. 2, true size, on a lab stand (or inside the oxygen shelf).

Geometry (metres; centre of the sphere at the origin, Z up):
  inner pressure vessel  Inconel 718 sphere, outer radius 0.320 (25 in bore), wall shown 3 mm
  insulation             multilayer foil in the vacuum annulus, 0.322-0.331
  vacuum jacket          thin metal sphere, outer radius 0.335 (26.4 in across), with an equatorial girth ring
  penetration neck       on top: closeout cap, electrical conduit, fill line and vent line
  quantity probe         vertical capacitance probe on the axis; the fill tube enters its top through loose sleeves
  heater / fan assembly  vertical tube beside the probe: fan motor at each end (1800 rpm), two helical nichrome heaters,
                         two thermostatic switches near the top (opened at 80 F)
  wires                  Teflon-insulated leads from the conduit to the fans, heaters and switches
  liquid oxygen          pale blue, filled to "lox" (fraction of the height)
Cut: "none" | "quarter" (a 100 deg wedge open toward -Y) | "half" (the y < 0 half removed: the cut plane faces -Y).
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

R_IV, R_IVI = 0.320, 0.317            # inner vessel outer / inner
R_MLI0, R_MLI1 = 0.3215, 0.3305       # insulation
R_J, R_JI = 0.335, 0.332              # vacuum jacket
NECK_R = 0.046
HX = 0.075                            # heater tube x offset
HZ0, HZ1 = -0.262, 0.258              # heater tube ends
PROBE_R = 0.013
FLOOR_Z = -0.62

CUTS = {"none": None, "quarter": (220.0, 320.0), "half": (180.0, 360.0)}


def sweeps(cut):
    """-> list of (a0, a1) angle ranges to build (the removed range left out)."""
    c = CUTS.get(cut or "none")
    if not c:
        return [(0.0, 360.0)]
    a, b = c
    return [(b - 360.0, a)] if b - a < 360 else []


def mats():
    M = {}
    M["inconel"] = L.metal("inconel", "#a39d94", 0.22, 0.06, 6.0)
    M["jacket"] = L.metal("jacket", "#bdb9b2", 0.34, 0.05, 3.0, brushed=(2.0, 2.0, 140.0), aniso=0.4)
    M["cut_metal"] = L.metal("cut_metal", "#d6d2cb", 0.16, 0.03, 30.0)
    M["mli"] = L.foil("mli", "#c9b98e", 0.22, 0.8, 30.0)
    M["mli_cut"] = _mli_cut()
    M["alu"] = L.metal("alu", "#c4c6c8", 0.28, 0.06, 5.0)
    M["steel"] = L.metal("steel", "#a9aaa8", 0.22, 0.05, 20.0)
    M["dark"] = L.simple("motor_end", "#2a2b2c", 0.6, 0.45)
    M["ribbon"] = L.hot_metal("nichrome", "#6f6a64", 0.38)
    M["thermo"] = L.metal("thermostat", "#8c8d88", 0.3, 0.05, 40.0)
    M["teflon"] = L.teflon("teflon")
    M["lox"] = L.lox()
    M["blade"] = L.metal("fan_blade", "#b7b8b5", 0.25, 0.04, 40.0)
    M["blur"] = _blur_disc()
    M["stand"] = L.paint("stand", "#3b4146", 0.5, 0.1)
    M["copper"] = L.metal("copper", "#c27a46", 0.25, 0.05, 30.0)
    return M


def _mli_cut():
    """Cut edge of multilayer insulation: dozens of thin bright foil layers with dark spacer between (radial stripes)."""
    m, p = L.principled("mli_cut", "#c8c2b2", 0.9, 0.3)
    nt = m.node_tree
    tc = L._node(nt, "ShaderNodeTexCoord", -900, 0)
    ln = L._node(nt, "ShaderNodeVectorMath", -700, 0, operation="LENGTH")
    nt.links.new(tc.outputs["Object"], ln.inputs[0])
    wv = L._node(nt, "ShaderNodeMath", -500, 0, operation="MULTIPLY")
    nt.links.new(ln.outputs["Value"], wv.inputs[0])
    wv.inputs[1].default_value = 2600.0
    sn = L._node(nt, "ShaderNodeMath", -350, 0, operation="SINE")
    nt.links.new(wv.outputs[0], sn.inputs[0])
    mr = L._maprange(nt, sn.outputs[0], 0.15, 1.0, fa=-0.2, fb=0.6)
    mx = L._node(nt, "ShaderNodeMix", -100, 200)
    mx.data_type = "RGBA"
    mx.inputs["A"].default_value = L.hexlin("#3a3226")
    mx.inputs["B"].default_value = L.hexlin("#e2dccd")
    nt.links.new(mr, mx.inputs["Factor"])
    nt.links.new(mx.outputs["Result"], p.inputs["Base Color"])
    nt.links.new(mr, p.inputs["Metallic"])
    return m


def _blur_disc():
    """A fan spinning at 1800 rpm reads on camera as a faint grey disc (what a 1/60 s exposure records)."""
    m = bpy.data.materials.new("fan_blur")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = L._node(nt, "ShaderNodeOutputMaterial", 500, 0)
    tr = L._node(nt, "ShaderNodeBsdfTransparent", 0, 100)
    df = L._node(nt, "ShaderNodeBsdfGlossy", 0, -100)
    df.inputs["Color"].default_value = L.hexlin("#b7b8b5")
    df.inputs["Roughness"].default_value = 0.4
    mx = L._node(nt, "ShaderNodeMixShader", 250, 0)
    v = L._node(nt, "ShaderNodeValue", 0, 300)
    v.name = "blur"
    v.outputs[0].default_value = 0.0
    nt.links.new(v.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(df.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], o.inputs[0])
    L._blend(m)
    return m


def fan_rotor(name, z, up, M):
    """Small axial impeller: hub + 6 pitched blades in the pump nozzle at one end of the heater tube."""
    objs = []
    hub = L.cyl(name + "_hub", (HX, 0, z), (HX, 0, z + 0.012 * up), 0.006, M["steel"], n=16)
    objs.append(hub)
    verts, faces = [], []
    for k in range(6):
        a = 2 * math.pi * k / 6
        for j, (r, dz, da) in enumerate(((0.005, 0.0, -0.25), (0.0175, 0.003, -0.15), (0.0175, 0.010, 0.15), (0.005, 0.012, 0.25))):
            aa = a + da
            verts.append((HX + r * math.cos(aa), r * math.sin(aa), z + dz * up))
        faces.append(tuple(range(4 * k, 4 * k + 4)))
    bl = L.mesh(name + "_blades", verts, faces, M["blade"])
    md = bl.modifiers.new("sol", "SOLIDIFY")
    md.thickness = 0.0012
    disc = L.cyl(name + "_blur", (HX, 0, z + 0.0055 * up), (HX, 0, z + 0.0065 * up), 0.018, M["blur"], n=32)
    return [hub, bl], disc


def helix(name, z0, z1, r, turns, w, t, mat, n_per=40):
    """Flat ribbon wound helically on the heater tube (nichrome heater element)."""
    N = int(turns * n_per)
    verts, faces = [], []
    for i in range(N + 1):
        u = i / N
        a = 2 * math.pi * turns * u
        z = z0 + (z1 - z0) * u
        c, s = math.cos(a), math.sin(a)
        for (dr, dz) in ((0, -w / 2), (t, -w / 2), (t, w / 2), (0, w / 2)):
            verts.append((HX + (r + dr) * c, (r + dr) * s, z + dz))
    for i in range(N):
        for k in range(4):
            a0, a1 = 4 * i + k, 4 * i + (k + 1) % 4
            faces.append((a0, a1, a1 + 4, a0 + 4))
    return L.mesh(name, verts, faces, mat)


def build_tank(cut="none", lox=0.0, M=None, wires=True, fans=True, thermostats=True, origin=(0, 0, 0), tag="",
               fill_shift=0.0, redesign=False):
    """Builds one tank; returns (parts dict, anchors dict, M)."""
    M = M or mats()
    P, A = {}, {}
    sw = sweeps(cut)
    ox, oy, oz = origin

    def mv(o):
        if origin != (0, 0, 0):
            L.transform(o, Matrix.Translation(origin))
        return o
    shells = []
    for i, (a0, a1) in enumerate(sw):
        vz1 = math.sqrt(1 - (NECK_R / R_IV) ** 2)
        shells.append(mv(L.lathe(f"inner_vessel{tag}{i}", L.shell_profile(R_IV, R_IVI, -1, vz1, 40), [M["inconel"], M["cut_metal"]],
                                 a0=a0, a1=a1, n=128, cap=cut not in (None, "none"))))
        shells.append(mv(L.lathe(f"insulation{tag}{i}", L.shell_profile(R_MLI1, R_MLI0, -0.985, math.sqrt(1 - (NECK_R / R_MLI1) ** 2), 40), [M["mli"], M["mli_cut"]],
                                 a0=a0, a1=a1, n=128, cap=cut not in (None, "none"))))
        jz1 = math.sqrt(1 - (NECK_R / R_J) ** 2)
        shells.append(mv(L.lathe(f"jacket{tag}{i}", L.shell_profile(R_J, R_JI, -1, jz1, 48), [M["jacket"], M["cut_metal"]],
                                 a0=a0, a1=a1, n=128, cap=cut not in (None, "none"))))
        ring = [(R_J - 0.002, -0.016), (R_J + 0.016, -0.016), (R_J + 0.016, 0.016), (R_J - 0.002, 0.016), (R_J - 0.002, -0.016)]
        shells.append(mv(L.lathe(f"girth_ring{tag}{i}", ring, [M["alu"], M["cut_metal"]], a0=a0, a1=a1, n=128,
                                 cap=cut not in (None, "none"), smooth=False)))
    P["tank_shell"] = shells
    # neck + closeout cap + lines (always whole: they sit behind the cut plane or are small)
    nk_in = [L.lathe(f"neck{tag}", [(NECK_R - 0.003, R_IV - 0.012), (NECK_R, R_IV - 0.012), (NECK_R, R_J + 0.055),
                                     (NECK_R - 0.003, R_J + 0.055), (NECK_R - 0.003, R_IV - 0.012)], M["jacket"], n=48, smooth=False)]
    cap = L.cyl(f"closeout_cap{tag}", (0, 0, R_J + 0.055), (0, 0, R_J + 0.085), NECK_R + 0.006, M["alu"], n=40)
    conn = L.cyl(f"connector{tag}", (0.0, 0.0, R_J + 0.085), (0.0, 0.0, R_J + 0.115), 0.022, M["alu"], n=24)
    conduit = L.tube_path(f"conduit{tag}", [(0.05, 0.0, R_J + 0.07), (0.09, 0.0, R_J + 0.07), (0.16, 0.0, R_J + 0.04),
                                            (0.24, 0.0, R_J + 0.02)], 0.011, M["steel"])
    fill_line = L.tube_path(f"fill_line{tag}", [(-0.048, 0.016, R_J + 0.068), (-0.10, 0.03, R_J + 0.065), (-0.17, 0.05, R_J + 0.03),
                                                (-0.24, 0.06, R_J + 0.01)], 0.0065, M["steel"])
    vent_line = L.tube_path(f"vent_line{tag}", [(-0.040, -0.030, R_J + 0.065), (-0.09, -0.06, R_J + 0.06), (-0.15, -0.10, R_J + 0.025),
                                                (-0.21, -0.13, R_J + 0.005)], 0.0065, M["steel"])
    for o in nk_in + [cap, conn, conduit, fill_line, vent_line]:
        mv(o)
    P["neck"] = nk_in + [cap, conn]
    P["conduit"] = [conduit]
    P["fill_line"] = [fill_line]
    P["vent_line"] = [vent_line]
    A["neck"] = (ox, oy, oz + R_J + 0.07)
    # quantity probe: outer + inner tube on the axis, from the neck down to near the bottom
    pz0, pz1 = -0.30, R_IV - 0.005
    zc = R_IV - 0.14
    probe = [L.cyl(f"probe_outer{tag}", (0, 0, pz0), (0, 0, zc), PROBE_R, M["alu"], n=24),
             L.lathe(f"probe_top{tag}", [(PROBE_R - 0.0016, zc), (PROBE_R, zc), (PROBE_R, pz1), (PROBE_R - 0.0016, pz1),
                                         (PROBE_R - 0.0016, zc)], [M["alu"], M["cut_metal"]], a0=0.0, a1=180.0, n=24, cap=True),
             L.cyl(f"probe_foot{tag}", (0, 0, pz0 - 0.012), (0, 0, pz0), 0.006, M["steel"], n=12)]
    for o in probe:
        mv(o)
    P["probe"] = probe
    A["probe"] = (ox, oy - PROBE_R, oz + 0.0)
    # fill tube: from the fill-line port down into the top of the probe through loose sleeves
    ft = fill_tube_obj(fill_shift, M, tag)
    fx = 0.008 * fill_shift
    sleeve = L.lathe(f"fill_sleeve{tag}", [(0.0050, R_IV - 0.135), (0.0070, R_IV - 0.135), (0.0070, R_IV - 0.088), (0.0050, R_IV - 0.088),
                                            (0.0050, R_IV - 0.135)], M["steel"], n=24, smooth=False)
    if origin != (0, 0, 0):
        L.transform(ft, Matrix.Translation(origin))
    mv(sleeve)
    P["fill_tube"] = [ft]
    P["sleeve"] = [sleeve]
    A["fill_tube"] = (ox - 0.004 + fx, oy - 0.006, oz + R_IV - 0.095 + 0.034 * fill_shift)
    A["sleeve"] = (ox + 0.0, oy - 0.007, oz + R_IV - 0.11)
    # heater / fan assembly
    ht = [L.cyl(f"heater_tube{tag}", (HX, 0, HZ0 + 0.07), (HX, 0, HZ1 - 0.07), 0.016, M["steel"], n=24)]
    rotors, discs = [], []
    if not redesign:
        for k, (za, zb, up) in enumerate(((HZ1 - 0.07, HZ1, 1), (HZ0 + 0.07, HZ0, -1))):
            ht.append(L.cyl(f"fan_motor{tag}{k}", (HX, 0, za), (HX, 0, zb), 0.021, M["steel"], n=28))
            ht.append(L.cyl(f"motor_cap{tag}{k}", (HX, 0, zb), (HX, 0, zb + 0.004 * up), 0.019, M["dark"], n=28))
            if fans:
                r_, d_ = fan_rotor(f"fan{tag}{k}", zb + 0.004 * up, up, M)
                rotors += r_
                discs.append(d_)
            # pump nozzle (shroud) around the impeller
            sh = L.lathe(f"nozzle{tag}{k}", [(0.0205, 0.0), (0.0215, 0.0), (0.0215, 0.02 * up), (0.0205, 0.02 * up), (0.0205, 0.0)],
                         M["steel"], center=(HX, 0, zb + 0.002 * up), n=36, smooth=False)
            ht.append(sh)
    else:                                                    # Apollo 14+: no fans; heater sheathed in stainless
        for k, (za, zb) in enumerate(((HZ1 - 0.07, HZ1 - 0.03), (HZ0 + 0.07, HZ0 + 0.03))):
            ht.append(L.cyl(f"tube_end{tag}{k}", (HX, 0, za), (HX, 0, zb), 0.017, M["steel"], n=24))
    for k, zb_ in enumerate((0.215, -0.215)):
        ht.append(L.box(f"bracket{tag}{k}", ((PROBE_R + HX - 0.016) / 2, 0, zb_), (HX - 0.016 - PROBE_R + 0.004, 0.012, 0.006), M["steel"]))
    for o in ht + rotors + discs:
        mv(o)
    P["heater_tube"] = ht
    if rotors:
        P["fans"] = rotors
        P["fan_blur"] = discs
        A["fan_top"] = (ox + HX, oy - 0.022, oz + HZ1 - 0.02)
        A["fan_bottom"] = (ox + HX, oy - 0.022, oz + HZ0 + 0.03)
    rib = [helix(f"heater_a{tag}", -0.16, -0.02, 0.016, 7, 0.006, 0.0015, M["ribbon"]),
           helix(f"heater_b{tag}", 0.01, 0.15, 0.016, 7, 0.006, 0.0015, M["ribbon"])]
    for o in rib:
        mv(o)
    P["heater"] = rib
    A["heater"] = (ox + HX, oy - 0.018, oz - 0.04)
    if thermostats and not redesign:
        th = []
        for k, a in enumerate((-100.0, -60.0)):
            aa = math.radians(a)
            c = Vector((HX + 0.0255 * math.cos(aa), 0.0255 * math.sin(aa), 0.185))
            n_ = Vector((math.cos(aa), math.sin(aa), 0))
            th.append(L.cyl(f"thermostat{tag}{k}", c - n_ * 0.009, c + n_ * 0.007, 0.0075, M["thermo"], n=20))
            th.append(L.cyl(f"thermo_cap{tag}{k}", c + n_ * 0.007, c + n_ * 0.0095, 0.0068, M["dark"], n=20))
        for o in th:
            mv(o)
        P["thermostat"] = th
        A["thermostat"] = (ox + HX + 0.006, oy - 0.034, oz + 0.185)
    if wires:
        # Teflon-insulated leads: from the conduit opening in the neck, down the heater tube to each load
        wl = []
        routes = [
            [(0.012, -0.004, R_IV - 0.01), (0.03, -0.012, R_IV - 0.04), (HX - 0.006, -0.021, HZ1 + 0.006), (HX - 0.008, -0.023, HZ1 - 0.035)],
            [(0.016, -0.001, R_IV - 0.01), (0.04, -0.012, R_IV - 0.05), (HX + 0.004, -0.0215, HZ1 + 0.004), (HX + 0.002, -0.0235, 0.19),
             (HX + 0.002, -0.0175, 0.17), (HX + 0.004, -0.0175, -0.17), (HX + 0.003, -0.022, HZ0 + 0.075)],
            [(0.010, 0.006, R_IV - 0.01), (0.03, 0.004, R_IV - 0.045), (HX - 0.012, -0.018, HZ1 + 0.002), (HX - 0.0135, -0.019, 0.20),
             (HX - 0.0105, -0.0225, 0.188)],
            [(0.020, 0.004, R_IV - 0.01), (0.045, -0.004, R_IV - 0.05), (HX + 0.012, -0.018, HZ1 + 0.002), (HX + 0.0135, -0.019, 0.20),
             (HX + 0.0115, -0.0215, 0.188)],
        ]
        for k, r in enumerate(routes):
            wl.append(L.tube_path(f"wire{tag}{k}", r, 0.0019, M["teflon"], n=10))
        for o in wl:
            mv(o)
        P["wires"] = wl
        A["wires"] = (ox + HX - 0.002, oy - 0.0235, oz + HZ1 - 0.06)
    if lox > 0:
        P["lox"] = lox_objs(lox, cut, M, tag, origin)
        zt = -R_IVI + 2 * R_IVI * min(1.0, lox)
        A["lox"] = (ox, oy - 0.12, oz + min(zt - 0.04, 0.0))
    A["tank"] = (ox, oy - R_J * 0.72, oz + R_J * 0.72)
    return P, A, M


def lox_objs(level, cut, M, tag="", origin=(0, 0, 0)):
    """Liquid oxygen filling the inner vessel up to `level` (fraction of the inside height)."""
    level = max(0.004, min(0.985, level))
    zt = -R_IVI + 2 * R_IVI * level
    rr = R_IVI - 0.0015
    th1 = math.asin(max(-1, min(1, zt / rr)))
    n_ = 36
    prof = [(1e-4, -rr)]
    for i in range(1, n_ + 1):
        th = -math.pi / 2 + (th1 + math.pi / 2) * i / n_
        prof.append((rr * math.cos(th), rr * math.sin(th)))
    prof.append((1e-4, prof[-1][1]))
    out = []
    for i, (a0, a1) in enumerate(sweeps(cut)):
        o = L.lathe(f"lox{tag}{i}", prof, [M["lox"], M["lox"]], a0=a0, a1=a1, n=96, cap=cut not in (None, "none"), smooth=True)
        if origin != (0, 0, 0):
            L.transform(o, Matrix.Translation(origin))
        out.append(o)
    return out


def fill_tube_obj(f, M, tag="", origin=(0, 0, 0)):
    """The fill tube from the fill-line port down into the probe's top sleeve.  f = 0 seated in the sleeve; f = 1 knocked
    loose: its end has jumped up out of the sleeve and to one side (about 8 mm), leaving a gap gas can slip through."""
    fx, fz = 0.008 * f, 0.034 * f
    ft = L.tube_path(f"fill_tube{tag}", [(-0.028, 0.014, R_J + 0.05), (-0.026, 0.012, R_IV - 0.02),
                                         (-0.016 + fx * 0.5, 0.0, R_IV - 0.05 + fz * 0.3),
                                         (-0.004 + fx, 0.0, R_IV - 0.075 + fz * 0.7), (0.0 + fx, 0.0, R_IV - 0.11 + fz)],
                     0.0042, M["steel"])
    if origin != (0, 0, 0):
        L.transform(ft, Matrix.Translation(origin))
    return ft


def lab_stand(M, origin=(0, 0, 0), tag=""):
    """Low cradle under the tank: a ring the sphere rests in, on four splayed legs (keeps the cut side clear)."""
    ox, oy, oz = origin
    objs = []
    rc = 0.24                                              # ring radius where it meets the sphere
    zc = -math.sqrt(R_J ** 2 - rc ** 2)                    # contact height on the jacket
    ring = L.lathe(f"stand_ring{tag}", [(rc - 0.004, zc - 0.022), (rc + 0.02, zc - 0.022), (rc + 0.02, zc - 0.002),
                                       (rc - 0.004, zc - 0.002), (rc - 0.004, zc - 0.022)], M["stand"], center=(ox, oy, oz), n=96, smooth=False)
    objs.append(ring)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        top = (ox + (rc + 0.008) * math.cos(a), oy + (rc + 0.008) * math.sin(a), oz + zc - 0.02)
        bot = (ox + (rc + 0.12) * math.cos(a), oy + (rc + 0.12) * math.sin(a), FLOOR_Z + 0.012)
        objs.append(L.cyl(f"stand_leg{tag}{k}", bot, top, 0.012, M["stand"], n=12))
        objs.append(L.cyl(f"stand_foot{tag}{k}", (bot[0], bot[1], FLOOR_Z), (bot[0], bot[1], FLOOR_Z + 0.012), 0.03, M["stand"], n=16))
    return L.join(objs, f"lab_stand{tag}")


def tire(origin, M=None):
    """A car tyre on its steel wheel (0.66 m across, 0.2 m wide) standing on the floor beside the tank, for scale."""
    rub, p = L.principled("rubber", "#1b1b1c", 0.0, 0.74)
    nt = rub.node_tree
    vec = L._coords(nt, (1, 1, 1))
    sep = L._node(nt, "ShaderNodeSeparateXYZ", -800, -200)
    nt.links.new(vec, sep.inputs[0])
    at = L._node(nt, "ShaderNodeMath", -650, -200, operation="ARCTAN2")      # tread blocks around the circumference
    nt.links.new(sep.outputs["Z"], at.inputs[0])
    nt.links.new(sep.outputs["X"], at.inputs[1])
    ml = L._node(nt, "ShaderNodeMath", -500, -200, operation="MULTIPLY")
    ml.inputs[1].default_value = 36.0
    nt.links.new(at.outputs[0], ml.inputs[0])
    sn = L._node(nt, "ShaderNodeMath", -380, -200, operation="SINE")
    nt.links.new(ml.outputs[0], sn.inputs[0])
    gr = L._node(nt, "ShaderNodeMath", -380, -50, operation="SINE")           # two circumferential grooves
    m2 = L._node(nt, "ShaderNodeMath", -500, -50, operation="MULTIPLY")
    m2.inputs[1].default_value = 95.0
    nt.links.new(sep.outputs["Y"], m2.inputs[0])
    nt.links.new(m2.outputs[0], gr.inputs[0])
    mn = L._node(nt, "ShaderNodeMath", -250, -120, operation="MINIMUM")
    nt.links.new(sn.outputs[0], mn.inputs[0])
    nt.links.new(gr.outputs[0], mn.inputs[1])
    st = L._node(nt, "ShaderNodeMath", -150, -120, operation="GREATER_THAN")
    st.inputs[1].default_value = -0.55
    nt.links.new(mn.outputs[0], st.inputs[0])
    nt.links.new(L._bump(nt, st.outputs[0], 0.5, 0.004), p.inputs["Normal"])
    rim = L.metal("rim", "#8f9396", 0.32)
    R, W, RB = 0.33, 0.10, 0.205
    prof = [(RB, -W * 0.78), (0.25, -W * 0.98), (0.29, -W * 1.0), (0.315, -W * 0.94), (R, -W * 0.80), (R, W * 0.80),
            (0.315, W * 0.94), (0.29, W * 1.0), (0.25, W * 0.98), (RB, W * 0.78)]
    t = L.lathe("tire", prof, rub, axis="Y", n=128, center=origin)
    w = L.lathe("wheel", [(0.0, -0.03), (0.12, -0.05), (RB + 0.003, -W * 0.80), (RB + 0.003, W * 0.80), (0.12, 0.05), (0.0, 0.03)],
                rim, axis="Y", n=96, center=origin)
    for o in (t, w):
        L.transform(o, Matrix.Translation(origin) @ Matrix.Rotation(math.radians(-38), 4, "Z") @ Matrix.Translation(-Vector(origin)))
    return [L.join([t, w], "tire")]                    # rubber tyre on its steel wheel: one mounted assembly


def three_tanks(M):
    """Apollo 14 and later: three oxygen tanks (the third in another bay) and a 400 amp-hour auxiliary battery."""
    P, A = {}, {}
    for i, x in enumerate((-0.82, 0.0, 0.82)):
        p, a, _ = build_tank("none", 0, M, wires=False, fans=False, thermostats=False, origin=(x, 0, 0), tag=f"_{i}", redesign=True)
        for k, v in p.items():
            P.setdefault(k, []).extend(v)
        P.setdefault("stands", []).append(lab_stand(M, (x, 0, 0), f"_{i}"))
        A[f"tank{i + 1}"] = (x, -0.25, 0.25)
    bat = L.box("aux_battery", (1.55, -0.05, FLOOR_Z + 0.16), (0.30, 0.42, 0.32), L.metal("battery_case", "#8e9296", 0.35))
    bat_top = L.box("battery_lid", (1.55, -0.05, FLOOR_Z + 0.33), (0.31, 0.43, 0.02), L.metal("battery_lid", "#a7abaf", 0.3))
    P["battery"] = [bat, bat_top]
    A["battery"] = (1.55, -0.26, FLOOR_Z + 0.34)
    return P, A


def gauge(origin, M, needle_f=80.0, name="gauge"):
    """Ground temperature indicator: a round panel meter on a stand, scale -300..+80 F; the needle stops at the top end."""
    ox, oy, oz = origin
    objs = []
    body = L.cyl(name + "_body", (ox, oy + 0.03, oz), (ox, oy - 0.02, oz), 0.11, L.paint(name + "_paint", "#3e464a", 0.45), n=48)
    face_m = _gauge_face(name)
    face = L.cyl(name + "_face", (0, 0, 0), (0, -0.0004, 0), 0.095, face_m, n=64)
    face.location = (ox, oy - 0.0201, oz)                  # object origin = face centre (the face image is mapped from it)
    bez = L.lathe(name + "_bezel", [(0.095, 0.0), (0.112, 0.0), (0.112, -0.012), (0.095, -0.012), (0.095, 0.0)],
                  L.metal(name + "_chrome", "#cfd2d4", 0.12), axis="Y", center=(ox, oy - 0.02, oz), n=64, smooth=False)
    glass = L.cyl(name + "_glass", (ox, oy - 0.028, oz), (ox, oy - 0.029, oz), 0.096, L.glass(name + "_glass"), n=64)
    post = L.cyl(name + "_post", (ox, oy + 0.0, FLOOR_Z), (ox, oy + 0.0, oz - 0.105), 0.012, L.paint(name + "_postp", "#2c3134", 0.5), n=12)
    base = L.cyl(name + "_base", (ox, oy, FLOOR_Z), (ox, oy, FLOOR_Z + 0.015), 0.09, L.paint(name + "_basep", "#2c3134", 0.5), n=32)
    nd_m = L.simple(name + "_needle_m", "#e8412c", 0.0, 0.4)
    needle = L.mesh(name + "_needle", [(-0.004, 0, -0.012), (0.004, 0, -0.012), (0.0008, 0, 0.082), (-0.0008, 0, 0.082)],
                    [(0, 1, 2, 3)], nd_m)
    needle.location = (ox, oy - 0.0235, oz)
    pivot = L.cyl(name + "_pivot", (ox, oy - 0.021, oz), (ox, oy - 0.026, oz), 0.007, L.simple(name + "_pv", "#1a1a1a", 0.5, 0.4), n=16)
    for o in (body, face, bez, glass, post, base, pivot):
        objs.append(o)

    def angle_of(f):                                       # -300 F at -135 deg ... +80 F at +135 deg (full scale)
        f = max(-300.0, min(80.0, f))
        return math.radians(-135 + 270 * (f + 300) / 380.0)
    needle.rotation_euler = (0, angle_of(needle_f), 0)
    return objs, needle, angle_of


def _gauge_face(name):
    """Meter face drawn as an image: ticks from -300 to +80 F, the top of the scale at 80."""
    p = L.texture(name + "_face", {"kind": "tank_gauge"})
    m, pr = L.principled(name + "_face_m", "#ffffff", 0.0, 0.5)
    nt = m.node_tree
    tc = L._node(nt, "ShaderNodeTexCoord", -900, 0)
    mp = L._node(nt, "ShaderNodeMapping", -700, 0)
    tex = L._node(nt, "ShaderNodeTexImage", -400, 0)
    tex.image = bpy.data.images.load(p)
    tex.extension = "CLIP"
    # face lies in the XZ plane (normal -Y) centred on the object origin... use object coords: x, z in metres
    mp.inputs["Scale"].default_value = (1 / 0.19, 1 / 0.19, 1 / 0.19)
    mp.inputs["Location"].default_value = (0.5, 0.5, 0.5)
    sep = L._node(nt, "ShaderNodeSeparateXYZ", -850, -200)
    comb = L._node(nt, "ShaderNodeCombineXYZ", -800, -300)
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["X"], comb.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
    nt.links.new(comb.outputs[0], mp.inputs[0])
    nt.links.new(mp.outputs[0], tex.inputs[0])
    nt.links.new(tex.outputs["Color"], pr.inputs["Base Color"])
    m["needs_local_origin"] = True
    return m


# ------------------------------------------------------------------ the set
TOUCH = (HX - 0.0015, -0.0215, HZ1 + 0.005)               # where the two damaged fan leads touch (top fan motor)


def _env(env):
    import studio as S
    if env == "void":                                     # in-flight close-ups: a dark, neutral void
        S.BG_TOP, S.BG_BOT, S.FLOOR_BASE, S.GRID_STRENGTH = "#141a1e", "#020304", "#050708", 0.0
    else:                                                 # the 1968-70 test lab: charcoal floor, cool grey backdrop
        S.BG_TOP, S.BG_BOT, S.FLOOR_BASE, S.GRID_STRENGTH = "#2b3338", "#07090a", "#0c0f11", 0.0


def build(cut="half", lox=0.0, lox1=None, pair=False, stand=True, env="lab", tire_=False, three=False, redesign=False,
          heat=70.0, burn=0.0, fans=0.0, bubbles=0.0, fill=0.0, touch=0.0, spark=None, fire=0.0, burst=None,
          remove=0.0, gauge_at=None, gauge_temp=None, wires=True, focus_floor=True, supplies=False, turn=0.0, **_):
    """One tank state per shot.  Anything that changes in the shot takes [[s, value], ...] keys (see lib.track).
      cut       none | quarter | half              lox / lox1   liquid level (0..1) of tank 2 / tank 1 (pair)
      heat      heater ribbon temperature, F         burn         Teflon damage 0..1 (browning, cracks, bare copper)
      fans      0..1 fan speed (blur disc + rotor)  bubbles      boiling at the heater 0..1
      fill      fill tube 0 seated .. 1 knocked loose touch        damaged leads 0 apart .. 1 touching
      spark     s of the arc where the leads touch   fire         0..1 the insulation burning along the leads
      burst     s the tank's neck blows out          remove       0..1 the Apollo 14 change: fans and switches lifted out
      gauge_at  [x, y, z] ground temperature meter   gauge_temp   true temperature (F); the needle stops at 80
      tire_     a car tyre beside the tank for scale three        the Apollo 14 three-tank line-up + battery
    """
    _env(env)
    M = mats()
    parts, anchors, flows, anim, free, embed = {}, {}, {}, [], {}, {}
    floor_z = FLOOR_Z
    if three:
        P, A = three_tanks(M)
        parts.update(P)
        anchors.update(A)
        return L.finish(parts, anchors, floor_z=floor_z, clip=(0.02, 200.0))
    trk = {k: L.track(v) for k, v in dict(lox=lox, heat=heat, burn=burn, fans=fans, bubbles=bubbles, fill=fill, touch=touch,
                                         fire=fire, remove=remove).items()}
    lox0 = trk["lox"](0.0)
    P, A, M = build_tank(cut, lox0 if lox0 > 0.004 or isinstance(lox, list) else 0.0, M, wires=wires, fans=True,
                         thermostats=True, fill_shift=trk["fill"](0.0), redesign=redesign)
    if "lox" not in P and isinstance(lox, list):
        P["lox"] = lox_objs(0.01, cut, M)
    parts.update(P)
    anchors.update(A)
    anchors["touch"] = TOUCH
    tank_objs = [o for v in P.values() for o in v]
    if stand:
        parts["stand"] = [lab_stand(M)]
    if pair:                                              # tank 1 beside it (left), same build, its own level
        p1, a1, _ = build_tank(cut, 0.0, M, wires=wires, fans=True, thermostats=True, origin=(-0.86, 0, 0), tag="_1")
        f1 = L.track(lox1 if lox1 is not None else lox)
        p1["lox"] = lox_objs(max(0.01, f1(0.0)), cut, M, "_1", (-0.86, 0, 0))
        for k, v in p1.items():
            parts[k + "_1"] = v
        parts["stand_1"] = [lab_stand(M, (-0.86, 0, 0), "_1")]
        anchors["tank1"] = (-0.86, -0.25, 0.25)
        anchors["tank2"] = (0.0, -0.25, 0.25)
        cache1 = {}

        def _lox1(s, t, f1=f1, cache=cache1):
            lv = round(f1(s), 3)
            ob = parts["lox_1"][0]
            if cache.get("lv") != lv:
                L.swap_mesh(ob, lox_objs(lv, cut, M, "_tmp1", (-0.86, 0, 0))[0])
                cache["lv"] = lv
            ob.hide_render = lv < 0.006
        anim.append(_lox1)
        embed["lox_1"] = "liquid oxygen: tank 1's probe, heater and fans stand in the liquid"
    if tire_:
        parts["tire"] = tire((0.78, 0.05, FLOOR_Z + 0.33), M)
        anchors["tire"] = (0.78, -0.12, FLOOR_Z + 0.55)
    if gauge_at:
        gauge_ = gauge_at
        gobjs, needle, angle_of = gauge(tuple(gauge_), M, 70.0)
        parts["gauge"] = gobjs
        parts["needle"] = [needle]
        anchors["gauge"] = (gauge_[0], gauge_[1] - 0.03, gauge_[2] + 0.06)
        gt = L.track(gauge_temp if gauge_temp is not None else heat)

        def _needle(s, t, gt=gt, needle=needle, angle_of=angle_of):
            f = gt(s)
            jit = 0.0 if f < 80 else 0.004 * math.sin(t * 37.0) * math.exp(-max(0.0, t % 1.3))   # resting on the stop
            needle.rotation_euler = (0, angle_of(min(80.0, f)) + jit, 0)
        anim.append(_needle)
        embed["needle"] = "meter needle: sits on its pivot under the glass"

    if supplies:                                          # 28 V spacecraft power (left) and 65 V ground equipment (right)
        cab_m = L.paint("cabinet_grey", "#5b6266", 0.5, 0.08)
        gse_m = L.paint("gse_green", "#56634f", 0.5, 0.08)
        c28 = L.box("power_28v", (-1.05, 0.15, FLOOR_Z + 0.22), (0.32, 0.28, 0.44), cab_m, bevel=0.01)
        c65 = L.box("power_65v", (1.10, 0.15, FLOOR_Z + 0.42), (0.40, 0.34, 0.84), gse_m, bevel=0.01)
        knobs = [L.cyl(f"meter{i}", (x, -0.0, z), (x, -0.02, z), 0.045, L.simple(f"meterface{i}", "#e9e6dc", 0, 0.4), n=24)
                 for i, (x, z) in enumerate(((-1.05, FLOOR_Z + 0.32), (1.10, FLOOR_Z + 0.66)))]
        cm_ = L.paint("cable_black", "#161616", 0.6, 0.04)
        r28 = [(-0.004, 0.02, R_J + 0.1), (-0.06, 0.12, R_J + 0.14), (-0.45, 0.25, R_J + 0.05), (-0.95, 0.25, FLOOR_Z + 0.5),
               (-1.05, 0.15, FLOOR_Z + 0.44)]
        r65 = [(0.24, 0.0, R_J + 0.02), (0.45, 0.05, R_J - 0.05), (0.85, 0.12, FLOOR_Z + 0.95), (1.10, 0.15, FLOOR_Z + 0.84)]
        cab = [L.tube_path("cable_28v", r28, 0.012, cm_, n=12), L.tube_path("cable_65v", r65, 0.014, cm_, n=12)]
        parts["supplies"] = [c28, c65] + knobs
        parts["cables"] = cab
        anchors["p28"] = (-1.05, -0.16, FLOOR_Z + 0.5)
        anchors["p65"] = (1.10, -0.20, FLOOR_Z + 0.9)
        down = [(0.02, -0.02, R_IV - 0.02), (HX - 0.004, -0.022, HZ1 + 0.0), (HX + 0.003, -0.022, 0.15), (HX + 0.003, -0.022, -0.16)]
        flows["p28"] = [tuple(p) for p in reversed(r28)] + down
        flows["p65"] = [tuple(p) for p in reversed(r65)] + [(0.09, 0.0, R_J + 0.07), (0.03, -0.01, R_J + 0.05)] + down
        embed["supplies"] = "meters set into the cabinet fronts"
        embed["cables"] = "cables plugged into the cabinets and the tank's connector"
    if turn:                                              # the whole tank on a slow turntable (degrees per second)
        spin_objs = [o for k, v in parts.items() if k not in ("stand", "tire", "gauge", "needle", "supplies", "cables") for o in v]

        def _turn(s, t, objs=spin_objs):
            Rm = Matrix.Rotation(math.radians(turn) * (t - L.T0), 4, "Z")
            for o in objs:                                 # meshes are in world coordinates: the base matrix is identity
                o.matrix_world = Rm
        anim.insert(0, _turn)
    # ---- liquid level (rebuilt when it changes)
    if "lox" in parts and isinstance(lox, list):
        cache = {}

        def _lox(s, t, cache=cache):
            lv = round(trk["lox"](s), 3)
            ob = parts["lox"][0]
            if cache.get("lv") != lv:
                L.swap_mesh(ob, lox_objs(max(0.006, lv), cut, M, "_tmp")[0])
                cache["lv"] = lv
            ob.hide_render = lv < 0.006
        anim.append(_lox)
    if "lox" in parts:
        embed["lox"] = "liquid oxygen: the probe, heater tube and fans stand in the liquid"

    # ---- heater, Teflon, fans
    def _mat(s, t):
        L.set_value(M["ribbon"], "temp", trk["heat"](s))
        L.set_value(M["teflon"], "burn", trk["burn"](s))
        L.set_value(M["blur"], "blur", 0.45 * trk["fans"](s))
    anim.append(_mat)
    if "fans" in P:
        rot = P["fans"]
        disc = P.get("fan_blur", [])

        def _fans(s, t, rot=rot, disc=disc):
            f = trk["fans"](s)
            # 1800 rpm = 30 rev/s, a whole number of turns per frame: on film the impeller looks still - show the true
            # speed as the blur disc and turn the visible blades by a small residual angle so they read as moving
            ang = (t * 2 * math.pi * 1.37) * f
            for o in rot:
                L.rot_about(o, (HX, 0, 0), "Z", ang)
            for d in disc:
                d.hide_render = f < 0.05
        anim.append(_fans)
        free["fan_blur"] = "motion blur of the spinning impeller (not a part)"

    # ---- fill tube knocked loose (rebuilt as it moves)
    if isinstance(fill, list):
        ftc = {}

        def _fill(s, t, ftc=ftc):
            f = round(trk["fill"](s), 3)
            if ftc.get("f") != f:
                L.swap_mesh(P["fill_tube"][0], fill_tube_obj(f, M, "_tmp"))
                ftc["f"] = f
        anim.append(_fill)
    flows["gox_in"] = [(-0.21, -0.13, R_J + 0.005), (-0.15, -0.10, R_J + 0.025), (-0.09, -0.06, R_J + 0.06),
                       (-0.040, -0.030, R_J + 0.065), (-0.02, -0.02, R_IV - 0.01), (0.03, -0.03, R_IV - 0.06), (0.08, -0.05, 0.20)]
    flows["leak"] = [(0.04, -0.04, 0.22), (0.016, -0.02, 0.24), (0.008, -0.004, R_IV - 0.075), (-0.004, 0.004, R_IV - 0.05),
                     (-0.02, 0.012, R_IV - 0.02), (-0.028, 0.014, R_J + 0.05), (-0.048, 0.016, R_J + 0.068), (-0.10, 0.03, R_J + 0.065),
                     (-0.17, 0.05, R_J + 0.03), (-0.24, 0.06, R_J + 0.01)]
    flows["lox_out"] = [(0.0, -0.016, -0.29), (0.0, -0.016, 0.0), (0.0, -0.016, R_IV - 0.12), (-0.004, 0.0, R_IV - 0.075),
                        (-0.02, 0.012, R_IV - 0.02), (-0.028, 0.014, R_J + 0.05), (-0.10, 0.03, R_J + 0.065),
                        (-0.17, 0.05, R_J + 0.03), (-0.24, 0.06, R_J + 0.01)]
    flows["heat"] = [(HX, -0.03, -0.17), (HX + 0.04, -0.06, 0.0), (HX + 0.02, -0.08, 0.15), (HX - 0.05, -0.07, 0.24)]

    # ---- boiling: vapour bubbles leave the hot ribbons and rise to the surface
    if bubbles:
        bm_ = L.simple("bubble", "#eaf5ff", 0.0, 0.05, Alpha=0.85)
        L._blend(bm_)
        nb = 260
        bob, bbase = L.particle_mesh("bubbles", nb, bm_, 0.0026, "tet")
        rng = np.random.default_rng(7)
        b_a = rng.uniform(0, 2 * math.pi, nb)
        b_z0 = rng.uniform(-0.16, 0.15, nb)
        b_v = rng.uniform(0.05, 0.14, nb)
        b_ph = rng.uniform(0, 1, nb)
        b_w = rng.uniform(0.002, 0.01, nb)
        b_rank = rng.permutation(nb) / nb

        def _bub(s, t):
            b = trk["bubbles"](s)
            zs = R_IVI * (2 * trk["lox"](s) - 1) - 0.006
            age = ((t * b_v / 0.3) + b_ph) % 1.0
            z = b_z0 + age * (zs - b_z0).clip(0, None)
            r = 0.019 + b_w * np.sin(age * 9 + b_a)
            x = HX + r * np.cos(b_a)
            y = np.abs(r * np.sin(b_a)) + 0.003                     # only on the side that is still there (cut half)
            sc = ((b_rank < b) & (z < zs) & (b_z0 < zs)).astype(float) * (0.5 + age)
            L.set_particles(bob, bbase, np.stack([x, y, z], 1), sc)
        anim.append(_bub)
        parts["bubbles"] = [bob]
        free["bubbles"] = "vapour bubbles rising through the liquid oxygen"
        embed["bubbles"] = "vapour bubbles inside the liquid"

    # ---- the damaged leads touch
    if isinstance(touch, list) and "wires" in P:
        w0 = P["wires"][0]
        tcache = {}

        def _touch(s, t, tcache=tcache):
            k = round(trk["touch"](s), 3)
            if tcache.get("k") == k:
                return
            tcache["k"] = k
            dx = 0.0063 * k
            r = [(0.012, -0.004, R_IV - 0.01), (0.03, -0.012, R_IV - 0.04), (HX - 0.006 + dx, -0.021, HZ1 + 0.006),
                 (HX - 0.008 + dx * 0.6, -0.023, HZ1 - 0.035)]
            L.swap_mesh(w0, L.tube_path("wire_tmp", r, 0.0019, M["teflon"], n=10))
        anim.append(_touch)
        self_g = True
    # ---- arc where they touch, then fire along the insulation
    pc = Vector(TOUCH)
    if spark is not None or fire:
        smat = L.spark_mat("arc_spark", 80.0)
        ns = 48
        sob = L.streak_mesh("sparks", ns, smat)
        rng = np.random.default_rng(3)
        dirs = rng.normal(size=(ns, 3))
        dirs /= np.linalg.norm(dirs, axis=1)[:, None]
        dirs[:, 1] = -np.abs(dirs[:, 1])                           # toward the open (cut) side, where we look from
        spd = rng.uniform(0.15, 0.6, ns)
        t_sp = float(spark if spark is not None else 2.0) * L.SECONDS

        def _spark(s, t):
            dt = (t - L.T0) - t_sp
            if dt < 0 or dt > 0.5:
                L.set_streaks(sob, np.zeros((ns, 3)) + pc, np.zeros((ns, 3)) + pc, 0.0)
                return
            # sparks in the dense oxygen slow quickly: x = v*tau*(1 - e^(-t/tau))
            tau = 0.06
            d1 = spd * tau * (1 - math.exp(-dt / tau))
            d0 = spd * tau * (1 - math.exp(-max(0.0, dt - 0.02) / tau))
            pcn = np.array(pc)
            head = pcn + dirs * d1[:, None]
            tail = pcn + dirs * d0[:, None]
            w = 0.0005 * max(0.0, 1 - dt / 0.5)
            L.set_streaks(sob, tail, head, w)
        anim.append(_spark)
        parts["sparks"] = [sob]
        free["sparks"] = "sparks from the arc, flying through the oxygen"
        lt = L.light("arc_light", "POINT", tuple(pc + Vector((0, -0.01, 0))), (0, 0, 0), 0.0, "#ffd9a0", size=0.004)

        # flame sheath along lead 1 (the fan lead): grows from the touch point both ways along the wire
        route = [Vector(p) for p in [(HX + 0.004, -0.0215, HZ1 + 0.004), (HX + 0.002, -0.0235, 0.19), (HX + 0.002, -0.0175, 0.17),
                                     (HX + 0.004, -0.0175, -0.17)]]
        up_route = [Vector(p) for p in [(HX + 0.004, -0.0215, HZ1 + 0.004), (0.04, -0.012, R_IV - 0.05), (0.016, -0.001, R_IV - 0.01)]]
        fm = L.flame("flame", strength=40.0)

        def _poly(pts, u):                                         # first fraction u of a polyline, densely sampled
            seg = [(a, b, (b - a).length) for a, b in zip(pts, pts[1:])]
            tot = sum(l for *_, l in seg)
            want, out, acc = tot * u, [pts[0]], 0.0
            for a, b, l in seg:
                if acc + l >= want:
                    out.append(a + (b - a) * ((want - acc) / max(1e-9, l)))
                    break
                out.append(b)
                acc += l
            dense = []
            for a, b in zip(out, out[1:]):
                k = max(1, int((b - a).length / 0.006))
                dense += [a + (b - a) * (i / k) for i in range(k)]
            dense.append(out[-1])
            return dense if len(dense) > 1 else [out[0], out[0] + Vector((0, 0, 1e-4))]
        fobs = [L.tube_path("flame_dn", [route[0], route[0] + Vector((0, 0, -1e-3))], 0.004, fm, n=10),
                L.tube_path("flame_up", [up_route[0], up_route[0] + Vector((0, 0, 1e-3))], 0.004, fm, n=10)]
        fcache = {}

        def _fire(s, t, fcache=fcache):
            f = trk["fire"](s)
            dt = (t - L.T0) - t_sp
            fl = 0.0 if dt < 0 else (1.0 if dt > 0.05 else dt / 0.05)
            lt.data.energy = (1.6 * math.exp(-max(0.0, dt) / 0.12) if dt >= 0 else 0.0) + 6.0 * f * (0.85 + 0.15 * math.sin(t * 41))
            L.set_value(fm, "t", t * 3.0)
            u = round(f, 2)
            for o in fobs:
                o.hide_render = u < 0.01
            if u >= 0.01 and fcache.get("u") != u:
                fcache["u"] = u
                L.swap_mesh(fobs[0], L.tube_path("fl_tmp", _poly(route, u), 0.0026 + 0.0016 * u, fm, n=10))
                L.swap_mesh(fobs[1], L.tube_path("fl_tmp", _poly(up_route, min(1.0, u * 1.4)), 0.0026 + 0.0016 * u, fm, n=10))
        anim.append(_fire)
        parts["flame"] = fobs
        free["flame"] = "flame burning along the wire insulation (not a solid part)"
        embed["flame"] = "the flame wraps the burning wire"
        embed["sparks"] = "sparks start at the touching wires"

    # ---- the burst: the neck (cap, conduit, lines) blows out; the escaping oxygen expands into a freezing cloud
    if burst is not None:
        t_b = float(burst) * L.SECONDS
        flyers = P["neck"] + P["conduit"] + P["fill_line"] + P["vent_line"]
        ice = L.glitter("ice_cloud", 1.2)
        nc = 3000
        cob, cbase = L.particle_mesh("o2_cloud", nc, ice, 0.0016, "tet")
        rng = np.random.default_rng(11)
        cd = rng.normal(size=(nc, 3))
        cd[:, 2] = np.abs(cd[:, 2]) * 1.6 + 0.4
        cd /= np.linalg.norm(cd, axis=1)[:, None]
        cv = 0.08 + 1.6 * rng.random(nc) ** 2.2             # most crystals slow, a few fast: a dense core that thins out
        ct = rng.uniform(0, 0.35, nc)
        c0 = Vector((0, 0, R_J + 0.06))
        spin = Vector((0.4, -1.0, 0.25)).normalized()

        def _burst(s, t):
            dt = (t - L.T0) - t_b
            if dt < 0:
                for o in flyers:
                    o.matrix_world = Matrix.Identity(4)
                L.set_particles(cob, cbase, np.zeros((nc, 3)) + np.array(c0), np.zeros(nc))
                return
            # rigid pieces fly straight and keep spinning (no air, no gravity on the timescale shown)
            off = Vector((0.25, -0.35, 1.6)) * dt
            for o in flyers:
                R = Matrix.Rotation(dt * 7.0, 4, spin)
                o.matrix_world = Matrix.Translation(c0 + off) @ R @ Matrix.Translation(-c0)
            a = np.clip(dt - ct, 0, None)
            pos = np.array(c0) + cd * (cv * a)[:, None]
            sc = (a > 0) * (0.6 + np.minimum(1.0, a * 3))
            L.set_particles(cob, cbase, pos, sc)
        anim.append(_burst)
        parts["o2_cloud"] = [cob]
        free["o2_cloud"] = "escaping oxygen freezing into ice crystals"
        free["neck"] = "the neck assembly blown off the tank, flying free"
        for k in ("conduit", "fill_line", "vent_line"):
            free[k] = "blown off with the neck"

    # ---- Apollo 14 change: fans and thermostat switches lifted out of the tank
    if remove:
        out_objs = P.get("thermostat", []) + P.get("fans", []) + P.get("fan_blur", []) + \
            [o for o in P["heater_tube"] if "fan_motor" in o.name or "motor_cap" in o.name or "nozzle" in o.name]

        def _remove(s, t, objs=out_objs):
            r = trk["remove"](s)
            for o in objs:
                if r <= 0:
                    continue
                o.matrix_world = Matrix.Translation((0, -0.55 * r, 0.10 * r))
                o.hide_render = r > 0.97
        anim.append(_remove)
        for k in ("thermostat", "fans", "fan_blur"):
            free[k] = "being lifted out of the tank (the Apollo 14 change)"
    sg = {}
    if isinstance(touch, list):
        sg["wires"] = "the leads bend until two of them touch: the short circuit shown (checked against other parts only)"
    embed.update({"heater": "nichrome ribbon wound on the heater tube", "thermostat": "switches mounted on the heater tube",
                  "wires": "leads tied along the heater tube", "sleeve": "the sleeve holds the fill tube's end",
                  "fill_tube": "the fill tube runs inside the neck into the sleeve", "probe": "probe runs up into the neck",
                  "heater_tube": "the tube carries the motors and brackets"})
    return L.finish(parts, anchors, flows, anim, free=free, floor_z=floor_z, embed_ok=embed, self_group=sg,
                    clip=(0.005, 200.0))
