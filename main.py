#!/usr/bin/env python3
"""news-image-20261203 - "The World in One Page", Thursday 3 December 2026.

V5.1: the flat-vector editorial design, rendered with a fully
self-contained engine - pure Python standard library only. Fonts are
vendored TTFs in ./fonts, rasterised by the compact TrueType reader
below (cmap format 4, glyf outlines, hmtx advances). Everything is
drawn into a 3x supersampled framebuffer and box-downscaled, then
written as a PNG with a stdlib encoder. Deterministic: two runs are
byte-identical. Writes $MAKEFUN_OUTPUT_DIR/entry.png (or /output).
"""
import os
import struct
import zlib

SS = 2
W, H = 1024, 1024
FW, FH = W * SS, H * SS

PAPER = (247, 243, 233)
CARD = (255, 255, 255)
INK = (26, 34, 46)
MUTED = (96, 106, 118)
NAVY = (18, 36, 74)
RED = (192, 39, 45)
GOLD = (198, 146, 46)
TEAL = (31, 122, 109)
GREEN = (46, 125, 72)
GREY = (90, 101, 114)
LINE = (214, 207, 190)

BASE = os.path.dirname(os.path.abspath(__file__))
SERIF_B = os.path.join(BASE, "fonts", "DejaVuSerif-Bold.ttf")
SERIF = os.path.join(BASE, "fonts", "DejaVuSerif.ttf")
SANS = os.path.join(BASE, "fonts", "DejaVuSans.ttf")
SANS_B = os.path.join(BASE, "fonts", "DejaVuSans-Bold.ttf")
SANS_O = os.path.join(BASE, "fonts", "Sans-Italic.ttf")


