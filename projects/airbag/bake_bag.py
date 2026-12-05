"""Cloth simulation of the driver airbag (runs inside Blender, once):  out/airbag/cache/bag.npz

  blender -b --factory-startup -P projects/airbag/bake_bag.py -- [--sub 5] [--frames 300] [--test]

Stages (sim frames):
  A  1-110   packing: the flat two-panel bag (rear centre clamped on the inflator) is gathered by a shrinking ring
             and pressed down by the closed cover flaps into the module, so its folds are real cloth folds
  B  110-125 settle
  C  125-     deployment: gas pressure rises, the H tear seam opens (flaps swing out about their hinges), the bag
             bursts out and fills; then the padded block presses in while the gas vents and the bag goes soft.
Writes positions of every bag vertex per sim frame (float32) + faces + the flat rest coordinates (for the weave UVs)
+ the keyframe schedule (flap angles, block position, pressure) so the hero replays exactly what was simulated.
"""
import bpy, bmesh, math, os, sys, json, time
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo as G

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SUB = int(argv[argv.index("--sub") + 1]) if "--sub" in argv else 4
NF = int(argv[argv.index("--frames") + 1]) if "--frames" in argv else 160
TEST = "--test" in argv
PACK = "--pack" in argv               # run 1: drag the flat bag into the fold (goal springs + self-collision)
PACK_OUT = os.path.join(ROOT, "out", "airbag", "cache", "pack_s%d.npy" % SUB)
NPACK = 110
OUT = os.path.join(ROOT, "out", "airbag", "cache", os.environ.get("TESTNAME", "bag_test.npz") if TEST else "bag.npz")

# schedule (sim frames)
F_PACK_SHRINK = (0, 0)
F_PACK_PRESS = (0, 0)
F_DEPLOY = 10
F_FLAP = (13, 27)
F_BLOCK = (80, 130)
F_VENT = (85, 140)
P_MAX = 150.0


def sched():
    return {"F_DEPLOY": F_DEPLOY, "F_FLAP": F_FLAP, "F_BLOCK": F_BLOCK, "F_VENT": F_VENT, "P_MAX": P_MAX, "NF": NF}



def _fold_axis(c, h, dz_layer):
    """Side-to-centre accordion fold of coordinate c (flat band |c| <= h stays put, each side folds in pleats of width h
    toward the centre on its own half).  -> (new c, stack height in layers (smooth), flip sign of the sheet normal)."""
    a = np.abs(c)
    sg = np.sign(c) + (c == 0)
    u = (a - h) / h
    k = np.floor(np.maximum(u, 0.0))
    f = np.maximum(u, 0.0) - k
    odd = (k % 2) == 0                                     # pleat 1 (k = 0) runs edge -> centre
    cn = np.where(u <= 0, c, sg * np.where(odd, h - f * h, f * h))
    S = np.where(u <= 0, 0.5 * np.clip((u + 0.35) / 0.35, 0, 1) ** 2 * (u > -0.35),
                 u + np.sin(2 * np.pi * u) / (2 * np.pi) + 0.5)
    flip = np.where(u <= 0, 1.0, np.where(odd, -1.0, 1.0))
    return cn, S, flip


def fold_pack(rest, front):
    """Real driver-bag fold: sides accordion-folded to the centre, then top and bottom, so the clamped mouth stays at the
    bottom of the pack over the inflator.  Layer spacing DZ (no self-collision in the deployment sim)."""
    hx, hz = G.TRAY_HX - 0.08, G.TRAY_HZ - 0.08
    DZ = 0.006
    x, z = rest[:, 0], rest[:, 2]
    x1, Sx, fx = _fold_axis(x, hx, DZ)
    Tx = (np.ceil((G.R_BAG - hx) / hx) + 1.0)
    z1, Sz, fz = _fold_axis(z, hz, DZ)
    # z pleats carry the whole x stack; odd z pleats turn the stack upside down
    ylay = Sz * Tx + np.where(fz > 0, Sx, Tx - Sx)
    flip = fx * fz
    out = np.zeros_like(rest)
    out[:, 0], out[:, 2] = x1, z1
    out[:, 1] = G.Y_MOUTH + 0.01 + ylay * DZ * 2 + np.where(front, 1.0, -1.0) * flip * DZ * 0.45
    return out


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, NF
sc.render.fps = 24
sc.gravity = (0, 0, -0.0)


def link(ob):
    sc.collection.objects.link(ob)
    return ob


