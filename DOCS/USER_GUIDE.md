# User Guide

## Starting up

Boot `FRACTALS.dsk` (see [INSTALLATION.md](INSTALLATION.md)). After a few
seconds you'll see `RUN` typed at the `]` prompt by itself, and then the menu:

```text
 APPLE II FRACTAL EXPLORER 2.0

 1  MANDELBROT SET
 2  JULIA SET
 3  SIERPINSKI TRIANGLE
 4  FAMOUS PLACES
 5  SETTINGS
 6  HELP

 E  ENGINE: 6502 MACHINE CODE
 Q  QUIT
```

## Engines

**E** switches between the two renderers.

| | 6502 machine code | Applesoft BASIC |
|---|---|---|
| Full Mandelbrot (32 iterations) | about 3 minutes | about 1 hour 45 minutes |
| Math | 16-bit fixed point, steps of 1/4096 | 9-digit floating point |
| Deepest zoom | view width 0.05 | effectively unlimited |

If you zoom past what the 6502 engine can do, the program uses Applesoft for
that view by itself and switches back when you zoom out. Typing the program
in by hand (no disk) gives you the Applesoft engine only, and the menu says
`(NO MANDEL.BIN)`.

## Exploring

When a picture finishes you'll hear a beep. Then:

| Key | Does |
|---|---|
| Arrows, or I J K L | Move a quarter screen |
| Space or + | Zoom in 2x on the center |
| Z or - | Zoom out 2x |
| C | Next color scheme, and redraw |
| E | Switch engine, and redraw |
| R | Draw again |
| ? | Show position, width, iteration count and engine under the picture |
| T | Hide that text again |
| Esc or Q | Back to the menu |

**Any key stops a drawing in progress and does what that key does.** To
skip somewhere, keep pressing arrows without waiting for each picture to
finish. The 6502 engine checks the keyboard after every row. Applesoft checks
after every row too, but its rows take much longer.

## Famous places

| # | Place | Center | Width |
|---|---|---|---|
| 1 | The whole Mandelbrot set | -0.6, 0 | 3.2 |
| 2 | Seahorse Valley | -0.77, 0.13 | 0.35 |
| 3 | The north bulb | -0.11, 0.89 | 0.3 |
| 4 | The antenna spiral | -0.16, 1.035 | 0.12 |
| 5 | A mini Mandelbrot | -1.765, 0 | 0.1 |
| 6 | Julia: Douady's rabbit | c = -0.123 + 0.745i | 3.2 |
| 7 | Julia: the classic | c = -0.7 + 0.27015i | 3.2 |
| 8 | Julia: San Marco | c = -0.75 + 0i | 3.2 |
| 9 | Julia: Siegel disk | c = -0.391 - 0.587i | 3.2 |

The table is in DATA statements at lines 3600-3680 if you want to add your
own.

## Settings

- **Iterations (8-255).** More iterations show more detail at the edge of
  the set but take longer, mostly for points inside the set. 32 suits the
  full view. Use 64-128 for zoomed views.
- **Colors.**
  1. Green / violet / white bands.
  2. Orange / blue / white bands.
  3. White and black stripes, alternating with the escape count.

  The Apple II can't mix the two color groups within one 7-pixel byte, so
  each scheme stays inside one group.
- **Julia constant.** The *c* used by option 2. Interesting values sit near
  the edge of the Mandelbrot set.

## Sierpinski triangle

Option 3 plays the chaos game. Start at a point, then 30,000 times pick one
of the three corners at random and move halfway toward it. The triangle
appears out of the noise. Any key stops it early.

## Troubleshooting

| What you see | Why, and what to do |
|---|---|
| `]` prompt and nothing happens | The disk didn't boot. Check it's in drive 1 (slot 6), then type `PR#6`. |
| Menu says `(NO MANDEL.BIN)` | You typed or pasted the BASIC program without the disk. Only Applesoft is available. |
| Drawing is very slow | You're on the Applesoft engine. Press E, or zoom out past width 0.05. |
| Blocky edges when zoomed in close | The 6502's 1/4096 steps. Press E to redraw with Applesoft. |
| `?OUT OF MEMORY` after editing the program | The program must end below $2000 (hi-res page 1). `make` checks this. |
