#!/usr/bin/env python3
"""Cutest Cat Picture Showdown -- entry 2: "Sunbeam nap".

A cream kitten curled asleep in a golden sunbeam on a wooden floor, a
small orange butterfly resting on its ear. Pure stdlib: a 2x supersampled
software rasteriser (scanline ellipse / polygon fills) downsampled to
1024x1024 and encoded as PNG with zlib. Fully deterministic (fixed seed).

Writes only /output/entry.png.
"""
import math
import os
import random
import struct
import zlib

S = 2  # supersample factor
W, H = 1024, 1024
SW, SH = W * S, H * S
OUT = "/output/entry.png"

rng = random.Random(20261201)

buf = bytearray(SW * SH * 3)


def _idx(x, y):
    return (y * SW + x) * 3


def blend_px(x, y, c, a):
    if 0 <= x < SW and 0 <= y < SH and a > 0:
        i = _idx(x, y)
        if a >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = c
        else:
            buf[i] = int(buf[i] + (c[0] - buf[i]) * a)
            buf[i + 1] = int(buf[i + 1] + (c[1] - buf[i + 1]) * a)
            buf[i + 2] = int(buf[i + 2] + (c[2] - buf[i + 2]) * a)


def hline(x0, x1, y, c, a=1.0):
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    if a >= 1.0:
        i = _idx(x0, y)
        n = x1 - x0 + 1
        buf[i:i + 3 * n] = bytes(c) * n
    else:
        for x in range(x0, x1 + 1):
            blend_px(x, y, c, a)


def fill_ellipse(cx, cy, rx, ry, c, a=1.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    if rx <= 0 or ry <= 0:
        return
    y0 = max(0, int(cy - ry))
    y1 = min(SH - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        d = 1.0 - dy * dy
        if d < 0:
            continue
        dx = rx * math.sqrt(d)
        hline(int(cx - dx), int(cx + dx), y, c, a)


def fill_circle(cx, cy, r, c, a=1.0):
    fill_ellipse(cx, cy, r, r, c, a)


def fill_poly(pts, c, a=1.0):
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    y0 = max(0, int(min(ys)))
    y1 = min(SH - 1, int(max(ys)))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x0, y0p = pts[i]
            x1, y1p = pts[(i + 1) % n]
            if (y0p <= y < y1p) or (y1p <= y < y0p):
                t = (y - y0p) / (y1p - y0p)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            hline(int(xs[k]), int(xs[k + 1]), y, c, a)


def thick_line(x0, y0, x1, y1, w, c, a=1.0):
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy)
    steps = max(1, int(length * S))
    r = w / 2.0
    for i in range(steps + 1):
        t = i / steps
        fill_circle(x0 + dx * t, y0 + dy * t, r, c, a)


def bezier(p0, p1, p2, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return pts


def thick_curve(pts, w, c, a=1.0):
    """Draw a polyline as an offset outline (one fill, no per-dot cost)."""
    hw = w / 2.0
    left, right = [], []
    n = len(pts)
    for i, (x, y) in enumerate(pts):
        x0, y0 = pts[max(0, i - 1)]
        x1, y1 = pts[min(n - 1, i + 1)]
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        left.append((x + nx * hw, y + ny * hw))
        right.append((x - nx * hw, y - ny * hw))
    fill_poly(left + right[::-1], c, a)
    fill_circle(pts[0][0], pts[0][1], hw, c, a)
    fill_circle(pts[-1][0], pts[-1][1], hw, c, a)


def vgrad(y0, y1, top, bottom):
    """Fill rows y0..y1 (1024 space) with a vertical gradient."""
    span = max(1, y1 - y0)
    for y in range(y0, y1 + 1):
        t = (y - y0) / span
        c = tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3))
        for yy in range(y * S, (y + 1) * S):
            i = _idx(0, yy)
            buf[i:i + SW * 3] = bytes(c) * SW


