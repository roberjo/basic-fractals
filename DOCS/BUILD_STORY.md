# Making a 1983 computer draw fractals in 2026

**[▶ Play it in your browser](https://www.scullinsteel.com/apple2/e#https://raw.githubusercontent.com/roberjo/basic-fractals/main/dist/FRACTALS.dsk)**: no install. Wait for the menu, then press **1**.

<p align="center"><img src="images/demo.gif" width="560" alt="The 6502 engine drawing the Mandelbrot set in an Apple IIe emulator, then zooming in (sped up)"></p>

I love the Apple II. I had an Apple II fractal explorer on GitHub: a long
BASIC program with menus, color schemes and pages of docs. I had never run it
on an Apple II. When I finally did, it didn't run at all.

This is how it went from "looks like Apple II code" to a bootable disk that
draws the Mandelbrot set 33 times faster than BASIC can, tested by a CI
pipeline, and playable from a link.

## Part 1: Why it didn't run

The Apple IIe has 64 KB of memory and a BASIC from 1978. The program had been
written as if it were a modern BASIC:

- **It needed 216 KB for two arrays.** `DIM C%(280,192)` and `P%(280,192)`
  are a 64 KB machine's whole memory, three times over.
- **It used keywords Applesoft doesn't have.** `WHILE`, `WEND` and `MOD` are
  from other BASICs.
- **Variable names only count to two letters.** In Applesoft `XMAX` and
  `XMIN` are the same variable, `XM`. So the width of the view was always
  zero.
- **Keywords hide inside names.** Applesoft tokenizes `COLORSCHEME` as
  `COL OR SCHEME`, a syntax error. It even reads `IF PA THEN` as
  `IF P AT HEN`.
- **Half the features were stubs.** Zoom, save and load printed a message and
  did nothing.

## Part 2: A linter for a 48-year-old BASIC

Before fixing anything I wanted a tool that would catch these mistakes, so
they could never come back. `tools/applesoft.py` is a tokenizer that follows
Applesoft's real rules, including the odd ones: spaces don't matter, the
first keyword match wins, and `AT` has its own special case. On top of that
is a linter.

Run on the old program, it finds every bug above. It also caught one in the
new version while I was writing it: a variable called `PA` in an `IF`
statement. That's the kind of bug you'd spend an evening on with a real
Apple II.

The same tokenizer turns the text file into the exact bytes Applesoft keeps
in memory, so the program goes straight onto a disk image without anyone
typing it in.

## Part 3: The BASIC rewrite

Version 2.0 is real Applesoft: Mandelbrot and Julia sets, the Sierpinski
triangle, panning and zooming, three color schemes, nine famous places, and
any key interrupts a drawing.

Applesoft is slow, so the code is arranged for speed:

- **The inner loop is one line.** `110 A = X * X: B = Y * Y: IF A + B < 4
  AND N < M THEN ... GOTO 110`
- **The hot code is at the lowest line numbers.** `GOTO` searches from the top
  of the program.
- **The busiest variables are created first.** Applesoft searches its
  variables in the order they were created. Moving one line made every row
  27% faster.
- **Known points are skipped.** A closed-form test skips the big black
  regions, which never escape.

The full Mandelbrot set still takes about **1 hour 45 minutes** at the real
Apple IIe's 1.023 MHz.

## Part 4: The 6502 engine

So I wrote the same renderer in 6502 assembly: `asm/mandel.s`, 3.5 KB,
assembled with ca65. The 6502 has no multiply instruction and no floating
point, so:

- **Fixed point.** Numbers are 16-bit, with 4096 meaning 1.0.
- **Multiplying with a table.** `a × b = (a+b)²/4 − (a−b)²/4`. With a table
  of squares divided by four, a multiply becomes two table lookups and a
  subtraction.
- **Plotting without `HPLOT`.** The Apple II's hi-res screen isn't laid out
  in order: row 1 is 1 KB after row 0. A table of row addresses and a table
  of pixel masks write color bits straight to screen memory.

It draws the full set in **3 minutes 11 seconds**, about **33 times as fast**
as BASIC, and you can switch engines with one key. Open two emulator windows
and race them.

## Part 5: A boot disk with no DOS

Apple's DOS 3.3 is still copyrighted, so I can't put it on the disk. Instead
the disk has its own **512-byte boot loader** (`asm/boot.s`):

1. The Disk II's ROM loads the loader and runs it.
2. The loader starts Applesoft, so you get the `]` prompt.
3. Before you can type, it uses Applesoft's keyboard hook to load the program
   and the machine code from the disk.
4. It types `RUN` for you.

It took one real bug to get there. Booting with `PR#6` hung forever. `PR#6`
leaves the screen-output hook pointing at the disk drive's boot code, so the
moment my loader printed "LOADING", the disk started booting again. Two ROM
calls to reset the screen and keyboard hooks fixed it.

## Part 6: Testing a computer you don't own

I don't have Apple II hardware, so everything is checked in software at two
levels.

**Every pixel, every commit.** The test suite loads the real `MANDEL.BIN`
into a simulated 6502 (py65), runs it, and compares the hi-res screen memory
byte for byte with a Python model of the same math. GitHub Actions builds the
disk, checks that it matches the committed one, and runs the tests.

**The real thing, in an emulator.** I booted the disk in
[Apple //jse](https://www.scullinsteel.com/apple2/e), an Apple IIe emulator
that runs in a web browser. Its CPU is reachable from the browser's
JavaScript console, which made it a debugger:

- When the boot hung, reading the program counter and stack showed exactly
  where.
- The emulator counts CPU cycles, so the timings above are emulated cycles
  divided by 1.023 MHz: real Apple IIe speed, not a stopwatch.
- The iteration count the program prints in the emulator (122,260) matches the
  simulator exactly.

## How to run it

**In your browser, one click:**
[play it here](https://www.scullinsteel.com/apple2/e#https://raw.githubusercontent.com/roberjo/basic-fractals/main/dist/FRACTALS.dsk).
The link tells Apple //jse to load the disk straight from GitHub.

**Keys:** **1** Mandelbrot · **2** Julia · **4** famous places · arrows pan ·
**Space** zoom in · **Z** zoom out · **C** colors · **E** switches engine ·
**Esc** menu.

**Speed:** to watch it at authentic Apple IIe speed, leave the emulator as it
is. To draw faster, open its settings (gear icon) and turn on Accelerated.

**Any other emulator:** download
[`dist/FRACTALS.dsk`](../dist/FRACTALS.dsk) and boot it in AppleWin, MAME
or Apple2TS. I've only tested it in Apple //jse.

**Build it from source:**

```sh
brew install cc65          # or: apt install cc65
make                       # lint, assemble, tokenize, build the disk
pip install -r requirements-dev.txt
make test                  # the 6502 runs on a simulator, checked byte for byte
```

## What I learned

- **Old constraints teach.** Two-letter variable names, 64 KB, no multiply
  instruction. Each one forced a better idea.
- **Modern tools make retro work pleasant.** A linter, an assembler, unit
  tests and CI turned "type it in and hope" into a normal engineering loop.
- **Test what you can't touch.** A simulator for every commit and an emulator
  for the real experience covered what I couldn't check on hardware.

I built this with [Claude Code](https://claude.com/claude-code) as a pair
programmer: it wrote the toolchain, the 6502 engine and the boot loader with
me, and drove the browser emulator to test them.

Code: https://github.com/roberjo/basic-fractals
