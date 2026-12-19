#!/usr/bin/env python3
"""Build a bootable 140K Apple II disk image (.dsk, DOS 3.3 sector order).

    mkdisk.py BOOT.BIN PROGRAM.TOK MANDEL.BIN OUT.dsk

Track 0, physical sectors 0-1 hold BOOT.BIN. The payload (tokenized
program, then MANDEL.BIN, each padded to whole pages) follows from track 0,
physical sector 2, in physical sector order, which is the order boot.s
reads it in. Everything is laid out by physical sector and then written
to its DOS-order position in the file, because that is how emulators
read a .dsk.
"""

from __future__ import annotations

import sys

TRACKS, SECTORS, SECTOR_SIZE = 35, 16, 256
# physical sector -> logical (DOS 3.3) sector, i.e. position in a .dsk file
PHYS_TO_DOS = [0, 7, 14, 6, 13, 5, 12, 4, 11, 3, 10, 2, 9, 1, 8, 15]

# patch points in BOOT.BIN (see the header of boot.s)
OFF_NBAS, OFF_NML, OFF_BLEN = 4, 5, 6
STAGE_PAGES = 0x60 - 0x40   # program is staged at $4000-$5FFF
MAX_PROGRAM = 0x2000 - 0x0801  # and must end below hi-res page 1


def pages(data: bytes) -> list[bytes]:
    padded = data + bytes(-len(data) % SECTOR_SIZE)
    return [padded[i:i + SECTOR_SIZE] for i in range(0, len(padded), SECTOR_SIZE)]


def build(boot: bytes, program: bytes, ml: bytes) -> bytes:
    if len(boot) > 2 * SECTOR_SIZE:
        raise ValueError(f"boot loader is {len(boot)} bytes; it must fit in 512")
    if len(program) > MAX_PROGRAM:
        raise ValueError(f"program is {len(program)} bytes; it must end below $2000")
    prog_pages, ml_pages = pages(program), pages(ml)
    if len(prog_pages) > STAGE_PAGES:
        raise ValueError("program too big for the $4000 staging area")

    boot = bytearray(boot.ljust(2 * SECTOR_SIZE, b"\0"))
    boot[OFF_NBAS] = len(prog_pages)
    boot[OFF_NML] = len(ml_pages)
    boot[OFF_BLEN] = len(program) & 0xFF
    boot[OFF_BLEN + 1] = len(program) >> 8

    stream = [bytes(boot[:256]), bytes(boot[256:])] + prog_pages + ml_pages
    if len(stream) > TRACKS * SECTORS:
        raise ValueError("payload does not fit on the disk")
    image = bytearray(TRACKS * SECTORS * SECTOR_SIZE)
    for absolute, page in enumerate(stream):
        track, phys = divmod(absolute, SECTORS)
        offset = (track * SECTORS + PHYS_TO_DOS[phys]) * SECTOR_SIZE
        image[offset:offset + SECTOR_SIZE] = page
    return bytes(image)


def main(argv: list[str]) -> int:
    if len(argv) != 5:
        print(__doc__)
        return 2
    boot, program, ml = (open(p, "rb").read() for p in argv[1:4])
    image = build(boot, program, ml)
    with open(argv[4], "wb") as f:
        f.write(image)
    print(f"{argv[4]}: program {len(program)} bytes, MANDEL.BIN {len(ml)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
