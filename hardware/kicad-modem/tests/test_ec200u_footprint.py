"""EC200U footprint vs. the Quectel EC200U Series Hardware Design V1.0 (Figures 2, 39, 40)."""
import re
import sys
import unittest
from pathlib import Path

MODEM_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODEM_DIR / "tools"))
sys.path.insert(0, str(MODEM_DIR))
import generate_schematic as gen  # noqa: E402
import design_modem_v01 as design  # noqa: E402

PADS = gen.ec200u_pads()
MOD = MODEM_DIR / "lib" / "SGMM.pretty" / f"{gen.FP_NAME}.kicad_mod"


class Ec200uFootprintTests(unittest.TestCase):
    def test_144_pads_numbered_once(self):
        self.assertEqual(sorted(PADS), list(range(1, 145)))

    def test_pad_classes_match_figure_40(self):
        sizes = {}
        for shape, x, y, sx, sy in PADS.values():
            sizes[(min(sx, sy), max(sx, sy))] = sizes.get((min(sx, sy), max(sx, sy)), 0) + 1
        self.assertEqual(sizes, {(0.8, 2.5): 80, (1.1, 1.1): 36, (2.0, 3.0): 28})

    def test_pitches_and_spans(self):
        top = sorted(x for s, x, y, *_ in PADS.values() if abs(y + 14.25) < 1e-6)
        self.assertEqual(len(top), 20)
        self.assertAlmostEqual(top[-1] - top[0], 24.70, places=6)          # 24.70 = 19 * 1.3
        self.assertAlmostEqual(15.5 - top[-1], 2.95, places=6)             # 2.95 to the module edge
        left = sorted(y for s, x, y, *_ in PADS.values() if abs(x + 15.75) < 1e-6)
        gaps = [round(b - a, 2) for a, b in zip(left, left[1:])]
        self.assertEqual(gaps.count(1.3), 18)
        self.assertEqual(gaps.count(1.8), 1)                                # 7 + 1.80 gap + 13

    def test_pin_map_corners(self):
        """Pin assignment, Figure 2 (top view): pin 1 top of the left side, 19-36 along the bottom."""
        self.assertEqual(PADS[1][1:3], (-15.75, -12.6))
        self.assertEqual(PADS[18][1:3], (-15.75, 12.6))
        self.assertAlmostEqual(PADS[36][1], 12.55)
        self.assertAlmostEqual(PADS[37][2], 12.6)
        self.assertAlmostEqual(PADS[54][2], -12.6)
        self.assertAlmostEqual(PADS[55][1], 12.55)
        self.assertEqual(PADS[73][1:3], (2.4, -1.6))
        self.assertEqual(PADS[108][1:3], (-8.2, -9.6))
        self.assertEqual(PADS[117][1:3], (-11.0, -11.0))
        self.assertEqual(PADS[140][1:3], (-13.0, 11.0))

    def test_no_pads_overlap(self):
        items = list(PADS.items())
        for i, (n, (_, x, y, sx, sy)) in enumerate(items):
            for m, (_, x2, y2, sx2, sy2) in items[i + 1:]:
                apart = abs(x - x2) >= (sx + sx2) / 2 + 0.15 or abs(y - y2) >= (sy + sy2) / 2 + 0.15
                self.assertTrue(apart, f"pads {n} and {m} closer than 0.15 mm")

    def test_every_design_pin_exists(self):
        u1 = next(p for p in design.PARTS if p.ref == "U1")
        self.assertEqual(u1.footprint, gen.FP_NAME)
        for pin in u1.pins:
            self.assertIn(int(pin), PADS)

    @unittest.skipUnless(MOD.exists(), "footprint not generated")
    def test_written_file_matches_generator(self):
        text = MOD.read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r'\(pad "\d+" smd', text)), 144)
        self.assertEqual(text, gen.ec200u_footprint())


if __name__ == "__main__":
    unittest.main()
