"""Set "sea": the South Pacific, 17 April 1970.  The command module comes down under three main parachutes (ringsail
canopies 25.4 m across, orange and white gores) and splashes down.

Physics kept: the capsule descends at about 9 m/s under the three canopies; the canopies open from reefed to full over
a couple of seconds; at splashdown the heat shield hits the water, spray flies up on ballistic arcs (g = 9.81) and falls
back, the capsule bobs on the swell; the canopies, no longer loaded, sag and settle onto the water.
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L
import set_space as SP

WAVES = [(48.0, 0.45, 0.0, 0.0), (23.0, 0.18, 0.9, 1.3), (11.0, 0.07, -0.7, 2.6), (6.3, 0.03, 2.1, 0.4)]
R_CH = 12.7                                     # canopy radius (25.4 m across)
RISER = 36.0                                    # canopy skirt to the capsule's apex
V_DESC = 9.1


def wave_height(x, y, t):
    h = np.zeros_like(x, dtype=float)
    for Lw, A, d, ph in WAVES:
        k = 2 * math.pi / Lw
        w = math.sqrt(9.81 * k)
        h += A * np.sin(k * (x * math.cos(d) + y * math.sin(d)) - w * t + ph)
    return h


def ocean(size=900.0, n=200):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=size / 2)
    m, p = L.principled("pacific", "#062a3c", 0.0, 0.05)
    L._set(p, "Specular IOR Level", 0.6)
    nt = m.node_tree
    tc = L._node(nt, "ShaderNodeTexCoord", -900, -200)
    mp = L._node(nt, "ShaderNodeMapping", -700, -200)
    mp.name = "wave_map"
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    nz = L._node(nt, "ShaderNodeTexNoise", -500, -200)
    nz.inputs["Scale"].default_value = 0.9
    nz.inputs["Detail"].default_value = 10.0
    nz.inputs["Roughness"].default_value = 0.62
    nt.links.new(mp.outputs[0], nz.inputs[0])
    bp = L._node(nt, "ShaderNodeBump", -250, -200)
    bp.inputs["Strength"].default_value = 0.35
    bp.inputs["Distance"].default_value = 0.25
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    return L.from_bm("ocean", bm, m)


def canopy_mat():
    """Ringsail canopy: 68 gores, alternating orange and white panels, with the slots between the sail rings."""
    m, p = L.principled("canopy", "#f2efe6", 0.0, 0.7)
    L._set(p, "Subsurface Weight", 0.0)
    nt = m.node_tree
    tc = L._node(nt, "ShaderNodeTexCoord", -1100, 0)
    sep = L._node(nt, "ShaderNodeSeparateXYZ", -900, 0)
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    at = L._node(nt, "ShaderNodeMath", -700, 100, operation="ARCTAN2")
    nt.links.new(sep.outputs["Y"], at.inputs[0])
    nt.links.new(sep.outputs["X"], at.inputs[1])
    g = L._node(nt, "ShaderNodeMath", -550, 100, operation="MULTIPLY")
    g.inputs[1].default_value = 34.0 / (2 * math.pi)
    nt.links.new(at.outputs[0], g.inputs[0])
    fr = L._node(nt, "ShaderNodeMath", -400, 100, operation="FRACT")
    nt.links.new(g.outputs[0], fr.inputs[0])
    gt = L._node(nt, "ShaderNodeMath", -250, 100, operation="GREATER_THAN")
    gt.inputs[1].default_value = 0.5
    nt.links.new(fr.outputs[0], gt.inputs[0])
    mx = L._node(nt, "ShaderNodeMix", -100, 200)
    mx.data_type = "RGBA"
    mx.inputs["A"].default_value = L.hexlin("#f1eee6")
    mx.inputs["B"].default_value = L.hexlin("#e2561f")
    nt.links.new(gt.outputs[0], mx.inputs["Factor"])
    nt.links.new(mx.outputs["Result"], p.inputs["Base Color"])
    # ring slots: thin dark bands by distance from the apex
    ln = L._node(nt, "ShaderNodeVectorMath", -700, -150, operation="LENGTH")
    nt.links.new(tc.outputs["Object"], ln.inputs[0])
    sc = L._node(nt, "ShaderNodeMath", -550, -150, operation="MULTIPLY")
    sc.inputs[1].default_value = 1.0 / 1.6
    nt.links.new(ln.outputs["Value"], sc.inputs[0])
    f2 = L._node(nt, "ShaderNodeMath", -400, -150, operation="FRACT")
    nt.links.new(sc.outputs[0], f2.inputs[0])
    slot = L._node(nt, "ShaderNodeMath", -250, -150, operation="LESS_THAN")
    slot.inputs[1].default_value = 0.06
    nt.links.new(f2.outputs[0], slot.inputs[0])
    inv = L._node(nt, "ShaderNodeMath", -100, -150, operation="SUBTRACT")
    inv.inputs[0].default_value = 1.0
    nt.links.new(slot.outputs[0], inv.inputs[1])
    nt.links.new(inv.outputs[0], p.inputs["Alpha"])
    L._blend(m, dithered=True)
    return m


def canopy(name, mat, open_=1.0, n=48):
    """Dome in local coords: apex at (0, 0, H), skirt ring at z = 0, radius R (inflated) with scalloped gores."""
    R = R_CH * (0.25 + 0.75 * open_)
    H = R_CH * (0.62 - 0.22 * open_)
    prof = []
    for i in range(13):
        a = math.pi / 2 * i / 12
        prof.append((R * math.sin(a) + 1e-3, H * math.cos(a)))
    ob = L.lathe(name, prof, mat, n=n, smooth=True)
    sol = ob.modifiers.new("t", "SOLIDIFY")
    sol.thickness = 0.03
    # scallops: each gore bulges outward between the radial seams
    for v in ob.data.vertices:
        a = math.atan2(v.co.y, v.co.x)
        r = math.hypot(v.co.x, v.co.y)
        if r > 0.01:
            b = 1.0 + 0.025 * abs(math.sin(a * n / 2.0))
            v.co.x *= b
            v.co.y *= b
    return ob, R, H


def build(alt=None, splash=None, open_=None, chutes=True, sun=2.6, **_):
    """alt: [[s, metres]] height of the capsule's heat shield above mean sea level (default: falls at 9 m/s until it
    meets the water at `splash`).  open_: [[s, 0..1]] canopy inflation.  splash: s of splashdown."""
    parts, anchors, anim, free = {}, {}, [], {}
    oc = ocean()
    parts["ocean"] = [oc]
    M = SP.mats()
    cmp, cma = SP.build_cm(M)
    cm = cmp["cm"][0]
    # stand the capsule up: its axis X -> Z, heat shield down; the shield's lowest point is x = -0.43
    L.transform(cm, Matrix.Rotation(math.radians(-90), 4, "Y") @ Matrix.Translation((0.43, 0, 0)))
    parts["cm"] = [cm]
    can_m = canopy_mat()
    rig = []
    canopies = []
    t_splash = float(splash) * L.SECONDS if splash is not None else None
    at = L.track(alt) if alt is not None else None
    ot = L.track(open_ if open_ is not None else 1.0)
    tops = []
    for i in range(3 if chutes else 0):
        az = math.radians(90 + 120 * i)
        tilt = math.radians(17)
        ob, R, H = canopy(f"canopy{i}", can_m, 1.0)
        canopies.append((ob, az, tilt))
    risers_m = L.simple("riser", "#e8e3d4", 0.0, 0.8)
    rcu = bpy.data.curves.new("risers", "CURVE")
    rcu.dimensions = "3D"
    rcu.bevel_depth = 0.03
    rcu.bevel_resolution = 1
    rcu.materials.append(risers_m)
    riser_obj = L.link(bpy.data.objects.new("risers", rcu))
    parts["canopies"] = [c for c, _, _ in canopies]
    parts["risers"] = [riser_obj]
    free["canopies"] = "parachutes filled with air, holding the capsule up"
    free["risers"] = "suspension lines between the canopies and the capsule"
    free["cm"] = "hanging under its parachutes"
    rng = np.random.default_rng(4)
    ns = 900
    spm = L.simple("spray", "#f4f7f8", 0.0, 0.2, Alpha=0.85)
    L._blend(spm)
    sob, sbase = L.particle_mesh("spray", ns, spm, 0.05, "tet")
    s_ang = rng.uniform(0, 2 * math.pi, ns)
    s_v = rng.uniform(2.0, 9.0, ns)
    s_el = rng.uniform(math.radians(35), math.radians(80), ns)
    s_r0 = rng.uniform(1.3, 2.0, ns)
    parts["spray"] = [sob]
    free["spray"] = "water thrown up by the splashdown"
    rbase = None
    ocv = np.empty(len(oc.data.vertices) * 3, np.float32)
    oc.data.vertices.foreach_get("co", ocv)
    ocv = ocv.reshape(-1, 3)
    ccache = {}

    def _alt(s, t):
        tl = t - L.T0
        if at is not None:
            return at(s)
        if t_splash is None:
            return 60.0 - V_DESC * tl
        return max(0.0, V_DESC * (t_splash - tl))

    def _anim(s, t):
        tl = t - L.T0
        Pv = ocv.copy()
        Pv[:, 2] = wave_height(Pv[:, 0], Pv[:, 1], t)
        oc.data.vertices.foreach_set("co", Pv.ravel())
        oc.data.update()
        mp = oc.active_material.node_tree.nodes.get("wave_map")
        if mp:
            mp.inputs["Location"].default_value = (t * 0.35, t * 0.12, t * 0.08)
        a = _alt(s, t)
        h0 = float(wave_height(np.array([0.0]), np.array([0.0]), t)[0])
        floated = t_splash is not None and tl >= t_splash
        if floated:                                        # floats with ~0.9 m of the shield under, bobbing and rocking
            d = tl - t_splash
            z = h0 - 0.9 - 0.7 * math.exp(-d / 0.35) * math.sin(min(math.pi, d / 0.35 * math.pi))
            hx = float(wave_height(np.array([2.0]), np.array([0.0]), t)[0]) - float(wave_height(np.array([-2.0]), np.array([0.0]), t)[0])
            rock = Matrix.Rotation(math.atan2(hx, 4.0) * 0.8 + 0.05 * math.sin(d * 1.3), 4, "Y")
        else:
            z = a
            rock = Matrix.Rotation(0.03 * math.sin(tl * 0.9), 4, "X")
        cm.matrix_world = Matrix.Translation((0, 0, z)) @ rock
        top = Vector((0, 0, z + 3.66))
        # canopies: above the capsule, spread at 120 deg, tilted out; after splashdown they sag onto the sea
        op = ot(s)
        verts, edges = [], []
        for i, (ob, az, tilt) in enumerate(canopies):
            key = round(op, 2)
            if ccache.get((i, "k")) != key:
                nb, R, H = canopy("tmp_canopy", can_m, op)
                dg = bpy.context.evaluated_depsgraph_get()
                me = bpy.data.meshes.new_from_object(nb.evaluated_get(dg))
                bpy.data.objects.remove(nb)
                old = ob.data
                ob.modifiers.clear()
                ob.data = me
                if old.users == 0:
                    bpy.data.meshes.remove(old)
                ccache[(i, "k")] = key
                ccache[(i, "RH")] = (R, H)
            R, H = ccache[(i, "RH")]
            sag = 0.0
            if floated:
                sag = min(1.0, (tl - t_splash) / 6.0)
            dirv = Vector((math.cos(az) * math.sin(tilt), math.sin(az) * math.sin(tilt), math.cos(tilt)))
            skirt_c = top + dirv * (RISER * (1 - 0.35 * sag)) + Vector((math.cos(az), math.sin(az), 0)) * 6.0 * sag
            skirt_c.z = max(skirt_c.z - 30.0 * sag, h0 + 1.0)
            Rm = Vector((0, 0, 1)).rotation_difference(dirv).to_matrix().to_4x4()
            ob.matrix_world = Matrix.Translation(skirt_c) @ Rm @ Matrix.Diagonal((1, 1, 1 - 0.7 * sag, 1))
            # 12 riser lines from the skirt to the capsule's top
            for k in range(12):
                b = 2 * math.pi * k / 12
                p = skirt_c + Rm.to_3x3() @ Vector((R * math.cos(b), R * math.sin(b), 0.0))
                verts += [tuple(top), tuple(p)]
                edges.append((len(verts) - 2, len(verts) - 1))
        rcu.splines.clear()
        for a_, b_ in edges:
            sp_ = rcu.splines.new("POLY")
            sp_.points.add(1)
            sp_.points[0].co = (*verts[a_], 1.0)
            sp_.points[1].co = (*verts[b_], 1.0)
        # spray
        if t_splash is not None:
            d = tl - t_splash
            if d >= 0:
                vh = s_v * np.cos(s_el)
                vz = s_v * np.sin(s_el)
                r = s_r0 + vh * d
                zz = h0 + vz * d - 4.905 * d * d
                pos = np.stack([r * np.cos(s_ang), r * np.sin(s_ang), zz], 1)
                sc = (zz > h0 - 0.2).astype(float) * (1.0 + d * 0.5)
            else:
                pos = np.zeros((ns, 3))
                sc = np.zeros(ns)
            L.set_particles(sob, sbase, pos, sc)
        else:
            L.set_particles(sob, sbase, np.zeros((ns, 3)), np.zeros(ns))
    anim.append(_anim)
    anchors.update({"cm": (2.0, -2.0, 2.5), "chutes": (0.0, -8.0, 45.0), "sea": (20.0, -15.0, 0.5)})

    def _env():
        L.hide_studio()
        L.world_grad("#5e8fbf", "#1a3550", "#b9cfe0", strength=1.0)
        L.light("sun", "SUN", (0, 0, 10), (-0.5, 0.7, -0.6), sun, "#fff4e4", 1.0)
    mist = {"color": "#a9bfd2", "start": 80.0, "depth": 1200.0, "max": 0.75, "falloff": "LINEAR"}
    embed = {"cm": "the capsule floats with its heat shield in the water", "spray": "water leaving the sea surface",
             "canopies": "settling onto the water"}
    return L.finish(parts, anchors, {}, anim, after=[_env], free=free, ground=["ocean"], floor_z=-1.0, embed_ok=embed,
                    self_group={"risers": "suspension lines", "canopies": "three separate canopies", "spray": "drops"},
                    mist=mist, clip=(0.1, 3000.0))
