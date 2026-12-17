#!/usr/bin/env python3
"""Brewed to Perfection: a sleepy owl barista's first crooked-heart latte.

Pure stdlib, deterministic. Draws a cozy storybook scene at 2x and
box-downsamples to a 1024x1024 PNG at /output/entry.png.
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024
CW, CH = W * SS, H * SS


def C(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def blend(self, x, y, col, a=1.0):
        if 0 <= x < CW and 0 <= y < CH:
            i = (y * CW + x) * 3
            if a >= 1.0:
                self.px[i], self.px[i + 1], self.px[i + 2] = col
            else:
                b = 1.0 - a
                self.px[i] = int(col[0] * a + self.px[i] * b)
                self.px[i + 1] = int(col[1] * a + self.px[i + 1] * b)
                self.px[i + 2] = int(col[2] * a + self.px[i + 2] * b)

    def hline(self, x0, x1, y, col, a=1.0):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(CW - 1, int(round(x1)))
        if x1 < x0:
            return
        if a >= 1.0:
            row = bytes(col) * (x1 - x0 + 1)
            i = (y * CW + x0) * 3
            self.px[i:i + len(row)] = row
        else:
            for x in range(x0, x1 + 1):
                self.blend(x, y, col, a)

    def rect(self, x0, y0, x1, y1, col, a=1.0):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self.hline(x0 * SS, x1 * SS - 1, y, col, a)

    def ellipse(self, cx, cy, rx, ry, col, a=1.0, rot=0.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        cr, sr = math.cos(rot), math.sin(rot)
        ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2)
        exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2)
        for y in range(int(cy - exty), int(cy + exty) + 1):
            dy = y - cy
            # solve quadratic for x span in rotated frame
            # ((dx cr + dy sr)/rx)^2 + ((-dx sr + dy cr)/ry)^2 = 1
            A = (cr / rx) ** 2 + (sr / ry) ** 2
            B = 2 * dy * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
            Cc = (dy * sr / rx) ** 2 + (dy * cr / ry) ** 2 - 1
            disc = B * B - 4 * A * Cc
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            self.hline(cx + (-B - sq) / (2 * A), cx + (-B + sq) / (2 * A), y, col, a)

    def circle(self, cx, cy, r, col, a=1.0):
        self.ellipse(cx, cy, r, r, col, a)

    def poly(self, pts, col, a=1.0):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.hline(nodes[i], nodes[i + 1], y, col, a)

    def line(self, x0, y0, x1, y1, w, col, a=1.0):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, col, a)

    def curve(self, pts, w, col, a=1.0):
        # Catmull-Rom through pts
        p = [pts[0]] + list(pts) + [pts[-1]]
        for i in range(1, len(p) - 2):
            for j in range(24):
                t = j / 24
                t2, t3 = t * t, t * t * t
                xy = []
                for k in (0, 1):
                    xy.append(0.5 * ((2 * p[i][k]) + (-p[i - 1][k] + p[i + 1][k]) * t
                                     + (2 * p[i - 1][k] - 5 * p[i][k] + 4 * p[i + 1][k] - p[i + 2][k]) * t2
                                     + (-p[i - 1][k] + 3 * p[i][k] - 3 * p[i + 1][k] + p[i + 2][k]) * t3))
                self.circle(xy[0], xy[1], w / 2, col, a)
        self.circle(pts[-1][0], pts[-1][1], w / 2, col, a)

    def ring(self, cx, cy, rx, ry, w, col, a=1.0, a0=0.0, a1=2 * math.pi):
        steps = max(24, int(abs(a1 - a0) * max(rx, ry) * SS / 2))
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            self.circle(cx + rx * math.cos(t), cy + ry * math.sin(t), w / 2, col, a)

    def gradient(self, top, bottom, y0=0, y1=H):
        for yy in range(int(y0 * SS), int(y1 * SS)):
            t = (yy / SS - y0) / max(1, (y1 - y0))
            col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.hline(0, CW - 1, yy, col)


def heart_pts(cx, cy, s, rot=0.0, squash=1.0, bend=0.0, wobble=0.0):
    """Parametric heart; bend/wobble make it hilariously crooked."""
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(140):
        t = 2 * math.pi * i / 140
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        x, y = x / 17.0, -y / 17.0
        # lopsided: left lobe swells, right side pinches; tip bends sideways
        if x < 0:
            x *= 1.28
            y -= 0.10 * (-x)
        else:
            x *= 0.72
            y += 0.16 * x
        if y > 0.25:
            x += bend * (y - 0.25)
        r = 1.0 + wobble * math.sin(5 * t + 1.3)
        x, y = x * r * s, y * r * s * squash
        pts.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
    return pts



INK = C("4a2e22")
CREAM = C("fff3da")
MILK = C("fffaf0")


def draw(cv):
    # ---- cozy cafe wall, dawn window, shelf, lamp ----
    cv.gradient(C("f9e3bb"), C("eec493"), 0, 820)
    cv.rect(0, 812, W, H, C("8a5a38"))
    # arched window (dawn glow behind the owl)
    cv.ellipse(185, 215, 128, 150, C("7a4a2e"))
    cv.rect(57, 215, 313, 430, C("7a4a2e"))
    cv.ellipse(185, 215, 112, 134, C("ffd9a0"))
    cv.rect(73, 215, 297, 414, C("ffd9a0"))
    cv.circle(185, 300, 62, C("ffb877"))
    cv.circle(185, 300, 44, C("ffcf8f"))
    cv.rect(73, 330, 297, 414, C("e8906d"), 0.55)
    cv.line(185, 88, 185, 414, 10, C("7a4a2e"))
    cv.line(73, 255, 297, 255, 10, C("7a4a2e"))
    cv.rect(48, 414, 322, 434, C("96683f"))
    # little shelf with jars, top right
    cv.rect(742, 238, 972, 254, C("96683f"))
    for jx, jc, jh in ((775, "c96f4a", 62), (838, "7fa383", 78), (905, "d9a441", 56)):
        cv.rect(jx - 24, 238 - jh, jx + 24, 238, C(jc))
        cv.ellipse(jx, 238 - jh, 24, 9, C(jc))
        cv.rect(jx - 16, 238 - jh - 14, jx + 16, 238 - jh, C("7a4a2e"))
        cv.rect(jx - 24, 205, jx - 12, 238, C("ffffff"), 0.20)
    # hanging lamp glow
    cv.line(560, 0, 560, 92, 6, INK)
    cv.poly([(505, 150), (615, 150), (582, 92), (538, 92)], C("b5502f"))
    cv.circle(560, 158, 20, C("ffe9a8"))
    cv.circle(560, 165, 95, C("ffdf9e"), 0.16)
    cv.circle(560, 165, 60, C("ffdf9e"), 0.16)
    # counter top + front panels
    cv.rect(0, 792, W, 838, C("a9744a"))
    cv.rect(0, 792, W, 806, C("c08a58"))
    for px in (90, 330, 570, 810):
        cv.rect(px, 862, px + 170, 982, C("7c4f2e"))
        cv.rect(px + 10, 872, px + 160, 972, C("8a5a38"))

    # soft shadows on the counter
    cv.ellipse(355, 812, 185, 26, C("6e4526"), 0.45)
    cv.ellipse(705, 928, 265, 30, C("6e4526"), 0.45)

    # ---- the giant mug (drawn before owl wing / pitcher) ----
    mugx, mugtop = 705, 688
    # saucer
    cv.ellipse(mugx, 930, 275, 30, C("e8dcc4"))
    cv.ellipse(mugx, 924, 275, 30, C("f7ecd4"))
    cv.ellipse(mugx, 926, 190, 19, C("e0d0ae"))
    cv.ring(925, 800, 78, 92, 34, INK)                 # handle outline
    cv.ring(925, 800, 78, 92, 24, C("2e6f6a"))
    cv.poly([(mugx - 232, mugtop), (mugx + 232, mugtop),
             (mugx + 198, 918), (mugx - 198, 918)], INK)
    cv.poly([(mugx - 222, mugtop), (mugx + 222, mugtop),
             (mugx + 189, 910), (mugx - 189, 910)], C("358079"))
    cv.poly([(mugx - 222, mugtop), (mugx - 150, mugtop),
             (mugx - 128, 910), (mugx - 189, 910)], C("ffffff"), 0.13)
    cv.ellipse(mugx, 912, 192, 20, C("265e59"))
    # coffee surface + foam ring
    cv.ellipse(mugx, mugtop, 232, 88, INK)
    cv.ellipse(mugx, mugtop, 224, 82, C("f3e2c2"))
    cv.ellipse(mugx, mugtop, 210, 74, C("6b3d22"))
    cv.ellipse(mugx - 40, mugtop - 10, 150, 50, C("7d4a2a"), 0.7)
    # THE crooked heart: one fat lobe, one pinched, tip bent, wobbly edge
    heart = heart_pts(mugx - 10, mugtop - 4, 98, rot=-0.13, squash=0.74,
                      bend=0.55, wobble=0.02)
    cv.poly(heart, MILK)
    # foam splats that escaped the heart
    for sx, sy, sr in ((mugx + 128, mugtop + 26, 13), (mugx + 158, mugtop + 6, 8),
                       (mugx - 168, mugtop + 18, 10), (mugx + 96, mugtop - 38, 7)):
        cv.ellipse(sx, sy, sr, sr * 0.55, MILK)
    # a drip escaping over the rim, down the mug front
    cv.curve([(mugx + 150, mugtop + 52), (mugx + 158, mugtop + 105),
              (mugx + 146, mugtop + 150)], 17, MILK)
    cv.circle(mugx + 146, mugtop + 158, 13, MILK)

    # ---- tiny owl barista, leaning in with total concentration ----
    # ruffled ear tufts (one standing, one flopped over)
    cv.poly([(232, 300), (206, 196), (258, 244), (288, 186), (322, 258), (300, 330)], INK)
    cv.poly([(240, 292), (220, 216), (262, 252), (288, 210), (314, 260), (296, 318)], C("8a5a3b"))
    cv.poly([(452, 262), (528, 214), (506, 286), (560, 272), (500, 340), (452, 330)], INK)
    cv.poly([(458, 272), (514, 232), (498, 290), (540, 280), (492, 326), (458, 318)], C("8a5a3b"))
    # body
    cv.ellipse(360, 560, 188, 258, INK, rot=0.06)
    cv.ellipse(360, 560, 178, 248, C("96683f"), rot=0.06)
    # speckled wing folded at her side (holding a towel)
    cv.ellipse(205, 610, 62, 150, INK, rot=0.28)
    cv.ellipse(208, 608, 53, 141, C("7c4f2e"), rot=0.28)
    for wy in (540, 600, 660):
        cv.curve([(178, wy), (208, wy + 26), (238, wy)], 7, C("96683f"), 0.8)
    # cream belly
    cv.ellipse(378, 640, 128, 172, CREAM, rot=0.05)
    # sage apron over the belly: bib, skirt, straps, pocket, side bow
    cv.poly([(300, 512), (462, 500), (512, 800), (268, 806)], C("7fa383"))
    cv.poly([(300, 512), (462, 500), (476, 610), (288, 620)], C("8fb596"))
    cv.line(318, 516, 292, 440, 17, C("6d8f73"))
    cv.line(446, 504, 468, 432, 17, C("6d8f73"))
    cv.rect(268, 640, 512, 660, C("6d8f73"))
    cv.poly([(348, 690), (436, 686), (428, 768), (356, 770)], C("6d8f73"))
    cv.poly([(348, 690), (436, 686), (434, 712), (350, 714)], C("5d7f63"))
    cv.ellipse(392, 676, 15, 20, C("6b3d22"), rot=0.4)   # coffee bean in pocket
    cv.curve([(386, 660), (398, 676), (388, 692)], 4, C("f3e2c2"))
    cv.circle(510, 650, 12, C("c96f4a"))
    # feet: one planted, one up on tiptoe with effort
    cv.ellipse(300, 816, 46, 17, C("e08a3c"))
    for tx in (268, 300, 332):
        cv.circle(tx, 826, 13, C("e08a3c"))
    cv.ellipse(448, 816, 44, 16, C("e08a3c"))
    for tx in (418, 448, 478):
        cv.circle(tx, 826, 12, C("e08a3c"))

    # face: cream heart-shaped disc, ruffled cheeks
    cv.ellipse(372, 398, 152, 132, INK)
    cv.ellipse(372, 398, 143, 123, C("f7e7c8"))
    cv.ellipse(318, 372, 74, 78, C("fff3da"))
    cv.ellipse(432, 372, 74, 78, C("fff3da"))
    for cx0, cy0, sgn in ((238, 452, -1), (508, 440, 1)):
        for k in range(3):
            cv.poly([(cx0, cy0 + k * 26), (cx0 + sgn * 44, cy0 + 12 + k * 26),
                     (cx0 + sgn * 6, cy0 + 30 + k * 26)], C("96683f"))
    # drooping bandana cap, knot flopped to one side
    cv.ellipse(366, 286, 138, 46, C("6d8f73"), rot=-0.05)
    cv.ellipse(366, 272, 128, 40, C("7fa383"), rot=-0.05)
    cv.ellipse(366, 262, 118, 34, C("8fb596"), rot=-0.05)
    for dx in (-78, -26, 28, 80):
        cv.circle(366 + dx, 258 - abs(dx) // 8, 8, C("f3e2c2"), 0.9)
    cv.poly([(486, 268), (548, 306), (512, 344), (478, 308)], C("7fa383"))
    cv.circle(520, 330, 13, C("f3e2c2"))

    # LEFT eye: half-shut under a heavy drooping lid (the sleepy one)
    cv.ellipse(318, 392, 47, 52, C("ffffff"))
    cv.ellipse(326, 406, 30, 34, C("b5762a"))
    cv.ellipse(328, 410, 17, 20, C("2e1c12"))
    cv.circle(320, 398, 6, C("ffffff"))
    lid = [(318 + 47 * math.cos(math.pi + math.pi * i / 20),
            392 + 52 * math.sin(math.pi + math.pi * i / 20)) for i in range(21)]
    lid += [(366 - 96 * i / 20, 406 + 16 * math.sin(math.pi * i / 20) + 2 * i / 20)
            for i in range(21)]
    cv.poly(lid, C("e8cf9f"))
    cv.curve([(274, 408), (318, 424), (364, 408)], 8, INK)
    for lx, ly in ((296, 416), (326, 422)):
        cv.line(lx, ly, lx - 3, ly + 11, 5, INK)
    cv.curve([(282, 336), (322, 328), (360, 338)], 10, C("7c4f2e"))
    # RIGHT eye: wide open, staring down at the heart in disbelief
    cv.ellipse(438, 388, 50, 56, C("ffffff"))
    cv.ellipse(452, 408, 32, 37, C("b5762a"))
    cv.ellipse(456, 414, 18, 22, C("2e1c12"))
    cv.circle(448, 400, 7, C("ffffff"))
    cv.circle(464, 426, 4, C("ffffff"), 0.9)
    cv.ring(438, 388, 50, 56, 7, INK, a0=math.pi * 1.05, a1=math.pi * 1.95)
    cv.curve([(398, 318), (446, 300), (486, 320)], 11, C("7c4f2e"))
    # blush + tiny open beak (a small sleepy 'oh')
    cv.ellipse(272, 462, 34, 19, C("f2a18a"), 0.75)
    cv.ellipse(486, 452, 34, 19, C("f2a18a"), 0.75)
    cv.poly([(358, 448), (398, 448), (378, 478)], C("e08a3c"))
    cv.poly([(362, 452), (394, 452), (378, 474)], C("c96f2a"))
    cv.ellipse(378, 486, 13, 16, C("8a4a2a"))
    cv.ellipse(378, 492, 8, 9, C("d97b6c"))
    # one stray ruffled feather drifting off
    cv.ellipse(150, 520, 16, 34, C("c89a68"), rot=0.7)
    cv.line(138, 496, 164, 546, 4, C("8a5a3b"))

    # ---- wing stretched out, gripping the milk pitcher ----
    cv.curve([(486, 576), (560, 526), (610, 482)], 76, INK)
    cv.curve([(486, 576), (560, 526), (610, 482)], 64, C("7c4f2e"))
    for wy in (0, 1, 2):
        cv.curve([(528 + wy * 26, 548 - wy * 22), (560 + wy * 24, 522 - wy * 20),
                  (592 + wy * 20, 500 - wy * 16)], 6, C("96683f"), 0.85)

    # tilted steel pitcher, spout over the mug
    px, py, rot = 668, 452, -0.62
    cr, sr = math.cos(rot), math.sin(rot)

    def P(x, y):
        return (px + x * cr - y * sr, py + x * sr + y * cr)

    body = [P(-72, -78), P(72, -78), P(56, 88), P(-56, 88)]
    cv.poly([(x + 4, y + 5) for x, y in body], INK)
    cv.poly(body, C("b9c6cc"))
    cv.poly([P(-72, -78), P(-30, -78), P(-24, 88), P(-56, 88)], C("ffffff"), 0.35)
    cv.poly([P(38, -78), P(72, -78), P(56, 88), P(30, 88)], C("8fa3ab"), 0.8)
    top = [P(-72 + 144 * i / 40, -78 - 20 * math.sin(math.pi * i / 40)) for i in range(41)]
    cv.poly(top + [P(72, -78), P(-72, -78)], C("d7e2e6"))
    milk_top = [P(-58 + 116 * i / 40, -80 - 13 * math.sin(math.pi * i / 40)) for i in range(41)]
    cv.poly(milk_top + [P(58, -80), P(-58, -80)], MILK)
    spout = [P(66, -84), P(128, -58), P(84, -30), P(60, -44)]
    cv.poly(spout, C("a7b8bf"))
    cv.poly([P(66, -84), P(128, -58), P(96, -52)], MILK)
    hx, hy = P(-86, -6)
    cv.ring(hx, hy, 34, 52, 17, INK)
    cv.ring(hx, hy, 34, 52, 11, C("8fa3ab"))
    # feather fingers wrapped round the handle
    for fx, fy in ((604, 472), (596, 498), (604, 524)):
        cv.ellipse(fx, fy, 13, 21, C("7c4f2e"), rot=0.5)
        cv.ellipse(fx - 2, fy - 3, 8, 15, C("96683f"), rot=0.5)

    # the careful milk stream, wobbling slightly off aim
    sx, sy = P(122, -54)
    cv.curve([(sx - 4, sy + 8), (sx + 12, sy + 82), (mugx + 34, mugtop - 62),
              (mugx + 22, mugtop - 14)], 15, MILK)
    cv.curve([(sx - 4, sy + 8), (sx + 8, sy + 78), (mugx + 28, mugtop - 60)], 6, C("ffffff"))
    for dx, dy, dr in ((sx + 52, sy + 96, 8), (mugx + 62, mugtop - 96, 6),
                       (mugx - 6, mugtop - 44, 5)):
        cv.circle(dx, dy, dr, MILK)
    cv.ellipse(mugx + 22, mugtop - 12, 30, 9, MILK)
    # steam curls rising past her face (why she is squinting)
    cv.poly(heart, MILK)
    for gx, gy, gs in ((852, 596, 0.85),):
        cv.curve([(gx, gy), (gx - 26 * gs, gy - 52 * gs), (gx + 22 * gs, gy - 104 * gs),
                  (gx - 8 * gs, gy - 158 * gs)], 13, C("ffffff"), 0.55)
    # sleepy bubble at the corner of her beak
    cv.circle(416, 500, 17, C("cfe4ea"), 0.55)
    cv.circle(410, 493, 6, C("ffffff"), 0.9)


def save_png(cv, path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                i = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    j = i + dx * 3
                    r += cv.px[j]
                    g += cv.px[j + 1]
                    b += cv.px[j + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    cv = Canvas()
    draw(cv)
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    print("wrote", out, save_png(cv, out), "bytes")


if __name__ == "__main__":
    main()
