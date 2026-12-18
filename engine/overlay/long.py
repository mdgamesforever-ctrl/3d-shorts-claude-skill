"""Landscape long-video overlay pieces (drawn per frame by overlay.draw.Overlay when W > H).

  chapter_card(ov, layer, t)        "CHAPTER 3 / THE JOINT" card at every [CHn TITLE] marker of script.txt (snaps in and out);
                                    the CH0 (hook) card shows the video title at shots.json "title_card_long": {"line": 3, ...}
  cards(ov, layer, shot, t)         shot "cards": [{"text": "JULY 15, 2022", "sub": "DIVE 80", "t": 0.2, "until": 3.0,
                                    "pos": "tr" | "tl" | "bl" | "br" | [x, y]}] - date stamps, depth readouts;
                                    "count": [a, b, t0, t1] eased integer counter, "clock": [a, b, t0, t1] linear clock
  panels(ov, layer, shot, t)        shot "panel": {"type": ..., "rect": [x0, y0, x1, y1] (fractions), ...} - data graphs:
      strain_single   one gauge: strain vs depth; "history" grey dives, a live dot traces the current dive down and back up
      strain_grid     the 8 gauges as small multiples; "shift": [gauge indexes] change after "shift_at" (shot fraction),
                      "after": N later dives drawn one by one on the shifted curve (it stays)
      event_trace     acoustic + strain strips against time with a playhead; a spike at "at" (fraction); "offset" after it
      no_data         empty axes for a list of dives, stamped NO STRAIN DATA
      pressure        depth and pressure counters + a bar ("from"/"to" metres)
Panels are drawn at 2x and scaled down (smooth lines).  They never enter the caption band.  Everything snaps in (no
fades), and every curve is labelled ILLUSTRATIVE where it is a schematic of a described result rather than real data.
"""
import math
from PIL import Image, ImageDraw
from overlay.draw import font, FONT_BOLD, FONT_SEMI, CORAL, INK, WHITE, MINT, wrap, glyphs

PANEL_BG = (5, 17, 22)
GRID = (60, 92, 100)
GREY = (150, 168, 172)
AMBER = (255, 176, 59)


def _fmt(n):
    return f"{int(round(n)):,}"


# ------------------------------------------------------------------ chapter title cards
def chapter_card(ov, layer, t, hold=2.8):
    """Draws the chapter card if one is up at t; returns its bottom pixel row (or None) so top-left cards stack under it."""
    cfg = ov.cfg
    for c in ov.chapters:
        if c["line"] == 0:                                   # the hook: show the video's title card later instead
            tc = cfg.get("title_card_long")
            if not tc:
                continue
            ln = ov.lines[int(tc.get("line", 0))]
            t0, t1 = ln["start"], ln["start"] + float(tc.get("hold", 3.2))
            if t0 <= t < t1:
                return _card(ov, layer, tc.get("kicker", ""), tc.get("title", cfg.get("title", "")), tc.get("sub", ""), big=True)
            continue
        t0 = float(c["start"]) + 0.1
        if t0 <= t < t0 + hold:
            n = c["tag"].replace("CH", "")
            return _card(ov, layer, f"CHAPTER {n}", c["title"].upper(), "")
    return None


def _card(ov, layer, kicker, title, sub, big=False):
    s = ov.s
    kicker, title, sub = glyphs(kicker), glyphs(title), glyphs(sub)
    d = ImageDraw.Draw(layer)
    x, y = int(ov.W * 0.055), int(ov.H * 0.085)
    fk = font(FONT_BOLD, int(30 * s))
    ft = font(FONT_BOLD, int((84 if big else 78) * s))
    fs = font(FONT_SEMI, int(40 * s))
    tl = wrap(d, title, ft, ov.W * 0.62)
    lh = int(ft.size * 1.02)
    w = max([d.textlength(l, font=ft) for l in tl] + [d.textlength(kicker, font=fk), d.textlength(sub, font=fs) if sub else 0])
    hgt = int(fk.size * 1.6) + lh * len(tl) + (int(fs.size * 1.5) if sub else 0) + int(30 * s)
    pad = int(26 * s)
    d.rounded_rectangle((x - pad, y - pad, x + w + pad, y + hgt + pad * 0.4), radius=int(10 * s), fill=PANEL_BG + (200,))
    d.rectangle((x - pad, y - pad, x - pad + int(8 * s), y + hgt + pad * 0.4), fill=CORAL + (255,))
    if kicker:
        d.text((x, y), kicker, font=fk, fill=CORAL + (255,))
    yy = y + int(fk.size * 1.6)
    for l in tl:
        d.text((x, yy), l, font=ft, fill=WHITE + (255,))
        yy += lh
    if sub:
        d.text((x, yy + int(6 * s)), sub, font=fs, fill=(205, 225, 228, 255))
    return y + hgt + pad * 0.4


