"""Turn an 8K Apple II hi-res page into a PNG, with simple NTSC colors.

The model is the usual approximation: a lit pixel next to another lit
pixel is white; a lone lit pixel takes its color from column parity and
the byte's palette bit (violet/green, or blue/orange); and a black pixel
between two lit pixels of the same color takes that color, so color
areas look solid. Output is 560x384 (each pixel doubled).
"""

from __future__ import annotations

import sys

from PIL import Image

BLACK, WHITE = (0, 0, 0), (255, 255, 255)
COLORS = {  # (palette bit, column parity) -> color
    (0, 0): (255, 68, 253),   # violet
    (0, 1): (20, 245, 60),    # green
    (1, 0): (20, 207, 253),   # blue
    (1, 1): (255, 106, 60),   # orange
}


def _row_base(y: int) -> int:
    return (y % 8) * 0x400 + ((y // 8) % 8) * 0x80 + (y // 64) * 0x28


def hgr_to_image(page: bytes) -> Image.Image:
    img = Image.new("RGB", (280, 192))
    px = img.load()
    for y in range(192):
        base = _row_base(y)
        bits, pals = [], []
        for b in range(40):
            byte = page[base + b]
            for i in range(7):
                bits.append((byte >> i) & 1)
                pals.append(byte >> 7)
        for x in range(280):
            left = bits[x - 1] if x > 0 else 0
            right = bits[x + 1] if x < 279 else 0
            if bits[x]:
                c = WHITE if (left or right) else COLORS[(pals[x], x & 1)]
            elif left and right:
                c = COLORS[(pals[x], (x + 1) & 1)]
            else:
                c = BLACK
            px[x, y] = c
    return img.resize((560, 384), Image.NEAREST)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("usage: hgr2png.py PAGE.BIN OUT.png")
    data = open(sys.argv[1], "rb").read()
    if len(data) > 0x2000:  # a full memory dump: take $2000-$3FFF
        data = data[0x2000:0x4000]
    hgr_to_image(data).save(sys.argv[2])


if __name__ == "__main__":
    main()
