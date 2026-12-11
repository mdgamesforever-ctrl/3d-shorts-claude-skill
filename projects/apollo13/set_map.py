"""Set "map": the free-return trajectory, drawn as a diagram (NOT to scale: the Moon is drawn 12 Earth radii away instead
of 60, both bodies at their true relative size).  A glowing line draws itself out from Earth, swings around the far
side of the Moon and heads home; a small bright marker rides its tip.
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L
import set_space as SP

RE = 1.0
RM = 0.273
DM = 12.0


def path_points(n=400):
    """Free-return figure-eight seen from above: out from Earth's upper side to the Moon's lower side, around the far
    side, back across the outbound leg to Earth's lower side."""
    r = RM + 0.42
    pts = []
    for i in range(n + 1):
        u = i / n
        if u < 0.42:
            v = u / 0.42
            pts.append((1.1 + (DM - 1.1) * v, 0.45 * (1 - v) - r * v - 0.35 * math.sin(math.pi * v), 0.0))
        elif u < 0.62:
            v = (u - 0.42) / 0.20
            pts.append((DM + r * math.sin(math.pi * v), -r * math.cos(math.pi * v), 0.0))
        else:
            v = (u - 0.62) / 0.38
            pts.append((DM + (1.1 - DM) * v, r * (1 - v) - 0.45 * v + 0.35 * math.sin(math.pi * v), 0.0))
    P = np.array(pts)
    for _ in range(20):
        P[1:-1] = P[1:-1] * 0.5 + (P[:-2] + P[2:]) * 0.25
    return P


def build(draw=1.0, marker=True, moon_spin=0.0, **_):
    """draw: [[s, 0..1]] how much of the path is drawn (the marker rides the tip)."""
    parts, anchors, anim, free = {}, {}, [], {}
    E = _body_earth()
    Mn = _body_moon()
    parts["earth"] = E
    parts["moon"] = Mn
    P = path_points()
    cu = bpy.data.curves.new("free_return", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.035
    cu.bevel_resolution = 3
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(P) - 1)
    for i, p in enumerate(P):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
    line = bpy.data.objects.new("free_return", cu)
    L.link(line)
    cu.materials.append(L.emit("path_glow", "#ffcf5a", 6.0))
    parts["path"] = [line]
    dk = L.track(draw)
    mk = L.uv_sphere("marker", (0, 0, 0), 0.09, L.emit("marker_glow", "#ffffff", 14.0), seg=16, rings=8)
    parts["marker"] = [mk]
    cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    cum /= cum[-1]

    def _draw(s, t):
        d = max(0.001, dk(s))
        cu.bevel_factor_end = d
        i = int(np.searchsorted(cum, d))
        i = min(len(P) - 1, max(0, i))
        mk.location = tuple(P[i])
        mk.hide_render = not marker or d < 0.003
    anim.append(_draw)
    anchors.update({"earth": (0.0, -1.3, 0.6), "moon": (DM, -0.6, 0.4), "far_side": (DM + 0.9, 0.0, 0.2),
                    "path": tuple(P[len(P) // 5] + np.array([0, -0.3, 0.2]))})
    for k in parts:
        free[k] = "diagram: Earth, Moon and the path in space"

    def _env():
        L.env_space(sun=4.0, sun_dir=(0.3, -0.5, 0.8), fill=0.25, stars=0.3)
    return L.finish(parts, anchors, {"path": [tuple(p) for p in P[::10]]}, anim, after=[_env], free=free, floor_z=None,
                    embed_ok={"marker": "the spacecraft dot rides on the drawn trajectory line (a diagram)"},
                    self_group={}, clip=(0.05, 500.0))


def _body_earth():
    objs = SP.earth(0.0, 0.0, 2 * math.degrees(math.atan(RE / 1000.0)), dist=1000.0)
    for o in objs:
        L.transform(o, Matrix.Translation((-1000.0, 0, 0)))
    return objs


def _body_moon():
    objs = SP.moon(0.0, 0.0, 2 * math.degrees(math.atan(RM / 1000.0)), dist=1000.0)
    for o in objs:
        L.transform(o, Matrix.Translation((-1000.0 + DM, 0, 0)))
    return objs
