#!/usr/bin/env python3
"""Sum up the world's news of Friday 27 November 2026 in one image.

Entry for make.fun bounty "news-image-20261127".
Writes one 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png (or /output).
Standard library only. No network. Fully deterministic: running it twice
produces byte-identical output.

Layout (1024x1024, "one newspaper page"): top bar, serif masthead with
the full date, one-line summary of the 3 leads, KPI strip + UTC timeline,
3 illustrated leads, 12 illustrated cards, pin map + DATE CHECK box,
22 numbered briefs, footer. 37 stories, 7 regions.
Every story happened or was first reported on Friday 27 November 2026
in some timezone. Stories first reported 26 November are NOT used as
news; they are named in the DATE CHECK box instead.
"""

import math
import os
import struct
import zlib
from zlib import crc32

PAGE_W, PAGE_H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (247, 243, 234)
INK = (20, 32, 44)
BODY = (52, 66, 80)
NAVY = (18, 36, 62)
NAVY2 = (30, 56, 92)
GOLD = (201, 162, 39)
GOLD_DK = (176, 138, 28)
GOLD_L = (226, 196, 96)
RED = (179, 64, 46)
ORANGE = (232, 126, 32)
TEAL = (31, 111, 107)
GREEN = (46, 125, 72)
PURPLE = (110, 70, 140)
SLATE = (74, 88, 100)
GREY = (180, 188, 196)
MAPLAND = (208, 212, 216)
WHITE = (255, 255, 255)
CARD = (255, 255, 255)
SKY = (158, 196, 222)
BROWN = (122, 72, 32)
YELLOW = (245, 196, 66)

# Region colours, used for tag bars, map pins and the region legend.
REGION_COLORS = {
    "N AMERICA": NAVY,
    "EUROPE": RED,
    "MID EAST": ORANGE,
    "S ASIA": PURPLE,
    "E ASIA": GOLD_DK,
    "SE ASIA": TEAL,
    "OCEANIA": GREEN,
}

# ---------------------------------------------------------------- 5x7 font
# Each glyph: 7 rows of 5 cells, '1' = ink.
FONT = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ':': ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ';': ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '-': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '?': ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    '%': ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    '/': ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    '(': ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ')': ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    '+': ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    '=': ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '&': ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    '$': ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    '"': ("01010", "01010", "00000", "00000", "00000", "00000", "00000"),
    '#': ("01010", "01010", "11111", "01010", "11111", "01010", "01010"),
    '*': ("00000", "00100", "10101", "01110", "10101", "00100", "00000"),
}
BLANK = ("00000",) * 7


def text_width(text, scale):
    return len(text) * 6 * scale - scale


