# Apple II Fractal Explorer

![Apple IIe](https://img.shields.io/badge/Apple%20IIe-6502-blue)
![Applesoft](https://img.shields.io/badge/Applesoft-BASIC-green)
![License](https://img.shields.io/badge/License-MIT-yellow)

Mandelbrot sets, Julia sets and the Sierpinski triangle on an Apple IIe, with
**two engines you can race**: the whole explorer in Applesoft BASIC, and a
3.5 KB 6502 machine-code renderer that draws the same picture far faster.

### [▶ Play it in your browser](https://www.scullinsteel.com/apple2/e#https://raw.githubusercontent.com/roberjo/basic-fractals/main/dist/FRACTALS.dsk)

No install: the link opens the Apple //jse emulator with the disk already in
the drive. Wait for the menu, then press **1**.

<p align="center"><img src="DOCS/images/demo.gif" width="560" alt="The 6502 engine drawing the Mandelbrot set line by line in the emulator, then zooming in (sped up)"></p>

| Full Mandelbrot, 140x192, 32 iterations, 1.023 MHz | Time |
|---|---|
| Applesoft BASIC engine | about 1 hour 45 minutes |
| 6502 machine-code engine | **3 min 11 s** |

Both come from emulated CPU cycles at a real Apple IIe's clock speed, not a
stopwatch. The 6502 time is a full measured run. The Applesoft time comes
from 19 measured rows (about 31,400 cycles per iteration plus 111,000 per
pixel), applied to the whole picture; see
[DOCS/PERFORMANCE_TIPS.md](DOCS/PERFORMANCE_TIPS.md). That makes the 6502
engine about 33 times as fast.

## Run it

The quickest way is the **Play it in your browser** link above. To load the
disk yourself:

1. Open an Apple IIe emulator in your browser, for example
   [Apple //jse](https://www.scullinsteel.com/apple2/e) or
   [Apple2TS](https://apple2ts.com).
2. Load [`dist/FRACTALS.dsk`](dist/FRACTALS.dsk) into drive 1 and boot it.
   In Apple //jse, use the folder button next to Disk 1, then type `PR#6` at
   the `]` prompt.
3. The menu appears after a few seconds. Press **1** for the Mandelbrot set.

**The race:** open the emulator in two windows, boot the disk in both, press
**E** in one of them to switch to Applesoft, and start both at the same time.

The disk also works on real hardware through ADTPro, a Floppy Emu or a
similar device. See [DOCS/INSTALLATION.md](DOCS/INSTALLATION.md).

## What's in the box

| | |
|---|---|
| **Explorer** | Pan with the arrows, zoom with Space and Z, three color schemes, nine famous places, adjustable Julia constant. Any key interrupts a drawing. |
| **Two engines** | Applesoft has 9-digit floating point math, so you can zoom deep, but it is slow. The 6502 engine uses 16-bit fixed point and is fast, but stops at a view width of 0.05. Past that, the program switches to Applesoft by itself. |
| **No DOS needed** | The disk carries its own 512-byte boot loader instead of Apple's DOS 3.3. It cold-starts Applesoft, loads the program and the machine code, and types `RUN` for you. |
| **Modern toolchain** | An Applesoft tokenizer and linter, the ca65 assembler, a disk image builder, and tests that run the real 6502 binary on a simulated CPU and compare every byte it draws. |

## How the 6502 engine is fast

- **Quarter-square multiplication.** `a*b = f(a+b) - f(|a-b|)` with
  `f(n) = n²/4` in a 1 KB table. An 8x8 multiply becomes two table reads and a
  subtraction, with no shift-and-add loop.
- **Fixed point, Q4.12.** 4096 means 1.0. Operands are shifted left 2 bits
  before multiplying, so the answer is simply the top 16 bits of the product.
- **Interior shortcuts.** Points in the main cardioid and the period-2 bulb
  never escape. A closed-form test skips them without iterating, in both
  engines, so the race stays fair.
- **Direct hi-res writes.** Table lookups for row addresses and pixel masks,
  with no `HPLOT`.

## Build it yourself

You need [cc65](https://cc65.github.io/) (`brew install cc65` or
`apt install cc65`) and Python 3.

```sh
make            # lint FRACTAL.BAS, assemble, tokenize, build dist/FRACTALS.dsk
pip install -r requirements-dev.txt
make test       # tokenizer/linter/disk tests + the 6502 run against the reference
```

The linter knows Applesoft's traps. Run on version 1.0 of this program, it
finds every bug that stopped it from running:

```text
$ python3 tools/applesoft.py lint tests/fixtures/FRACTAL_v1.BAS
error: line 160: name COLORSCHEME hides the keyword OR; Applesoft reads it as COL OR ...
error: line 8070: WHILE is not Applesoft (it's from another BASIC dialect)
error: line 110: XMAX and XMIN (line 110) are the same variable: only the first two letters count
...
```

It also caught a bug in version 2.0 while it was being written: `IF PA THEN`
is read by Applesoft as `IF P AT HEN`.

## Project layout

```text
FRACTAL.BAS            the program (Applesoft source, plain text)
asm/mandel.s           6502 renderer, loaded at $6000
asm/boot.s             DOS-free boot loader
tools/applesoft.py     tokenizer, lister, linter
tools/mkdisk.py        builds the .dsk
tools/fractal_ref.py   bit-exact Python model of the 6502 math
tools/sim6502.py       runs MANDEL.BIN on py65
tools/hgr2png.py       hi-res screen memory -> PNG
tests/                 unittest suite (run by CI)
dist/                  FRACTALS.dsk and MANDEL.BIN, built by make
DOCS/                  user guide, technical reference, math
```

## Documentation

- [The build story](DOCS/BUILD_STORY.md): how it went from not running to a bootable disk
- [User guide](DOCS/USER_GUIDE.md): menus, keys, famous places
- [Installation](DOCS/INSTALLATION.md): emulators, real hardware, typing it in
- [Technical reference](DOCS/TECHNICAL_REFERENCE.md): memory map, the 6502 interface, the boot loader, the toolchain
- [Performance](DOCS/PERFORMANCE_TIPS.md): measurements, and the Applesoft speed tricks used here
- [Fractal math](DOCS/FRACTAL_MATH.md)

## License

MIT. See [LICENSE](LICENSE).
