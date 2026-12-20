#!/usr/bin/env python3
"""Cat on the Keyboard - Deny Everything.

A tabby caught mid-livestream: one paw raised in denial, the other still
pressing the glowing red LIVE key, speech bubble insisting "NOT ME!".
Stdlib-only deterministic 1024x1024 PNG renderer (2x supersampled).
"""
import math
import os
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
buf = bytearray(W * W * 3)


def _set(x, y, color):
    if 0 <= x < W and 0 <= y < W:
        i = (y * W + x) * 3
        buf[i:i + 3] = bytes(color)


def rect(x, y, w, h, color):
    x0, y0 = int(x * SS), int(y * SS)
    x1, y1 = int((x + w) * SS), int((y + h) * SS)
    row = bytes(color) * max(0, x1 - x0)
    for yy in range(max(0, y0), min(W, y1)):
        i = (yy * W + max(0, x0)) * 3
        buf[i:i + len(row)] = row


def vgrad(x, y, w, h, top, bottom):
    steps = int(h)
    for s in range(steps):
        t = s / max(1, steps - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        rect(x, y + s, w, 1, c)


def ellipse(cx, cy, rx, ry, color):
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        if not 0 <= yy < W:
            continue
        dy = (yy / SS - cy) / ry
        if abs(dy) > 1:
            continue
        half = rx * math.sqrt(1 - dy * dy)
        x0 = max(0, int((cx - half) * SS))
        x1 = min(W, int((cx + half) * SS))
        i = (yy * W + x0) * 3
        row = bytes(color) * max(0, x1 - x0)
        buf[i:i + len(row)] = row


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def poly(points, color):
    ys = [p[1] for p in points]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        if not 0 <= yy < W:
            continue
        y = yy / SS
        nodes = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            x0 = max(0, int(nodes[i] * SS))
            x1 = min(W, int(nodes[i + 1] * SS))
            j = (yy * W + x0) * 3
            row = bytes(color) * max(0, x1 - x0)
            buf[j:j + len(row)] = row


def line(x1, y1, x2, y2, width, color):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist * 2))
    for s in range(steps + 1):
        t = s / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color)


def arc(cx, cy, rx, ry, a0, a1, width, color):
    steps = 40
    prev = None
    for s in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * s / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], width, color)
        prev = p


def rrect(x, y, w, h, r, color):
    rect(x + r, y, w - 2 * r, h, color)
    rect(x, y + r, w, h - 2 * r, color)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, color)


FONT = {
    'A': "01110 10001 10001 11111 10001 10001 10001",
    'C': "01110 10001 10000 10000 10000 10001 01110",
    'E': "11111 10000 10000 11110 10000 10000 11111",
    'G': "01110 10001 10000 10111 10001 10001 01111",
    'H': "10001 10001 10001 11111 10001 10001 10001",
    'I': "11111 00100 00100 00100 00100 00100 11111",
    'L': "10000 10000 10000 10000 10000 10000 11111",
    'M': "10001 11011 10101 10101 10001 10001 10001",
    'N': "10001 11001 10101 10011 10001 10001 10001",
    'O': "01110 10001 10001 10001 10001 10001 01110",
    'P': "11110 10001 10001 11110 10000 10000 10000",
    'S': "01111 10000 10000 01110 00001 00001 11110",
    'T': "11111 00100 00100 00100 00100 00100 00100",
    'V': "10001 10001 10001 10001 10001 01010 00100",
    'W': "10001 10001 10001 10101 10101 11011 10001",
    'Y': "10001 10001 01010 00100 00100 00100 00100",
    '0': "01110 10001 10011 10101 11001 10001 01110",
    '1': "00100 01100 00100 00100 00100 00100 01110",
    '2': "01110 10001 00001 00010 00100 01000 11111",
    '4': "00010 00110 01010 10010 11111 00010 00010",
    '8': "01110 10001 10001 01110 10001 10001 01110",
    '9': "01110 10001 10001 01111 00001 00010 01100",
    '!': "00100 00100 00100 00100 00100 00000 00100",
    ',': "00000 00000 00000 00000 00100 00100 01000",
    "'": "00100 00100 01000 00000 00000 00000 00000",
    ' ': "00000 00000 00000 00000 00000 00000 00000",
}


