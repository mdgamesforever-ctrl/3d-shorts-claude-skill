"""Set "shelf": October 1968, the factory.  Service module 106 (built for Apollo 10) stands upright on its work stand with
the bay 4 panel off.  An overhead crane and a yellow lifting fixture raise the oxygen shelf (with oxygen tanks 1 and 2);
a bolt nobody removed still holds it, the fixture breaks, and the shelf drops about 2 in (5 cm) back onto its supports.

Physics kept: the 5 cm fall takes 0.1 s (free fall, z = z0 - g t^2 / 2), then a short, stiff rebound of a few mm (metal
on metal); the slings go slack and swing; the tanks ride rigidly with the shelf.
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L
import set_space as SP
import set_tank as T

AFT = 3.30                                             # height of the SM's aft bulkhead above the factory floor
G = 9.81


def to_factory():
    """Space coords (axis X) -> upright SM in the factory (axis Z), aft bulkhead at z = AFT."""
    return Matrix.Translation((0, 0, AFT - SP.SM_X0)) @ Matrix.Rotation(math.radians(-90), 4, "Y")


def build(phase="lift", lift=None, drop=None, install=None, **_):
    """phase lift: lift [[s, metres]] raises the shelf; drop: s when the fixture breaks (the shelf falls back).
    install [[s, metres above its seat]]: the shelf (tanks fitted) is lowered into a new SM (Apollo 13's)."""
    M = SP.mats()
    parts, anchors, anim, free = {}, {}, [], {}
    P, A = SP.build_sm(M, panel="off", interior=True, damage=False, fuel_cells=False)
    for o in P.pop("bay4_panel"):
        bpy.data.objects.remove(o)
    for k in ("hga",):                                     # stowed in the factory
        for o in P.pop(k, []):
            bpy.data.objects.remove(o)
    Mf = to_factory()
    for v in P.values():
        for o in v:
            L.transform(o, Mf)
    parts.update(P)
    for k, v in A.items():
        anchors[k] = tuple(Mf @ Vector(v))
    # factory floor, back wall, work stand (ring under the aft bulkhead, six legs)
    fl, p = L.principled("factory_floor", "#a9aba6", 0.0, 0.4)
    nt = fl.node_tree
    nz = L._noise(nt, L._coords(nt, (0.5, 0.5, 0.5)), 3.0, 8.0, 0.6)
    nt.links.new(L._maprange(nt, nz.outputs["Fac"], 0.25, 0.55, fa=0.3, fb=0.7), p.inputs["Roughness"])
    floor = L.box("factory_floor", (0, 0, -0.05), (60, 60, 0.1), fl)
    wall = L.box("factory_wall", (0, 9.0, 6.0), (60, 0.2, 12.0), L.paint("curtain", "#dfe1de", 0.85, 0.05, 0.5))
    parts["floor"] = [floor, wall]
    stand_m = L.paint("stand_blue", "#2f5d8a", 0.45, 0.08)
    st = [L.lathe("stand_ring", [(1.70, AFT - 0.25), (2.0, AFT - 0.25), (2.0, AFT - 0.02), (1.70, AFT - 0.02), (1.70, AFT - 0.25)],
                  stand_m, n=96, smooth=False)]
    for k in range(6):
        a = math.radians(30 + 60 * k)
        top = Vector((1.85 * math.cos(a), 1.85 * math.sin(a), AFT - 0.25))
        bot = Vector((2.6 * math.cos(a), 2.6 * math.sin(a), 0.0))
        st.append(L.cyl(f"stand_leg{k}", bot, top, 0.07, stand_m, n=12))
        st.append(L.box(f"stand_pad{k}", tuple(bot + Vector((0, 0, 0.02))), (0.3, 0.3, 0.04), stand_m))
    parts["work_stand"] = [L.join(st, "work_stand")]
    # crane: a girder across the bay, a hook block, the cable, and the yellow lifting fixture with four slings
    shelf_objs = [o for k in ("o2_shelf", "o2_tank_1", "o2_tank_2") for o in parts.get(k, [])]
    sc = Vector(SP._pol(1.28, -90, SP.SHELF_O2))
    sc = Mf @ sc                                           # shelf centre in the factory
    zf = sc.z + 1.45
    yel = L.paint("fixture_yellow", "#d9a514", 0.5, 0.1)
    gir = L.box("crane_girder", (0, sc.y, 11.2), (24, 0.5, 0.7), L.paint("crane", "#4b4f52", 0.5))
    cols = [L.box(f"crane_col{i}", (x, sc.y, 5.45), (0.5, 0.5, 10.9), L.paint("crane_c", "#4b4f52", 0.5)) for i, x in enumerate((-11.5, 11.5))]
    parts["crane"] = [L.join([gir] + cols, "crane")]
    corners = [Vector((sc.x + dx, sc.y + dy, sc.z)) for dx, dy in ((-0.62, -0.32), (0.62, -0.32), (-0.42, 0.38), (0.42, 0.38))]
    fix = [L.box("fixture_beam_a", (sc.x, sc.y, zf), (1.5, 0.12, 0.12), yel),
           L.box("fixture_beam_b", (sc.x, sc.y, zf), (0.12, 0.9, 0.12), yel),
           L.cyl("fixture_eye", (sc.x, sc.y, zf + 0.06), (sc.x, sc.y, zf + 0.22), 0.05, yel, n=16)]
    fixture = L.join(fix, "lifting_fixture")
    hook = L.join([L.cyl("hook_block", (sc.x, sc.y, zf + 0.22), (sc.x, sc.y, zf + 0.55), 0.13, L.paint("hook_red", "#a3241b", 0.5), n=24),
                   L.cyl("crane_cable", (sc.x, sc.y, zf + 0.55), (sc.x, sc.y, 10.85), 0.012, L.metal("cable", "#55585a", 0.5), n=8)],
                  "hook_and_cable")
    lugs = [L.box(f"lift_lug{i}", tuple(c + Vector((0, 0, 0.03))), (0.08, 0.08, 0.06), yel) for i, c in enumerate(corners)]
    parts["o2_shelf"] = parts.get("o2_shelf", []) + lugs
    shelf_objs += lugs
    sling_m = L.metal("sling", "#6d6f70", 0.45)
    slings = [L.tube_path(f"sling{i}", [c + Vector((0, 0, 0.06)), Vector((sc.x + (c.x - sc.x) * 0.4, sc.y + (c.y - sc.y) * 0.4, zf - 0.06))],
                          0.008, sling_m, n=8) for i, c in enumerate(corners)]
    parts["fixture"] = [fixture, hook]
    parts["slings"] = slings
    anchors["fixture"] = (sc.x - 0.8, sc.y - 0.3, zf)
    anchors["shelf"] = (sc.x, sc.y - 0.75, sc.z)
    anchors["tank2"] = anchors.get("o2_tank_2")
    lt = L.track(lift if lift is not None else 0.0)
    it = L.track(install) if install is not None else None
    t_drop = float(drop) * L.SECONDS if drop is not None else None
    sling_base = [[Vector(v.co) for v in sg.data.vertices] for sg in slings]
    rig = [fixture, hook]

    def _lift(s, t):
        tl = t - L.T0
        z = lt(s)
        broken = t_drop is not None and tl >= t_drop
        if broken:
            z0 = lt(t_drop / max(1e-6, L.SECONDS))
            d = tl - t_drop
            tf = math.sqrt(2 * z0 / G) if z0 > 0 else 0.0
            if d < tf:
                z = z0 - 0.5 * G * d * d
            else:                                           # landed: a stiff rebound of a few mm, gone in a tenth of a second
                d2 = d - tf
                z = 0.004 * math.exp(-d2 / 0.03) * abs(math.sin(d2 * 2 * math.pi * 14))
            rig_z = z0
        else:
            rig_z = z
        if it is not None:
            z = it(s)
            rig_z = z
        for o in shelf_objs:
            o.matrix_world = Matrix.Translation((0, 0, z))
        for o in rig:
            o.matrix_world = Matrix.Translation((0, 0, rig_z + (0.02 * math.exp(-(tl - t_drop) / 0.25) *
                                                                math.sin((tl - t_drop) * 11) if broken else 0.0)))
        for sg, base in zip(slings, sling_base):            # lower ends follow the lugs until the fixture breaks, then swing free
            co = []
            for v in base:
                lower = v.z < sc.z + 0.5
                if lower and broken:
                    d = tl - t_drop
                    sw = 0.06 * math.exp(-d / 0.8) * math.sin(d * 4.2)
                    co.append((v.x + sw, v.y + sw * 0.4, v.z + rig_z + 0.05 * min(1.0, d / 0.1)))
                else:
                    co.append((v.x, v.y, v.z + (z if lower else rig_z)))
            sg.data.vertices.foreach_set("co", np.array(co, np.float32).ravel())
            sg.data.update()
    anim.append(_lift)

    def _env():
        L.hide_studio()
        L.world_grad("#c9ced2", "#6a6f73", strength=0.45)
        for i, x in enumerate((-3.0, 0.0, 3.0)):
            L.light(f"fluor{i}", "AREA", (x, -2.0, 10.0), (x, -2.0, 0), 650, "#eef4ff", size=2.6)
        L.light("fill_f", "AREA", (-6, -9, 5.0), (0, 0, 5.0), 420, "#fff3e6", size=5)
        L.light("rim_f", "AREA", (5, 6, 8.0), (0, 0, 6.0), 300, "#e6eeff", size=4)
    free["slings"] = "wire slings hanging from the lifting fixture (they go slack when it breaks)"
    embed = {"o2_shelf": "shelf seated on its support clips", "o2_tank_1": "tank in its shelf mount",
             "o2_tank_2": "tank in its shelf mount", "work_stand": "the SM's aft bulkhead rests on the stand",
             "sps": "engine bell hangs inside the stand", "slings": "slings shackled to the lugs and the fixture",
             "fixture": "fixture eye on the hook", "crane": "columns stand on the floor", "bay_structure": "SM structure",
             "rcs": "bolted to the skin", "sm_body": "on its stand", "h2_tank": "in its mount"}
    return L.finish(parts, anchors, {}, anim, after=[_env], free=free, ground=["floor"], floor_z=0.0, embed_ok=embed,
                    self_group={"slings": "four separate slings"}, clip=(0.02, 300.0))
