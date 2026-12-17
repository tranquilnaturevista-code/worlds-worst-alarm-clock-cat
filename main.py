#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat.

Draws one caption-free picture deterministically and writes it to
/output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).

The gag: an enormous, blissfully asleep orange cat has draped one heavy
paw straight onto the snooze button of a tiny alarm clock. The clock is
squashed flat, bells wobbling, sweat flying, both little arms straining
to lift the paw -- and the cat, sleep mask pushed up on its forehead,
has not even opened an eye.

Only the Python standard library is used (no Pillow, no network), so the
program runs the same in any python3.13 sandbox. Shapes are rasterised
at 2x and box-downsampled for anti-aliasing; the PNG is encoded by hand
with zlib. Two runs produce byte-identical output. No text, letters or
numbers appear anywhere in the picture -- the clock face has plain tick
dots and two drooping hands.
"""

import math
import os
import struct
import zlib
from pathlib import Path

W = H = 1024
SS = 2                      # supersampling factor
SW, SH = W * SS, H * SS

# Palette -------------------------------------------------------------
INK = (43, 32, 54)          # outlines
WALL_TOP = (38, 48, 92)     # deep indigo
WALL_BOT = (84, 92, 140)
FLOOR = (58, 44, 82)
HALO = (250, 214, 140)      # pale morning sun disc
RUG = (122, 82, 150)
RUG_IN = (148, 106, 176)
CUSHION = (38, 150, 160)    # teal bed
CUSHION_D = (28, 118, 130)
CAT = (245, 150, 55)        # orange
CAT_D = (214, 110, 32)      # stripes / shading
CAT_L = (255, 205, 150)     # muzzle, belly, paw pads area
PINK = (244, 130, 150)
MASK = (70, 110, 210)       # sleep mask
MASK_D = (50, 84, 170)
CLOCK = (226, 62, 72)       # red clock body
CLOCK_D = (178, 40, 54)
FACE = (255, 244, 214)      # cream dial
BELL = (250, 190, 60)       # brass bells
SWEAT = (140, 210, 250)
WHITE = (255, 255, 255)


class Canvas:
    def __init__(self):
        self.px = bytearray(SW * SH * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= SH:
            return
        x0 = max(0, int(x0))
        x1 = min(SW - 1, int(x1))
        if x1 < x0:
            return
        row = y * SW * 3
        self.px[row + x0 * 3: row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def gradient(self, top, bottom, y0=0, y1=H):
        for y in range(int(y0 * SS), int(y1 * SS)):
            t = (y / SS - y0) / max(1.0, (y1 - y0))
            c = tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self._span(y, 0, SW - 1, c)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self._span(y, x0 * SS, x1 * SS - 1, color)

    def poly(self, pts, color):
        """Scanline polygon fill. pts in 1024-space."""
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        for y in range(max(0, int(min(ys))), min(SH - 1, int(max(ys))) + 1):
            yc = y + 0.5
            nodes = []
            for i in range(len(p)):
                x0, y0 = p[i]
                x1, y1 = p[(i + 1) % len(p)]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    nodes.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, nodes[i], nodes[i + 1], color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        if rot == 0.0:
            for y in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
                dy = (y / SS - cy) / ry
                if abs(dy) >= 1:
                    continue
                dx = rx * math.sqrt(1 - dy * dy)
                self._span(y, (cx - dx) * SS, (cx + dx) * SS, color)
        else:
            pts = []
            cr, sr = math.cos(rot), math.sin(rot)
            for i in range(72):
                a = 2 * math.pi * i / 72
                ex, ey = rx * math.cos(a), ry * math.sin(a)
                pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
            self.poly(pts, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def thick_line(self, pts, width, color):
        """Polyline with round joints/caps, stamped as small circles."""
        r = width / 2.0
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / max(1.0, r * 0.5)))
            for s in range(steps + 1):
                t = s / steps
                self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)

    def arc(self, cx, cy, r, a0, a1, width, color):
        pts = []
        n = max(8, int(abs(a1 - a0) * r / 4))
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.thick_line(pts, width, color)

    def outlined_ellipse(self, cx, cy, rx, ry, color, rot=0.0, ow=7):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
        self.ellipse(cx, cy, rx, ry, color, rot)

    def outlined_poly(self, pts, color, ow=7):
        self.poly(pts, color)
        self.thick_line(pts + [pts[0]], ow, INK)
        self.poly(pts, color)


def bez(p0, p1, p2, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def draw():
    c = Canvas()

    # --- room -------------------------------------------------------
    c.gradient(WALL_TOP, WALL_BOT, 0, 800)
    c.rect(0, 800, W, H, FLOOR)
    # pale sun disc halo behind the cat, a few short rays
    c.circle(640, 400, 330, HALO)
    for a in (math.radians(d) for d in (200, 235, 270, 305, 340)):
        c.thick_line([(640 + 355 * math.cos(a), 400 + 355 * math.sin(a)),
                      (640 + 395 * math.cos(a), 400 + 395 * math.sin(a))], 16, HALO)
    # rug + cushion bed
    c.ellipse(560, 880, 470, 120, RUG)
    c.ellipse(560, 872, 410, 96, RUG_IN)
    c.outlined_ellipse(610, 800, 380, 105, CUSHION)
    c.ellipse(610, 782, 350, 82, CUSHION_D)
    for x in range(330, 920, 84):            # cushion buttons/dots
        c.circle(x, 812, 9, CUSHION)

    # --- cat tail (behind body, curling round the front) ------------
    tail = bez((880, 720), (980, 860), (800, 905)) + bez((800, 905), (660, 940), (560, 895))[1:]
    c.thick_line(tail, 74, INK)
    c.thick_line(tail, 58, CAT)
    for t in (0.18, 0.42, 0.66, 0.88):       # tail stripes
        i = int(t * (len(tail) - 1))
        x, y = tail[i]
        c.thick_line([(x - 8, y - 26), (x + 10, y + 26)], 17, CAT_D)

    # --- cat body ----------------------------------------------------
    c.outlined_ellipse(665, 630, 330, 225, CAT, rot=-0.10, ow=8)
    c.ellipse(700, 705, 235, 135, CAT_L, rot=-0.10)          # belly
    for (x, y, r) in ((560, 470, 0.5), (680, 440, 0.25), (800, 465, -0.1), (885, 545, -0.5)):
        c.thick_line([(x - 34 * math.sin(r), y - 34 * math.cos(r)),
                      (x + 34 * math.sin(r), y + 34 * math.cos(r))], 24, CAT_D)
    # far hind paw tucked at the right
    c.outlined_ellipse(905, 770, 88, 58, CAT, rot=0.35, ow=7)
    for dx in (-34, 0, 34):
        c.thick_line([(905 + dx, 742), (905 + dx + 8, 776)], 7, INK)

    # --- cat head ----------------------------------------------------
    # ears: left upright, right flopped right over (deeply asleep)
    c.outlined_poly([(300, 400), (322, 252), (432, 340)], CAT, ow=8)
    c.poly([(330, 372), (342, 292), (402, 342)], PINK)
    c.outlined_poly([(540, 322), (668, 300), (612, 432)], CAT, ow=8)
    c.poly([(562, 348), (632, 334), (600, 406)], PINK)
    c.outlined_ellipse(462, 478, 198, 172, CAT, ow=8)
    # forehead stripes
    for dx in (-62, 0, 62):
        c.thick_line([(462 + dx, 322), (462 + dx, 368)], 20, CAT_D)
    # cheeks / muzzle
    c.ellipse(462, 560, 118, 76, CAT_L)
    c.circle(338, 540, 34, PINK)             # blush
    c.circle(586, 540, 34, PINK)
    # sleep mask pushed up on the forehead
    c.thick_line(bez((292, 424), (462, 322), (632, 424)), 26, MASK_D)
    c.outlined_ellipse(462, 368, 150, 46, MASK, rot=-0.04, ow=6)
    c.circle(462, 368, 24, HALO)             # crescent moon on the mask
    c.circle(476, 360, 20, MASK)
    # closed, blissful eyes (downward arcs)
    c.arc(382, 478, 42, math.radians(15), math.radians(165), 13, INK)
    c.arc(542, 478, 42, math.radians(15), math.radians(165), 13, INK)
    # nose + tiny contented mouth
    c.poly([(438, 528), (486, 528), (462, 556)], PINK)
    c.arc(440, 552, 24, math.radians(20), math.radians(150), 8, INK)
    c.arc(484, 552, 24, math.radians(30), math.radians(160), 8, INK)
    # whiskers, drooping with sleep
    for (x0, y0, x1, y1) in ((330, 545, 205, 520), (332, 572, 212, 580),
                              (594, 545, 719, 520), (592, 572, 712, 580)):
        c.thick_line([(x0, y0), (x1, y1)], 7, WHITE)
    # sleep bubbles drifting from the nose (no letters, just bubbles)
    for (x, y, r) in ((402, 478, 12), (356, 440, 17), (308, 388, 24)):
        c.circle(x, y, r, WHITE)
        c.circle(x - r * 0.32, y - r * 0.32, r * 0.34, SWEAT)

    # --- the tiny, hopeless alarm clock ------------------------------
    # braced little legs, knees buckling
    c.thick_line([(150, 888), (122, 940), (94, 944)], 20, INK)
    c.thick_line([(262, 888), (296, 936), (328, 938)], 20, INK)
    # bells, wobbling on bent stalks (drawn before the paw lands)
    c.thick_line([(132, 742), (100, 682)], 14, INK)
    # (the far bell is hidden under the cat's arm -- the paw covers it)
    c.outlined_ellipse(94, 662, 52, 36, BELL, rot=-0.6, ow=6)
    c.circle(78, 646, 11, WHITE)
    # vibration arcs around the bells -- it IS ringing, just muffled
    for r in (72, 100):
        c.arc(94, 662, r, math.radians(150), math.radians(255), 9, BELL)
    # snooze button on top, about to be squashed flat by the paw
    c.outlined_ellipse(207, 718, 34, 16, BELL, ow=5)
    # squashed body (wider than tall: something heavy is on it)
    c.outlined_ellipse(207, 818, 118, 88, CLOCK, ow=8)
    c.ellipse(207, 818, 94, 66, FACE)
    # plain tick dots, no numbers; hands drooping like tired arms
    for d in range(0, 360, 30):
        a = math.radians(d)
        c.circle(207 + 80 * math.cos(a), 818 + 54 * math.sin(a), 5, CLOCK_D)
    c.thick_line([(207, 830), (172, 862)], 11, INK)
    c.thick_line([(207, 830), (250, 856)], 11, INK)
    c.circle(207, 830, 9, CLOCK_D)
    # panicked face on the dial, clear of the paw: eyes up, open mouth
    c.circle(170, 782, 19, WHITE)
    c.circle(244, 782, 19, WHITE)
    c.circle(170, 771, 9, INK)
    c.circle(244, 771, 9, INK)
    c.thick_line([(148, 752), (186, 762)], 8, INK)   # worried brows
    c.thick_line([(266, 752), (228, 762)], 8, INK)
    c.ellipse(207, 878, 16, 11, INK)
    c.ellipse(207, 883, 9, 5, PINK)
    # sweat flying off
    for (x, y) in ((66, 768), (48, 838), (356, 792)):
        c.poly([(x, y - 26), (x - 15, y + 12), (x + 15, y + 12)], SWEAT)
        c.circle(x, y + 10, 15, SWEAT)
    # little arms straining up against the paw
    c.thick_line([(112, 826), (82, 752), (104, 712)], 17, INK)
    c.thick_line([(304, 826), (338, 756), (318, 716)], 17, INK)
    c.circle(106, 708, 15, CLOCK)
    c.circle(316, 712, 15, CLOCK)

    # --- the enormous paw, landing on the snooze button --------------
    arm = bez((478, 692), (362, 616), (262, 662))
    c.thick_line(arm, 112, INK)
    c.thick_line(arm, 94, CAT)
    for t in (0.3, 0.58):                    # arm stripes
        i = int(t * (len(arm) - 1))
        x, y = arm[i]
        c.thick_line([(x - 6, y - 42), (x + 14, y + 42)], 20, CAT_D)
    # paw itself, squashing the clock's top button flat
    c.outlined_ellipse(212, 674, 102, 54, CAT, rot=-0.06, ow=8)
    for dx in (-56, -4, 48):                 # toe beans peeking at the front
        c.ellipse(212 + dx, 712, 20, 14, PINK)
    for dx in (-82, -30, 22, 74):            # toe separations
        c.thick_line([(212 + dx, 688), (212 + dx + 4, 718)], 7, INK)

    # --- second front paw hugging a round pillow ----------------------
    c.outlined_ellipse(760, 742, 96, 80, MASK, rot=0.2, ow=7)
    c.circle(760, 742, 15, MASK_D)
    hug = bez((640, 690), (700, 790), (790, 800))
    c.thick_line(hug, 92, INK)
    c.thick_line(hug, 76, CAT)
    c.outlined_ellipse(812, 792, 62, 46, CAT, rot=0.3, ow=7)
    for dx in (-30, 2, 34):
        c.ellipse(812 + dx, 822, 14, 10, PINK)

    return c


def encode_png(canvas):
    """Box-downsample 2x and encode an 8-bit RGB PNG with zlib."""
    raw = bytearray()
    px = canvas.px
    stride = SW * 3
    for y in range(H):
        raw.append(0)                        # filter: none
        r0 = (2 * y) * stride
        r1 = r0 + stride
        for x in range(W):
            i = 6 * x
            for ch in range(3):
                raw.append((px[r0 + i + ch] + px[r0 + i + 3 + ch] +
                            px[r1 + i + ch] + px[r1 + i + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def main():
    data = encode_png(draw())
    assert len(data) <= 1_048_576, "image over the 1 MiB gate"
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "entry.png").write_bytes(data)
    print(f"wrote {out_dir / 'entry.png'}: {W}x{H}, {len(data)} bytes")


if __name__ == "__main__":
    main()