def text(cx, y, s, scale, color):
    width = len(s) * 6 * scale - scale
    x = cx - width / 2
    for ch in s:
        rows = FONT[ch].split()
        for ry, row in enumerate(rows):
            for rx, bit in enumerate(row):
                if bit == '1':
                    rect(x + rx * scale, y + ry * scale, scale, scale, color)
        x += 6 * scale


# palette
TEAL_D = (16, 42, 52)
TEAL = (23, 68, 82)
FRAME = (18, 26, 36)
SCREEN_T = (38, 34, 84)
SCREEN_B = (22, 60, 92)
RED = (232, 38, 52)
RED_D = (178, 24, 40)
WHITE = (255, 255, 255)
CREAM = (246, 238, 222)
FUR = (198, 188, 172)
FUR_D = (128, 116, 102)
STRIPE = (96, 86, 76)
PINK = (244, 150, 160)
PINK_D = (226, 110, 128)
INK = (32, 28, 30)
GREEN = (64, 168, 110)
GOLD = (255, 196, 64)
KEY = (214, 220, 228)
KEY_D = (52, 62, 76)
BUBBLE = (255, 252, 244)

# room + glow
vgrad(0, 0, SIZE, SIZE, TEAL, TEAL_D)
ellipse(512, 300, 520, 330, (30, 88, 102))
ellipse(512, 300, 430, 265, (36, 104, 118))

# monitor
rrect(58, 38, 908, 420, 30, FRAME)
vgrad(82, 62, 860, 372, SCREEN_T, SCREEN_B)
# screen scanline sheen
poly([(82, 434), (420, 62), (610, 62), (272, 434)], (46, 66, 116))
# LIVE pill
rrect(112, 92, 272, 84, 42, RED)
circle(162, 134, 17, WHITE)
text(272, 104, "LIVE", 9, WHITE)
# viewer count
text(680, 96, "48,291", 11, WHITE)
text(680, 186, "WATCHING", 7, GOLD)
# chat chips on the screen
rrect(108, 216, 216, 62, 18, (255, 255, 255))
text(216, 232, "CAT!!!", 5, RED_D)
rrect(108, 296, 216, 62, 18, (255, 226, 140))
text(216, 312, "PAW CAM", 5, INK)
rrect(700, 296, 216, 62, 18, (190, 240, 210))
text(808, 312, "HE'S LIVE", 5, INK)

# cat body (behind the keyboard it is sitting on)
ellipse(512, 880, 330, 200, FUR)
ellipse(512, 905, 195, 140, CREAM)
for sx in (300, 360, 664, 724):
    line(sx, 790, sx - 14, 862, 17, STRIPE)

# keyboard in the foreground, spanning the bottom of the frame
poly([(52, 1024), (118, 846), (906, 846), (972, 1024)], KEY_D)
poly([(74, 1024), (134, 862), (890, 862), (950, 1024)], (38, 48, 62))
for row, (ky, kh) in enumerate(((874, 38), (922, 42))):
    for col in range(10):
        kx = 150 + col * 76 - row * 8
        if kx > 660:  # keep the red LIVE key area clear
            continue
        rrect(kx, ky, 62, kh, 9, KEY if (row + col) % 3 else (178, 188, 200))
rrect(300, 974, 330, 40, 12, KEY)  # spacebar
rrect(118, 974, 150, 40, 12, (178, 188, 200))
rrect(660, 974, 150, 40, 12, (178, 188, 200))
# glowing red LIVE key, bottom right, paw still pressing it
ellipse(800, 926, 124, 60, (120, 30, 44))
rrect(690, 878, 216, 92, 16, RED)
rrect(690, 878, 216, 20, 10, (255, 92, 104))
text(748, 912, "LIVE", 6, WHITE)