def mesh_obj(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    return link(bpy.data.objects.new(name, me))


# ---------------------------------------------------------------- the bag: icosphere -> two sewn flat discs
bm = bmesh.new()
bmesh.ops.create_icosphere(bm, subdivisions=SUB, radius=1.0)
V = np.array([v.co[:] for v in bm.verts])
F = [[v.index for v in f.verts] for f in bm.faces]
bm.free()
# sphere axis = Y (front y>0, rear y<0).  Snap verts near the equator onto it so the seam is a clean ring.
y = V[:, 1]
eq = np.abs(y) < 1e-6
xz = V[:, [0, 2]]
nxz = np.linalg.norm(xz, axis=1) + 1e-12
rflat = G.R_BAG * np.sqrt(np.clip(1 - np.abs(y), 0, 1))           # Lambert equal-area: uniform triangles on the disc
GAP = 0.012
rest = np.zeros_like(V)
rest[:, 0] = rflat * xz[:, 0] / nxz
rest[:, 2] = rflat * xz[:, 1] / nxz
rest[:, 1] = G.Y_MOUTH + np.where(eq, 0.0, np.sign(y) * GAP * np.minimum(1.0, (G.R_BAG - rflat) / 0.15 + 0.0))
front = y > 1e-6
rear = y < -1e-6
start = fold_pack(rest, front)
if not PACK and os.path.exists(PACK_OUT):
    start = np.load(PACK_OUT)
    print("deploy from the simulated pack", PACK_OUT)
if PACK:
    NF = NPACK
bag = mesh_obj("bag", rest, F)
kb = bag.shape_key_add(name="Basis")
kf_ = bag.shape_key_add(name="fold")
for i, p_ in enumerate(start):
    kf_.data[i].co = tuple(p_)
kf_.value = 1.0
if PACK:
    for f, v in ((1, 0.0), (90, 1.0)):
        kf_.value = v
        kf_.keyframe_insert("value", frame=f)
# pin group: the rear-panel mouth clamped around the inflator
vg = bag.vertex_groups.new(name="pin")
pin_idx = [int(i) for i in np.where(rear & (rflat < G.R_MOUTH))[0]]
vg.add(pin_idx, 1.0, "REPLACE")
if PACK:
    vg.add([i for i in range(len(V)) if i not in set(pin_idx)], float(os.environ.get("GW", "0.6")), "REPLACE")
cl = bag.modifiers.new("cloth", "CLOTH")
s = cl.settings
s.rest_shape_key = kb
s.quality = 16
s.mass = 0.08 * 4.0 ** (4 - SUB)            # vertex mass: keep the total mass (and the response to pressure) per area
s.air_damping = 2.0
s.tension_stiffness = s.compression_stiffness = 600.0
s.shear_stiffness = 60.0
s.bending_stiffness = float(os.environ.get("BS", "2.0"))
s.bending_model = "ANGULAR"
s.tension_damping = s.compression_damping = 4.0
s.shear_damping = 4.0
s.bending_damping = 0.3
s.vertex_group_mass = "pin"
s.pin_stiffness = 5.0
if PACK:
    s.pin_stiffness = 2.0
s.effector_weights.gravity = 0.0
s.use_pressure = not PACK
s.uniform_pressure_force = 0.0
s.pressure_factor = float(os.environ.get("PF", "1.0"))
s.use_pressure_volume = True
s.target_volume = float(os.environ.get("TV", "60.0"))
c = cl.collision_settings
c.use_collision = True
c.distance_min = 0.003
c.collision_quality = 4
c.use_self_collision = True
c.self_distance_min = float(os.environ.get("SD", "0.0015"))
c.self_friction = 3.0
c.friction = 0.5
cl.point_cache.frame_start, cl.point_cache.frame_end = 1, NF


def kf(prop_owner, path, pairs):
    for f, v in pairs:
        setattr(prop_owner, path, v)
        prop_owner.keyframe_insert(path, frame=f)


# pressure: off while packing, slight suction during the press (fabric pulls in), then the burst, then venting
P = [(1, 0.0), (F_DEPLOY, 0.0), (F_DEPLOY + 6, P_MAX),
     (F_VENT[0], P_MAX), (F_VENT[0] + 20, 2.0), (F_VENT[1], 0.25), (NF, 0.05)]
for f, v in (P if not PACK else []):
    s.uniform_pressure_force = v
    s.keyframe_insert("uniform_pressure_force", frame=f)


def collider(ob, outer=0.02, fr=5.0):
    if "--nocol" in argv or ob.name.rstrip("+-0123456789") in os.environ.get("SKIP", "inf,back,wz,wx,rim").split(","):
        return ob
    m = ob.modifiers.new("col", "COLLISION")
    ob.collision.thickness_outer = outer
    ob.collision.cloth_friction = min(fr, float(os.environ.get("FR", "0.3")))
    ob.collision.damping = float(os.environ.get("CD", "0.1"))
    return ob


# ---------------------------------------------------------------- colliders
def tube(name, r, y0, y1, n=64):
    vs, fs = [], []
    for k in range(n):
        a = 2 * math.pi * k / n
        vs += [(r * math.cos(a), y0, r * math.sin(a)), (r * math.cos(a), y1, r * math.sin(a))]
    for k in range(n):
        a, b = 2 * k, 2 * ((k + 1) % n)
        fs.append((a, b, b + 1, a + 1))
    return mesh_obj(name, vs, fs)


def disc(name, r, yy, n=64, hole=0.0):
    if hole > 0:
        vs, fs = [], []
        for k in range(n):
            a = 2 * math.pi * k / n
            vs += [(hole * math.cos(a), yy, hole * math.sin(a)), (r * math.cos(a), yy, r * math.sin(a))]
        for k in range(n):
            a_, b_ = 2 * k, 2 * ((k + 1) % n)
            fs.append((a_, b_, b_ + 1, a_ + 1))
        return mesh_obj(name, vs, fs)
    vs = [(0, yy, 0)] + [(r * math.cos(2 * math.pi * k / n), yy, r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    fs = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
    return mesh_obj(name, vs, fs)


# inflator puck (closed cylinder)
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=G.R_INF + 0.01, radius2=G.R_INF + 0.01,
                      depth=G.Y_INF1 - G.Y_INF0 + 0.04,
                      matrix=Matrix.Translation((0, (G.Y_INF0 + G.Y_INF1) / 2 - 0.02, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
me = bpy.data.meshes.new("inf"); bm.to_mesh(me); bm.free()
collider(link(bpy.data.objects.new("inf", me)))
# back plate (tray floor) with a hole for the inflator
back = collider(disc("back", 4.2, G.Y_TRAY0 + 0.04, hole=G.R_INF + 0.02))
# packing walls: top/bottom squeeze first (horizontal accordion pleats), then left/right, then they stay as the tray
# sides; after the press they shorten to the tray + cover-skirt height so the bag can leave through the front only
Y_WALL_TOP = G.Y_MOUTH + 1.15
walls = []
def wall(name, axis, sgn):
    T = 0.4
    if axis == "z":
        lo, hi = (-4.5, 0, 0), (4.5, 1, sgn * T)
    else:
        lo, hi = (0, 0, -4.5), (sgn * T, 1, 4.5)
    bm_ = bmesh.new()
    bmesh.ops.create_cube(bm_, size=1.0)
    for v in bm_.verts:
        v.co = Vector([l + (h - l) * (c + 0.5) for l, h, c in zip(lo, hi, v.co)])
    me_ = bpy.data.meshes.new(name); bm_.to_mesh(me_); bm_.free()
    ob = collider(link(bpy.data.objects.new(name, me_)), outer=0.04, fr=1.5)
    walls.append((ob, axis, sgn))
    return ob
for sgn in (1, -1):
    w = wall("wz%+d" % sgn, "z", sgn)
    w.location = (0, G.Y_TRAY0, sgn * (G.TRAY_HZ + 0.02))
    w2 = wall("wx%+d" % sgn, "x", sgn)
    w2.location = (sgn * (G.TRAY_HX + 0.02), G.Y_TRAY0, 0)
    for w_ in (w, w2):
        w_.scale = (1, G.Y_COV_FRONT - 0.02 - G.Y_TRAY0, 1)
ring = walls[0][0]
if PACK:
    for w_, _, _ in walls:
        bpy.data.objects.remove(w_)
    walls = []
# flaps: two plates (top / bottom half of the H opening) hinged at z = +-HINGE_Z
flaps = []
for sgn in (1, -1):
    hw, z0, z1 = G.TRAY_HX + 0.1, 0.0, G.HINGE_Z + 0.1
    vs = [(-hw, 0, 0.0), (hw, 0, 0.0), (hw, 0, sgn * z1), (-hw, 0, sgn * z1)]
    vs = [(x, yy, zz - sgn * z1) for x, yy, zz in vs]               # local origin on the hinge line
    ob = mesh_obj("flap%+d" % sgn, vs, [(0, 1, 2, 3)])
    collider(ob, outer=0.03, fr=2.0)
    ob.location = (0, G.Y_COV_FRONT - 0.1, sgn * G.HINGE_Z)
    flaps.append((sgn, ob))
    ob.location = (0, G.Y_COV_FRONT - 0.06, sgn * G.HINGE_Z)
    for f, ang in ((1, 0.0), (F_FLAP[0], 0.0), (F_FLAP[0] + 4, 35.0), (F_FLAP[1], 105.0), (NF, 112.0)):
        ob.rotation_euler = (math.radians(ang) * sgn, 0, 0)
        ob.keyframe_insert("rotation_euler", frame=f)
# steering wheel rim (torus) - only matters once the bag is out
bm = bmesh.new()
nu, nv = 96, 16
vv = []
for i in range(nu):
    a = 2 * math.pi * i / nu
    for j in range(nv):
        b = 2 * math.pi * j / nv
        r = G.R_RIM + G.R_RIM_TUBE * math.cos(b)
        vv.append(bm.verts.new((r * math.cos(a), G.Y_RIM + G.R_RIM_TUBE * math.sin(b), r * math.sin(a))))
for i in range(nu):
    for j in range(nv):
        bm.faces.new([vv[i * nv + j], vv[((i + 1) % nu) * nv + j], vv[((i + 1) % nu) * nv + (j + 1) % nv], vv[i * nv + (j + 1) % nv]])
me = bpy.data.meshes.new("rim"); bm.to_mesh(me); bm.free()
rim = collider(link(bpy.data.objects.new("rim", me)))
# the wheel face (spokes + rim plane in front of the hub): the deflating bag rests on it instead of passing behind the wheel
face = collider(disc("face", 4.4, G.Y_COV_FRONT + 0.02, hole=1.05), outer=0.04, fr=1.0)
# the padded crash-test block (pushes in along -Y)
BW, BH, BD = 2.4, 2.0, 1.6
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bmesh.ops.scale(bm, vec=(BW, BD, BH), verts=bm.verts)
me = bpy.data.meshes.new("block"); bm.to_mesh(me); bm.free()
block = collider(link(bpy.data.objects.new("block", me)), outer=0.03, fr=3.0)
Y_BLOCK0, Y_BLOCK1 = 6.2, 2.35
for f, yy in ((1, 30.0), (F_BLOCK[0] - 15, 30.0), (F_BLOCK[0] - 14, Y_BLOCK0 + 1.5), (F_BLOCK[0], Y_BLOCK0), (F_BLOCK[1], Y_BLOCK1), (NF, Y_BLOCK1 - 0.2)):
    block.location = (0, yy + BD / 2, 0.1)
    block.keyframe_insert("location", frame=f)
for ob in (block, *[o for _, o in flaps], *[w for w, _, _ in walls]):
    if ob.animation_data and ob.animation_data.action:
        try:
            for fc in ob.animation_data.action.fcurves:
                for k in fc.keyframe_points:
                    k.interpolation = "LINEAR"
        except Exception:
            pass

# ---------------------------------------------------------------- run
t0 = time.time()
nv_ = len(V)
pos = np.zeros((NF, nv_, 3), np.float32)
dg = bpy.context.evaluated_depsgraph_get()
for f in range(1, NF + 1):
    sc.frame_set(f)
    ev = bag.evaluated_get(dg)
    me = ev.to_mesh()
    a = np.empty(nv_ * 3, np.float32)
    me.vertices.foreach_get("co", a)
    ev.to_mesh_clear()
    pos[f - 1] = a.reshape(-1, 3)
    if f % 10 == 0:
        ext = pos[f - 1].max(0) - pos[f - 1].min(0)
        print(f"frame {f}/{NF}  {time.time() - t0:.0f}s  extent {ext.round(2)}", flush=True)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
if PACK:
    np.save(PACK_OUT, pos[-1])
    np.savez_compressed(OUT.replace(".npz", "_pack.npz"), pos=pos, faces=np.array(F, np.int32))
    print("wrote", PACK_OUT)
    sys.exit(0)
np.savez_compressed(OUT, pos=pos, faces=np.array(F, np.int32), rest=rest.astype(np.float32), front=front, rear=rear,
                    sched=json.dumps(sched()), flap_keys=json.dumps([(1, 0.0), (F_FLAP[0], 0.0), (F_FLAP[0] + 4, 35.0), (F_FLAP[1], 105.0), (NF, 112.0)]),
                    block=json.dumps({"keys": [(F_BLOCK[0] - 14, Y_BLOCK0 + 1.5), (F_BLOCK[0], Y_BLOCK0), (F_BLOCK[1], Y_BLOCK1), (NF, Y_BLOCK1 - 0.2)],
                                      "size": [BW, BH, BD]}))
print("wrote", OUT, f"{time.time() - t0:.0f}s")
