"""Kursk long video - every 3D set in one hero (runs inside Blender via engine/blender/shots.py).

build(set=..., **args) builds one set and returns the hero dict.  The sets live in set_*.py; lib.py holds the shared
materials, meshes, particles and environments; sub.py builds the Kursk itself.  Units are metres at true scale.

Sets
  sea      the Kursk (Oscar II) in the Barents Sea: outside, the double hull and the nine compartments cut open,
           the ballast tanks between the hulls, the surface and the warship, sinking to the seabed at 108 m, both
           blasts, the wreck, the rescue submersible at the aft hatch, the salvage barge lifting the hull
  torpedo  the torpedo room: racks, the No. 4 tube with its inner and outer doors, the 65-76A practice torpedo cut
           open (HTP tank with its weld seam, kerosene tank, engine, propellers), the leak, the first blast, fire
  chem     the chemistry: a first aid bottle pouring into a dish and fizzing; hydrogen peroxide molecules splitting
           on copper into steam and oxygen; pressure building in a closed tank
  control  the control room, empty: panels, the depth gauge, the ballast blow levers; smoke and dark after the blast
  ninth    the ninth compartment: machinery, the escape hatch above, oily water on the floor, the oxygen cartridge,
           the note, fading light, the flash fire
  data     a seismograph drum in Norway; the map from the Barents Sea to Alaska
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import importlib
SETS = ("sea", "torpedo", "chem", "control", "ninth", "data")
for _m in ("lib", "sub", "vessels") + tuple("set_" + s for s in SETS):
    if _m in sys.modules:
        importlib.reload(sys.modules[_m])
import lib as L


def build(set="sea", **kw):
    mod = importlib.import_module("set_" + set)
    return mod.build(**kw)
