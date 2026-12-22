"""L7805 系の放熱と出力幅の比較。仮定は linear_7805.md に記載。"""
from pathlib import Path
import re
import unittest

from power import LEFT, RIGHT


class LinearTest(unittest.TestCase):
    def test_output_span_even_without_ripple(self):
        # 出力に同じ電圧を足すだけでは上下限を同時に満たせない。
        for low, high in [(4.75, 5.25), (4.80, 5.20)]:
            self.assertGreater(5.010 - low, 5.250 - high)

    def test_small_branch(self):
        def tj(amps):
            return 35 + 50 * ((12.6 - 4.8) * amps + 12.6 * .008)

        self.assertAlmostEqual(tj(.10), 79.04)
        self.assertAlmostEqual(tj(.12), 86.84)
        self.assertGreater(tj(.25), 125)

    def test_five_independent_branches(self):
        left = LEFT + .12
        extra = 5 / 120
        # 同時に全負荷、Claude 案の入力降下仮定を再現。
        vin = 12.6 - .55 - .15 * (left + RIGHT)
        self.assertGreater(left / 2 + extra, 1)
        load = [left / 3 + extra] * 3 + [RIGHT / 2 + extra] * 2
        self.assertAlmostEqual(max(load), .746667, places=6)
        loss = [(vin - 5.13) * i + vin * .008 for i in load]
        self.assertAlmostEqual(sum(loss), 23.8253, places=4)
        self.assertAlmostEqual((85 - 35) / max(loss) - 5 - .5, 4.759, places=3)
        self.assertGreater(sum(load) + 5 * .008 + 3.75 / 10.5, 4)

    def test_whole_cards_without_joining_regulator_outputs(self):
        table = Path(__file__).resolve().parents[2] / "docs/design/J1.md"
        lines = table.read_text(encoding="utf-8").splitlines()
        ma = {int(row.split("|")[1].strip()[1:]): float(row.split("|")[7])
              for row in lines if re.match(r"^\| J(?:[1-9]|10|11) \|", row)}
        groups = ((1, 6), (2, 3, 4, 5), (11,), (8, 9, 10), (7,))
        self.assertEqual(sorted(j for group in groups for j in group), list(range(1, 12)))
        loads = [sum(ma[j] for j in group) + extra
                 for group, extra in zip(groups, (0, 0, 380 + 120, 0, 500))]
        for actual, expected in zip(loads, (679, 705, 646, 707.58, 702)):
            self.assertAlmostEqual(actual, expected)
        peak = max(loads) / 1000 + 5 / 120
        loss = (11.534 - 5.13) * peak + 11.534 * .008
        self.assertAlmostEqual(50 / loss - 5.5, 4.724, places=3)
        self.assertGreater(35 + loss * (5.5 + 4.8), 85)
