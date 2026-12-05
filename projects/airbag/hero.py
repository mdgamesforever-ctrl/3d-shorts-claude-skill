"""Hero for the airbag Short: dispatches to one of three sets (each built at the origin, at its own scale).

  set="wheel"  steering wheel + driver airbag module (1 unit = 10 cm)            set_wheel.py
  set="car"    the empty car hitting a concrete wall, and its cut-away cabin     set_car.py
               with the crash sensor unit, the harness and the signal (1 unit = 1 m)
  set="acu"    the airbag control unit: circuit board, MEMS crash sensor, chip   set_acu.py

Everything is a pure function of the Short's time (story.Story reads out/airbag/timing.json), so all shots show one
continuous event.  hero_args: set, view, cut, tau_offset, pellets ("gn" / "azide"), hide (list of parts), loop.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
for m in ("lib", "geo", "story", "set_wheel", "set_car", "set_acu"):     # fresh modules per Blender run
    sys.modules.pop(m, None)
import story


def build(set="wheel", **kw):
    st = story.Story()
    if set == "car":
        import set_car as M
    elif set == "acu":
        import set_acu as M
    else:
        import set_wheel as M
    return M.build(st, **kw)
