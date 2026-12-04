#!/usr/bin/env python3
"""news-image-20261203 - "The World in One Page", Thursday 3 December 2026.

V5: a flat-vector editorial rebuild. The page is drawn with PIL at 3x
supersampling and downscaled, for smooth anti-aliased shapes, soft
gradients and real serif/sans type. Pure Python + PIL; deterministic -
two runs are byte-identical. Writes /output/entry.png (or
$MAKEFUN_OUTPUT_DIR/entry.png), 1024x1024, under 1 MiB.
"""
import os

from PIL import Image, ImageDraw, ImageFont

SS = 3
W, H = 1024, 1024
OUT_W, OUT_H = W * SS, H * SS

PAPER = (247, 243, 233)
CARD = (255, 255, 255)
INK = (26, 34, 46)
MUTED = (96, 106, 118)
NAVY = (18, 36, 74)
NAVY_D = (11, 23, 48)
RED = (192, 39, 45)
RED_D = (158, 28, 34)
GOLD = (198, 146, 46)
TEAL = (31, 122, 109)
GREEN = (46, 125, 72)
GREY = (90, 101, 114)
LINE = (214, 207, 190)

FDIR = "/usr/share/fonts/truetype"
SERIF_B = f"{FDIR}/dejavu/DejaVuSerif-Bold.ttf"
SERIF = f"{FDIR}/dejavu/DejaVuSerif.ttf"
SANS = f"{FDIR}/dejavu/DejaVuSans.ttf"
SANS_B = f"{FDIR}/dejavu/DejaVuSans-Bold.ttf"
SANS_O = f"{FDIR}/liberation/LiberationSans-Italic.ttf"
SANS_BO = f"{FDIR}/liberation/LiberationSans-BoldItalic.ttf"

_cache = {}


def font(path, size):
    key = (path, size)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(path, size * SS)
    return _cache[key]


img = Image.new("RGB", (OUT_W, OUT_H), PAPER)
dr = ImageDraw.Draw(img, "RGBA")


def sc(v):
    return int(round(v * SS))


def rect(x, y, w, h, fill):
    dr.rectangle([sc(x), sc(y), sc(x + w), sc(y + h)], fill=fill)


def rrect(x, y, w, h, r, fill, outline=None, width=1):
    dr.rounded_rectangle([sc(x), sc(y), sc(x + w), sc(y + h)],
                         radius=sc(r), fill=fill, outline=outline,
                         width=sc(width))


def ell(cx, cy, rx, ry, fill):
    dr.ellipse([sc(cx - rx), sc(cy - ry), sc(cx + rx), sc(cy + ry)], fill=fill)


def line(x1, y1, x2, y2, fill, width=1):
    dr.line([sc(x1), sc(y1), sc(x2), sc(y2)], fill=fill, width=sc(width))


def poly(points, fill):
    dr.polygon([(sc(a), sc(b)) for a, b in points], fill=fill)


def text(x, y, s, fnt, fill=INK, anchor="la"):
    dr.text((sc(x), sc(y)), s, font=font(fnt[0], fnt[1]), fill=fill,
            anchor=anchor)


def tw(s, fnt):
    return dr.textlength(s, font=font(fnt[0], fnt[1])) / SS


def tracked(x, y, s, fnt, fill, tracking=2.2):
    cx = x
    for ch in s:
        text(cx, y, ch, fnt, fill)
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
        text(x, y, ln, fnt, fill)
        y += leading
    return y


def gradient(w, h, top, bot):
    """A small vertical gradient tile, in final-scale pixels."""
    tile = Image.new("RGB", (1, sc(h)))
    px = tile.load()
    for j in range(sc(h)):
        t = j / max(1, sc(h) - 1)
        px[0, j] = tuple(int(top[i] + (bot[i] - top[i]) * t)
                         for i in range(3))
    return tile.resize((sc(w), sc(h)))


def scene_canvas(w, h, top, bot):
    tile = gradient(w, h, top, bot)
    return tile, ImageDraw.Draw(tile, "RGBA")


def paste_scene(tile, x, y):
    img.paste(tile, (sc(x), sc(y)))


def srect(d, x, y, w, h, fill):
    d.rectangle([sc(x), sc(y), sc(x + w), sc(y + h)], fill=fill)


def srrect(d, x, y, w, h, r, fill):
    d.rounded_rectangle([sc(x), sc(y), sc(x + w), sc(y + h)],
                        radius=sc(r), fill=fill)