# ---------------------------------------------------------------- palette
CREAM = (246, 227, 192)
CREAM_DEEP = (241, 213, 168)
GINGER = (232, 169, 107)
GINGER_DARK = (209, 143, 78)
BELLY = (251, 243, 226)
PINK = (242, 184, 160)
NOSE = (232, 146, 138)
BROWN = (122, 82, 48)
DARK = (90, 60, 30)
WALL_TOP = (247, 227, 194)
WALL_BOT = (242, 211, 168)
FLOOR_TOP = (200, 155, 106)
FLOOR_BOT = (185, 133, 79)
PLANK = (169, 113, 63)
RUG = (243, 228, 200)
RUG_RING = (228, 207, 164)
BEAM = (255, 233, 168)
ORANGE = (245, 166, 35)
CAPTION = (122, 90, 58)


def draw_background():
    vgrad(0, 560, WALL_TOP, WALL_BOT)
    vgrad(560, 1024, FLOOR_TOP, FLOOR_BOT)
    # baseboard
    for y in range(556, 566):
        for yy in range(y * S, (y + 1) * S):
            i = _idx(0, yy)
            buf[i:i + SW * 3] = bytes((226, 196, 152)) * SW
    # floor planks
    for py in range(650, 1024, 95):
        fill_poly([(0, py), (1024, py), (1024, py + 3), (0, py + 3)],
                  PLANK, 0.45)
    # staggered vertical seams
    for k, py in enumerate(range(560, 1024, 95)):
        sx = 180 + (k * 317) % 800
        fill_poly([(sx, py), (sx + 3, py), (sx + 3, py + 95), (sx, py + 95)],
                  PLANK, 0.30)
    # faint wood grain
    for _ in range(9):
        gx = rng.uniform(60, 960)
        gy = rng.uniform(600, 980)
        glen = rng.uniform(120, 320)
        pts = [(gx + i * glen / 12,
                gy + math.sin(i * 0.9) * 4 + rng.uniform(-2, 2))
               for i in range(13)]
        thick_curve(pts, 2.0, PLANK, 0.10)


def draw_sunbeam():
    fill_poly([(40, 0), (430, 0), (780, 1024), (330, 1024)], BEAM, 0.22)
    fill_poly([(180, 0), (330, 0), (620, 1024), (470, 1024)], BEAM, 0.14)
    fill_ellipse(300, 170, 520, 340, (255, 243, 207), 0.10)
    # warm pool where the beam lands on the floor
    fill_ellipse(540, 920, 430, 150, BEAM, 0.10)


def draw_rug():
    # flat oval rug, tones close together so it reads flat, not dish-like
    fill_ellipse(512, 832, 392, 100, (232, 214, 178), 1.0)
    fill_ellipse(512, 832, 372, 88, RUG, 1.0)


def draw_tail(pts, r0, r1, c):
    """Tapered tail: circles of shrinking radius along a bezier path."""
    n = len(pts)
    for i, (x, y) in enumerate(pts):
        r = r0 + (r1 - r0) * (i / max(1, n - 1))
        fill_circle(x, y, r, c, 1.0)
    fill_circle(pts[-1][0], pts[-1][1], r1, c, 1.0)


