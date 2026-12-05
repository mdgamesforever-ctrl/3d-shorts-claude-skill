"""Hero: an automatic shut-off fuel nozzle in a car's filler neck, with the fuel tank below (half-section cutaway).

Scene units: 1 = 10 cm.  The nozzle's long axis is world X (spout at +X), Z is up, the camera looks from +Y.
Everything that is sliced open is built as two halves: the far half (y <= 0, kept) and the near half (y >= 0), which
slides away on "Let's cut it open" (before that the two halves together look like the uncut object).  Section faces get
the material's own "cut" variant (bright machined aluminium, steel, rubber), never a flat colour.

Mechanism (US 2,582,195 Duerr; later OPW-type patents):
  * main valve: a poppet on a seat, held shut by the main spring; its stem sticks out under the body
  * the handle (lever) pivots at its front end on the latch plunger; squeezing it lifts the stem -> valve opens
  * three steel balls in the plunger wall rest on a ledge in the body, held outward by a pin through the middle
  * just past the valve the flow squeezes through a venturi; a port at its throat sucks on a chamber closed by a
    flexible diaphragm; a thin tube runs from that chamber down the spout to a small hole near the tip
  * while air enters the hole the suction stays low; when fuel covers the hole the suction lifts the diaphragm,
    which lifts the pin; the pin's thin spot lets the balls slip inward, the plunger drops, the handle loses its
    pivot and the main spring slams the valve shut.  Releasing the handle lets the plunger spring push the plunger
    back up and the balls lock again.

Everything moves as a pure function of the Short's time t (the narration timeline read from out/gaspump/timing.json),
so every shot shows the same continuous story.  Between "Until it covers the hole" and "Click" the fluids run in slow
motion (the real trip takes a fraction of a second); the mechanism moves line by line in that slowed time.
The flash-forward shot passes hero_args {"tau_offset": <length of the Short>} so it shows the moment just after the
last frame (topping off: the fuel covers the hole again and the valve snaps shut) - the video loops seamlessly.

hero_args: view (camera framing region, see VIEWS), tau_offset (seconds added to t).
"""
import bpy, bmesh, math, os, json
import numpy as np
from mathutils import Vector, Matrix
import kit
import studio as S

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
FPS = 30


