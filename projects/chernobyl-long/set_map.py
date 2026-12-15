"""Set "map": where the alarm went off.

view "monitor": a radiation portal monitor at the Forsmark plant in Sweden, at the staff entrance (no one in it): two
    detector columns, a top beam with a red beacon and a count display; alarm 0/1 makes the beacon flash and the count
    jump; morning light from the doorway.
view "map": a map of northern and eastern Europe lying flat (Natural Earth 1:110m, equirectangular about 54 N, 1 unit =
    1 degree of latitude); pins at Forsmark and Chernobyl; line 0..1 draws the trace back from Forsmark to Chernobyl
    (about 1,100 km) as a glowing line raised slightly off the map.
"""
import bpy, math, os
import numpy as np
from mathutils import Vector, Matrix
import lib as L

K = math.cos(math.radians(54.0))
LON0, LON1, LAT0, LAT1 = 8.0, 36.0, 44.0, 64.0
CHERNOBYL = (30.10, 51.39)
FORSMARK = (18.17, 60.40)
SHP = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "out", "chernobyl-long", "data", "naturalearth_lowres.shp")


def mxy(lon, lat):
    return ((lon - 22.0) * K, lat - 54.0)


def _map(M, line=0.0, **_):
    parts, anchors, anim, free, embed = {}, {}, [], {}, {}
    w, h = (LON1 - LON0) * K, (LAT1 - LAT0)
    png = L.texture("europe_map", {"kind": "europe", "shp": os.path.realpath(SHP), "height": 2400})
    mp = L.text_tex_plane("europe_map", (0, 0, 0.0), w, h, png, rot=(0, 0, 0), emit_strength=0.05, rough=0.75)
    table = L.box("map_table", (0, 0, -0.06), (w + 0.6, h + 0.6, 0.1), M["table"])
    parts["map"] = [table, mp]
    pins = []
    for nm, (lon, lat), col in (("forsmark", FORSMARK, "pin_blue"), ("chernobyl", CHERNOBYL, "pin_red")):
        x, y = mxy(lon, lat)
        pins.append(L.cyl(f"pin_{nm}", (x, y, 0.0), (x, y, 0.35), 0.025, M["steel"], n=10))
        pins.append(L.uv_sphere(f"pinhead_{nm}", (x, y, 0.42), 0.09, M[col], seg=16, rings=8))
        anchors[nm] = (x, y, 0.55)
    parts["pins"] = [L.join(pins, "pins")]
    # the trace line: a tube from Forsmark arcing back to Chernobyl, grown by hiding segments
    a, b = Vector((*mxy(*FORSMARK), 0.45)), Vector((*mxy(*CHERNOBYL), 0.45))
    N = 60
    pts = [a.lerp(b, u) + Vector((0, 0, 1.2 * math.sin(math.pi * u))) for u in np.linspace(0, 1, N + 1)]
    segs = [L.tube_path(f"trace_{k}", [pts[k], pts[k + 1]], 0.035, M["trace"], n=8) for k in range(N)]
    parts["trace"] = segs
    free["trace"] = "a drawn line above the map (diagram)"
    head = L.uv_sphere("trace_head", tuple(a), 0.07, M["trace"], seg=12, rings=6)
    parts["trace_head"] = [head]
    free["trace_head"] = "the moving end of the drawn line (diagram)"
    lt = L.track(line)

    def _ln(s, t):
        u = L.clamp01(lt(s))
        n = int(math.floor(u * N + 1e-6))
        for k, sg in enumerate(segs):
            sg.hide_render = bool(k >= n)
        p = pts[min(N, n)]
        head.location = p - a
        head.hide_render = bool(u <= 0.0 or u >= 1.0)
    anim.append(_ln)

    def _env():
        L.hide_studio()
        L.world_grad("#1a2230", "#07090c", strength=0.5)
        L.light("map_key", "AREA", (-4, -10, 12), (0, 0, 0), 3500, "#f4f0e6", size=10.0)
        L.light("map_fill", "AREA", (8, 6, 8), (0, 0, 0), 600, "#cfe0ff", size=8.0)
    embed.update({"map": "map printed on its board", "pins": "pins stuck into the board",
                  "trace_head": "the glowing tip of the line being drawn sits on the line"})
    return parts, anchors, anim, free, embed, ["map"], _env


