"""One Egg, One Legendary Breakfast — a make.fun entry (stdlib-only).

The competition asks for one legendary breakfast made from a single
egg and whatever is already in the kitchen, photographed as a finished
plate. The judge is a vision model that compares plates two at a time.

So this program draws that plate from scratch with the Python
standard library only — no Pillow, no numpy, no network, no file read
outside this script — and writes it to entry.png, plus the one-liner
that names the dish to entry.txt.

The dish: "The Sunny-Side Legend" — one sunny-side-up egg with a
glossy, runny yolk, golden toast, tomato and herbs, on a white plate
over a warm wooden table, morning light, a little steam still rising.

Rendering: a tiny rasterizer over an in-memory RGB buffer (filled
rects / ellipses / convex polygons / radial gradients / alpha blends),
then a hand-rolled PNG encoder (zlib + struct, filter 0 per row).
"""

import math
import os
import random
import struct
import zlib
from pathlib import Path

LINE = "One egg, a brave yolk, and a little butter \u2014 breakfast so good the toast asked for an encore."

OUTPUT_DIR = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
SIZE = 1024
MAX_BYTES = 1_048_576


class Canvas:
    """A plain RGB pixel buffer with tiny raster helpers."""

    def __init__(self, size):
        self.size = size
        self.px = bytearray(size * size * 3)

    def _hspan(self, y, x0, x1, rgb):
        """Fill one horizontal run on row y (clamped)."""
        if y < 0 or y >= self.size:
            return
        x0 = max(0, x0)
        x1 = min(self.size - 1, x1)
        if x1 < x0:
            return
        i = (y * self.size + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)

    def _hspan_alpha(self, y, x0, x1, rgb, alpha):
        """Alpha-composite one horizontal run on row y (clamped)."""
        if y < 0 or y >= self.size or alpha <= 0:
            return
        x0 = max(0, x0)
        x1 = min(self.size - 1, x1)
        if x1 < x0:
            return
        inv = 255 - alpha
        px = self.px
        r, g, b = rgb
        for x in range(x0, x1 + 1):
            i = (y * self.size + x) * 3
            px[i] = (r * alpha + px[i] * inv) // 255
            px[i + 1] = (g * alpha + px[i + 1] * inv) // 255
            px[i + 2] = (b * alpha + px[i + 2] * inv) // 255

    def fill_rect(self, x0, y0, x1, y1, rgb):
        for y in range(max(0, y0), min(self.size, y1 + 1)):
            self._hspan(y, x0, x1, rgb)

    def fill_ellipse(self, cx, cy, rx, ry, rgb):
        for y in range(cy - ry, cy + ry + 1):
            t = (y - cy) / ry
            dx = int(rx * math.sqrt(max(0.0, 1.0 - t * t)))
            self._hspan(y, cx - dx, cx + dx, rgb)

    def fill_ellipse_alpha(self, cx, cy, rx, ry, rgb, alpha):
        for y in range(cy - ry, cy + ry + 1):
            t = (y - cy) / ry
            dx = int(rx * math.sqrt(max(0.0, 1.0 - t * t)))
            self._hspan_alpha(y, cx - dx, cx + dx, rgb, alpha)

    def ellipse_outline(self, cx, cy, rx, ry, width, rgb):
        """Ring outline: outer ellipse minus a smaller inner one."""
        for y in range(cy - ry, cy + ry + 1):
            t = (y - cy) / ry
            dx = int(rx * math.sqrt(max(0.0, 1.0 - t * t)))
            t2 = (y - cy) / max(1, ry - width)
            if abs(t2) < 1.0:
                dx2 = int((rx - width) * math.sqrt(max(0.0, 1.0 - t2 * t2)))
            else:
                dx2 = -1
            self._hspan(y, cx - dx, cx - dx2 - 1, rgb)
            self._hspan(y, cx + dx2 + 1, cx + dx, rgb)

    def fill_polygon(self, points, rgb):
        """Scanline fill for a convex polygon."""
        ys = [int(p[1]) for p in points]
        for y in range(max(0, min(ys)), min(self.size, max(ys) + 1)):
            xs = []
            n = len(points)
            for k in range(n):
                x1, y1 = points[k]
                x2, y2 = points[(k + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            if len(xs) >= 2:
                self._hspan(y, int(min(xs)), int(max(xs)), rgb)

    def fill_round_rect(self, x0, y0, x1, y1, radius, rgb):
        r = min(radius, (x1 - x0) // 2, (y1 - y0) // 2)
        for y in range(y0, y1 + 1):
            inset = 0
            if y - y0 < r:
                d = r - (y - y0)
                inset = r - int(math.sqrt(max(0, r * r - d * d)))
            elif y1 - y < r:
                d = r - (y1 - y)
                inset = r - int(math.sqrt(max(0, r * r - d * d)))
            self._hspan(y, x0 + inset, x1 - inset, rgb)


def _rot(x, y, cx, cy, angle_deg):
    a = math.radians(angle_deg)
    dx, dy = x - cx, y - cy
    return (cx + dx * math.cos(a) - dy * math.sin(a),
            cy + dx * math.sin(a) + dy * math.cos(a))


def _lighting(cv):
    """One full-canvas pass: warm morning light, soft vignette."""
    size = cv.size
    px = cv.px
    cx = cy = size // 2
    lx, ly = 180, 140
    for y in range(size):
        dy_c = y - cy
        dy_l = y - ly
        base = y * size * 3
        for x in range(size):
            dx_c = x - cx
            d2c = dx_c * dx_c + dy_c * dy_c
            dx_l = x - lx
            d2l = dx_l * dx_l + dy_l * dy_l
            f = 1.0
            if d2l < 490000:  # within 700 px of the light source
                f += 0.10 * (1.0 - d2l / 490000.0)
            if d2c > 184900:  # beyond 430 px from the centre
                f -= 0.16 * min(1.0, (d2c - 184900) / 200000.0)
            if f != 1.0:
                i = base + x * 3
                px[i] = max(0, min(255, int(px[i] * f)))
                px[i + 1] = max(0, min(255, int(px[i + 1] * f)))
                px[i + 2] = max(0, min(255, int(px[i + 2] * f)))


def draw_breakfast():
    """Render the breakfast plate, 1024x1024, fully procedural."""
    rng = random.Random(20261206)
    cv = Canvas(SIZE)

    # Wooden table: warm vertical planks with grain.
    plank_w = 128
    for i in range(0, SIZE, plank_w):
        shade = rng.randint(-14, 14)
        base = (122 + shade, 82 + shade // 2, 48 + shade // 3)
        cv.fill_rect(i, 0, i + plank_w - 1, SIZE - 1, base)
        cv.fill_rect(i, 0, i + 2, SIZE - 1, (70, 45, 25))
        for _ in range(9):
            gx = i + rng.randint(6, plank_w - 6)
            gy0 = rng.randint(0, SIZE // 2)
            for s in range(0, rng.randint(80, 260), 4):
                cv.fill_rect(gx, gy0 + s, gx + 1, gy0 + s + 3, (96, 62, 34))

    _lighting(cv)

    # Linen napkin peeking out under the plate, sage green.
    cv.fill_round_rect(110, 640, 420, 940, 18, (168, 178, 140))

    cx, cy, plate_r = 512, 500, 385
    # Plate shadow on the table (two nested translucent ellipses
    # fake a soft blurred edge).
    cv.fill_ellipse_alpha(cx, cy + 26, plate_r + 12, plate_r + 12, (0, 0, 0), 40)
    cv.fill_ellipse_alpha(cx, cy + 26, plate_r, plate_r, (0, 0, 0), 70)

    # White ceramic plate with a shaded rim.
    cv.fill_ellipse(cx, cy, plate_r, plate_r, (250, 248, 242))
    cv.fill_ellipse(cx, cy, 315, 315, (253, 251, 247))
    cv.ellipse_outline(cx, cy, plate_r, plate_r, 4, (208, 200, 186))
    cv.ellipse_outline(cx, cy, 315, 315, 3, (226, 220, 208))

    # Two golden toast slices, bottom left of the plate (rotated quads).
    for (tx, ty, angle) in [(330, 640, -18), (400, 700, 8)]:
        half = 115
        corners = [(-half, -half), (half, -half), (half, half), (-half, half)]
        outer = [_rot(x, y, tx, ty, angle) for x, y in
                 [(tx + dx, ty + dy) for dx, dy in corners]]
        cv.fill_polygon(outer, (146, 84, 32))
        inner = [_rot(x, y, tx, ty, angle) for x, y in
                 [(tx + dx, ty + dy) for dx, dy in
                  [(-98, -98), (98, -98), (98, 98), (-98, 98)]]]
        cv.fill_polygon(inner, (232, 178, 96))
        # Toasted blotches.
        for _ in range(14):
            lx, ly = rng.randint(-80, 80), rng.randint(-80, 80)
            bx, by = _rot(tx + lx, ty + ly, tx, ty, angle)
            cv.fill_ellipse(int(bx), int(by), rng.randint(9, 23),
                            rng.randint(6, 15), (198, 128, 52))

    # The single egg: irregular sunny-side-up white, top right of centre.
    # A faint warm-grey underlay first, so the white reads against the
    # white plate.
    ex, ey = 590, 430
    for (ox, oy, rx, ry) in [(0, 0, 175, 150), (-95, 30, 120, 105),
                             (90, 45, 115, 100), (-40, -85, 110, 95),
                             (70, -70, 100, 88), (-120, -40, 90, 80)]:
        cv.fill_ellipse(ex + ox, ey + oy, rx + 7, ry + 7, (226, 219, 204))
    for (ox, oy, rx, ry) in [(0, 0, 175, 150), (-95, 30, 120, 105),
                             (90, 45, 115, 100), (-40, -85, 110, 95),
                             (70, -70, 100, 88), (-120, -40, 90, 80)]:
        cv.fill_ellipse(ex + ox, ey + oy, rx, ry, (255, 253, 246))

    # The yolk: glossy radial gradient, proud and runny-looking.
    for y in range(ey - 110, ey + 111):
        for x in range(ex - 110, ex + 111):
            dx, dy = x - ex, y - ey
            d2 = dx * dx + dy * dy
            if d2 <= 110 * 110:
                t = math.sqrt(d2) / 110.0
                r = int(255 * (1 - t) + 240 * t)
                g = int(196 * (1 - t) + 110 * t)
                b = int(60 * (1 - t) + 10 * t)
                cv._hspan(y, x, x, (r, g, b))
    # Yolk highlight — the gloss that says "runny".
    cv.fill_ellipse_alpha(ex - 30, ey - 50, 34, 28, (255, 244, 200), 235)
    cv.fill_ellipse_alpha(ex + 47, ey + 33, 19, 15, (255, 220, 130), 180)
    # A drip of runny yolk escaping down the white.
    cv.fill_ellipse(ex + 55, ey + 128, 26, 16, (246, 150, 30))
    cv.fill_ellipse(ex + 72, ey + 152, 14, 9, (246, 150, 30))

    # Tomato halves, bottom right of the plate.
    for (tx, ty) in [(700, 660), (790, 600)]:
        cv.fill_ellipse(tx, ty, 58, 58, (214, 48, 32))
        cv.fill_ellipse(tx, ty, 44, 44, (238, 96, 66))
        cv.fill_ellipse(tx, ty, 26, 26, (248, 150, 110))
        for a in (30, 150, 270):
            sx = tx + int(34 * math.cos(math.radians(a)))
            sy = ty + int(34 * math.sin(math.radians(a)))
            cv.fill_ellipse(sx, sy, 7, 7, (250, 210, 180))

    # Butter pat melting on the toast.
    cv.fill_round_rect(392, 668, 452, 700, 8, (255, 214, 90))

    # Herb leaves and a pinch of paprika over the egg.
    for _ in range(10):
        hx = ex + rng.randint(-190, 190)
        hy = ey + rng.randint(-160, 160)
        cv.fill_ellipse(hx, hy, 11, 5, (46, 120, 52))
    for _ in range(26):
        px = ex + rng.randint(-170, 170)
        py = ey + rng.randint(-140, 140)
        cv.fill_ellipse(px, py, 3, 3, (178, 60, 30))

    # A little steam still rising off the hot egg.
    for sx in (ex - 70, ex + 10, ex + 90):
        for j in range(6):
            wx = sx + int(14 * math.sin(j * 1.1))
            wy = ey - 190 - j * 26
            cv.fill_ellipse_alpha(wx, wy, 16, 24, (255, 255, 255), 55)

    return cv


def encode_png(cv):
    """Encode the RGB buffer as a PNG (filter 0 per row, zlib)."""
    w = cv.size
    raw = bytearray()
    for y in range(w):
        raw.append(0)
        raw += cv.px[y * w * 3:(y + 1) * w * 3]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", w, w, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


def main() -> None:
    """Write entry.png (the judged plate) and entry.txt (the line)."""
    if "\n" in LINE or "\r" in LINE:
        raise ValueError("LINE must be exactly one line")
    if not (1 <= len(LINE.encode("utf-8")) <= 140):
        raise ValueError("LINE must be 1-140 UTF-8 characters")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    cv = draw_breakfast()
    png_bytes = encode_png(cv)
    png_target = OUTPUT_DIR / "entry.png"
    png_target.write_bytes(png_bytes)
    if png_target.stat().st_size > MAX_BYTES:
        raise ValueError("entry.png over the 1 MiB gate")
    print(f"Wrote {png_target} ({png_target.stat().st_size} bytes)")

    txt_target = OUTPUT_DIR / "entry.txt"
    txt_target.write_text(LINE + "\n", encoding="utf-8")
    print(f"Wrote one line to {txt_target}")


if __name__ == "__main__":
    main()