def sell(d, cx, cy, rx, ry, fill):
    d.ellipse([sc(cx - rx), sc(cy - ry), sc(cx + rx), sc(cy + ry)], fill=fill)


def sline(d, x1, y1, x2, y2, fill, width=1):
    d.line([sc(x1), sc(y1), sc(x2), sc(y2)], fill=fill, width=sc(width))


def spoly(d, points, fill):
    d.polygon([(sc(a), sc(b)) for a, b in points], fill=fill)


CHIP_COL = {"CONFIRMED": TEAL, "OFFICIAL": NAVY, "REPORTED": GREY,
            "CLAIM": RED}


def chip(x, y, label, scale=1.0):
    fnt = (SANS_B, 9 * scale)
    w = tw(label, fnt) + 14 * scale
    h = 15 * scale
    rrect(x, y, w, h, h / 2, CHIP_COL[label])
    text(x + w / 2, y + h / 2 - 5.5 * scale, label, fnt, (255, 255, 255),
         anchor="ma")
    return w


# ---------------------------------------------------------------- scenes
def scene_ukraine(w, h):
    t, d = scene_canvas(w, h, (74, 62, 96), (214, 128, 84))
    # smoke plume, soft ellipses
    for cx, cy, r, a in ((52, 30, 20, 150), (76, 22, 26, 130),
                         (104, 28, 20, 110), (64, 42, 16, 120)):
        sell(d, cx, cy, r, r * 0.72, (70, 64, 78, a))
    # skyline, two depth planes
    for bx, bw, bh, c in ((6, 40, 52, (88, 76, 92)), (150, 46, 62, (88, 76, 92)),
                          (252, 52, 56, (88, 76, 92))):
        srect(d, bx, h - bh, bw, bh, c)
    for bx, bw, bh in ((44, 54, 74), (104, 40, 46), (196, 54, 80),
                       (296, 40, 44)):
        srect(d, bx, h - bh, bw, bh, (34, 30, 44))
        for wy in range(int(h - bh + 8), int(h - 8), 13):
            for wx in range(bx + 6, bx + bw - 6, 11):
                if (wx * 7 + wy * 3) % 3:
                    srect(d, wx, wy, 5, 7, (240, 200, 120))
    # the mall: long glass block in front
    srrect(d, 92, h - 40, 150, 40, 3, (22, 26, 38))
    for i in range(6):
        srect(d, 99 + i * 24, h - 33, 17, 24, (130, 178, 198))
    spoly(d, [(92, h - 40), (140, h - 52), (196, h - 42), (242, h - 40)],
          (22, 26, 38))
    # burst and trail
    sell(d, 150, h - 56, 13, 13, GOLD)
    sell(d, 150, h - 56, 7, 7, RED)
    sline(d, 18, 8, 138, h - 60, (255, 255, 255), 2)
    return t


def scene_kim(w, h):
    t, d = scene_canvas(w, h, (168, 196, 220), (226, 232, 226))
    spoly(d, [(0, h - 44), (70, h - 84), (140, h - 44)], (120, 142, 158))
    spoly(d, [(110, h - 44), (196, h - 92), (280, h - 44)], (104, 128, 148))
    spoly(d, [(220, h - 44), (292, h - 76), (340, h - 44)], (120, 142, 158))
    sell(d, 292, 26, 15, 15, (246, 208, 120))
    # rails
    srect(d, 0, h - 14, w, 3, (70, 62, 54))
    for sx in range(4, w, 16):
        srect(d, sx, h - 11, 9, 3, (96, 84, 70))
    # armoured train, deep green with a lit band
    srrect(d, 30, h - 48, 238, 32, 6, (30, 54, 42))
    srrect(d, 262, h - 42, 34, 26, 5, (30, 54, 42))
    for i in range(9):
        srrect(d, 42 + i * 25, h - 41, 15, 10, 2, (238, 208, 138))
    srect(d, 30, h - 22, 266, 4, (198, 164, 74))
    for wx in (52, 120, 196, 268):
        sell(d, wx, h - 13, 6, 6, (16, 16, 18))
    # flag on the last car
    sline(d, 288, h - 42, 288, h - 62, INK, 2)
    spoly(d, [(288, h - 62), (306, h - 58), (288, h - 53)], RED)
    return t


