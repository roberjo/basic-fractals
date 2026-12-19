# Installation

You need an Apple IIe (any 64K Apple II with Applesoft in ROM should work),
real or emulated. The program has been tested on Apple //jse emulating an
Enhanced Apple IIe.

## In a browser emulator (easiest)

**Apple //jse** (<https://www.scullinsteel.com/apple2/e>):

1. Click the folder icon next to **Disk 1**, choose `dist/FRACTALS.dsk`, then
   **Open**.
2. Click on the screen and type `PR#6`, then Return.
3. Optional: **Options (F4) → Accelerated** runs it about 4x faster than a
   real IIe.

**Apple2TS** (<https://apple2ts.com>): drag `FRACTALS.dsk` onto drive 1
(not tested yet; reports welcome).

## In a desktop emulator

AppleWin, MAME (`mame apple2ee -flop1 FRACTALS.dsk`), Virtual ][ and
microM8 all read `.dsk` images. Put the disk in slot 6, drive 1 and boot.

## On real hardware

`FRACTALS.dsk` is a standard 140K DOS-order image. Ways to get it onto a
real machine:

- **Floppy Emu / BMOW** or another SD-card floppy emulator: copy the file to
  the card and select it.
- **ADTPro**: send it to a blank 5.25" floppy over serial or audio.
- **A modern PC with a Disk II-compatible interface** (Applesauce, Greaseweazle).

The loader drives the Disk II stepper motor itself (`asm/boot.s`, `seek`). It
works in emulators. Treat a real-drive run as unproven until someone reports
one.

## Typing it in (no disk)

`FRACTAL.BAS` is plain Applesoft. Paste it into an emulator, or type it in
the way magazine listings were. You'll have the Applesoft engine only: the
6502 engine needs `MANDEL.BIN` loaded at $6000.

If you have DOS 3.3 or ProDOS, you can get both: `BLOAD MANDEL.BIN,A$6000`
(`dist/MANDEL.BIN`), then `HIMEM: 24576`, then `RUN FRACTAL`.
