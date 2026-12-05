"""One Egg, One Legendary Breakfast — a make.fun entry.

The competition asks for one legendary breakfast made from a single
egg and whatever is already in the kitchen, photographed as a finished
plate. The judge is a vision model that compares plates two at a time.

So this program draws that plate from scratch — no photo, no network,
no file outside this repository — and writes it to entry.png, plus the
one-liner that names the dish to entry.txt.

The dish: "The Sunny-Side Legend" — one sunny-side-up egg with a
glossy, runny yolk, golden toast, tomato and herbs, on a white plate
over a warm wooden table, morning light, a little steam still rising.
"""

import os
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

LINE = "One egg, a brave yolk, and a little butter \u2014 breakfast so good the toast asked for an encore."

OUTPUT_DIR = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
SIZE = 1024
MAX_BYTES = 1_048_576


def _radial(size, inner, outer):
    """A square radial-gradient tile, inner colour at the centre."""
    import numpy as np

    y, x = np.mgrid[0:size, 0:size].astype(float)
    cx = cy = (size - 1) / 2.0
    d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / (size / 2.0)
    d = np.clip(d, 0.0, 1.0)[..., None]
    inner_a = np.array(inner, dtype=float)
    outer_a = np.array(outer, dtype=float)
    arr = (inner_a * (1 - d) + outer_a * d).astype("uint8")
    return Image.fromarray(arr, "RGB")