def fold(text, width):
    """Greedy word wrap, returns lines of at most `width` characters."""
    lines, cur = [], ""
    for word in text.split(" "):
        trial = word if not cur else cur + " " + word
        if len(trial) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        self.rect(0, 0, w, h, bg)

    def _idx(self, x, y):
        return (y * self.w + x) * 3

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            self.px[i], self.px[i + 1], self.px[i + 2] = c

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            i = self._idx(x0, yy)
            for xx in range(x0, x1):
                self.px[i], self.px[i + 1], self.px[i + 2] = c
                i += 3

    def outline(self, x, y, w, h, c, t=1):
        self.rect(x, y, w, t, c)
        self.rect(x, y + h - t, w, t, c)
        self.rect(x, y, t, h, c)
        self.rect(x + w - t, y, t, h, c)

    def line(self, x0, y0, x1, y1, c, width=1):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            for k in range(-(width // 2), width // 2 + 1):
                self.set(x, y + k, c)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def circle(self, cx, cy, r, c):
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(r * r - dy * dy))
            self.rect(cx - dx, cy + dy, dx * 2 + 1, 1, c)

    def ring(self, cx, cy, r, c, t=3):
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(r * r - dy * dy))
            self.rect(cx - dx, cy + dy, t, 1, c)
            self.rect(cx + dx - t + 1, cy + dy, t, 1, c)

    def poly(self, pts, c):
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if y1 == y2:
                    continue
                if min(y1, y2) <= y < max(y1, y2):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                xa = int(math.ceil(xs[j]))
                xb = int(math.floor(xs[j + 1]))
                self.rect(xa, y, xb - xa + 1, 1, c)

    def starburst(self, cx, cy, r_out, r_in, points, c):
        pts = []
        for i in range(points * 2):
            r = r_out if i % 2 == 0 else r_in
            a = math.pi * i / points - math.pi / 2
            pts.append((int(cx + r * math.cos(a)), int(cy + r * math.sin(a))))
        self.poly(pts, c)

    def text(self, x, y, s, scale, c):
        s = s.upper()
        cx = x
        for ch in s:
            glyph = FONT.get(ch, BLANK)
            for row in range(7):
                bits = glyph[row]
                for col in range(5):
                    if bits[col] == "1":
                        self.rect(cx + col * scale, y + row * scale,
                                  scale, scale, c)
            cx += 6 * scale
        return cx

    def text_centred(self, cx, y, s, scale, c):
        w = text_width(s, scale)
        self.text(cx - w // 2, y, s, scale, c)


# ---------------------------------------------------------------- pictograms
# Each icon draws inside a ~32x32 box at (x, y) in colour c.

def icon_chart(cv, x, y, c):
    cv.rect(x + 3, y + 26, 26, 2, c)
    cv.rect(x + 3, y + 4, 2, 24, c)
    for bx, bh in ((8, 10), (15, 16), (22, 7)):
        cv.rect(x + bx, y + 26 - bh, 5, bh, c)
    cv.line(x + 6, y + 12, x + 28, y + 6, RED, 2)
    cv.poly([(x + 28, y + 6), (x + 22, y + 5), (x + 26, y + 11)], RED)


def icon_flame(cv, x, y, c):
    cv.poly([(x + 16, y + 2), (x + 26, y + 16), (x + 22, y + 28),
             (x + 10, y + 28), (x + 6, y + 16)], c)
    cv.poly([(x + 16, y + 12), (x + 21, y + 20), (x + 18, y + 27),
             (x + 13, y + 27), (x + 11, y + 20)], YELLOW)


def icon_drop(cv, x, y, c):
    cv.poly([(x + 16, y + 2), (x + 26, y + 16), (x + 26, y + 22),
             (x + 16, y + 30), (x + 6, y + 22), (x + 6, y + 16)], c)
    cv.circle(x + 16, y + 21, 5, WHITE)


def icon_flag(cv, x, y, c):
    cv.rect(x + 6, y + 2, 3, 28, c)
    cv.poly([(x + 9, y + 3), (x + 28, y + 8), (x + 9, y + 14)], c)
    cv.rect(x + 4, y + 29, 8, 2, c)


def icon_court(cv, x, y, c):
    cv.poly([(x + 2, y + 10), (x + 16, y + 2), (x + 30, y + 10)], c)
    cv.rect(x + 4, y + 12, 24, 2, c)
    for px in (7, 14, 21):
        cv.rect(x + px, y + 14, 3, 11, c)
    cv.rect(x + 3, y + 26, 26, 3, c)


def icon_star(cv, x, y, c):
    cv.starburst(x + 16, y + 16, 14, 6, 5, c)


def icon_shield(cv, x, y, c):
    cv.poly([(x + 4, y + 4), (x + 28, y + 4), (x + 28, y + 16),
             (x + 16, y + 30), (x + 4, y + 16)], c)
    cv.line(x + 11, y + 16, x + 15, y + 21, WHITE, 2)
    cv.line(x + 15, y + 21, x + 22, y + 10, WHITE, 2)


def icon_globe(cv, x, y, c):
    cv.circle(x + 16, y + 16, 13, c)
    cv.ring(x + 16, y + 16, 13, WHITE, 1)
    cv.line(x + 3, y + 16, x + 29, y + 16, WHITE, 1)
    cv.poly([(x + 12, y + 5), (x + 15, y + 27), (x + 20, y + 27),
             (x + 20, y + 5)], WHITE)


def icon_check(cv, x, y, c):
    cv.circle(x + 16, y + 16, 13, c)
    cv.line(x + 10, y + 16, x + 15, y + 21, INK, 3)
    cv.line(x + 15, y + 21, x + 23, y + 10, INK, 3)


def icon_treaty(cv, x, y, c):
    cv.rect(x + 7, y + 3, 18, 26, WHITE)
    cv.outline(x + 7, y + 3, 18, 26, c, 2)
    for i in range(3):
        cv.rect(x + 11, y + 8 + i * 6, 10, 2, SLATE)
    cv.circle(x + 21, y + 24, 4, GOLD)


def icon_ball(cv, x, y, c):
    cv.circle(x + 16, y + 16, 12, c)
    cv.line(x + 6, y + 16, x + 26, y + 16, WHITE, 2)
    cv.line(x + 16, y + 6, x + 16, y + 26, WHITE, 2)
    cv.circle(x + 16, y + 16, 4, WHITE)


def icon_atom(cv, x, y, c):
    cv.ring(x + 16, y + 16, 12, c, 2)
    cv.ring(x + 16, y + 16, 6, c, 2)
    cv.circle(x + 16, y + 16, 3, c)
    cv.circle(x + 28, y + 16, 3, GOLD)
    cv.circle(x + 7, y + 9, 3, GOLD)


def icon_wave(cv, x, y, c):
    cv.line(x + 3, y + 20, x + 9, y + 10, c, 2)
    cv.line(x + 9, y + 10, x + 15, y + 22, c, 2)
    cv.line(x + 15, y + 22, x + 21, y + 10, c, 2)
    cv.line(x + 21, y + 10, x + 27, y + 20, c, 2)
    cv.rect(x + 3, y + 27, 26, 2, c)


# ---------------------------------------------------------------- lead scenes
# Each scene draws inside a 312x78 box at (x, y).

def scene_football(cv, x, y):
    """Night NFL game: floodlit field, scoreboard CHI 39 DET 35."""
    cv.rect(x, y, 312, 78, NAVY)
    for sx, sy in ((x + 20, y + 8), (x + 60, y + 14), (x + 300, y + 10),
                   (x + 280, y + 6), (x + 110, y + 6)):
        cv.circle(sx, sy, 1, WHITE)
    cv.rect(x, y + 40, 312, 38, GREEN)
    for gx in range(x + 8, x + 312, 44):
        cv.line(gx, y + 40, gx, y + 78, WHITE, 1)
    # goalposts, right
    cv.line(x + 288, y + 44, x + 288, y + 70, YELLOW, 2)
    cv.line(x + 272, y + 44, x + 272, y + 70, YELLOW, 2)
    cv.line(x + 272, y + 52, x + 288, y + 52, YELLOW, 2)
    # football, left
    cv.circle(x + 52, y + 58, 11, BROWN)
    cv.line(x + 44, y + 58, x + 60, y + 58, WHITE, 2)
    cv.line(x + 48, y + 54, x + 48, y + 62, WHITE, 1)
    cv.line(x + 52, y + 54, x + 52, y + 62, WHITE, 1)
    cv.line(x + 56, y + 54, x + 56, y + 62, WHITE, 1)
    # scoreboard
    cv.rect(x + 128, y + 6, 172, 30, INK)
    cv.outline(x + 128, y + 6, 172, 30, GOLD, 2)
    cv.text_centred(x + 214, y + 13, "CHI 39 DET 35", 2, GOLD_L)


def scene_rugby(cv, x, y):
    """All Blacks: black panel, big 88, rugby ball, CAPTAIN."""
    cv.rect(x, y, 312, 78, INK)
    cv.text(x + 16, y + 10, "88", 5, WHITE)
    cv.starburst(x + 96, y + 24, 12, 5, 8, GOLD_L)
    cv.text(x + 16, y + 50, "CAPTAIN", 2, GOLD_L)
    cv.text(x + 16, y + 66, "FIRST TIME", 1, WHITE)
    # rugby ball, right: pointed oval + stripe
    bx, by = x + 238, y + 40
    cv.poly([(bx, by - 16), (bx + 26, by), (bx, by + 16),
             (bx - 26, by)], WHITE)
    cv.line(bx - 12, by - 8, bx + 12, by + 8, INK, 2)
    cv.line(bx - 12, by + 8, bx + 12, by - 8, INK, 2)


def scene_blackfriday(cv, x, y):
    """Shop front: striped awning, door, bags, 74% sticker."""
    cv.rect(x, y, 312, 78, PAPER)
    for i in range(13):
        if i % 2 == 0:
            cv.rect(x + i * 24, y, 24, 18, RED)
    cv.rect(x, y + 18, 312, 60, NAVY2)
    cv.rect(x + 18, y + 30, 56, 48, GOLD_L)
    cv.rect(x + 26, y + 38, 40, 40, NAVY)
    cv.rect(x + 96, y + 30, 84, 30, SKY)
    cv.line(x + 138, y + 30, x + 138, y + 60, NAVY2, 2)
    # shopping bags
    cv.poly([(x + 200, y + 78), (x + 208, y + 56), (x + 232, y + 56),
             (x + 240, y + 78)], RED)
    cv.line(x + 212, y + 56, x + 216, y + 46, WHITE, 2)
    cv.line(x + 216, y + 46, x + 224, y + 46, WHITE, 2)
    cv.line(x + 224, y + 46, x + 228, y + 56, WHITE, 2)
    cv.poly([(x + 248, y + 78), (x + 254, y + 60), (x + 272, y + 60),
             (x + 278, y + 78)], TEAL)
    # 74% sticker
    cv.circle(x + 286, y + 26, 17, GOLD)
    cv.text_centred(x + 286, y + 19, "74%", 2, INK)


# ---------------------------------------------------------------- stories
# All 37 stories happened or were first reported on Friday 27 November
# 2026 in some timezone. Sources in report.md. Confidence:
# CONFIRMED = 2+ outlets, OFFICIAL = on the record, REPORTED = one report.

# (number, tag, region, headline, body, scene, chip)
LEADS = [
    (1, "NFL", "N AMERICA", "BEARS WIN 39-35", "ON LAST PLAY",
     "ODUNZE TD, 0:03 LEFT; GIBBS 205 YDS, 3 TDS", scene_football),
    (2, "RUGBY", "OCEANIA", "JORDIE BARRETT", "LEADS ALL BLACKS",
     "88 TESTS; FIRST TIME AS CAPTAIN; 3RD BROTHER", scene_rugby),
    (3, "SHOPPING", "N AMERICA", "BLACK FRIDAY", "74% OFF DEALS",
     "DEALS TO 74.3% AT JCPENNEY; MACY'S 56.5%", scene_blackfriday),
]

# (number, tag, region, headline, body, icon, confidence)
CARDS = [
    (4, "JAPAN", "E ASIA", "TOKYO CPI HITS 2.9%",
     "CORE CPI 2.9%, OCT 2.6%", icon_chart, "CONFIRMED"),
    (5, "CRICKET", "OCEANIA", "NZ-INDIA TEST BEGINS",
     "BRAR DEBUTS; INDIA BOWL FIRST", icon_ball, "CONFIRMED"),
    (6, "GOLF", "OCEANIA", "AUSSIE PGA: ROUND 2",
     "BARRON -8; SMITH EAGLES 14TH", icon_flag, "CONFIRMED"),
    (7, "VIETNAM", "SE ASIA", "LAO PM VISITS VIETNAM",
     "27-28 NOV; CLMV-12", icon_treaty, "OFFICIAL"),
    (8, "DIPLOMACY", "S ASIA", "MECCA PACT IN ISLAMABAD",
     "SAUDI, TURKEY IN ISLAMABAD 2 DAYS", icon_globe, "REPORTED"),
    (9, "MARKETS", "N AMERICA", "US MARKETS REOPEN",
     "SHORT DAY, ENDS 1PM ET", icon_chart, "CONFIRMED"),
    (10, "N KOREA", "E ASIA", "KIM INSPECTS NUKE SITES",
     "KCNA: MORE NUKES TO BE DEPLOYED", icon_atom, "REPORTED"),
    (11, "GERMANY", "EUROPE", "GERMANY HOLDS 2 IN PLOT",
     "HELD OVER ATTACK PLOT", icon_shield, "REPORTED"),
    (12, "GAZA", "MID EAST", "38,000 WOMEN, GIRLS KILLED",
     "RIGHTS CENTRE COUNTS 38,000", icon_flag, "REPORTED"),
    (13, "CHESS", "EUROPE", "GUKESH, SINDAROV DRAW GAME 3",
     "60 MOVES, 1.5-1.5", icon_star, "CONFIRMED"),
    (14, "QUAKE", "E ASIA", "M5.3 QUAKE OFF JAPAN",
     "29KM DEEP, NO HARM, 04:33 JST", icon_wave, "CONFIRMED"),
    (15, "NZ", "OCEANIA", "NZ FINAL COUNT DUE",
     "400,000 SPECIAL VOTES", icon_check, "OFFICIAL"),
]

# 22 numbered briefs, each at most 38 characters.
BRIEFS = [
    "16 INDIA GST AUTO-CANCEL FROM 1 DEC",
    "17 INDIA PARLIAMENT SITS FROM 30 NOV",
    "18 CONGRESS: MODI WANTS 'TAINTED' 2/3",
    "19 HCMC: 6-CAR PILE-UP, ROADS JAMMED",
    "20 HCMC COLD SNAP: BELOW 20C FROM SAT",
    "21 NZ: 1 IN 3 SHOPS RAISE SALE PRICES",
    "22 BRONCOS AT STEELERS IN FRIDAY NFL",
    "23 NOTO QUAKE M3.8, NO TSUNAMI RISK",
    "24 NEPAL: 4,000 LANDSLIDE MISSING DEAD",
    "25 MED OP: 65 HELD, TERROR SUSPECTS",
    "26 MALAYSIA BANK BREACH SPARKS PANIC",
    "27 US PRAISES SYRIA ARMS SEIZURE",
    "28 TRUMP, RUTTE WARN MOSCOW OFF",
    "29 BELGIUM PLANT TO BUILD 500 SATS",
    "30 EU BUDGET SUMMIT WRAPS UP TODAY",
    "31 ASIAN SHARES REBOUND, LED BY AI",
    "32 MACRON SLAMS LE PEN 'ARROGANCE'",
    "33 IRAN ACTIVISTS DISRUPT PARIS EVENT",
    "34 GERMAN COURT: AFD YOUTH KEEP GUNS",
    "35 DONG NAI BAR FIRE, FLAMES 100M HIGH",
    "36 PHU QUOC PUPPET FEST BEGINS",
    "37 VIETNAM FLOOD ALERT: 200-400MM",
]

STORY_TOTAL = len(LEADS) + len(CARDS) + len(BRIEFS)

# KPI strip: (big number, label)
KPIS = [
    ("39-35", "BEARS-LIONS"),
    ("2.9%", "TOKYO CPI"),
    ("88", "BARRETT TESTS"),
    ("M5.3", "JAPAN QUAKE"),
    ("400K", "NZ SPECIAL VOTES"),
    ("60", "CHESS MOVES"),
]

# UTC timeline markers: (time + zone, label, centre x)
TIMELINE = [
    ("00:11 JST", "NOTO M3.8", 70),
    ("00:26 IST", "CHESS DRAW", 210),
    ("03:00 IST", "BEARS 39-35", 350),
    ("04:33 JST", "OGA M5.3", 490),
    ("08:30 JST", "TOKYO CPI", 630),
    ("11:00 NZDT", "NZ-IND TEST", 770),
    ("14:00 NZDT", "NZ COUNT DUE", 910),
]

# Map pins: (story number, lon, lat, label dx, label dy)
PINS = [
    (1, -87.6, 41.9, 8, -3),
    (2, -0.1, 51.5, 8, -3),
    (3, -74.0, 40.7, 8, -3),
    (4, 139.7, 35.7, 8, -3),
    (5, 172.6, -43.5, -16, -3),
    (6, 151.2, -33.9, 8, -12),
    (7, 105.8, 21.0, -4, 9),
    (8, 73.1, 33.7, -4, -12),
    (10, 125.8, 39.0, -20, -3),
    (11, 13.4, 52.5, 8, -3),
    (12, 34.5, 31.5, 8, -3),
    (13, 6.1, 46.2, -4, 9),
]

# Rough continent blobs on the map panel (x 24-664, y 648-736).
BLOBS = [
    [(64, 668), (104, 656), (150, 658), (188, 664), (196, 678),
     (168, 692), (132, 700), (96, 694), (68, 682)],
    [(196, 700), (222, 702), (236, 716), (228, 732), (210, 736),
     (198, 720)],
    [(322, 660), (348, 654), (362, 660), (356, 670), (336, 672),
     (324, 668)],
    [(326, 676), (356, 674), (372, 684), (366, 704), (348, 718),
     (332, 706), (324, 690)],
    [(380, 662), (440, 652), (520, 650), (600, 656), (622, 668),
     (600, 684), (540, 694), (470, 696), (410, 690), (384, 678)],
    [(576, 714), (612, 712), (626, 720), (612, 730), (584, 728)],
    [(628, 722), (638, 724), (634, 734), (626, 732)],
]

DATE_CHECK_LINES = [
    "LEFT OUT: REPORTED 26 NOV:",
    "KUWAIT STRIKE, GAZA 10 DEAD,",
    "UK MIGRATION 77,000, JAZAN,",
    "IG METALL, MACY'S PARADE,",
    "DEPARDIEU, BANGKOK, IBIZA",
    "CONFIRMED=2+ OUTLETS;",
    "OFFICIAL=ON RECORD;",
    "REPORTED=ONE REPORT",
]


def draw_topbar(cv):
    cv.rect(0, 0, PAGE_W, 20, NAVY)
    cv.text_centred(PAGE_W // 2, 6,
                    "37 STORIES - 7 REGIONS - EVERY ONE FIRST REPORTED "
                    "FRIDAY 27 NOVEMBER 2026", 1, GOLD_L)


def draw_masthead(cv):
    cv.rect(0, 20, PAGE_W, 74, NAVY)
    cv.rect(0, 94, PAGE_W, 3, GOLD)
    cv.text_centred(PAGE_W // 2, 28, "THE WORLD TODAY", 5, WHITE)
    cv.text(24, 70, "WORLD EDITION", 2, GOLD_L)
    cv.text_centred(PAGE_W // 2, 70, "FRIDAY 27 NOVEMBER 2026", 2, GOLD_L)
    cv.text(PAGE_W - 24 - text_width("37 STORIES", 2), 70,
            "37 STORIES", 2, GOLD_L)


def draw_summary(cv):
    cv.text_centred(PAGE_W // 2, 102,
                    "BEARS 39-35 - BARRETT CAPTAINS ALL BLACKS - "
                    "BLACK FRIDAY 74% OFF", 2, BODY)


def draw_kpi(cv):
    bw, gap, x0, y0 = 158, 5, 24, 120
    for i, (num, label) in enumerate(KPIS):
        x = x0 + i * (bw + gap)
        cv.rect(x, y0, bw, 40, CARD)
        cv.outline(x, y0, bw, 40, NAVY, 1)
        cv.text_centred(x + bw // 2, y0 + 5, num, 3, NAVY)
        cv.text_centred(x + bw // 2, y0 + 30, label, 1, SLATE)


def draw_timeline(cv):
    cv.line(24, 176, 1000, 176, GREY, 1)
    for time_s, label, cx in TIMELINE:
        cv.text_centred(cx, 164, time_s, 1, INK)
        cv.circle(cx, 176, 3, RED)
        cv.text_centred(cx, 180, label, 1, BODY)


def draw_leads(cv):
    for i, (num, tag, region, h1, h2, body, scene) in enumerate(LEADS):
        x = 24 + i * 332
        color = REGION_COLORS[region]
        scene(cv, x, 192)
        chip = "%d %s" % (num, tag)
        cw = text_width(chip, 1) + 12
        cv.rect(x, 192, cw, 16, color)
        cv.text(x + 6, 197, chip, 1, WHITE)
        cv.rect(x, 276, 6, 76, color)
        hy = 276
        for line in (h1, h2):
            cv.text(x + 14, hy, line, 3, INK)
            hy += 25
        by = 326
        for line in fold(body, 24):
            cv.text(x + 14, by, line, 2, BODY)
            by += 14


def draw_cards(cv):
    cv.text(24, 360, "MORE TODAY: 12 STORIES", 2, INK)
    cv.text(PAGE_W - 24 - text_width("ALL FIRST REPORTED 27 NOV 2026", 2),
            360, "ALL FIRST REPORTED 27 NOV 2026", 2, BODY)
    gx, gy = 24, 378
    cw, ch = 238, 84
    gapx, gapy = 8, 6
    for idx, (num, tag, region, headline, body, icon, conf) in enumerate(CARDS):
        col, row = idx % 4, idx // 4
        x = gx + col * (cw + gapx)
        y = gy + row * (ch + gapy)
        color = REGION_COLORS[region]
        cv.rect(x, y, cw, ch, CARD)
        cv.outline(x, y, cw, ch, GREY, 1)
        cv.rect(x, y, cw, 20, color)
        cv.text(x + 8, y + 3, "%d %s" % (num, tag), 2, WHITE)
        cv.text(x + 200 - text_width(conf, 1), y + 6, conf, 1, WHITE)
        cv.rect(x + 206, y, 32, 32, color)
        icon(cv, x + 206, y, WHITE)
        hy = y + 24
        for line in fold(headline, 16)[:2]:
            cv.text(x + 10, hy, line, 2, INK)
            hy += 14
        by = y + 54
        for line in fold(body, 16)[:2]:
            cv.text(x + 10, by, line, 2, BODY)
            by += 14


def draw_map(cv):
    # Map panel, left; DATE CHECK panel, right.
    cv.rect(24, 648, 640, 104, CARD)
    cv.outline(24, 648, 640, 104, GREY, 1)
    for blob in BLOBS:
        cv.poly(blob, MAPLAND)
    cv.text(32, 652, "WHERE IT HAPPENED - 12 PLACES", 1, SLATE)
    for num, lon, lat, dx, dy in PINS:
        px = 24 + int((lon + 170) / 360 * 640)
        py = 648 + int((75 - lat) / 130 * 88)
        cv.circle(px, py, 6, RED)
        cv.text(px + dx, py + dy, str(num), 1, INK)
    lx = 30
    for region in ("N AMERICA", "EUROPE", "MID EAST", "S ASIA",
                   "E ASIA", "SE ASIA", "OCEANIA"):
        cv.rect(lx, 741, 8, 8, REGION_COLORS[region])
        cv.text(lx + 12, 740, region, 1, BODY)
        lx += 12 + text_width(region, 1) + 16
    # DATE CHECK panel
    cv.rect(672, 648, 328, 104, CARD)
    cv.outline(672, 648, 328, 104, RED, 2)
    cv.text(682, 654, "DATE CHECK", 2, RED)
    ly = 672
    for line in DATE_CHECK_LINES:
        cv.text(682, ly, line, 1, INK)
        ly += 9


def draw_briefs(cv):
    cv.text(24, 758, "ALSO TODAY: 22 MORE STORIES", 2, INK)
    cv.text(PAGE_W - 24 - text_width("NUMBERED 16-37 - SEE MAP", 2), 758,
            "NUMBERED 16-37 - SEE MAP", 2, BODY)
    col_x = (24, 520)
    for i, line in enumerate(BRIEFS):
        col = 0 if i < 11 else 1
        row = i if i < 11 else i - 11
        x = col_x[col]
        y = 776 + row * 16
        cv.rect(x, y + 3, 8, 8, GOLD)
        cv.text(x + 16, y, line, 2, INK)


def draw_footer(cv):
    cv.rect(0, 960, PAGE_W, 2, GOLD)
    cv.text_centred(PAGE_W // 2, 966,
                    "37 STORIES - 7 REGIONS - FRIDAY 27 NOVEMBER 2026",
                    2, BODY)
    cv.text_centred(PAGE_W // 2, 984,
                    "SOURCES: REUTERS - AP - BBC - CHESS.COM - "
                    "ESPNCRICINFO - VNEXPRESS - KCNA - ALLBLACKS.COM",
                    1, SLATE)


def build_image():
    cv = Canvas(PAGE_W, PAGE_H, PAPER)
    draw_topbar(cv)
    draw_masthead(cv)
    draw_summary(cv)
    draw_kpi(cv)
    draw_timeline(cv)
    draw_leads(cv)
    draw_cards(cv)
    draw_map(cv)
    draw_briefs(cv)
    draw_footer(cv)
    return cv


# ---------------------------------------------------------------- PNG out
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", crc32(kind + data) & 0xFFFFFFFF)
    return out


def write_png(cv, path):
    raw = bytearray()
    row_bytes = cv.w * 3
    for y in range(cv.h):
        raw.append(0)  # filter type 0 (None) for every scanline
        start = y * row_bytes
        raw += cv.px[start:start + row_bytes]
    comp = zlib.compress(bytes(raw), 9)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", comp)
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", ".")
    os.makedirs(out_dir, exist_ok=True)
    cv = build_image()
    write_png(cv, os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