def draw_cat():
    # soft shadow under the cat (light, so the rug stays a rug, not a dish)
    fill_ellipse(520, 878, 320, 40, DARK, 0.10)
    # body: curled loaf
    fill_ellipse(520, 668, 296, 206, CREAM, 1.0)
    # haunch / back shading, soft
    fill_ellipse(405, 600, 175, 135, CREAM_DEEP, 0.55)
    # ginger patch on the back, soft-edged
    fill_ellipse(375, 550, 118, 82, GINGER, 0.45)
    fill_ellipse(430, 595, 62, 40, GINGER, 0.30)
    # soft back stripes on the cream upper back
    for cx, cy, rx in ((490, 505, 42), (548, 522, 42), (598, 548, 38)):
        pts = bezier((cx - rx, cy + 22), (cx, cy - 14), (cx + rx, cy + 22), 16)
        thick_curve(pts, 5, GINGER_DARK, 0.35)
    # belly patch
    fill_ellipse(606, 736, 178, 108, BELLY, 1.0)
    # tail draped across the front: emerges from behind the body on the
    # left, sweeps down and across, tip curling up by the right paw
    tail = bezier((286, 706), (400, 872), (640, 852), 40)
    tail += bezier((640, 852), (700, 840), (716, 792), 12)[1:]
    draw_tail(tail, 34, 14, GINGER)
    # tail stripes
    for t in (0.30, 0.55, 0.78):
        i = int(t * (len(tail) - 1))
        x, y = tail[i]
        x2, y2 = tail[min(len(tail) - 1, i + 2)]
        dx, dy = x2 - x, y2 - y
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        rr = 34 + (14 - 34) * t
        thick_line(x - nx * rr, y - ny * rr, x + nx * rr, y + ny * rr,
                   7, GINGER_DARK, 0.8)
    # front paws tucked under the head
    fill_ellipse(636, 742, 56, 32, CREAM_DEEP, 1.0)
    fill_ellipse(758, 748, 56, 32, CREAM_DEEP, 1.0)
    for px in (626, 648):
        thick_line(px, 722, px, 758, 3, BROWN, 0.5)
    for px in (748, 770):
        thick_line(px, 728, px, 764, 3, BROWN, 0.5)
    # ears (behind head circle, drawn before it)
    fill_poly([(606, 496), (648, 398), (692, 492)], CREAM, 1.0)
    fill_poly([(726, 490), (772, 392), (818, 486)], CREAM, 1.0)
    fill_poly([(628, 482), (650, 428), (674, 480)], PINK, 1.0)
    fill_poly([(744, 478), (770, 424), (794, 476)], PINK, 1.0)
    # head resting on paws
    fill_circle(700, 592, 130, CREAM, 1.0)
    # forehead stripes
    for cx in (668, 700, 732):
        pts = bezier((cx - 16, 500), (cx, 482), (cx + 16, 500), 10)
        thick_curve(pts, 6, GINGER_DARK, 0.5)
    # closed happy eyes (peaceful curves)
    for ex in (648, 752):
        pts = bezier((ex - 26, 586), (ex, 574), (ex + 26, 586), 14)
        thick_curve(pts, 6, BROWN, 1.0)
    # blush
    fill_ellipse(622, 636, 26, 16, (244, 170, 150), 0.30)
    fill_ellipse(778, 636, 26, 16, (244, 170, 150), 0.30)
    # nose + mouth
    fill_poly([(688, 622), (712, 622), (700, 640)], NOSE, 1.0)
    pts = bezier((700, 640), (692, 652), (684, 650), 8)
    thick_curve(pts, 4, BROWN, 0.8)
    pts = bezier((700, 640), (708, 652), (716, 650), 8)
    thick_curve(pts, 4, BROWN, 0.8)
    # whiskers
    for wy, dx in ((622, -1), (640, -1), (658, -1)):
        thick_line(636, wy + 8, 636 + dx * 78, wy - 6, 2.5,
                   (255, 255, 255), 0.65)
    for wy, dx in ((622, 1), (640, 1), (658, 1)):
        thick_line(764, wy + 8, 764 + dx * 78, wy - 6, 2.5,
                   (255, 255, 255), 0.65)


def draw_butterfly():
    # resting ON the right ear tip (772, 392): lower wings overlap the tip
    bx, by = 780, 394
    # wing shadows / outlines first (dark, slightly larger)
    for cx, cy, rx, ry in ((bx - 24, by - 14, 24, 32),
                            (bx + 24, by - 14, 24, 32),
                            (bx - 18, by + 20, 17, 20),
                            (bx + 18, by + 20, 17, 20)):
        fill_ellipse(cx, cy, rx + 3, ry + 3, (120, 70, 20), 1.0)
    for cx, cy, rx, ry in ((bx - 24, by - 14, 24, 32),
                            (bx + 24, by - 14, 24, 32)):
        fill_ellipse(cx, cy, rx, ry, ORANGE, 1.0)
    for cx, cy, rx, ry in ((bx - 18, by + 20, 17, 20),
                            (bx + 18, by + 20, 17, 20)):
        fill_ellipse(cx, cy, rx, ry, (245, 150, 60), 1.0)
    # white dots on upper wings
    for cx, cy in ((bx - 24, by - 22), (bx - 16, by - 6),
                   (bx + 24, by - 22), (bx + 16, by - 6)):
        fill_circle(cx, cy, 4, (255, 250, 235), 1.0)
    # body + antennae
    fill_ellipse(bx, by + 4, 5, 16, (60, 40, 20), 1.0)
    pts = bezier((bx - 2, by - 10), (bx - 14, by - 30), (bx - 24, by - 34), 10)
    thick_curve(pts, 2.5, (60, 40, 20), 1.0)
    pts = bezier((bx + 2, by - 10), (bx + 14, by - 30), (bx + 24, by - 34), 10)
    thick_curve(pts, 2.5, (60, 40, 20), 1.0)
    fill_circle(bx - 24, by - 34, 3.5, (60, 40, 20), 1.0)
    fill_circle(bx + 24, by - 34, 3.5, (60, 40, 20), 1.0)


