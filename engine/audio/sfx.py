"""Procedural sound effects (numpy / scipy only, no sample files).  All return mono float32 arrays at SR."""
import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000


def _rng(seed):
    return np.random.default_rng(seed)


def _env(n, attack, release):
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / max(attack, 1e-4)) * np.exp(-np.maximum(0, t - attack) / max(release, 1e-4))
    return e.astype(np.float32)


def _bp(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], btype="band", fs=SR, output="sos"), x).astype(np.float32)


def whoosh(dur=0.8, seed=1):
    """Filtered noise swell: band sweeps 250 -> 4000 Hz, peaks in the middle.  Used at shot cuts."""
    n = int(dur * SR)
    noise = _rng(seed).standard_normal(n).astype(np.float32)
    out = np.zeros(n, np.float32)
    parts = 12
    edges = np.linspace(0, n, parts + 1).astype(int)
    for i in range(parts):
        f = 250 * (4000 / 250) ** (i / (parts - 1))
        seg = _bp(noise, f * 0.7, min(f * 1.4, SR / 2 - 100))
        w = np.zeros(n, np.float32)
        w[edges[i]:edges[i + 1]] = 1.0
        out += seg * np.convolve(w, np.hanning(int(0.12 * SR)) / np.hanning(int(0.12 * SR)).sum(), mode="same")
    t = np.linspace(0, 1, n)
    out *= np.sin(np.pi * t) ** 1.6
    return out / (np.abs(out).max() + 1e-9) * 0.8


def hit(dur=0.7, seed=2):
    """Low thump: sine dropping 150 -> 45 Hz plus a short noise click.  Used on reveals (cut opens, parts fly apart)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 45 + 105 * np.exp(-t * 18)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * _env(n, 0.003, 0.22)
    click = _bp(_rng(seed).standard_normal(n).astype(np.float32), 1500, 6000) * _env(n, 0.001, 0.02) * 0.35
    out = body + click
    return (out / (np.abs(out).max() + 1e-9) * 0.9).astype(np.float32)


def tick(dur=0.18, freq=1320.0):
    """Short bell-ish blip for a label appearing."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * freq * 2.01 * t)) * _env(n, 0.002, 0.05)
    return (out / np.abs(out).max() * 0.6).astype(np.float32)


def rise(dur=0.9, seed=3):
    """Tension riser: noise + sine sweeping up, ends abruptly (follow with hit())."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 200 * (1800 / 200) ** (t / dur)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR)
    nz = _bp(_rng(seed).standard_normal(n).astype(np.float32), 800, 7000)
    out = (0.55 * s + 0.45 * nz) * (t / dur) ** 2
    return (out / (np.abs(out).max() + 1e-9) * 0.7).astype(np.float32)


def pop(dur=0.32, seed=4):
    """One clean popcorn 'pop': a bright, very short burst (band-limited noise, 1.2-7 kHz, ~6 ms) on a hollow body tone
    that drops 620 -> 300 Hz in 60 ms.  Smooth 1.5 ms onset and an exponential tail to true zero: no click, no crackle."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 300 + 320 * np.exp(-t * 45)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.0015, 0.045)
    burst = _bp(_rng(seed).standard_normal(n).astype(np.float32), 1200, 7000) * _env(n, 0.0008, 0.006) * 0.9
    low = np.sin(2 * np.pi * 110 * t) * _env(n, 0.002, 0.03) * 0.35
    out = body + burst + low
    out *= np.minimum(1.0, (n - np.arange(n)) / (0.04 * SR))          # last 40 ms fade to silence
    return (out / (np.abs(out).max() + 1e-9) * 0.9).astype(np.float32)


def _fade(x, attack, release):
    """Raised-cosine attack and release (seconds) so a sustained sound never starts or stops with a step."""
    n = len(x)
    a, r = min(n // 2, int(attack * SR)), min(n // 2, int(release * SR))
    if a > 0:
        x[:a] *= (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, a))).astype(np.float32)
    if r > 0:
        x[-r:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, r))).astype(np.float32)
    return x


def _wobble(n, rng, rate=3.0, depth=0.25):
    """Slow random amplitude movement (a real stream is never perfectly steady)."""
    k = max(4, int(n / SR * rate) + 4)
    pts = rng.standard_normal(k)
    env = np.interp(np.linspace(0, k - 1, n), np.arange(k), pts)
    env = np.convolve(env, np.hanning(2049) / np.hanning(2049).sum(), mode="same") if n > 4096 else env
    return (1.0 + depth * env / (np.abs(env).max() + 1e-9)).astype(np.float32)


