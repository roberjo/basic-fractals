import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from mkdisk import PHYS_TO_DOS, build  # noqa: E402

BOOT = os.path.join(ROOT, "build", "BOOT.BIN")


def physical_sector(image, track, phys):
    off = (track * 16 + PHYS_TO_DOS[phys]) * 256
    return image[off:off + 256]


class DiskTest(unittest.TestCase):
    def setUp(self):
        self.boot = bytes([2]) + bytes(range(1, 200))
        self.program = bytes((i * 7) & 0xFF for i in range(5000))
        self.ml = bytes((i * 13 + 1) & 0xFF for i in range(3500))
        self.image = build(self.boot, self.program, self.ml)

    def test_size(self):
        self.assertEqual(len(self.image), 143360)

    def test_interleave_is_a_permutation(self):
        self.assertEqual(sorted(PHYS_TO_DOS), list(range(16)))

    def test_boot_sector_and_patched_header(self):
        s0 = physical_sector(self.image, 0, 0)
        self.assertEqual(s0[0], 2)                       # sectors for the ROM to load
        self.assertEqual(s0[4], 20)                      # program pages
        self.assertEqual(s0[5], 14)                      # MANDEL.BIN pages
        self.assertEqual(s0[6] | s0[7] << 8, 5000)       # program length

    def test_payload_reads_back_in_loader_order(self):
        """Read pages the way boot.s does: absolute sector k+2, physical order."""
        pages = []
        for k in range(20 + 14):
            track, phys = divmod(k + 2, 16)
            pages.append(physical_sector(self.image, track, phys))
        data = b"".join(pages)
        self.assertEqual(data[:5000], self.program)
        self.assertEqual(data[20 * 256:20 * 256 + 3500], self.ml)

    def test_limits(self):
        with self.assertRaises(ValueError):
            build(bytes(513), b"", b"")
        with self.assertRaises(ValueError):
            build(self.boot, bytes(0x2000), b"")

    @unittest.skipUnless(os.path.exists(BOOT), "run make first")
    def test_real_boot_loader_fits(self):
        with open(BOOT, "rb") as f:
            boot = f.read()
        self.assertLessEqual(len(boot), 512)
        self.assertEqual(boot[0], 2)
        self.assertEqual(boot[1], 0x6C)  # JMP (vec) at $0801


if __name__ == "__main__":
    unittest.main()