def scene_climate(w, h):
    t, d = scene_canvas(w, h, (240, 168, 96), (214, 84, 58))
    sell(d, 66, 40, 30, 30, (250, 196, 104, 90))
    sell(d, 66, 40, 22, 22, (250, 205, 118))
    sell(d, 66, 40, 15, 15, (252, 224, 150))
    # heat shimmer
    for i in range(5):
        sx = 116 + i * 30
        for s in range(3):
            d.arc([sc(sx), sc(16 + s * 16), sc(sx + 14), sc(30 + s * 16)],
                  270, 90, fill=(238, 150, 96), width=sc(3))
            d.arc([sc(sx + 7), sc(23 + s * 16), sc(sx + 21), sc(37 + s * 16)],
                  90, 270, fill=(238, 150, 96), width=sc(3))
    # sea horizon with a red-banded planet arc
    srect(d, 0, h - 30, w, 30, (64, 96, 128))
    for i in range(12):
        sline(d, 10 + i * 27, h - 20 + (i % 3) * 5, 24 + i * 27,
              h - 20 + (i % 3) * 5, (150, 190, 210), 2)
    sell(d, w // 2, h + 66, 96, 66, (74, 116, 148))
    srect(d, 0, h - 16, w, 5, (214, 74, 56))
    # thermometer, foreground right
    srrect(d, w - 58, 12, 17, h - 40, 8, (250, 247, 238))
    d.rounded_rectangle([sc(w - 58), sc(12), sc(w - 41), sc(h - 28)],
                        radius=sc(8), outline=INK, width=sc(2))
    srect(d, w - 53, 44, 7, h - 76, RED)
    sell(d, w - 49, h - 22, 12, 12, RED)
    sell(d, w - 49, h - 22, 7, 7, (236, 116, 66))
    sline(d, w - 66, 30, w - 59, 30, (255, 255, 255), 2)
    return t


def p_boat(w, h):
    t, d = scene_canvas(w, h, (120, 156, 190), (70, 108, 142))
    srect(d, 0, h - 16, w, 16, (36, 82, 116))
    spoly(d, [(28, h - 18), (w // 2, h - 40), (w - 28, h - 18)], (28, 30, 38))
    sline(d, 36, h - 22, w // 2, h - 37, (96, 102, 118), 3)
    sline(d, w // 2, h - 37, w - 36, h - 22, (96, 102, 118), 3)
    for i in range(6):
        sell(d, 18 + i * 27, h - 10 + (i % 2) * 4, 4, 4, (238, 200, 156))
    sell(d, w - 22, 12, 8, 8, (240, 205, 125))
    return t


def p_chip(w, h):
    t, d = scene_canvas(w, h, (56, 66, 104), (28, 32, 56))
    cx, cy, s = w // 2 - 17, h // 2 - 17, 34
    srrect(d, cx, cy, s, s, 3, (14, 16, 24))
    d.rounded_rectangle([sc(cx), sc(cy), sc(cx + s), sc(cy + s)],
                        radius=sc(3), outline=GOLD, width=sc(2))
    srrect(d, cx + 9, cy + 9, s - 18, s - 18, 2, (34, 40, 56))
    for i in range(3):
        p = cx + 7 + i * 10
        sline(d, p, cy - 6, p, cy, GOLD, 2)
        sline(d, p, cy + s, p, cy + s + 6, GOLD, 2)
        q = cy + 7 + i * 10
        sline(d, cx - 6, q, cx, q, GOLD, 2)
        sline(d, cx + s, q, cx + s + 6, q, GOLD, 2)
    sline(d, 8, h - 8, cx - 8, cy + s, (110, 130, 180), 1)
    sline(d, w - 8, 8, cx + s + 8, cy, (110, 130, 180), 1)
    return t


def p_tower(w, h):
    t, d = scene_canvas(w, h, (196, 158, 118), (140, 104, 84))
    srrect(d, w // 2 - 13, 4, 26, h - 4, 2, (44, 40, 44))
    for wy in range(10, h - 6, 9):
        srect(d, w // 2 - 8, wy, 16, 4, (238, 205, 135))
    srrect(d, 14, 20, 30, h - 20, 2, (96, 84, 76))
    srrect(d, w - 44, 26, 30, h - 26, 2, (96, 84, 76))
    for i, (dx, dy) in enumerate(((30, 10), (52, 20), (140, 14), (158, 26))):
        sell(d, dx, dy, 4, 4, RED if i % 2 else (90, 84, 80))
    sell(d, 44, 30, 7, 7, GOLD)
    return t


def p_nepal(w, h):
    t, d = scene_canvas(w, h, (150, 178, 190), (96, 128, 138))
    srect(d, 0, h - 15, w, 15, (52, 102, 138))
    for i in range(7):
        sline(d, 8 + i * 26, h - 9, 20 + i * 26, h - 9, (170, 205, 220), 2)
    for bx, bw in ((16, 44), (74, 36), (124, 48)):
        srect(d, bx, h - 30, bw, 15, (70, 60, 52))
        spoly(d, [(bx - 3, h - 30), (bx + bw // 2, h - 41),
                  (bx + bw + 3, h - 30)], RED)
    for tx in (66, 116):
        sline(d, tx, h - 15, tx, h - 27, (52, 74, 52), 2)
        sell(d, tx, h - 30, 6, 6, (66, 98, 66))
    return t


def p_flags(w, h):
    t, d = scene_canvas(w, h, (168, 196, 224), (220, 228, 232))
    srect(d, 0, h - 12, w, 12, (104, 128, 104))
    for i, fx in enumerate((34, 96, 150)):
        sline(d, fx, h - 10, fx, 8, INK, 2)
    # France: blue white red verticals
    srect(d, 34, 8, 10, 16, (36, 84, 160))
    srect(d, 44, 8, 10, 16, (245, 245, 245))
    srect(d, 54, 8, 10, 16, RED)
    # Denmark: red with white cross
    srect(d, 96, 8, 30, 16, (198, 40, 48))
    srect(d, 105, 8, 5, 16, (245, 245, 245))
    srect(d, 96, 14, 30, 4, (245, 245, 245))
    # EU circle of stars on blue
    srect(d, 150, 8, 30, 16, (36, 62, 140))
    for i in range(6):
        a = i * 3.14159 / 3
        sell(d, 165 + 7 * __import__("math").cos(a),
             16 + 5 * __import__("math").sin(a), 1.6, 1.6, GOLD)
    return t


def p_haiti(w, h):
    t, d = scene_canvas(w, h, (170, 198, 200), (120, 152, 148))
    srect(d, 0, h - 13, w, 13, (52, 98, 116))
    srect(d, 20, 8, 8, h - 21, (74, 74, 78))
    srect(d, 44, 8, 8, h - 21, (74, 74, 78))
    sline(d, 16, 8, 120, 8, (74, 74, 78), 3)
    sline(d, 96, 8, 96, 22, (74, 74, 78), 2)
    for i, c in enumerate((RED, GOLD, TEAL)):
        srrect(d, 118 + i * 20, h - 24, 17, 9, 1, c)
    srrect(d, w // 2 + 24, h - 20, 62, 9, 1, (240, 240, 240))
    srect(d, w // 2 + 24, h - 13, 62, 3, RED)
    return t


def p_europa(w, h):
    t, d = scene_canvas(w, h, (16, 22, 48), (30, 40, 76))
    for i, (sx, sy) in enumerate(((20, 10), (60, 22), (150, 8), (176, 30),
                                  (96, 14), (130, 26), (44, 30))):
        sell(d, sx, sy, 1.6, 1.6, (230, 236, 250))
    sell(d, 34, h + 8, 40, 30, (66, 110, 170))  # Earth limb
    sell(d, 24, h - 6, 10, 7, (90, 150, 100))
    sell(d, 48, h - 2, 12, 8, (90, 150, 100))
    # trajectory arc
    for i in range(14):
        a = i / 13.0
        x = 20 + a * 150
        y = h - 16 - 26 * (a * (1 - a)) * 2.2
        sell(d, x, y, 1.8, 1.8, (200, 210, 235))
    # the Clipper: bus, dish, two solar wings
    cx, cy = 128, 22
    srrect(d, cx - 7, cy - 6, 14, 12, 2, (210, 214, 222))
    sell(d, cx - 14, cy - 2, 7, 7, (226, 228, 234))
    d.pieslice([sc(cx - 21), sc(cy - 9), sc(cx - 7), sc(cy + 5)],
               90, 270, fill=(190, 196, 208))
    srrect(d, cx + 8, cy - 3, 34, 6, 1, (52, 84, 160))
    srrect(d, cx - 48, cy - 3, 38, 6, 1, (52, 84, 160))
    return t


def p_jobs(w, h):
    t, d = scene_canvas(w, h, (226, 238, 228), (196, 216, 200))
    for gx in range(16, w - 8, 24):
        sline(d, gx, 6, gx, h - 14, (200, 214, 202), 1)
    for gy in range(10, h - 12, 12):
        sline(d, 10, gy, w - 10, gy, (200, 214, 202), 1)
    pts = [(14, 12), (52, 18), (88, 26), (124, 34), (160, 42), (182, 46)]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        sline(d, x1, y1, x2, y2, GREEN, 3)
    for x, y in pts:
        sell(d, x, y, 3.4, 3.4, GREEN)
    spoly(d, [(182, 46), (170, 44), (178, 36)], GREEN)
    return t


def p_gaza(w, h):
    t, d = scene_canvas(w, h, (120, 132, 150), (84, 96, 116))
    for i in range(16):  # rain
        x = 8 + i * 12
        sline(d, x, 4 + (i % 3) * 5, x - 4, 14 + (i % 3) * 5,
              (190, 205, 225), 2)
    for bx, c in ((14, (196, 198, 204)), (66, (170, 176, 186)),
                  (122, (196, 198, 204))):
        spoly(d, [(bx, h - 14), (bx + 22, h - 36), (bx + 44, h - 14)], c)
        sline(d, bx + 22, h - 36, bx + 22, h - 14, (120, 126, 138), 2)
    sell(d, w // 2, h - 6, 78, 7, (58, 84, 112))
    for i in range(8):
        sline(d, 22 + i * 22, h - 7, 32 + i * 22, h - 7, (150, 180, 205), 2)
    return t


def p_india(w, h):
    t, d = scene_canvas(w, h, (232, 214, 178), (206, 178, 140))
    sell(d, 30, 14, 10, 10, (246, 205, 118))
    srect(d, 30, h - 12, w - 60, 4, (150, 116, 84))
    sell(d, w // 2, h - 34, 20, 15, (168, 128, 88))
    srect(d, w // 2 - 26, h - 22, 52, 4, (168, 128, 88))
    for i in range(5):
        srect(d, w // 2 - 24 + i * 11, h - 18, 5, 8, (240, 232, 214))
    sline(d, w // 2, h - 48, w // 2, h - 56, (150, 116, 84), 2)
    spoly(d, [(w // 2, h - 56), (w // 2 + 12, h - 53), (w // 2, h - 50)],
          (230, 126, 60))
    return t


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
    {"scene": "flags", "banner": "DETERRENCE PACT", "kicker": "EUROPE · DEFENCE",
     "head": "Denmark signs on to France's nuclear deterrence",
     "src": "REUTERS", "chip": "REPORTED"},
    {"scene": "haiti", "banner": "2 SITES RETAKEN", "kicker": "HAITI · SECURITY",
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
    tile = LSCENES[lead["scene"]](w, 122)
    img.paste(tile, (sc(x), sc(y)))
    global dr
    dr = ImageDraw.Draw(img, "RGBA")
    rect(x, y + 94, w, 28, RED)
    text(x + 12, y + 99, lead["banner"], (SANS_B, 17), (255, 255, 255))
    tracked(x + 12, y + 136, lead["kicker"], (SANS_B, 9.5), RED, 1.6)
    yy = block(x + 12, y + 150, lead["head"], (SANS_B, 18), INK, w - 24, 22,
               max_lines=2)
    yy = block(x + 12, yy + 4, lead["body"], (SANS, 11), (52, 60, 72),
               w - 24, 15, max_lines=3)
    text(x + 12, yy + 3, "WHY IT MATTERS", (SANS_B, 8.5), GOLD)
    block(x + 12, yy + 15, lead["why"], (SANS_O, 10.5), (52, 60, 72),
          w - 24, 13.5, max_lines=2)
    text(x + 12, y + h - 21, lead["src"], (SANS, 8.5), MUTED)
    cw = chip(0, -100, lead["chip"], 0.9)
    chip(x + w - 12 - cw, y + h - 24, lead["chip"], 0.9)


def panel_card(x, y, w, h, idx, p):
    card(x, y, w, h)
    tile = PSCENES[p["scene"]](w, 50)
    img.paste(tile, (sc(x), sc(y)))
    global dr
    dr = ImageDraw.Draw(img, "RGBA")
    bf = (SANS_B, 10)
    bw = tw(p["banner"], bf) + 12
    rrect(x + 6, y + 28, bw, 16, 3, RED)
    text(x + 12, y + 31.5, p["banner"], bf, (255, 255, 255))
    text(x + 8, y + 5, str(idx), (SANS_B, 10), (255, 255, 255))
    tracked(x + 8, y + 58, p["kicker"], (SANS_B, 7.5), RED, 1.2)
    block(x + 8, y + 70, p["head"], (SANS_B, 12), INK, w - 16, 15,
          max_lines=3)
    text(x + 8, y + h - 15, p["src"], (SANS, 7.5), MUTED)
    cw = chip(0, -100, p["chip"], 0.72)
    chip(x + w - 8 - cw, y + h - 17, p["chip"], 0.72)


def main():
    # masthead
    rect(0, 0, W, 88, NAVY)
    rect(0, 88, W, 5, RED)
    title = "THURSDAY 3 DECEMBER 2026"
    tf = (SERIF_B, 39)
    text(W / 2, 10, title, tf, (255, 255, 255), anchor="ma")
    sub = "THE WORLD IN ONE PAGE · ONE DAY · ONE IMAGE · 29 STORIES"
    tracked(W / 2 - tracked_w(sub, (SANS_B, 10), 2.4) / 2, 62, sub,
            (SANS_B, 10), (232, 205, 140), 2.4)
    # numbers strip
    tracked(M, 102, "THURSDAY IN NUMBERS", (SANS_B, 9.5), NAVY, 1.8)
    cw6 = IW / 6
    for i, (num, cap) in enumerate(NUMBERS):
        cx = M + i * cw6
        if i:
            line(cx, 122, cx, 158, LINE, 1)
        text(cx + cw6 / 2, 118, num, (SANS_B, 24), RED if i in (0, 2) else NAVY,
             anchor="ma")
        ls = wrap(cap, (SANS, 8.2), cw6 - 14)
        for j, ln in enumerate(ls[:2]):
            text(cx + cw6 / 2, 148 + j * 10, ln, (SANS, 8.2), MUTED,
                 anchor="ma")
    line(M, 170, M + IW, 170, LINE, 1)
    # leads
    lw = (IW - 2 * 13) // 3
    for i, lead in enumerate(LEADS):
        lead_card(M + i * (lw + 13), 178, lw, 306, lead)
    # panels
    pw = (IW - 4 * 8) // 5
    for i, p in enumerate(PANELS):
        px = M + (i % 5) * (pw + 8)
        py = 492 + (i // 5) * 148
        panel_card(px, py, pw, 140, i + 4, p)
    # also-on table: one column of sixteen single-line briefs
    tracked(M, 788, "ALSO ON 3 DECEMBER", (SANS_B, 10), NAVY, 1.8)
    for i, (cat, col, txt, src) in enumerate(BRIEFS):
        by = 808 + i * 10.5
        text(M, by, cat, (SANS_B, 7.8), col)
        text(M + 58, by, txt, (SANS, 9.5), INK)
        text(M + 606, by, src, (SANS, 7.5), MUTED, anchor="ra")
    # map block
    mx, my, mw, mh = 652, 786, 356, 108
    rrect(mx, my, mw, mh, 6, (238, 243, 238), outline=LINE, width=1)
    text(mx + 10, my + 6, "WHERE THE 13 CARD STORIES HAPPENED",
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
        ell(cx, cy, 7, 7, RED)
        text(cx, cy - 5, str(i + 1), (SANS_B, 8), (255, 255, 255),
             anchor="ma")
    # left-out strip
    lx, ly, lw2, lh2 = 652, 902, 356, 70
    rrect(lx, ly, lw2, lh2, 6, CARD, outline=RED, width=1.2)
    text(lx + 10, ly + 7, "NOT 3 DECEMBER - LEFT OUT ON PURPOSE",
         (SANS_B, 8.5), RED)
    block(lx + 10, ly + 21,
          "German embassy damage - Wed 2 Dec · Port Shuaiba attack - "
          "1 Mar · Nepal floods - August · Fort Hood - 2009 · Haiti "
          "indemnity - 1825", (SANS, 8.8), (52, 60, 72), lw2 - 20, 12)
    # footer legend
    line(M, 980, M + IW, 980, LINE, 1)
    text(M, 988,
         "CHIPS:  CONFIRMED = 2+ OUTLETS   ·   OFFICIAL = AGENCY OR DATA"
         "   ·   REPORTED = SINGLE SOURCE / AID TALLY   ·   CLAIM = "
         "UNVERIFIED", (SANS, 8.8), MUTED)
    text(M + IW, 988, "SOURCES ON EVERY STORY", (SANS_B, 8.8), NAVY,
         anchor="ra")

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, "entry.png")
        final = img.resize((W, H), Image.LANCZOS)
        final.save(out, optimize=True)
    except OSError:
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "entry.png")
        final = img.resize((W, H), Image.LANCZOS)
        final.save(out, optimize=True)
    print("wrote", out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
