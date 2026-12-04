#!/usr/bin/env python3
"""news-image-20261203 entry.

Draws one 1024x1024 newspaper front page summing up Thursday
3 December 2026's world news, and writes it to /output/entry.png
(or ./entry.png when run locally). Pure Python standard library,
no network, fully deterministic: the same bytes on every run.
"""

import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- palette
PAPER = (244, 238, 222)
PAPER_DK = (232, 222, 196)
INK = (26, 30, 44)
NAVY = (18, 34, 74)
NAVY_LT = (44, 74, 128)
RED = (178, 32, 36)
GOLD = (198, 148, 52)
TEAL = (36, 110, 110)
SKY = (168, 198, 224)
SKY_DK = (96, 132, 178)
SAND = (216, 188, 138)
GREY = (110, 112, 118)
WHITE = (250, 248, 240)
BLACK = (12, 12, 16)

PX = bytearray(W * H * 3)
CLIP = None  # (x, y, w, h) while a panel scene is drawing


def set_px(x, y, c):
    if CLIP is not None:
        cx, cy, cw, ch = CLIP
        if not (cx <= x < cx + cw and cy <= y < cy + ch):
            return
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        PX[i] = c[0]
        PX[i + 1] = c[1]
        PX[i + 2] = c[2]


def rect(x, y, w, h, c):
    if CLIP is not None:
        cx, cy, cw, ch = CLIP
        x2, y2 = min(x + w, cx + cw), min(y + h, cy + ch)
        x, y = max(x, cx), max(y, cy)
        w, h = x2 - x, y2 - y
        if w <= 0 or h <= 0:
            return
    for yy in range(y, y + h):
        base = yy * W
        for xx in range(x, x + w):
            if 0 <= xx < W and 0 <= yy < H:
                i = (base + xx) * 3
                PX[i] = c[0]
                PX[i + 1] = c[1]
                PX[i + 2] = c[2]


def rect_outline(x, y, w, h, c, t=2):
    rect(x, y, w, t, c)
    rect(x, y + h - t, w, t, c)
    rect(x, y, t, h, c)
    rect(x + w - t, y, t, h, c)


def line(x0, y0, x1, y1, c, t=1):
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for s in range(steps + 1):
        x = x0 + (x1 - x0) * s // steps
        y = y0 + (y1 - y0) * s // steps
        rect(x, y, t, t, c)


def circle(cx, cy, r, c):
    for yy in range(cy - r, cy + r + 1):
        for xx in range(cx - r, cx + r + 1):
            if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                set_px(xx, yy, c)


def dots(x, y, w, h, c, gap=6, r=1, phase=0):
    """Halftone dot field: the series' dot-shade texture."""
    yy = y
    row = 0
    while yy < y + h:
        xx = x + ((phase + row * 3) % gap)
        while xx < x + w:
            circle(xx, yy, r, c)
            xx += gap
        yy += gap
        row += 1


def blend(c1, c2, f):
    return (int(c1[0] + (c2[0] - c1[0]) * f),
            int(c1[1] + (c2[1] - c1[1]) * f),
            int(c1[2] + (c2[2] - c1[2]) * f))


def vgrad(x, y, w, h, top, bot):
    for i in range(h):
        rect(x, y + i, w, 1, blend(top, bot, i / max(h - 1, 1)))


