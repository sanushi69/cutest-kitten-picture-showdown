#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown - entry 1.

Procedurally draws one 1024x1024 kitten picture (pure stdlib, no network,
no external assets) and writes it to /output/entry.png.

Concept: "Blanket Burrito" - a tiny ginger kitten wrapped snugly in a soft
cream blanket, only its round face and one small paw peeking out. Huge
glossy amber eyes on the viewer, pink nose, warm golden light, soft bokeh.
The kitten fills the frame; the picture reads in one second.
"""
import math
import os
import random
import struct
import sys
import zlib

W = H = 1024

# ---------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def blend(x, y, r, g, b, a):
    """Alpha-blend one pixel. a in 0..1."""
    if a <= 0.0 or x < 0 or x >= W or y < 0 or y >= H:
        return
    i = (y * W + x) * 3
    if a >= 1.0:
        buf[i] = r
        buf[i + 1] = g
        buf[i + 2] = b
    else:
        buf[i] = int(buf[i] + (r - buf[i]) * a)
        buf[i + 1] = int(buf[i + 1] + (g - buf[i + 1]) * a)
        buf[i + 2] = int(buf[i + 2] + (b - buf[i + 2]) * a)


def fill_row(y, color):
    """Opaque horizontal fill of one whole row (fast, C-level)."""
    r, g, b = color
    base = y * W * 3
    buf[base:base + W * 3] = bytes((r, g, b)) * W


def vgrad(top, bottom):
    """Vertical gradient background."""
    for y in range(H):
        t = y / (H - 1)
        fill_row(y, (int(top[0] + (bottom[0] - top[0]) * t),
                     int(top[1] + (bottom[1] - top[1]) * t),
                     int(top[2] + (bottom[2] - top[2]) * t)))


def ellipse(cx, cy, rx, ry, color, alpha=1.0, feather=2.0, angle=0.0):
    """Filled ellipse (optionally rotated) with a soft feathered edge."""
    r, g, b = color
    ca, sa = math.cos(angle), math.sin(angle)
    ex = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
    ey = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
    x0 = max(0, int(cx - ex - feather - 1))
    x1 = min(W - 1, int(cx + ex + feather + 1))
    y0 = max(0, int(cy - ey - feather - 1))
    y1 = min(H - 1, int(cy + ey + feather + 1))
    edge = min(rx, ry)
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            d = u * u + v * v
            if d >= 1.0:
                e = (math.sqrt(d) - 1.0) * edge
                if e >= feather:
                    continue
                a = alpha * (1.0 - e / feather)
            else:
                a = alpha
            blend(x, y, r, g, b, a)


def glow(cx, cy, rad, color, alpha):
    """Soft radial glow: full alpha at centre, fading to zero at rad."""
    r, g, b = color
    x0 = max(0, int(cx - rad))
    x1 = min(W - 1, int(cx + rad))
    y0 = max(0, int(cy - rad))
    y1 = min(H - 1, int(cy + rad))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            d = math.hypot(x - cx, y - cy) / rad
            if d >= 1.0:
                continue
            a = alpha * (1.0 - d) * (1.0 - d)
            blend(x, y, r, g, b, a)


def dot(cx, cy, rad, color, alpha=1.0):
    ellipse(cx, cy, rad, rad, color, alpha, feather=1.5)


def curve(p0, p1, p2, color, width, alpha=1.0, steps=None):
    """Quadratic bezier stroke drawn as a chain of soft dots."""
    dist = math.hypot(p2[0] - p0[0], p2[1] - p0[1])
    n = steps or max(8, int(dist))
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        dot(x, y, width / 2.0, color, alpha)


def rounded_rect(x0, y0, x1, y1, rad, color, alpha=1.0):
    """Filled rounded rectangle via rows of the canvas (opaque fast path)."""
    r, g, b = color
    for y in range(max(0, y0), min(H, y1 + 1)):
        # horizontal inset from the rounded corners
        if y < y0 + rad:
            dy = y0 + rad - y
            inset = rad - int(math.sqrt(max(0, rad * rad - dy * dy)))
        elif y > y1 - rad:
            dy = y - (y1 - rad)
            inset = rad - int(math.sqrt(max(0, rad * rad - dy * dy)))
        else:
            inset = 0
        xa, xb = max(0, x0 + inset), min(W - 1, x1 - inset)
        if xb <= xa:
            continue
        i = (y * W + xa) * 3
        n = xb - xa + 1
        if alpha >= 1.0:
            buf[i:i + n * 3] = bytes((r, g, b)) * n
        else:
            for x in range(xa, xb + 1):
                blend(x, y, r, g, b, alpha)


# ---------------------------------------------------------------- palette
BG_TOP = (246, 207, 158)
BG_BOTTOM = (251, 238, 214)
BLANKET = (242, 220, 178)
CUFF = (253, 243, 223)
FOLD = (228, 198, 155)
FUR = (232, 138, 46)
FUR_LIGHT = (245, 178, 92)
MUZZLE = (249, 217, 160)
STRIPE = (201, 111, 30)
EAR_BACK = (217, 126, 43)
INNER_EAR = (240, 163, 160)
NOSE = (232, 126, 126)
DARK = (90, 50, 20)
IRIS = (232, 163, 58)
IRIS_LIGHT = (244, 186, 74)
IRIS_RIM = (176, 110, 20)
WHISKER = (138, 90, 43)
BLUSH = (238, 150, 140)


def draw():
    rng = random.Random(42)

    # --- background: warm gradient + soft bokeh -------------------------
    vgrad(BG_TOP, BG_BOTTOM)
    glow(180, 150, 260, (255, 224, 170), 0.55)
    for cx, cy, rad, col, a in [
        (150, 700, 90, (242, 200, 121), 0.16),
        (880, 180, 110, (239, 185, 160), 0.15),
        (830, 640, 70, (255, 243, 220), 0.20),
        (120, 300, 60, (255, 243, 220), 0.18),
        (920, 420, 46, (242, 200, 121), 0.16),
        (300, 120, 52, (239, 185, 160), 0.13),
        (700, 90, 40, (255, 243, 220), 0.18),
    ]:
        glow(cx, cy, rad, col, a)

    # --- blanket mound ---------------------------------------------------
    ellipse(512, 1080, 800, 400, BLANKET, 1.0, feather=3.0)
    # soft fold shading across the blanket
    for cx, w in [(250, 90), (512, 110), (790, 80)]:
        ellipse(cx, 1010, w, 260, FOLD, 0.14, feather=6.0, angle=0.12)
    # folded cuff band
    rounded_rect(80, 830, 944, 898, 34, CUFF)
    # stitched dashed line along the cuff top
    for x in range(110, 920, 26):
        dot(x, 846, 3.5, (190, 150, 100), 0.75)
    # tiny stitched heart on the cuff, left of the paw
    hx, hy = 350, 866
    dot(hx - 9, hy - 4, 8, (214, 130, 110), 0.8)
    dot(hx + 9, hy - 4, 8, (214, 130, 110), 0.8)
    curve((hx - 17, hy), (hx, hy + 6), (hx + 17, hy), (214, 130, 110), 12, 0.8)

    # --- ears (drawn first, head covers their bases) --------------------
    # wider, more outward-angled triangles so they read as kitten ears
    for cx, ang in [(348, -0.62), (676, 0.62)]:
        ellipse(cx, 312, 86, 102, EAR_BACK, 1.0, feather=3.0, angle=ang)
        ellipse(cx, 322, 44, 66, INNER_EAR, 1.0, feather=3.0, angle=ang)

    # --- head ------------------------------------------------------------
    # warm halo behind the head so it separates from the background
    glow(512, 480, 330, (255, 225, 175), 0.35)
    # warm rim light on the right edge: offset light disc, head over it
    ellipse(518, 500, 215, 215, (250, 200, 130), 0.45, feather=4.0)
    ellipse(512, 500, 215, 215, FUR, 1.0, feather=3.0)
    # soft forehead light
    ellipse(470, 360, 95, 55, (255, 220, 160), 0.12, feather=8.0)
    # muzzle: lighter patch around nose and mouth
    ellipse(512, 560, 118, 92, MUZZLE, 0.85, feather=10.0)
    # forehead stripes
    for cx, ang in [(462, -0.22), (512, 0.0), (562, 0.22)]:
        ellipse(cx, 322, 9, 30, STRIPE, 0.38, feather=3.0, angle=ang)
    # cheek fur strokes (deterministic)
    for _ in range(26):
        sx = rng.choice([rng.uniform(330, 420), rng.uniform(604, 694)])
        sy = rng.uniform(520, 640)
        ln = rng.uniform(14, 26)
        ang = rng.uniform(-0.6, 0.6)
        ex = sx + math.cos(ang) * ln
        ey = sy + math.sin(ang) * ln
        curve((sx, sy), ((sx + ex) / 2, (sy + ey) / 2 - 3), (ex, ey),
              STRIPE if rng.random() < 0.5 else FUR_LIGHT, 3.0, 0.22)

    # --- eyes ------------------------------------------------------------
    for ex in (420, 604):
        # dark rim, iris, lighter iris core, pupil, highlights
        ellipse(ex, 460, 68, 72, DARK, 1.0, feather=2.0)
        ellipse(ex, 460, 62, 66, IRIS_RIM, 1.0, feather=2.0)
        ellipse(ex, 460, 56, 60, IRIS, 1.0, feather=2.0)
        ellipse(ex, 452, 42, 46, IRIS_LIGHT, 0.75, feather=4.0)
        ellipse(ex, 462, 27, 35, (20, 12, 8), 1.0, feather=2.0)
        # upper-lid shadow over the top of the eye
        ellipse(ex, 424, 64, 30, DARK, 0.16, feather=6.0)
        # glossy highlights
        dot(ex - 17, 438, 14, (255, 255, 255), 0.95)
        dot(ex + 15, 484, 6, (255, 255, 255), 0.80)

    # --- blush -----------------------------------------------------------
    ellipse(392, 548, 36, 22, BLUSH, 0.20, feather=6.0)
    ellipse(632, 548, 36, 22, BLUSH, 0.20, feather=6.0)

    # --- nose + mouth ----------------------------------------------------
    ellipse(512, 546, 26, 17, NOSE, 1.0, feather=2.0)
    dot(512, 540, 7, (244, 150, 150), 0.6)
    curve((512, 562), (512, 580), (512, 584), DARK, 4.0, 0.85)
    curve((512, 582), (492, 600), (470, 594), DARK, 4.0, 0.85)
    curve((512, 582), (532, 600), (554, 594), DARK, 4.0, 0.85)

    # --- whiskers --------------------------------------------------------
    for side in (-1, 1):
        for y0, y1, sag in [(538, 512, 18), (560, 522, 8), (582, 540, -6)]:
            x0 = 512 + side * 92
            x1 = 512 + side * 218
            curve((x0, y0), (512 + side * 155, (y0 + y1) / 2 + sag),
                  (x1, y1), WHISKER, 3.0, 0.6)

    # --- chin shadow on the blanket, just below the tucked-in chin -----
    ellipse(512, 726, 120, 16, (120, 80, 40), 0.08, feather=10.0)

    # --- one paw draped over the cuff's bottom edge -----------------------
    ellipse(640, 880, 58, 40, FUR_LIGHT, 1.0, feather=3.0, angle=-0.22)
    ellipse(640, 874, 54, 34, MUZZLE, 0.9, feather=4.0, angle=-0.22)
    for dx in (-22, 0, 22):
        curve((640 + dx, 898), (640 + dx + 2, 908), (640 + dx + 4, 916),
              STRIPE, 3.0, 0.5)
    ellipse(640, 922, 66, 12, (120, 80, 40), 0.10, feather=6.0)


# ---------------------------------------------------------------- PNG out
def write_png(path, w, h, data):
    def chunk(tag, payload):
        out = struct.pack(">I", len(payload)) + tag + payload
        out += struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
        return out

    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += data[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    draw()
    target = out
    try:
        d = os.path.dirname(out)
        if d:
            os.makedirs(d, exist_ok=True)
        write_png(out, W, H, buf)
    except OSError:
        target = "entry.png"
        write_png(target, W, H, buf)
    size = os.path.getsize(target)
    print(f"wrote {target} {W}x{H} {size} bytes "
          f"({'OK' if size <= 1048576 else 'OVER 1 MiB LIMIT'})")


if __name__ == "__main__":
    main()
