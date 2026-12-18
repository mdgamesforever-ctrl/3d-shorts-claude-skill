"""Challenger long video - every 3D set in one hero (runs inside Blender via engine/blender/shots.py).

build(set=..., **args) builds one set and returns the hero dict.  The sets live in set_*.py; stack.py builds the
shuttle stack they share; lib.py holds the shared materials, meshes, particles and environments (started from the
Chernobyl and Apollo 13 libraries).  Units are metres at true scale.

Sets
  pad      Launch Complex 39B: the stack on the launcher, the tower (icicles), night / dawn / morning, ignition,
           the smoke puffs at the right booster's aft field joint, liftoff
  flight   the climb: exhaust and smoke trail, wind shear, the flame at the joint bent back by the airflow, the tank
           breach, the strut failure, the booster's rotation, the tank failure cloud, the boosters flying off
  joint    macro cutaway of a field joint: tang, clevis, pin, two O-rings, putty, insulation, propellant; joint
           rotation, warm and cold rubber, blow-by, erosion, soot, the aluminium-oxide plug, the flame; the redesign
  booster  one booster: segments, a segment on its rail car, stacking, the ring of 177 pins, the O-ring around it
  props    objects that stand for people: the O-ring and a pencil, warm and cold rubber side by side, the thermometer,
           the speakerphone and charts, the memo, the clamp and the glass of ice water, the classroom television,
           the commission's report
  sea      the Atlantic: a spent booster floating, recovered pieces of the failed joint
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import importlib
SETS = ("pad", "flight", "joint", "booster", "props", "sea")
for _m in ("lib", "stack") + tuple("set_" + s for s in SETS):
    if _m in sys.modules:
        importlib.reload(sys.modules[_m])
import lib as L


def build(set="pad", **kw):
    mod = importlib.import_module("set_" + set)
    return mod.build(**kw)
