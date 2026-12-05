"""The airbag story as functions of tau (seconds into the Short; the flash-forward passes tau beyond the end).  No bpy.

Real timeline (ms after ignition, see brief.md): the bridge wire heats and the igniter fires (~0-1 ms), the booster and
propellant burn and the gas runs through the filter (~1-5 ms), the folded bag fills and loads the cover (~5-9 ms), the
tear seam splits (~9-11 ms), the bag bursts out and is full at ~30 ms.  Narration lines 4-11 play that in slow motion
(the on-screen timer shows the real milliseconds); lines 12-16 run the venting at a gentler slow motion.
"""
import json, os, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def sm(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ramp(t, t0, t1):
    return sm((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t1)


def lin(t, kf):
    if t <= kf[0][0]:
        return kf[0][1]
    for (t0, v0), (t1, v1) in zip(kf, kf[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0) if t1 > t0 else v1
    return kf[-1][1]


def keys(t, kf):
    if t <= kf[0][0]:
        return kf[0][1]
    for (t0, v0), (t1, v1) in zip(kf, kf[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * sm((t - t0) / (t1 - t0)) if t1 > t0 else v1
    return kf[-1][1]


class Story:
    def __init__(self):
        tj = None
        for p in (os.path.join(ROOT, "out", "airbag", "timing.json"), os.path.join(ROOT, "out", "airbag", "voice", "lines.json")):
            if os.path.exists(p):
                tj = json.load(open(p))
                break
        if tj is None:
            raise SystemExit("airbag hero: run the voice stage first (out/airbag/voice/lines.json)")
        L = tj["lines"]
        self.Ls = [l["start"] for l in L]
        self.Le = [l["end"] for l in L]
        self.T = float(tj.get("total", tj.get("duration")))
        Ls, Le, T = self.Ls, self.Le, self.T
        fr = lambda k, f: Ls[k] + f * (Le[k] - Ls[k])
        self.fr = fr
        # ---- the car crash (line 1): impact on the word "Crash"
        self.t_impact = Ls[1] + 0.06
        # ---- milliseconds since ignition, as a function of tau (monotonic slow motion)
        self.ms_k = [
            (0.0, -40.0),
            (fr(3, 0.97), -1.2),            # "...a computer sends a signal": current reaches the igniter
            (Ls[4], -1.0),
            (fr(4, 0.48), -0.05),           # bridge wire heating ("igniter heats up")
            (fr(4, 0.62), 0.0),             # igniter fires ("lights a charge")
            (Le[4], 0.6),
            (Le[5], 2.0),                   # propellant burning, gas generated
            (Le[6], 2.8),
            (Le[7], 4.5),                   # gas through the filter
            (Le[8], 8.0),                   # bag fills, cover loaded
            (fr(9, 0.62), 9.6),             # "...splits open exactly there": seam fails
            (Le[9] + 0.2, 12.0),
            (fr(10, 0.92), 30.0),           # "...about thirty milliseconds": full
            (Le[11] + 0.2, 31.5),
            (Ls[12] + 1.2, 35.0),
            (Le[12], 45.0),                 # block arrives
            (Le[13], 75.0),                 # pressed in, venting
            (Le[14], 110.0),                # soft
            (T, 400.0),
        ]
        # flash-forward window (tau in [T, T+1]): the seam splits and the bag bursts out (8 -> 24 ms)
        self.ff_ms = (8.6, 24.0)
        # ---- sim frames (bake_bag.py schedule) as a function of ms
        d = np.load(os.path.join(ROOT, "out", "airbag", "cache", "bag.npz"), allow_pickle=False) if os.path.exists(
            os.path.join(ROOT, "out", "airbag", "cache", "bag.npz")) else None
        sch = json.loads(str(d["sched"])) if d is not None else {"F_DEPLOY": 10, "F_FLAP": [13, 27], "F_BLOCK": [80, 130],
                                                                   "F_VENT": [85, 140], "NF": 160}
        self.sched = sch
        # The bake's first frames are the burst itself: the pack (frame 1) springs through the opening flaps (frames
        # 1-3), swells (3-13) and is full at frame ~28; the block arrives at F_BLOCK[0] and the gas vents until F_VENT[1].
        self.sim_k = [(-1e9, 1.0), (9.6, 1.0), (11.0, 3.0), (13.0, 13.0), (30.0, 28.0), (31.5, 34.0),
                      (35.0, sch["F_BLOCK"][0] - 4.0), (45.0, sch["F_BLOCK"][0] + 6.0), (75.0, sch["F_BLOCK"][1] - 6.0),
                      (110.0, sch["F_VENT"][1] - 4.0), (400.0, sch["NF"] - 1.0)]
        # cover flap angle (degrees) per sim frame: the flaps swing open as the bag punches through
        self.flap_k = [(1.0, 0.0), (1.6, 20.0), (3.0, 62.0), (6.0, 100.0), (14.0, 110.0)]

    # -------------------------------------------------------------- clocks
    def ms(self, tau):
        if tau >= self.T:                                   # flash-forward
            u = min(1.0, (tau - self.T) / 1.0)
            return self.ff_ms[0] + (self.ff_ms[1] - self.ff_ms[0]) * u ** 1.15
        return lin(tau, self.ms_k)

    def sim_frame(self, m):
        return lin(m, self.sim_k)

    # -------------------------------------------------------------- crash sensing (lines 1-3)
    def decel(self, tau):
        """0..1 deflection of the sensor's proof mass (1 = the crash level), with a small damped ring."""
        Ls, fr = self.Ls, self.fr
        a = ramp(tau, Ls[2] + 0.25, Ls[2] + 0.9)
        ring = math.exp(-max(0.0, tau - Ls[2] - 0.9) * 2.5) * math.sin(max(0.0, tau - Ls[2] - 0.9) * 14.0) * 0.12
        return a * (1 + ring)

    def pcb_u(self, tau):
        """Signal on the control unit's board: 0..1 sensor -> processor, 1..2 processor -> output connector (-1 = none)."""
        fr = self.fr
        if tau < fr(3, 0.3):
            return -1.0
        if tau < fr(3, 0.52):
            return (tau - fr(3, 0.3)) / (fr(3, 0.52) - fr(3, 0.3))
        if tau < fr(3, 0.6):
            return 1.0
        return min(2.2, 1.0 + (tau - fr(3, 0.6)) / (fr(3, 0.72) - fr(3, 0.6)))

    def signal_u(self, tau):
        """Firing signal along the car's airbag harness, 0..1 (control unit -> steering wheel)."""
        fr = self.fr
        if tau < fr(3, 0.72):
            return -1.0
        return (tau - fr(3, 0.72)) / (fr(3, 0.97) - fr(3, 0.72))

    # -------------------------------------------------------------- inflator chemistry (as functions of ms)
    def wire_glow(self, m):
        return ramp(m, -0.6, -0.05) * (1 - ramp(m, 0.6, 1.6))

    def squib_fire(self, m):
        return ramp(m, -0.02, 0.15) * (1 - ramp(m, 2.5, 4.0))

    def burn(self, m):
        """0..1 how much propellant has burnt (pellets shrink)."""
        return ramp(m, 0.15, 26.0) ** 0.8

    def burning(self, m):
        """0..1 how strongly the pellet surfaces glow."""
        return ramp(m, 0.15, 0.9) * (1 - ramp(m, 20.0, 30.0))

    def gas(self, m):
        """0..1 gas flowing through the chamber / filter / ports."""
        return ramp(m, 0.4, 1.6) * (1 - ramp(m, 26.0, 33.0))

    def swell(self, m):
        """0..1 the folded bag swelling before the seam fails (cover bulges)."""
        return ramp(m, 4.2, 9.6)
