"""Draws the Burrow Splitter icon: six bars in the six stem colours on the dark Burrow tile. Writes launcher/icon.ico and launcher/icon.icns."""
from pathlib import Path
from PIL import Image, ImageDraw

BARS = [("#ff6b9d", .55), ("#ffd34d", .80), ("#6fa8dc", .45), ("#ff981f", .95), ("#b38cff", .62), ("#6fcf6f", .72)]  # the stem colours from ui/style.css
OUT = Path(__file__).resolve().parent.parent / "launcher"


def draw(n=1024):
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, n - 1, n - 1), radius=int(n * .22), fill="#1c1512")
    d.rounded_rectangle((int(n * .03), int(n * .03), n - int(n * .03), n - int(n * .03)), radius=int(n * .2), outline="#4a3a31", width=max(2, n // 100))
    w, gap, left = int(n * .09), int(n * .045), int(n * .16)
    for i, (c, h) in enumerate(BARS):
        x = left + i * (w + gap)
        bh = int(n * .62 * h)
        y0 = (n - bh) // 2
        d.rounded_rectangle((x, y0, x + w, y0 + bh), radius=w // 2, fill=c)
    return im


if __name__ == "__main__":
    big = draw()
    big.save(OUT / "icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    big.save(OUT / "icon.icns")
    big.resize((256, 256)).save(OUT / "icon.png")
    print("icons written to", OUT)
