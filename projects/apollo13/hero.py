"""Apollo 13 long video - every 3D set in one hero (runs inside Blender via engine/blender/shots.py).

build(set=..., **args) builds one set and returns the hero dict.  The sets live in set_*.py; lib.py holds the shared
materials, meshes, particles and environments.  Units are metres at true scale.

Sets
  tank     oxygen tank no. 2 in cutaway on a lab stand (heater, fans, thermostats, probe, fill tube, Teflon wires, LOX);
           options for the 1968 drop (fill tube shift), the 1970 detanking (heater temperature, boiling, gauge), the
           in-flight fire and rupture, the car-tyre scale, the Apollo 14 redesign and the three-tank line-up
  shelf    the oxygen shelf on its lifting fixture in the factory: the front is raised 2 in, the fixture breaks, it drops
  switch   macro of a thermostatic switch: bimetal disc snapping, contacts arcing at 65 V and welding shut
  space    the Apollo stack (CM + SM + LM Aquarius) between Earth and Moon: bay 4 panel blowing off, oxygen venting
           into a freezing cloud, SM and LM separations, re-entry
  cabin    instrument panels and windows: fan switches flipping, caution lights, lights going dark, frost
  co2      the square command-module LiOH canister, the round lunar-module slot, the adapter assembling itself
  map      the free-return trajectory around the Moon (not to scale)
  sea      the Pacific: three parachutes, splashdown
Physics kept: metal stays rigid; the Teflon browns and cracks; in vacuum gas expands into a freezing cloud and debris flies
straight and keeps spinning (no fireball, no gravity); the 2 in drop takes 0.1 s (free fall); sparks fall on ballistic arcs.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import importlib
import lib as L
for _m in ("lib", "set_tank", "set_space", "set_shelf", "set_switch", "set_cabin", "set_co2", "set_map", "set_sea"):
    if _m in sys.modules:
        importlib.reload(sys.modules[_m])
import lib as L
import kit as K
import studio as S


def build(set="tank", **kw):
    mod = importlib.import_module("set_" + set)
    h = mod.build(**kw)
    return h
