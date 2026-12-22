"""74x74/240 の分散と、16 進表示の 2 組同時駆動を避ける比較回路の検査。"""
import unittest
from collections import Counter

import hex_mux as hx


class WordPath(unittest.TestCase):
    def test_one_source(self):
        # 元の配線は PD/LD の 2 ドライバに別々の許可が来る。
        for card, count in ((hx.source(), 2), (hx.variant(), 1)):
            driven = Counter(net for c in card["components"] if c.get("part") == "74x574"
                             for net in c["pins"].values() if net.startswith("HD"))
            self.assertEqual(driven, Counter({f"HD{i}": count for i in range(16)}))

    def test_wires(self):
        c = hx.variant()
        ic = {p["ref"]: p["pins"] for p in c["components"]}
        paths = {}
        for n in (13, 14, 16, 17):
            m = ic[f"U{n}"]
            self.assertEqual([m[k] for k in ("1", "8", "15", "16")], ["WR", "GND", "GND", "VCC"])
            for a, b, y in ((2,3,4), (5,6,7), (11,10,9), (14,13,12)):
                self.assertNotIn(m[str(y)], paths)
                paths[m[str(y)]] = m[str(a)], m[str(b)]
        for i in range(16):
            r = ic[f"U{11 + i//8}"]
            self.assertEqual((r["1"], r["11"]), ("GND", "SHOW_B"))
            self.assertEqual(r[str(19-i%8)], f"HD{i}")
            for wr, name in enumerate(("PD", "LD")):
                self.assertEqual(paths[r[str(2+i%8)]][wr], f"{name}{i}")
        self.assertEqual(ic["U15"]["8"], "BLANK")
        for k in ("connector", "extra_connectors"):
            self.assertEqual(c[k], hx.source()[k])

    def test_budget(self):
        self.assertGreater(hx.setup(), 50)
        self.assertEqual(hx.setup(), 61)
        self.assertEqual(hx.hold(), 67)
        self.assertEqual(hx.width(), 87)
        self.assertTrue(all(t < 100 for t in (hx.setup(), hx.hold(), hx.width())))


if __name__ == "__main__":
    unittest.main()