# ------------------------------------------------------------------ cards (date stamps, readouts)
def cards(ov, layer, shot, t, below=None):
    """below: bottom row of a chapter card on screen - top-left cards are placed under it instead of behind it."""
    for cd in shot.get("cards", []):
        if t < float(cd.get("t", 0.0)) or ("until" in cd and t >= float(cd["until"])):
            continue
        s = ov.s
        d = ImageDraw.Draw(layer)
        ft = font(FONT_BOLD, int(float(cd.get("px", 54)) * s))
        fs = font(FONT_SEMI, int(float(cd.get("sub_px", 34)) * s))
        text, sub = glyphs(cd["text"]), glyphs(cd.get("sub", ""))
        if "count" in cd:                                     # {"count": [from, to, t0, t1], "fmt": "{:,} m"}
            a, b, c0, c1 = cd["count"]
            k = min(1.0, max(0.0, (t - c0) / max(1e-3, c1 - c0)))
            k = k * k * (3 - 2 * k)
            text = cd.get("fmt", "{}").format(int(round(a + (b - a) * k)))
        if "clock" in cd:                                     # running clock, real time: {"clock": [v0, v1, t0, t1], "fmt": "T+{:.1f} s"}
            a, b, c0, c1 = cd["clock"]
            k = min(1.0, max(0.0, (t - c0) / max(1e-3, c1 - c0)))
            text = cd.get("fmt", "{:.1f}").format(a + (b - a) * k)
        w = max(d.textlength(text, font=ft), d.textlength(sub, font=fs) if sub else 0)
        h = ft.size * 1.15 + (fs.size * 1.35 if sub else 0)
        pad = int(22 * s)
        pos = cd.get("pos", "tr")
        if isinstance(pos, list):
            x, y = ov.W * pos[0], ov.H * pos[1]
        else:
            x = ov.W * 0.05 if "l" in pos else ov.W * 0.95 - w
            y = ov.H * 0.08 if "t" in pos else ov.caption_band()[0] - h - pad * 2
            if below is not None and pos == "tl":
                y = max(y, below + pad * 1.6)
        d.rounded_rectangle((x - pad, y - pad * 0.8, x + w + pad, y + h + pad * 0.6), radius=int(8 * s), fill=PANEL_BG + (205,))
        col = {"coral": CORAL, "mint": MINT, "amber": AMBER}.get(cd.get("color", "white"), WHITE)
        d.text((x, y), text, font=ft, fill=col + (255,))
        if sub:
            d.text((x, y + ft.size * 1.15), sub, font=fs, fill=(200, 222, 226, 255))


