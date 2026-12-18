"""Dark ambient documentary score, one mood per chapter (long videos).  Procedural (numpy / scipy), no samples.

  make_doc_bed(duration, sections, fade_out)   sections = [(start_s, mood), ...] sorted; moods crossfade over 2.5 s.

Every mood is built from the same quiet pieces so the score stays one piece of music: a low drone (two detuned sines +
a soft octave), a slow minor / suspended pad that swells, an optional light pulse (a soft felt-like low thump, never a
click), sparse bell-like plucks (a sine with two inharmonic partials and a slow decay), and filtered-noise "water air".
All envelopes are raised-cosine, so nothing starts or stops with a step (no clicks).
"""
import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000

# mood: root Hz, pad chord (semitones), pulse bpm (0 = none), pluck rate (/s), pluck scale, brightness (low-pass Hz), air
MOODS = {
    "hook":     dict(root=73.42, chord=(0, 1, 7, 12), bpm=0,  pluck=0.0, scale=(0, 3, 7), lp=1400, air=0.5, pad=0.8),
    "pressure": dict(root=65.41, chord=(0, 7, 15),    bpm=56, pluck=0.25, scale=(0, 3, 7, 10), lp=1600, air=0.6, pad=0.7),
    "design":   dict(root=73.42, chord=(0, 7, 14, 15), bpm=0, pluck=0.6, scale=(0, 2, 3, 7, 10), lp=2600, air=0.3, pad=0.7),
    "joint":    dict(root=69.30, chord=(0, 7, 12, 15), bpm=72, pluck=0.35, scale=(0, 3, 5, 7), lp=2000, air=0.3, pad=0.6),
    "warning":  dict(root=77.78, chord=(0, 5, 10, 15), bpm=0, pluck=0.8, scale=(0, 5, 7, 10, 12), lp=3200, air=0.35, pad=0.6),
    "dive80":   dict(root=61.74, chord=(0, 1, 7),     bpm=64, pluck=0.2, scale=(0, 1, 7), lp=1500, air=0.5, pad=0.75),
    "winter":   dict(root=82.41, chord=(0, 7, 14, 19), bpm=0, pluck=0.3, scale=(0, 2, 7, 14), lp=3600, air=0.8, pad=0.55),
    "dive88":   dict(root=55.00, chord=(0, 1, 7, 13), bpm=52, pluck=0.0, scale=(0,), lp=1100, air=0.6, pad=0.8),
    "after":    dict(root=55.00, chord=(0, 7, 12),    bpm=0,  pluck=0.1, scale=(0, 7), lp=900, air=0.7, pad=0.6),
    "respect":  dict(root=55.00, chord=(0, 7),       bpm=0,  pluck=0.0, scale=(0,), lp=700, air=0.8, pad=0.5, gain=0.45),
    "learned":  dict(root=65.41, chord=(0, 7, 15, 19), bpm=0, pluck=0.35, scale=(0, 3, 7, 10, 14), lp=2400, air=0.4, pad=0.7),
}


def _rc_env(n, a, r):
    e = np.ones(n, np.float32)
    a, r = min(n // 2, int(a * SR)), min(n // 2, int(r * SR))
    if a:
        e[:a] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, a))
    if r:
        e[-r:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, r))
    return e


def _mood_track(m, dur, seed):
    rng = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    root = m["root"]
    # drone: root + slightly detuned copy + soft octave, slow breathing
    br = 0.75 + 0.25 * np.sin(2 * np.pi * t / 11.0 + rng.uniform(0, 6))
    drone = (np.sin(2 * np.pi * root * t) + 0.7 * np.sin(2 * np.pi * root * 1.003 * t + 1.1)
             + 0.25 * np.sin(2 * np.pi * root * 2 * t + 0.4)) * br * 0.55
    # pad: chord tones an octave up, each with its own slow swell
    pad = np.zeros(n, np.float32)
    for k, st in enumerate(m["chord"]):
        f = root * 2 * 2 ** (st / 12)
        sw = 0.5 + 0.5 * np.sin(2 * np.pi * t / (7.0 + 2.3 * k) + rng.uniform(0, 6))
        pad += (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 2.001 * t)) * sw * (0.5 if k else 0.7)
    pad *= m["pad"] / max(1, len(m["chord"])) * 1.6
    out = drone + pad
    # light pulse: soft low thump (sine drop 90 -> 48 Hz, 160 ms), no transient click
    if m["bpm"]:
        beat = 60.0 / m["bpm"]
        nn = int(0.22 * SR)
        tt = np.arange(nn) / SR
        th = np.sin(2 * np.pi * np.cumsum(48 + 42 * np.exp(-tt * 25)) / SR) * np.exp(-tt * 11) * np.minimum(1, tt / 0.006)
        for b in np.arange(0.0, dur, beat):
            i = int(b * SR)
            j = min(n, i + nn)
            out[i:j] += 0.55 * th[: j - i]
    # sparse plucks (bell-ish): sine + inharmonic partials, slow decay
    if m["pluck"]:
        nn = int(2.4 * SR)
        tt = np.arange(nn) / SR
        for _ in range(rng.poisson(m["pluck"] * dur)):
            f = root * 8 * 2 ** (m["scale"][rng.integers(0, len(m["scale"]))] / 12)
            w = (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * f * 2.76 * tt) + 0.1 * np.sin(2 * np.pi * f * 5.4 * tt))
            w *= np.exp(-tt * 2.2) * np.minimum(1, tt / 0.012) * rng.uniform(0.12, 0.22)
            i = int(rng.uniform(0, dur) * SR)
            j = min(n, i + nn)
            out[i:j] += w[: j - i]
    # water air: band-limited noise with a slow swell
    nz = rng.standard_normal(n).astype(np.float32)
    nz = sosfilt(butter(2, [120, 900], btype="band", fs=SR, output="sos"), nz)
    sw = 0.6 + 0.4 * np.sin(2 * np.pi * t / 9.0 + rng.uniform(0, 6))
    out += nz * sw * m["air"] * 0.35
    out = sosfilt(butter(2, m["lp"], btype="low", fs=SR, output="sos"), out)
    return out.astype(np.float32)


def make_doc_bed(duration, sections, fade_out=1.6, xfade=2.5):
    n = int(duration * SR)
    out = np.zeros(n, np.float32)
    secs = sorted(sections) or [(0.0, "design")]
    for k, (t0, mood) in enumerate(secs):
        t1 = secs[k + 1][0] if k + 1 < len(secs) else duration
        a = max(0.0, t0 - xfade / 2)
        b = min(duration, t1 + xfade / 2)
        if b <= a:
            continue
        if mood == "silent":                                    # no music at all here (the neighbours fade out / in)
            continue
        tr = _mood_track(MOODS.get(mood, MOODS["design"]), b - a, seed=100 + k)
        tr /= np.sqrt(np.mean(tr ** 2)) + 1e-9                  # every mood at the same loudness
        tr *= MOODS.get(mood, {}).get("gain", 1.0)              # except the deliberately quiet ones
        tr *= _rc_env(len(tr), xfade if k else 1.0, xfade if k + 1 < len(secs) else 0.0)
        i = int(a * SR)
        out[i:i + len(tr)] += tr[: n - i]
    fo = int(fade_out * SR)
    if fo:
        out[-fo:] *= np.cos(np.linspace(0, np.pi / 2, fo)) ** 2
    return out / (np.abs(out).max() + 1e-9) * 0.9
