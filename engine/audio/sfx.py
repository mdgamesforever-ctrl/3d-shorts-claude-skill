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


# ------------------------------------------------------------------ long documentary (Titan): real-world sounds
def _lp(x, f):
    return sosfilt(butter(2, f, btype="low", fs=SR, output="sos"), x).astype(np.float32)


def _hp(x, f):
    return sosfilt(butter(2, f, btype="high", fs=SR, output="sos"), x).astype(np.float32)


def ocean(dur=4.0, seed=21, attack=1.2, release=1.2):
    """Deep-ocean room tone: almost nothing but very low water rumble (brown noise under 180 Hz) with a slow swell and
    a faint 300-900 Hz wash.  Meant to sit far under the voice, like a hydrophone's background."""
    rng = _rng(seed)
    n = int(dur * SR)
    w = rng.standard_normal(n).astype(np.float32)
    brown = _lp(np.cumsum(w).astype(np.float32) * 0.02, 180)
    brown = _hp(brown, 25)
    wash = 0.12 * _bp(w, 300, 900)
    out = (brown / (np.abs(brown).max() + 1e-9) + wash) * _wobble(n, rng, 0.25, 0.3)
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def sea(dur=4.0, seed=22, attack=1.0, release=1.0):
    """Open-sea surface: broadband wash (200-3500 Hz) breathing with the swell (~6-9 s), small lapping splashes against
    a hull, and a low body.  Matched by ear to field recordings of open water from a ship's deck."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    w = rng.standard_normal(n).astype(np.float32)
    swell = 0.55 + 0.45 * np.sin(2 * np.pi * t / 7.3 + rng.uniform(0, 6)) * np.sin(2 * np.pi * t / 3.1 + 1.0)
    wash = _bp(w, 200, 3500) * swell
    lap = np.zeros(n, np.float32)
    for _ in range(rng.poisson(1.1 * dur)):
        i = int(rng.uniform(0, n))
        m = int(rng.uniform(0.15, 0.45) * SR)
        seg = _bp(rng.standard_normal(m).astype(np.float32), 400, 2500) * np.sin(np.linspace(0, np.pi, m)) ** 2
        lap[i:i + m] += seg[: n - i] * rng.uniform(0.3, 0.7)
    low = 0.6 * _lp(w, 160) * swell
    out = _fade(wash + lap + low, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def engine(dur=4.0, seed=23, attack=1.0, release=1.0):
    """A ship's diesel heard across the deck: a low harmonic hum (firing ~ 23 Hz and its harmonics up to ~300 Hz, slightly
    unsteady) with a little mechanical noise."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = 23.0 * (1 + 0.004 * np.sin(2 * np.pi * t * 0.31))
    ph = 2 * np.pi * np.cumsum(f0) / SR
    out = sum(np.sin(k * ph + rng.uniform(0, 6)) / k ** 0.8 for k in range(1, 13)).astype(np.float32)
    out = _lp(out, 320) + 0.15 * _bp(rng.standard_normal(n).astype(np.float32), 300, 1200)
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def wind(dur=4.0, seed=24, attack=1.0, release=1.0):
    """Cold wind across an open parking lot: band-passed noise 150-2500 Hz with slow gusts, no whistle."""
    rng = _rng(seed)
    n = int(dur * SR)
    w = rng.standard_normal(n).astype(np.float32)
    out = (_bp(w, 150, 900) + 0.35 * _bp(w, 900, 2500)) * _wobble(n, rng, 0.4, 0.6) ** 2
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def hullbang(dur=1.2, seed=25):
    """The dive-80 bang as heard inside the hull: one sharp broadband crack (0.5 ms rise, 2-9 kHz, ~6 ms) - the sound of a
    laminate letting go - on a short low body thump (hull breathing mode ~ 70 Hz) and a brief inharmonic ring of the
    titanium rings and domes (modes 310-1650 Hz, 60-250 ms).  Short and dry: no boom, no reverb tail."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    crack = _bp(rng.standard_normal(n).astype(np.float32), 2000, 9000) * _env(n, 0.0005, 0.006)
    body = np.sin(2 * np.pi * np.cumsum(70 + 40 * np.exp(-t * 40)) / SR) * _env(n, 0.001, 0.09)
    ring = np.zeros(n, np.float32)
    for f, d, a in ((310, 0.25, 0.35), (545, 0.16, 0.3), (880, 0.10, 0.25), (1210, 0.07, 0.2), (1650, 0.06, 0.15)):
        ring += (a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t / d)).astype(np.float32)
    ring *= np.minimum(1.0, t / 0.0008).astype(np.float32)
    out = 1.0 * crack + 0.9 * body + 0.45 * ring
    out *= np.minimum(1.0, (n - np.arange(n)) / (0.05 * SR)).astype(np.float32)
    return (out / (np.abs(out).max() + 1e-9) * 0.95).astype(np.float32)


def collapse(dur=0.9, seed=26):
    """The implosion as shown (deep water, very close): one compact broadband impulse - a single sharp crack and a short
    heavy low thump (55 Hz, 120 ms), then nothing.  Deliberately short and unsensational."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    crack = _bp(rng.standard_normal(n).astype(np.float32), 700, 7000) * _env(n, 0.0006, 0.012)
    body = np.sin(2 * np.pi * np.cumsum(55 + 70 * np.exp(-t * 30)) / SR) * _env(n, 0.002, 0.12)
    out = _lp(crack, 6000) + 1.1 * body
    out *= np.minimum(1.0, (n - np.arange(n)) / (0.06 * SR)).astype(np.float32)
    return (out / (np.abs(out).max() + 1e-9) * 0.95).astype(np.float32)


