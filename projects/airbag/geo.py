"""Shared dimensions of the airbag hero (no bpy).  Units: 1 = 10 cm.  The steering wheel faces +Y (the driver side),
Z is up, the wheel axis is Y; the bag deploys toward +Y."""
R_BAG = 3.4            # flat radius of the two sewn nylon panels (68 cm driver bag)
R_MOUTH = 0.40         # rear-panel radius clamped around the inflator (retainer ring)
Y_MOUTH = -0.16        # plane of the clamped mouth (top of the inflator flange)
# inflator ("pancake" driver inflator, ~70 mm dia, 37 mm tall)
R_INF = 0.35
Y_INF0, Y_INF1 = -0.58, -0.20
# module tray (stamped steel housing) and cover
TRAY_HX, TRAY_HZ = 0.80, 0.70
Y_TRAY0, Y_TRAY1 = -0.66, 0.12
COV_HX, COV_HZ = 0.90, 0.80          # cover outline (18 x 16 cm)
Y_COV_FRONT, Y_COV_EDGE = 0.36, 0.20  # dome front at the centre / at the outline
COV_T = 0.035                         # 3.5 mm moulded cover wall
TEAR_X = 0.62                         # H tear seam: verticals at x = +-TEAR_X, horizontal at z = 0
HINGE_Z = 0.60                        # flap hinges (top and bottom)
# steering wheel
R_RIM, R_RIM_TUBE = 1.85, 0.155
Y_RIM = 0.0
# vents (rear panel): two round holes, 45 deg either side of the top, on the flat rear panel radius
VENT_R = 0.25
VENT_RFLAT = 2.55
VENT_ANG = (45.0, 135.0)              # degrees, measured from +X in the XZ plane (90 = straight up)