def draw_motes():
    for _ in range(22):
        x = rng.uniform(120, 700)
        y = rng.uniform(40, 900)
        # keep motes inside the sunbeam band
        if not (x * 0.9 + 60 < y + 260 and y < x * 1.1 + 700):
            continue
        fill_circle(x, y, rng.uniform(1.5, 3.5), (255, 250, 220),
                    rng.uniform(0.35, 0.6))


# ------------------------------------------------------------------ caption
FONT = {
    's': (".###.", "#...#", "#....", ".###.", "....#", "#...#", ".###."),
    'h': ("#....", "#....", "#....", "####.", "#...#", "#...#", "#...#"),
    'n': (".....", ".....", ".....", "####.", "#...#", "#...#", "#...#"),
    'a': (".....", ".....", ".###.", "....#", ".####", "#...#", ".###."),
    'p': (".....", ".....", "####.", "#...#", "####.", "#....", "#...."),
    'i': ("..#..", ".....", ".##..", "..#..", "..#..", "..#..", ".###."),
    'r': (".....", ".....", "#.##.", "##..#", "#....", "#....", "#...."),
    'o': (".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."),
    'g': (".....", ".....", ".####", "#...#", "#...#", ".####", "....#"),
    'e': (".....", ".....", ".###.", "#...#", "####.", "#....", ".###."),
    '.': (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ' ': (".....", ".....", ".....", ".....", ".....", ".....", "....."),
}


def draw_text(text, x, y, scale=3, color=CAPTION, alpha=0.85):
    cx = x
    for ch in text:
        glyph = FONT.get(ch, FONT[' '])
        for row, line in enumerate(glyph):
            for col, mark in enumerate(line):
                if mark == '#':
                    fill_poly([(cx + col * scale, y + row * scale),
                               (cx + (col + 1) * scale, y + row * scale),
                               (cx + (col + 1) * scale, y + (row + 1) * scale),
                               (cx + col * scale, y + (row + 1) * scale)],
                              color, alpha)
        cx += 6 * scale


# ------------------------------------------------------------------ output
def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        sy0 = (y * S) * SW * 3
        sy1 = sy0 + SW * 3
        for x in range(W):
            sx = x * S * 3
            i0 = sy0 + sx
            i1 = i0 + 3
            j0 = sy1 + sx
            j1 = j0 + 3
            o = (y * W + x) * 3
            out[o] = (buf[i0] + buf[i1] + buf[j0] + buf[j1]) // 4
            out[o + 1] = (buf[i0 + 1] + buf[i1 + 1] + buf[j0 + 1] + buf[j1 + 1]) // 4
            out[o + 2] = (buf[i0 + 2] + buf[i1 + 2] + buf[j0 + 2] + buf[j1 + 2]) // 4
    return out


def write_png(path, rgb, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", comp) + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw_background()
    draw_sunbeam()
    draw_rug()
    draw_cat()
    draw_butterfly()
    draw_motes()
    draw_text("shh... nap in progress", 560, 962)
    rgb = downsample()
    n = write_png(OUT, rgb, W, H)
    print(f"wrote {OUT} {W}x{H} {n} bytes")


if __name__ == "__main__":
    main()