def farbang(dur=1.6, seed=27):
    """The bang heard on the support ship, 3.3 km above: everything above ~350 Hz is gone; a dull, soft-edged low thud
    (onset 8 ms, 45-110 Hz, ~0.35 s) with a faint water-borne after-rumble.  Quiet and plain."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    thud = np.sin(2 * np.pi * np.cumsum(45 + 65 * np.exp(-t * 14)) / SR) * _env(n, 0.008, 0.18)
    rum = _lp(rng.standard_normal(n).astype(np.float32), 140) * _env(n, 0.02, 0.45) * 0.5
    out = _lp(thud + rum, 350)
    out *= np.minimum(1.0, (n - np.arange(n)) / (0.1 * SR)).astype(np.float32)
    return (out / (np.abs(out).max() + 1e-9) * 0.9).astype(np.float32)


def crackle(dur=1.5, seed=28, rate=9.0):
    """Acoustic emission: a few tiny dry fibre snaps (0.3 ms broadband clicks 3-12 kHz, random spacing), very quiet."""
    rng = _rng(seed)
    n = int(dur * SR)
    out = np.zeros(n, np.float32)
    m = int(0.004 * SR)
    for _ in range(rng.poisson(rate * dur)):
        i = int(rng.uniform(0, n - m))
        out[i:i + m] += _bp(rng.standard_normal(m).astype(np.float32), 3000, 12000) * _env(m, 0.0002, 0.0008) * rng.uniform(0.3, 1.0)
    return (out / (np.abs(out).max() + 1e-9) * 0.7).astype(np.float32)


# ------------------------------------------------------------------ machine-room sounds (Chernobyl long video)
def _tone(n, f, rng, harm=8, tilt=1.0, jitter=0.003):
    """A harmonic tone whose fundamental f (array or number, Hz) may glide; slight random unsteadiness."""
    t = np.arange(n) / SR
    f = np.broadcast_to(np.asarray(f, float), (n,)) * (1 + jitter * np.sin(2 * np.pi * t * 0.37 + rng.uniform(0, 6)))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return sum(np.sin(k * ph + rng.uniform(0, 6)) / k ** tilt for k in range(1, harm + 1)).astype(np.float32)


def hum(dur=4.0, seed=31, attack=1.0, release=1.0):
    """Reactor-hall room tone: transformer/mains hum (50 Hz and its even harmonics, weak), ventilation rumble under
    200 Hz and a faint air wash.  Steady; meant to sit far under the voice."""
    rng = _rng(seed)
    n = int(dur * SR)
    w = rng.standard_normal(n).astype(np.float32)
    mains = _tone(n, 50.0, rng, 6, 1.4, 0.0005)
    room = _lp(np.cumsum(w).astype(np.float32) * 0.02, 200)
    room = _hp(room, 25)
    out = 0.35 * mains / (np.abs(mains).max() + 1e-9) + room / (np.abs(room).max() + 1e-9) + 0.08 * _bp(w, 300, 1500)
    out = _fade(out * _wobble(n, rng, 0.3, 0.12), attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def _drone(dur, seed, f_from, f_to, attack, release, k=1.2):
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    # coast-down of a heavy rotor: w = w0 / (1 + k t) mapped onto f_from .. f_to over the event
    if f_to < f_from:
        u = t / max(dur, 1e-3)
        curve = 1.0 / (1.0 + k * 6.0 * u)
        curve = (curve - curve[-1]) / (curve[0] - curve[-1] + 1e-9)
        f = f_to + (f_from - f_to) * curve
    else:
        f = np.full(n, f_from)
    blade = _tone(n, f * 6.0, rng, 4, 1.1)                    # blade-pass tone of the impeller (6 vanes)
    shaft = _tone(n, f, rng, 6, 0.9)
    w = rng.standard_normal(n).astype(np.float32)
    water = _bp(w, 120, 1400) * (0.4 + 0.6 * f / max(f_from, 1e-3))
    out = 0.5 * _lp(blade, 900) / (np.abs(blade).max() + 1e-9) + 0.6 * _lp(shaft, 300) / (np.abs(shaft).max() + 1e-9) + 0.5 * water / (np.abs(water).max() + 1e-9)
    out = out * (0.35 + 0.65 * (f / max(f_from, 1e-3)) ** 1.5)
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def drone(dur=4.0, seed=32, attack=0.8, release=0.8):
    """The main circulation pumps running: shaft tone at 16.5 Hz (about 1,000 rpm) with its harmonics, the impeller's
    blade-pass tone and the broadband rush of water through the casing."""
    return _drone(dur, seed, 16.5, 16.5, attack, release)


def drone_down(dur=4.0, seed=33, attack=0.3, release=0.6):
    """The same pumps coasting down: pitch and level fall along a friction curve as the rotor loses speed."""
    return _drone(dur, seed, 16.5, 7.0, attack, release)


def spin_down(dur=4.0, seed=34, attack=0.3, release=0.8):
    """Turbine-generator coasting down from 3,000 rpm (50 Hz shaft): steam-blade whine and shaft tone falling slowly."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 50.0 / (1.0 + 0.18 * t)
    whine = _tone(n, f * 12.0, rng, 3, 1.2)
    shaft = _tone(n, f, rng, 5, 1.0)
    w = rng.standard_normal(n).astype(np.float32)
    air = _bp(w, 200, 2500) * (f / 50.0)
    out = 0.35 * whine / (np.abs(whine).max() + 1e-9) + 0.7 * _lp(shaft, 400) / (np.abs(shaft).max() + 1e-9) + 0.35 * air / (np.abs(air).max() + 1e-9)
    out = _fade(out * (0.4 + 0.6 * f / 50.0), attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def clunk(dur=0.9, seed=35):
    """A big steam stop valve slamming shut: a dull heavy metal knock (body 80-140 Hz), a short ring of the valve body
    (modes 380-1500 Hz, under 0.2 s) and nothing after."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    knock = _bp(rng.standard_normal(n).astype(np.float32), 300, 3500) * _env(n, 0.0008, 0.01)
    body = np.sin(2 * np.pi * np.cumsum(85 + 60 * np.exp(-t * 35)) / SR) * _env(n, 0.001, 0.08)
    ring = np.zeros(n, np.float32)
    for f, d, a in ((380, 0.18, 0.3), (720, 0.11, 0.25), (1130, 0.07, 0.18), (1500, 0.05, 0.12)):
        ring += (a * np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t / d)).astype(np.float32)
    out = 0.7 * knock + 1.0 * body + 0.4 * ring * np.minimum(1.0, t / 0.001).astype(np.float32)
    out *= np.minimum(1.0, (n - np.arange(n)) / (0.05 * SR)).astype(np.float32)
    return (out / (np.abs(out).max() + 1e-9) * 0.9).astype(np.float32)


def motor(dur=2.0, seed=36, attack=0.15, release=0.2):
    """Control-rod drive servos running: an electric motor's tone (~ 150 Hz with harmonics), a gearbox whine near 900 Hz
    and a light mechanical rattle; many drives at once blur into one steady whir."""
    rng = _rng(seed)
    n = int(dur * SR)
    tone = _tone(n, 150.0, rng, 6, 1.0, 0.002)
    gear = _tone(n, 905.0, rng, 2, 1.0, 0.004)
    w = rng.standard_normal(n).astype(np.float32)
    rattle = _bp(w, 1500, 5000) * _wobble(n, rng, 18.0, 0.6)
    out = 0.6 * _lp(tone, 1200) / (np.abs(tone).max() + 1e-9) + 0.22 * gear / (np.abs(gear).max() + 1e-9) + 0.12 * rattle / (np.abs(rattle).max() + 1e-9)
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.7).astype(np.float32)


def buzzer(dur=1.2, seed=37, attack=0.004, release=0.01):
    """An electromechanical alarm buzzer: a harsh 220 Hz buzz (rich odd harmonics, a vibrating armature), on and off
    twice a second.  Plain, not a siren."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    ph = 2 * np.pi * 220.0 * t
    x = np.tanh(3.0 * np.sin(ph)) + 0.15 * np.sin(3 * ph + 0.4)
    gate = ((t * 2.0) % 1.0 < 0.55).astype(np.float32)
    g = np.convolve(gate, np.ones(int(0.004 * SR)) / int(0.004 * SR), mode="same")
    out = _bp(x.astype(np.float32), 180, 3200) * g
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.7).astype(np.float32)