# ears
poly([(292, 470), (338, 252), (478, 372)], FUR)
poly([(732, 470), (686, 252), (546, 372)], FUR)
poly([(330, 428), (356, 308), (438, 378)], PINK)
poly([(694, 428), (668, 308), (586, 378)], PINK)
line(292, 470, 338, 252, 10, FUR_D)
line(338, 252, 478, 372, 10, FUR_D)
line(732, 470, 686, 252, 10, FUR_D)
line(686, 252, 546, 372, 10, FUR_D)

# head
ellipse(512, 565, 292, 240, FUR)
ellipse(512, 640, 225, 165, CREAM)
# forehead + cheek stripes
for sx, tilt in ((430, -16), (512, 0), (594, 16)):
    line(sx, 348, sx + tilt, 428, 20, STRIPE)
for sx, sy, ex in ((248, 545, 322), (258, 612, 330), (776, 545, 702), (766, 612, 694)):
    line(sx, sy, ex, sy + 12, 15, STRIPE)

# raised denial paw (left, palm out)
line(318, 830, 218, 668, 92, FUR)
line(318, 830, 218, 668, 60, (214, 204, 188))
ellipse(202, 618, 82, 98, CREAM)
for tx, ty in ((152, 552), (202, 532), (252, 552)):
    ellipse(tx, ty, 21, 30, PINK)
ellipse(202, 632, 40, 48, PINK)
ellipse(202, 632, 40, 48, PINK_D)
ellipse(202, 626, 32, 40, PINK)

# right paw still pressing the red key
line(706, 826, 822, 892, 92, FUR)
line(706, 826, 822, 892, 60, (214, 204, 188))
ellipse(848, 902, 92, 60, CREAM)
for tx in (792, 848, 904):
    line(tx, 862, tx - 6, 902, 8, FUR_D)
ellipse(848, 928, 34, 20, PINK)

# face: wide innocent eyes staring into the camera
for ex in (402, 622):
    ellipse(ex, 552, 76, 90, WHITE)
    ellipse(ex, 560, 52, 68, GREEN)
    ellipse(ex, 566, 30, 50, INK)
    circle(ex - 18, 528, 15, WHITE)
    circle(ex + 16, 588, 8, WHITE)
    arc(ex, 552, 80, 94, 195, 345, 9, INK)
# raised brows
arc(402, 452, 62, 30, 200, 340, 11, STRIPE)
arc(622, 452, 62, 30, 200, 340, 11, STRIPE)
# blush, nose, tiny "o" mouth
ellipse(318, 652, 46, 26, (246, 190, 178))
ellipse(706, 652, 46, 26, (246, 190, 178))
poly([(482, 648), (542, 648), (512, 684)], PINK_D)
ellipse(512, 716, 27, 34, INK)
ellipse(512, 722, 17, 23, (150, 70, 80))
# whiskers
for wy, tilt in ((648, -22), (682, 0), (716, 22)):
    line(392, wy, 196, wy + tilt, 7, WHITE)
    line(632, wy, 828, wy + tilt, 7, WHITE)

# head-shake motion arcs + panic sweat drop
arc(512, 565, 338, 272, 150, 215, 12, (170, 230, 238))
arc(512, 565, 338, 272, -35, 30, 12, (170, 230, 238))
poly([(770, 330), (742, 392), (798, 392)], (120, 205, 245))
circle(770, 392, 29, (120, 205, 245))
circle(760, 382, 9, WHITE)

# speech bubble: the denial
poly([(700, 500), (626, 610), (768, 528)], BUBBLE)
rrect(628, 392, 368, 122, 34, BUBBLE)
text(812, 420, "NOT ME!", 9, INK)


def downscale():
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            i = (y * SIZE + x) * 3
            for c in range(3):
                total = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * W + x * SS) * 3 + c
                    for dx in range(SS):
                        total += buf[base + dx * 3]
                out[i + c] = total // (SS * SS)
    return bytes(out)


def write_png(path, pixels):
    raw = b"".join(
        b"\x00" + pixels[y * SIZE * 3:(y + 1) * SIZE * 3]
        for y in range(SIZE)
    )

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.getcwd()
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downscale())


if __name__ == "__main__":
    main()
