# Performance

## Measured

The full Mandelbrot set: 140x192 color pixels, 32 iterations, center
-0.6, width 3.2. Times are emulated CPU cycles divided by the IIe's 1.023 MHz
clock.

| Engine | Time | Iterations |
|---|---|---|
| Applesoft BASIC | BASIC_TIME | about 122,000 |
| 6502 machine code | 3 min 11 s (195,184,607 cycles) | 122,260 |

About 1,600 cycles per iteration in machine code, including per-pixel
overhead. The interior test lets both engines skip the large black regions
without iterating.

## Applesoft speed tricks used in FRACTAL.BAS

- **Hot code at the lowest line numbers.** `GOTO` and `GOSUB` search from
  the start of the program for any line before the current one, so the inner
  loop lives at lines 40-150 and the menus at 1000 and up.
- **One-line inner loop.** Line 110 computes both squares, tests, updates
  and loops with `GOTO 110`, all on one line.
- **Reuse the squares.** `A = X*X: B = Y*Y` serve both the escape test and
  the next x.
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
