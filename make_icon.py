"""Generate the application icon (ICO + PNG) without external assets."""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).with_name("app_icon.ico")


def draw_icon(size: int) -> Image.Image:
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = max(1, s // 16)
    radius = max(2, s // 5)
    d.rounded_rectangle([pad, pad, s - pad - 1, s - pad - 1], radius=radius, fill=(18, 24, 34, 255),
                        outline=(56, 189, 248, 255), width=max(1, s // 48))
    # faint blueprint grid
    grid = (56, 189, 248, 42)
    step = max(6, s // 8)
    gw = max(1, s // 160)
    for x in range(pad + step, s - pad, step):
        d.line([(x, pad + step), (x, s - pad - step)], fill=grid, width=gw)
    for y in range(pad + step, s - pad, step):
        d.line([(pad + step, y), (s - pad - step, y)], fill=grid, width=gw)
    # traced plan outline
    lw = max(2, s // 24)
    k = s / 100.0
    pts = [(22 * k, 22 * k), (78 * k, 22 * k), (78 * k, 78 * k), (22 * k, 78 * k), (22 * k, 22 * k)]
    d.line(pts, fill=(226, 240, 250, 255), width=lw, joint="curve")
    d.line([(22 * k, 52 * k), (50 * k, 52 * k)], fill=(56, 189, 248, 255), width=lw)
    d.line([(50 * k, 22 * k), (50 * k, 52 * k)], fill=(56, 189, 248, 255), width=lw)
    d.rectangle([58 * k, 58 * k, 72 * k, 72 * k], outline=(34, 197, 94, 255), width=lw)
    # node dots
    r = max(2, s // 45)
    for x, y in [(22 * k, 22 * k), (78 * k, 22 * k), (78 * k, 78 * k), (50 * k, 52 * k)]:
        d.ellipse([x - r, y - r, x + r, y + r], fill=(56, 189, 248, 255))
    return img


def main():
    sizes = [16, 24, 32, 48, 64, 128, 256]
    imgs = [draw_icon(n) for n in sizes]
    imgs[-1].save(OUT, format="ICO", sizes=[(n, n) for n in sizes])
    print(f"icon -> {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