# ------------------------------------------------------------------- font
# 5x7 bitmap font, rows top to bottom, bits left to right.
FONT = {
    "A": (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "B": (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    "C": (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    "D": (0x1C, 0x12, 0x11, 0x11, 0x11, 0x12, 0x1C),
    "E": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    "F": (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    "G": (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
    "H": (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    "I": (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "J": (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
    "K": (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    "L": (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    "M": (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    "N": (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    "O": (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "P": (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    "Q": (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    "R": (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    "S": (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    "T": (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    "U": (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    "V": (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    "W": (0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11),
    "X": (0x11, 0x0A, 0x04, 0x04, 0x04, 0x0A, 0x11),
    "Y": (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
    "Z": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    "0": (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    "1": (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    "2": (0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F),
    "3": (0x0E, 0x11, 0x01, 0x06, 0x01, 0x11, 0x0E),
    "4": (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    "5": (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    "6": (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    "7": (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    "8": (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    "9": (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
    " ": (0, 0, 0, 0, 0, 0, 0),
    ".": (0, 0, 0, 0, 0, 0x0C, 0x0C),
    ",": (0, 0, 0, 0, 0x0C, 0x04, 0x08),
    ":": (0, 0x0C, 0x0C, 0, 0x0C, 0x0C, 0),
    ";": (0, 0x0C, 0x0C, 0, 0x0C, 0x04, 0x08),
    "'": (0x04, 0x04, 0x08, 0, 0, 0, 0),
    "-": (0, 0, 0, 0x1F, 0, 0, 0),
    "+": (0, 0x04, 0x04, 0x1F, 0x04, 0x04, 0),
    "/": (0x01, 0x01, 0x02, 0x04, 0x08, 0x10, 0x10),
    "(": (0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02),
    ")": (0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08),
    "$": (0x04, 0x0F, 0x14, 0x0E, 0x05, 0x1E, 0x04),
    "%": (0x18, 0x19, 0x02, 0x04, 0x08, 0x13, 0x03),
    "!": (0x04, 0x04, 0x04, 0x04, 0x04, 0, 0x04),
    "?": (0x0E, 0x11, 0x01, 0x02, 0x04, 0, 0x04),
    "&": (0x0C, 0x12, 0x14, 0x08, 0x15, 0x12, 0x0D),
    "=": (0, 0, 0x1F, 0, 0x1F, 0, 0),
    ">": (0x08, 0x04, 0x02, 0x01, 0x02, 0x04, 0x08),
    "*": (0, 0x04, 0x15, 0x0E, 0x15, 0x04, 0),
}


def text_w(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(x, y, s, scale, c):
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[" "])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits & (0x10 >> col):
                    rect(cx + col * scale, y + row * scale, scale, scale, c)
        cx += 6 * scale
    return cx


def draw_text_c(x, y, w, s, scale, c):
    return draw_text(x + max(0, (w - text_w(s, scale)) // 2), y, s, scale, c)


def wrap(s, scale, max_w):
    words = s.split()
    lines = []
    cur = ""
    for wd in words:
        trial = (cur + " " + wd).strip()
        if text_w(trial, scale) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def draw_block(x, y, s, scale, c, max_w, leading=3):
    yy = y
    for ln in wrap(s, scale, max_w):
        draw_text(x, yy, ln, scale, c)
        yy += 7 * scale + leading
    return yy


# ----------------------------------------------------------------- scenes
# Each scene is a small layered poster: sky, mid-ground silhouette,
# foreground shapes, and a dusting of dot-shade so the whole page
# speaks one visual language.

def scene_base(x, y, w, h, top, bot):
    vgrad(x, y, w, h, top, bot)
    dots(x + 3, y + 3, w - 6, h - 6, blend(bot, WHITE, 0.35), gap=9, r=1)
    # second, finer dot-shade pass: the page's print grain
    dots(x + 5, y + 5, w - 10, h - 10, blend(top, WHITE, 0.22), gap=6, r=1,
         phase=3)
    # horizon glow band, a third tone plane behind every scene
    rect(x, y + h * 2 // 3, w, 2, blend(bot, WHITE, 0.18))


def building(x, y, w, h, c, lit=NAVY_LT):
    rect(x, y, w, h, c)
    for wy in range(y + 6, y + h - 4, 11):
        for wx in range(x + 4, x + w - 4, 9):
            if (wx * 7 + wy * 13) % 3 != 0:
                rect(wx, wy, 4, 5, lit)


def scene_kyiv(x, y, w, h):
    scene_base(x, y, w, h, (120, 92, 96), (58, 48, 62))
    circle(x + w - 42, y + 26, 13, (226, 170, 120))
    circle(x + w - 42, y + 26, 20, (226, 170, 120))
    # back row of blocks, a lighter depth plane
    building(x + 30, y + h - 88, 36, 88, (52, 48, 62), lit=(86, 84, 102))
    building(x + w - 110, y + h - 82, 40, 82, (52, 48, 62),
             lit=(86, 84, 102))
    building(x + 8, y + h - 74, 44, 74, (16, 16, 26))
    building(x + 58, y + h - 58, 34, 58, (24, 22, 36))
    building(x + w - 62, y + h - 66, 50, 66, (16, 16, 26))
    # shopping centre, glass front, broken roof line
    rect(x + 96, y + h - 46, w - 190, 46, (12, 14, 24))
    for i in range(6):
        rect(x + 102 + i * 22, y + h - 40, 15, 30, (120, 168, 190))
        rect(x + 102 + i * 22, y + h - 40, 15, 4, (190, 216, 228))
    line(x + 96, y + h - 46, x + 150, y + h - 62, RED, 3)
    line(x + 150, y + h - 62, x + 196, y + h - 48, RED, 3)
    # smoke plume over the mall, dot-shaded in three greys
    for cx, cy, r, c in ((168, 26, 12, (96, 90, 100)),
                         (188, 18, 15, (120, 112, 120)),
                         (214, 22, 11, (146, 138, 144)),
                         (150, 34, 9, (78, 74, 84))):
        circle(x + cx, y + cy, r, c)
        dots(x + cx - r, y + cy - r, r * 2, r * 2, blend(c, WHITE, 0.3),
             gap=5, r=1)
    # missile trail and burst
    line(x + 30, y + 12, x + 118, y + 62, WHITE, 2)
    line(x + 38, y + 10, x + 122, y + 60, (200, 200, 208), 1)
    circle(x + 122, y + 66, 11, GOLD)
    circle(x + 122, y + 66, 6, RED)
    circle(x + 122, y + 66, 3, WHITE)
    # crowd of onlookers along the street, heads as dots
    dots(x + 6, y + h - 16, w - 12, 10, (16, 16, 22), gap=5, r=1)
    dots(x + 10, y + h - 10, w - 20, 6, (44, 42, 54), gap=7, r=1, phase=2)


def scene_hormuz(x, y, w, h):
    scene_base(x, y, w, h, (104, 132, 164), (44, 74, 110))
    # distant escort ship on the horizon, a far depth plane
    rect(x + w - 120, y + h - 62, 52, 6, (70, 84, 104))
    rect(x + w - 100, y + h - 70, 12, 8, (70, 84, 104))
    # sea
    rect(x, y + h - 52, w, 52, (30, 74, 110))
    dots(x + 4, y + h - 48, w - 8, 40, (90, 150, 190), gap=8, r=1)
    dots(x + 6, y + h - 44, w - 12, 34, (140, 190, 216), gap=11, r=1,
         phase=4)
    # tanker silhouette, three-tone, heavier in the foreground
    rect(x + 26, y + h - 82, w - 70, 24, (10, 12, 20))
    rect(x + 26, y + h - 88, w - 70, 7, (52, 56, 72))
    rect(x + w - 96, y + h - 104, 26, 22, (22, 24, 34))
    rect(x + w - 90, y + h - 100, 14, 5, (120, 150, 170))
    rect(x + 44, y + h - 92, 60, 8, (70, 74, 92))
    for i in range(7):  # deck tanks catching the light
        rect(x + 120 + i * 18, y + h - 90, 11, 6, (88, 92, 110))
    # layered flame at the bow: red core, gold mid, pale heart
    circle(x + 44, y + h - 94, 13, RED)
    circle(x + 38, y + h - 100, 9, (232, 110, 40))
    circle(x + 34, y + h - 104, 6, GOLD)
    # smoke column in three dot-shaded greys, kept inside the frame
    for cx, cy, r, c in ((24, 22, 12, (70, 70, 78)),
                         (40, 13, 14, (96, 96, 104)),
                         (62, 16, 10, (124, 124, 132)),
                         (16, 36, 9, (56, 56, 64))):
        circle(x + cx, y + cy, r, c)
        dots(x + cx - r, y + cy - r, r * 2, r * 2, blend(c, WHITE, 0.3),
             gap=5, r=1)
    # wake trailing the stern
    for i in range(5):
        line(x + 30 + i * 4, y + h - 56, x + 12 - i * 2, y + h - 50 + i * 2,
             (170, 205, 225), 2)
    # mine in the foreground water
    circle(x + w - 44, y + h - 26, 10, BLACK)
    for dx, dy in ((-12, 0), (12, 0), (0, -12), (0, 10), (-9, -9), (9, -9)):
        line(x + w - 44, y + h - 26, x + w - 44 + dx, y + h - 26 + dy, BLACK, 2)
    circle(x + w - 47, y + h - 29, 3, (90, 96, 110))
    # headland, two ridges
    line(x, y + h - 52, x + 60, y + h - 84, (60, 66, 60), 4)
    line(x + 60, y + h - 84, x + 130, y + h - 52, (60, 66, 60), 4)
    line(x, y + h - 52, x + 44, y + h - 72, (84, 92, 80), 3)
    line(x + 44, y + h - 72, x + 96, y + h - 52, (84, 92, 80), 3)


def scene_chip(x, y, w, h):
    scene_base(x, y, w, h, (52, 60, 96), (26, 30, 52))
    # capitol-like dome behind
    rect(x + w // 2 - 56, y + h - 66, 112, 30, (24, 28, 46))
    circle(x + w // 2, y + h - 62, 30, (24, 28, 46))
    rect(x + w // 2 - 3, y + h - 108, 6, 18, (24, 28, 46))
    # the chip, front and centre
    cx, cy, s = x + w // 2 - 44, y + 26, 88
    rect(cx, cy, s, s, (16, 18, 26))
    rect_outline(cx, cy, s, s, GOLD, 3)
    rect(cx + 22, cy + 22, s - 44, s - 44, (30, 34, 48))
    rect_outline(cx + 22, cy + 22, s - 44, s - 44, GOLD, 2)
    for i in range(5):
        p = cx + 10 + i * 17
        line(p, cy - 10, p, cy, GOLD, 3)
        line(p, cy + s, p, cy + s + 10, GOLD, 3)
        line(cx - 10, p - cy + cy + 10 + i * 0, cx, p, GOLD, 3)
    for i in range(5):
        p = cy + 10 + i * 17
        line(cx - 10, p, cx, p, GOLD, 3)
        line(cx + s, p, cx + s + 10, p, GOLD, 3)
    # circuit traces running off the chip to the panel edges
    for i, yy in enumerate((y + 30, y + 52, y + 74)):
        line(x + 6, yy, cx - 14, yy + (i - 1) * 8, (96, 116, 168), 2)
        circle(x + 8, yy, 3, GOLD)
        line(cx + s + 14, yy + (i - 1) * 8, x + w - 8, yy, (96, 116, 168), 2)
        circle(x + w - 10, yy, 3, GOLD)
    # etched inner pattern on the die
    for i in range(3):
        rect(cx + 30 + i * 10, cy + 28, 5, s - 56, (52, 60, 84))
    dots(x + 6, y + 6, w - 12, 20, (90, 100, 140), gap=7, r=1)
    dots(x + 6, y + h - 22, w - 12, 14, (90, 100, 140), gap=6, r=1, phase=2)


def scene_tower(x, y, w, h):
    scene_base(x, y, w, h, (150, 120, 96), (84, 66, 58))
    building(x + 10, y + h - 70, 30, 70, (52, 46, 44))
    building(x + w - 42, y + h - 58, 30, 58, (52, 46, 44))
    building(x + w // 2 - 17, y + 18, 34, h - 18, (38, 34, 36))
    for wy in range(y + 26, y + h - 8, 10):
        rect(x + w // 2 - 11, wy, 22, 5, (190, 170, 120))
    # debris arc
    for i in range(9):
        circle(x + 26 + i * 12, y + 20 + (i * i) // 3, 3, RED if i % 3 == 0 else GREY)
    line(x + 8, y + 8, x + 40, y + 26, WHITE, 2)


def scene_naval(x, y, w, h):
    scene_base(x, y, w, h, (110, 130, 160), (52, 76, 108))
    rect(x, y + h - 34, w, 34, (30, 70, 104))
    dots(x + 4, y + h - 30, w - 8, 24, (96, 152, 188), gap=8, r=1)
    rect(x + 18, y + h - 52, w - 60, 14, (26, 28, 40))
    rect(x + 30, y + h - 66, 20, 14, (26, 28, 40))
    rect(x + w - 60, y + h - 62, 14, 24, (26, 28, 40))
    line(x + w - 53, y + h - 62, x + w - 53, y + h - 84, (26, 28, 40), 3)
    circle(x + w - 30, y + 22, 10, (224, 168, 116))
    for i in range(5):
        circle(x + 60 + i * 22, y + 16 + (i % 2) * 7, 3, WHITE)


def scene_river(x, y, w, h):
    scene_base(x, y, w, h, (128, 150, 140), (70, 96, 84))
    # flooded valley: water over fields, rooftops above it
    rect(x, y + h - 56, w, 56, (66, 110, 118))
    dots(x + 4, y + h - 52, w - 8, 44, (130, 178, 190), gap=8, r=1)
    for bx, bw in ((16, 40), (76, 34), (w - 58, 44)):
        rect(x + bx, y + h - 66, bw, 12, (44, 40, 36))
        line(x + bx - 3, y + h - 66, x + bx + bw // 2, y + h - 78, RED, 3)
        line(x + bx + bw // 2, y + h - 78, x + bx + bw + 3, y + h - 66, RED, 3)
    # hills
    line(x, y + h - 56, x + 70, y + h - 96, (58, 84, 66), 4)
    line(x + 70, y + h - 96, x + 150, y + h - 56, (58, 84, 66), 4)
    line(x + w - 120, y + h - 56, x + w - 50, y + h - 88, (58, 84, 66), 4)
    line(x + w - 50, y + h - 88, x + w, y + h - 56, (58, 84, 66), 4)


def scene_flags(x, y, w, h):
    scene_base(x, y, w, h, SKY, SKY_DK)
    rect(x, y + h - 26, w, 26, (70, 88, 66))
    for i, c in enumerate((RED, WHITE, NAVY_LT, GOLD, TEAL)):
        fx = x + 16 + i * (w - 40) // 4
        line(fx, y + h - 26, fx, y + 22, INK, 2)
        rect(fx, y + 22, 22, 14, c)
    circle(x + w - 30, y + 24, 11, (232, 196, 110))


def scene_embassy(x, y, w, h):
    scene_base(x, y, w, h, (140, 148, 168), (84, 90, 112))
    building(x + 18, y + h - 76, w - 36, 76, (52, 54, 66))
    rect(x + 18, y + h - 84, w - 36, 8, GOLD)
    for wy in range(y + h - 66, y + h - 10, 13):
        for wx in range(x + 28, x + w - 30, 16):
            rect(wx, wy, 8, 7, (196, 206, 224))
    line(x + 30, y + 14, x + 74, y + 44, WHITE, 2)
    circle(x + 78, y + 48, 6, RED)


def scene_port(x, y, w, h):
    scene_base(x, y, w, h, (150, 160, 150), (86, 100, 88))
    rect(x, y + h - 40, w, 40, (44, 84, 96))
    dots(x + 4, y + h - 36, w - 8, 28, (120, 170, 178), gap=8, r=1)
    # power plant: cooling towers and a pylon
    rect(x + 16, y + h - 84, 22, 44, (60, 60, 62))
    rect(x + 44, y + h - 84, 22, 44, (60, 60, 62))
    rect(x + 12, y + h - 90, 30, 7, (60, 60, 62))
    rect(x + 40, y + h - 90, 30, 7, (60, 60, 62))
    line(x + w - 44, y + h - 40, x + w - 44, y + 20, INK, 3)
    line(x + w - 64, y + 44, x + w - 24, y + 44, INK, 2)
    line(x + w - 64, y + 44, x + w - 44, y + h - 40, INK, 2)
    line(x + w - 24, y + 44, x + w - 44, y + h - 40, INK, 2)
    # coast guard cutter
    rect(x + w // 2 - 30, y + h - 48, 62, 9, WHITE)
    rect(x + w // 2 - 30, y + h - 41, 62, 3, RED)
    rect(x + w // 2 + 2, y + h - 58, 12, 10, WHITE)


def scene_guesthouse(x, y, w, h):
    scene_base(x, y, w, h, (52, 56, 84), (28, 30, 48))
    # night: stars as dots, a low compound, a drone above
    dots(x + 4, y + 4, w - 8, 34, (200, 208, 230), gap=11, r=1)
    rect(x + 18, y + h - 58, w - 36, 34, (40, 40, 52))
    rect(x + 18, y + h - 64, w - 36, 6, (58, 58, 74))
    rect(x + 34, y + h - 48, 14, 16, (226, 190, 110))
    rect(x + w - 52, y + h - 48, 14, 16, (226, 190, 110))
    circle(x + w // 2, y + h - 62, 6, RED)  # hole in the roof
    dx, dy = x + w - 52, y + 22
    rect(dx - 12, dy - 3, 24, 6, BLACK)
    circle(dx - 16, dy, 4, BLACK)
    circle(dx + 16, dy, 4, BLACK)
    circle(dx, dy + 6, 3, RED)


def scene_parliament(x, y, w, h):
    scene_base(x, y, w, h, (168, 178, 150), (104, 116, 88))
    rect(x, y + h - 24, w, 24, (86, 96, 70))
    # chamber benches in an arc of rows
    for r in range(3):
        yy = y + h - 62 + r * 12
        rect(x + 18 + r * 8, yy, w - 36 - r * 16, 7, (96, 66, 44) if r % 2 == 0 else (120, 88, 56))
    # speaker's dais and a rising sun disc (a new presidency)
    rect(x + w // 2 - 20, y + h - 88, 40, 16, (70, 50, 36))
    circle(x + w // 2, y + 34, 16, GOLD)
    for a in range(8):
        import math
        ex = int(x + w // 2 + 24 * math.cos(a * 0.785))
        ey = int(y + 34 + 24 * math.sin(a * 0.785))
        line(x + w // 2, y + 34, ex, ey, GOLD, 2)


def scene_seats(x, y, w, h):
    scene_base(x, y, w, h, (150, 140, 170), (92, 84, 120))
    # chamber: two banks of seat dots swelling in number
    for r in range(5):
        n = 8 + r * 3
        for i in range(n):
            xx = x + 14 + i * (w - 28) // max(n - 1, 1)
            circle(xx, y + 22 + r * 13, 3, GOLD if (i + r) % 4 else NAVY_LT)
    rect(x + 14, y + h - 30, w - 28, 10, (52, 48, 70))
    draw_text_c(x, y + h - 28, w, "", 1, WHITE)


def scene_ocean(x, y, w, h):
    scene_base(x, y, w, h, (120, 170, 190), (56, 110, 140))
    # heat dome over a Pacific swirl
    circle(x + w // 2, y + 40, 20, (238, 190, 100))
    for r in (30, 40):
        for i in range(26):
            import math
            a = i * 0.242 + r
            xx = int(x + w // 2 + r * math.cos(a))
            yy = int(y + h - 42 + (r // 2) * math.sin(a))
            set_px(xx, yy, (220, 236, 244))
    rect(x, y + h - 20, w, 20, (40, 92, 122))
    dots(x + 4, y + h - 17, w - 8, 12, (140, 196, 214), gap=7, r=1)


def scene_climate(x, y, w, h):
    scene_base(x, y, w, h, (196, 120, 84), (150, 62, 48))
    # sun disc with a halo, high left
    circle(x + 52, y + 34, 22, (240, 178, 92))
    circle(x + 52, y + 34, 15, (246, 206, 120))
    # heat shimmer lines rising across the sky
    for i in range(6):
        sx = x + 96 + i * 34
        for s in range(4):
            line(sx, y + 18 + s * 12, sx + 8, y + 24 + s * 12,
                 (232, 150, 100), 2)
            line(sx + 8, y + 24 + s * 12, sx, y + 30 + s * 12,
                 (232, 150, 100), 2)
    # the planet along the bottom, banded red at the equator
    circle(x + w // 2, y + h + 26, 62, (70, 110, 140))
    circle(x + w // 2, y + h + 26, 62, (70, 110, 140))
    for i in range(9):
        xx = x + w // 2 - 54 + i * 13
        circle(xx, y + h - 8, 4, (96, 150, 110))
    rect(x + w // 2 - 60, y + h - 30, 120, 7, (206, 70, 52))
    rect(x + w // 2 - 60, y + h - 38, 120, 4, (226, 120, 70))
    # thermometer in the foreground, its column past the 2C mark
    tx = x + w - 52
    rect(tx, y + 14, 12, h - 34, (240, 236, 224))
    rect_outline(tx, y + 14, 12, h - 34, INK, 2)
    rect(tx + 3, y + h - 52, 6, 32, RED)
    circle(tx + 6, y + h - 14, 10, RED)
    circle(tx + 6, y + h - 14, 6, (232, 110, 60))
    line(tx - 8, y + 30, tx, y + 30, WHITE, 2)
    dots(x + 6, y + h - 16, 70, 10, (120, 52, 44), gap=6, r=1)


SCENES = {
    "kyiv": scene_kyiv, "hormuz": scene_hormuz, "chip": scene_chip,
    "climate": scene_climate,
    "tower": scene_tower, "naval": scene_naval, "river": scene_river,
    "flags": scene_flags, "embassy": scene_embassy, "port": scene_port,
    "guest": scene_guesthouse, "parl": scene_parliament,
    "seats": scene_seats, "ocean": scene_ocean,
}


def small_scene(x, y, w, h, kind):
    """Compact 40px motifs for the small panels, drawn in-box."""
    global CLIP
    CLIP = (x, y, w, h)
    if kind == "tower":
        scene_base(x, y, w, h, (150, 120, 96), (84, 66, 58))
        building(x + 8, y + 14, 22, h - 14, (66, 58, 54))
        building(x + w - 32, y + 18, 22, h - 18, (66, 58, 54))
        building(x + w // 2 - 10, y + 4, 20, h - 4, (38, 34, 36))
        for wy in range(y + 9, y + h - 4, 7):
            rect(x + w // 2 - 6, wy, 12, 3, (226, 196, 130))
        for i in range(6):
            circle(x + 14 + i * 16, y + 6 + (i * i) // 2, 3,
                   RED if i % 3 == 0 else GREY)
        dots(x + 4, y + h - 8, w - 8, 5, (40, 36, 34), gap=5, r=1)
    elif kind == "naval":
        scene_base(x, y, w, h, (110, 130, 160), (52, 76, 108))
        rect(x, y + h - 12, w, 12, (30, 70, 104))
        dots(x + 4, y + h - 10, w - 8, 7, (120, 175, 200), gap=6, r=1)
        rect(x + 20, y + h - 22, w - 70, 9, (26, 28, 40))
        rect(x + 20, y + h - 25, w - 70, 3, (60, 64, 80))
        rect(x + w - 62, y + h - 30, 10, 18, (26, 28, 40))
        rect(x + 34, y + h - 29, 14, 7, (26, 28, 40))
        circle(x + w - 24, y + 10, 7, (224, 168, 116))
        circle(x + w - 24, y + 10, 11, (224, 168, 116))
    elif kind == "river":
        scene_base(x, y, w, h, (128, 150, 140), (70, 96, 84))
        rect(x, y + h - 18, w, 18, (66, 110, 118))
        dots(x + 4, y + h - 15, w - 8, 10, (130, 178, 190), gap=7, r=1)
        for bx, bw in ((14, 36), (72, 30), (w - 52, 38)):
            rect(x + bx, y + h - 26, bw, 9, (44, 40, 36))
            line(x + bx - 2, y + h - 26, x + bx + bw // 2, y + h - 35,
                 RED, 2)
            line(x + bx + bw // 2, y + h - 35, x + bx + bw + 2, y + h - 26,
                 RED, 2)
        for tx in (x + 62, x + w - 66, x + 108):  # half-drowned trees
            line(tx, y + h - 18, tx, y + h - 30, (44, 62, 44), 2)
            circle(tx, y + h - 32, 5, (58, 88, 58))
    elif kind == "flags":
        scene_base(x, y, w, h, SKY, SKY_DK)
        rect(x, y + h - 8, w, 8, (70, 88, 66))
        for i, c in enumerate((RED, WHITE, NAVY_LT, GOLD, TEAL)):
            fx = x + 14 + i * (w - 36) // 4
            line(fx, y + h - 8, fx, y + 6, INK, 2)
            rect(fx, y + 6, 18, 11, c)
        dots(x + 6, y + h - 14, w - 12, 5, (52, 62, 50), gap=5, r=1)
    elif kind == "embassy":
        scene_base(x, y, w, h, (140, 148, 168), (84, 90, 112))
        building(x + 16, y + 6, w - 32, h - 6, (52, 54, 66))
        rect(x + 16, y + 2, w - 32, 5, GOLD)
        line(x + 30, y + 6, x + 30, y + 1, INK, 1)
        rect(x + 30, y + 1, 10, 6, NAVY_LT)
        circle(x + 8, y + h - 8, 6, (70, 96, 66))
        circle(x + w - 10, y + h - 8, 6, (70, 96, 66))
        circle(x + w - 22, y + 10, 5, RED)
        dots(x + 4, y + h - 6, w - 8, 4, (52, 54, 60), gap=5, r=1)
    elif kind == "port":
        scene_base(x, y, w, h, (150, 160, 150), (86, 100, 88))
        rect(x, y + h - 13, w, 13, (44, 84, 96))
        dots(x + 4, y + h - 11, w - 8, 8, (130, 180, 190), gap=6, r=1)
        rect(x + 14, y + 8, 16, h - 21, (60, 60, 62))
        rect(x + 36, y + 8, 16, h - 21, (60, 60, 62))
        rect(x + 11, y + 4, 22, 5, (60, 60, 62))
        rect(x + 33, y + 4, 22, 5, (60, 60, 62))
        for i, c in enumerate((RED, GOLD, TEAL)):  # container stack
            rect(x + w - 44, y + h - 24 + i * 0, 0, 0, c)
            rect(x + 58 + i * 13, y + h - 21, 11, 6, c)
        rect(x + w // 2 + 6, y + h - 19, 52, 7, WHITE)
        rect(x + w // 2 + 6, y + h - 13, 52, 3, RED)
        rect(x + w // 2 + 22, y + h - 26, 10, 7, WHITE)
    elif kind == "guest":
        scene_base(x, y, w, h, (52, 56, 84), (28, 30, 48))
        dots(x + 4, y + 3, w - 8, 10, (200, 208, 230), gap=11, r=1)
        circle(x + 18, y + 9, 6, (226, 222, 200))  # moon
        circle(x + 21, y + 7, 5, (52, 56, 84))
        rect(x + 18, y + h - 20, w - 60, 14, (40, 40, 52))
        rect(x + 15, y + h - 24, w - 54, 5, (62, 62, 78))
        rect(x + 30, y + h - 16, 11, 9, (226, 190, 110))
        rect(x + 52, y + h - 16, 11, 9, (226, 190, 110))
        rect(x + w - 52, y + h - 16, 11, 9, (150, 140, 120))
        circle(x + w // 2 + 8, y + h - 23, 4, RED)  # the roof hole
        for fx in range(x + 8, x + w - 8, 12):  # compound fence
            rect(fx, y + h - 6, 2, 5, (90, 90, 104))
        dx, dy = x + w - 26, y + 10
        rect(dx - 11, dy - 2, 22, 5, BLACK)
        circle(dx - 14, dy, 3, BLACK)
        circle(dx + 14, dy, 3, BLACK)
        circle(dx, dy + 5, 3, RED)
    elif kind == "parl":
        scene_base(x, y, w, h, (168, 178, 150), (104, 116, 88))
        circle(x + w // 2, y + 14, 9, GOLD)
        for r in range(2):
            rect(x + 16 + r * 7, y + h - 16 + r * 7, w - 32 - r * 14, 5,
                 (96, 66, 44) if r == 0 else (120, 88, 56))
    elif kind == "seats":
        scene_base(x, y, w, h, (150, 140, 170), (92, 84, 120))
        for r in range(3):
            n = 10 + r * 4
            for i in range(n):
                xx = x + 12 + i * (w - 24) // max(n - 1, 1)
                circle(xx, y + 8 + r * 10, 3,
                       GOLD if (i + r) % 4 else NAVY_LT)
        rect(x + 12, y + h - 8, w - 24, 5, (52, 48, 70))
    elif kind == "train":
        scene_base(x, y, w, h, (148, 156, 170), (92, 98, 116))
        rect(x, y + h - 10, w, 3, INK)  # the rail line
        for sx in range(x + 6, x + w - 4, 14):
            rect(sx, y + h - 7, 7, 2, (70, 60, 50))
        rect(x + 18, y + h - 30, w - 60, 17, (34, 52, 40))  # armoured green
        rect(x + 18, y + h - 34, w - 60, 5, (34, 52, 40))
        rect(x + w - 40, y + h - 26, 16, 13, (34, 52, 40))
        for i in range(6):
            rect(x + 26 + i * 17, y + h - 26, 10, 6, (226, 200, 130))
        circle(x + 34, y + h - 11, 5, BLACK)
        circle(x + 62, y + h - 11, 5, BLACK)
        circle(x + w - 62, y + h - 11, 5, BLACK)
        rect(x + w - 30, y + 6, 14, 10, RED)  # station flag
        line(x + w - 30, y + 6, x + w - 30, y + h - 10, INK, 1)
    elif kind == "boat":
        scene_base(x, y, w, h, (110, 140, 168), (58, 88, 118))
        rect(x, y + h - 16, w, 16, (34, 76, 108))
        dots(x + 4, y + h - 14, w - 8, 10, (130, 180, 205), gap=6, r=1)
        # capsized hull, keel up, in three tones
        line(x + 30, y + h - 18, x + w // 2, y + h - 34, (30, 30, 36), 4)
        line(x + w // 2, y + h - 34, x + w - 30, y + h - 18, (30, 30, 36), 4)
        line(x + 38, y + h - 21, x + w // 2, y + h - 31, (70, 74, 88), 3)
        line(x + w // 2, y + h - 31, x + w - 38, y + h - 21, (70, 74, 88), 3)
        for i in range(5):  # heads in the water
            circle(x + 22 + i * 32, y + h - 13, 3, (226, 190, 150))
        circle(x + w - 24, y + 10, 7, (230, 196, 120))
    elif kind == "chip":
        scene_base(x, y, w, h, (52, 60, 96), (26, 30, 52))
        cx, cy, s = x + w // 2 - 15, y + 5, 30
        rect(cx, cy, s, s, (16, 18, 26))
        rect_outline(cx, cy, s, s, GOLD, 2)
        rect(cx + 8, cy + 8, s - 16, s - 16, (30, 34, 48))
        for i in range(3):
            p = cx + 6 + i * 9
            line(p, cy - 4, p, cy, GOLD, 2)
            line(p, cy + s, p, cy + s + 4, GOLD, 2)
            q = cy + 6 + i * 9
            line(cx - 4, q, cx, q, GOLD, 2)
            line(cx + s, q, cx + s + 4, q, GOLD, 2)
        line(x + 10, y + h - 6, cx - 6, cy + s, (96, 116, 168), 1)
        line(x + w - 10, y + h - 6, cx + s + 6, cy + s, (96, 116, 168), 1)
    elif kind == "ocean":
        scene_base(x, y, w, h, (120, 170, 190), (56, 110, 140))
        circle(x + w // 2, y + 13, 10, (238, 190, 100))
        circle(x + w // 2, y + 13, 14, (238, 190, 100))
        line(x + 16, y + h - 14, x + 52, y + h - 20, (70, 110, 84), 3)
        line(x + 52, y + h - 20, x + 84, y + h - 14, (70, 110, 84), 3)
        rect(x, y + h - 11, w, 11, (40, 92, 122))
        dots(x + 4, y + h - 9, w - 8, 6, (140, 196, 214), gap=7, r=1)
        dots(x + 8, y + 22, w - 16, 8, (220, 240, 246), gap=9, r=1, phase=3)
    CLIP = None


# ---------------------------------------------------------------- content
# All stories are real reporting of Thursday 3 December 2026, each
# with its source. Leads carry two hard numbers in their body text.

LEADS = [
    {
        "scene": "kyiv", "place": "KYIV, UKRAINE", "chip": "REPORTED",
        "head": "MISSILE HITS KYIV SHOPPING CENTRE",
        "body": ("A Russian ballistic missile struck a shopping centre in "
                 "Obolon, killing 4 and wounding 26, as a wider wave "
                 "killed at least 24 civilians across Ukraine since "
                 "Tuesday, wounding about 150."),
        "src": "AP / REUTERS",
    },
    {
        "scene": "hormuz", "place": "STRAIT OF HORMUZ", "chip": "CLAIM",
        "head": "TANKER BURNS AFTER MINE STRIKE",
        "body": ("Iran's IRGC said 1 tanker exploded and caught fire after "
                 "hitting a sea mine leaving the strait by the southern "
                 "route, under US air cover, on 1 of the world's busiest "
                 "oil lanes."),
        "src": "REUTERS",
    },
    {
        "scene": "climate", "place": "THE WHOLE PLANET", "chip": "REPORTED",
        "head": "NOVEMBER: FIRST MONTH ABOVE 2C",
        "body": ("November ran +2.05C above pre-industrial levels "
                 "(Copernicus ERA5, preliminary), beating the record by "
                 "0.27C: 15 days at or above 2C, a +2.3C peak on 28 Nov. "
                 "WMO: strongest El Nino since the 1950s."),
        "src": "COPERNICUS / AP / WMO",
    },
]

PANELS = [
    {"scene": "tower", "place": "RIYADH", "chip": "REPORTED",
     "head": "HOUTHI MISSILE DEBRIS HITS RIYADH TOWER, 4 HURT",
     "src": "AFP VIA FRANCE 24"},
    {"scene": "naval", "place": "SAUDI ARABIA", "chip": "REPORTED",
     "head": "SYRIAN NAVY CHIEF AMONG 4 OFFICERS KILLED, 7 HURT",
     "src": "AP / REUTERS"},
    {"scene": "river", "place": "NEPAL", "chip": "REPORTED",
     "head": "3,915 FLOOD MISSING DECLARED DEAD; TOLL NOW 5,366",
     "src": "ITV / BBC"},
    {"scene": "flags", "place": "JERUSALEM", "chip": "REPORTED",
     "head": "EISENKOT BACK ON TRACK AS 6 ALLIES BREAK WITH BENNETT",
     "src": "REUTERS"},
    {"scene": "embassy", "place": "COPENHAGEN-PARIS", "chip": "REPORTED",
     "head": "DENMARK SIGNS ON TO FRANCE'S NUCLEAR DETERRENCE",
     "src": "REUTERS"},
    {"scene": "port", "place": "PORT-AU-PRINCE", "chip": "REPORTED",
     "head": "HAITI FORCES AND SALVADORAN TROOPS RETAKE CARREFOUR SITES",
     "src": "UPI / MIAMI HERALD"},
    {"scene": "guest", "place": "NYALA, SUDAN", "chip": "REPORTED",
     "head": "DRONE HITS UN GUESTHOUSE AT 02:00; STAFF INSIDE UNHARMED",
     "src": "UN NEWS / CARE"},
    {"scene": "train", "place": "BEIJING + TIANJIN", "chip": "REPORTED",
     "head": "KIM JONG UN ENDS CHINA STATE VISIT: TEA WITH XI, TRAIN HOME",
     "src": "REUTERS / KCNA / YONHAP"},
    {"scene": "boat", "place": "NOUADHIBOU, MAURITANIA", "chip": "REPORTED",
     "head": "BOAT CAPSIZED 1 DEC: 224 OF 395 ABOARD DIED, 171 SURVIVED",
     "src": "BBC / SENEGAL OFFICIALS"},
    {"scene": "chip", "place": "WASHINGTON, US", "chip": "REPORTED",
     "head": "NVIDIA CHIEF GRILLED ON CHINA CHIPS IN FIRST PUBLIC HEARING",
     "src": "CNBC / REUTERS"},
]

BRIEFS = [
    "FRANCE ASSEMBLY VOTES 134-0 FOR HAITI 1825 DEBT PANEL",
    "VENEZUELA'S GONZALEZ SAYS HE IS RETURNING FROM EXILE",
    "SEOUL COURT UPHOLDS 5-YEAR TERM FOR EX-FIRST LADY KIM",
    "MEXICO ARRESTS 4 MAYORS IN ANTI-CORRUPTION SWEEP",
    "SERBIA HELPS SEIZE CRYPTO LAUNDERERS' $21,900 + CASH",
    "NORWAY OUSTS NOBEL PEACE CHAIR, A FIRST IN 125 YEARS",
    "VATICAN PANEL: CHURCH FAILING ABUSE SURVIVORS STILL",
    "CALIFORNIA JUDGE: TESLA FREMONT DISCRIMINATION FOUND",
    "EPSTEIN ESTATE $35M SETTLEMENT WINS FINAL APPROVAL",
    "OHIO FINDS 2,500 UNCOUNTED BALLOTS; RACE WINNER FLIPS",
    "COURT CLEARS FORT HOOD SHOOTER EXECUTION FOR SATURDAY",
    "CALIFORNIA SUES KALSHI OVER SPORTS BETTING IN POCKETS",
    "BIG TECH JOINS NSA CALL TO UPGRADE ENCRYPTION NOW",
    "BITCOIN SLUMPS TO A TWO-YEAR LOW AS TECH SHARES SLIDE",
    "US REVIEW: NO DISCIPLINE OVER KUWAIT DRONE DEATHS",
    "ETHIOPIA VOTES PRESIDENTIAL SYSTEM; ABIY TO LEAD 2027",
    "INDIA UPPER HOUSE: LOK SABHA TO GROW 550 TO 850 SEATS",
    "CANADA CONCEDES IT WILL MISS ITS 2030 CLIMATE TARGET",
    "AT LEAST 37 DEAD IN WEST PAPUA UNREST, REPORTS SAY",
    "US RULES SYRIA ELIGIBLE FOR MILITARY ASSISTANCE",
]

NUMBERS = [
    ("3,915", "MISSING DECLARED DEAD IN NEPAL"),
    ("4 + 26", "KILLED + WOUNDED IN KYIV"),
    ("134-0", "FRANCE VOTE ON HAITI PANEL"),
    ("+2.05C", "NOVEMBER VS PRE-INDUSTRIAL"),
    ("$35M", "EPSTEIN ESTATE SETTLEMENT"),
    ("02:00", "NYALA GUESTHOUSE STRUCK"),
]

REGIONS = [
    ("EUROPE 7", 7, NAVY_LT), ("MIDEAST 6", 6, RED),
    ("ASIA 4", 4, TEAL), ("AFRICA 3", 3, GOLD),
    ("N.AMERICA 11", 11, NAVY), ("S.AMERICA 1", 1, (120, 90, 140)),
    ("OCEANIA 1", 1, (70, 130, 90)),
]

CLOCK = [
    ("02:00", "NYALA"), ("AM", "KYIV"), ("AM", "WASH."),
    ("NOON", "SEOUL"), ("PM", "PARIS"), ("PM", "BERLIN"),
    ("EVE", "RIYADH"), ("EVE", "HORMUZ"),
]

DATE_CHECK = [
    "GERMAN EMBASSY DAMAGE - WED 2 DEC",
    "PORT SHUAIBA DRONE ATTACK - 1 MAR",
    "NEPAL FLOODS THEMSELVES - AUGUST",
    "FORT HOOD SHOOTING ITSELF - 2009",
    "HAITI INDEMNITY ITSELF - 1825",
]

# pin positions on the dotted map, as (fx, fy) fractions
PINS = [
    (0.52, 0.30), (0.60, 0.48), (0.46, 0.30), (0.60, 0.54),
    (0.575, 0.50), (0.665, 0.42), (0.565, 0.44), (0.52, 0.20),
    (0.155, 0.52), (0.575, 0.58), (0.72, 0.36), (0.53, 0.49),
    (0.16, 0.34),
]

# rough world landmass dots: (fx, fy) centres with radii
LAND = [
    (0.14, 0.30, 0.075), (0.20, 0.42, 0.045), (0.27, 0.62, 0.05),
    (0.50, 0.26, 0.055), (0.55, 0.36, 0.06), (0.565, 0.58, 0.05),
    (0.68, 0.32, 0.09), (0.76, 0.48, 0.05), (0.86, 0.42, 0.045),
    (0.90, 0.74, 0.05), (0.36, 0.24, 0.03), (0.05, 0.22, 0.04),
]


def chip_draw(x, y, label):
    w = text_w(label, 1) + 8
    rect(x, y, w, 11, RED if label == "CLAIM" else NAVY)
    draw_text(x + 4, y + 2, label, 1, WHITE)
    return w


def lead_panel(x, y, w, h, idx, lead):
    global CLIP
    rect(x, y, w, h, WHITE)
    rect_outline(x, y, w, h, INK, 2)
    CLIP = (x + 3, y + 3, w - 6, 122)
    SCENES[lead["scene"]](x + 3, y + 3, w - 6, 122)
    CLIP = None
    draw_text(x + 8, y + 8, str(idx), 2, WHITE)
    band_y = y + 106
    rect(x + 3, band_y, w - 6, 19, NAVY)
    rect(x + 3, band_y, 5, 19, GOLD)
    draw_text(x + 11, band_y + 6, lead["place"], 1, WHITE)
    chip_draw(x + w - 8 - (text_w(lead["chip"], 1) + 8), band_y + 4, lead["chip"])
    yy = draw_block(x + 8, y + 132, lead["head"], 2, INK, w - 16, leading=4)
    line(x + 8, yy + 1, x + w - 8, yy + 1, GOLD, 2)
    draw_block(x + 8, yy + 6, lead["body"], 1, INK, w - 16, leading=4)
    draw_text(x + 8, y + h - 13, "SOURCE: " + lead["src"], 1, GREY)


def small_panel(x, y, w, h, idx, p):
    rect(x, y, w, h, WHITE)
    rect_outline(x, y, w, h, INK, 1)
    small_scene(x + 2, y + 2, w - 4, 44, p["scene"])
    draw_text(x + 5, y + 5, str(idx), 1, WHITE)
    yy = y + 50
    draw_text(x + 5, yy, p["place"], 1, NAVY)
    chip_draw(x + w - 5 - (text_w(p["chip"], 1) + 8), yy, p["chip"])
    draw_block(x + 5, yy + 13, p["head"], 1, INK, w - 10, leading=3)
    draw_text(x + 5, y + h - 10, p["src"], 1, GREY)


def world_map(x, y, w, h):
    rect(x, y, w, h, (206, 220, 228))
    rect_outline(x, y, w, h, INK, 2)
    for fx, fy, fr in LAND:
        cx, cy = x + int(fx * w), y + int(fy * h)
        r = int(fr * w)
        for yy in range(cy - r, cy + r, 7):
            for xx in range(cx - r, cx + r, 7):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                    circle(xx, yy, 2, (120, 146, 120))
    for i, (fx, fy) in enumerate(PINS):
        cx, cy = x + int(fx * w), y + int(fy * h)
        circle(cx, cy, 8, RED)
        draw_text_c(cx - 8, cy - 3, 16, str(i + 1), 1, WHITE)
    rect(x + 2, y + h - 15, w - 4, 13, PAPER)
    draw_text(x + 8, y + h - 12, "WHERE THE 13 PANEL STORIES HAPPENED", 1, INK)


def build():
    rect(0, 0, W, H, PAPER)
    dots(6, 6, W - 12, H - 12, PAPER_DK, gap=13, r=1)
    rect_outline(10, 10, W - 20, H - 20, INK, 3)

    # masthead
    draw_text_c(20, 20, W - 40, "THE WORLD IN ONE PAGE", 2, NAVY)
    draw_text_c(20, 44, W - 40, "THURSDAY 3 DECEMBER 2026", 5, INK)
    draw_text_c(20, 86, W - 40,
                "ONE DAY - ONE IMAGE - 33 STORIES FROM EVERY CONTINENT", 1, RED)
    line(20, 102, W - 20, 102, INK, 2)

    # by the numbers
    ny = 108
    draw_text(20, ny, "BY THE NUMBERS", 1, NAVY)
    cell_w = (W - 40) // 6
    for i, (big, small) in enumerate(NUMBERS):
        cx = 20 + i * cell_w
        if i:
            line(cx, ny + 14, cx, ny + 46, GREY, 1)
        draw_text_c(cx, ny + 14, cell_w, big, 2, RED)
        for j, ln in enumerate(wrap(small, 1, cell_w - 8)[:2]):
            draw_text_c(cx, ny + 32 + j * 9, cell_w, ln, 1, INK)
    line(20, ny + 50, W - 20, ny + 50, INK, 1)

    # region strip
    ry = ny + 56
    total = sum(n for _, n, _ in REGIONS)
    rx = 20
    for label, n, c in REGIONS:
        seg = int((W - 40) * n / total)
        rect(rx, ry, seg - 2, 16, c)
        if seg > 46:
            draw_text_c(rx, ry + 5, seg - 2, label, 1, WHITE)
        rx += seg

    # leads
    ly = ry + 26
    for i, lead in enumerate(LEADS):
        lead_panel(20 + i * 332, ly, 320, 246, i + 1, lead)

    # map + clock + date check
    my = ly + 258
    world_map(20, my, 500, 148)
    kx = 532
    draw_text(kx, my, "BY THE CLOCK - THE DAY UNFOLDS", 1, NAVY)
    line(kx, my + 34, W - 20, my + 34, INK, 2)
    cell = (W - 26 - kx) // 8
    for i, (t, place) in enumerate(CLOCK):
        px = kx + 6 + i * cell
        circle(px, my + 34, 3, RED)
        draw_text_c(px - cell // 2, my + 16, cell, t, 1, INK)
        draw_text_c(px - cell // 2, my + 42, cell, place, 1, GREY)
    dy = my + 58
    rect(kx, dy, W - 20 - kx, 90, (250, 240, 226))
    rect_outline(kx, dy, W - 20 - kx, 90, RED, 2)
    draw_text(kx + 8, dy + 6, "DATE CHECK - NOT THIS DAY'S NEWS:", 1, RED)
    for j, item in enumerate(DATE_CHECK):
        draw_text(kx + 8, dy + 19 + j * 12, "- " + item, 1, INK)
    draw_text(kx + 8, dy + 19 + 5 * 12, "LEFT OUT ON PURPOSE, ABOVE.", 1, GREY)

    # small panels
    sy = my + 160
    for r in range(2):
        for cidx in range(5):
            i = r * 5 + cidx
            small_panel(20 + cidx * 198, sy + r * 124, 190, 116, i + 4, PANELS[i])

    # also on
    ay = sy + 256
    line(20, ay, W - 20, ay, INK, 2)
    draw_text(20, ay + 5, "ALSO ON 3 DECEMBER - 20 MORE STORIES", 1, NAVY)
    col_w = (W - 48) // 2
    for i, brief in enumerate(BRIEFS):
        col = i // 10
        row = i % 10
        bx = 20 + col * (col_w + 8)
        by = ay + 18 + row * 10
        draw_text(bx, by, "%02d" % (i + 14), 1, RED)
        txt = brief
        while text_w(txt, 1) > col_w - 22 and len(txt) > 4:
            txt = txt[:-1]
        draw_text(bx + 20, by, txt, 1, INK)

    # footer
    fy = H - 30
    line(20, fy, W - 20, fy, INK, 2)
    draw_text_c(20, fy + 7, W - 40,
                "SOURCES ON EVERY STORY - THE WORLD IN ONE PAGE - "
                "THURSDAY 3 DECEMBER 2026", 1, NAVY)


def png_bytes():
    raw = bytearray()
    row = W * 3
    for yy in range(H):
        raw.append(0)
        raw += PX[yy * row:(yy + 1) * row]

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    build()
    data = png_bytes()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
    elif os.path.isdir("/output"):
        path = "/output/entry.png"
    else:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)
    print("wrote", path, len(data), "bytes")


if __name__ == "__main__":
    main()