def rumble(dur=3.0, seed=38, attack=0.6, release=0.5):
    """Deep rumble of the core running away: brown noise under 90 Hz swelling, with a faint low groan of the structure."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    w = rng.standard_normal(n).astype(np.float32)
    brown = _hp(_lp(np.cumsum(w).astype(np.float32) * 0.02, 90), 22)
    groan = np.sin(2 * np.pi * np.cumsum(38 + 6 * np.sin(2 * np.pi * t * 0.4)) / SR) * 0.25
    sw = np.clip(t / max(dur, 1e-3), 0, 1) ** 1.5
    out = (brown / (np.abs(brown).max() + 1e-9) + groan) * (0.35 + 0.65 * sw)
    out = _fade(out.astype(np.float32), attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.85).astype(np.float32)


def blast(dur=2.4, seed=39):
    """A steam explosion heard from close by, in air: a hard broadband onset, a heavy low body (30-90 Hz, ~0.5 s) and a
    short debris rattle (falling concrete and metal, 1-4 kHz) that dies within two seconds.  No long boom tail."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    w = rng.standard_normal(n).astype(np.float32)
    crack = _lp(_bp(w, 400, 9000), 7000) * _env(n, 0.0015, 0.03)
    body = np.sin(2 * np.pi * np.cumsum(32 + 70 * np.exp(-t * 9)) / SR) * _env(n, 0.004, 0.35)
    low = _lp(w, 120) * _env(n, 0.01, 0.5)
    deb = np.zeros(n, np.float32)
    m = int(0.012 * SR)
    for _ in range(rng.poisson(26)):
        i = int(SR * (0.25 + rng.gamma(1.6, 0.25)))
        if i + m < n:
            deb[i:i + m] += _bp(rng.standard_normal(m).astype(np.float32), 900, 4000) * _env(m, 0.0005, 0.003) * rng.uniform(0.1, 0.5)
    out = 0.8 * crack + 1.0 * body + 0.6 * low / (np.abs(low).max() + 1e-9) + 0.5 * deb
    out *= np.minimum(1.0, (n - np.arange(n)) / (0.2 * SR)).astype(np.float32)
    return (out / (np.abs(out).max() + 1e-9) * 0.95).astype(np.float32)


