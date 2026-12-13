#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A pure-stdlib rasterizer that draws a single 1024x1024 PNG: a big orange
tabby sitting primly with a tiny tilted halo and wide innocent eyes, while a
trail of cobalt-blue pawprints leads from a shattered blue vase straight to
the cat -- whose one front paw is bright blue.

Rendered at 2x and box-downsampled for anti-aliasing. No external files,
fonts, images, or randomness.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2  # supersampling factor

# Palette (RGB)
CREAM = (246, 231, 199)
CREAM_DARK = (232, 211, 168)
FLOOR = (14, 74, 82)
FLOOR_LINE = (10, 58, 66)
INK = (43, 32, 28)
ORANGE = (240, 140, 44)
ORANGE_DARK = (205, 105, 28)
ORANGE_LIGHT = (252, 178, 92)
CHEST = (253, 238, 214)
PINK = (244, 139, 160)
NOSE = (226, 92, 116)
COBALT = (38, 92, 255)
COBALT_DARK = (22, 58, 190)
COBALT_LIGHT = (110, 160, 255)
GOLD = (250, 197, 66)
WHITE = (255, 253, 248)
IRIS = (46, 139, 87)
BROWN = (122, 72, 34)


class Canvas:
    def __init__(self, size, scale):
        self.scale = scale
        self.w = size * scale
        self.h = size * scale
        self.buf = bytearray(self.w * self.h * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        start = (y * self.w + x0) * 3
        self.buf[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def fill(self, color):
        self.buf[:] = bytes(color) * (self.w * self.h)

    def rect(self, x, y, w, h, color):
        s = self.scale
        x0, x1 = int(x * s), int((x + w) * s) - 1
        for yy in range(int(y * s), int((y + h) * s)):
            self._span(yy, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        s = self.scale
        cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
        y0, y1 = int(cy - ry), int(cy + ry)
        for yy in range(y0, y1 + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, int(cx - dx), int(cx + dx), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def rellipse(self, cx, cy, rx, ry, angle_deg, color):
        """Rotated ellipse via bounding-box scan."""
        s = self.scale
        a = math.radians(angle_deg)
        ca, sa = math.cos(a), math.sin(a)
        reach = math.hypot(rx, ry)
        x0, x1 = int((cx - reach) * s), int((cx + reach) * s)
        y0, y1 = int((cy - reach) * s), int((cy + reach) * s)
        for yy in range(y0, y1 + 1):
            py = yy / s - cy
            run_start = None
            for xx in range(x0, x1 + 2):
                inside = False
                if xx <= x1:
                    px = xx / s - cx
                    u = (px * ca + py * sa) / rx
                    v = (-px * sa + py * ca) / ry
                    inside = u * u + v * v <= 1.0
                if inside and run_start is None:
                    run_start = xx
                elif not inside and run_start is not None:
                    self._span(yy, run_start, xx - 1, color)
                    run_start = None

    def polygon(self, points, color):
        s = self.scale
        pts = [(x * s, y * s) for x, y in points]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def thick_line(self, x1, y1, x2, y2, width, color):
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
        self.circle(x1, y1, width / 2, color)
        self.circle(x2, y2, width / 2, color)

    def stamp_path(self, points, radius, color, step=4):
        """Stroke a polyline by stamping circles along it."""
        for i in range(len(points) - 1):
            x1, y1 = points[i]
            x2, y2 = points[i + 1]
            dist = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(dist / step))
            for j in range(steps + 1):
                t = j / steps
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                            radius, color)

    def outlined_ellipse(self, cx, cy, rx, ry, color, outline=INK, ow=7):
        self.ellipse(cx, cy, rx + ow, ry + ow, outline)
        self.ellipse(cx, cy, rx, ry, color)

    def outlined_polygon(self, points, color, outline=INK, ow=12):
        self.polygon(points, color)
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            self.thick_line(x1, y1, x2, y2, ow, outline)

    def downsample(self):
        """Box-downsample by the supersampling factor; returns raw RGB rows."""
        s = self.scale
        out_w, out_h = self.w // s, self.h // s
        rows = []
        buf, w = self.buf, self.w
        for oy in range(out_h):
            row = bytearray(out_w * 3)
            base_y = oy * s
            for ox in range(out_w):
                r = g = b = 0
                for dy in range(s):
                    idx = ((base_y + dy) * w + ox * s) * 3
                    for dx in range(s):
                        p = idx + dx * 3
                        r += buf[p]
                        g += buf[p + 1]
                        b += buf[p + 2]
                n = s * s
                o = ox * 3
                row[o] = r // n
                row[o + 1] = g // n
                row[o + 2] = b // n
            rows.append(bytes(row))
        return rows


def pawprint(cv, cx, cy, size, angle_deg, color):
    """One pawprint: a main pad plus four toe beans, rotated as a group."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)

    def place(dx, dy):
        return cx + dx * ca - dy * sa, cy + dx * sa + dy * ca

    # Pale halo underneath so the print pops off the dark floor.
    for grow, col in ((4, (214, 232, 255)), (0, color)):
        px, py = place(0, size * 0.18)
        cv.rellipse(px, py, size * 0.56 + grow, size * 0.44 + grow,
                    angle_deg, col)
        for dx, dy in ((-0.62, -0.34), (-0.22, -0.58),
                       (0.22, -0.58), (0.62, -0.34)):
            tx, ty = place(dx * size, dy * size)
            cv.circle(tx, ty, size * 0.19 + grow, col)


def draw():
    cv = Canvas(SIZE, SS)

    # --- Room: warm cream wall, dark teal floor -------------------------
    cv.fill(CREAM)
    # Soft spotlight disc behind the cat (wall only; floor covers its base).
    cv.circle(400, 470, 345, (250, 240, 214))
    cv.rect(0, 690, SIZE, SIZE - 690, FLOOR)
    cv.rect(0, 672, SIZE, 18, CREAM_DARK)          # baseboard
    cv.rect(0, 686, SIZE, 6, INK)
    for i, fx in enumerate((-140, 90, 320, 560, 800, 1030)):
        cv.thick_line(fx, SIZE, fx + 190, 694, 5, FLOOR_LINE)

    # --- Shattered vase, paint puddle (right) ---------------------------
    cv.ellipse(812, 878, 196, 40, (8, 52, 60))     # floor shadow
    # Puddle: overlapping glossy ellipses.
    for cx, cy, rx, ry in ((800, 852, 168, 46), (712, 868, 96, 34),
                            (892, 838, 104, 36), (800, 830, 118, 34)):
        cv.ellipse(cx, cy, rx, ry, COBALT)
    cv.ellipse(800, 846, 140, 36, COBALT_DARK)
    cv.ellipse(788, 838, 128, 30, COBALT)
    cv.rellipse(742, 830, 62, 10, -8, COBALT_LIGHT)   # gloss streak
    cv.rellipse(872, 852, 34, 7, -8, COBALT_LIGHT)
    for cx, cy, r in ((636, 838, 11), (656, 884, 8), (946, 884, 10),
                      (972, 826, 7), (700, 806, 6)):
        cv.circle(cx, cy, r, COBALT)                   # splatter

    # The vase itself: cream ceramic, cobalt band, snapped in half. The
    # bottom half still stands with a jagged broken rim; blue paint that
    # was inside has spilled out into the puddle.
    jagged = [(752, 700), (780, 632), (806, 682), (836, 624), (862, 678),
              (888, 644), (902, 704)]
    cv.outlined_polygon(
        jagged + [(924, 778), (902, 846), (858, 866), (788, 866),
                  (748, 840), (734, 766)],
        (250, 244, 230), ow=13)
    cv.polygon([(742, 764), (916, 764), (906, 814), (750, 814)], COBALT)
    cv.polygon([(744, 726), (910, 726), (913, 746), (742, 746)],
               COBALT_LIGHT)
    # Blue paint still visible inside the broken rim, dripping over it.
    cv.polygon([(768, 694), (794, 656), (820, 690), (846, 650),
                (870, 686), (892, 692), (892, 718), (766, 718)], COBALT)
    cv.thick_line(806, 706, 802, 756, 15, COBALT)
    cv.thick_line(864, 700, 868, 742, 12, COBALT)
    for i in range(len(jagged) - 1):
        cv.thick_line(jagged[i][0], jagged[i][1],
                      jagged[i + 1][0], jagged[i + 1][1], 6, WHITE)
    cv.rellipse(782, 786, 13, 52, 6, WHITE)            # ceramic gloss
    # Neck / rim shard tipped on its side.
    cv.outlined_polygon(
        [(908, 748), (972, 694), (1000, 768), (934, 820)],
        (250, 244, 230), ow=13)
    cv.polygon([(928, 744), (976, 706), (988, 740), (940, 778)], COBALT)
    cv.rellipse(964, 756, 30, 18, -34, COBALT_DARK)
    cv.rellipse(964, 756, 19, 10, -34, (10, 34, 120))
    # Small triangular shards.
    cv.outlined_polygon([(664, 778), (716, 740), (730, 804)],
                        (250, 244, 230), ow=11)
    cv.outlined_polygon([(846, 820), (906, 808), (890, 852)], COBALT_LIGHT,
                        ow=11)
    cv.outlined_polygon([(694, 706), (734, 688), (740, 730)], COBALT_LIGHT,
                        ow=10)

    # --- The smoking gun: pawprint trail, vase -> cat -------------------
    # Foreground trail, toes pointing back toward the cat, growing as the
    # prints approach the guilty paw.
    trail = [(788, 902, 30, -78), (704, 934, 34, -96), (614, 960, 37, -80),
             (524, 948, 38, -98)]
    for cx, cy, size, ang in trail:
        pawprint(cv, cx, cy, size, ang, COBALT)

    # --- Cat shadow + curled tail ---------------------------------------
    cv.ellipse(400, 892, 252, 42, (8, 52, 60))
    tail = [(238, 748), (188, 812), (188, 876), (244, 916), (330, 928),
            (392, 910)]
    cv.stamp_path(tail, 31, INK)
    cv.stamp_path(tail, 23, ORANGE)
    for tx, ty in ((196, 852), (238, 908), (316, 924)):
        cv.thick_line(tx - 18, ty - 12, tx + 16, ty + 14, 12, ORANGE_DARK)

    # --- Body (sitting pear) --------------------------------------------
    cv.outlined_ellipse(400, 648, 196, 238, ORANGE, ow=8)
    # Haunches.
    cv.outlined_ellipse(252, 812, 86, 74, ORANGE, ow=8)
    cv.outlined_ellipse(548, 812, 86, 74, ORANGE, ow=8)
    for hx in (252, 548):
        for off in (-26, 0, 26):
            cv.thick_line(hx + off, 856, hx + off, 878, 6, INK)
    # Cream chest.
    cv.ellipse(400, 668, 104, 168, CHEST)
    # Body stripes hugging the silhouette.
    for sx, sy, ex, ey in ((238, 560, 292, 584), (230, 640, 288, 658),
                           (562, 560, 508, 584), (570, 640, 512, 658)):
        cv.thick_line(sx, sy, ex, ey, 17, ORANGE_DARK)

    # --- Front legs, primly together; right paw is BLUE -----------------
    for lx in (362, 438):
        cv.outlined_ellipse(lx, 796, 34, 94, ORANGE, ow=7)
    cv.ellipse(400, 692, 94, 58, CHEST)                # tuck leg tops in
    # The guilty leg wears a cobalt "sock" of paint up past the ankle.
    cv.ellipse(438, 852, 34, 38, COBALT)
    for sx in (416, 438, 460):
        cv.circle(sx, 822, 13, COBALT)
    cv.thick_line(404, 812, 404, 884, 7, INK)
    cv.thick_line(472, 812, 472, 884, 7, INK)
    # Clean paw (viewer left).
    cv.outlined_ellipse(362, 884, 52, 32, ORANGE_LIGHT, ow=7)
    for off in (-18, 18):
        cv.thick_line(362 + off, 866, 362 + off, 890, 6, INK)
    # The guilty paw (viewer right): dipped in cobalt, bigger than life.
    cv.outlined_ellipse(442, 884, 56, 35, COBALT, ow=7)
    cv.ellipse(442, 872, 40, 19, COBALT_LIGHT)
    for off in (-19, 19):
        cv.thick_line(442 + off, 866, 442 + off, 892, 6, COBALT_DARK)
    cv.circle(502, 908, 10, COBALT)                    # drip off the paw
    cv.circle(402, 912, 7, COBALT)

    # --- Ears ------------------------------------------------------------
    cv.outlined_polygon([(268, 268), (252, 118), (392, 196)], ORANGE, ow=13)
    cv.outlined_polygon([(532, 268), (548, 118), (408, 196)], ORANGE, ow=13)
    cv.polygon([(292, 238), (284, 156), (362, 202)], PINK)
    cv.polygon([(508, 238), (516, 156), (438, 202)], PINK)

    # --- Head ------------------------------------------------------------
    cv.outlined_ellipse(400, 356, 172, 156, ORANGE, ow=8)
    cv.ellipse(400, 428, 96, 66, CHEST)                # muzzle patch
    # Forehead tabby stripes.
    for sx, sy, ex, ey in ((400, 216, 400, 262), (348, 226, 356, 268),
                           (452, 226, 444, 268)):
        cv.thick_line(sx, sy, ex, ey, 15, ORANGE_DARK)
    # Cheek stripes.
    for sx, sy, ex, ey in ((244, 392, 296, 402), (556, 392, 504, 402)):
        cv.thick_line(sx, sy, ex, ey, 13, ORANGE_DARK)

    # Raised innocent brows.
    for bx, flip in ((332, 1), (468, -1)):
        pts = [(bx + flip * dx, 268 - 16 * math.sin(math.pi * i / 8))
               for i, dx in enumerate(range(-38, 40, 10))]
        cv.stamp_path(pts, 6, BROWN, step=3)

    # Wide eyes, gaze up and away from the vase (to viewer left).
    for ex in (332, 468):
        cv.outlined_ellipse(ex, 344, 40, 48, WHITE, ow=6)
        cv.ellipse(ex - 13, 328, 21, 27, IRIS)
        cv.ellipse(ex - 15, 326, 10, 17, INK)
        cv.circle(ex - 20, 314, 7, WHITE)
        cv.circle(ex - 6, 340, 4, WHITE)

    # Nose + tiny prim mouth.
    cv.polygon([(378, 408), (422, 408), (400, 432)], NOSE)
    cv.thick_line(400, 432, 400, 446, 6, INK)
    for flip in (-1, 1):
        pts = [(400 + flip * dx, 446 + 12 * math.sin(math.pi * i / 6))
               for i, dx in enumerate(range(0, 34, 6))]
        cv.stamp_path(pts, 5, INK, step=3)

    # Whiskers.
    for wy, tilt in ((404, -14), (428, 2), (452, 18)):
        cv.thick_line(316, wy, 196, wy + tilt, 5, INK)
        cv.thick_line(484, wy, 604, wy + tilt, 5, INK)

    # --- Tiny tilted halo, far too innocent ------------------------------
    halo_pts = []
    tilt = math.radians(-11)
    for i in range(73):
        t = 2 * math.pi * i / 72
        hx, hy = 112 * math.cos(t), 30 * math.sin(t)
        halo_pts.append((400 + hx * math.cos(tilt) - hy * math.sin(tilt),
                         104 + hx * math.sin(tilt) + hy * math.cos(tilt)))
    cv.stamp_path(halo_pts, 13, INK, step=5)
    cv.stamp_path(halo_pts, 8, GOLD, step=5)

    return cv


def encode_png(rows, width, height):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + row for row in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def main():
    cv = draw()
    png = encode_png(cv.downsample(), SIZE, SIZE)
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as fh:
            fh.write(png)
    except OSError:
        fallback = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "entry.png")
        with open(fallback, "wb") as fh:
            fh.write(png)


if __name__ == "__main__":
    main()
