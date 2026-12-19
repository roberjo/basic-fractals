"""Run the real MANDEL.BIN on a simulated 6502 and check every byte it draws.

Needs py65 (pip install -r requirements-dev.txt) and build/MANDEL.BIN
(make). The full-size render takes ~30 s of simulation per case.
"""

import hashlib
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from fractal_ref import grid_to_hgr, render_fixed, render_float  # noqa: E402

BIN = os.path.join(ROOT, "build", "MANDEL.BIN")
CLOCK_HZ = 1_023_000

try:
    import py65  # noqa: F401
    from sim6502 import run_render
except ImportError:  # pragma: no cover
    run_render = None


@unittest.skipIf(run_render is None, "py65 not installed")
@unittest.skipUnless(os.path.exists(BIN), "run make first")
class MandelBinTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(BIN, "rb") as f:
            cls.binary = f.read()

    def check(self, cx, cy, width, maxit, scheme=1, julia=None):
        screen, iters, cycles = run_render(self.binary, cx, cy, width, maxit, scheme, julia)
        grid, expected_iters = render_fixed(cx, cy, width, maxit, julia)
        expected = grid_to_hgr(grid, scheme)
        diff = sum(a != b for a, b in zip(screen, expected))
        self.assertEqual(diff, 0, f"{diff} bytes of the hi-res page differ")
        self.assertEqual(iters, expected_iters)
        return screen, iters, cycles

    def test_full_mandelbrot(self):
        screen, iters, cycles = self.check(-0.6, 0, 3.2, 32)
        print(f"\n  full Mandelbrot, 32 iterations: {iters} iterations, "
              f"{cycles / CLOCK_HZ:.0f} s on a 1 MHz Apple II")
        # Pin the picture itself, so an accidental change in both the 6502
        # code and the reference model can't slip through.
        self.assertEqual(hashlib.sha256(screen).hexdigest()[:16], "8ad04b143cdaed42")

    def test_julia_orange_blue(self):
        self.check(0, 0, 3.2, 24, scheme=2, julia=(-0.7, 0.27015))

    def test_zoomed_bands(self):
        self.check(-0.16, 1.035, 0.12, 40, scheme=3)


class AgreesWithApplesoftTest(unittest.TestCase):
    def test_fixed_point_matches_floating_point(self):
        """The 6502's 4-digit math should draw nearly the same picture as
        Applesoft's 9-digit floats; differences live on the set's edge."""
        fixed, _ = render_fixed(-0.6, 0, 3.2, 32)
        flt = render_float(-0.6, 0, 3.2, 32)
        same = sum(a == b for ra, rb in zip(fixed, flt) for a, b in zip(ra, rb))
        self.assertGreater(same / (140 * 192), 0.98)


if __name__ == "__main__":
    unittest.main()
