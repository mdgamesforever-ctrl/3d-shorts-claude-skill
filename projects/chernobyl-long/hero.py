"""Chernobyl long video - every 3D set in one hero (runs inside Blender via engine/blender/shots.py).

build(set=..., **args) builds one set and returns the hero dict.  The sets live in set_*.py; lib.py holds the shared
materials, meshes, particles and environments.  Units are metres at true scale.

Sets
  core     RBMK-1000 reactor No. 4 in its vault under the reactor hall: graphite stack, channels, fuel, control rods with
           graphite displacers, the lower plate, the water tank, the 17 m lid with its pipes, the hall; sliced open
           ("half" / "quarter"); power glow, boiling, rods moving, the explosion, the wreck, fire and smoke
  channel  macro of one fuel channel and one control-rod channel side by side in sliced graphite: pellets, fuel rods,
           water rising and boiling, neutrons, the rod entering, its graphite tip pushing the water out
  atoms    the reaction itself: uranium nuclei splitting, neutrons, graphite slowing them, water absorbing, xenon
  plant    the 8 main circulation pumps, the turbine with its stop valve, the diesel generators with a one-minute dial,
           the emergency core cooling valve
  panel    the control room: desk with the AZ-5 button, power meter, rod-position dials, clock
  site     the plant from outside: reactor building, vent stack, the night of the fire, helicopters, the concrete shell,
           the steel arch sliding into place
  city     Pripyat at dawn, empty
  map      Europe: Chernobyl, the Forsmark plant in Sweden and its radiation monitor
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import importlib
SETS = ("core", "channel", "atoms", "plant", "panel", "site", "city", "map")
for _m in ("lib",) + tuple("set_" + s for s in SETS):
    if _m in sys.modules:
        importlib.reload(sys.modules[_m])
import lib as L


def build(set="core", **kw):
    mod = importlib.import_module("set_" + set)
    return mod.build(**kw)