# ------------------------------------------------------------------ data panels
def panels(ov, layer, shot, t):
    p = shot.get("panel")
    if not p or t < float(p.get("t", 0.0)) or ("until" in p and t >= float(p["until"])):
        return
    sec = float(shot.get("_seconds", 4.0))
    prog = min(1.0, max(0.0, (t - float(p.get("t", 0.0))) / max(0.1, sec - float(p.get("t", 0.0)))))
    x0, y0, x1, y1 = p.get("rect", [0.52, 0.08, 0.95, 0.66])
    X0, Y0, X1, Y1 = int(ov.W * x0), int(ov.H * y0), int(ov.W * x1), int(min(ov.H * y1, ov.caption_band()[0] - 12 * ov.s))
    SS = 2
    im = Image.new("RGBA", ((X1 - X0) * SS, (Y1 - Y0) * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = ov.s * SS
    w, h = im.size
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=int(14 * k), fill=PANEL_BG + (int(255 * p.get("alpha", 0.86)),),
                        outline=GRID + (255,), width=max(1, int(2 * k)))
    title = p.get("title", "")
    ftit = font(FONT_BOLD, int(32 * k))
    if title:
        d.text((int(24 * k), int(16 * k)), title, font=ftit, fill=WHITE + (255,))
    if p.get("note"):
        fn = font(FONT_SEMI, int(19 * k))
        d.text((w - int(24 * k) - d.textlength(p["note"], font=fn), int(24 * k)), p["note"], font=fn, fill=GREY + (255,))
    body = (int(24 * k), int((70 if title else 24) * k), w - int(24 * k), h - int(22 * k))
    {"strain_single": _strain_single, "strain_grid": _strain_grid, "event_trace": _event_trace,
     "no_data": _no_data, "pressure": _pressure}[p["type"]](d, body, k, p, prog, t)
    im = im.resize((X1 - X0, Y1 - Y0), Image.LANCZOS)
    layer.alpha_composite(im, (X0, Y0))


def _curve(depth, shifted=0.0, dive_jitter=0.0, leg="down"):
    """Schematic strain (0..1 = full compressive strain at 3,800 m) for a depth (0..1).  Healthy: linear, the same down and
    up.  shifted > 0: a changed response - a different slope and a small offset that does not go away."""
    base = depth * (1.0 + dive_jitter)
    if shifted:
        base = depth * (1.0 + 0.22 * shifted) + 0.07 * shifted * math.sin(depth * math.pi) + 0.035 * shifted
        if leg == "up":
            base += 0.05 * shifted * math.sin(depth * math.pi)
    return base


def _axes(d, box, k, xl="DEPTH", yl="SQUEEZE", small=False):
    x0, y0, x1, y1 = box
    fa = font(FONT_SEMI, int((16 if small else 22) * k))
    off = int((24 if small else 34) * k)
    gx0, gy0, gx1, gy1 = x0 + off, y0 + int(6 * k), x1 - int(6 * k), y1 - off
    for i in range(5):
        yy = gy0 + (gy1 - gy0) * i / 4
        d.line((gx0, yy, gx1, yy), fill=GRID + (110,), width=max(1, int(1 * k)))
    d.line((gx0, gy1, gx1, gy1), fill=GREY + (255,), width=max(1, int(2 * k)))
    d.line((gx0, gy0, gx0, gy1), fill=GREY + (255,), width=max(1, int(2 * k)))
    ah = max(3, int((5 if small else 8) * k))                # arrowheads drawn, not typed (Barlow has no arrow glyph)
    d.polygon([(gx1 + ah, gy1), (gx1 - ah, gy1 - ah * 0.7), (gx1 - ah, gy1 + ah * 0.7)], fill=GREY + (255,))
    d.polygon([(gx0, gy0 - ah), (gx0 - ah * 0.7, gy0 + ah), (gx0 + ah * 0.7, gy0 + ah)], fill=GREY + (255,))
    if xl:
        d.text((gx1 - d.textlength(xl, font=fa) - ah * 2, gy1 + int(4 * k)), xl, font=fa, fill=GREY + (255,))
    if yl:
        tmp = Image.new("RGBA", (int(d.textlength(yl, font=fa)) + 4, fa.size + 8), (0, 0, 0, 0))
        ImageDraw.Draw(tmp).text((0, 0), yl, font=fa, fill=GREY + (255,))
        tmp = tmp.rotate(90, expand=True)
        d._image.alpha_composite(tmp, (int(x0), int(gy0 + ah * 2)))
    return gx0, gy0, gx1, gy1


def _plot(d, g, pts, col, width):
    gx0, gy0, gx1, gy1 = g
    xy = [(gx0 + (gx1 - gx0) * a, gy1 - (gy1 - gy0) * min(1.08, b) / 1.08) for a, b in pts]
    if len(xy) > 1:
        d.line(xy, fill=col, width=width, joint="curve")
    return xy


def _dive_pts(shifted=0.0, jit=0.0, upto=1.0, n=60):
    """A full dive as (depth, strain) points: down 0 -> 1 then up 1 -> 0; upto (0..1) cuts it for a live trace."""
    pts = []
    for i in range(n + 1):
        u = i / n
        if u > upto:
            break
        if u <= 0.5:
            dep, leg = u * 2, "down"
        else:
            dep, leg = (1 - u) * 2, "up"
        pts.append((dep, _curve(dep, shifted, jit, leg)))
    return pts


def _strain_single(d, box, k, p, prog, t):
    g = _axes(d, box, k)
    hist = int(p.get("history", 6))
    for i in range(hist):
        _plot(d, g, _dive_pts(0.0, 0.012 * math.sin(i * 2.3)), GREY + (120,), max(1, int(2 * k)))
    trace = p.get("trace", True)
    upto = prog if trace else 1.0
    col = CORAL if p.get("shifted") else MINT
    xy = _plot(d, g, _dive_pts(float(p.get("shifted", 0.0)), 0.0, upto), col + (255,), max(2, int(5 * k)))
    if xy and trace and prog < 1.0:
        x, y = xy[-1]
        r = int(9 * k)
        d.ellipse((x - r, y - r, x + r, y + r), fill=col + (255,))
    fl = font(FONT_SEMI, int(22 * k))
    if p.get("legend", True):
        d.text((g[0] + int(16 * k), g[1] + int(6 * k)), p.get("legend_text", "every dive: the same line"), font=fl, fill=GREY + (255,))


def _strain_grid(d, box, k, p, prog, t):
    x0, y0, x1, y1 = box
    shift = set(p.get("shift", []))
    sa = float(p.get("shift_at", 0.35))
    after = int(p.get("after", 0))
    cols, rows = 4, 2
    gw, gh = (x1 - x0) / cols, (y1 - y0) / rows
    fl = font(FONT_BOLD, int(20 * k))
    for i in range(8):
        cx0, cy0 = x0 + (i % cols) * gw, y0 + (i // cols) * gh
        cb = (cx0 + int(6 * k), cy0 + int(26 * k), cx0 + gw - int(10 * k), cy0 + gh - int(8 * k))
        hot = i in shift and prog >= sa
        d.text((cx0 + int(8 * k), cy0), f"GAUGE {i + 1}", font=fl, fill=(CORAL if hot else GREY) + (255,))
        g = _axes(d, cb, k, "", "", small=True)
        for j in range(4):
            _plot(d, g, _dive_pts(0.0, 0.01 * math.sin(j * 1.7 + i)), GREY + (150,), max(1, int(2 * k)))
        if hot:
            ap = min(1.0, (prog - sa) / max(0.05, 1 - sa))
            _plot(d, g, _dive_pts(1.0), CORAL + (255,), max(2, int(4 * k)))
            for j in range(after):                         # later dives keep the changed curve
                if ap >= (j + 1) / (after + 1):
                    _plot(d, g, _dive_pts(1.0, 0.015 * (j + 1)), CORAL + (150,), max(1, int(2 * k)))
        elif prog >= sa:
            _plot(d, g, _dive_pts(0.0, 0.004), MINT + (230,), max(2, int(3 * k)))


def _event_trace(d, box, k, p, prog, t):
    x0, y0, x1, y1 = box
    at = float(p.get("at", 0.35))
    fl = font(FONT_BOLD, int(22 * k))
    half = (y1 - y0) / 2
    for row, name in enumerate(("ACOUSTIC SENSORS", "STRAIN GAUGES")):
        ry0 = y0 + row * half
        d.text((x0, ry0), name, font=fl, fill=GREY + (255,))
        gx0, gy0, gx1, gy1 = x0, ry0 + int(32 * k), x1, ry0 + half - int(12 * k)
        d.line((gx0, gy1, gx1, gy1), fill=GRID + (255,), width=max(1, int(2 * k)))
        n = 220
        pts = []
        for i in range(n + 1):
            u = i / n
            if u > prog:
                break
            if row == 0:
                v = 0.05 * abs(math.sin(i * 12.9898) * 43758.5453 % 1.0)
                if abs(u - at) < 0.006:
                    v = 0.95
                elif 0 < u - at < 0.05:
                    v += 0.35 * math.exp(-(u - at) * 70) * abs(math.sin(i * 7.1))
            else:
                v = 0.55 - 0.35 * u                                   # ascent: the squeeze eases off
                if u >= at:
                    v += float(p.get("offset", 0.0)) + 0.18 * math.exp(-(u - at) * 40) * math.cos((u - at) * 160)
            pts.append((gx0 + (gx1 - gx0) * u, gy1 - (gy1 - gy0) * max(0.0, min(1.0, v))))
        if len(pts) > 1:
            d.line(pts, fill=(AMBER if row == 0 else MINT) + (255,), width=max(2, int(3 * k)))
        if prog >= at:
            xx = gx0 + (gx1 - gx0) * at
            d.line((xx, gy0, xx, gy1), fill=CORAL + (255,), width=max(1, int(2 * k)))
        if prog < 1.0 and pts:
            d.line((pts[-1][0], gy0, pts[-1][0], gy1), fill=WHITE + (150,), width=max(1, int(2 * k)))
    if prog >= at and p.get("mark"):
        fm = font(FONT_BOLD, int(26 * k))
        xx = x0 + (x1 - x0) * at
        d.text((xx + int(10 * k), y0 + int(30 * k)), p["mark"], font=fm, fill=CORAL + (255,))


def _no_data(d, box, k, p, prog, t):
    x0, y0, x1, y1 = box
    dives = p.get("dives", [])
    n = max(1, len(dives))
    cw = (x1 - x0) / min(n, 3)
    rows = -(-n // 3)
    ch = (y1 - y0 - int(60 * k)) / rows
    fl = font(FONT_BOLD, int(22 * k))
    shown = int(prog * n * 1.6) + 1
    for i, dv in enumerate(dives[:shown]):
        cx0, cy0 = x0 + (i % 3) * cw, y0 + (i // 3) * ch
        d.text((cx0 + int(8 * k), cy0), dv, font=fl, fill=GREY + (255,))
        _axes(d, (cx0 + int(6 * k), cy0 + int(28 * k), cx0 + cw - int(12 * k), cy0 + ch - int(10 * k)), k, "", "", small=True)
    if prog > 0.45:
        fs = font(FONT_BOLD, int(46 * k))
        txt = p.get("stamp", "NO STRAIN DATA")
        tw = d.textlength(txt, font=fs)
        cx, cy = (x0 + x1) / 2, y1 - int(34 * k)
        d.rounded_rectangle((cx - tw / 2 - int(18 * k), cy - int(30 * k), cx + tw / 2 + int(18 * k), cy + int(30 * k)),
                            radius=int(8 * k), outline=CORAL + (255,), width=max(2, int(4 * k)), fill=PANEL_BG + (235,))
        d.text((cx - tw / 2, cy - fs.size * 0.62), txt, font=fs, fill=CORAL + (255,))


def _pressure(d, box, k, p, prog, t):
    x0, y0, x1, y1 = box
    a, b = float(p.get("from", 0)), float(p.get("to", 3800))
    e = prog * prog * (3 - 2 * prog)
    depth = a + (b - a) * e
    atm = 1 + depth * 1025 * 9.81 / 101325.0
    kg = atm * 1.0332
    fb = font(FONT_BOLD, int(64 * k))
    fl = font(FONT_SEMI, int(24 * k))
    bx = x0 + int(10 * k)
    d.rectangle((bx, y0, bx + int(26 * k), y1), outline=GREY + (255,), width=max(1, int(2 * k)))
    d.rectangle((bx, y0, bx + int(26 * k), y0 + (y1 - y0) * depth / max(b, 1)), fill=(40, 120, 150, 255))
    tx = bx + int(60 * k)
    rows = [("DEPTH", f"{_fmt(depth)} m"), ("PRESSURE", f"{_fmt(atm)} atm"), ("ON EVERY cm²", f"{_fmt(kg)} kg")]
    for i, (lab, val) in enumerate(rows[: int(p.get("rows", 3))]):
        yy = y0 + i * (y1 - y0) / 3
        d.text((tx, yy), lab, font=fl, fill=GREY + (255,))
        d.text((tx, yy + int(26 * k)), val, font=fb, fill=(WHITE if i == 0 else MINT if i == 1 else AMBER) + (255,))
