# Technical Reference

## Memory map

| Address | Use |
|---|---|
| $0220-$02BD | Boot hook (only while loading; it's Applesoft's input buffer) |
| $02F0-$02FB | Boot loader variables (only while loading) |
| $0801-~$1BE0 | `FRACTAL.BAS`, tokenized (must end below $2000) |
| $2000-$3FFF | Hi-res page 1: the picture |
| $4000-$5FFF | `LOMEM: 16384`: BASIC variables and arrays. Also the loader's staging area while booting |
| $6000-$6DAF | `MANDEL.BIN` (`HIMEM: 24576` keeps strings below it) |
| $F0-$FF | Zero page used by `MANDEL.BIN`, saved and restored on every call |

## The 6502 renderer (`asm/mandel.s`)

### Calling it from BASIC

POKE the parameter block, then `CALL 24576`. Lines 600-740 of `FRACTAL.BAS`
do exactly this.

| Address | Dec | Size | Meaning |
|---|---|---|---|
| $6003 | 24579 | 3 | Left edge, Q4.20 (1.0 = 2^20), two's complement |
| $6006 | 24582 | 3 | Top edge, Q4.20 |
| $6009 | 24585 | 3 | Column step (added), Q4.20 |
| $600C | 24588 | 3 | Row step (subtracted), Q4.20 |
| $600F | 24591 | 1 | Iteration limit 1-255 |
| $6010 | 24592 | 1 | 0 Mandelbrot, 1 Julia |
| $6011 | 24593 | 2 | Julia c, real part, Q4.12 (1.0 = 4096) |
| $6013 | 24595 | 2 | Julia c, imaginary part, Q4.12 |
| $6015 | 24597 | 1 | Color scheme 1-3 |
| $6016 | 24598 | 1 | **Out:** key that stopped the drawing (+128), or 0 |
| $6017 | 24599 | 3 | **Out:** total iterations computed |
| $601A | 24602 | 4 | `FRAC` signature, so BASIC can tell it's loaded |

Coordinates step in 24 bits, so 140 additions don't pile up rounding error.
The iteration itself runs in 16 bits (Q4.12, range ±8).

### The iteration

For each point: if |x| ≥ 2 or |y| ≥ 2, escape. Otherwise compute x², y²
and escape if x² + y² ≥ 4. Otherwise `y ← 2xy + ci`, `x ← x² - y² + cr`. The
order is the same as in Applesoft, so both engines count iterations the same
way, and the early |x| ≥ 2 test keeps every square below 4.0 so nothing
overflows.

**Multiplying.** Values are made positive, shifted left 2 bits (w = 4v,
less than 2^16) and multiplied as 16 x 16 bits using three or four 8 x 8
products. The top 16 bits of the result are the Q4.12 answer:
`(4a·4b)/65536 = ab/4096`. Each 8 x 8 product is

```text
a*b = f(a+b) - f(|a-b|)        f(n) = floor(n*n/4), n = 0..511
```

The two floors cancel because a+b and a-b have the same parity, so this is
exact. A square needs only `f(2n)`.

**Interior test (Mandelbrot only).** A point is in the main cardioid if
q(q + x - ¼) < y²/4, where q = (x - ¼)² + y². It is in the period-2 bulb if
(x + 1)² + y² < 1/16. Each operand is range-checked first.

**Colors.** The escape count n maps to a 2-bit code through a 256-byte
table. Bit 0 is the odd screen pixel of the pair (green, or orange) and bit
1 is the even pixel (violet, or blue); both together make white. Scheme 2
fills the screen with $80 first so every byte uses the orange/blue palette.
The rule matches `FRACTAL.BAS` line 1910.

### Testing

`tools/fractal_ref.py` repeats the 6502 arithmetic operation by operation in
Python. `tests/test_mandel.py` runs the real `MANDEL.BIN` on py65 (no Apple
ROMs needed) and requires every byte of the hi-res page, and the iteration
count, to match. It also pins a SHA-256 of the full Mandelbrot screen.

## The boot loader (`asm/boot.s`)

Apple's DOS 3.3 isn't ours to redistribute, so the disk boots itself:

1. The Disk II boot ROM loads physical sectors 0-1 of track 0 to $0800,
   because byte $0800 is 2.
2. The loader resets the I/O hooks (`PR#6` leaves the output hook pointing
   at the disk ROM), prints a banner, copies a small hook to $0220, points the
   keyboard input vector (KSW) at it, and cold-starts Applesoft at $E000.
3. At Applesoft's first `]` prompt, the hook runs instead of the keyboard. It
   re-reads the boot sectors with the ROM's own sector reader ($C65C). The ROM
   jumps to $0801 after every sector, and a flag in page 2 routes that to
   phase 2.
4. Phase 2 steps the head one half-track at a time and reads the payload:
   the program to $4000 and `MANDEL.BIN` to $6000.
5. The hook copies the program to $0801, sets VARTAB and PRGEND to its end and
   HIMEM to $6000, then returns `R`, `U`, `N`, Return as keystrokes and gives
   the keyboard back.

The payload starts at track 0, physical sector 2, in physical order.
`tools/mkdisk.py` writes each page to its DOS-order position in the `.dsk`.

## The toolchain

| Tool | Does |
|---|---|
| `tools/applesoft.py lint` | Hidden keywords (`COLORSCHEME` → `COL OR SCHEME`); spaced keywords (`PA THEN` → `P AT HEN`); two-letter name collisions; other dialects' statements (`WHILE`, `MOD`, `SELECT`...); missing GOTO/GOSUB targets; line order; lowercase; non-Apple characters; integer FOR variables; lines too long to type |
| `tools/applesoft.py tokenize` | The ROM's rules: spaces dropped, first match in table order, the `AT`/`ATN`/`A TO` special case, literal strings, REM and DATA |
| `tools/applesoft.py list` | Detokenizes a program, and checks its link pointers |
| `tools/mkdisk.py` | Boot sectors + payload → 143,360-byte `.dsk` |
| `tools/hgr2png.py` | Hi-res memory → PNG with approximate NTSC colors |

CI (`.github/workflows/build.yml`) runs `make`, `make test`, and fails if
`dist/` doesn't match what the sources build.
