# Performance

## Measured

The full Mandelbrot set: 140x192 color pixels, 32 iterations, center
-0.6, width 3.2. Times are emulated CPU cycles divided by the IIe's 1.023 MHz
clock.

| Engine | Time | Iterations |
|---|---|---|
| Applesoft BASIC | about 1 h 45 min (estimated, see below) | about 122,000 |
| 6502 machine code | 3 min 11 s (195,184,607 cycles) | 122,260 |

About 1,600 cycles per iteration in machine code, including per-pixel
overhead: about 33 times as fast as Applesoft.

**How the Applesoft time was measured.** A full Applesoft run takes hours,
so the emulator's cycle counter was read as each of the first 19 rows
started. A least-squares fit of row time against that row's iteration count
gives about **31,400 cycles per iteration** and **111,000 cycles per pixel**
of overhead (view math, the interior test, HPLOT), with every row within 3%.
Applied to the whole picture (122,078 iterations, 4,802 pixels skipped by the
interior test), that comes to 1.7-1.85 hours.

In both engines the interior test skips the large black regions without
iterating.

## Applesoft speed tricks used in FRACTAL.BAS

- **Hot code at the lowest line numbers.** `GOTO` and `GOSUB` search from
  the start of the program for any line before the current one, so the inner
  loop lives at lines 40-150 and the menus at 1000 and up.
- **One-line inner loop.** Line 110 computes both squares, tests, updates
  and loops with `GOTO 110`, all on one line.
- **Reuse the squares.** `A = X*X: B = Y*Y` serve both the escape test and
  the next x.
- **Create the hot variables first.** Applesoft looks variables up by
  searching its table in the order they were created. Line 1005 creates
  `A B X Y N M Q P ...` before anything else, so the inner loop finds them at
  once. Measured: rows got about 27% faster.
- **Short names, no `^`.** `X*X` is much faster than `X^2`, which goes
  through LOG and EXP.
- **Precomputed color table.** `C%(N)` replaces arithmetic in the plotting
  path.
- **Skip what you know.** The cardioid and bulb test.
- **Variables out of the program's way.** `LOMEM: 16384` puts variables in
  hi-res page 2, which is never shown. The program can then use everything up
  to $2000, and nothing gets shuffled when it is edited.

## Possible next steps for the 6502 engine

- Use the symmetry about the real axis for views that straddle it: nearly
  2x faster on the full set.
- A dedicated squaring table, saving one table lookup per square.
- Periodicity checking for deep-interior points away from the cardioid.
