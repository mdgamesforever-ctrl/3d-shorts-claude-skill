"""Set "data": the records of the explosions.

  seismo  a drum seismograph of a Norwegian station on its bench: a drum wrapped in paper turns, a pen arm rides on it
          and writes the ground motion; "events": [[shot seconds, amplitude 0..1], ...] (the first blast small, the
          second about 250 times stronger in energy - a much bigger swing).  Frame: bench top z = 0, drum axis along x.
  map     a north-polar map (Natural Earth, azimuthal equidistant, 1 unit = 1 degree of latitude from the pole) lying
          flat at z = 0: the Kursk's position in the Barents Sea (69.6 N, 37.6 E), a ring spreading out from it,
          stations across northern Europe that light up as it passes, a line growing over the pole to Alaska;
          help: track 0..1 arrows from Britain and Norway toward the Barents Sea (stopped short: "hold" track)
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import lib as L

LAT_MIN, LON_DOWN = 40.0, 30.0
SITE = (37.6, 69.6)                       # lon, lat - the Kursk, Barents Sea
STATIONS = {"NORSAR": (11.0, 61.0), "Finland": (25.0, 61.4), "Sweden": (17.6, 59.9), "Denmark": (12.4, 55.7),
            "Germany": (11.6, 50.6), "Alaska": (-147.7, 64.8)}
HELP_FROM = {"Britain": (-4.8, 56.0), "Norway": (10.4, 63.4)}


def pxy(lon, lat):
    """Map coordinates (units = degrees from the pole) of a lon / lat: matches textures.polar."""
    r = 90.0 - lat
    a = math.radians(lon - LON_DOWN)
    return (r * math.sin(a), -r * math.cos(a))


def gc_points(p0, p1, n=80):
    """Great-circle points between two (lon, lat) pairs."""
    def v(lon, lat):
        lo, la = math.radians(lon), math.radians(lat)
        return np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])
    a, b = v(*p0), v(*p1)
    om = math.acos(max(-1.0, min(1.0, float(a @ b))))
    out = []
    for u in np.linspace(0, 1, n):
        p = (math.sin((1 - u) * om) * a + math.sin(u * om) * b) / math.sin(om)
        out.append((math.degrees(math.atan2(p[1], p[0])), math.degrees(math.asin(p[2]))))
    return out


def build(mode="seismo", events=None, drum_speed=0.25, ring=0.0, line=0.0, help=0.0, hold=1.0, stations=None, **_):
    parts, anchors, anims, free, embed, sg, ground = {}, {}, [], {}, {}, {}, []
    if mode == "seismo":
        return _seismo(events or [[0.5, 1.0]], drum_speed)
    TR, TL, TH, THo = L.track(ring), L.track(line), L.track(help), L.track(hold)
    shp = L.os.path.abspath(L.os.path.join(L.HERE, "..", "..", "out", "kursk-long", "data", "naturalearth_lowres.shp"))
    png = L.texture("polar_map", {"kind": "polar", "shp": shp, "lat_min": LAT_MIN, "lon_down": LON_DOWN, "size": 4096})
    R = 90.0 - LAT_MIN
    plane = L.text_tex_plane("polar_map", (0, 0, 0), 2 * R, 2 * R, png, rot=(0, 0, 0), rough=0.8)
    parts["map"] = [plane]
    ground.append("map")
    base = L.box("map_table", (0, 0, -0.65), (2 * R + 2, 2 * R + 2, 1.2), L.paint("table", "#16191b", 0.7, 0.05, 2.0))
    parts["table"] = [base]
    ground.append("table")
    embed["map"] = "printed on the table top"
    red = L.emit("site_red", "#ff5a3c", 6.0)
    sx, sy = pxy(*SITE)
    site = L.cyl("site_dot", (sx, sy, 0.0), (sx, sy, 0.25), 0.55, red, n=32)
    parts["site"] = [site]
    anchors["site"] = (sx, sy, 0.3)
    embed["site"] = "a marker on the map"
    ring_m = L.emit("ring_glow", "#ffb27a", 3.0)
    rg = L.mesh("pulse_ring", [(0, 0, 0)] * 3, [(0, 1, 2)], ring_m)
    rg.location = (sx, sy, 0.05)

    def set_ring(r, w=0.35, n=160):
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        vin = np.stack([(r - w) * np.cos(a), (r - w) * np.sin(a), np.zeros(n)], 1)
        vout = np.stack([r * np.cos(a), r * np.sin(a), np.zeros(n)], 1)
        fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        rg.data.clear_geometry()
        rg.data.from_pydata(np.concatenate([vin, vout]).tolist(), [], fs)
        rg.data.update()
    parts["ring"] = [rg]
    embed["ring"] = "a mark drawn on the map"
    free["ring"] = "a mark drawn on the map"
    st_m = {}
    st_objs = []
    for nm, ll in STATIONS.items():
        if stations is not None and nm not in stations:
            continue
        x, y = pxy(*ll)
        m = L.emit(f"st_{nm}", "#7fe0ff", 0.4)
        o = L.cyl(f"station_{nm}", (x, y, 0.0), (x, y, 0.18), 0.4, m, n=24)
        st_objs.append(o)
        st_m[nm] = (m, math.hypot(x - sx, y - sy))
        anchors["st_" + nm] = (x, y, 0.3)
    parts["stations"] = st_objs
    embed["stations"] = "markers on the map"
    # the line over the pole to Alaska
    pts = [pxy(*p) + (0.12,) for p in gc_points(SITE, STATIONS["Alaska"], 90)]
    line_m = L.emit("line_glow", "#ffd08a", 4.0)
    lob = L.tube_path("alaska_line", pts, 0.16, line_m, n=10)
    parts["line"] = [lob]
    embed["line"] = "drawn on the map"
    lv = np.array([v.co.z for v in lob.data.vertices])
    # reveal by moving vertices past the head back onto the head point
    pts_np = np.array(pts)
    cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts_np[:, :2], axis=0), axis=1))])
    base_co = np.zeros(len(lob.data.vertices) * 3)
    lob.data.vertices.foreach_get("co", base_co)
    base_co = base_co.reshape(-1, 3)
    # nearest path parameter for each vertex
    vpar = np.array([cum[np.argmin(np.linalg.norm(pts_np[:, :2] - c[:2], axis=1))] for c in base_co])
    arrows = []
    if help:
        ar_m = L.emit("help_arrow", "#9fe8a8", 4.0)
        for nm, ll in HELP_FROM.items():
            ap = [pxy(*p) + (0.12,) for p in gc_points(ll, SITE, 50)]
            ob = L.tube_path(f"help_{nm}", ap, 0.18, ar_m, n=10)
            o0 = L.cyl(f"help_src_{nm}", (ap[0][0], ap[0][1], 0.0), (ap[0][0], ap[0][1], 0.2), 0.45, ar_m, n=24)
            cone = L.cyl(f"help_head_{nm}", (0, 0, 0), (1.2, 0, 0), 0.5, ar_m, n=16, r1=0.0)
            apn = np.array(ap)
            acum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(apn[:, :2], axis=0), axis=1))])
            co = np.zeros(len(ob.data.vertices) * 3)
            ob.data.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            par = np.array([acum[np.argmin(np.linalg.norm(apn[:, :2] - c[:2], axis=1))] for c in co])
            arrows.append((ob, cone, apn, acum, co, par))
            parts[f"help_{nm}"] = [ob, o0, cone]
            embed[f"help_{nm}"] = "drawn on the map"
            free[f"help_{nm}"] = "drawn on the map"
            anchors["help_" + nm] = (ap[0][0], ap[0][1], 0.3)

    def _anim(s, t):
        r = TR(s) * 75.0
        set_ring(max(0.4, r))
        rg.hide_render = TR(s) <= 0.001 or TR(s) >= 0.999
        for nm, (m, d) in st_m.items():
            e = [n for n in m.node_tree.nodes if n.type == "EMISSION"][0]
            hit = r >= d
            e.inputs["Strength"].default_value = 8.0 if hit else 0.4
            e.inputs["Color"].default_value = L.hexlin("#ffd27a" if hit else "#7fe0ff")
        head = TL(s) * cum[-1]
        hp = np.array([np.interp(head, cum, pts_np[:, j]) for j in range(3)])
        co = np.where((vpar > head)[:, None], hp[None, :], base_co)
        lob.data.vertices.foreach_set("co", co.ravel())
        lob.data.update()
        lob.hide_render = TL(s) <= 0.002
        for ob, cone, apn, acum, co0, par in arrows:
            u = TH(s) * THo(s) * 0.82                         # they stop short of the site: help held back
            hd = u * acum[-1]
            hp = np.array([np.interp(hd, acum, apn[:, j]) for j in range(3)])
            c2 = np.where((par > hd)[:, None], hp[None, :], co0)
            ob.data.vertices.foreach_set("co", c2.ravel())
            ob.data.update()
            ob.hide_render = TH(s) <= 0.002
            k = min(len(apn) - 1, int(np.searchsorted(acum, hd)))
            dv = Vector(apn[min(len(apn) - 1, k + 1)] - apn[max(0, k - 1)])
            dv.z = 0
            cone.matrix_world = Matrix.Translation(Vector(hp)) @ dv.to_track_quat("X", "Z").to_matrix().to_4x4()
            cone.hide_render = TH(s) <= 0.002
    anims.append(_anim)

    def _env():
        L.hide_studio()
        L.world_grad("#0e1416", "#040506", strength=0.4)
        L.light("map_key", "AREA", (10.0, -30.0, 60.0), (0.0, 0.0, 0.0), 2.4e5, "#f2f6ff", size=30.0)
        L.exposure(0.0)
    return L.finish(parts, anchors, {}, anims, after=[_env], free=free, ground=ground, embed_ok=embed, self_group=sg,
                    clip=(0.1, 2000.0))


def _seismo(events, drum_speed):
    parts, anchors, free, embed, sg = {}, {}, {}, {}, {}
    bench = L.box("bench", (0, 0, -0.03), (1.6, 0.9, 0.06), L.metal("bench_top", "#3a3d3c", 0.5, 0.1, 4.0))
    leg = L.box("bench_body", (0, 0, -0.5), (1.5, 0.8, 0.88), L.paint("bench_body", "#2b2f30", 0.6, 0.05, 2.0))
    parts["bench"] = [bench, leg]
    frame_m = L.paint("seis_frame", "#5f6a63", 0.45, 0.06, 3.0)
    alu = L.metal("seis_alu", "#b7bab6", 0.3, 0.05, 10.0)
    R_D, LEN = 0.12, 0.5
    AXZ = 0.26
    supports = [L.box(f"drum_support_{k}", (sx, 0.0, AXZ / 2), (0.03, 0.12, AXZ), frame_m) for k, sx in enumerate((-0.3, 0.3))]
    base = L.box("seis_base", (0, 0.05, 0.015), (0.75, 0.42, 0.03), frame_m)
    parts["frame"] = supports + [base]
    sg["frame"] = "one instrument frame"
    paper = L.texture("drum_paper", {"kind": "drum_paper"})
    pm, pp = L.principled("drum_paper_m", "#ffffff", 0.0, 0.7)
    im = L._node(pm.node_tree, "ShaderNodeTexImage", -400, 0)
    im.image = bpy.data.images.load(paper, check_existing=True)
    pm.node_tree.links.new(im.outputs["Color"], pp.inputs["Base Color"])
    drum = L.cyl("drum", (-LEN / 2, 0, 0), (LEN / 2, 0, 0), R_D, pm, n=96)
    # cylindrical UVs for the paper
    me = drum.data
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index].co
            a = (math.atan2(v.z, v.y) / (2 * math.pi)) % 1.0
            uv.data[li].uv = (a, v.x / LEN + 0.5)
    drum.location = (0, 0, AXZ)
    axle = L.cyl("drum_axle", (-0.32, 0, AXZ), (0.32, 0, AXZ), 0.012, alu, n=12)
    parts["drum"] = [drum, axle]
    embed["drum"] = "the drum turns on its axle in the supports"
    sg["drum"] = "drum and axle"
    # pen arm: pivot post behind the drum, arm reaching over the top
    post = L.cyl("pen_post", (0.0, 0.2, 0.03), (0.0, 0.2, AXZ + R_D + 0.03), 0.012, alu, n=12)
    arm = L.box("pen_arm", (0.0, 0.1, 0.0), (0.008, 0.2, 0.006), alu)
    tip = L.cyl("pen_tip", (0.0, 0.0, 0.0), (0.0, 0.0, -0.028), 0.004, L.paint("pen_ink", "#20232a", 0.4, 0.0, 1.0), n=8, r1=0.001)
    pen = L.join([arm, tip], "pen")
    pen.location = (0.0, 0.0, AXZ + R_D + 0.028)
    parts["pen"] = [post, pen]
    embed["pen"] = "the pen rests on the paper; the arm on its pivot"
    sg["pen"] = "pen arm on its post"
    ink = L.paint("ink_trace", "#1c2a52", 0.5, 0.0, 1.0)
    trace = L.mesh("trace", [(0, 0, 0)] * 3, [(0, 1, 2)], ink)
    parts["trace"] = [trace]
    embed["trace"] = "ink on the paper"
    sg["trace"] = "ink on the paper"
    W_ = 2 * math.pi * drum_speed           # rad / s of the drum

    def amp(tt):
        a = 0.015 * math.sin(17.0 * tt) * math.sin(3.1 * tt)
        for at, A in events:
            tau = tt - at
            if tau > 0:
                a += A * math.exp(-tau / (0.9 + 1.6 * A)) * math.sin(2 * math.pi * 3.2 * tau) * min(1.0, tau / 0.06)
        return a

    def _anim(s, t):
        tl = t - L.T0
        drum.rotation_euler = (-W_ * tl, 0.0, 0.0)
        a = amp(tl)
        x = 0.075 * a
        pen.matrix_world = Matrix.Translation((0.0, 0.2, AXZ + R_D + 0.028)) @ Matrix.Rotation(-math.atan2(x, 0.2), 4, "Z") @ Matrix.Translation((0.0, -0.2, 0.0))
        # trace: the last 0.9 turn of history laid on the paper
        hist = np.linspace(max(-4.0, tl - 0.9 * 2 * math.pi / W_), tl, 500)
        verts, faces = [], []
        for i, tt in enumerate(hist):
            ang = math.pi / 2 + W_ * (tl - tt)          # written at the top, carried toward the viewer as the drum turns
            xx = 0.075 * amp(tt)
            r = R_D + 0.0012
            y, z = r * math.cos(ang), AXZ + r * math.sin(ang)
            verts += [(xx - 0.0012, y, z), (xx + 0.0012, y, z)]
            if i:
                faces.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
        trace.data.clear_geometry()
        trace.data.from_pydata(verts, [], faces)
        trace.data.update()
    anchors["pen"] = (0.0, 0.0, AXZ + R_D)
    anchors["drum"] = (0.0, -R_D, AXZ)

    def _env():
        L.hide_studio()
        L.world_grad("#20272a", "#08090a", strength=0.35)
        L.light("desk_lamp", "SPOT", (-0.5, -0.6, 1.1), (0.0, 0.0, AXZ), 160.0, "#fff1d8", size=0.1, spot_deg=55)
        L.light("fill", "AREA", (0.9, -0.9, 0.7), (0.0, 0.0, 0.2), 25.0, "#cfe2ff", size=0.8)
        L.exposure(0.0)
    return L.finish(parts, anchors, {}, [_anim], after=[_env], free=free, ground=["bench"], embed_ok=embed, self_group=sg,
                    clip=(0.01, 50.0))
