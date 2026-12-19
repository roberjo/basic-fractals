"""Reference models of the fractal renderers, used by the tests.

* ``render_fixed`` mirrors MANDEL.S operation for operation (same Q4.12
  truncation, same quarter-square multiply), so the 6502 output can be
  checked byte for byte.
* ``render_float`` is the plain floating-point algorithm that FRACTAL.BAS
  runs, used to show the two engines draw the same picture.

Both return a 192x140 grid of escape counts, with None for "inside".
"""

from __future__ import annotations

ML_BASE = 0x6000
PARAMS = {  # offsets into MANDEL.BIN, see the parameter block in mandel.s
    "x0": 0x6003, "y0": 0x6006, "dx": 0x6009, "dy": 0x600C,
    "maxit": 0x600F, "mode": 0x6010, "jr": 0x6011, "ji": 0x6013,
    "scheme": 0x6015, "abortk": 0x6016, "iters": 0x6017,
}
COLS, ROWS = 140, 192


def view_params(cx: float, cy: float, width: float):
    """Same view math as FRACTAL.BAS lines 40 and 610."""
    xl = cx - width / 2
    yt = cy + width * 0.375
    return xl, yt, width / 140, width / 256


def to_q20(v: float) -> int:
    """FRACTAL.BAS line 710: round to Q4.20, 24-bit two's complement."""
    n = int(_basic_int(v * 1048576 + 0.5))
    return n + 16777216 if n < 0 else n


def to_q12(v: float) -> int:
    """FRACTAL.BAS line 730: round to Q4.12, 16-bit two's complement."""
    n = int(_basic_int(v * 4096 + 0.5))
    return n + 65536 if n < 0 else n


def _basic_int(v: float) -> float:
    import math
    return math.floor(v)


# --- the 6502's fixed-point arithmetic -------------------------------------

def _s16(v: int) -> int:
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def _sqr16(m: int) -> int:
    w = (m << 2) & 0xFFFF
    h, lo = w >> 8, w & 0xFF
    s = ((lo * lo) >> 8) + 2 * h * lo
    return (h * h + (s >> 8)) & 0xFFFF


def _mul16(a: int, b: int) -> int:
    wa, wb = (a << 2) & 0xFFFF, (b << 2) & 0xFFFF
    h1, l1, h2, l2 = wa >> 8, wa & 0xFF, wb >> 8, wb & 0xFF
    s = ((l1 * l2) >> 8) + h1 * l2 + l1 * h2
    return (h1 * h2 + (s >> 8)) & 0xFFFF


def _interior_fixed(cr: int, ci: int) -> bool:
    aci = abs(_s16(ci)) & 0xFFFF
    if aci >= 0x2000:
        return False
    c2 = _sqr16(aci)
    cq = (cr - 0x0400) & 0xFFFF
    acq = abs(_s16(cq)) & 0xFFFF
    if acq < 0x2000:
        q = (_sqr16(acq) + c2) & 0xFFFF
        if q < 0x2000:
            r = (q + cq) & 0xFFFF
            if r & 0x8000:
                return True
            if r < 0x2000 and _mul16(q, r) < (c2 >> 2):
                return True
    u = (cr + 0x1000) & 0xFFFF
    au = abs(_s16(u)) & 0xFFFF
    if au >= 0x2000:
        return False
    return ((_sqr16(au) + c2) & 0xFFFF) < 0x0100


def _iterate_fixed(zx: int, zy: int, cr: int, ci: int, maxit: int):
    n = 0
    iters = 0
    while True:
        ax, ay = abs(_s16(zx)) & 0xFFFF, abs(_s16(zy)) & 0xFFFF
        if ax >= 0x2000 or ay >= 0x2000:
            return n, iters
        x2, y2 = _sqr16(ax), _sqr16(ay)
        if ((x2 + y2) & 0xFFFF) >= 0x4000:
            return n, iters
        if n >= maxit:
            return None, iters
        r = (_mul16(ax, ay) << 1) & 0xFFFF
        if (zx ^ zy) & 0x8000:
            r = (-r) & 0xFFFF
        zy = (r + ci) & 0xFFFF
        zx = (x2 - y2 + cr) & 0xFFFF
        n += 1
        iters += 1


def render_fixed(cx, cy, width, maxit, julia=None):
    """Escape counts exactly as MANDEL.S computes them; also total iterations."""
    xl, yt, dx, dy = view_params(cx, cy, width)
    x0, y0, sdx, sdy = to_q20(xl), to_q20(yt), to_q20(dx), to_q20(dy)
    jr, ji = (to_q12(julia[0]), to_q12(julia[1])) if julia else (0, 0)
    grid, total = [], 0
    py = y0
    for _ in range(ROWS):
        row, px = [], x0
        for _ in range(COLS):
            pr, pi = (px >> 8) & 0xFFFF, (py >> 8) & 0xFFFF
            if julia:
                n, it = _iterate_fixed(pr, pi, jr, ji, maxit)
            elif _interior_fixed(pr, pi):
                n, it = None, 0
            else:
                n, it = _iterate_fixed(0, 0, pr, pi, maxit)
            row.append(n)
            total += it
            px = (px + sdx) & 0xFFFFFF
        grid.append(row)
        py = (py - sdy) & 0xFFFFFF
    return grid, total


def render_float(cx, cy, width, maxit, julia=None):
    """The algorithm FRACTAL.BAS runs (lines 40-150), in Python floats."""
    xl, yt, dx, dy = view_params(cx, cy, width)
    grid = []
    for r in range(ROWS):
        v = yt - r * dy
        row = []
        for k in range(COLS):
            u = xl + k * dx
            if julia:
                x, y, p, q = u, v, julia[0], julia[1]
            else:
                x, y, p, q = 0.0, 0.0, u, v
                t = u - 0.25
                s = t * t + v * v
                if s * (s + t) < v * v / 4 or (u + 1) ** 2 + v * v < 0.0625:
                    row.append(None)
                    continue
            n = 0
            while True:
                a, b = x * x, y * y
                if not (a + b < 4 and n < maxit):
                    break
                y = 2 * x * y + q
                x = a - b + p
                n += 1
            row.append(None if a + b < 4 else n)
        grid.append(row)
    return grid


# --- colors and the hi-res screen ------------------------------------------

def color_code(n, scheme: int) -> int:
    """Escape count -> 2-bit code (bit0 odd pixel, bit1 even pixel)."""
    if n is None:
        return 0
    if scheme == 3:
        return 3 if n % 2 else 0
    return n % 3 + 1


def _row_base(y: int) -> int:
    return 0x2000 + (y % 8) * 0x400 + ((y // 8) % 8) * 0x80 + (y // 64) * 0x28


def grid_to_hgr(grid, scheme: int) -> bytes:
    """Build the 8K hi-res page the 6502 renderer should leave behind."""
    pal = 0x80 if scheme == 2 else 0
    mem = bytearray([pal]) * 0x2000
    for y, row in enumerate(grid):
        base = _row_base(y) - 0x2000
        for c, n in enumerate(row):
            code = color_code(n, scheme)
            if code & 1:
                x = 2 * c + 1
                mem[base + x // 7] |= 1 << (x % 7)
            if code & 2:
                x = 2 * c
                mem[base + x // 7] |= 1 << (x % 7)
    return bytes(mem)
