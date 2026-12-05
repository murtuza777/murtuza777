"""Tiny pen-plotter text + helpers for README SVGs (single-stroke Hershey lettering)."""
import math
from HersheyFonts import HersheyFonts

_F = {}
def font(name="futural"):
    if name not in _F:
        f = HersheyFonts(); f.load_default_font(name); _F[name] = f
    return _F[name]

CAP = 21.0  # cap_line -12 .. base_line 9

# custom glyphs (unit = font units, baseline at y=9, cap at -12)
def _arrow():
    return [[(0, -2), (16, -2)], [(10, -7), (16, -2), (10, 3)]], 20
def _times():
    return [[(1, -7), (9, 3)], [(9, -7), (1, 3)]], 12
def _loop():  # ↺ simplified: open circle with arrowhead
    pts = []
    for i in range(0, 300, 15):
        a = math.radians(i - 60)
        pts.append((8 + 7 * math.cos(a), -3 + 7 * math.sin(a)))
    end = pts[-1]
    return [pts, [(end[0] - 4, end[1] - 1), end, (end[0] + 1, end[1] - 5)]], 18
CUSTOM = {"→": _arrow, "×": _times, "↺": _loop}

def strokes(text, size, x=0, y=0, fname="futural", tracking=0.0):
    """Return (list of polylines in px, width px). y is the baseline."""
    f = font(fname)
    s = size / CAP
    out, cx = [], 0.0
    buf = ""
    def flush(buf, cx):
        if not buf:
            return cx
        f.render_options.xofs = 0
        f.render_options.yofs = 0
        f.render_options.spacing = tracking
        segs = list(f.strokes_for_text(buf))
        # width: use glyph advance
        adv = 0.0
        for g in f.glyphs_for_text(buf):
            adv += g.char_width + tracking
        for poly in segs:
            out.append([(x + (cx + px) * s, y + (py - 9) * s) for px, py in poly])
        return cx + adv
    for ch in text:
        if ch in CUSTOM:
            cx = flush(buf, cx); buf = ""
            polys, w = CUSTOM[ch]()
            for poly in polys:
                out.append([(x + (cx + px) * s, y + (py - 9) * s) for px, py in poly])
            cx += w
        else:
            buf += ch
    cx = flush(buf, cx)
    return out, cx * s

def width(text, size, fname="futural", tracking=0.0):
    return strokes(text, size, 0, 0, fname, tracking)[1]

def d_of(poly):
    return "M" + " L".join(f"{px:.1f} {py:.1f}" for px, py in poly)

def plen(poly):
    return sum(math.dist(poly[i], poly[i + 1]) for i in range(len(poly) - 1))

def text_path(text, size, x, y, anchor="start", fname="futural", tracking=0.0, cls="", extra=""):
    """Static text as one <path>."""
    w = width(text, size, fname, tracking)
    if anchor == "middle": x -= w / 2
    elif anchor == "end": x -= w
    polys, _ = strokes(text, size, x, y, fname, tracking)
    d = " ".join(d_of(p) for p in polys if len(p) > 1)
    c = f' class="{cls}"' if cls else ""
    return f'<path{c} d="{d}"{extra}/>', w

class Plotter:
    """Collects strokes that are drawn in order, like a pen plotter, on a looping timeline."""
    def __init__(self, period, speed=900.0, penup=0.03, start=0.3):
        self.period, self.speed, self.penup, self.t = period, speed, penup, start
        self.mindur = 0.03
        self.items = []  # (d, cls, t0, t1)
        self.n = 0

    def add_poly(self, poly, cls):
        L = plen(poly)
        if L < 0.5:
            return
        dur = max(L / self.speed, self.mindur)
        self.items.append((d_of(poly), cls, self.t, self.t + dur))
        self.t += dur + self.penup

    def text(self, text, size, x, y, cls, anchor="start", fname="futural", tracking=0.0):
        w = width(text, size, fname, tracking)
        if anchor == "middle": x -= w / 2
        elif anchor == "end": x -= w
        polys, _ = strokes(text, size, x, y, fname, tracking)
        for p in polys:
            if len(p) > 1:
                self.add_poly(p, cls)
        return w

    def pause(self, s):
        self.t += s

    def render(self, hold, erase_len=0.9, prefix="p", tail=0.7):
        """hold: seconds to keep the finished drawing; then strokes erase in drawing order."""
        hold_until = self.t + hold
        T = self.period = round(hold_until + erase_len + 0.15 + tail, 2)
        css, els = [], []
        first = self.items[0][2] if self.items else 0
        for i, (d, cls, t0, t1) in enumerate(self.items):
            # erase: same order, compressed into erase_len seconds
            frac0 = (t0 - first) / max(self.t - first, 0.01)
            e0 = hold_until + frac0 * erase_len
            e1 = e0 + 0.12
            k = lambda t: f"{100 * t / T:.3f}%"
            name = f"{prefix}{i}"
            css.append(
                f"@keyframes {name}{{0%,{k(t0)}{{stroke-dashoffset:1}}{k(t1)},{k(e0)}{{stroke-dashoffset:0}}{k(e1)},100%{{stroke-dashoffset:-1}}}}"
            )
            els.append(f'<path class="{cls} pl" pathLength="1" style="animation-name:{name}" d="{d}"/>')
        return "\n".join(css), "\n".join(els)