def flow(dur=2.0, seed=11, attack=0.12, release=0.06):
    """Fuel rushing through a metal nozzle: broadband liquid noise, weighted to 150-2500 Hz with two soft pipe resonances,
    slow random swell.  Measured against a reference of running water: no tonal whine, no hiss above 6 kHz."""
    rng = _rng(seed)
    n = int(dur * SR)
    w = rng.standard_normal(n).astype(np.float32)
    body = _bp(w, 150, 2500)
    res = 0.35 * _bp(w, 520, 640) + 0.25 * _bp(w, 1100, 1300)
    low = 0.5 * sosfilt(butter(2, 220, btype="low", fs=SR, output="sos"), w).astype(np.float32)
    out = (body + res + low) * _wobble(n, rng, 4.0, 0.22)
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def hiss(dur=2.0, seed=12, attack=0.15, release=0.04):
    """Air drawn through a tiny hole: soft band-limited noise 2.5-8 kHz with a faint narrow whistle near 5.4 kHz."""
    rng = _rng(seed)
    n = int(dur * SR)
    w = rng.standard_normal(n).astype(np.float32)
    out = _bp(w, 2500, 8000) + 0.6 * _bp(w, 5250, 5550)
    out = out * _wobble(n, rng, 5.0, 0.18)
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.7).astype(np.float32)


def gurgle(dur=2.0, seed=13, rate=22.0, attack=0.2, release=0.2):
    """Fuel splashing into a tank: individual bubbles (Minnaert resonances 350-1500 Hz, each a short sine that rises in
    pitch as it decays, the way a real bubble rings) at random times, over a soft low splash rumble."""
    rng = _rng(seed)
    n = int(dur * SR)
    out = np.zeros(n + SR // 4, np.float32)
    k = rng.poisson(rate * dur)
    for _ in range(k):
        i = int(rng.uniform(0, n))
        f0 = rng.uniform(350, 1500)
        tau = rng.uniform(0.012, 0.045)
        m = int(tau * 5 * SR)
        tt = np.arange(m) / SR
        f = f0 * (1 + 0.9 * tt / (tau * 5))
        b = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / tau) * np.minimum(1, tt / 0.0015)
        out[i:i + m] += (b * rng.uniform(0.3, 1.0)).astype(np.float32)[: len(out) - i]
    out = out[:n]
    w = rng.standard_normal(n).astype(np.float32)
    out += 0.35 * sosfilt(butter(2, [80, 600], btype="band", fs=SR, output="sos"), w).astype(np.float32) * _wobble(n, rng, 3.0, 0.4)
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def click(dur=0.16, seed=14):
    """One sharp metallic latch click: a 1 ms bright contact transient plus the short inharmonic ring of small steel
    parts (modes 1.9-8.2 kHz, 15-55 ms) and a 20 ms low knock of the aluminium body.  Decays to true zero."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    tr = _bp(rng.standard_normal(n).astype(np.float32), 2000, 12000) * _env(n, 0.0002, 0.0012)
    ring = np.zeros(n, np.float32)
    for f, d, a in ((1930, 0.040, 0.5), (3270, 0.055, 0.7), (4590, 0.030, 0.45), (6260, 0.022, 0.35), (8180, 0.015, 0.25)):
        ring += (a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28)) * np.exp(-t / d)).astype(np.float32)
    ring *= np.minimum(1.0, t / 0.0004).astype(np.float32)
    knock = (np.sin(2 * np.pi * 210 * t) * _env(n, 0.0008, 0.02) * 0.6).astype(np.float32)
    out = 1.2 * tr + 0.55 * ring + knock
    out *= np.minimum(1.0, (n - np.arange(n)) / (0.03 * SR)).astype(np.float32)
    return (out / (np.abs(out).max() + 1e-9) * 0.95).astype(np.float32)


def _lp(x, f, order=2):
    return sosfilt(butter(order, f, btype="low", fs=SR, output="sos"), x).astype(np.float32)


def crunch(dur=1.6, seed=21):
    """A car hitting a concrete barrier, heard from outside (muffled): a deep body thump (45-110 Hz, the car's mass
    stopping), then ~0.4 s of sheet metal buckling - dozens of short low-mid transients, each with a dull inharmonic
    panel ring (180-1400 Hz, 8-40 ms) - a few plastic cracks, and a small scatter of glass from the headlights, all
    through a 2.6 kHz low-pass so it sounds like it came through air and a wall, not a microphone in the engine bay."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n + SR, np.float32)
    f = 55 + 55 * np.exp(-t * 18)
    out[:n] += (np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 0.003, 0.16) * 1.0).astype(np.float32)
    out[:n] += _lp(rng.standard_normal(n).astype(np.float32), 300) * _env(n, 0.002, 0.09) * 2.5
    for _ in range(46):
        i = int(SR * (0.004 + rng.gamma(1.6, 0.075)))
        if i >= n:
            continue
        m = int(0.06 * SR)
        tt = np.arange(m) / SR
        g = rng.uniform(0.25, 1.0) * np.exp(-i / SR / 0.35)
        ev = _bp(rng.standard_normal(m).astype(np.float32), 250, 3000) * np.exp(-tt / 0.004)
        for _k in range(3):
            fr_ = rng.uniform(180, 1400)
            ev += 0.4 * np.sin(2 * np.pi * fr_ * tt + rng.uniform(0, 6.3)) * np.exp(-tt / rng.uniform(0.008, 0.04))
        ev *= np.minimum(1.0, tt / 0.0005)
        out[i:i + m] += (ev * g).astype(np.float32)
    for _ in range(14):                                   # glass: short high rings, falling and bouncing
        i = int(SR * rng.uniform(0.03, 0.7))
        m = int(0.05 * SR)
        tt = np.arange(m) / SR
        fr_ = rng.uniform(3500, 7000)
        ev = np.sin(2 * np.pi * fr_ * tt) * np.exp(-tt / rng.uniform(0.006, 0.02)) * np.minimum(1.0, tt / 0.0003)
        out[i:i + m] += (ev * rng.uniform(0.05, 0.16)).astype(np.float32)
    out = _lp(out[:n], 2600)
    out = _fade(out, 0.002, 0.25)
    return (out / (np.abs(out).max() + 1e-9) * 0.95).astype(np.float32)