# ------------------------------------------------------------ framebuffer
class FB:
    def __init__(self, w, h, color):
        self.w, self.h = w, h
        self.data = bytearray(bytes(color) * (w * h))
        self.clip = (0, 0, w, h)

    def span(self, y, x0, x1, color):
        if y < self.clip[1] or y >= self.clip[3]:
            return
        x0 = max(x0, self.clip[0])
        x1 = min(x1, self.clip[2])
        if x1 <= x0:
            return
        i = (y * self.w + x0) * 3
        self.data[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)

    def fill_poly(self, pts, color):
        """Scanline nonzero fill of a polygon in framebuffer pixels."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0, y1 = max(int(min(ys)), self.clip[1]), min(int(max(ys)) + 1,
                                                      self.clip[3])
        n = len(pts)
        edges = []
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            if ay != by:
                edges.append((ay, by, ax, (bx - ax) / (by - ay)))
        for y in range(y0, y1):
            yc = y + 0.5
            xs = []
            for ay, by, ax, slope in edges:
                if (ay <= yc < by) or (by <= yc < ay):
                    xs.append(ax + (yc - ay) * slope)
            if len(xs) < 2:
                continue
            xs.sort()
            # nonzero winding: with sorted crossings of a simple polygon
            # the spans pair up (our outlines are simple per contour set,
            # filled contour by contour with holes handled by parity on
            # the combined crossing list)
            for k in range(0, len(xs) - 1, 2):
                self.span(y, int(xs[k] + 0.5), int(xs[k + 1] + 0.5), color)

    def fill_contours(self, contours, color):
        """Fill a glyph: all contours together, even-odd via crossings."""
        pts_all = []
        for c in contours:
            pts_all.extend(c)
        if not pts_all:
            return
        ys = [p[1] for p in pts_all]
        y0 = max(int(min(ys)), self.clip[1])
        y1 = min(int(max(ys)) + 1, self.clip[3])
        edges = []
        for c in contours:
            n = len(c)
            for i in range(n):
                ax, ay = c[i]
                bx, by = c[(i + 1) % n]
                if ay != by:
                    edges.append((ay, by, ax, (bx - ax) / (by - ay)))
        for y in range(y0, y1):
            yc = y + 0.5
            xs = []
            for ay, by, ax, slope in edges:
                if (ay <= yc < by) or (by <= yc < ay):
                    xs.append(ax + (yc - ay) * slope)
            if len(xs) < 2:
                continue
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.span(y, int(xs[k] + 0.5), int(xs[k + 1] + 0.5), color)


fb = FB(FW, FH, PAPER)


def sc(v):
    return v * SS


def rect(x, y, w, h, fill):
    for yy in range(int(sc(y)), int(sc(y + h))):
        fb.span(yy, int(sc(x)), int(sc(x + w)), fill)


def _arc_pts(cx, cy, r, a0, a1, steps):
    import math
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
             cy + r * math.sin(a0 + (a1 - a0) * i / steps))
            for i in range(steps + 1)]


def rrect(x, y, w, h, r, fill, outline=None, width=1):
    import math
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -math.pi / 2),
                       (x + w - r, y + h - r, 0.0),
                       (x + r, y + h - r, math.pi / 2),
                       (x + r, y + r, math.pi)):
        pts.extend(_arc_pts(cx, cy, r, a0, a0 + math.pi / 2, 6))
    fb.fill_poly([(sc(a), sc(b)) for a, b in pts], fill)
    if outline:
        pts2 = [(sc(a), sc(b)) for a, b in pts]
        for i in range(len(pts2)):
            ax, ay = pts2[i]
            bx, by = pts2[(i + 1) % len(pts2)]
            thick_line(ax, ay, bx, by, outline, sc(width))


def thick_line(x1, y1, x2, y2, color, wpx):
    import math
    dx, dy = x2 - x1, y2 - y1
    ln = math.hypot(dx, dy)
    if ln == 0:
        return
    nx, ny = -dy / ln * wpx / 2, dx / ln * wpx / 2
    fb.fill_poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                  (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)


def line(x1, y1, x2, y2, fill, width=1):
    thick_line(sc(x1), sc(y1), sc(x2), sc(y2), fill, sc(width))


def ell(cx, cy, rx, ry, fill):
    import math
    pts = [(cx + rx * math.cos(2 * math.pi * i / 40),
            cy + ry * math.sin(2 * math.pi * i / 40)) for i in range(40)]
    fb.fill_poly([(sc(a), sc(b)) for a, b in pts], fill)


def poly(points, fill):
    fb.fill_poly([(sc(a), sc(b)) for a, b in points], fill)


def vgrad(x, y, w, h, top, bot):
    y0, y1 = int(sc(y)), int(sc(y + h))
    for yy in range(y0, y1):
        t = (yy - y0) / max(1, (y1 - y0 - 1))
        c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        fb.span(yy, int(sc(x)), int(sc(x + w)), c)


# ------------------------------------------------------------ TrueType
class TTF:
    def __init__(self, path):
        d = open(path, "rb").read()
        self.d = d
        n = struct.unpack(">H", d[4:6])[0]
        self.tabs = {}
        for i in range(n):
            off = 12 + i * 16
            tag = d[off:off + 4].decode("latin1")
            self.tabs[tag] = struct.unpack(">II", d[off + 8:off + 16])
        ho, _ = self.tabs["head"]
        self.upem = struct.unpack(">H", d[ho + 18:ho + 20])[0]
        self.loc_fmt = struct.unpack(">h", d[ho + 50:ho + 52])[0]
        mo, _ = self.tabs["maxp"]
        self.nglyphs = struct.unpack(">H", d[mo + 4:mo + 6])[0]
        eo, _ = self.tabs["hhea"]
        self.ascent = struct.unpack(">h", d[eo + 4:eo + 6])[0]
        self.nhmtx = struct.unpack(">H", d[eo + 34:eo + 36])[0]
        self._adv = {}
        self._outline = {}
        self._cmap = self._parse_cmap()

    def _parse_cmap(self):
        d, (co, _) = self.d, self.tabs["cmap"]
        nsub = struct.unpack(">H", d[co + 2:co + 4])[0]
        best = None
        for i in range(nsub):
            plat, enc = struct.unpack(">HH", d[co + 4 + i * 8:co + 8 + i * 8])
            so = struct.unpack(">I", d[co + 8 + i * 8:co + 12 + i * 8])[0]
            fmt = struct.unpack(">H", d[co + so:co + so + 2])[0]
            if fmt == 4 and (plat == 3 or best is None):
                best = co + so
        o = best
        seg2 = struct.unpack(">H", d[o + 6:o + 8])[0]
        n = seg2 // 2
        end = struct.unpack(">%dH" % n, d[o + 14:o + 14 + 2 * n])
        start_o = o + 16 + 2 * n
        start = struct.unpack(">%dH" % n, d[start_o:start_o + 2 * n])
        delta_o = start_o + 2 * n
        delta = struct.unpack(">%dh" % n, d[delta_o:delta_o + 2 * n])
        range_o = delta_o + 2 * n
        ranges = struct.unpack(">%dH" % n, d[range_o:range_o + 2 * n])
        glyph_o = range_o + 2 * n
        cmap = {}
        for s in range(n):
            for cp in range(start[s], end[s] + 1):
                if cp == 0xFFFF:
                    continue
                if ranges[s] == 0:
                    gid = (cp + delta[s]) & 0xFFFF
                else:
                    gi = (glyph_o + 2 * s + ranges[s] +
                          2 * (cp - start[s]))
                    g = struct.unpack(">H", d[gi:gi + 2])[0]
                    gid = (g + delta[s]) & 0xFFFF if g else 0
                if gid:
                    cmap[cp] = gid
        return cmap

    def advance(self, gid):
        if gid not in self._adv:
            d, (ho, _) = self.d, self.tabs["hmtx"]
            g = min(gid, self.nhmtx - 1)
            self._adv[gid] = struct.unpack(
                ">H", d[ho + 4 * g:ho + 4 * g + 2])[0]
        return self._adv[gid]

    def _glyph_offset(self, gid):
        d, (lo, _) = self.d, self.tabs["loca"]
        if self.loc_fmt == 0:
            a = struct.unpack(">H", d[lo + 2 * gid:lo + 2 * gid + 2])[0] * 2
            b = struct.unpack(">H", d[lo + 2 * gid + 2:lo + 2 * gid + 4])[0] * 2
        else:
            a = struct.unpack(">I", d[lo + 4 * gid:lo + 4 * gid + 4])[0]
            b = struct.unpack(">I", d[lo + 4 * gid + 4:lo + 4 * gid + 8])[0]
        return a, b

    def outline(self, gid, depth=0):
        if gid in self._outline:
            return self._outline[gid]
        d, (go, _) = self.d, self.tabs["glyf"]
        a, b = self._glyph_offset(gid)
        if a == b or depth > 4:
            self._outline[gid] = []
            return []
        o = go + a
        ncont, = struct.unpack(">h", d[o:o + 2])
        if ncont < 0:  # composite
            contours = []
            p = o + 10
            while True:
                flags, comp = struct.unpack(">HH", d[p:p + 4])
                p += 4
                if flags & 0x0001:
                    dx, dy = struct.unpack(">hh", d[p:p + 4])
                    p += 4
                else:
                    dx, dy = struct.unpack(">bb", d[p:p + 2])
                    p += 2
                sx = sy = 1.0
                if flags & 0x0008:
                    v, = struct.unpack(">h", d[p:p + 2])
                    sx = sy = v / 16384.0
                    p += 2
                elif flags & 0x0040:
                    v1, v2 = struct.unpack(">hh", d[p:p + 4])
                    sx, sy = v1 / 16384.0, v2 / 16384.0
                    p += 4
                elif flags & 0x0080:
                    p += 8
                for c in self.outline(comp, depth + 1):
                    contours.append([(x * sx + dx, y * sy + dy)
                                     for x, y in c])
                if not (flags & 0x0020):
                    break
            self._outline[gid] = contours
            return contours
        ends = struct.unpack(">%dH" % ncont, d[o + 10:o + 10 + 2 * ncont])
        p = o + 10 + 2 * ncont
        ilen, = struct.unpack(">H", d[p:p + 2])
        p += 2 + ilen
        total = ends[-1] + 1 if ncont else 0
        flags = []
        while len(flags) < total:
            f = d[p]
            p += 1
            flags.append(f)
            if f & 0x08:
                rep = d[p]
                p += 1
                flags.extend([f] * rep)
        xs, x = [], 0
        for f in flags:
            if f & 0x02:
                v = d[p]
                p += 1
                x += v if (f & 0x10) else -v
            elif not (f & 0x10):
                x += struct.unpack(">h", d[p:p + 2])[0]
                p += 2
            xs.append(x)
        ys, y = [], 0
        for f in flags:
            if f & 0x04:
                v = d[p]
                p += 1
                y += v if (f & 0x20) else -v
            elif not (f & 0x20):
                y += struct.unpack(">h", d[p:p + 2])[0]
                p += 2
            ys.append(y)
        contours = []
        start = 0
        for e in ends:
            pts = []
            for i in range(start, e + 1):
                pts.append((xs[i], ys[i], bool(flags[i] & 0x01)))
            contours.append(self._flatten(pts))
            start = e + 1
        self._outline[gid] = contours
        return contours

    @staticmethod
    def _flatten(pts):
        out = []
        n = len(pts)
        # build the full point ring with implied on-curve midpoints
        ring = []
        for i in range(n):
            x, y, on = pts[i]
            ring.append((x, y, on))
            nx, ny, non = pts[(i + 1) % n]
            if not on and not non:
                ring.append(((x + nx) / 2, (y + ny) / 2, True))
        if not ring[0][2]:
            # start from an on-curve point: the last point if it is one,
            # else the midpoint of last->first becomes the start
            if ring[-1][2]:
                ring = ring[-1:] + ring[:-1]
            else:
                mx = (ring[0][0] + ring[-1][0]) / 2
                my = (ring[0][1] + ring[-1][1]) / 2
                ring = [(mx, my, True)] + ring
        cur = (ring[0][0], ring[0][1])
        out.append(cur)
        i = 1
        while i < len(ring):
            x, y, on = ring[i]
            if on:
                out.append((x, y))
                cur = (x, y)
                i += 1
            else:
                cx, cy = x, y
                nx, ny, _ = ring[(i + 1) % len(ring)]
                for s in range(1, 7):
                    t = s / 6.0
                    px = ((1 - t) ** 2 * cur[0] + 2 * (1 - t) * t * cx +
                          t * t * nx)
                    py = ((1 - t) ** 2 * cur[1] + 2 * (1 - t) * t * cy +
                          t * t * ny)
                    out.append((px, py))
                cur = (nx, ny)
                i += 2
        return out


FONTS = {}


def get_font(path):
    if path not in FONTS:
        FONTS[path] = TTF(path)
    return FONTS[path]


def text_w_raw(s, ttf, scale):
    return sum(ttf.advance(ttf._cmap.get(ord(ch), 0)) for ch in s) * scale


def draw_text(x, y, s, fnt, fill, anchor="la"):
    """y is the ascender line (PIL 'la' semantics); anchor la|ma|ra."""
    ttf = get_font(fnt[0])
    scale = fnt[1] * SS / ttf.upem
    w = text_w_raw(s, ttf, scale) / SS
    if anchor == "ma":
        x -= w / 2
    elif anchor == "ra":
        x -= w
    pen = sc(x)
    base = sc(y) + ttf.ascent * scale
    for ch in s:
        gid = ttf._cmap.get(ord(ch), 0)
        if gid:
            contours = []
            for c in ttf.outline(gid):
                contours.append([(pen + px * scale, base - py * scale)
                                 for px, py in c])
            fb.fill_contours(contours, fill)
        pen += ttf.advance(gid) * scale
    return w


def tw(s, fnt):
    ttf = get_font(fnt[0])
    return text_w_raw(s, ttf, fnt[1] * SS / ttf.upem) / SS


def tracked(x, y, s, fnt, fill, tracking=2.2):
    cx = x
    for ch in s:
        draw_text(cx, y, ch, fnt, fill)
        cx += tw(ch, fnt) + tracking
    return cx - tracking


def tracked_w(s, fnt, tracking=2.2):
    return sum(tw(ch, fnt) for ch in s) + tracking * (len(s) - 1)


def wrap(s, fnt, maxw):
    words, lines, cur = s.split(), [], ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if tw(trial, fnt) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def block(x, y, s, fnt, fill, maxw, leading, max_lines=None):
    ls = wrap(s, fnt, maxw)
    if max_lines:
        ls = ls[:max_lines]
    for ln in ls:
        draw_text(x, y, ln, fnt, fill)
        y += leading
    return y


def chip(x, y, label, scale=1.0):
    fnt = (SANS_B, 9 * scale)
    w = tw(label, fnt) + 14 * scale
    h = 15 * scale
    rrect(x, y, w, h, h / 2, CHIP_COL[label])
    draw_text(x + w / 2, y + h / 2 - 5.5 * scale, label, fnt,
              (255, 255, 255), anchor="ma")
    return w


CHIP_COL = {"CONFIRMED": TEAL, "OFFICIAL": NAVY, "REPORTED": GREY,
            "CLAIM": RED}


# ---------------------------------------------------------------- scenes
def with_clip(x, y, w, h, fn):
    old = fb.clip
    fb.clip = (int(sc(x)), int(sc(y)), int(sc(x + w)), int(sc(y + h)))
    fn()
    fb.clip = old


def scene_ukraine(x, y, w, h):
    def go():
        vgrad(x, y, w, h, (74, 62, 96), (214, 128, 84))
        for cx, cy, r in ((52, 30, 20), (76, 22, 26), (104, 28, 20),
                          (64, 42, 16)):
            ell(x + cx, y + cy, r, r * 0.72, (88, 80, 96))
        for bx, bw, bh, c in ((6, 40, 52, (88, 76, 92)),
                              (150, 46, 62, (88, 76, 92)),
                              (252, 52, 56, (88, 76, 92))):
            rect(x + bx, y + h - bh, bw, bh, c)
        for bx, bw, bh in ((44, 54, 74), (104, 40, 46), (196, 54, 80),
                           (296, 40, 44)):
            rect(x + bx, y + h - bh, bw, bh, (34, 30, 44))
            wy = h - bh + 8
            while wy < h - 8:
                wx = bx + 6
                while wx < bx + bw - 6:
                    if (wx * 7 + wy * 3) % 3:
                        rect(x + wx, y + wy, 5, 7, (240, 200, 120))
                    wx += 11
                wy += 13
        rrect(x + 92, y + h - 40, 150, 40, 3, (22, 26, 38))
        for i in range(6):
            rect(x + 99 + i * 24, y + h - 33, 17, 24, (130, 178, 198))
        poly([(x + 92, y + h - 40), (x + 140, y + h - 52),
              (x + 196, y + h - 42), (x + 242, y + h - 40)], (22, 26, 38))
        ell(x + 150, y + h - 56, 13, 13, GOLD)
        ell(x + 150, y + h - 56, 7, 7, RED)
        line(x + 18, y + 8, x + 138, y + h - 60, (255, 255, 255), 2)
    with_clip(x, y, w, h, go)


def scene_kim(x, y, w, h):
    def go():
        vgrad(x, y, w, h, (168, 196, 220), (226, 232, 226))
        poly([(x, y + h - 44), (x + 70, y + h - 84), (x + 140, y + h - 44)],
             (120, 142, 158))
        poly([(x + 110, y + h - 44), (x + 196, y + h - 92),
              (x + 280, y + h - 44)], (104, 128, 148))
        poly([(x + 220, y + h - 44), (x + 292, y + h - 76),
              (x + 340, y + h - 44)], (120, 142, 158))
        ell(x + 292, y + 26, 15, 15, (246, 208, 120))
        rect(x, y + h - 14, w, 3, (70, 62, 54))
        sx = 4
        while sx < w:
            rect(x + sx, y + h - 11, 9, 3, (96, 84, 70))
            sx += 16
        rrect(x + 30, y + h - 48, 238, 32, 6, (30, 54, 42))
        rrect(x + 262, y + h - 42, 34, 26, 5, (30, 54, 42))
        for i in range(9):
            rrect(x + 42 + i * 25, y + h - 41, 15, 10, 2, (238, 208, 138))
        rect(x + 30, y + h - 22, 266, 4, (198, 164, 74))
        for wx in (52, 120, 196, 268):
            ell(x + wx, y + h - 13, 6, 6, (16, 16, 18))
        line(x + 288, y + h - 42, x + 288, y + h - 62, INK, 2)
        poly([(x + 288, y + h - 62), (x + 306, y + h - 58),
              (x + 288, y + h - 53)], RED)
    with_clip(x, y, w, h, go)


def scene_climate(x, y, w, h):
    import math

    def go():
        vgrad(x, y, w, h, (240, 168, 96), (214, 84, 58))
        ell(x + 66, y + 40, 30, 30, (244, 182, 100))
        ell(x + 66, y + 40, 22, 22, (250, 205, 118))
        ell(x + 66, y + 40, 15, 15, (252, 224, 150))
        for i in range(5):
            sx = x + 116 + i * 30
            for s in range(3):
                pts = _arc_pts(sx + 7, y + 23 + s * 16, 7,
                               math.pi, 2 * math.pi, 5)
                for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                    line(ax, ay, bx, by, (238, 150, 96), 2)
                pts = _arc_pts(sx + 14, y + 30 + s * 16, 7, 0, math.pi, 5)
                for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                    line(ax, ay, bx, by, (238, 150, 96), 2)
        rect(x, y + h - 30, w, 30, (64, 96, 128))
        for i in range(12):
            line(x + 10 + i * 27, y + h - 20 + (i % 3) * 5,
                 x + 24 + i * 27, y + h - 20 + (i % 3) * 5,
                 (150, 190, 210), 2)
        ell(x + w // 2, y + h + 66, 96, 66, (74, 116, 148))
        rect(x, y + h - 16, w, 5, (214, 74, 56))
        rrect(x + w - 58, y + 12, 17, h - 40, 8, (250, 247, 238))
        # thermometer outline + column + bulb
        rrect(x + w - 58, y + 12, 17, h - 40, 8, None or (250, 247, 238))
        rect(x + w - 53, y + 44, 7, h - 76, RED)
        ell(x + w - 49, y + h - 22, 12, 12, RED)
        ell(x + w - 49, y + h - 22, 7, 7, (236, 116, 66))
        line(x + w - 66, y + 30, x + w - 59, y + 30, (255, 255, 255), 2)
    with_clip(x, y, w, h, go)


def p_boat(x, y, w, h):
    def go():
        vgrad(x, y, w, h, (120, 156, 190), (70, 108, 142))
        rect(x, y + h - 16, w, 16, (36, 82, 116))
        poly([(x + 28, y + h - 18), (x + w // 2, y + h - 40),
              (x + w - 28, y + h - 18)], (28, 30, 38))
        line(x + 36, y + h - 22, x + w // 2, y + h - 37, (96, 102, 118), 3)
        line(x + w // 2, y + h - 37, x + w - 36, y + h - 22,
             (96, 102, 118), 3)
        for i in range(6):
            ell(x + 18 + i * 27, y + h - 10 + (i % 2) * 4, 4, 4,
                (238, 200, 156))
        ell(x + w - 22, y + 12, 8, 8, (240, 205, 125))
    with_clip(x, y, w, h, go)


def p_chip(x, y, w, h):
    def go():
        vgrad(x, y, w, h, (56, 66, 104), (28, 32, 56))
        cx, cy, s = x + w // 2 - 17, y + h // 2 - 17, 34
        rrect(cx, cy, s, s, 3, (14, 16, 24))
        rrect(cx + 9, cy + 9, s - 18, s - 18, 2, (34, 40, 56))
        for i in range(3):
            p = cx + 7 + i * 10
            line(p, cy - 6, p, cy, GOLD, 2)
            line(p, cy + s, p, cy + s + 6, GOLD, 2)
            q = cy + 7 + i * 10
            line(cx - 6, q, cx, q, GOLD, 2)
            line(cx + s, q, cx + s + 6, q, GOLD, 2)
        line(x + 8, y + h - 8, cx - 8, cy + s, (110, 130, 180), 1)
        line(x + w - 8, y + 8, cx + s + 8, cy, (110, 130, 180), 1)
    with_clip(x, y, w, h, go)


def p_tower(x, y, w, h):
    def go():
        vgrad(x, y, w, h, (196, 158, 118), (140, 104, 84))
        rrect(x + w // 2 - 13, y + 4, 26, h - 4, 2, (44, 40, 44))
        wy = 10
        while wy < h - 6:
            rect(x + w // 2 - 8, y + wy, 16, 4, (238, 205, 135))
            wy += 9
        rrect(x + 14, y + 20, 30, h - 20, 2, (96, 84, 76))
        rrect(x + w - 44, y + 26, 30, h - 26, 2, (96, 84, 76))
        for i, (dx, dy) in enumerate(((30, 10), (52, 20), (140, 14),
                                      (158, 26))):
            ell(x + dx, y + dy, 4, 4, RED if i % 2 else (90, 84, 80))
        ell(x + 44, y + 30, 7, 7, GOLD)
    with_clip(x, y, w, h, go)


def p_nepal(x, y, w, h):
    def go():
        vgrad(x, y, w, h, (150, 178, 190), (96, 128, 138))
        rect(x, y + h - 15, w, 15, (52, 102, 138))
        for i in range(7):
            line(x + 8 + i * 26, y + h - 9, x + 20 + i * 26, y + h - 9,
                 (170, 205, 220), 2)
        for bx, bw in ((16, 44), (74, 36), (124, 48)):
            rect(x + bx, y + h - 30, bw, 15, (70, 60, 52))
            poly([(x + bx - 3, y + h - 30), (x + bx + bw // 2, y + h - 41),
                  (x + bx + bw + 3, y + h - 30)], RED)
        for tx in (66, 116):
            line(x + tx, y + h - 15, x + tx, y + h - 27, (52, 74, 52), 2)
            ell(x + tx, y + h - 30, 6, 6, (66, 98, 66))
    with_clip(x, y, w, h, go)


def p_flags(x, y, w, h):
    import math

    def go():
        vgrad(x, y, w, h, (168, 196, 224), (220, 228, 232))
        rect(x, y + h - 12, w, 12, (104, 128, 104))
        for fx in (34, 96, 150):
            line(x + fx, y + h - 10, x + fx, y + 8, INK, 2)
        rect(x + 34, y + 8, 10, 16, (36, 84, 160))
        rect(x + 44, y + 8, 10, 16, (245, 245, 245))
        rect(x + 54, y + 8, 10, 16, RED)
        rect(x + 96, y + 8, 30, 16, (198, 40, 48))
        rect(x + 105, y + 8, 5, 16, (245, 245, 245))
        rect(x + 96, y + 14, 30, 4, (245, 245, 245))
        rect(x + 150, y + 8, 30, 16, (36, 62, 140))
        for i in range(6):
            a = i * math.pi / 3
            ell(x + 165 + 7 * math.cos(a), y + 16 + 5 * math.sin(a),
                1.6, 1.6, GOLD)
    with_clip(x, y, w, h, go)


def p_haiti(x, y, w, h):
    def go():
        vgrad(x, y, w, h, (170, 198, 200), (120, 152, 148))
        rect(x, y + h - 13, w, 13, (52, 98, 116))
        rect(x + 20, y + 8, 8, h - 21, (74, 74, 78))
        rect(x + 44, y + 8, 8, h - 21, (74, 74, 78))
        line(x + 16, y + 8, x + 120, y + 8, (74, 74, 78), 3)
        line(x + 96, y + 8, x + 96, y + 22, (74, 74, 78), 2)
        for i, c in enumerate((RED, GOLD, TEAL)):
            rrect(x + 118 + i * 20, y + h - 24, 17, 9, 1, c)
        rrect(x + w // 2 + 24, y + h - 20, 62, 9, 1, (240, 240, 240))
        rect(x + w // 2 + 24, y + h - 13, 62, 3, RED)
    with_clip(x, y, w, h, go)


def p_europa(x, y, w, h):
    def go():
        vgrad(x, y, w, h, (16, 22, 48), (30, 40, 76))
        for sx, sy in ((20, 10), (60, 22), (150, 8), (176, 30), (96, 14),
                       (130, 26), (44, 30)):
            ell(x + sx, y + sy, 1.6, 1.6, (230, 236, 250))
        ell(x + 34, y + h + 8, 40, 30, (66, 110, 170))
        ell(x + 24, y + h - 6, 10, 7, (90, 150, 100))
        ell(x + 48, y + h - 2, 12, 8, (90, 150, 100))
        for i in range(14):
            a = i / 13.0
            ell(x + 20 + a * 150, y + h - 16 - 26 * (a * (1 - a)) * 2.2,
                1.8, 1.8, (200, 210, 235))
        cx, cy = x + 128, y + 22
        rrect(cx - 7, cy - 6, 14, 12, 2, (210, 214, 222))
        ell(cx - 14, cy - 2, 7, 7, (226, 228, 234))
        rrect(cx + 8, cy - 3, 34, 6, 1, (52, 84, 160))
        rrect(cx - 48, cy - 3, 38, 6, 1, (52, 84, 160))
    with_clip(x, y, w, h, go)


def p_jobs(x, y, w, h):
    def go():
        vgrad(x, y, w, h, (226, 238, 228), (196, 216, 200))
        gx = 16
        while gx < w - 8:
            line(x + gx, y + 6, x + gx, y + h - 14, (200, 214, 202), 1)
            gx += 24
        gy = 10
        while gy < h - 12:
            line(x + 10, y + gy, x + w - 10, y + gy, (200, 214, 202), 1)
            gy += 12
        pts = [(14, 12), (52, 18), (88, 26), (124, 34), (160, 42),
               (182, 46)]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            line(x + ax, y + ay, x + bx, y + by, GREEN, 3)
        for px, py in pts:
            ell(x + px, y + py, 3.4, 3.4, GREEN)
        poly([(x + 182, y + 46), (x + 170, y + 44), (x + 178, y + 36)],
             GREEN)
    with_clip(x, y, w, h, go)


def p_gaza(x, y, w, h):
    def go():
        vgrad(x, y, w, h, (120, 132, 150), (84, 96, 116))
        for i in range(16):
            rx = 8 + i * 12
            line(x + rx, y + 4 + (i % 3) * 5, x + rx - 4,
                 y + 14 + (i % 3) * 5, (190, 205, 225), 2)
        for bx, c in ((14, (196, 198, 204)), (66, (170, 176, 186)),
                      (122, (196, 198, 204))):
            poly([(x + bx, y + h - 14), (x + bx + 22, y + h - 36),
                  (x + bx + 44, y + h - 14)], c)
            line(x + bx + 22, y + h - 36, x + bx + 22, y + h - 14,
                 (120, 126, 138), 2)
        ell(x + w // 2, y + h - 6, 78, 7, (58, 84, 112))
        for i in range(8):
            line(x + 22 + i * 22, y + h - 7, x + 32 + i * 22, y + h - 7,
                 (150, 180, 205), 2)
    with_clip(x, y, w, h, go)


def p_india(x, y, w, h):
    def go():
        vgrad(x, y, w, h, (232, 214, 178), (206, 178, 140))
        ell(x + 30, y + 14, 10, 10, (246, 205, 118))
        rect(x + 30, y + h - 12, w - 60, 4, (150, 116, 84))
        ell(x + w // 2, y + h - 34, 20, 15, (168, 128, 88))
        rect(x + w // 2 - 26, y + h - 22, 52, 4, (168, 128, 88))
        for i in range(5):
            rect(x + w // 2 - 24 + i * 11, y + h - 18, 5, 8,
                 (240, 232, 214))
        line(x + w // 2, y + h - 48, x + w // 2, y + h - 56,
             (150, 116, 84), 2)
        poly([(x + w // 2, y + h - 56), (x + w // 2 + 12, y + h - 53),
              (x + w // 2, y + h - 50)], (230, 126, 60))
    with_clip(x, y, w, h, go)


PSCENES = {"boat": p_boat, "chip": p_chip, "tower": p_tower,
           "nepal": p_nepal, "flags": p_flags, "haiti": p_haiti,
           "europa": p_europa, "jobs": p_jobs, "gaza": p_gaza,
           "india": p_india}
LSCENES = {"ukraine": scene_ukraine, "kim": scene_kim,
           "climate": scene_climate}


# ---------------------------------------------------------------- content
LEADS = [
    {"scene": "ukraine", "banner": "25 KILLED", "kicker": "UKRAINE · WAR",
     "head": "Russia's strike wave tears across Ukraine",
     "body": ("Wednesday's barrage killed at least 25 people, wounded "
              "90+ and hit a dozen regions. Thursday, a missile struck "
              "Kyiv's Oasis mall: 4 dead, 26 wounded."),
     "why": ("NATO ministers are now debating shooting down Russian "
             "drones over Ukraine."),
     "src": "BBC · REUTERS · UKRAINIAN OFFICIALS", "chip": "CONFIRMED"},
    {"scene": "kim", "banner": "STATE VISIT ENDS",
     "kicker": "NORTH KOREA · CHINA",
     "head": "Kim wraps up first China state visit since 1982",
     "body": ("Tea with Xi at Zhongnanhai, a planning exhibition and a "
              "river cruise in Tianjin, then home by armoured train on "
              "Wednesday night."),
     "why": ("The first state visit in 44 years reaffirms Pyongyang's "
             "lifeline as US talks stall."),
     "src": "REUTERS · KCNA · YONHAP", "chip": "CONFIRMED"},
    {"scene": "climate", "banner": "+2.05°C", "kicker": "CLIMATE · GLOBAL",
     "head": "November was the first month above 2°C",
     "body": ("The planet averaged +2.05°C over pre-industrial levels "
              "(Copernicus ERA5, preliminary), beating the record by "
              "0.27°C; 28 Nov peaked at +2.3°C."),
     "why": ("A super El Niño is part of it - WMO calls it the strongest "
             "since the 1950s."),
     "src": "COPERNICUS · AP · WMO", "chip": "OFFICIAL"},
]

PANELS = [
    {"scene": "boat", "banner": "224 DEAD", "kicker": "MIGRATION · ATLANTIC",
     "head": "Boat capsized 1 Dec: 224 of 395 aboard died, 171 survived",
     "src": "BBC · SENEGAL OFFICIALS", "chip": "REPORTED"},
    {"scene": "chip", "banner": "1ST TESTIMONY", "kicker": "TECH · US SENATE",
     "head": "Nvidia chief grilled on China chip smuggling",
     "src": "CNBC · REUTERS", "chip": "REPORTED"},
    {"scene": "tower", "banner": "4 HURT", "kicker": "SAUDI ARABIA · WAR",
     "head": "Houthi missile debris hits Riyadh office tower",
     "src": "AFP VIA FRANCE 24", "chip": "REPORTED"},
    {"scene": "nepal", "banner": "3,915 DEAD", "kicker": "NEPAL · DISASTER",
     "head": "Flood-missing declared dead; the toll reaches 5,366",
     "src": "ITV · BBC", "chip": "OFFICIAL"},
    {"scene": "flags", "banner": "DETERRENCE PACT",
     "kicker": "EUROPE · DEFENCE",
     "head": "Denmark signs on to France's nuclear deterrence",
     "src": "REUTERS", "chip": "REPORTED"},
    {"scene": "haiti", "banner": "2 SITES RETAKEN",
     "kicker": "HAITI · SECURITY",
     "head": "Police and Salvadoran troops retake Carrefour sites",
     "src": "UPI · MIAMI HERALD", "chip": "REPORTED"},
    {"scene": "europa", "banner": "20:14 UTC", "kicker": "SPACE · NASA",
     "head": "Europa Clipper slingshots past Earth toward Jupiter",
     "src": "NASA · EARTHSKY", "chip": "OFFICIAL"},
    {"scene": "jobs", "banner": "181,000", "kicker": "US · ECONOMY",
     "head": "Jobless claims fall to their lowest since 1969",
     "src": "LABOR DEPT · AP", "chip": "OFFICIAL"},
    {"scene": "gaza", "banner": "4,902 FAMILIES", "kicker": "GAZA · AID",
     "head": "Winter storm floods 67 camps; 20,000 tents hit",
     "src": "EMERGENCY COMMITTEE · UN", "chip": "REPORTED"},
    {"scene": "india", "banner": "550 > 850", "kicker": "INDIA · POLITICS",
     "head": "Upper house backs a bigger Lok Sabha",
     "src": "AP · REUTERS", "chip": "REPORTED"},
]

BRIEFS = [
    ("WAR", RED, "Guards allege a tanker mine strike; US sees no proof",
     "REUTERS · CLAIM"),
    ("WAR", RED, "Syrian navy chief among four officers killed in Saudi Arabia",
     "AP / REUTERS"),
    ("MIDEAST", GOLD, "Eisenkot bid revives as six MKs quit Bennett faction",
     "REUTERS"),
    ("AFRICA", TEAL, "Drone hits UN guesthouse in Nyala; staff unharmed",
     "UN NEWS"),
    ("EUROPE", NAVY, "Assembly votes 134-0 for Haiti 1825 debt panel",
     "FR ASSEMBLY"),
    ("AMERICAS", NAVY, "Mexico arrests four mayors in corruption sweep",
     "PROSECUTORS"),
    ("EUROPE", NAVY, "Norway ousts Nobel Peace chair, first in 125 years",
     "NOBEL CTTEE"),
    ("COURTS", GREY, "Epstein estate $35M settlement approved in court",
     "US COURT"),
    ("US", NAVY, "Ohio finds 2,500 uncounted ballots; a race flips",
     "COUNTY BOARD"),
    ("US", NAVY, "Court clears Fort Hood execution for Saturday", "US ARMY"),
    ("US", NAVY, "California sues Kalshi over sports betting", "STATE AG"),
    ("ECONOMY", GOLD, "Bitcoin slides to a two-year low in tech rout",
     "MARKET DATA"),
    ("AFRICA", TEAL, "Ethiopia votes in presidential system under Abiy",
     "REUTERS"),
    ("CLIMATE", TEAL, "Canada concedes 2030 climate target will be missed",
     "OTTAWA"),
    ("OCEANIA", TEAL, "At least 37 dead in West Papua unrest, reports say",
     "LOCAL REPORTS"),
    ("MIDEAST", GOLD, "US rules Syria eligible for military assistance",
     "STATE DEPT"),
]

NUMBERS = [
    ("25", "KILLED ACROSS UKRAINE IN WEDNESDAY'S WAVE"),
    ("224", "DEAD IN THE MAURITANIA BOAT DISASTER"),
    ("+2.05°C", "NOVEMBER VS PRE-INDUSTRIAL LEVELS"),
    ("3,915", "NEPAL FLOOD-MISSING DECLARED DEAD"),
    ("181,000", "US JOBLESS CLAIMS, LOWEST SINCE 1969"),
    ("550 > 850", "LOK SABHA SEATS BACKED IN DELHI"),
]

BLOBS = [
    (0.14, 0.30, 0.075), (0.20, 0.42, 0.045), (0.27, 0.62, 0.05),
    (0.50, 0.26, 0.055), (0.55, 0.36, 0.06), (0.565, 0.58, 0.05),
    (0.68, 0.32, 0.09), (0.76, 0.48, 0.05), (0.86, 0.42, 0.045),
    (0.90, 0.74, 0.05), (0.36, 0.24, 0.03), (0.05, 0.22, 0.04),
]

PINS = [
    (0.52, 0.30), (0.72, 0.36), (0.90, 0.58), (0.53, 0.49),
    (0.16, 0.34), (0.60, 0.54), (0.665, 0.42), (0.515, 0.21),
    (0.155, 0.52), (0.485, 0.55), (0.13, 0.30), (0.565, 0.47),
    (0.70, 0.48),
]

M = 16
IW = W - 2 * M


def card(x, y, w, h):
    rrect(x + 3, y + 4, w, h, 6, (228, 222, 204))
    rrect(x, y, w, h, 6, CARD, outline=LINE, width=1)


def lead_card(x, y, w, h, lead):
    card(x, y, w, h)
    LSCENES[lead["scene"]](x, y, w, 122)
    rect(x, y + 94, w, 28, RED)
    draw_text(x + 12, y + 99, lead["banner"], (SANS_B, 17), (255, 255, 255))
    tracked(x + 12, y + 136, lead["kicker"], (SANS_B, 9.5), RED, 1.6)
    yy = block(x + 12, y + 150, lead["head"], (SANS_B, 18), INK, w - 24, 22,
               max_lines=2)
    yy = block(x + 12, yy + 4, lead["body"], (SANS, 11), (52, 60, 72),
               w - 24, 15, max_lines=3)
    draw_text(x + 12, yy + 3, "WHY IT MATTERS", (SANS_B, 8.5), GOLD)
    block(x + 12, yy + 15, lead["why"], (SANS_O, 10.5), (52, 60, 72),
          w - 24, 13.5, max_lines=2)
    draw_text(x + 12, y + h - 21, lead["src"], (SANS, 8.5), MUTED)
    cw = chip(0, -100, lead["chip"], 0.9)
    chip(x + w - 12 - cw, y + h - 24, lead["chip"], 0.9)


def panel_card(x, y, w, h, idx, p):
    card(x, y, w, h)
    PSCENES[p["scene"]](x, y, w, 50)
    bf = (SANS_B, 10)
    bw = tw(p["banner"], bf) + 12
    rrect(x + 6, y + 28, bw, 16, 3, RED)
    draw_text(x + 12, y + 31.5, p["banner"], bf, (255, 255, 255))
    draw_text(x + 8, y + 5, str(idx), (SANS_B, 10), (255, 255, 255))
    tracked(x + 8, y + 58, p["kicker"], (SANS_B, 7.5), RED, 1.2)
    block(x + 8, y + 70, p["head"], (SANS_B, 12), INK, w - 16, 15,
          max_lines=3)
    draw_text(x + 8, y + h - 15, p["src"], (SANS, 7.5), MUTED)
    cw = chip(0, -100, p["chip"], 0.72)
    chip(x + w - 8 - cw, y + h - 17, p["chip"], 0.72)


# ---------------------------------------------------------------- output
def downscale():
    """Box-downscale the SS=2 framebuffer with big-int lane arithmetic.

    Each pixel byte is expanded into the low byte of a 4-byte lane;
    adding a copy shifted by one lane sums horizontal pairs, adding
    the second row sums vertical pairs, and a masked >>2 averages.
    Pair sums land in the odd lanes; their low bytes are the output.
    """
    out = bytearray(W * H * 3)
    planes = [bytes(fb.data[c::3]) for c in range(3)]
    mask = int.from_bytes(b"\x00\x00\x00\xff" * FW, "big")
    for ch in range(3):
        plane = planes[ch]
        for oy in range(H):
            acc = 0
            for sy in range(SS):
                row = plane[(oy * SS + sy) * FW:(oy * SS + sy) * FW + FW]
                ex = bytearray(FW * 4)
                ex[3::4] = row
                v = int.from_bytes(ex, "big")
                acc += v + (v >> 32)
            avg = ((acc >> 2) & mask).to_bytes(FW * 4, "big")
            start = oy * W * 3 + ch
            out[start:start + W * 3:3] = avg[7::8]
    return bytes(out)


def encode_png(rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = bytearray()
    stride = W * 3
    prev = bytes(stride)
    for yy in range(H):
        row = rgb[yy * stride:(yy + 1) * stride]
        # choose the cheaper of Sub / Up by sampled absolute differences
        sub = bytes((row[i] - (row[i - 3] if i >= 3 else 0)) & 0xFF
                    for i in range(stride))
        up = bytes((row[i] - prev[i]) & 0xFF for i in range(stride))
        s_sub = sum(b if b < 128 else 256 - b for b in sub[::37])
        s_up = sum(b if b < 128 else 256 - b for b in up[::37])
        if s_sub <= s_up:
            raw.append(1)
            raw += sub
        else:
            raw.append(2)
            raw += up
        prev = row
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    rect(0, 0, W, 88, NAVY)
    rect(0, 88, W, 5, RED)
    draw_text(W / 2, 10, "THURSDAY 3 DECEMBER 2026", (SERIF_B, 39),
              (255, 255, 255), anchor="ma")
    sub = "THE WORLD IN ONE PAGE · ONE DAY · ONE IMAGE · 29 STORIES"
    tracked(W / 2 - tracked_w(sub, (SANS_B, 10), 2.4) / 2, 62, sub,
            (SANS_B, 10), (232, 205, 140), 2.4)
    tracked(M, 102, "THURSDAY IN NUMBERS", (SANS_B, 9.5), NAVY, 1.8)
    cw6 = IW / 6
    for i, (num, cap) in enumerate(NUMBERS):
        cx = M + i * cw6
        if i:
            line(cx, 122, cx, 158, LINE, 1)
        draw_text(cx + cw6 / 2, 118, num, (SANS_B, 24),
                  RED if i in (0, 2) else NAVY, anchor="ma")
        ls = wrap(cap, (SANS, 8.2), cw6 - 14)
        for j, ln in enumerate(ls[:2]):
            draw_text(cx + cw6 / 2, 148 + j * 10, ln, (SANS, 8.2), MUTED,
                      anchor="ma")
    line(M, 170, M + IW, 170, LINE, 1)
    lw = (IW - 2 * 13) // 3
    for i, lead in enumerate(LEADS):
        lead_card(M + i * (lw + 13), 178, lw, 306, lead)
    pw = (IW - 4 * 8) // 5
    for i, p in enumerate(PANELS):
        panel_card(M + (i % 5) * (pw + 8), 492 + (i // 5) * 148, pw, 140,
                   i + 4, p)
    tracked(M, 788, "ALSO ON 3 DECEMBER", (SANS_B, 10), NAVY, 1.8)
    for i, (cat, col, txt, src) in enumerate(BRIEFS):
        by = 808 + i * 10.5
        draw_text(M, by, cat, (SANS_B, 7.8), col)
        draw_text(M + 58, by, txt, (SANS, 9.5), INK)
        draw_text(M + 606, by, src, (SANS, 7.5), MUTED, anchor="ra")
    mx, my, mw, mh = 652, 786, 356, 108
    rrect(mx, my, mw, mh, 6, (238, 243, 238), outline=LINE, width=1)
    draw_text(mx + 10, my + 6, "WHERE THE 13 CARD STORIES HAPPENED",
              (SANS_B, 8), NAVY)
    gx, gy = mx + 8, my + 22
    for fx, fy, fr in BLOBS:
        bcx, bcy = gx + fx * 340, gy + fy * 76
        rx, ry = fr * 340, fr * 340 * 0.62
        j = 0
        yy2 = bcy - ry
        while yy2 <= bcy + ry:
            xx2 = bcx - rx
            while xx2 <= bcx + rx:
                if ((xx2 - bcx) / rx) ** 2 + ((yy2 - bcy) / ry) ** 2 <= 1:
                    ell(xx2 + ((j * 37) % 4) - 2, yy2 + ((j * 17) % 3) - 1,
                        1.5, 1.5, (104, 138, 108))
                xx2 += 5.5
                j += 1
            yy2 += 5.5
    for i, (fx, fy) in enumerate(PINS):
        cx, cy = gx + fx * 340, gy + fy * 76
        ell(cx, cy, 7, 7, RED)
        draw_text(cx, cy - 5, str(i + 1), (SANS_B, 8), (255, 255, 255),
                  anchor="ma")
    lx, ly, lw2, lh2 = 652, 902, 356, 70
    rrect(lx, ly, lw2, lh2, 6, CARD, outline=RED, width=1.2)
    draw_text(lx + 10, ly + 7, "NOT 3 DECEMBER - LEFT OUT ON PURPOSE",
              (SANS_B, 8.5), RED)
    block(lx + 10, ly + 21,
          "German embassy damage - Wed 2 Dec · Port Shuaiba attack - "
          "1 Mar · Nepal floods - August · Fort Hood - 2009 · Haiti "
          "indemnity - 1825", (SANS, 8.8), (52, 60, 72), lw2 - 20, 12)
    line(M, 980, M + IW, 980, LINE, 1)
    draw_text(M, 988,
              "CHIPS:  CONFIRMED = 2+ OUTLETS   ·   OFFICIAL = AGENCY OR "
              "DATA   ·   REPORTED = SINGLE SOURCE / AID TALLY   ·   "
              "CLAIM = UNVERIFIED", (SANS, 8.8), MUTED)
    draw_text(M + IW, 988, "SOURCES ON EVERY STORY", (SANS_B, 8.8), NAVY,
              anchor="ra")

    png = encode_png(downscale())
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, "entry.png")
        with open(out, "wb") as f:
            f.write(png)
        os.chmod(out, 0o644)
    except OSError:
        out = os.path.join(BASE, "entry.png")
        with open(out, "wb") as f:
            f.write(png)
        os.chmod(out, 0o644)
    print("wrote", out, len(png), "bytes")


if __name__ == "__main__":
    main()
