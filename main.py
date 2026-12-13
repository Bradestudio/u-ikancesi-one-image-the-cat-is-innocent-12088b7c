#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A single-frame flat illustration drawn entirely with the Python standard
library: an orange tabby sits bolt upright, halo tilted, eyes huge and
blameless -- while one front paw is bright blue and a trail of blue
pawprints leads straight from the tipped-over paint can to that paw.

Rendered at 2x and box-downsampled for clean anti-aliased edges.
Writes /output/entry.png (1024x1024).
"""

import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2                      # supersampling factor
CW, CH = W * SS, H * SS    # canvas size


def C(hexstr, a=255):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def _blend_row(self, y, x0, x1, col):
        if y < 0 or y >= CH:
            return
        x0 = max(0, x0)
        x1 = min(CW - 1, x1)
        if x1 < x0:
            return
        r, g, b, a = col
        base = y * CW * 3
        if a >= 255:
            seg = bytes((r, g, b)) * (x1 - x0 + 1)
            self.px[base + x0 * 3: base + (x1 + 1) * 3] = seg
        else:
            ia = 255 - a
            for x in range(x0, x1 + 1):
                i = base + x * 3
                self.px[i] = (r * a + self.px[i] * ia) // 255
                self.px[i + 1] = (g * a + self.px[i + 1] * ia) // 255
                self.px[i + 2] = (b * a + self.px[i + 2] * ia) // 255

    def poly(self, pts, col):
        """Filled polygon (scanline, even-odd). Points in output coords."""
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(CH - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x1, y1e = pts[i]
                x2, y2e = pts[(i + 1) % n]
                if (y1e <= yc < y2e) or (y2e <= yc < y1e):
                    nodes.append(x1 + (yc - y1e) * (x2 - x1) / (y2e - y1e))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._blend_row(y, int(math.ceil(nodes[i] - 0.5)),
                                int(math.floor(nodes[i + 1] - 0.5)), col)

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0, seg=72):
        ca, sa = math.cos(rot), math.sin(rot)
        pts = []
        for i in range(seg):
            t = 2 * math.pi * i / seg
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.poly(pts, col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def ring(self, cx, cy, rx, ry, width, col, rot=0.0, seg=96):
        """Elliptical ring drawn as a thick closed polyline."""
        ca, sa = math.cos(rot), math.sin(rot)
        pts = []
        for i in range(seg + 1):
            t = 2 * math.pi * i / seg
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.thick_line(pts, width, col)

    def thick_line(self, pts, width, col, cap=True):
        """Polyline with round joins/caps, as offset polygon + joint discs."""
        hw = width / 2.0
        left, right = [], []
        for i, (x, y) in enumerate(pts):
            if i == 0:
                dx, dy = pts[1][0] - x, pts[1][1] - y
            elif i == len(pts) - 1:
                dx, dy = x - pts[i - 1][0], y - pts[i - 1][1]
            else:
                dx, dy = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln, dx / ln
            left.append((x + nx * hw, y + ny * hw))
            right.append((x - nx * hw, y - ny * hw))
        self.poly(left + right[::-1], col)
        for x, y in pts[1:-1]:
            self.circle(x, y, hw, col)
        if cap:
            self.circle(pts[0][0], pts[0][1], hw, col)
            self.circle(pts[-1][0], pts[-1][1], hw, col)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col, seg=48):
        pts = []
        for i in range(seg + 1):
            t = a0 + (a1 - a0) * i / seg
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.thick_line(pts, width, col)

    def rrect(self, x, y, w, h, r, col, rot=0.0):
        cx, cy = x + w / 2, y + h / 2
        ca, sa = math.cos(rot), math.sin(rot)
        pts = []
        for ccx, ccy, a0 in ((x + w - r, y + r, -math.pi / 2),
                             (x + w - r, y + h - r, 0.0),
                             (x + r, y + h - r, math.pi / 2),
                             (x + r, y + r, math.pi)):
            for i in range(13):
                t = a0 + (math.pi / 2) * i / 12
                px, py = ccx + r * math.cos(t), ccy + r * math.sin(t)
                dx, dy = px - cx, py - cy
                pts.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca))
        self.poly(pts, col)

    def vgrad(self, y0, y1, col_top, col_bot):
        for y in range(int(y0 * SS), int(y1 * SS)):
            t = (y / SS - y0) / max(1.0, (y1 - y0))
            col = tuple(int(col_top[i] + (col_bot[i] - col_top[i]) * t)
                        for i in range(3)) + (255,)
            self._blend_row(y, 0, CW - 1, col)


def bezier(p0, p1, p2, p3, seg=40):
    pts = []
    for i in range(seg + 1):
        t = i / seg
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def write_png(path, cv):
    """Box-downsample SSx and encode a PNG with zlib only."""
    raw = bytearray()
    px = cv.px
    for y in range(H):
        raw.append(0)
        row0 = (y * SS) * CW * 3
        row1 = (y * SS + 1) * CW * 3
        for x in range(W):
            i0 = row0 + x * SS * 3
            i1 = row1 + x * SS * 3
            for ch in range(3):
                raw.append((px[i0 + ch] + px[i0 + 3 + ch] +
                            px[i1 + ch] + px[i1 + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- palette
WALL_T, WALL_B = C("#F8EAD2"), C("#F0DCBA")
FLOOR_T, FLOOR_B = C("#D29A68"), C("#BE7F4E")
PLANK = C("#A96F40", 120)
BASEBOARD = C("#FFF7EA")
SHADOW = C("#7A4A26", 80)
ORANGE = C("#F29B38")
ORANGE_D = C("#DE7F24")
STRIPE = C("#C96A1B")
CREAM = C("#FFF3E0")
PINK = C("#F6A5B8")
NOSE = C("#E86A7E")
INK = C("#2B1B12")
BROWN = C("#8A5A33")
BLUE = C("#2456E6")
BLUE_D = C("#1B41B4")
BLUE_L = C("#8FB0FF")
SILVER = C("#C9CDD6")
SILVER_D = C("#9AA0AE")
GOLD = C("#F2C14E")
GOLD_L = C("#FFE29A")


def pawprint(cv, cx, cy, ang, s=1.0):
    """One blue pawprint, toes pointing along ang."""
    ca, sa = math.cos(ang), math.sin(ang)

    def place(dx, dy):
        return (cx + (dx * ca - dy * sa) * s, cy + (dx * sa + dy * ca) * s)

    px, py = place(0, 6)
    cv.ellipse(px, py, 20 * s, 15 * s, BLUE, rot=ang)
    for dx, dy, r in ((-27, -15, 8.5), (-10, -26, 9.5), (9, -26, 9.5), (26, -14, 8.5)):
        tx, ty = place(dx, dy)
        cv.circle(tx, ty, r * s, BLUE)


def draw_room(cv):
    cv.vgrad(0, 690, WALL_T, WALL_B)
    cv.vgrad(690, H, FLOOR_T, FLOOR_B)
    cv.poly([(0, 656), (W, 656), (W, 690), (0, 690)], BASEBOARD)
    cv.poly([(0, 688), (W, 688), (W, 694), (0, 694)], C("#D9BE97"))
    for y in (762, 838, 918):
        cv.poly([(0, y), (W, y), (W, y + 4), (0, y + 4)], PLANK)
    for x, y in ((180, 694), (560, 694), (900, 694), (360, 766),
                 (760, 766), (120, 842), (520, 842), (880, 842),
                 (300, 922), (700, 922)):
        cv.poly([(x, y), (x + 4, y), (x + 4, y + 68), (x, y + 68)], PLANK)
    # framed picture of a fish -- the cat's favourite art, hung straight
    cv.rrect(96, 108, 252, 196, 10, C("#B07B4F"))
    cv.rrect(114, 126, 216, 160, 6, C("#DCEEF2"))
    cv.ellipse(214, 206, 62, 34, C("#7FB6C9"))
    cv.poly([(268, 206), (306, 176), (306, 236)], C("#7FB6C9"))
    cv.circle(182, 196, 7, C("#FFFFFF"))
    cv.circle(183, 197, 3.5, INK)
    for bx, by, br in ((140, 160, 8), (162, 142, 6), (292, 152, 7)):
        cv.ring(bx, by, br, br, 3, C("#FFFFFF", 160))


def draw_paint(cv):
    # shadows first so the blue sits on top
    cv.ellipse(180, 888, 175, 30, SHADOW)
    cv.ellipse(715, 918, 255, 36, SHADOW)
    # spilled puddle
    cv.ellipse(320, 850, 132, 36, BLUE)
    cv.ellipse(238, 832, 86, 29, BLUE)
    cv.ellipse(402, 866, 62, 22, BLUE)
    cv.ellipse(292, 838, 52, 11, C("#FFFFFF", 70))
    cv.ellipse(368, 858, 30, 7, C("#FFFFFF", 55))
    # stream from the can mouth into the puddle
    cv.thick_line(bezier((252, 806), (262, 838), (250, 848), (238, 856), 20),
                  30, BLUE)
    # splatters
    for x, y, r in ((452, 828, 7), (472, 852, 5), (430, 884, 6),
                    (196, 884, 6), (128, 862, 5), (500, 812, 4)):
        cv.circle(x, y, r, BLUE)
    # pawprint trail: puddle -> the cat's blue paw, gentle S-curve
    trail = [(468, 932, 0.62), (544, 968, 0.20), (600, 950, -0.42)]
    # alternate prints either side of the path, toes toward the cat
    offsets = [(0, -10), (0, 8), (0, -6)]
    for (x, y, ang), (ox, oy) in zip(trail, offsets):
        pawprint(cv, x + ox, y + oy, ang, 1.28)
    # tipped-over can, mouth facing the puddle
    cv.rrect(58, 706, 196, 158, 26, SILVER, rot=0.10)
    cv.rrect(58, 748, 196, 66, 10, BLUE, rot=0.10)
    cv.rrect(58, 748, 196, 16, 8, BLUE_L, rot=0.10)
    cv.ellipse(250, 800, 27, 76, SILVER_D, rot=0.10)
    cv.ellipse(252, 800, 19, 64, BLUE_D, rot=0.10)
    cv.ellipse(254, 800, 13, 52, BLUE, rot=0.10)
    cv.ellipse(248, 764, 6, 20, C("#FFFFFF", 90), rot=0.10)
    # handle flopped on the floor
    cv.arc(150, 884, 74, 20, 0.15 * math.pi, 0.95 * math.pi, 7, SILVER_D)
    # paint drip running down the can's side
    cv.thick_line([(96, 812), (100, 848)], 13, BLUE)
    cv.circle(100, 856, 10, BLUE)


def draw_cat(cv):
    cx = 715
    # tail curling around the right side, tip resting in front
    tail = bezier((868, 806), (986, 832), (986, 924), (928, 936), 36)
    cv.thick_line(tail, 52, ORANGE)
    for t in (0.55, 0.72, 0.88):
        i = int(t * (len(tail) - 1))
        x, y = tail[i]
        cv.thick_line([(x - 4, y - 22), (x + 6, y + 22)], 13, STRIPE)
    cv.circle(tail[-1][0], tail[-1][1], 24, CREAM)

    # haunches and pear-shaped sitting body
    cv.ellipse(cx, 812, 222, 122, ORANGE_D)
    body = (bezier((648, 512), (556, 620), (540, 780), (566, 900), 30)
            + bezier((566, 900), (660, 928), (782, 928), (866, 900), 20)[1:]
            + bezier((866, 900), (892, 780), (876, 620), (784, 512), 30)[1:]
            + bezier((784, 512), (742, 478), (690, 478), (648, 512), 16)[1:])
    cv.poly(body, ORANGE)
    # front legs flanking the chest, tops tucked into the body
    cv.thick_line([(636, 586), (646, 884)], 64, ORANGE_D)
    cv.thick_line([(794, 586), (784, 884)], 64, ORANGE_D)
    # cream chest bib between the legs
    cv.ellipse(cx, 712, 84, 158, CREAM)
    cv.ellipse(cx, 596, 64, 66, CREAM)

    # hind paws peeking out at the sides, slightly behind
    cv.ellipse(532, 874, 50, 26, CREAM)
    cv.ellipse(900, 874, 50, 26, CREAM)
    for px in (532, 900):
        for dx in (-16, 13):
            cv.thick_line([(px + dx, 861), (px + dx, 876)], 5, C("#D9B98F"))

    # front paws, neatly together -- the left one is BLUE
    cv.ellipse(784, 910, 55, 32, CREAM)                    # innocent paw
    for dx in (-19, 15):
        cv.thick_line([(784 + dx, 894), (784 + dx, 910)], 5, C("#D9B98F"))
    cv.ellipse(648, 914, 58, 34, BLUE)                     # the evidence
    for dx in (-20, 14):
        cv.thick_line([(648 + dx, 896), (648 + dx, 913)], 5, BLUE_D)

    # ears
    cv.poly([(586, 348), (598, 196), (700, 282)], ORANGE)
    cv.poly([(844, 348), (832, 196), (730, 282)], ORANGE)
    cv.poly([(612, 322), (620, 238), (676, 292)], PINK)
    cv.poly([(818, 322), (810, 238), (754, 292)], PINK)

    # head
    cv.ellipse(cx, 418, 182, 164, ORANGE)
    cv.ellipse(cx - 148, 492, 52, 44, ORANGE)   # cheek fluff
    cv.ellipse(cx + 148, 492, 52, 44, ORANGE)
    # forehead stripes
    for dx, tilt in ((-52, -0.35), (0, 0.0), (52, 0.35)):
        cv.thick_line([(cx + dx, 268), (cx + dx + tilt * 30, 318)], 14, STRIPE)
    # muzzle
    cv.ellipse(cx, 500, 100, 64, CREAM)

    # huge blameless eyes, gazing up at the viewer
    for ex in (cx - 70, cx + 70):
        cv.circle(ex, 428, 37, INK)
        cv.circle(ex - 12, 412, 13, C("#FFFFFF"))
        cv.circle(ex + 13, 444, 6, C("#FFFFFF", 200))
        cv.arc(ex, 424, 44, 42, 1.08 * math.pi, 1.92 * math.pi, 8, BROWN, seg=24)
        # raised innocent brows
        cv.arc(ex, 372, 40, 26, 1.15 * math.pi, 1.85 * math.pi, 8, STRIPE, seg=24)

    # blush
    cv.ellipse(cx - 122, 492, 30, 17, C("#F6A5B8", 110))
    cv.ellipse(cx + 122, 492, 30, 17, C("#F6A5B8", 110))

    # nose and tiny prim mouth
    cv.poly([(cx - 19, 482), (cx + 19, 482), (cx, 504)], NOSE)
    cv.arc(cx - 17, 502, 18, 14, 0.08 * math.pi, 0.92 * math.pi, 6, BROWN, seg=20)
    cv.arc(cx + 17, 502, 18, 14, 0.08 * math.pi, 0.92 * math.pi, 6, BROWN, seg=20)

    # whiskers
    for flip in (-1, 1):
        for dy, tilt in ((-16, -14), (2, 0), (20, 15)):
            x0 = cx + flip * 62
            cv.thick_line([(x0, 492 + dy),
                           (cx + flip * 196, 492 + dy + tilt)], 5,
                          C("#C9A06B"))

    # the halo, tilted just a little too casually
    cv.ellipse(cx, 158, 122, 38, C("#FFE9B0", 80), rot=-0.09)
    cv.ring(cx, 158, 94, 26, 14, GOLD, rot=-0.09)
    cv.arc(cx, 158, 94, 26, 1.12 * math.pi, 1.72 * math.pi, 6, GOLD_L, seg=28)


def main():
    cv = Canvas()
    draw_room(cv)
    draw_paint(cv)
    draw_cat(cv)
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    try:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        n = write_png(out, cv)
    except OSError:
        out = os.path.join(os.getcwd(), "entry.png")
        n = write_png(out, cv)
    print(f"wrote {out} ({n} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