def draw_breakfast():
    """Render the breakfast plate, 1024x1024, fully procedural."""
    rng = random.Random(20261206)
    img = Image.new("RGB", (SIZE, SIZE), (122, 82, 48))
    draw = ImageDraw.Draw(img)

    # Wooden table: warm planks with grain.
    plank_w = 128
    for i in range(0, SIZE, plank_w):
        shade = rng.randint(-14, 14)
        base = (122 + shade, 82 + shade // 2, 48 + shade // 3)
        draw.rectangle([i, 0, i + plank_w - 1, SIZE], fill=base)
        draw.line([i, 0, i, SIZE], fill=(70, 45, 25), width=3)
        for _ in range(9):
            gx = i + rng.randint(6, plank_w - 6)
            gy0 = rng.randint(0, SIZE // 2)
            draw.line(
                [(gx, gy0), (gx + rng.randint(-8, 8), gy0 + rng.randint(80, 260))],
                fill=(96, 62, 34),
                width=2,
            )

    # Soft morning light from the top left.
    light = _radial(SIZE, (255, 236, 200), (0, 0, 0))
    img = Image.composite(
        Image.blend(img, light, 0.18), img, Image.new("L", (SIZE, SIZE), 255)
    )
    draw = ImageDraw.Draw(img, "RGBA")

    # Linen napkin peeking out under the plate, sage green.
    draw.rounded_rectangle([110, 640, 420, 940], radius=18, fill=(168, 178, 140, 255))
    draw.rounded_rectangle([110, 640, 420, 940], radius=18, outline=(120, 130, 96), width=3)

    cx, cy, plate_r = 512, 500, 385
    # Plate shadow on the table.
    shadow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse([cx - plate_r, cy - plate_r + 26, cx + plate_r, cy + plate_r + 26],
               fill=(0, 0, 0, 90))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    img = Image.alpha_composite(img.convert("RGBA"), shadow)
    draw = ImageDraw.Draw(img, "RGBA")

    # White ceramic plate with a shaded rim.
    draw.ellipse([cx - plate_r, cy - plate_r, cx + plate_r, cy + plate_r],
                 fill=(250, 248, 242, 255))
    draw.ellipse([cx - plate_r, cy - plate_r, cx + plate_r, cy + plate_r],
                 outline=(208, 200, 186), width=4)
    draw.ellipse([cx - 315, cy - 315, cx + 315, cy + 315],
                 outline=(226, 220, 208), width=3)
    # Gentle shading inside the plate, darker at the rim.
    inner = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    idr = ImageDraw.Draw(inner)
    idr.ellipse([cx - 315, cy - 315, cx + 315, cy + 315], fill=(120, 100, 70, 26))
    idr.ellipse([cx - 285, cy - 285, cx + 285, cy + 285], fill=(0, 0, 0, 0))
    img = Image.alpha_composite(img, inner)
    draw = ImageDraw.Draw(img, "RGBA")

    # Two golden toast triangles, bottom left of the plate.
    for (tx, ty, angle) in [(330, 640, -18), (400, 700, 8)]:
        toast = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        td = ImageDraw.Draw(toast)
        td.rounded_rectangle([20, 20, 280, 280], radius=26, fill=(146, 84, 32, 255))
        td.rounded_rectangle([34, 34, 266, 266], radius=20, fill=(232, 178, 96, 255))
        # Toasted blotches.
        for _ in range(14):
            bx, by = rng.randint(50, 250), rng.randint(50, 250)
            td.ellipse([bx, by, bx + rng.randint(18, 46), by + rng.randint(12, 30)],
                       fill=(198, 128, 52, 255))
        toast = toast.rotate(angle, resample=Image.BICUBIC, expand=False)
        img = Image.alpha_composite(img, Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0)))
        layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
        layer.paste(toast, (tx - 150, ty - 150), toast)
        img = Image.alpha_composite(img, layer)
    draw = ImageDraw.Draw(img, "RGBA")

    # The single egg: irregular sunny-side-up white, top right of centre.
    ex, ey = 590, 430
    white_layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    wd = ImageDraw.Draw(white_layer)
    for (ox, oy, rx, ry) in [(0, 0, 175, 150), (-95, 30, 120, 105), (90, 45, 115, 100),
                             (-40, -85, 110, 95), (70, -70, 100, 88), (-120, -40, 90, 80)]:
        wd.ellipse([ex + ox - rx, ey + oy - ry, ex + ox + rx, ey + oy + ry],
                   fill=(255, 253, 246, 255))
    white_layer = white_layer.filter(ImageFilter.GaussianBlur(2))
    img = Image.alpha_composite(img, white_layer)

    # The yolk: glossy radial gradient, proud and runny-looking.
    yolk = _radial(220, (255, 196, 60), (240, 110, 10)).convert("RGBA")
    mask = Image.new("L", (220, 220), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([0, 0, 219, 219], fill=255)
    yolk.putalpha(mask)
    img.paste(yolk, (ex - 110, ey - 110), yolk)
    draw = ImageDraw.Draw(img, "RGBA")
    # Yolk highlight — the gloss that says "runny".
    draw.ellipse([ex - 62, ey - 78, ex + 2, ey - 22], fill=(255, 244, 200, 235))
    draw.ellipse([ex + 28, ey + 18, ex + 66, ey + 48], fill=(255, 220, 130, 180))

    # Tomato halves, bottom right of the plate.
    for (tx, ty) in [(700, 660), (790, 600)]:
        draw.ellipse([tx - 58, ty - 58, tx + 58, ty + 58], fill=(214, 48, 32, 255))
        draw.ellipse([tx - 44, ty - 44, tx + 44, ty + 44], fill=(238, 96, 66, 255))
        draw.ellipse([tx - 26, ty - 26, tx + 26, ty + 26], fill=(248, 150, 110, 255))
        for a in (30, 150, 270):
            import math
            sx = tx + int(34 * math.cos(math.radians(a)))
            sy = ty + int(34 * math.sin(math.radians(a)))
            draw.ellipse([sx - 7, sy - 7, sx + 7, sy + 7], fill=(250, 210, 180, 255))

    # Butter pat melting on the toast.
    draw.rounded_rectangle([392, 668, 452, 700], radius=8, fill=(255, 214, 90, 255))
    draw.rounded_rectangle([392, 668, 452, 700], radius=8, outline=(230, 170, 50), width=2)

    # Herb leaves and a pinch of paprika over the egg.
    for _ in range(10):
        hx = ex + rng.randint(-190, 190)
        hy = ey + rng.randint(-160, 160)
        draw.ellipse([hx, hy, hx + 22, hy + 9], fill=(46, 120, 52, 255))
    for _ in range(26):
        px = ex + rng.randint(-170, 170)
        py = ey + rng.randint(-140, 140)
        draw.ellipse([px, py, px + 5, py + 5], fill=(178, 60, 30, 255))

    # A little steam still rising off the hot egg, and a soft vignette
    # so the plate, not the table, holds the eye.
    steam = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    sd = ImageDraw.Draw(steam)
    for i, sx in enumerate((ex - 70, ex + 10, ex + 90)):
        pts = [(sx + 14 * ((j % 2) * 2 - 1), ey - 190 - j * 26) for j in range(6)]
        sd.line(pts, fill=(255, 255, 255, 70), width=16, joint="curve")
    steam = steam.filter(ImageFilter.GaussianBlur(14))
    img = Image.alpha_composite(img.convert("RGBA"), steam)
    vig = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-180, -180, SIZE + 180, SIZE + 180], outline=(30, 15, 5, 70), width=220)
    img = Image.alpha_composite(img, vig.filter(ImageFilter.GaussianBlur(60)))

    return img.convert("RGB")


def main() -> None:
    """Write entry.png (the judged plate) and entry.txt (the line)."""
    if "\n" in LINE or "\r" in LINE:
        raise ValueError("LINE must be exactly one line")
    if not (1 <= len(LINE.encode("utf-8")) <= 140):
        raise ValueError("LINE must be 1-140 UTF-8 characters")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    img = draw_breakfast()
    png_target = OUTPUT_DIR / "entry.png"
    img.save(png_target, format="PNG", optimize=True)
    # The gate allows a whole PNG or JPEG up to 1 MiB: if the PNG ever
    # runs over, fall back to a high-quality JPEG in the same file.
    if png_target.stat().st_size > MAX_BYTES:
        img.save(png_target, format="JPEG", quality=92, optimize=True)
    if png_target.stat().st_size > MAX_BYTES:
        raise ValueError("entry.png still over the 1 MiB gate after JPEG fallback")
    print(f"Wrote {png_target} ({png_target.stat().st_size} bytes)")

    txt_target = OUTPUT_DIR / "entry.txt"
    txt_target.write_text(LINE + "\n", encoding="utf-8")
    print(f"Wrote one line to {txt_target}")


if __name__ == "__main__":
    main()