def fire(dur=4.0, seed=40, attack=1.0, release=1.0):
    """Burning graphite heard from a distance: a soft low roar of hot air rising (brown noise 40-400 Hz, breathing) and
    sparse small pops.  No flames are shown or heard roaring."""
    rng = _rng(seed)
    n = int(dur * SR)
    w = rng.standard_normal(n).astype(np.float32)
    roar = _bp(np.cumsum(w).astype(np.float32) * 0.02, 40, 400) * _wobble(n, rng, 1.2, 0.4)
    pops = np.zeros(n, np.float32)
    m = int(0.006 * SR)
    for _ in range(rng.poisson(5.0 * dur)):
        i = int(rng.uniform(0, n - m))
        pops[i:i + m] += _bp(rng.standard_normal(m).astype(np.float32), 800, 5000) * _env(m, 0.0003, 0.0015) * rng.uniform(0.2, 0.7)
    out = roar / (np.abs(roar).max() + 1e-9) + 0.5 * pops
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def rotor(dur=4.0, seed=41, attack=1.0, release=1.0):
    """A heavy helicopter heard from a few hundred metres: low blade-slap pulses at ~16 Hz (5 blades x 3.2 turns a
    second) through low-passed noise, and a faint turbine whine.  Distant and soft."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    w = rng.standard_normal(n).astype(np.float32)
    pulse = (0.5 + 0.5 * np.cos(2 * np.pi * 16.0 * t)) ** 6
    slap = _lp(w, 500) * pulse
    whine = np.sin(2 * np.pi * np.cumsum(np.full(n, 1650.0) * (1 + 0.002 * np.sin(2 * np.pi * 0.3 * t))) / SR) * 0.04
    out = slap / (np.abs(slap).max() + 1e-9) + whine + 0.2 * _lp(w, 200)
    out = _fade(out * _wobble(n, rng, 0.3, 0.2), attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


# ------------------------------------------------------------------ submarine sounds (Kursk long video)
def ping(dur=3.0, seed=42):
    """An active sonar ping heard through the hull: a 0.35 s steady tone near 3.1 kHz with soft edges, then its echoes
    off the water (a few delayed, low-passed, quieter copies) dying away.  No sweep, no synth shimmer."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    m = int(0.35 * SR)
    tone = np.zeros(n, np.float32)
    tt = np.arange(m) / SR
    burst = np.sin(2 * np.pi * 3100 * tt) + 0.15 * np.sin(2 * np.pi * 6200 * tt + 0.4)
    burst *= np.minimum(1.0, tt / 0.012) * np.minimum(1.0, (0.35 - tt) / 0.06)
    tone[:m] = burst
    out = tone.copy()
    for k, (dly, g) in enumerate(((0.21, 0.35), (0.47, 0.22), (0.83, 0.13), (1.3, 0.07))):
        i = int(dly * SR)
        out[i:] += _lp(tone[: n - i], 2600 - 400 * k) * g * rng.uniform(0.85, 1.0)
    out = _lp(out, 4500) * np.exp(-t / 1.4)
    out *= np.minimum(1.0, (n - np.arange(n)) / (0.2 * SR)).astype(np.float32)
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def creak(dur=1.6, seed=43):
    """Steel hull creaking under load: stick-slip - a train of small impulses whose rate wanders 25 -> 70 Hz, through
    the hull's low resonances (90-600 Hz); a slow swell and fade.  Quiet and low."""
    rng = _rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    rate = 25 + 45 * (0.5 - 0.5 * np.cos(2 * np.pi * t / dur)) + 6 * np.sin(2 * np.pi * 3.1 * t)
    ph = np.cumsum(rate) / SR
    imp = np.zeros(n, np.float32)
    idx = np.nonzero(np.diff(np.floor(ph)) > 0)[0]
    imp[idx] = rng.uniform(0.5, 1.0, len(idx))
    body = _bp(imp, 90, 600) + 0.4 * _bp(imp, 600, 1400)
    for f, d in ((140, 0.08), (233, 0.05), (410, 0.03)):
        k = np.exp(-np.arange(int(0.3 * SR)) / SR / d) * np.sin(2 * np.pi * f * np.arange(int(0.3 * SR)) / SR)
        body = body + 0.02 * np.convolve(imp, k)[:n]
    out = body * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    return (out / (np.abs(out).max() + 1e-9) * 0.8).astype(np.float32)