def _monitor(M, alarm=0.0, count=None, **_):
    parts, anchors, anim, free, embed = {}, {}, [], {}, {}
    fl = L.box("floor", (0, 0, -0.1), (8, 10, 0.2), M["floor"])
    walls = L.join([L.box("wall_l", (-3.0, 0, 1.6), (0.2, 10, 3.2), M["wall"]), L.box("wall_r", (3.0, 0, 1.6), (0.2, 10, 3.2), M["wall"]),
                    L.box("ceil", (0, 0, 3.25), (6.2, 10, 0.1), M["wall"])], "corridor")
    door = L.join([L.box("door_frame_l", (-0.9, 4.0, 1.1), (0.1, 0.25, 2.2), M["steel"]), L.box("door_frame_r", (0.9, 4.0, 1.1), (0.1, 0.25, 2.2), M["steel"]),
                   L.box("door_frame_t", (0, 4.0, 2.25), (1.9, 0.25, 0.1), M["steel"])], "door_frame")
    back = L.join([L.box("back_wall_l", (-1.95, 4.0, 1.6), (2.0, 0.2, 3.2), M["wall"]), L.box("back_wall_r", (1.95, 4.0, 1.6), (2.0, 0.2, 3.2), M["wall"]),
                   L.box("back_wall_t", (0, 4.0, 2.75), (1.9, 0.2, 0.9), M["wall"])], "back_wall")
    glow = L.box("daylight", (0, 4.35, 1.1), (1.7, 0.05, 2.2), M["daylight"])
    parts["room"] = [fl, walls, back, door, glow]
    # the portal: two columns 2.1 m tall, 0.9 m apart, a beam across the top
    cols = [L.box(f"col_{s}", (s * 0.6, 0.0, 1.05), (0.28, 0.6, 2.1), M["monitor"], bevel=0.03) for s in (-1, 1)]
    dets = [L.box(f"det_{s}", (s * 0.455, 0.0, 1.05), (0.012, 0.46, 1.7), M["detector"]) for s in (-1, 1)]
    beam = L.box("beam", (0, 0, 2.18), (1.48, 0.6, 0.16), M["monitor"], bevel=0.02)
    disp_png = L.texture("rad_display", {"kind": "plate", "text": "ALARM", "size": [512, 160], "bg": [30, 8, 8], "fg": [255, 70, 50]})
    disp = L.text_tex_plane("display", (0, -0.3045, 2.18), 0.34, 0.1, disp_png, emit_strength=2.0, rough=0.2)
    disp_off = L.box("display_glass", (0, -0.3015, 2.18), (0.36, 0.004, 0.12), M["glass_dark"])
    beacon = L.cyl("beacon", (0.6, 0.0, 2.26), (0.6, 0.0, 2.42), 0.07, M["beacon"], n=20)
    bbase = L.cyl("beacon_base", (0.6, 0.0, 2.24), (0.6, 0.0, 2.27), 0.085, M["steel"], n=20)
    parts["monitor"] = [L.join(cols + dets + [beam, bbase], "portal_monitor"), beacon, disp, disp_off]
    anchors["monitor"] = (0.0, -0.3, 2.45)
    anchors["beacon"] = (0.6, 0.0, 2.5)
    at = L.track(alarm)
    st = {}

    def _al(s, t):
        a = at(s)
        on = a > 0.5 and (t * 2.5) % 1.0 < 0.5
        bs = next(n for n in M["beacon"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bs.inputs["Emission Strength"].default_value = 40.0 if on else 0.0
        disp.hide_render = bool(not (a > 0.5))
        disp_off.hide_render = bool(a > 0.5)
        if "bl" in st:
            st["bl"].data.energy = 8.0 if on else 0.0
    anim.append(_al)

    def _env():
        L.hide_studio()
        L.world_grad("#20242a", "#08090a", strength=0.3)
        L.light("ceiling_key", "AREA", (0, -1.5, 3.1), (0, -1.0, 0), 220, "#f3f6ff", size=1.6)
        L.light("door_day", "AREA", (0, 4.6, 1.2), (0, -3, 1.0), 400, "#dfe9ff", size=1.8)
        st["bl"] = L.light("beacon_light", "POINT", (0.6, -0.15, 2.34), (0, 0, 0), 0.0, "#ff2a14", size=0.05)
    embed.update({"room": "floor, walls and door frame", "monitor": "portal columns on the floor, beacon on the beam, display set in the beam"})
    return parts, anchors, anim, free, embed, ["room"], _env


def build(view="map", **kw):
    M = {}
    M["table"] = L.paint("map_board", "#1c1f22", 0.7, 0.03, 1.0)
    M["steel"] = L.metal("pin_steel", "#b9bbb8", 0.25, 0.05)
    M["pin_red"] = L.simple("pin_red", "#c4261d", 0.0, 0.3, Coat_Weight=0.8)
    M["pin_blue"] = L.simple("pin_blue", "#e4e1d8", 0.0, 0.3, Coat_Weight=0.8)
    M["trace"] = L.emit("trace_line", "#ffb347", 6.0)
    M["floor"] = L.paint("corridor_floor", "#8a8780", 0.5, 0.06, 1.0)
    M["wall"] = L.paint("corridor_wall", "#d4d2c8", 0.8, 0.03, 1.0)
    M["daylight"] = L.emit("doorway_daylight", "#e9f0ff", 3.0)
    M["monitor"] = L.paint("monitor_paint", "#c8cbc6", 0.45, 0.05, 1.0)
    M["detector"] = L.simple("detector_panel", "#6d7275", 0.0, 0.5)
    M["glass_dark"] = L.simple("display_off", "#0d0f10", 0.0, 0.1)
    M["beacon"] = L.simple("beacon_red", "#9e1a12", 0.0, 0.2, Transmission_Weight=0.3, Emission_Color=L.hexlin("#ff2a14"), Emission_Strength=0.0)
    fn = _map if view == "map" else _monitor
    parts, anchors, anim, free, embed, ground, env = fn(M, **kw)
    sg = {k: "one assembly" for k in parts}
    return L.finish(parts, anchors, {}, anim, after=[env], free=free, ground=ground, embed_ok=embed, self_group=sg, clip=(0.02, 200.0))