def crack(dur=0.5, seed=22):
    """The igniter firing: a sharp, dry crack - a 0.3 ms broadband step (the bridge wire charge going off), a 2-9 kHz
    burst of 4 ms, a hollow 160 Hz knock of the steel can and a short metallic ring (2.3 / 3.9 kHz) dying in 60 ms."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    tr = _bp(rng.standard_normal(n).astype(np.float32), 900, 14000) * _env(n, 0.0001, 0.0009) * 1.4
    br = _bp(rng.standard_normal(n).astype(np.float32), 2000, 9000) * _env(n, 0.0003, 0.004)
    knock = np.sin(2 * np.pi * (160 + 60 * np.exp(-t * 80)) * t) * _env(n, 0.0006, 0.03) * 0.7
    ring = (0.25 * np.sin(2 * np.pi * 2300 * t) + 0.18 * np.sin(2 * np.pi * 3900 * t + 1.0)) * np.exp(-t / 0.06)
    out = (tr + br + knock + ring * np.minimum(1.0, t / 0.0005)).astype(np.float32)
    out *= np.minimum(1.0, (n - np.arange(n)) / (0.05 * SR)).astype(np.float32)
    return (out / (np.abs(out).max() + 1e-9) * 0.95).astype(np.float32)


def whump(dur=1.4, seed=23, attack=0.02, release=0.3):
    """The bag inflating, slowed down with the picture: a deep pressure boom whose pitch first rises (40 -> 75 Hz, the
    cushion filling) and then sags, the slap and flutter of nylon panels snapping taut (noise 150-1800 Hz, amplitude-
    modulated at 18-30 Hz and settling) and a soft gas roar under it.  Sustained: its length follows the shot."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    f = 40 + 35 * np.sin(np.pi * np.minimum(1.0, u / 0.7)) * (1 - 0.3 * u)
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * (np.minimum(1.0, u / 0.08) * np.exp(-np.maximum(0, u - 0.25) * 3.2))
    w = rng.standard_normal(n).astype(np.float32)
    am = 0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(30 - 12 * u) / SR)
    flap = _bp(w, 150, 1800) * am * np.exp(-u * 2.4) * np.minimum(1.0, u / 0.05)
    roar = _lp(w, 500) * np.exp(-u * 1.6) * 0.6
    out = (1.1 * boom + 0.55 * flap + roar).astype(np.float32)
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.9).astype(np.float32)


def vent(dur=2.0, seed=24, attack=0.08, release=0.25):
    """Gas pushed out of the bag's vent holes as the block presses in: turbulent jet noise (broadband 350-6500 Hz,
    tilted down like a real jet) with a low rumble, swelling as the pressure rises and fading as the bag empties."""
    rng = _rng(seed)
    n = int(dur * SR)
    u = np.arange(n) / max(1, n)
    w = rng.standard_normal(n).astype(np.float32)
    out = _bp(w, 350, 6500) + 0.8 * _bp(w, 350, 1500) + 0.5 * _lp(w, 250)
    env = np.minimum(1.0, u / 0.15) * (1 - 0.75 * u)
    out = (out * env * _wobble(n, rng, 6.0, 0.15)).astype(np.float32)
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.75).astype(np.float32)


KINDS = {"whoosh": whoosh, "hit": hit, "tick": tick, "rise": rise, "pop": pop,
         "flow": flow, "hiss": hiss, "gurgle": gurgle, "click": click,
         "crunch": crunch, "crack": crack, "whump": whump, "vent": vent}
SUSTAINED = ("flow", "hiss", "gurgle", "whump", "vent")


def place(events, total_seconds):
    """events: [(time_s, kind, gain_db[, dur_s])] -> one mono track of total_seconds.  Sustained kinds (flow, hiss,
    gurgle) take a duration; each event gets its own random seed so repeats never sound identical."""
    out = np.zeros(int(total_seconds * SR) + SR, np.float32)
    for k_, e in enumerate(events):
        t, kind, gdb = e[0], e[1], e[2]
        if kind in SUSTAINED:
            w = KINDS[kind](dur=float(e[3]) if len(e) > 3 else 2.0, seed=100 + k_)
        else:
            w = KINDS[kind]()
        w = w * (10 ** (gdb / 20))
        i = int(t * SR)
        j = min(len(out), i + len(w))
        if i < len(out):
            out[i:j] += w[: j - i]
    return out[: int(total_seconds * SR)]