def drip(dur=4.0, seed=44, rate=1.3, attack=0.0, release=0.0):
    """Water dripping into a shallow pool: each drop a tiny bubble resonance (a sine rising ~700 -> 1500 Hz over
    15-30 ms, decaying fast) on a soft tick of the impact; drops at irregular intervals."""
    rng = _rng(seed)
    n = int(dur * SR)
    out = np.zeros(n, np.float32)
    m = int(0.09 * SR)
    tt = np.arange(m) / SR
    tcur = rng.uniform(0.1, 0.6)
    while tcur < dur - 0.1:
        f0 = rng.uniform(600, 900)
        f = f0 * (1 + rng.uniform(0.8, 1.3) * np.minimum(1.0, tt / rng.uniform(0.015, 0.03)))
        d = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / rng.uniform(0.012, 0.025))
        d *= np.minimum(1.0, tt / 0.0015)
        i = int(tcur * SR)
        j = min(n, i + m)
        out[i:j] += (d[: j - i] * rng.uniform(0.5, 1.0)).astype(np.float32)
        tcur += rng.exponential(1.0 / rate) + 0.25
    return (out / (np.abs(out).max() + 1e-9) * 0.7).astype(np.float32)


def fizz(dur=2.0, seed=45, attack=0.25, release=0.3):
    """Fizzing (peroxide foaming): many tiny bubbles bursting - a dense random train of very short high clicks
    (4-14 kHz, 0.2 ms) over a faint airy hiss.  Soft fade in and out."""
    rng = _rng(seed)
    n = int(dur * SR)
    out = np.zeros(n, np.float32)
    m = int(0.003 * SR)
    for _ in range(rng.poisson(180 * dur)):
        i = int(rng.uniform(0, n - m))
        out[i:i + m] += _bp(rng.standard_normal(m).astype(np.float32), 4000, 14000) * _env(m, 0.0001, 0.0005) * rng.uniform(0.1, 1.0)
    out += 0.08 * _bp(rng.standard_normal(n).astype(np.float32), 3000, 10000)
    out = _fade(out, attack, release)
    return (out / (np.abs(out).max() + 1e-9) * 0.6).astype(np.float32)


KINDS = {"whoosh": whoosh, "hit": hit, "tick": tick, "rise": rise, "pop": pop,
         "flow": flow, "hiss": hiss, "gurgle": gurgle, "click": click,
         "ocean": ocean, "sea": sea, "engine": engine, "wind": wind, "hullbang": hullbang, "collapse": collapse,
         "farbang": farbang, "crackle": crackle, "hum": hum, "drone": drone, "drone_down": drone_down, "spin_down": spin_down,
         "clunk": clunk, "motor": motor, "buzzer": buzzer, "rumble": rumble, "blast": blast, "fire": fire, "rotor": rotor,
         "ping": ping, "creak": creak, "drip": drip, "fizz": fizz}
SUSTAINED = ("flow", "hiss", "gurgle", "ocean", "sea", "engine", "wind", "crackle", "hum", "drone", "drone_down", "spin_down",
             "motor", "buzzer", "rumble", "fire", "rotor", "drip", "fizz")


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
