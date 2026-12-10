"""Set "space": the Apollo 13 stack between Earth and Moon, true size (metres).

Axes: the spacecraft's long axis is X.  The service module (SM) runs aft to -X, the command module (CM) sits on it with
its heat shield at x = 0 and its apex toward +X, and the lunar module Aquarius (LM) is docked top-first to the CM's
apex, its legs pointing +X.  Bay 4 of the SM (a 50 degree sector) faces -Y, toward the sun side of most shots.

  SM   3.91 m across, 3.95 m cylinder + 0.45 m fairing, SPS engine bell 2.5 m across protruding 2.8 m aft, four RCS quads,
       the steerable high-gain antenna on the aft end; bay 4: three fuel cells (top shelf), oxygen tanks 1 and 2
       (middle shelf), a hydrogen tank (bottom); the outer panel of bay 4 is a separate rigid part.
  CM   3.91 m base, 3.2 m tall cone in aluminised-film tape, ablative heat shield, five windows, docking probe.
  LM   descent stage (octagon 4.2 m, gold and black foil, four landing legs deployed), ascent stage (faceted cabin,
       two triangular windows, docking tunnel on top, RCS quads, antennas).
Earth and Moon are true spheres placed far away at the angular size a shot asks for (procedural surfaces).
Physics kept: no air - no fireball, no smoke, no sound sources; escaping oxygen freezes into a glittering cloud that
expands in straight lines; debris and the panel fly straight and keep spinning; nothing slows down.
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix, Euler
import lib as L
import set_tank as T

R_SM = 1.955
SM_X0, SM_X1, FAIR_X1 = -4.40, -0.45, 0.0      # SM aft bulkhead, top of the cylinder, top of the fairing
BAY4 = (-115.0, -65.0)                          # bay 4 sector (degrees about X, measured from +Y toward +Z ... see _pol)
PANEL_T = 0.025                                 # 1 in aluminium honeycomb panel
CM_TIP = 3.23
LM_TOP = 3.23                                   # world x of the LM's docking tunnel top (meets the CM probe tip)
LM_H = 4.80                                     # LM local height of the tunnel top above the descent stage bottom


def _pol(r, ang_deg, x):
    """Point on the SM at radius r, angle about X (0 = +Z, -90 = -Y), axial position x."""
    a = math.radians(ang_deg)
    return (x, r * math.sin(a), r * math.cos(a))


def mats():
    M = {}
    M["sm_alu"] = _sm_skin()
    M["sm_cut"] = L.metal("sm_honeycomb", "#c9c4b8", 0.45, 0.05, 60.0)
    M["sm_dark"] = L.simple("sm_inside", "#3a3d40", 0.6, 0.55)
    M["radiator"] = L.paint("radiator_white", "#e6e6e0", 0.35, 0.04, 2.0)
    M["nozzle"] = L.metal("sps_bell", "#5b5650", 0.42, 0.08, 4.0)
    M["nozzle_ext"] = L.metal("sps_ext", "#b9b4aa", 0.42, 0.04, 3.0)
    M["cm_skin"] = L.metal("cm_mylar", "#dcdfe2", 0.2, 0.015, 1.5)
    M["heatshield"] = L.paint("heat_shield", "#7a5b3a", 0.75, 0.12, 3.0)
    M["window"] = L.simple("window_glass", "#0b0f12", 0.0, 0.03)
    M["lm_gold"] = L.foil("kapton_gold", "#d19b30", 0.30, 0.6, 2.5)
    M["lm_black"] = L.foil("kapton_black", "#232220", 0.45, 0.4, 2.5)
    M["lm_silver"] = L.foil("lm_silver", "#c8c9c6", 0.28, 0.35, 2.0)
    M["lm_grey"] = L.paint("lm_grey", "#7f8384", 0.45, 0.08, 2.0)
    M["lm_dark"] = L.paint("lm_dark", "#2a2c2e", 0.5, 0.05, 2.0)
    M["strut"] = L.metal("strut", "#a9a7a0", 0.3)
    M["dish"] = L.paint("dish_white", "#e9e9e4", 0.4, 0.03, 2.0)
    M["quad"] = L.paint("rcs_quad", "#cfd0cc", 0.45, 0.06, 3.0)
    M["thruster"] = L.metal("thruster", "#4a4744", 0.35)
    M["fuelcell"] = L.metal("fuel_cell", "#b8b6ae", 0.42, 0.05, 6.0)
    M["shelf"] = L.metal("shelf", "#8d8b84", 0.4)
    M["scorch"] = L.simple("scorch", "#1a1714", 0.0, 0.9)
    return M


def _sm_skin():
    """SM skin: bare aluminium with white radiator panels on the upper half, panel seams and fastener rows."""
    m, p = L.principled("sm_skin", "#d3d5d6", 1.0, 0.4)
    nt = m.node_tree
    tc = L._node(nt, "ShaderNodeTexCoord", -1300, 0)
    sep = L._node(nt, "ShaderNodeSeparateXYZ", -1100, 0)
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    at = L._node(nt, "ShaderNodeMath", -900, 100, operation="ARCTAN2")
    nt.links.new(sep.outputs["Y"], at.inputs[0])
    nt.links.new(sep.outputs["Z"], at.inputs[1])
    # radiator stripes: 16 white panels around, upper band (x from -2.2 to -0.6)
    m16 = L._node(nt, "ShaderNodeMath", -750, 100, operation="MULTIPLY")
    m16.inputs[1].default_value = 16.0 / (2 * math.pi)
    nt.links.new(at.outputs[0], m16.inputs[0])
    fr = L._node(nt, "ShaderNodeMath", -600, 100, operation="FRACT")
    nt.links.new(m16.outputs[0], fr.inputs[0])
    lt = L._node(nt, "ShaderNodeMath", -450, 100, operation="LESS_THAN")
    lt.inputs[1].default_value = 0.62
    nt.links.new(fr.outputs[0], lt.inputs[0])
    b1 = L._node(nt, "ShaderNodeMath", -750, -100, operation="GREATER_THAN")
    b1.inputs[1].default_value = -2.25
    nt.links.new(sep.outputs["X"], b1.inputs[0])
    b2 = L._node(nt, "ShaderNodeMath", -750, -250, operation="LESS_THAN")
    b2.inputs[1].default_value = -0.62
    nt.links.new(sep.outputs["X"], b2.inputs[0])
    band = L._node(nt, "ShaderNodeMath", -600, -150, operation="MULTIPLY")
    nt.links.new(b1.outputs[0], band.inputs[0])
    nt.links.new(b2.outputs[0], band.inputs[1])
    rad = L._node(nt, "ShaderNodeMath", -300, 0, operation="MULTIPLY")
    nt.links.new(lt.outputs[0], rad.inputs[0])
    nt.links.new(band.outputs[0], rad.inputs[1])
    mix = L._node(nt, "ShaderNodeMix", -100, 250)
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = L.hexlin("#d0d2d3")
    mix.inputs["B"].default_value = L.hexlin("#e9e9e4")
    nt.links.new(rad.outputs[0], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
    inv = L._node(nt, "ShaderNodeMath", -100, 0, operation="SUBTRACT")
    inv.inputs[0].default_value = 1.0
    nt.links.new(rad.outputs[0], inv.inputs[1])
    nt.links.new(inv.outputs[0], p.inputs["Metallic"])
    nz = L._noise(nt, L._coords(nt, (6, 6, 6), x=-1300), 9.0, 4.0, 0.5, y=-450)
    rr = L._maprange(nt, nz.outputs["Fac"], 0.36, 0.44, y=-450, fa=0.3, fb=0.7)
    rmix = L._node(nt, "ShaderNodeMix", -100, -300)
    rmix.data_type = "FLOAT"
    nt.links.new(rad.outputs[0], rmix.inputs["Factor"])
    nt.links.new(rr, rmix.inputs["A"])
    rmix.inputs["B"].default_value = 0.42
    nt.links.new(rmix.outputs["Result"], p.inputs["Roughness"])
    # seams: thin dark lines every 0.5 m along X and at the six sector beams
    sx = L._node(nt, "ShaderNodeMath", -750, -500, operation="MULTIPLY")
    sx.inputs[1].default_value = 2.0
    nt.links.new(sep.outputs["X"], sx.inputs[0])
    fx = L._node(nt, "ShaderNodeMath", -600, -500, operation="PINGPONG")
    fx.inputs[1].default_value = 0.5
    nt.links.new(sx.outputs[0], fx.inputs[0])
    ln = L._node(nt, "ShaderNodeMath", -450, -500, operation="LESS_THAN")
    ln.inputs[1].default_value = 0.012
    nt.links.new(fx.outputs[0], ln.inputs[0])
    nt.links.new(L._bump(nt, ln.outputs[0], 0.25, 0.002, x=-200, y=-600), p.inputs["Normal"])
    return m


# ------------------------------------------------------------------ service module
def build_sm(M, panel=True, interior=False, damage=False, **ikw):
    P, A = {}, {}
    full = [(BAY4[1], BAY4[0] + 360.0)]                    # everything but bay 4
    prof = [(R_SM, SM_X0), (R_SM, SM_X1), (R_SM - PANEL_T, SM_X1), (R_SM - PANEL_T, SM_X0), (R_SM, SM_X0)]

    def lathe_x(name, prof_xr, mats_, a0, a1, cap=True, n=160, smooth=True):
        # lib.lathe axis "X" revolves (r, h) with h -> x; its angle 0 is +Y.  Our angle 0 is +Z, -90 is -Y: shift by +90
        return L.lathe(name, [(r, x) for (r, x) in prof_xr], mats_, axis="X", a0=a0 + 90.0, a1=a1 + 90.0, n=n, cap=cap,
                       smooth=smooth)
    # lib.lathe(axis X): v = (h, r cos a, r sin a); with a = ang + 90: y = -r sin(ang), z = r cos(ang).  Mirror Y so that
    # our angle convention (y = r sin ang) holds.
    def fixy(o):
        L.transform(o, Matrix.Scale(-1, 4, (0, 1, 0)))
        o.data.flip_normals()
        return o
    body = fixy(lathe_x("sm_body", prof, [M["sm_alu"], M["sm_cut"]], *full[0]))
    fair = fixy(lathe_x("sm_fairing", [(R_SM, SM_X1), (R_SM, FAIR_X1), (R_SM - 0.03, FAIR_X1), (R_SM - 0.03, SM_X1), (R_SM, SM_X1)],
                        [M["radiator"], M["sm_cut"]], -180, 180, cap=False))
    aft = L.cyl("sm_aft_bulkhead", (SM_X0 - 0.02, 0, 0), (SM_X0, 0, 0), R_SM, M["sm_dark"], n=96)
    fwd = L.cyl("sm_fwd_bulkhead", (SM_X1 - 0.03, 0, 0), (SM_X1, 0, 0), R_SM - PANEL_T, M["sm_dark"], n=96)
    P["sm_body"] = [body, fair, aft, fwd]
    pan = fixy(lathe_x("bay4_panel", prof, [M["sm_alu"], M["sm_cut"]], BAY4[0] + 0.15, BAY4[1] - 0.15, n=160))
    P["bay4_panel"] = [pan]
    A["bay4"] = _pol(R_SM + 0.02, -90, (SM_X0 + SM_X1) / 2)
    # SPS engine: gimbal housing + bell (dark throat section, light extension)
    bell = []
    bell.append(L.cyl("sps_housing", (SM_X0 - 0.35, 0, 0), (SM_X0 - 0.02, 0, 0), 0.42, M["sm_dark"], n=48))
    prof_b = []
    for i in range(25):
        u = i / 24
        x = SM_X0 - 0.35 - 2.8 * u
        r = 0.26 + (1.25 - 0.26) * (u ** 0.62)
        prof_b.append((r, x))
    inner = [(r - 0.012, x) for r, x in reversed(prof_b)]
    k = 10
    b1 = L.lathe("sps_bell", prof_b[:k + 1] + inner[-(k + 1):] + [prof_b[0]], [M["nozzle"], M["nozzle"]], axis="X", n=96)
    b2 = L.lathe("sps_extension", prof_b[k:] + inner[:len(prof_b) - k] + [prof_b[k]], [M["nozzle_ext"], M["nozzle"]], axis="X", n=96)
    bell += [b1, b2]
    P["sps"] = bell
    # RCS quads (4), at 45 deg off the bay-4 centre line, near the top of the SM
    quads = []
    for i, ang in enumerate((-45.0, 45.0, 135.0, -135.0)):
        c = Vector(_pol(R_SM + 0.12, ang, -1.05))
        n_ = Vector(_pol(1.0, ang, 0.0))
        t_ = Vector((1, 0, 0))
        b_ = n_.cross(t_)
        housing = L.box(f"rcs_quad{i}", (0, 0, 0), (0.62, 0.28, 0.26), M["quad"])
        Rm = Matrix((t_, b_, n_)).transposed().to_4x4()
        L.transform(housing, Matrix.Translation(c) @ Rm)
        objs = [housing]
        for j, d in enumerate((t_, -t_, b_, -b_)):
            p0 = c + d * (0.31 if j < 2 else 0.14) + n_ * 0.02
            objs.append(L.cyl(f"rcs_nz{i}{j}", p0 - d * 0.01, p0 + d * 0.13, 0.035, M["thruster"], n=16, r1=0.055))
        objs.append(L.box(f"rcs_mount{i}", tuple(c - n_ * 0.12), (0.4, 0.1, 0.1), M["quad"]))
        L.transform(objs[-1], Matrix.Translation(c - n_ * 0.12) @ Rm @ Matrix.Translation(-(c - n_ * 0.12)))
        quads.append(L.join(objs, f"rcs_quad_{i}"))
    P["rcs"] = quads
    # steerable S-band high-gain antenna at the aft end, beside bay 4
    hg = []
    base = Vector(_pol(R_SM - 0.15, -40, SM_X0))
    tip = base + Vector((-1.15, -0.55, -0.35))
    hg.append(L.cyl("hga_boom", base + Vector((0.05, 0, 0)), tip, 0.045, M["strut"], n=12))
    hg.append(L.box("hga_hinge", tuple(base + Vector((0.03, 0, 0))), (0.08, 0.16, 0.16), M["sm_dark"]))
    for j, (dy, dz) in enumerate(((-0.42, -0.42), (0.42, -0.42), (-0.42, 0.42), (0.42, 0.42))):
        c = tip + Vector((-0.12, dy * 0.95, dz * 0.95))
        hg.append(L.lathe(f"hga_dish{j}", [(0.0, -0.10), (0.18, -0.085), (0.31, -0.045), (0.40, 0.0), (0.39, 0.012), (0.0, -0.088)],
                          M["dish"], axis="X", n=48, center=tuple(c)))
        hg.append(L.cyl(f"hga_arm{j}", tip, c + Vector((0.08, 0, 0)), 0.02, M["strut"], n=8))
    hg.append(L.cyl("hga_horn", tip + Vector((0.02, 0, 0)), tip + Vector((-0.35, 0, 0)), 0.06, M["dish"], n=16, r1=0.11))
    P["hga"] = [L.join(hg, "high_gain_antenna")]
    A["hga"] = tuple(tip + Vector((0, -0.6, 0)))
    if interior:
        ip, ia = bay4_interior(M, damage, **ikw)
        P.update(ip)
        A.update(ia)
    return P, A


SHELF_O2, SHELF_FC = -2.90, -1.55                 # top faces of the oxygen shelf and the fuel-cell shelf


def bay4_interior(M, damage=False, fuel_cells=True, no_h2=False):
    """What sits behind the bay 4 panel: radial beams, three shelves, three fuel cells, oxygen tanks 1 and 2, a hydrogen
    tank; the inner wall of the centre section; after the explosion, torn insulation and a scorched shelf."""
    P, A = {}, {}
    st = []
    for ang in BAY4:                                       # radial beams at the bay edges (I-section, full height)
        a0 = Vector(_pol(0.62, ang, 0))
        a1 = Vector(_pol(R_SM - PANEL_T, ang, 0))
        mid = (a0 + a1) / 2
        L_ = (a1 - a0).length
        b = L.box(f"beam{ang}", (0, 0, 0), (SM_X1 - SM_X0 - 0.04, L_, 0.05), M["shelf"])
        rot = Matrix.Rotation(math.radians(-ang), 4, "X")
        L.transform(b, Matrix.Translation((0.5 * (SM_X0 + SM_X1), mid.y, mid.z)) @ rot @ Matrix.Rotation(0, 4, "X"))
        st.append(b)
    inner = L.lathe("centre_wall", [(0.62, SM_X0 + 0.02), (0.62, SM_X1 - 0.02), (0.60, SM_X1 - 0.02), (0.60, SM_X0 + 0.02),
                                   (0.62, SM_X0 + 0.02)], [M["sm_dark"], M["sm_dark"]], axis="X", a0=BAY4[0] + 90 - 2, a1=BAY4[1] + 90 + 2,
                    n=40, cap=True)
    L.transform(inner, Matrix.Scale(-1, 4, (0, 1, 0)))
    inner.data.flip_normals()
    st.append(inner)
    shelves = []
    for sx in ((SHELF_O2, SHELF_FC) if fuel_cells else (SHELF_O2,)):
        sh = L.lathe(f"shelf{sx}", [(0.62, sx - 0.03), (R_SM - PANEL_T, sx - 0.03), (R_SM - PANEL_T, sx), (0.62, sx), (0.62, sx - 0.03)],
                     [M["shelf"], M["shelf"]], axis="X", a0=BAY4[0] + 90, a1=BAY4[1] + 90, n=40, cap=True, smooth=False)
        L.transform(sh, Matrix.Scale(-1, 4, (0, 1, 0)))
        sh.data.flip_normals()
        (shelves if sx == SHELF_O2 else st).append(sh)
    for ang in BAY4:                                       # shelf support angles bolted to the radial beams
        st.append(L.box(f"shelf_clip{ang}", _pol(1.25, ang + (3.0 if ang < -90 else -3.0), SHELF_O2 - 0.06), (0.06, 0.12, 0.12), M["shelf"]))
    P["bay_structure"] = [L.join(st, "bay4_structure")]
    # fuel cells on the top shelf (axis along X)
    fc = []
    for i, (r, ang) in enumerate(((1.45, -74.0), (1.45, -106.0), (0.98, -90.0))):
        c0 = Vector(_pol(r, ang, SHELF_FC))
        c1 = Vector(_pol(r, ang, SHELF_FC + 1.03))
        fc.append(L.cyl(f"fuel_cell{i}", c0, c1, 0.255, M["fuelcell"], n=40))
        fc.append(L.cyl(f"fuel_cell_cap{i}", c1, c1 + Vector((0.06, 0, 0)), 0.2, M["sm_dark"], n=32))
        fc.append(L.cyl(f"fuel_cell_ring{i}", c0 + Vector((0.32, 0, 0)), c0 + Vector((0.36, 0, 0)), 0.265, M["shelf"], n=40))
    if fuel_cells:
        P["fuel_cells"] = [L.join(fc, "fuel_cells")]
        A["fuel_cells"] = _pol(1.75, -90, -1.0)
    else:
        for o in fc:
            bpy.data.objects.remove(o)
    # oxygen tanks 1 and 2 on the middle shelf: sphere axis (Z of the tank model) along +X
    TM = T.mats()
    toX = Matrix.Rotation(math.radians(90), 4, "Y")        # tank Z -> world +X
    tanks = {}
    for name, ang in (("o2_tank_1", -104.0), ("o2_tank_2", -76.0)):
        c = Vector(_pol(1.50, ang, SHELF_O2 + 0.06 + T.R_J))
        p_, a_, _ = T.build_tank("none", 0.0, TM, wires=False, fans=False, thermostats=False, tag="_" + name)
        objs = [o for v in p_.values() for o in v]
        for o in objs:
            L.transform(o, Matrix.Translation(c) @ toX)
        shelves.append(L.cyl(name + "_mount", c + Vector((-T.R_J - 0.06, 0, 0)), c + Vector((-T.R_J + 0.02, 0, 0)), 0.09, M["shelf"], n=20,
                             r1=0.11))
        tanks[name] = (objs, c)
    if damage:                                             # tank 2's neck assembly is gone, its dome scorched
        objs, c = tanks["o2_tank_2"]
        keep = []
        for o in objs:
            if any(k in o.name for k in ("neck", "closeout", "connector", "conduit", "fill_line", "vent_line")):
                bpy.data.objects.remove(o)
            else:
                keep.append(o)
        sc = L.uv_sphere("tank2_scorch", tuple(c + Vector((T.R_J - 0.035, 0, 0))), 0.07, M["scorch"], seg=24, rings=12)
        keep.append(sc)
        tanks["o2_tank_2"] = (keep, c)
    for name, (objs, c) in tanks.items():
        P[name] = [L.join(objs, name)]
        A[name] = tuple(c + Vector((0.0, -0.36, 0.0)))
    # hydrogen tank on the bottom shelf (titanium, 0.8 m)
    P["o2_shelf"] = [L.join(shelves, "oxygen_shelf")]
    A["o2_shelf"] = _pol(1.9, -90, SHELF_O2 - 0.02)
    hc = Vector(_pol(1.42, -90, SM_X0 + 0.06 + 0.405))
    h2 = [L.uv_sphere("h2_tank", tuple(hc), 0.405, L.metal("h2_ti", "#a7a49b", 0.32), seg=64, rings=32),
          L.cyl("h2_mount", hc - Vector((0.385, 0, 0)), hc - Vector((0.405 + 0.06, 0, 0)), 0.12, M["shelf"], n=24)]
    if no_h2:
        for o in h2:
            bpy.data.objects.remove(o)
        h2 = []
    if h2:
        P["h2_tank"] = [L.join(h2, "h2_tank")]
        A["h2_tank"] = tuple(hc + Vector((0, -0.42, 0)))
    if damage:
        P["shreds"] = [_shreds(M)]
    return P, A


def _shreds(M):
    """Torn insulation film hanging from the shelf edges after the explosion (crumpled strips)."""
    rng = np.random.default_rng(5)
    verts, faces = [], []
    for i in range(26):
        ang = rng.uniform(BAY4[0] + 6, BAY4[1] - 6)
        x0 = rng.choice([SHELF_FC, SHELF_O2]) - 0.03
        r0 = rng.uniform(1.2, R_SM - 0.1)
        w = rng.uniform(0.04, 0.12)
        ln = rng.uniform(0.15, 0.5)
        base = len(verts)
        for j in range(5):
            u = j / 4
            p = Vector(_pol(r0 + rng.normal(0, 0.02), ang, x0 - ln * u))
            off = Vector((0, rng.normal(0, 0.03), rng.normal(0, 0.03)))
            side = Vector(_pol(1.0, ang + 90, 0)) * w / 2
            verts += [tuple(p + off - side), tuple(p + off + side)]
        for j in range(4):
            faces.append((base + 2 * j, base + 2 * j + 1, base + 2 * j + 3, base + 2 * j + 2))
    return L.mesh("torn_insulation", verts, faces, L.foil("shred_foil", "#cdb98a", 0.2, 0.9, 8.0))


# ------------------------------------------------------------------ command module
def build_cm(M):
    prof = []
    Rs, base_x = 4.69, -0.43                                # aft heat shield: spherical segment
    for i in range(13):
        r = 1.80 * i / 12
        prof.append((r, base_x + (Rs - math.sqrt(Rs * Rs - r * r))))
    for i in range(1, 9):                                   # toroidal shoulder to the rim
        a = -math.pi / 2 + (math.pi / 2 + math.radians(33)) * i / 8
        prof.append((1.80 + 0.155 * math.cos(a) + 0.0, prof[12][1] + 0.155 + 0.155 * math.sin(a)))
    x_sh = prof[-1][1]
    prof.append((0.42, x_sh + (prof[-1][0] - 0.42) / math.tan(math.radians(33))))
    x_top = prof[-1][1]
    prof += [(0.42, x_top + 0.30), (0.30, x_top + 0.36), (0.0, x_top + 0.36)]
    prof = [(1e-4, prof[0][1])] + prof[1:]
    cm = L.lathe("cm_shell", prof, M["cm_skin"], axis="X", n=128)
    # heat-shield material on the aft face (faces whose centre x < shoulder): give them material 1
    cm.data.materials.append(M["heatshield"])
    for pg in cm.data.polygons:
        if pg.center.x < prof[12][1] + 0.06:
            pg.material_index = 1
    objs = [cm]
    # windows: two forward rendezvous windows, two side windows, the hatch window (dark, framed, set into the skin)
    half = math.radians(33)
    for j, (u, ang, w, h) in enumerate(((0.80, 35, 0.22, 0.26), (0.80, -35, 0.22, 0.26), (0.45, 90, 0.30, 0.30),
                                        (0.45, -90, 0.30, 0.30), (0.42, 180, 0.24, 0.24))):
        x = x_sh + (x_top - x_sh) * u
        r = 1.955 - (1.955 - 0.42) * u
        a = math.radians(ang)
        c = Vector((x, r * math.sin(a), r * math.cos(a)))
        nrm = Vector((math.sin(half), math.cos(half) * math.sin(a), math.cos(half) * math.cos(a)))
        up = Vector((1, 0, 0)) - nrm * nrm.x
        up.normalize()
        side = nrm.cross(up)
        fr = L.box(f"win_frame{j}", (0, 0, 0), (w + 0.05, h + 0.05, 0.012), M["strut"])
        gl = L.box(f"win_glass{j}", (0, 0, 0), (w, h, 0.012), M["window"])
        Rm = Matrix((side, up, nrm)).transposed().to_4x4()
        L.transform(fr, Matrix.Translation(c - nrm * 0.002) @ Rm)
        L.transform(gl, Matrix.Translation(c + nrm * 0.002) @ Rm)
        objs += [fr, gl]
    probe = L.cyl("docking_probe", (x_top + 0.36, 0, 0), (CM_TIP, 0, 0), 0.05, M["strut"], n=16, r1=0.02)
    objs.append(probe)
    for k in range(3):                                      # probe arms
        a = 2 * math.pi * k / 3
        objs.append(L.cyl(f"probe_arm{k}", (x_top + 0.36, 0.22 * math.cos(a), 0.22 * math.sin(a)), (CM_TIP - 0.12, 0, 0), 0.015,
                          M["strut"], n=8))
    return {"cm": [L.join(objs, "command_module")]}, {"cm": (1.2, -1.35, 0.6), "heat_shield": (-0.35, -0.9, -0.6)}


# ------------------------------------------------------------------ lunar module (built Z-up, then laid along +X)
def build_lm(M):
    o = []
    # descent stage: octagon 4.22 m across corners, 1.65 m tall
    R8 = 2.11
    verts, faces = [], []
    for z in (0.35, 2.0):
        for k in range(8):
            a = math.radians(22.5 + 45 * k)
            verts.append((R8 * math.cos(a), R8 * math.sin(a), z))
    for k in range(8):
        k2 = (k + 1) % 8
        faces.append((k, k2, 8 + k2, 8 + k))
    faces.append(tuple(range(7, -1, -1)))
    faces.append(tuple(range(8, 16)))
    ds = L.mesh("descent_stage", verts, faces, [M["lm_gold"], M["lm_black"]])
    for i, pg in enumerate(ds.data.polygons):
        pg.material_index = 1 if (i in (1, 5) or i >= 8) else 0
    o.append(ds)
    o.append(L.cyl("descent_engine", (0, 0, 0.35), (0, 0, -0.15), 0.38, M["nozzle"], n=32, r1=0.75))
    # legs: primary strut, two side struts, footpad (deployed)
    legs = []
    for k in range(4):
        a = math.radians(45 + 90 * k)
        d = Vector((math.cos(a), math.sin(a), 0))
        top = d * 1.9 + Vector((0, 0, 1.85))
        foot = d * 4.5 + Vector((0, 0, -1.05))
        legs.append(L.cyl(f"leg{k}", top, foot, 0.07, M["lm_gold"], n=12))
        side = Vector((-d.y, d.x, 0))
        for sgn in (-1, 1):
            legs.append(L.cyl(f"leg_side{k}{sgn}", d * 1.95 + side * sgn * 0.9 + Vector((0, 0, 0.55)), d * 3.7 + Vector((0, 0, -0.42)),
                              0.035, M["strut"], n=8))
        legs.append(L.cyl(f"leg_brace{k}", d * 1.95 + Vector((0, 0, 0.45)), d * 3.3 + Vector((0, 0, -0.15)), 0.03, M["strut"], n=8))
        legs.append(L.lathe(f"footpad{k}", [(0.0, -1.22), (0.40, -1.20), (0.47, -1.12), (0.42, -1.05), (0.0, -1.05)], M["lm_silver"],
                            n=32, center=(foot.x, foot.y, 0)))
        legs.append(L.cyl(f"probe_rod{k}", foot + Vector((0, 0, -0.1)), foot + Vector((0, 0, -1.6)), 0.012, M["strut"], n=6))
    o += legs
    # ascent stage
    zb = 2.0
    cab = L.cyl("ascent_cabin", (0, -0.8, zb + 1.2), (0, 0.9, zb + 1.2), 1.17, M["lm_grey"], n=10)
    o.append(cab)
    front = L.box("ascent_front", (0, -0.95, zb + 1.05), (2.1, 0.5, 1.7), M["lm_silver"])
    o.append(front)
    for sgn in (-1, 1):                                     # the two triangular windows
        w = L.mesh(f"lm_window{sgn}", [(sgn * 0.12, -1.205, zb + 1.55), (sgn * 0.85, -1.205, zb + 1.55), (sgn * 0.20, -1.205, zb + 1.05)],
                   [(0, 1, 2) if sgn < 0 else (0, 2, 1)], M["window"])
        o.append(w)
    o.append(L.box("ascent_aft_bay", (0, 1.35, zb + 1.1), (2.4, 0.9, 1.5), M["lm_black"]))
    o.append(L.box("ascent_base", (0, 0.2, zb + 0.18), (3.2, 2.6, 0.36), M["lm_dark"]))
    o.append(L.cyl("docking_tunnel", (0, 0, zb + 2.3), (0, 0, LM_H), 0.42, M["lm_silver"], n=32))
    o.append(L.cyl("docking_ring", (0, 0, LM_H - 0.06), (0, 0, LM_H), 0.5, M["strut"], n=32))
    for k in range(4):                                      # RCS quads on outriggers
        a = math.radians(45 + 90 * k)
        d = Vector((math.cos(a), math.sin(a), 0))
        c = d * 1.95 + Vector((0, 0, zb + 1.9))
        o.append(L.cyl(f"lm_rcs_arm{k}", d * 1.0 + Vector((0, 0, zb + 1.9)), c, 0.05, M["strut"], n=8))
        o.append(L.box(f"lm_rcs{k}", tuple(c), (0.3, 0.3, 0.3), M["quad"]))
        for dd in (Vector((0, 0, 1)), Vector((0, 0, -1)), Vector((-d.y, d.x, 0)), Vector((d.y, -d.x, 0))):
            o.append(L.cyl(f"lm_rcs_nz{k}", c + dd * 0.14, c + dd * 0.3, 0.03, M["thruster"], n=10, r1=0.05))
    # antennas: rendezvous radar dish (front top), S-band steerable dish (right side)
    o.append(L.cyl("rr_mount", (0, -0.6, zb + 2.3), (0, -0.6, zb + 2.7), 0.05, M["strut"], n=8))
    o.append(L.lathe("rr_dish", [(0.0, -0.08), (0.3, -0.03), (0.31, 0.0), (0.0, -0.06)], M["lm_black"], n=32, center=(0, -0.6, zb + 2.75)))
    o.append(L.cyl("sband_mast", (1.1, 0.5, zb + 2.2), (1.5, 0.6, zb + 2.8), 0.04, M["strut"], n=8))
    o.append(L.lathe("sband_dish", [(0.0, -0.06), (0.3, -0.02), (0.31, 0.0), (0.0, -0.05)], M["dish"], n=32, center=(1.5, 0.6, zb + 2.86)))
    lm = L.join(o, "lunar_module")
    # lay it along +X, top (docking ring) at x = LM_TOP, front (windows, -Y) facing -Y
    L.transform(lm, Matrix.Translation((LM_TOP + LM_H, 0, 0)) @ Matrix.Rotation(math.radians(-90), 4, "Y"))
    return {"lm": [lm]}, {"lm": (LM_TOP + 3.3, -2.3, 0.6), "lm_window": (LM_TOP + 1.0, -1.3, 0.0)}


# ------------------------------------------------------------------ Earth and Moon
def _dir(az, el):
    a, e = math.radians(az), math.radians(el)
    return Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))


def earth(az, el, ang, dist=60000.0, spin=0.0):
    R = dist * math.tan(math.radians(ang) / 2)
    c = _dir(az, el) * dist
    m, p = L.principled("earth_surface", "#0b2a55", 0.0, 0.55)
    nt = m.node_tree
    vec = L._coords(nt, (1 / R, 1 / R, 1 / R))
    land = L._noise(nt, vec, 1.6, 9.0, 0.58, y=200)
    lm = L._maprange(nt, land.outputs["Fac"], 0.53, 0.56, y=200)
    col = L._node(nt, "ShaderNodeValToRGB", -200, 350)
    els = col.color_ramp.elements
    els[0].color = L.hexlin("#0a2448")
    els[1].color = L.hexlin("#6b6141")
    e2 = els.new(0.45)
    e2.color = L.hexlin("#3e5a2c")
    nt.links.new(lm, col.inputs["Fac"])
    cl = L._noise(nt, vec, 3.2, 12.0, 0.62, y=-150)
    cm = L._maprange(nt, cl.outputs["Fac"], 0.56, 0.72, y=-150)
    mix = L._node(nt, "ShaderNodeMix", 50, 250)
    mix.data_type = "RGBA"
    nt.links.new(cm, mix.inputs["Factor"])
    nt.links.new(col.outputs["Color"], mix.inputs["A"])
    mix.inputs["B"].default_value = L.hexlin("#f4f6f8")
    nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
    rg = L._node(nt, "ShaderNodeMath", 50, 0, operation="MULTIPLY_ADD")
    nt.links.new(cm, rg.inputs[0])
    rg.inputs[1].default_value = 0.6
    rg.inputs[2].default_value = 0.3
    nt.links.new(rg.outputs[0], p.inputs["Roughness"])
    e = L.uv_sphere("earth", tuple(c), R, m, seg=128, rings=64)
    # atmosphere: a thin blue rim, brighter at the limb
    am = bpy.data.materials.new("atmosphere")
    am.use_nodes = True
    an = am.node_tree
    an.nodes.clear()
    o = L._node(an, "ShaderNodeOutputMaterial", 600, 0)
    lw = L._node(an, "ShaderNodeLayerWeight", -400, 0)
    lw.inputs["Blend"].default_value = 0.35
    pw = L._node(an, "ShaderNodeMath", -200, 0, operation="POWER")
    pw.inputs[1].default_value = 3.0
    an.links.new(lw.outputs["Facing"], pw.inputs[0])
    em = L._node(an, "ShaderNodeEmission", 0, 100)
    em.inputs["Color"].default_value = L.hexlin("#5f9dff")
    em.inputs["Strength"].default_value = 2.2
    tr = L._node(an, "ShaderNodeBsdfTransparent", 0, -100)
    mx = L._node(an, "ShaderNodeMixShader", 300, 0)
    an.links.new(pw.outputs[0], mx.inputs[0])
    an.links.new(tr.outputs[0], mx.inputs[1])
    an.links.new(em.outputs[0], mx.inputs[2])
    an.links.new(mx.outputs[0], o.inputs[0])
    L._blend(am)
    atm = L.uv_sphere("atmosphere", tuple(c), R * 1.018, am, seg=128, rings=64)
    atm.visible_shadow = False
    for ob in (e, atm):
        ob.visible_shadow = False
    return [e, atm]


def moon(az, el, ang, dist=60000.0):
    R = dist * math.tan(math.radians(ang) / 2)
    c = _dir(az, el) * dist
    m, p = L.principled("moon_surface", "#8e8a83", 0.0, 0.95)
    nt = m.node_tree
    vec = L._coords(nt, (1 / R, 1 / R, 1 / R))
    mare = L._noise(nt, vec, 1.3, 6.0, 0.5, y=250)
    mm = L._maprange(nt, mare.outputs["Fac"], 0.5, 0.6, y=250, fa=0.0, fb=1.0)
    mix = L._node(nt, "ShaderNodeMix", 0, 250)
    mix.data_type = "RGBA"
    nt.links.new(mm, mix.inputs["Factor"])
    mix.inputs["A"].default_value = L.hexlin("#9a968e")
    mix.inputs["B"].default_value = L.hexlin("#4c4a47")
    nt.links.new(mix.outputs["Result"], p.inputs["Base Color"])
    hts = []
    for k, sc in enumerate((7.0, 19.0, 55.0)):
        vo = L._node(nt, "ShaderNodeTexVoronoi", -500, -200 - 200 * k)
        vo.feature = "F1"
        vo.inputs["Scale"].default_value = sc
        nt.links.new(vec, vo.inputs["Vector"])
        bowl = L._node(nt, "ShaderNodeMapRange", -300, -200 - 200 * k)
        bowl.inputs["From Min"].default_value = 0.0
        bowl.inputs["From Max"].default_value = 0.45
        bowl.interpolation_type = "SMOOTHSTEP"
        nt.links.new(vo.outputs["Distance"], bowl.inputs["Value"])
        hts.append(bowl.outputs["Result"])
    a1 = L._node(nt, "ShaderNodeMath", -100, -300, operation="ADD")
    nt.links.new(hts[0], a1.inputs[0])
    nt.links.new(hts[1], a1.inputs[1])
    a2 = L._node(nt, "ShaderNodeMath", 0, -400, operation="ADD")
    nt.links.new(a1.outputs[0], a2.inputs[0])
    nt.links.new(hts[2], a2.inputs[1])
    bp = L._node(nt, "ShaderNodeBump", 150, -400)
    bp.inputs["Strength"].default_value = 0.55
    bp.inputs["Distance"].default_value = R * 0.004
    nt.links.new(a2.outputs[0], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    mo = L.uv_sphere("moon", tuple(c), R, m, seg=128, rings=64)
    mo.visible_shadow = False
    return [mo]


# ------------------------------------------------------------------ the set
SPACE_FREE = "spacecraft in free flight: weightless, held by nothing"


def build(show=("sm", "cm", "lm"), panel="on", interior=None, damage=None, vent=0.0, burst=None, debris=True,
          earth_at=None, moon_at=None, sun=None, stars=0.35, fill=0.6, sep_sm=None, sep_lm=None, roll=0.0, glow=0.0,
          tumble=None, **_):
    """panel: on | off | cut (bay 4 opened as a cutaway) | burst (blows off at shot fraction `burst`).
    vent 0..1 the oxygen cloud streaming from bay 4.  sep_sm / sep_lm: [[s, metres], ...] a module drifting away.
    earth_at / moon_at: [az, el, angular size deg].  roll: deg/s about X.  glow: re-entry heating 0..1 (CM only)."""
    show = list(show)
    sun_dir = _dir(*sun) if sun else None
    after = [lambda: L.env_space(sun=7.0, sun_dir=sun_dir, fill=fill, stars=stars)]
    M = mats()
    parts, anchors, anim, free = {}, {}, [], {}
    opened = panel in ("off", "cut", "burst")
    if interior is None:
        interior = opened
    if damage is None:
        damage = panel in ("off", "burst")
    if "sm" in show:
        p, a = build_sm(M, panel=panel, interior=interior, damage=damage and panel != "burst")
        if panel in ("off", "cut"):
            for o in p.pop("bay4_panel"):
                bpy.data.objects.remove(o)
        parts.update(p)
        anchors.update(a)
    if "cm" in show:
        p, a = build_cm(M)
        parts.update(p)
        anchors.update(a)
    if "lm" in show:
        p, a = build_lm(M)
        parts.update(p)
        anchors.update(a)
    for k in parts:
        free[k] = SPACE_FREE
    if earth_at:
        parts["earth"] = earth(*earth_at)
        free["earth"] = "the Earth, far away"
    if moon_at:
        parts["moon"] = moon(*moon_at)
        free["moon"] = "the Moon, far away"
    tr = {k: L.track(v) for k, v in dict(vent=vent, glow=glow).items()}

    # ---- the panel blows off; torn insulation and fragments fly out; the escaping oxygen freezes into a cloud
    t_b = None
    if panel == "burst" and "bay4_panel" in parts:
        t_b = float(burst if burst is not None else 0.1) * L.SECONDS
        pan = parts["bay4_panel"][0]
        pc = Vector(_pol(R_SM, -90, (SM_X0 + SM_X1) / 2))
        ax = Vector((0.25, 0.1, 1.0)).normalized()

        def _panel(s, t):
            dt = (t - L.T0) - t_b
            if dt <= 0:
                pan.matrix_world = Matrix.Identity(4)
                return
            # the gas pressure in the bay pushes it off in a few milliseconds, then it coasts: straight line, constant spin
            push = min(dt, 0.02) / 0.02
            d = Vector((0.4, -6.0, -0.8)) * (dt - 0.01 * push)
            Rm = Matrix.Rotation(1.9 * dt, 4, ax)
            pan.matrix_world = Matrix.Translation(pc + d) @ Rm @ Matrix.Translation(-pc)
        anim.append(_panel)
        free["bay4_panel"] = "blown off the service module: flying free"
    if vent or t_b is not None:
        ice = L.glitter("o2_ice", 1.4)
        nc = 16000
        cob, cbase = L.particle_mesh("oxygen_cloud", nc, ice, 0.0022, "tet")
        rng = np.random.default_rng(21)
        d = rng.normal(size=(nc, 3)) * np.array([0.45, 0.0, 0.45])
        d[:, 1] = -1.0
        d /= np.linalg.norm(d, axis=1)[:, None]
        v = 0.4 + 5.5 * rng.random(nc) ** 2.0
        ph = rng.random(nc)
        life = 4.0
        o0 = np.array(_pol(R_SM - 0.4, -90, -2.1))
        spread = rng.normal(size=(nc, 3)) * np.array([0.6, 0.1, 0.25])
        rank = rng.random(nc)

        def _cloud(s, t):
            dt_all = (t - L.T0)
            vi = tr["vent"](s)
            if t_b is not None:
                db = dt_all - t_b
                vi = max(vi, 0.0 if db < 0 else 1.0)
            age = ((dt_all / life) + ph) % 1.0 * life
            if t_b is not None:                             # the first puff starts at the burst
                db = dt_all - t_b
                born = (ph * life * 0.25) < db
                age = np.where(born, np.maximum(0.0, db - ph * life * 0.25), 0.0)
            pos = o0 + spread * 0.5 + d * (v * age)[:, None]
            sc = ((rank < vi) & (age > 0)).astype(float) * (0.6 + np.minimum(0.8, age * 0.3))
            L.set_particles(cob, cbase, pos, sc)
        anim.append(_cloud)
        parts["oxygen_cloud"] = [cob]
        free["oxygen_cloud"] = "oxygen escaping into vacuum, freezing into ice crystals"
        anchors["cloud"] = tuple(o0 + np.array([0, -3.0, 0.5]))
    if t_b is not None and debris:
        nd = 140
        mat = L.foil("debris_foil", "#d8c89a", 0.2, 0.8, 8.0)
        dob, dbase = L.particle_mesh("debris", nd, mat, 0.03, "quad")
        rng = np.random.default_rng(8)
        dd = rng.normal(size=(nd, 3)) * np.array([0.5, 0.0, 0.5])
        dd[:, 1] = -1.0
        dd /= np.linalg.norm(dd, axis=1)[:, None]
        dv = rng.uniform(1.0, 9.0, nd)
        d0 = np.array(_pol(R_SM - 0.3, -90, -2.0)) + rng.normal(size=(nd, 3)) * np.array([0.8, 0.05, 0.3])
        dsc = rng.uniform(0.4, 1.6, nd)

        def _debris(s, t):
            db = (t - L.T0) - t_b
            pos = d0 + dd * (dv * max(0.0, db))[:, None]
            L.set_particles(dob, dbase, pos, dsc * (db > 0))
        anim.append(_debris)
        parts["debris"] = [dob]
        free["debris"] = "fragments and torn insulation flying out of bay 4"

    # ---- separations: the SM (after jettison) and Aquarius drift away, straight, slowly turning
    def _sep(names, trk, direction, spin_axis, spin_rate):
        objs = [o for n in names for o in parts.get(n, [])]
        ctr = Vector((0, 0, 0))

        def _f(s, t):
            dist = trk(s)
            Rm = Matrix.Rotation(spin_rate * dist, 4, spin_axis)
            for o in objs:
                o.matrix_world = Matrix.Translation(direction * dist) @ Matrix.Translation(ctr) @ Rm @ Matrix.Translation(-ctr)
        return _f
    if sep_sm is not None:
        names = [k for k in ("sm_body", "bay4_panel", "sps", "rcs", "hga", "bay_structure", "fuel_cells", "o2_tank_1", "o2_tank_2",
                             "h2_tank", "shreds", "o2_shelf") if k in parts]
        anim.append(_sep(names, L.track(sep_sm), Vector((-1, -0.06, 0.02)).normalized(), Vector((0, 0.3, 1)).normalized(), 0.035))
    if sep_lm is not None:
        anim.append(_sep(["lm"], L.track(sep_lm), Vector((1, 0.04, -0.03)).normalized(), Vector((0.2, 1, 0)).normalized(), 0.02))
    if roll:
        stack = [o for k in ("sm_body", "bay4_panel", "sps", "rcs", "hga", "cm", "lm", "bay_structure", "fuel_cells", "o2_tank_1",
                             "o2_tank_2", "h2_tank", "shreds", "o2_shelf") for o in parts.get(k, [])]

        def _roll(s, t, stack=stack):
            Rm = Matrix.Rotation(math.radians(roll) * (t - L.T0), 4, "X")
            for o in stack:
                o.matrix_world = Rm
        anim.append(_roll)
    # ---- re-entry: the heat shield glows, a sheath of glowing air wraps the capsule (only during re-entry: there IS air)
    if glow:
        def plasma_mat(name, fade_x):
            """Glowing shock-heated air: bright at the grazing edges of the sheath, see-through face-on (the capsule shows
            inside), fading out along the wake (fade_x: generated X 0 -> 1 runs front to back)."""
            m = bpy.data.materials.new(name)
            m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            o_ = L._node(nt, "ShaderNodeOutputMaterial", 900, 0)
            lw = L._node(nt, "ShaderNodeLayerWeight", -600, 0)
            lw.inputs["Blend"].default_value = 0.35
            rim = L._node(nt, "ShaderNodeMath", -400, 0, operation="POWER")
            rim.inputs[1].default_value = 1.6
            nt.links.new(lw.outputs["Facing"], rim.inputs[0])
            a = rim
            if fade_x:
                tc = L._node(nt, "ShaderNodeTexCoord", -800, -250)
                sp = L._node(nt, "ShaderNodeSeparateXYZ", -600, -250)
                nt.links.new(tc.outputs["Generated"], sp.inputs[0])
                fd = L._node(nt, "ShaderNodeMath", -400, -250, operation="SUBTRACT")
                fd.inputs[0].default_value = 1.0
                nt.links.new(sp.outputs["X"], fd.inputs[1])
                fp = L._node(nt, "ShaderNodeMath", -250, -250, operation="POWER")
                fp.inputs[1].default_value = 2.2
                nt.links.new(fd.outputs[0], fp.inputs[0])
                a = L._node(nt, "ShaderNodeMath", -100, -100, operation="MULTIPLY")
                nt.links.new(rim.outputs[0], a.inputs[0])
                nt.links.new(fp.outputs[0], a.inputs[1])
            gv = L._node(nt, "ShaderNodeValue", -400, 250)
            gv.name = "glow"
            ga = L._node(nt, "ShaderNodeMath", 100, 0, operation="MULTIPLY")
            nt.links.new(a.outputs[0], ga.inputs[0])
            nt.links.new(gv.outputs[0], ga.inputs[1])
            cr = L._node(nt, "ShaderNodeValToRGB", 250, 250)       # white-yellow core where densest, orange-pink thinner
            cr.color_ramp.elements[0].color = (1.0, 0.25, 0.05, 1)
            cr.color_ramp.elements[1].color = (1.0, 0.85, 0.55, 1)
            nt.links.new(a.outputs[0], cr.inputs[0])
            em = L._node(nt, "ShaderNodeEmission", 450, 150)
            em.inputs["Strength"].default_value = 4.0
            nt.links.new(cr.outputs[0], em.inputs["Color"])
            tr_ = L._node(nt, "ShaderNodeBsdfTransparent", 450, -50)
            cl = L._node(nt, "ShaderNodeClamp", 300, 0)
            nt.links.new(ga.outputs[0], cl.inputs[0])
            mx = L._node(nt, "ShaderNodeMixShader", 700, 0)
            nt.links.new(cl.outputs[0], mx.inputs[0])
            nt.links.new(tr_.outputs[0], mx.inputs[1])
            nt.links.new(em.outputs[0], mx.inputs[2])
            nt.links.new(mx.outputs[0], o_.inputs[0])
            L._blend(m)
            return m
        pm = plasma_mat("plasma_cap", False)
        pw = plasma_mat("plasma_wake", True)
        prof = []
        for i in range(17):                                 # shock cap: a thin lens ahead of the heat shield (-X)
            r = 2.25 * i / 16
            prof.append((r + 1e-4, -0.62 - 0.55 * (1 - (r / 2.25) ** 2)))
        prof += [(2.22, -0.2), (2.05, 0.25)]
        sheath = L.lathe("plasma_cap", prof, pm, axis="X", n=96)
        wake = []
        for i in range(13):                                 # wake: hot gas trailing behind the capsule (+X), narrowing
            u = i / 12
            wake.append((2.0 - 1.4 * u + 1e-4, 0.3 + 7.0 * u))
        wk = L.lathe("plasma_wake", wake, pw, axis="X", n=64)
        wk.visible_shadow = False
        sheath.visible_shadow = False
        parts["plasma"] = [sheath, wk]
        free["plasma"] = "glowing compressed air around the capsule (not a solid part)"
        hs = M["heatshield"]
        pr = next(n for n in hs.node_tree.nodes if n.type == "BSDF_PRINCIPLED")

        def _glow(s, t):
            g = tr["glow"](s)
            flick = 1.0 + 0.06 * math.sin(t * 23.0) + 0.04 * math.sin(t * 57.0)
            L.set_value(pm, "glow", g * flick)
            L.set_value(pw, "glow", 0.8 * g * flick)
            pr.inputs["Emission Color"].default_value = L.hexlin("#ff7a2a")
            pr.inputs["Emission Strength"].default_value = 2.2 * g * flick
            sheath.hide_render = wk.hide_render = g < 0.02
        anim.append(_glow)
    embed = {"earth": "the thin shell of air wraps the planet", "o2_tank_1": "tank sits in its shelf mount", "o2_tank_2": "tank sits in its shelf mount",
             "fuel_cells": "fuel cells bolted to the top shelf", "o2_shelf": "shelf bolted into the bay", "h2_tank": "tank sits in its shelf mount",
             "bay_structure": "shelves and beams are part of the SM structure", "rcs": "thruster quads bolted to the SM skin",
             "hga": "antenna hinge bolted to the aft bulkhead", "sps": "engine bolted to the aft bulkhead",
             "lm": "docked: the LM tunnel ring is latched to the CM probe", "cm": "the CM sits in the SM fairing",
             "shreds": "insulation torn loose, still caught on the shelves", "plasma": "the glowing air wraps the capsule",
             "oxygen_cloud": "gas leaving bay 4", "debris": "fragments leaving bay 4", "bay4_panel": "panel seated in its bay"}
    sg = {"oxygen_cloud": "a cloud of separate ice crystals", "debris": "separate fragments"}
    t2 = Vector(_pol(1.50, -76.0, SHELF_O2 + 0.06 + 0.335))          # oxygen tank 2 centre
    nk = t2 + Vector((0.42, 0, 0))
    flows = {"o2_to_cm": [tuple(t2 + Vector((0.2, -0.2, 0))), tuple(nk), (-1.6, -1.55, 0.35), (-0.6, -1.4, 0.3), (-0.2, -0.9, 0.2),
                          (0.25, -0.5, 0.15), (0.9, -0.3, 0.1)],
             "o2_to_cells": [tuple(t2 + Vector((0.2, -0.2, 0))), tuple(nk), (-1.75, -1.62, 0.36), tuple(Vector(_pol(1.45, -74, SHELF_FC + 0.2)) + Vector((0, -0.28, 0)))],
             "power": [tuple(Vector(_pol(1.45, -74, SHELF_FC + 0.9)) + Vector((0, -0.28, 0))), (-0.3, -1.3, 0.3), (0.2, -1.0, 0.2), (1.0, -0.4, 0.1)],
             "water": [tuple(Vector(_pol(1.45, -106, SHELF_FC + 0.9)) + Vector((0, -0.28, 0))), (-0.3, -1.1, -0.3), (0.2, -0.8, -0.2), (1.0, -0.3, -0.1)]}
    return L.finish(parts, anchors, flows, anim, free=free, floor_z=None, embed_ok=embed, self_group=sg, clip=(0.05, 200000.0),
                    after=after)