# ====================================================================== small math
def sm(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ramp(t, t0, t1):
    return sm((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t1)


def keys(t, kf):
    """Piecewise smooth interpolation through [(time, value), ...] (smoothstep between keys, held outside)."""
    if t <= kf[0][0]:
        return kf[0][1]
    for (t0, v0), (t1, v1) in zip(kf, kf[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * sm((t - t0) / (t1 - t0))
    return kf[-1][1]


def lin_keys(t, kf):
    if t <= kf[0][0]:
        return kf[0][1]
    for (t0, v0), (t1, v1) in zip(kf, kf[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return kf[-1][1]


def hexl(h):
    return kit.hexlin(h)


# ====================================================================== materials
_M = {}


def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def _inp(p, names, v):
    for n in (names if isinstance(names, (list, tuple)) else [names]):
        if n in p.inputs:
            try:
                p.inputs[n].default_value = v
                return
            except Exception:
                pass


def material(name, col, metal=0.0, rough=0.5, transmission=0.0, ior=1.45, alpha=1.0, emission=None, estr=0.0,
             brushed=0.0, grain=0.0, coat=0.0, spec=0.5, absorb=None, ripple=False, sss=0.0):
    if name in _M:
        return _M[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    try:
        m.surface_render_method = "BLENDED" if (alpha < 1 or transmission > 0) else "DITHERED"
    except Exception:
        pass
    nt = m.node_tree
    p = _bsdf(m)
    _inp(p, "Base Color", hexl(col))
    _inp(p, "Metallic", metal)
    _inp(p, "Roughness", rough)
    _inp(p, ["Transmission Weight", "Transmission"], transmission)
    _inp(p, "IOR", ior)
    _inp(p, "Alpha", alpha)
    _inp(p, ["Specular IOR Level", "Specular"], spec)
    _inp(p, ["Coat Weight", "Clearcoat"], coat)
    if sss:
        _inp(p, ["Subsurface Weight", "Subsurface"], sss)
    if emission:
        _inp(p, ["Emission Color", "Emission"], hexl(emission))
        _inp(p, "Emission Strength", estr)
    if brushed or grain:
        # fine streaks along X (brushed aluminium) or a fine isotropic grain (rubber, cast surfaces)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (6.0, 260.0, 260.0) if brushed else (90.0, 90.0, 90.0)
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 1.0
        nz.inputs["Detail"].default_value = 6.0
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
        mr = nt.nodes.new("ShaderNodeMapRange")
        amp = brushed or grain
        mr.inputs["To Min"].default_value = max(0.02, rough - amp)
        mr.inputs["To Max"].default_value = rough + amp
        nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], p.inputs["Roughness"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = 0.06 if brushed else 0.12
        bp.inputs["Distance"].default_value = 0.002
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    if ripple:
        # moving surface ripples: 4D noise, W driven per frame from the hero's animate()
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.noise_dimensions = "4D"
        nz.inputs["Scale"].default_value = 6.0
        nz.inputs["Detail"].default_value = 3.0
        nz.name = "ripple"
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = 0.35
        bp.inputs["Distance"].default_value = 0.01
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    if absorb:
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        va = nt.nodes.new("ShaderNodeVolumeAbsorption")
        va.inputs["Color"].default_value = hexl(absorb[0])
        va.inputs["Density"].default_value = absorb[1]
        nt.links.new(va.outputs[0], out.inputs["Volume"])
    _M[name] = m
    return m


def mats():
    return {
        "alu": material("np_alu", "#c3c8cc", 1.0, 0.30, brushed=0.07),
        "alu_cut": material("np_alu_cut", "#dfe2e4", 1.0, 0.17, grain=0.03),
        "bore": material("np_bore", "#a9afb3", 1.0, 0.36, grain=0.04),
        "rubber": material("np_rubber", "#111214", 0.0, 0.72, spec=0.35, grain=0.08),
        "rubber_cut": material("np_rubber_cut", "#18191b", 0.0, 0.85, spec=0.25, grain=0.1),
        "steel": material("np_steel", "#c9cdd1", 1.0, 0.20),
        "steel_cut": material("np_steel_cut", "#e3e6e8", 1.0, 0.13, grain=0.02),
        "ball": material("np_ball", "#dde1e4", 1.0, 0.05),
        "spring": material("np_spring", "#aeb3b7", 1.0, 0.26),
        "lever": material("np_lever", "#5d646a", 1.0, 0.34, grain=0.05),
        "seal": material("np_seal", "#0e0f10", 0.0, 0.6, spec=0.3),
        "diaphragm": material("np_diaphragm", "#6b5a45", 0.0, 0.42, transmission=0.55, ior=1.45, sss=0.0, spec=0.4),
        "fuel": material("np_fuel", "#f0a531", 0.0, 0.02, transmission=1.0, ior=1.39, absorb=("#e28a1c", 0.35), spec=0.5),
        "fuel_top": material("np_fuel_top", "#f0a531", 0.0, 0.02, transmission=1.0, ior=1.39, absorb=("#e28a1c", 0.35),
                             spec=0.5, ripple=True),
        "bubble": material("np_bubble", "#ffffff", 0.0, 0.0, transmission=1.0, ior=0.72, spec=0.5),
        "air": material("np_air", "#e9fbff", 0.0, 0.3, alpha=0.55, emission="#dff7ff", estr=0.9),
        "tank": material("np_tank", "#8c9195", 1.0, 0.42, grain=0.06),
        "tank_cut": material("np_tank_cut", "#d3d7da", 1.0, 0.2),
        "plastic": material("np_plastic", "#1c1e20", 0.0, 0.5, spec=0.45, grain=0.05),
        "charcoal": material("np_charcoal", "#0c0c0c", 0.0, 0.92, grain=0.2),
    }


# ====================================================================== mesh building
COLL = None


def link(ob):
    (COLL or bpy.context.scene.collection).objects.link(ob)
    return ob


def bm_to_obj(bm, name, mat_list, smooth=True, auto=True):
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mat_list:
        me.materials.append(m)
    if smooth:
        me.shade_smooth()
        if auto:
            try:
                me.set_sharp_from_angle(angle=math.radians(40))
            except Exception:
                pass
    ob = bpy.data.objects.new(name, me)
    return link(ob)


def revolve(bm, prof, origin, axis, a0, a1, steps, edge_mat=None, cap_mat=1, base_mat=0):
    """Revolve a closed 2D polygon prof [(r, s)] about the axis through origin (axis 'z' or 'x').  Angle phi measured
    so that y = r*sin(phi): [pi, 2pi] = far half (y <= 0), [0, pi] = near half, [0, 2pi] = whole.  Partial revolves get
    ngon caps (cap_mat).  edge_mat[i] = material of the faces swept by profile edge i."""
    ox, oy, oz = origin
    full = abs((a1 - a0) - 2 * math.pi) < 1e-6
    n = steps if full else steps + 1
    rings = []
    for k in range(n):
        ph = a0 + (a1 - a0) * k / steps
        c, s_ = math.cos(ph), math.sin(ph)
        ring = []
        for r, s in prof:
            if axis == "z":
                p = (ox + r * c, oy + r * s_, oz + s)
            else:
                p = (ox + s, oy + r * s_, oz + r * c)
            ring.append(bm.verts.new(p))
        rings.append(ring)
    m = len(prof)
    for k in range(steps):
        A, B = rings[k], rings[(k + 1) % n]
        for i in range(m):
            j = (i + 1) % m
            vs = [A[i], A[j], B[j], B[i]]
            if len(set(v.co.to_tuple(6) for v in vs)) < 3:
                continue
            try:
                f = bm.faces.new(vs)
                f.material_index = edge_mat[i] if edge_mat else base_mat
            except ValueError:
                pass
    if not full:
        for ring in (rings[0], rings[-1]):
            try:
                f = bm.faces.new(ring)
                f.material_index = cap_mat
                f.smooth = False
            except ValueError:
                pass


def frames_along(P):
    """Rotation-minimising frames (T, U, V) along a polyline; V starts as +Y (for paths in the XZ plane V stays +Y)."""
    P = np.asarray(P, float)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    V = np.zeros_like(P)
    v = np.array([0.0, 1.0, 0.0])
    for i in range(len(P)):
        v = v - T[i] * np.dot(v, T[i])
        v /= np.linalg.norm(v)
        V[i] = v
    U = np.cross(V, T)
    return T, U, V


def sweep(bm, P, sec, cap_mat=1, edge_mat=None, closed_ring=True, caps=True, offs=None):
    """Sweep a closed 2D cross-section polygon sec [(u, v)] (u along U = V x T, v along V) along polyline P.
    sec may also be a function i -> polygon (varying radius).  offs: optional per-point (du, dv) centre offset."""
    T, U, V = frames_along(P)
    rings = []
    for i, p in enumerate(P):
        poly = sec(i) if callable(sec) else sec
        du, dv = offs[i] if offs is not None else (0.0, 0.0)
        rings.append([bm.verts.new(tuple(p + (u + du) * U[i] + (v + dv) * V[i])) for u, v in poly])
    m = len(rings[0])
    for k in range(len(P) - 1):
        A, B = rings[k], rings[k + 1]
        for i in range(m if closed_ring else m - 1):
            j = (i + 1) % m
            try:
                f = bm.faces.new([A[i], A[j], B[j], B[i]])
                f.material_index = edge_mat[i] if edge_mat else 0
            except ValueError:
                pass
    if caps:
        for ring in (rings[0][::-1], rings[-1]):
            try:
                f = bm.faces.new(ring)
                f.material_index = cap_mat
                f.smooth = False
            except ValueError:
                pass


def half_annulus(r_out, r_in, n=24, near=False):
    """Cross-section polygon of a half tube wall: outer arc then inner arc back.  Edge flags: 0 = surface, 1 = cut."""
    a0, a1 = (0.0, math.pi) if near else (math.pi, 2 * math.pi)
    outer = [(r_out * math.cos(a0 + (a1 - a0) * k / n), r_out * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]
    if r_in > 0:
        inner = [(r_in * math.cos(a1 - (a1 - a0) * k / n), r_in * math.sin(a1 - (a1 - a0) * k / n)) for k in range(n + 1)]
        poly = outer + inner
        em = [0] * n + [1] + [2] * n + [1]          # 0 outer, 1 section, 2 inner
    else:
        poly = outer
        em = [0] * n + [1]
    return poly, em


def full_circle(r, n=28):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def prism(bm, poly_xz, y0, y1, mat_side=0, mat_y0=0, mat_y1=0):
    lo = [bm.verts.new((x, y0, z)) for x, z in poly_xz]
    hi = [bm.verts.new((x, y1, z)) for x, z in poly_xz]
    n = len(poly_xz)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new([lo[i], lo[j], hi[j], hi[i]])
        f.material_index = mat_side
    f = bm.faces.new(lo[::-1]); f.material_index = mat_y0; f.smooth = False
    f = bm.faces.new(hi); f.material_index = mat_y1; f.smooth = False


def rounded_poly(pts, r, n=5):
    """Round every corner of a closed polygon (xz) with radius r."""
    P = [np.array(p, float) for p in pts]
    out = []
    m = len(P)
    for i in range(m):
        a, b, c = P[i - 1], P[i], P[(i + 1) % m]
        u1, u2 = (a - b), (c - b)
        l1, l2 = np.linalg.norm(u1), np.linalg.norm(u2)
        u1, u2 = u1 / l1, u2 / l2
        rr = min(r, l1 * 0.45, l2 * 0.45)
        p1, p2 = b + u1 * rr, b + u2 * rr
        for k in range(n + 1):
            t = k / n
            q = (1 - t) ** 2 * p1 + 2 * (1 - t) * t * b + t * t * p2
            out.append(tuple(q))
    return out


def cylinder_bm(bm, p0, p1, r, seg=32, mat=0):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    q = d.to_track_quat("Z", "Y")
    M = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length, matrix=M)
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = mat


def sphere_bm(bm, c, r, seg=24, mat=0):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r, matrix=Matrix.Translation(c))
    for f in {f for v in ret["verts"] for f in v.link_faces}:
        f.material_index = mat


def solid(name, fn, mat_list, smooth=True):
    bm = bmesh.new()
    fn(bm)
    return bm_to_obj(bm, name, mat_list, smooth)


def apply_bool(ob, operand, op="DIFFERENCE"):
    """Exact boolean with an object or a collection; result baked into ob's mesh (materials of the cutter kept)."""
    md = ob.modifiers.new("b", "BOOLEAN")
    md.operation = op
    md.solver = "EXACT"
    if isinstance(operand, bpy.types.Collection):
        md.operand_type = "COLLECTION"
        md.collection = operand
    else:
        md.object = operand
    try:
        md.use_self = True
    except Exception:
        pass
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    ob.modifiers.remove(md)
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    return ob


def tmp_collection(objs, name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    for o in objs:
        for uc in list(o.users_collection):
            uc.objects.unlink(o)
        c.objects.link(o)
    c.hide_render = True
    return c


def drop_collection(c):
    for o in list(c.objects):
        me = o.data
        bpy.data.objects.remove(o)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)
    bpy.data.collections.remove(c)


def halves(ob, cutmat, keep_near=True):
    """Split ob at the y = 0 plane -> (far, near).  Section faces get cutmat."""
    big = 50.0
    bxf = solid(ob.name + "_bx", lambda bm: prism(bm, [(-big, -big), (big, -big), (big, big), (-big, big)], 0.0, big), [cutmat], False)
    far = ob.copy(); far.data = ob.data.copy(); link(far); far.name = ob.name + "_far"
    apply_bool(far, bxf, "DIFFERENCE")
    near = None
    if keep_near:
        bxn = solid(ob.name + "_bxn", lambda bm: prism(bm, [(-big, -big), (big, -big), (big, big), (-big, big)], -big, 0.0), [cutmat], False)
        near = ob.copy(); near.data = ob.data.copy(); link(near); near.name = ob.name + "_near"
        apply_bool(near, bxn, "DIFFERENCE")
        bpy.data.objects.remove(bxn)
    bpy.data.objects.remove(bxf)
    bpy.data.objects.remove(ob)
    for o in (far, near):
        if o is None:
            continue
        for p in o.data.polygons:                     # faces on the plane: flat shaded section
            if abs(p.center.y) < 1e-4 and abs(p.normal.y) > 0.99:
                p.use_smooth = False
    return far, near


# ====================================================================== geometry constants
XV, XS = -0.45, 0.45                 # main valve axis, latch (plunger / pin / diaphragm) axis
Z_SEAT = -0.08                       # top of the seat partition
LIFT_MAX = 0.09                      # main valve lift when fully open
ZP0 = -0.90                          # lever pivot (plunger eye) when latched
A_STEM, L_FING = 0.90, 2.0           # pivot -> stem contact, pivot -> finger point
LEV_TOP = 0.045                      # lever top surface above the pivot line
TH_REST = math.radians(-3.0)
TH_TOUCH = math.radians(0.19)
Z_STEM0 = ZP0 + LEV_TOP + A_STEM * math.tan(TH_TOUCH)      # stem tip when the valve is shut
TAN_OPEN = (Z_STEM0 + LIFT_MAX - ZP0 - LEV_TOP) / A_STEM
D_MAX = 0.26                         # plunger drop when tripped
Z_LEDGE = 0.12
R_BALL = 0.035
Z_BALL = 0.149                       # ball centre height when latched
R_LEDGE_BORE = 0.092
Z_DIA = 0.60                         # diaphragm plane
R_DIA = 0.36
PIN_THICK, PIN_THIN = 0.034, 0.013
PIN_TE = Z_BALL - 0.05               # bottom of the thick part (rest)
PIN_TAPER = 0.03
VEN_Z = 0.12
SPOUT0 = np.array([1.0, 0.0, 0.0])
SPOUT_BEND_R, SPOUT_BEND_DEG, SPOUT_STRAIGHT = 0.5, 55.0, 1.3
SP_RO, SP_RI = 0.105, 0.085
TANK_X0, TANK_X1, TANK_Z0, TANK_Z1, TANK_HW, TANK_WALL = 0.0, 3.9, -4.3, -2.5, 0.9, 0.045


def pin_radius(zrel):
    """Pin radius at height zrel measured in the pin's own rest frame (world z when the pin is not raised)."""
    if zrel >= PIN_TE:
        return PIN_THICK
    if zrel >= PIN_TE - PIN_TAPER:
        f = (PIN_TE - zrel) / PIN_TAPER
        return PIN_THICK - (PIN_THICK - PIN_THIN) * sm(f)
    if zrel >= PIN_TE - PIN_TAPER - 0.04:
        return PIN_THIN
    return PIN_THIN + (0.028 - PIN_THIN) * sm((PIN_TE - PIN_TAPER - 0.04 - zrel) / 0.025)


PIN_TIP = PIN_TE - PIN_TAPER - 0.04 - 0.03


def spout_path(n=90):
    pts = []
    x0 = SPOUT0[0]
    xs = 1.35
    for k in range(8):
        pts.append((x0 + (xs - x0) * k / 8, 0.0, 0.0))
    cx, cz = xs, -SPOUT_BEND_R
    for k in range(25):
        a = math.radians(SPOUT_BEND_DEG) * k / 24
        pts.append((cx + SPOUT_BEND_R * math.sin(a), 0.0, cz + SPOUT_BEND_R * math.cos(a)))
    a = math.radians(SPOUT_BEND_DEG)
    d = np.array([math.cos(a), 0.0, -math.sin(a)])
    p = np.array(pts[-1])
    for k in range(1, 40):
        pts.append(tuple(p + d * SPOUT_STRAIGHT * k / 39))
    return np.array(pts), d


SP_P, SP_D = spout_path()
SP_TIP = SP_P[-1]
SP_NOUT = np.array([-SP_D[2], 0.0, SP_D[0]]) * -1.0          # outer side of the bend (up-forward): (0.819, 0, 0.574)
if SP_NOUT[2] < 0:
    SP_NOUT = -SP_NOUT
_seg = np.linalg.norm(np.diff(SP_P, axis=0), axis=1)
SP_S = np.concatenate([[0], np.cumsum(_seg)])
SP_LEN = SP_S[-1]
HOLE_S = SP_LEN - 0.2
HOLE_C = SP_P[np.searchsorted(SP_S, HOLE_S)] + SP_RO * SP_NOUT
HOLE_Z = float(HOLE_C[2])
TUBE_OFF = 0.063
NECK_AX0 = SP_TIP - 1.0 * SP_D - 0.035 * SP_NOUT            # neck mouth centre
NECK_RI, NECK_RO = 0.24, 0.27
NECK_LEN = (NECK_AX0[2] - (TANK_Z1 - 0.07)) / (-SP_D[2])    # reaches just inside the tank top
NECK_END = NECK_AX0 + SP_D * NECK_LEN
VENT_P = np.array([(0.85, 0, TANK_Z1 - 0.02), (0.85, 0, TANK_Z1 + 0.35), (0.78, 0, TANK_Z1 + 0.52), (0.55, 0, TANK_Z1 + 0.6),
                   (-0.05, 0, TANK_Z1 + 0.62), (-0.2, 0, TANK_Z1 + 0.62)])
CAN_X0, CAN_X1, CAN_Z, CAN_R = -1.25, -0.2, TANK_Z1 + 0.62, 0.24


def path_dense(P, step=0.02):
    P = np.asarray(P, float)
    out = [P[0]]
    for a, b in zip(P, P[1:]):
        n = max(1, int(np.linalg.norm(b - a) / step))
        for k in range(1, n + 1):
            out.append(a + (b - a) * k / n)
    return np.array(out)


def smooth_path(P, step=0.02, iters=6):
    D = path_dense(P, step)
    for _ in range(iters):
        D[1:-1] = 0.25 * D[:-2] + 0.5 * D[1:-1] + 0.25 * D[2:]
    return D


def resample(P, n):
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, P[:, k]) for k in range(3)], 1)


VENT_D = smooth_path(VENT_P, 0.02, 10)
HOSE_P = smooth_path([(-0.62, 0, -0.27), (-1.55, 0, 0.30), (-2.15, 0, 0.44), (-2.7, 0, 0.62), (-3.2, 0, 0.95), (-3.6, 0, 1.6),
                      (-3.9, 0, 2.6)], 0.03, 3)
HOSE_EXT = smooth_path([(-2.12, 0, 0.43), (-2.7, 0, 0.62), (-3.2, 0, 0.95), (-3.6, 0, 1.6), (-3.9, 0, 2.6)], 0.03, 8)

VIEWS = {                               # framing regions (x0, x1, z0, z1) for hero_args "view"
    "all": (-2.2, 4.0, -4.45, 0.95),
    "upper": (-2.2, 3.0, -2.75, 0.95),
    "nozzle": (-2.15, 2.65, -1.4, 0.95),
    "body": (-2.1, 1.2, -1.25, 0.9),
    "valve": (-1.0, 0.2, -1.0, 0.55),
    "lever": (-1.85, 0.75, -1.3, -0.2),
    "latch": (0.12, 0.78, -0.25, 0.8),
    "balls": (0.25, 0.65, -0.02, 0.4),
    "pin": (0.2, 0.7, -0.05, 0.72),
    "venturi": (-0.75, 0.35, -0.15, 0.55),
    "chamber": (0.0, 0.95, 0.05, 0.85),
    "diaphragm": (0.02, 0.88, 0.25, 0.82),
    "spout": (0.6, 2.7, -1.45, 0.3),
    "tip": (1.95, 2.75, -1.55, -0.75),
    "neck": (1.45, 3.65, -2.75, -0.25),
    "tank": (-0.3, 4.15, -4.45, -1.0),
    "loop": (-2.0, 3.8, -4.4, 0.9),
    "ff": (-1.35, 2.85, -2.75, 0.85),
    "throat": (-0.42, 0.18, -0.06, 0.32),
    "tipwide": (1.55, 3.05, -1.85, -0.45),
}


# ====================================================================== story timeline
class Story:
    """All motion as a function of tau (seconds into the Short, flash-forward = beyond the end)."""

    def __init__(self):
        tj = None
        # story_timing.json (if present) freezes the story clock: a later re-split of the voice cannot shift the motion
        # of shots that are already rendered
        for p in (os.path.join(ROOT, "out", "gaspump", "story_timing.json"), os.path.join(ROOT, "out", "gaspump", "timing.json"),
                  os.path.join(ROOT, "out", "gaspump", "voice", "lines.json")):
            if os.path.exists(p):
                tj = json.load(open(p))
                break
        if tj is None:
            raise SystemExit("gaspump hero: run the voice stage first (out/gaspump/voice/lines.json)")
        L = tj["lines"]
        self.Ls = [l["start"] for l in L]
        self.Le = [l["end"] for l in L]
        self.T = float(tj.get("total", tj.get("duration")))
        Ls, Le = self.Ls, self.Le
        fr = lambda k, f: Ls[k] + f * (Le[k] - Ls[k])
        self.fr = fr
        self.t_crack = (fr(1, 0.36), fr(1, 0.58))                   # the seam opens a little
        self.t_cut = (fr(1, 0.66), fr(1, 0.66) + 1.25)               # the near halves lift away
        self.t_cov = fr(13, 0.72)                                     # fuel closes the hole ("...covers the hole")
        self.t_click = self._click_time()
        self.t_rel = Ls[17] + 0.15                                    # balls let go: plunger breaks free
        # handle (finger point z, absolute) and plunger drop
        zf_rest = ZP0 + L_FING * math.tan(TH_REST)
        zf_touch = ZP0 + L_FING * math.tan(TH_TOUCH)
        zf_open = ZP0 + L_FING * TAN_OPEN
        self.zf_open = zf_open
        T = self.T
        self.zf_k = [(0, zf_rest), (Ls[3] + 0.15, zf_rest), (Ls[3] + 1.7, zf_touch - 0.016), (Ls[6] + 1.2, zf_touch - 0.016), (fr(6, 0.62) + 0.05, zf_open),
                     (Ls[19] + 0.1, zf_open), (Ls[19] + 1.0, zf_open + 0.07), (Ls[20] + 0.05, zf_open + 0.07),
                     (Ls[20] + 0.55, None),                                    # None = hangs at rest about the pivot
                     (fr(21, 0.36) + 0.15, None), (fr(21, 0.36) + 0.9, zf_touch + 0.6 * (zf_open - zf_touch)),
                     (T + 5, zf_touch + 0.6 * (zf_open - zf_touch))]
        # pin / diaphragm rise R (m): see pin_radius; release when the ball centre falls below the ledge clearance
        self.R_star = self._r_release()
        Rs = self.R_star
        self.R_k = [(0, 0.058), (Ls[5] + 0.3, 0.058), (Ls[5] + 1.6, 0.0), (fr(14, 0.45), 0.0), (Le[14], 0.006),
                    (Ls[15] + 0.1, 0.006), (fr(15, 0.5), 0.032), (Le[15], 0.046), (fr(16, 0.5), 0.0525),
                    (Le[16] + 0.1, Rs - 0.0012), (self.t_rel, Rs + 0.0002), (Ls[17] + 1.2, 0.075),
                    (Ls[20] + 1.25, 0.075), (Ls[20] + 2.3, 0.0), (T, 0.0)]
        # flash-forward (tau = T .. T+1): the real-speed trip
        self.ff = {"cov": T + 0.22, "r0": T + 0.30, "rel": T + 0.52, "shut": T + 0.74}
        self.level_k = self._levels()
        # d_close: plunger drop at which the valve reaches its seat with the handle held fully squeezed
        self.d_close = D_MAX * 0.8
        for d in np.linspace(0, D_MAX, 2601):
            zp = ZP0 - d
            th = math.atan2(self.zf_open - zp, L_FING)
            if zp + LEV_TOP + A_STEM * math.tan(th) - Z_STEM0 <= 0:
                self.d_close = float(d)
                break
        grid = np.arange(Ls[6], T, 0.002)
        self.t_first_open = next(float(t) for t in grid if self.lever(t)[2] > 1e-4)
        grid = np.arange(Ls[21], T + 1.0, 0.002)
        self.t_refill = next((float(t) for t in grid if self.lever(t)[2] > 1e-4), T + 5)
        self._clocks()

    # -------------------------------------------------- helpers
    def _click_time(self):
        """Onset of the word "Click." in line 18 (from the voice track): the valve hits its seat on that frame."""
        k = 18
        t0, t1 = self.Ls[k], self.Le[k]
        p = os.path.join(ROOT, "out", "gaspump", "voice", "voice.wav")
        try:
            import wave
            with wave.open(p, "rb") as w:
                sr = w.getframerate()
                a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
            seg = a[int(t0 * sr): int(t1 * sr)]
            hop = int(0.01 * sr)
            n = len(seg) // hop
            db = 20 * np.log10(np.sqrt((seg[: n * hop].reshape(n, hop) ** 2).mean(1)) + 1e-9)
            thr = np.percentile(db, 90) - 30
            v = db > thr
            # last silent run of >= 0.12 s before the end -> the onset after it is "Click"
            i = n - 1
            while i > 0 and not v[i]:
                i -= 1
            j = i
            while j > 0 and (v[j] or not all(not v[q] for q in range(max(0, j - 12), j))):
                j -= 1
            return t0 + (j + 1) * 0.01
        except Exception:
            return t1 - 0.35

    def _r_release(self):
        for R in np.linspace(0.04, 0.09, 2001):
            if pin_radius(Z_BALL - R) + R_BALL < R_LEDGE_BORE - R_BALL + R_BALL * 0.0 + (R_LEDGE_BORE - R_BALL - (R_LEDGE_BORE - R_BALL)):
                pass
            if pin_radius(Z_BALL - R) + R_BALL + R_BALL < R_LEDGE_BORE:
                return float(R)
        return 0.07

    def _levels(self):
        Ls, Le, fr, T = self.Ls, self.Le, self.fr, self.T
        top = TANK_Z1 - TANK_WALL
        h = HOLE_Z
        t_stream = fr(6, 0.62) + 0.9
        self.t_stream = t_stream
        return [(0, -3.95), (t_stream, -3.95), (Ls[11], -3.62), (Ls[13] - 0.25, top - 0.01),
                (self.t_cov, h + 0.025), (self.t_cov + 1.2, h + 0.06), (self.t_click, h + 0.08), (Ls[19] + 0.4, h + 0.08),
                (Ls[20] + 0.6, h - 0.10), (fr(21, 0.36) + 0.9, h - 0.10), (T, h - 0.012), (self.ff["cov"], h + 0.022),
                (self.ff["shut"], h + 0.05), (T + 5, h + 0.05)]

    # -------------------------------------------------- slow motion + integrated clocks
    def slowmo(self, tau):
        """Playback rate of the fluids (1 = real, 0.12 = slow motion between hole covered and the click)."""
        a = ramp(tau, self.t_cov - 0.1, self.t_cov + 0.6)
        b = 1 - ramp(tau, self.t_click + 0.05, self.t_click + 0.6)
        return 1.0 - 0.88 * min(a, b)

    def flow_rate(self, tau):
        return self.lift(tau) / LIFT_MAX

    def _clocks(self):
        """Integrated clocks on a 2 ms grid: sigma (story time), flow clock (fluid travel), air clock (air entering)."""
        dt = 0.002
        n = int((self.T + 1.5) / dt) + 2
        ts = np.arange(n) * dt
        sl = np.array([self.slowmo(t) for t in ts])
        fl = np.array([self.flow_rate(t) for t in ts])
        cov = np.array([self.covered(t) for t in ts])
        self.ts = ts
        self.sig = np.concatenate([[0], np.cumsum(sl[:-1] * dt)])
        self.fclk = np.concatenate([[0], np.cumsum((sl * fl)[:-1] * dt)])
        air = sl * fl * (1 - cov)
        self.aclk = np.concatenate([[0], np.cumsum(air[:-1] * dt)])

    def clock(self, arr, tau):
        return float(np.interp(tau, self.ts, arr))

    # -------------------------------------------------- mechanism state
    def level(self, tau):
        return keys(tau, self.level_k)

    def covered(self, tau):
        return float(self.level(tau) > HOLE_Z + 0.012)

    def drop(self, tau):
        """Plunger drop below the latched position (+ = down).  Unloaded before 'Tiny metal balls...': 0.012 higher."""
        Ls, ff = self.Ls, self.ff
        d = -0.012 * (1 - ramp(tau, Ls[4] + 0.35, Ls[4] + 0.6))
        if tau >= Ls[4] + 0.6:                                     # little settle bounce on the ledge
            u = tau - (Ls[4] + 0.6)
            d += 0.0025 * math.exp(-u * 9) * math.sin(u * 40)
        if tau >= ff["rel"]:                                       # flash-forward trip (real speed)
            return D_MAX * ramp(tau, ff["rel"], ff["shut"] + 0.05) ** 1.6
        tr, tc = self.t_rel, self.t_click
        if tr <= tau:
            if tau < tc:                                           # slow motion fall, accelerating into the slam
                x = (tau - tr) / (tc - tr)
                d = self.d_close * (0.55 * x + 0.45 * x ** 6)
            else:                                                  # pushed to the bottom stop by the held handle
                u = tau - tc
                d = self.d_close + (D_MAX - self.d_close) * (1 - math.exp(-u * 30)) - 0.01 * math.exp(-u * 12) * math.sin(u * 45)
            rs = self.Ls[20] + 0.45                                # "Let go": the plunger spring pushes it back up
            if tau >= rs:
                d = d * (1 - ramp(tau, rs, rs + 0.9))
        return d

    def finger(self, tau):
        """Absolute z of the finger point (None keys = hanging at rest about the current pivot)."""
        kf = self.zf_k
        zp = ZP0 - self.drop(tau)
        rest = zp + L_FING * math.tan(TH_REST)
        vals = [(t, (v if v is not None else None)) for t, v in kf]
        for i, (t, v) in enumerate(vals):
            if v is None:
                vals[i] = (t, rest)
        return keys(tau, vals)

    def lever(self, tau):
        """-> (pivot z, angle, valve lift)."""
        if tau >= self.T:
            zp = ZP0 - self.drop(tau)
            zf = self.zf_k[-1][1]
        else:
            zp = ZP0 - self.drop(tau)
            zf = self.finger(tau)
        th = math.atan2(zf - zp, L_FING)
        contact = zp + LEV_TOP + A_STEM * math.tan(th)
        lift = max(0.0, contact - Z_STEM0)
        lift = min(lift, LIFT_MAX)
        return zp, th, lift

    def lift(self, tau):
        lift = self.lever(tau)[2]
        # "At rest, a spring holds the main valve shut": a small seat settle at the start of line 2
        t2 = self.Ls[2]
        if t2 - 0.05 <= tau < t2 + 1.4:
            u = tau - t2
            lift = max(lift, 0.012 * (1 - ramp(tau, t2 + 0.1, t2 + 0.55)) + 0.003 * math.exp(-max(0, u - 0.55) * 6) * abs(math.sin(max(0, u - 0.55) * 18)))
        return lift

    def pin_rise(self, tau):
        if tau >= self.T:
            ff = self.ff
            return keys(tau, [(self.T, 0.0), (ff["r0"], 0.0), (ff["rel"], self.R_star + 0.0005), (ff["shut"], 0.075)])
        return keys(tau, self.R_k)

    def ball_r(self, tau):
        """Radial position of the ball centres: they ride on the pin; below the ledge they must stay inside the bore."""
        R = self.pin_rise(tau)
        d = self.drop(tau)
        zb = Z_BALL - d
        zrel = zb - R                                        # ball height in the pin's rest frame
        if zrel < PIN_TIP:
            r = 0.047
        else:
            r = pin_radius(zrel) + R_BALL
        if zb < Z_LEDGE + 0.02:
            r = min(r, R_LEDGE_BORE - R_BALL - 0.001)
        return min(r, 0.071)


# ====================================================================== the hero
def build(view="all", tau_offset=0.0, quick=False, tau_map=None):
    """tau_map [v0, v1, s0, s1]: video seconds v0..v1 show story seconds s0..s1 (a shot slightly faster than real time,
    so it can end on the last word and still land on the story moment the flash-forward starts from)."""
    global COLL
    M = mats()
    st = Story()
    COLL = bpy.context.scene.collection
    parts, anchors = {}, {}
    near = []                                   # near halves (slide away on "Let's cut it open")

    def add(part, ob):
        parts.setdefault(part, []).append(ob)
        return ob

    # ------------------------------------------------------------ body casting
    front = [(-0.78, -0.48), (0.78, -0.48), (0.98, -0.24), (0.98, 0.40), (0.88, 0.55), (-0.78, 0.55)]
    grip = [(-0.62, 0.55), (-1.72, 0.62), (-1.98, 0.52), (-1.98, 0.24), (-1.72, 0.08), (-0.62, -0.30)]
    body = solid("body", lambda bm: prism(bm, rounded_poly(front, 0.1), -0.5, 0.5), [M["alu"]])
    bm_bevel_edges(body, 0.06)
    pieces = []
    pieces.append(solid("gripcore", lambda bm: prism(bm, rounded_poly(grip, 0.12), -0.27, 0.27), [M["alu"]]))
    bm_bevel_edges(pieces[-1], 0.05)
    pieces.append(solid("boss_pl", lambda bm: cylinder_bm(bm, (XS, 0, -0.80), (XS, 0, -0.3), 0.19, 48), [M["alu"]]))
    pieces.append(solid("boss_st", lambda bm: cylinder_bm(bm, (XV, 0, -0.62), (XV, 0, -0.3), 0.11, 40), [M["alu"]]))
    pieces.append(solid("flange", lambda bm: cylinder_bm(bm, (XS, 0, 0.40), (XS, 0, Z_DIA), 0.45, 64), [M["alu"]]))
    pieces.append(solid("boss_sp", lambda bm: cylinder_bm(bm, (0.85, 0, 0.0), (1.14, 0, 0.0), 0.17, 48), [M["alu"]]))
    pieces.append(solid("boss_hose", lambda bm: cylinder_bm(bm, (-1.8, 0, 0.33), (-2.14, 0, 0.44), 0.17, 48), [M["alu"]]))
    c = tmp_collection(pieces, "u_body")
    apply_bool(body, c, "UNION")
    drop_collection(c)
    cut = []
    cut.append(solid("c_hose1", lambda bm: cylinder_bm(bm, (-2.4, 0, 0.53), (-1.55, 0, 0.30), 0.115, 40), [M["bore"]]))
    cut.append(solid("c_hose1s", lambda bm: sphere_bm(bm, (-1.55, 0, 0.30), 0.115, 32), [M["bore"]]))
    cut.append(solid("c_hose2", lambda bm: cylinder_bm(bm, (-1.55, 0, 0.30), (-0.62, 0, -0.27), 0.115, 40), [M["bore"]]))
    cut.append(solid("c_inlet", lambda bm: cylinder_bm(bm, (XV, 0, -0.42), (XV, 0, -0.14), 0.21, 56), [M["bore"]]))
    cut.append(solid("c_seat", lambda bm: cylinder_bm(bm, (XV, 0, -0.16), (XV, 0, -0.06), 0.10, 48), [M["bore"]]))
    cut.append(solid("c_outlet", lambda bm: cylinder_bm(bm, (XV, 0, Z_SEAT), (XV, 0, 0.42), 0.19, 56), [M["bore"]]))
    cut.append(solid("c_stem", lambda bm: cylinder_bm(bm, (XV, 0, -0.75), (XV, 0, -0.40), 0.034, 24), [M["bore"]]))
    ven = [(0.0, -0.36), (0.13, -0.36), (0.13, -0.30), (0.115, -0.24), (0.055, -0.13), (0.055, -0.03), (0.112, 0.13), (0.112, 0.16),
           (0.0, 0.16)]
    cut.append(solid("c_ven", lambda bm: revolve(bm, ven, (0, 0, VEN_Z), "x", 0, 2 * math.pi, 48), [M["bore"]]))
    jog = smooth_path([(0.10, 0, VEN_Z), (0.25, -0.18, 0.10), (0.45, -0.33, 0.05), (0.65, -0.18, 0.02), (0.80, -0.03, 0.0),
                       (1.02, 0, 0.0)], 0.02, 8)
    cut.append(solid("c_jog", lambda bm: sweep(bm, jog, full_circle(0.108, 28)), [M["bore"]]))
    cut.append(solid("c_sock", lambda bm: cylinder_bm(bm, (0.95, 0, 0.0), (1.2, 0, 0.0), SP_RO + 0.001, 48), [M["bore"]]))
    port = [(-0.08, 0, VEN_Z + 0.03), (0.15, 0, 0.45)]
    cut.append(solid("c_port", lambda bm: cylinder_bm(bm, port[0], port[1], 0.022, 20), [M["bore"]]))
    cut.append(solid("c_cham", lambda bm: cylinder_bm(bm, (XS, 0, 0.42), (XS, 0, Z_DIA + 0.05), R_DIA, 64), [M["bore"]]))
    for (z0, z1, r) in ((0.33, 0.45, 0.042), (Z_LEDGE, 0.33, 0.115), (-0.06, Z_LEDGE + 0.001, R_LEDGE_BORE), (-0.70, -0.06, 0.135),
                        (-0.95, -0.69, 0.072)):
        cut.append(solid("c_latch", lambda bm, z0=z0, z1=z1, r=r: cylinder_bm(bm, (XS, 0, z0), (XS, 0, z1), r, 48), [M["bore"]]))
    cut.append(solid("c_sense", lambda bm: cylinder_bm(bm, (0.72, 0, 0.44), (1.03, 0, 0.06), 0.02, 16), [M["bore"]]))
    c = tmp_collection(cut, "c_body")
    apply_bool(body, c, "DIFFERENCE")
    drop_collection(c)
    bfar, bnear = halves(body, M["alu_cut"])
    add("body", bfar); add("body", bnear); near.append(bnear)
    anchors["body"] = (0.0, 0.0, 0.6)
    anchors["seat"] = (XV + 0.13, 0.0, Z_SEAT - 0.03)

    # rubber grip sleeve
    gout = solid("grip", lambda bm: prism(bm, rounded_poly(offset_poly(grip, 0.045), 0.14), -0.33, 0.33), [M["rubber"]])
    bm_bevel_edges(gout, 0.07)
    gin = solid("grip_in", lambda bm: prism(bm, rounded_poly(offset_poly(grip, -0.002), 0.12), -0.271, 0.271), [M["rubber_cut"]])
    gfr = solid("grip_fr", lambda bm: prism(bm, [(-0.66, -1), (2, -1), (2, 2), (-0.66, 2)], -1, 1), [M["rubber_cut"]])
    c = tmp_collection([gin, gfr], "c_grip")
    apply_bool(gout, c, "DIFFERENCE")
    drop_collection(c)
    gfar, gnear = halves(gout, M["rubber_cut"])
    add("grip", gfar); add("grip", gnear); near.append(gnear)
    anchors["grip"] = (-1.3, 0.0, 0.55)

    # diaphragm cap (aluminium dome with a small vent hole)
    capp = [(0.0, Z_DIA + 0.10), (R_DIA, Z_DIA + 0.045), (R_DIA, Z_DIA + 0.012), (0.45, Z_DIA + 0.012), (0.45, Z_DIA + 0.07),
            (0.40, Z_DIA + 0.13), (0.2, Z_DIA + 0.16), (0.0, Z_DIA + 0.165)]
    em = [1] * len(capp)
    cfar = solid("cap_far", lambda bm: revolve(bm, capp, (XS, 0, 0), "z", math.pi, 2 * math.pi, 64, cap_mat=1, base_mat=0), [M["alu"], M["alu_cut"]])
    cnear = solid("cap_near", lambda bm: revolve(bm, capp, (XS, 0, 0), "z", 0, math.pi, 64, cap_mat=1, base_mat=0), [M["alu"], M["alu_cut"]])
    add("cap", cfar); add("cap", cnear); near.append(cnear)

    # ------------------------------------------------------------ spout + sensing tube + hole
    poly, emp = half_annulus(SP_RO, SP_RI, 20)
    spf = solid("spout_far", lambda bm: sweep(bm, SP_P, poly, cap_mat=1, edge_mat=[{0: 0, 1: 1, 2: 2}[e] for e in emp]),
                [M["alu"], M["alu_cut"], M["bore"]])
    polyn, empn = half_annulus(SP_RO, SP_RI, 20, near=True)
    spn = solid("spout_near", lambda bm: sweep(bm, SP_P, polyn, cap_mat=1, edge_mat=[{0: 0, 1: 1, 2: 2}[e] for e in empn]),
                [M["alu"], M["alu_cut"], M["bore"]])
    hole_cut = solid("c_hole", lambda bm: cylinder_bm(bm, tuple(HOLE_C - 0.06 * SP_NOUT), tuple(HOLE_C + 0.05 * SP_NOUT), 0.024, 20), [M["alu_cut"]])
    apply_bool(spf, hole_cut, "DIFFERENCE")
    apply_bool(spn, hole_cut, "DIFFERENCE")
    bpy.data.objects.remove(hole_cut)
    add("spout", spf); add("spout", spn); near.append(spn)
    anchors["hole"] = tuple(HOLE_C)
    # tube inside the spout along its outer wall, bending into the hole
    i_h = int(np.searchsorted(SP_S, HOLE_S))
    tpts = [SP_P[i] + TUBE_OFF * nout_at(i) for i in range(2, i_h - 3)]
    tpts += [SP_P[i_h - 1] + 0.075 * SP_NOUT, HOLE_C - 0.012 * SP_NOUT]
    tube_path = smooth_path(tpts, 0.02, 3)
    tp, tem = half_annulus(0.02, 0.013, 12)
    tub = solid("tube", lambda bm: sweep(bm, tube_path, tp, cap_mat=1, edge_mat=[{0: 0, 1: 1, 2: 0}[e] for e in tem]),
                [M["steel"], M["steel_cut"]])
    add("tube", tub)
    anchors["tube"] = tuple(SP_P[45] + TUBE_OFF * nout_at(45))
    anchors["tube_top"] = (0.86, 0.0, 0.27)
    anchors["spout_mid"] = tuple(SP_P[40] + SP_RO * nout_at(40))

    # ------------------------------------------------------------ hose (black rubber) with its fitting
    hp, hem = half_annulus(0.19, 0.125, 22)
    hf = solid("hose_far", lambda bm: sweep(bm, HOSE_EXT, hp, cap_mat=1, edge_mat=[{0: 0, 1: 1, 2: 0}[e] for e in hem]), [M["rubber"], M["rubber_cut"]])
    hp2, hem2 = half_annulus(0.19, 0.125, 22, near=True)
    hn = solid("hose_near", lambda bm: sweep(bm, HOSE_EXT, hp2, cap_mat=1, edge_mat=[{0: 0, 1: 1, 2: 0}[e] for e in hem2]), [M["rubber"], M["rubber_cut"]])
    add("hose", hf); add("hose", hn); near.append(hn)
    fit_p = [(0.0, -0.08), (0.205, -0.08), (0.205, 0.0), (0.215, 0.02), (0.205, 0.04), (0.215, 0.06), (0.205, 0.08), (0.205, 0.12), (0.0, 0.12)]

    # ------------------------------------------------------------ main valve: poppet + seal + stem, main spring
    pop_prof = [(0.0, 0.0), (0.135, 0.0), (0.135, 0.04), (0.06, 0.06), (0.03, 0.10), (0.0, 0.10)]
    poppet = solid("poppet", lambda bm: revolve(bm, pop_prof, (XV, 0, Z_SEAT + 0.012), "z", 0, 2 * math.pi, 48), [M["steel"]])
    seal = solid("seal", lambda bm: revolve(bm, [(0.06, 0.0), (0.13, 0.0), (0.13, 0.012), (0.06, 0.012)], (XV, 0, Z_SEAT), "z", 0, 2 * math.pi, 48), [M["seal"]])
    stem = solid("stem", lambda bm: cylinder_bm(bm, (XV, 0, Z_STEM0), (XV, 0, Z_SEAT + 0.02), 0.028, 24), [M["steel"]])
    valve = [poppet, seal, stem]
    for o in valve:
        add("main valve", o)
    anchors["main valve"] = (XV + 0.135, 0.0, Z_SEAT + 0.04)
    spr_main = Spring("spring", center=(XV, 0.0), R=0.12, wire=0.017, turns=6.5, mat=M["spring"])
    add("spring", spr_main.ob)

    # ------------------------------------------------------------ latch: plunger, balls, pin, diaphragm, plunger spring
    pl_top = 0.30
    pl_far = [(0.042, pl_top), (0.085, pl_top), (0.085, -0.06), (0.125, -0.06), (0.125, -0.12), (0.065, -0.12), (0.065, ZP0 + 0.05),
              (0.0, ZP0 + 0.05), (0.0, 0.0), (0.042, 0.0)]
    # plunger body cut with a 90-degree window toward the camera (shows the pin and the balls inside)
    plunger = solid("plunger", lambda bm: revolve(bm, pl_far, (XS, 0, 0), "z", math.radians(135), math.radians(405), 72, cap_mat=1),
                    [M["steel"], M["steel_cut"]])
    hole_c = []
    for k, a in enumerate((30, 150, 270)):
        ar = math.radians(a)
        hole_c.append(solid("c_bh", lambda bm, ar=ar: cylinder_bm(bm, (XS, 0, Z_BALL), (XS + 0.12 * math.cos(ar), 0.12 * math.sin(ar), Z_BALL), R_BALL + 0.003, 24), [M["steel_cut"]]))
    c = tmp_collection(hole_c, "c_bh")
    apply_bool(plunger, c, "DIFFERENCE")
    drop_collection(c)
    eye = solid("pl_eye", lambda bm: cylinder_bm(bm, (XS, -0.075, ZP0), (XS, 0.075, ZP0), 0.075, 32), [M["steel"]])
    ppin = solid("pivot_pin", lambda bm: cylinder_bm(bm, (XS, -0.15, ZP0), (XS, 0.15, ZP0), 0.026, 24), [M["steel"]])
    plunger_objs = [plunger, eye, ppin]
    for o in plunger_objs:
        add("plunger", o)
    anchors["plunger"] = (XS + 0.07, 0.0, -0.35)
    anchors["pivot"] = (XS, 0.0, ZP0)
    balls = []
    for k, a in enumerate((30, 150, 270)):
        b = solid(f"ball{k}", lambda bm: sphere_bm(bm, (0, 0, 0), R_BALL, 32), [M["ball"]])
        b["ang"] = math.radians(a)
        balls.append(b)
        add("metal balls", b)
    anchors["metal balls"] = (XS + 0.07, 0.0, Z_BALL)
    anchors["ledge"] = (XS + 0.10, 0.0, Z_LEDGE)
    # pin (whole), with the washers that clamp it to the diaphragm
    zs = np.linspace(PIN_TIP, Z_DIA + 0.02, 120)
    pin_prof = [(0.0, PIN_TIP - 0.004)] + [(pin_radius(z), z) for z in zs] + [(0.0, Z_DIA + 0.02)]
    pin = solid("pin", lambda bm: revolve(bm, pin_prof, (XS, 0, 0), "z", 0, 2 * math.pi, 32), [M["steel"]])
    wash = solid("washer", lambda bm: revolve(bm, [(0.0, Z_DIA - 0.03), (0.11, Z_DIA - 0.03), (0.11, Z_DIA - 0.012), (0.0, Z_DIA - 0.012)],
                                                (XS, 0, 0), "z", math.pi, 2 * math.pi, 48, cap_mat=1), [M["steel"], M["steel_cut"]])
    wash2 = solid("washer2", lambda bm: revolve(bm, [(0.0, Z_DIA + 0.012), (0.09, Z_DIA + 0.012), (0.09, Z_DIA + 0.03), (0.0, Z_DIA + 0.03)],
                                                 (XS, 0, 0), "z", math.pi, 2 * math.pi, 48, cap_mat=1), [M["steel"], M["steel_cut"]])
    pin_objs = [pin, wash, wash2]
    for o in pin_objs:
        add("pin", o)
    anchors["pin"] = (XS + 0.02, 0.0, 0.36)
    anchors["thin spot"] = (XS + 0.02, 0.0, PIN_TE - PIN_TAPER - 0.02)
    dia = Diaphragm(M["diaphragm"])
    add("diaphragm", dia.ob)
    anchors["diaphragm"] = (XS + 0.25, 0.0, Z_DIA)
    anchors["chamber"] = (XS - 0.15, 0.0, 0.5)
    spr_pl = Spring("spring2", center=(XS, 0.0), R=0.098, wire=0.016, turns=5.5, mat=M["spring"])
    add("plunger spring", spr_pl.ob)

    # ------------------------------------------------------------ handle (lever) + guard
    lev_prof = [(0.07, 0.045), (-0.25, 0.045), (-0.9, LEV_TOP), (-1.3, 0.05), (-1.7, 0.02), (-2.05, -0.04), (-2.12, -0.10), (-2.05, -0.15),
                (-1.7, -0.13), (-1.3, -0.10), (-0.9, -0.05), (-0.25, -0.05), (0.07, -0.05)]
    lev_prof = rounded_poly(lev_prof, 0.03, 3)
    lev = solid("lever", lambda bm: prism(bm, [(x, z) for x, z in lev_prof], -0.1, 0.1), [M["lever"]])
    bm_bevel_edges(lev, 0.02)
    lev_eye = solid("lever_eye", lambda bm: cylinder_bm(bm, (0, -0.1, 0), (0, 0.1, 0), 0.07, 32), [M["lever"]])
    lever = kit.join([lev, lev_eye], "handle") if False else None
    lev_objs = [lev, lev_eye]
    for o in lev_objs:
        o.location = (XS, 0, ZP0)
        add("handle", o)
    anchors["handle"] = (XS - 1.6, 0.0, ZP0)
    guard = smooth_path([(0.78, 0, -0.45), (0.80, 0, -1.10), (0.6, 0, -1.28), (-1.3, 0, -1.28), (-1.75, 0, -1.05), (-1.86, 0, -0.10)], 0.02, 10)
    gd = solid("guard", lambda bm: sweep(bm, guard, full_circle(0.045, 20)), [M["alu"]])
    add("guard", gd)

    # ------------------------------------------------------------ filler neck, tank, vent line, canister
    neck_path = np.array([NECK_AX0 + SP_D * NECK_LEN * k / 40 for k in range(41)])
    npf, nem = half_annulus(NECK_RO, NECK_RI, 28)
    neck_f = solid("neck_far", lambda bm: sweep(bm, neck_path, npf, cap_mat=1, edge_mat=[{0: 0, 1: 1, 2: 0}[e] for e in nem]), [M["tank"], M["tank_cut"]])
    npn, nemn = half_annulus(NECK_RO, NECK_RI, 28, near=True)
    neck_n = solid("neck_near", lambda bm: sweep(bm, neck_path, npn, cap_mat=1, edge_mat=[{0: 0, 1: 1, 2: 0}[e] for e in nemn]), [M["tank"], M["tank_cut"]])
    lip = [(NECK_RI, -0.02), (NECK_RO + 0.05, -0.02), (NECK_RO + 0.05, 0.03), (NECK_RI, 0.03)]
    add("neck", neck_f); add("neck", neck_n); near.append(neck_n)
    anchors["neck"] = tuple(NECK_AX0 + SP_D * 1.6 + 0.27 * SP_NOUT)
    tank_poly = rounded_poly([(TANK_X0, TANK_Z0), (TANK_X1, TANK_Z0), (TANK_X1, TANK_Z1), (TANK_X0, TANK_Z1)], 0.28, 6)
    tin = rounded_poly([(TANK_X0 + TANK_WALL, TANK_Z0 + TANK_WALL), (TANK_X1 - TANK_WALL, TANK_Z0 + TANK_WALL),
                        (TANK_X1 - TANK_WALL, TANK_Z1 - TANK_WALL), (TANK_X0 + TANK_WALL, TANK_Z1 - TANK_WALL)], 0.24, 6)
    self_tin = tin
    tank = solid("tank", lambda bm: prism(bm, tank_poly, -TANK_HW, TANK_HW), [M["tank"]])
    bm_bevel_edges(tank, 0.12)
    tank_in = solid("tank_in", lambda bm: prism(bm, tin, -TANK_HW + TANK_WALL, TANK_HW - TANK_WALL), [M["tank"]])
    neck_hole = solid("neck_hole", lambda bm: sweep(bm, np.array([NECK_AX0 + SP_D * (NECK_LEN * k / 10) for k in range(11)]) + 0.0, full_circle(NECK_RI, 32)), [M["tank"]])
    vent_hole = solid("vent_hole", lambda bm: cylinder_bm(bm, (0.85, 0, TANK_Z1 - 0.2), (0.85, 0, TANK_Z1 + 0.1), 0.035, 16), [M["tank"]])
    c = tmp_collection([tank_in, neck_hole, vent_hole], "c_tank")
    apply_bool(tank, c, "DIFFERENCE")
    drop_collection(c)
    tf, tn = halves(tank, M["tank_cut"])
    add("tank", tf); add("tank", tn); near.append(tn)
    anchors["tank"] = (TANK_X0 + 0.45, 0.0, TANK_Z0 + 0.6)
    vp, vem = half_annulus(0.05, 0.034, 14)
    vf = solid("vent_far", lambda bm: sweep(bm, VENT_D, vp, cap_mat=1, edge_mat=[{0: 0, 1: 1, 2: 0}[e] for e in vem]), [M["plastic"], M["rubber_cut"]])
    vpn, vemn = half_annulus(0.05, 0.034, 14, near=True)
    vn = solid("vent_near", lambda bm: sweep(bm, VENT_D, vpn, cap_mat=1, edge_mat=[{0: 0, 1: 1, 2: 0}[e] for e in vemn]), [M["plastic"], M["rubber_cut"]])
    add("vapor system", vf); add("vapor system", vn); near.append(vn)
    canp = [(0.0, CAN_X0), (CAN_R, CAN_X0), (CAN_R, CAN_X1), (0.0, CAN_X1)]
    can_shell = [(CAN_R - 0.03, CAN_X0 + 0.03), (CAN_R, CAN_X0 + 0.03), (CAN_R, CAN_X1 - 0.03), (CAN_R - 0.03, CAN_X1 - 0.03)]
    canf = solid("can_far", lambda bm: revolve(bm, [(0.0, CAN_X0), (CAN_R, CAN_X0), (CAN_R, CAN_X1), (0.0, CAN_X1)], (0, 0, CAN_Z), "x",
                                              math.pi, 2 * math.pi, 48, cap_mat=1), [M["plastic"], M["charcoal"]])
    cann = solid("can_near", lambda bm: revolve(bm, [(0.0, CAN_X0), (CAN_R, CAN_X0), (CAN_R, CAN_X1), (0.0, CAN_X1)], (0, 0, CAN_Z), "x",
                                               0, math.pi, 48, cap_mat=1), [M["plastic"], M["charcoal"]])
    add("vapor system", canf); add("vapor system", cann); near.append(cann)
    anchors["vapor system"] = ((CAN_X0 + CAN_X1) / 2, 0.0, CAN_Z + 0.1)
    anchors["vent"] = tuple(VENT_D[len(VENT_D) // 2])

    # ------------------------------------------------------------ fluids (rebuilt every frame) and particles
    fl = Fluids(M, st)
    for nm, ob in fl.objects.items():
        add("fuel", ob)
    anchors["venturi"] = (-0.08, 0.0, VEN_Z + 0.06)
    anchors["fuel"] = (XV, 0.0, -0.3)
    anchors["air"] = tuple(HOLE_C + 0.06 * SP_NOUT)
    parts_air = Particles(M, st)
    for ob in parts_air.objects:
        add("bubbles", ob)

    # ------------------------------------------------------------ animation
    near_rest = {o.name: (o.location.copy(), o.rotation_euler.copy()) for o in near}

    def animate(s, t):
        tau = t + tau_offset
        if tau_map:
            v0, v1, s0, s1 = tau_map
            tau = s0 + (t - v0) * (s1 - s0) / (v1 - v0)
        # cut open: the near halves lift away toward the camera and out of frame
        c = ramp(tau, *st.t_cut)
        c0 = 0.06 * ramp(tau, *st.t_crack)
        for o in near:
            o.hide_render = c >= 0.999
            o.location = (0.0, c0 + 4.5 * c ** 1.6, 1.2 * c ** 2)
            o.rotation_euler = (math.radians(-25) * c, 0.0, 0.0)
        zp, th, lift = st.lever(tau)
        lift = st.lift(tau)
        for o in valve:
            o.location = (0.0, 0.0, lift)
        spr_main.set(Z_SEAT + 0.012 + 0.10 + lift, 0.42)
        d = st.drop(tau)
        for o in plunger_objs:
            o.location = (0.0, 0.0, -d)
        spr_pl.set(-0.70, -0.12 - d)
        for o in lev_objs:
            o.location = (XS, 0.0, zp)
            o.rotation_euler = (0.0, th, 0.0)          # +th about +Y lifts the rear (-X) end
        R = st.pin_rise(tau)
        for o in pin_objs:
            o.location = (0.0, 0.0, R)
        dia.set(R)
        br = st.ball_r(tau)
        for b in balls:
            b.location = (XS + br * math.cos(b["ang"]), br * math.sin(b["ang"]), Z_BALL - d)
        fl.update(tau)
        parts_air.update(tau)
        anchors["main valve"] = (XV + 0.135, 0.0, Z_SEAT + 0.04 + lift)
        anchors["plunger"] = (XS + 0.07, 0.0, -0.35 - d)
        anchors["pivot"] = (XS, 0.0, zp)
        anchors["metal balls"] = (XS + br * math.cos(math.radians(30)), 0.0, Z_BALL - d)
        anchors["pin"] = (XS + 0.02, 0.0, 0.36 + R)
        anchors["thin spot"] = (XS + 0.015, 0.0, PIN_TE - PIN_TAPER - 0.02 + R)
        anchors["diaphragm"] = (XS + 0.2, 0.0, Z_DIA + R * 0.6)
        hx = XS - 1.55
        anchors["handle"] = (hx, 0.0, zp + (XS - hx) * math.tan(th) - 0.05)
        anchors["level"] = (TANK_X0 + 1.2, 0.0, min(st.level(tau), TANK_Z1 - 0.1))

    h = kit.hero_dict(parts, shell=[], modules=[], spin={}, anchors=anchors, flows={})
    h["animate"] = animate
    x0, x1, z0, z1 = VIEWS.get(view, VIEWS["all"])
    yd = min(0.45, 0.3 * (x1 - x0))
    h["frame_points"] = [(x, y, z) for x in (x0, x1) for y in (-yd, yd) for z in (z0, z1)]
    h["story"] = st
    animate(0.0, 0.0)
    return h


def nout_at(i):
    """Outer-side normal (in the XZ plane, pointing away from the bend centre / upward) of the spout path at index i."""
    T, U, V = frames_along(SP_P)
    n = -U[i]
    if n[2] < 0 and i < 8:
        n = -n
    return n / np.linalg.norm(n)


def offset_poly(poly, d):
    """Offset a convex-ish closed polygon outward (d > 0) along vertex normals."""
    P = np.array(poly, float)
    c = P.mean(0)
    out = []
    n = len(P)
    area = 0.5 * sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n))
    sgn = 1 if area > 0 else -1
    for i in range(n):
        a, b, cc = P[i - 1], P[i], P[(i + 1) % n]
        e1, e2 = b - a, cc - b
        n1 = np.array([e1[1], -e1[0]]) * sgn
        n2 = np.array([e2[1], -e2[0]]) * sgn
        n1 /= np.linalg.norm(n1)
        n2 /= np.linalg.norm(n2)
        m = n1 + n2
        m /= np.linalg.norm(m)
        out.append(tuple(b + m * d / max(0.3, np.dot(m, n1))))
    return out


def bm_bevel_edges(ob, w, seg=3):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    edges = [e for e in bm.edges if e.calc_face_angle(0) > math.radians(30)]
    try:
        bmesh.ops.bevel(bm, geom=edges, offset=w, segments=seg, profile=0.5, affect="EDGES", clamp_overlap=True)
    except Exception as ex:
        print("bevel skipped:", ex)
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.shade_smooth()
    try:
        ob.data.set_sharp_from_angle(angle=math.radians(40))
    except Exception:
        pass


# ====================================================================== animated pieces
class Spring:
    """Steel compression spring (helical wire with closed, ground ends) along Z, rebuilt between z0 and z1 per frame."""

    def __init__(self, name, center, R, wire, turns, mat, nseg=None, nring=10):
        self.c, self.R, self.w, self.turns = center, R, wire, turns
        self.n = nseg or int(turns * 40)
        self.nr = nring
        bm = bmesh.new()
        V = [[bm.verts.new((0, 0, 0)) for _ in range(nring)] for _ in range(self.n)]
        for i in range(self.n - 1):
            for j in range(nring):
                k = (j + 1) % nring
                bm.faces.new([V[i][j], V[i][k], V[i + 1][k], V[i + 1][j]])
        bm.faces.new([V[0][j] for j in range(nring)][::-1])
        bm.faces.new([V[-1][j] for j in range(nring)])
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        me.shade_smooth()
        self.ob = link(bpy.data.objects.new(name, me))
        self.set(0.0, 0.4)

    def set(self, z0, z1):
        n, nr, R, w = self.n, self.nr, self.R, self.w
        u = np.linspace(0, 1, n)
        ang = 2 * math.pi * self.turns * u
        dead = 0.75 / self.turns                                  # closed end coils: no pitch over the last 3/4 turn
        L = z1 - z0
        act = np.clip((u - dead) / (1 - 2 * dead), 0, 1)
        z = z0 + w + (L - 2 * w) * act
        P = np.stack([self.c[0] + R * np.cos(ang), self.c[1] + R * np.sin(ang), z], 1)
        T = np.gradient(P, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        Nn = np.stack([np.cos(ang), np.sin(ang), np.zeros(n)], 1)
        Nn -= T * (Nn * T).sum(1, keepdims=True)
        Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
        B = np.cross(T, Nn)
        phi = np.linspace(0, 2 * math.pi, nr, endpoint=False)
        V = P[:, None, :] + w * (np.cos(phi)[None, :, None] * Nn[:, None, :] + np.sin(phi)[None, :, None] * B[:, None, :])
        self.ob.data.vertices.foreach_set("co", V.reshape(-1).astype(np.float32))
        self.ob.data.update()


class Diaphragm:
    """Flexible rubber diaphragm (far half, slightly see-through), clamped at its rim; the centre rises by R."""

    def __init__(self, mat, nr=22, na=36, th=0.026):
        self.nr, self.na, self.th = nr, na, th
        bm = bmesh.new()
        rs = np.linspace(0.0, R_DIA + 0.06, nr)
        angs = np.linspace(math.pi, 2 * math.pi, na)
        top, bot = [], []
        for r in rs:
            top.append([bm.verts.new((XS + r * math.cos(a), r * math.sin(a), Z_DIA + th / 2)) for a in angs])
            bot.append([bm.verts.new((XS + r * math.cos(a), r * math.sin(a), Z_DIA - th / 2)) for a in angs])
        for i in range(nr - 1):
            for j in range(na - 1):
                f = bm.faces.new([top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1]])
                f = bm.faces.new([bot[i][j + 1], bot[i + 1][j + 1], bot[i + 1][j], bot[i][j]])
        for j in (0, na - 1):                                   # section faces (plane y = 0)
            for i in range(nr - 1):
                try:
                    bm.faces.new([top[i][j], bot[i][j], bot[i + 1][j], top[i + 1][j]])
                except ValueError:
                    pass
        for j in range(na - 1):
            bm.faces.new([top[-1][j], top[-1][j + 1], bot[-1][j + 1], bot[-1][j]])
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("diaphragm")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        me.shade_smooth()
        self.ob = link(bpy.data.objects.new("diaphragm", me))
        n = len(me.vertices)
        self.base = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", self.base)
        self.base = self.base.reshape(-1, 3).copy()
        self.r = np.hypot(self.base[:, 0] - XS, self.base[:, 1])

    def set(self, R):
        f = np.clip(1 - (self.r / R_DIA) ** 2, 0, 1) ** 1.6
        f[self.r < 0.10] = 1.0
        V = self.base.copy()
        V[:, 2] += R * f
        self.ob.data.vertices.foreach_set("co", V.reshape(-1))
        self.ob.data.update()


def mesh_set(ob, verts, faces, mat_idx=None, smooth=True):
    me = ob.data
    me.clear_geometry()
    if len(faces):
        me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
        if mat_idx is not None:
            me.polygons.foreach_set("material_index", np.asarray(mat_idx, np.int32))
        me.shade_smooth() if smooth else None
    me.update()


def bm_mesh_set(ob, bm, smooth=True):
    me = ob.data
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = abs(p.normal.y) < 0.99
    me.update()


class Fluids:
    """Fuel volumes, rebuilt each frame: hose + inlet (always full), outlet chamber, venturi, spout (front/back),
    the falling stream, the neck and the tank (level), the vent line (topping off)."""

    def __init__(self, M, st):
        self.M, self.st = M, st
        self.objects = {}
        for nm, mm in (("f_static", [M["fuel"]]), ("f_outlet", [M["fuel"]]), ("f_ven", [M["fuel"]]), ("f_spout", [M["fuel"]]),
                       ("f_stream", [M["fuel"]]), ("f_neck", [M["fuel"], M["fuel_top"]]), ("f_tank", [M["fuel"], M["fuel_top"]]),
                       ("f_vent", [M["fuel"]]), ("f_tube", [M["fuel"]])):
            me = bpy.data.meshes.new(nm)
            for m in mm:
                me.materials.append(m)
            ob = link(bpy.data.objects.new(nm, me))
            ob.visible_shadow = False
            self.objects[nm] = ob
        self._static()
        self.neck_path = np.array([NECK_AX0 + SP_D * (NECK_LEN + 0.25) * k / 30 for k in range(31)])
        self.ripple = [n for n in (M["fuel_top"].node_tree.nodes) if n.name == "ripple"]

    def _static(self):
        bm = bmesh.new()
        hp, _ = half_annulus(0.119, 0.0, 18)
        sweep(bm, HOSE_P, hp)
        revolve(bm, [(0.0, -0.418), (0.207, -0.418), (0.207, -0.142), (0.098, -0.142), (0.098, -0.083), (0.0, -0.083)],
                (XV, 0, 0), "z", math.pi, 2 * math.pi, 40, cap_mat=0)
        bm_mesh_set(self.objects["f_static"], bm)

    def update(self, tau):
        st = self.st
        lift = st.lift(tau)
        # wetted front: from the first opening the fuel advances; after the click the spout drains down to the level
        ff = tau >= st.T
        o_out = self._front(tau, 0.0, 0.25)
        o_ven = self._front(tau, 0.25, 0.25)
        o_sp = self._front(tau, 0.55, 0.38)
        lvl = st.level(tau)
        # outlet chamber (vertical half cylinder) filling from the seat up
        bm = bmesh.new()
        if o_out > 0.001:
            ztop = Z_SEAT + (0.415 - Z_SEAT) * o_out
            revolve(bm, [(0.0, Z_SEAT - 0.001), (0.187, Z_SEAT - 0.001), (0.187, ztop), (0.0, ztop)], (XV, 0, 0), "z", math.pi,
                    2 * math.pi, 40, cap_mat=0)
        bm_mesh_set(self.objects["f_outlet"], bm)
        bm = bmesh.new()
        if o_ven > 0.001:
            x1 = -0.35 + (0.16 + 0.35) * o_ven
            prof = [(r, x) for r, x in [(0.0, -0.355), (0.127, -0.355), (0.127, -0.30), (0.112, -0.24), (0.053, -0.13), (0.053, -0.03),
                                         (0.11, 0.13), (0.11, 0.16), (0.0, 0.16)]]
            prof = clip_profile(prof, x1)
            revolve(bm, prof, (0, 0, VEN_Z), "x", math.pi, 2 * math.pi, 40, cap_mat=0)
        bm_mesh_set(self.objects["f_ven"], bm)
        # spout: fuel between back and front along the path (offset away from the sensing tube)
        bm = bmesh.new()
        s_front = SP_LEN * o_sp
        s_back = self._spout_back(tau, lvl)
        if s_front - s_back > 0.01:
            i0, i1 = np.searchsorted(SP_S, s_back), np.searchsorted(SP_S, s_front)
            idx = list(range(max(0, i0), min(len(SP_P), i1 + 1)))
            if len(idx) >= 2:
                P = SP_P[idx]
                hp, _ = half_annulus(0.061, 0.0, 18)
                offs = [(0.0, 0.0)] * len(idx)
                T, U, V = frames_along(P)
                Pn = np.array([p - 0.022 * nout_at(i) for p, i in zip(P, idx)])
                sweep(bm, Pn, hp)
        bm_mesh_set(self.objects["f_spout"], bm)
        # sensing tube: a slug of fuel is sucked up from the hole while the hole is covered and the suction is on
        bm = bmesh.new()
        slug = self._slug(tau)
        if slug > 0.005:
            i_h = int(np.searchsorted(SP_S, HOLE_S))
            P = np.array([SP_P[i] + TUBE_OFF * nout_at(i) for i in range(max(3, i_h - 40), i_h - 3)])
            n = max(2, int(len(P) * slug))
            hp, _ = half_annulus(0.012, 0.0, 10)
            sweep(bm, P[-n:], hp)
        bm_mesh_set(self.objects["f_tube"], bm)
        # stream from the tip down the neck to the surface (whole, it does not touch the walls)
        bm = bmesh.new()
        flowing = st.flow_rate(tau) > 0.02 and o_sp > 0.999
        tip_z = SP_TIP[2]
        drain = self._drain_stream(tau)
        if (flowing or drain > 0) and lvl < tip_z - 0.02:
            P, _ = stream_path(lvl)
            n = len(P)
            sclk = st.clock(st.fclk, tau)
            amt = (0.6 + 0.4 * st.flow_rate(tau)) if flowing else 0.35
            rr = [(0.05 if P[k][2] > NECK_END[2] - 0.05 else 0.042) * amt for k in range(n)]
            k0 = 0
            if not flowing:                                       # the last of the fuel runs off the tip and falls away
                k0 = int((n - 2) * min(1.0, drain))
            P = P[k0:]
            rr = rr[k0:]
            wob = [(0.005 * math.sin(0.9 * k - 40 * sclk), 0.005 * math.cos(0.7 * k - 33 * sclk)) for k in range(len(P))]
            if len(P) >= 2:
                sweep(bm, P, lambda i: full_circle(rr[i], 18), offs=wob)
        bm_mesh_set(self.objects["f_stream"], bm)
        # tank: rounded-rect prism clipped at the level, flat ripple-bumped top
        top = TANK_Z1 - TANK_WALL
        bm = bmesh.new()
        tin = rounded_poly([(TANK_X0 + TANK_WALL + 0.002, TANK_Z0 + TANK_WALL + 0.002), (TANK_X1 - TANK_WALL - 0.002, TANK_Z0 + TANK_WALL + 0.002),
                            (TANK_X1 - TANK_WALL - 0.002, top - 0.002), (TANK_X0 + TANK_WALL + 0.002, top - 0.002)], 0.238, 6)
        poly, topflag = clip_poly_z(tin, min(lvl, top - 0.003))
        if len(poly) >= 3:
            lo = [bm.verts.new((x, -TANK_HW + TANK_WALL + 0.002, z)) for x, z in poly]
            hi = [bm.verts.new((x, 0.0, z)) for x, z in poly]
            n = len(poly)
            for i in range(n):
                j = (i + 1) % n
                f = bm.faces.new([lo[i], lo[j], hi[j], hi[i]])
                f.material_index = 1 if topflag[i] and lvl < top - 0.003 else 0
            bm.faces.new(lo[::-1]); bm.faces.new(hi)
        bm_mesh_set(self.objects["f_tank"], bm)
        # neck: half cylinder clipped at the level
        bm = bmesh.new()
        if lvl > top - 0.05:
            hp, _ = half_annulus(NECK_RI - 0.003, 0.0, 22)
            P = self.neck_path[::-1]
            sweep(bm, P, hp)
            geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
            res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=(0, 0, lvl), plane_no=(0, 0, 1), clear_outer=True)
            cut_edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            before = set(bm.faces)
            try:
                bmesh.ops.holes_fill(bm, edges=cut_edges, sides=0)
            except Exception:
                pass
            for f in bm.faces:
                if f not in before:
                    f.material_index = 1
            # spout volume displaced: none (the spout wall is thin, the fuel is around it)
        bm_mesh_set(self.objects["f_neck"], bm)
        # vent line (topping off pushes fuel into the vapor line)
        bm = bmesh.new()
        vf = self._vent(tau)
        if vf > 0.01:
            n = max(2, int(len(VENT_D) * vf))
            hp, _ = half_annulus(0.033, 0.0, 12)
            sweep(bm, VENT_D[:n], hp)
        bm_mesh_set(self.objects["f_vent"], bm)
        for n in self.ripple:
            n.inputs["W"].default_value = st.clock(st.sig, tau) * 0.9 if tau < st.T + 2 else 0

    # ---- fronts
    def _front(self, tau, delay, dur):
        st = self.st
        t_open = st.t_first_open
        o = ramp(tau, t_open + delay, t_open + delay + dur) if tau >= t_open else 0.0
        if tau >= st.t_click:                                    # the outlet and venturi stay wet; the spout drains (back)
            o = 1.0
        return o

    def _spout_back(self, tau, lvl):
        st = self.st
        s_lvl = level_s(lvl)
        if tau < st.t_click + 0.15:
            return 0.0
        tre = st.t_refill
        if tau < tre:
            return min(s_lvl, SP_LEN * ramp(tau, st.t_click + 0.15, st.t_click + 1.6))
        return 0.0 if tau >= tre + 0.05 else min(s_lvl, SP_LEN)

    def _drain_stream(self, tau):
        st = self.st
        if st.t_click < tau < st.t_click + 1.9 and tau < st.t_refill:
            return ramp(tau, st.t_click + 1.2, st.t_click + 1.9)
        return 0.0

    def _slug(self, tau):
        st = self.st
        if tau >= st.T:
            return 0.25 * ramp(tau, st.ff["cov"], st.ff["shut"])
        a = ramp(tau, st.t_cov + 0.2, st.t_cov + 3.5)
        b = 1 - ramp(tau, st.Ls[20] + 0.6, st.Ls[20] + 1.4)
        return 0.35 * a * b

    def _vent(self, tau):
        st = self.st
        t0 = st.fr(21, 0.62)
        return 0.55 * ramp(tau, t0, st.T + 1.0) if tau >= t0 else 0.0


def stream_path(lvl, step=0.03):
    """Fuel leaving the tip runs down the lower wall of the filler neck, leaves the neck's end and falls to the surface.
    -> (points down to the level, plunge point)."""
    bot = -(NECK_RI - 0.055) * SP_NOUT
    tip_s = float(np.dot(SP_TIP - NECK_AX0, SP_D))
    pts = []
    for s_ in np.arange(tip_s, NECK_LEN - 0.02, step):
        f = sm((s_ - tip_s) / 0.35)
        base = NECK_AX0 + SP_D * s_
        pts.append(base + f * bot + (1 - f) * (SP_TIP - NECK_AX0 - SP_D * tip_s))
    E = pts[-1]
    v = SP_D * 1.6                                                   # leaves the neck at ~1.6 units/s along it
    for k in range(1, 200):
        u = k * 0.012                                               # seconds of free fall (g = 98 units/s^2)
        pts.append(E + np.array((v[0] * u, 0.0, v[2] * u - 0.5 * 98.0 * u * u)))
        if pts[-1][2] < lvl - 0.05:
            break
    P = np.array(pts)
    below = np.where(P[:, 2] <= lvl)[0]
    if len(below):
        j = below[0]
        if j == 0:
            return P[:2], P[0]
        a, b = P[j - 1], P[j]
        f = (a[2] - lvl) / max(1e-9, a[2] - b[2])
        hit = a + (b - a) * f
        P = np.concatenate([P[:j], [hit + np.array((0, 0, -0.03))]])
        return P, hit
    return P, P[-1]


def level_s(lvl):
    """Arc length along the spout below which the spout lies under the fuel level."""
    below = np.where(SP_P[:, 2] < lvl)[0]
    return float(SP_S[below[0]]) if len(below) else SP_LEN


def clip_profile(prof, xmax):
    """Clip a revolve profile [(r, x)] (closed, x along the axis) at x <= xmax."""
    out = []
    n = len(prof)
    for i in range(n):
        a, b = prof[i], prof[(i + 1) % n]
        ina, inb = a[1] <= xmax, b[1] <= xmax
        if ina:
            out.append(a)
        if ina != inb:
            t = (xmax - a[1]) / (b[1] - a[1])
            out.append((a[0] + (b[0] - a[0]) * t, xmax))
    return out


def clip_poly_z(poly, zmax):
    """Clip a closed xz polygon to z <= zmax -> (polygon, flags: edge i starts on the cut line)."""
    out, flag = [], []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ina, inb = a[1] <= zmax, b[1] <= zmax
        if ina:
            out.append(a)
        if ina != inb:
            t = (zmax - a[1]) / (b[1] - a[1])
            out.append((a[0] + (b[0] - a[0]) * t, zmax))
    flags = [abs(out[i][1] - zmax) < 1e-9 and abs(out[(i + 1) % len(out)][1] - zmax) < 1e-9 for i in range(len(out))]
    return out, flags


class Particles:
    """Air (pale motes) drawn in through the hole, up the tube, through the chamber and down the port into the venturi
    throat, where it becomes bubbles in the fuel; fuel bubbles through the outlet, venturi and spout (speed ~ 1/area:
    fast and stretched in the throat); bubbles stirred into the tank where the stream plunges in."""

    def __init__(self, M, st):
        self.M, self.st = M, st
        self.objects = []
        rng = np.random.default_rng(5)
        # air path
        i_h = int(np.searchsorted(SP_S, HOLE_S))
        tube = [SP_P[i] + TUBE_OFF * nout_at(i) for i in range(i_h - 3, 2, -1)]
        air = [HOLE_C + 0.07 * SP_NOUT, HOLE_C] + tube + [np.array((1.03, 0, 0.06)), np.array((0.72, 0, 0.44)), np.array((0.62, -0.05, 0.52)),
                                                       np.array((0.35, -0.08, 0.53)), np.array((0.17, -0.03, 0.46)), np.array((0.15, 0, 0.45)),
                                                       np.array((-0.08, 0, VEN_Z + 0.03)), np.array((-0.06, -0.02, VEN_Z)),
                                                       np.array((0.10, -0.04, VEN_Z))]
        A = smooth_path(air, 0.01, 2)
        sp = np.ones(len(A)) * 2.6                                   # units / s of the air (at full flow)
        sp[: 8] = 1.2
        for k, p in enumerate(A):
            if 0.2 < p[0] < 0.7 and p[2] > 0.44:
                sp[k] = 0.55                                         # slow drift across the chamber
            if p[0] < 0.0 and p[2] < VEN_Z + 0.04:
                sp[k] = 4.0
        self.A = A
        self.i_cham = int(next(k for k, p in enumerate(A) if p[0] < 0.75 and p[2] > 0.4))
        seg = np.linalg.norm(np.diff(A, axis=0), axis=1)
        self.A_t = np.concatenate([[0], np.cumsum(seg / ((sp[:-1] + sp[1:]) / 2))])
        self.A_x = A
        self.air_spacing = 0.045
        self.n_air = int(self.A_t[-1] / self.air_spacing) + 2
        self.air_jit = rng.normal(0, 1, (self.n_air * 4, 3)) * 0.004
        # fuel bubble path (body) and spout path
        body = smooth_path([(XV, -0.06, Z_SEAT - 0.05), (XV, -0.08, 0.0), (XV + 0.02, -0.10, 0.08), (-0.3, -0.07, VEN_Z), (-0.13, -0.03, VEN_Z),
                            (-0.03, -0.03, VEN_Z), (0.12, -0.05, VEN_Z)], 0.01, 3)
        rb = np.array([0.19 if p[0] < -0.3 else (0.055 if -0.13 <= p[0] <= -0.03 else (0.12 if p[0] < -0.13 else 0.055 + (p[0] + 0.03) / 0.15 * 0.06)) for p in body])
        self.B, self.B_v = body, 3.0 * (0.075 / rb) ** 2
        segb = np.linalg.norm(np.diff(body, axis=0), axis=1)
        self.B_t = np.concatenate([[0], np.cumsum(segb / ((self.B_v[:-1] + self.B_v[1:]) / 2))])
        spo = np.array([p - 0.022 * nout_at(i) - np.array((0, 0.03, 0)) for i, p in enumerate(SP_P)])
        self.S = spo
        segs = np.linalg.norm(np.diff(spo, axis=0), axis=1)
        self.S_t = np.concatenate([[0], np.cumsum(segs / 3.0)])
        self.n_b, self.n_s, self.n_k = 34, 22, 46
        self.bjit = rng.uniform(-1, 1, (200, 3))
        self.bsize = rng.uniform(0.6, 1.3, 200)
        self.tank_seed = rng.uniform(0, 1, (self.n_k, 5))
        bm = bmesh.new()
        sphere_bm(bm, (0, 0, 0), 1.0, 12)
        self.sph = bpy.data.meshes.new("bub")
        bm.to_mesh(self.sph)
        bm.free()
        self.sph.shade_smooth()
        self.sph.materials.append(M["bubble"])
        bm = bmesh.new()
        sphere_bm(bm, (0, 0, 0), 1.0, 10)
        self.aird = bpy.data.meshes.new("airm")
        bm.to_mesh(self.aird)
        bm.free()
        self.aird.shade_smooth()
        self.aird.materials.append(M["air"])
        self.pool_air = [self._new(f"air{i}", self.aird) for i in range(self.n_air + 4)]
        self.pool_b = [self._new(f"bub{i}", self.sph) for i in range(self.n_b + self.n_s + self.n_k)]

    def _new(self, name, me):
        ob = link(bpy.data.objects.new(name, me))
        ob.visible_shadow = False
        ob.hide_render = True
        self.objects.append(ob)
        return ob

    @staticmethod
    def _at(path, times, t):
        k = np.searchsorted(times, t)
        k = min(max(k, 1), len(times) - 1)
        f = (t - times[k - 1]) / max(1e-9, times[k] - times[k - 1])
        p = path[k - 1] + (path[k] - path[k - 1]) * f
        d = path[k] - path[k - 1]
        return p, d / (np.linalg.norm(d) + 1e-9), k

    def update(self, tau):
        st = self.st
        # ---------------- air: emitted at the hole while it is open and fuel flows (air clock), then travels on
        aclk = st.clock(st.aclk, tau)
        mclk = st.clock(st.fclk, tau)                             # motion clock (stops when the flow stops)
        if st.t_cov <= tau < st.T:                               # covered: the air already inside is sucked through
            mclk = st.clock(st.fclk, st.t_cov) + 0.35 * (tau - st.t_cov)
        if tau >= st.ff["cov"]:
            mclk = st.clock(st.fclk, st.ff["cov"]) + 1.2 * (tau - st.ff["cov"])
        sp = self.air_spacing
        # emission happens at air-clock values e = j*sp; its position: travel time = (motion clock at now) - (motion clock when emitted)
        # approximate the emission's motion-clock value by mapping air clock -> motion clock through the stored arrays
        k_last = int(math.floor(aclk / sp))
        used = 0
        kmin = 0                                                  # the air path is revealed line by line
        if tau < st.T:
            Ls = st.Ls
            if tau < Ls[8]:
                kmin = len(self.A)
            elif tau < Ls[9]:
                kmin = self.i_cham
            elif tau < Ls[10]:
                kmin = int(self.i_cham * (1 - ramp(tau, Ls[9] + 0.2, st.Le[9])))
        for j in range(k_last, k_last - self.n_air - 2, -1):
            if j < 0 or used >= len(self.pool_air):
                break
            e = j * sp
            te = float(np.interp(e, st.aclk, st.ts))
            age = mclk - (st.clock(st.fclk, te) if te < st.t_cov else mclk)
            if te >= st.t_cov and tau < st.T:
                continue
            if age < 0 or age > self.A_t[-1]:
                if age > self.A_t[-1]:
                    break
                continue
            p, d, k = self._at(self.A, self.A_t, age)
            if k < kmin:
                continue
            ob = self.pool_air[used]
            used += 1
            in_fuel = p[0] < 0.0 and p[2] < VEN_Z + 0.06
            ob.hide_render = False
            jit = self.air_jit[j % len(self.air_jit)]
            ob.location = tuple(p + jit)
            r = 0.0075 if not in_fuel else 0.011
            ob.scale = (r, r, r)
            ob.data = self.sph if in_fuel else self.aird
        for ob in self.pool_air[used:]:
            ob.hide_render = True
        # ---------------- fuel bubbles in the body and the spout (only where fuel is)
        flow_on = st.flow_rate(tau) > 0.02 or (st.t_cov <= tau < st.t_click)
        fr_body = 1.0 if tau >= st.t_first_open + 0.5 else 0.0
        o_sp = 1.0 if (st.t_first_open + 0.95 <= tau) else 0.0
        used = 0
        sp_b = self.B_t[-1] / self.n_b
        base = mclk % sp_b
        for i in range(self.n_b):
            ob = self.pool_b[used]; used += 1
            age = base + i * sp_b
            if not (fr_body and flow_on) or tau < st.t_first_open + 0.3:
                ob.hide_render = True
                continue
            p, d, k = self._at(self.B, self.B_t, age)
            v = self.B_v[min(k, len(self.B_v) - 1)]
            jit = self.bjit[i] * np.array((0.02, 0.012, 0.02)) * (0.4 if -0.13 <= p[0] <= -0.03 else 1.0)
            ob.hide_render = False
            ob.location = tuple(p + jit)
            r = 0.0085 * self.bsize[i]
            stretch = min(3.2, 1 + 0.25 * v * (1 if tau < st.t_cov else 0.3))
            ob.rotation_euler = Vector(d).to_track_quat("Z", "Y").to_euler()
            ob.scale = (r, r, r * stretch)
        sp_s = self.S_t[-1] / self.n_s
        base = mclk % sp_s
        lvl = st.level(tau)
        for i in range(self.n_s):
            ob = self.pool_b[used]; used += 1
            age = base + i * sp_s
            p, d, k = self._at(self.S, self.S_t, age)
            back = self._back(tau)
            if not (flow_on and o_sp) or SP_S[min(k, len(SP_S) - 1)] < back:
                ob.hide_render = True
                continue
            jit = self.bjit[60 + i] * np.array((0.025, 0.01, 0.025))
            ob.hide_render = False
            ob.location = tuple(p + jit)
            r = 0.008 * self.bsize[60 + i]
            ob.rotation_euler = Vector(d).to_track_quat("Z", "Y").to_euler()
            ob.scale = (r, r, r * 1.8)
        # ---------------- tank / neck bubbles: stirred in where the stream plunges (or at the tip when it is submerged)
        tip_sub = lvl >= SP_TIP[2] - 0.02
        if tip_sub:
            src = SP_TIP + SP_D * 0.02
        else:
            src = stream_path(lvl)[1]
        stream = st.flow_rate(tau) > 0.02 and tau >= st.t_stream - 0.5
        life = 1.4
        clk = st.clock(st.sig, tau)
        for i in range(self.n_k):
            ob = self.pool_b[used]; used += 1
            a, b, c, dd, e = self.tank_seed[i]
            age = (clk + a * life) % life
            born = clk - age
            # was the plume active when this bubble was born?
            tb = float(np.interp(born, st.sig, st.ts))
            if not (st.flow_rate(tb) > 0.02 and tb >= st.t_stream) and not (st.t_click <= tb < st.t_click + 0.6):
                ob.hide_render = True
                continue
            f = age / life
            dn = 0.55 * (1 - math.exp(-f * 7)) * (0.5 + c)       # carried down by the plunge, then rising
            up = 1.9 * f ** 1.6 * (0.6 + dd)
            spread = 0.35 * (b - 0.5) * (0.3 + f)
            if tip_sub:
                pos = src + np.array((spread * 0.6, -0.12 * e - 0.02, -0.25 * dn + 0.9 * up * 0.35))
            else:
                pos = src + np.array((spread, -0.25 * e - 0.03, -dn + up))
            if pos[2] > lvl - 0.012 or (pos[2] > TANK_Z1 - TANK_WALL and not in_neck(pos)):
                ob.hide_render = True
                continue
            if pos[2] < TANK_Z0 + 0.1 or pos[0] > TANK_X1 - 0.1:
                ob.hide_render = True
                continue
            ob.hide_render = False
            ob.location = tuple(pos)
            r = 0.012 * (0.5 + e)
            ob.rotation_euler = (0, 0, 0)
            ob.scale = (r, r, r)
        for ob in self.pool_b[used:]:
            ob.hide_render = True

    def _back(self, tau):
        st = self.st
        if tau < st.t_click + 0.15 or tau >= st.t_refill:
            return 0.0
        return SP_LEN * ramp(tau, st.t_click + 0.15, st.t_click + 1.6)


def in_neck(p):
    v = np.asarray(p) - NECK_AX0
    s = float(np.dot(v, SP_D))
    r = np.linalg.norm(v - s * SP_D)
    return 0 <= s <= NECK_LEN + 0.3 and r < NECK_RI - 0.01
