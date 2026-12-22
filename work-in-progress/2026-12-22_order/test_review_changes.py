"""試作案の端子変更を、型番が変わらない位置も含めて検出する。"""
import unittest

import logic_options
import review_changes


class ReviewChanges(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {row[0]: row[1:] for row in review_changes.review()}

    def test_coverage(self):
        base = {r[0] for group in logic_options.groups(supply=True).values() for r in group}
        self.assertTrue(base <= self.rows.keys())
        self.assertIn("pc.U3", self.rows)  # 1 か所の番号も含む
        self.assertEqual(self.rows["bsel.U1"][2], "現行維持")
        self.assertEqual(self.rows["bsel.U2"][:3], ("SN74F157AN", "MC74F157AN", "同じ配線で比較"))
        self.assertEqual(self.rows["bsel.U3"][1:4], ("SN74AHCT244N", "同じ配線で比較", ""))
        self.assertEqual(self.rows["reg8_574.U1"][2], "現行維持")

    def test_changed_pins_not_just_names(self):
        self.assertEqual(self.rows["ctrl.U6"][2:4], ("回路・基板変更", "10"))
        for ref in ("pmem.U3", "pmem.U4"):
            self.assertEqual(self.rows[ref][3], "3 4 5 6 7 8 9 11 12 13 14 15 16 17 18 19")
        self.assertNotIn("pmem.U16", self.rows)
        self.assertEqual(self.rows["hex_mux.U11"][3], "1 2 3 4 5 6 7 8 9")
        self.assertEqual({k for k,v in self.rows.items() if v[0] == "追加"},
                         {"ctrl.U14", "pmem.U15", "hex_mux.U16", "hex_mux.U17"})
        self.assertEqual(self.rows["clk.U7"][1], "SN74AHCT139N")
        self.assertIn("clk.U5", self.rows["ctrl.U13"][-1])

    def test_missing_data_never_means_drop_in(self):
        for ref in ("nixie_scan.U6", "hex_mux.U5", "power_entry.U1", "nixie_iso.U16"):
            self.assertEqual(self.rows[ref][2], "保留")
        self.assertEqual(self.rows["power_entry.U1"][:2], ("OKR-T/6-W12-C", "PTN78020WAH"))
        self.assertEqual(self.rows["nixie_iso.U16"][1], "TSR 0.5-2450")
        self.assertIn("電流", self.rows["nixie_scan.U11"][-1])

    def test_stop_while_jumping_and_in_skew(self):
        from sim.netlist import Card
        from sim.tests.test_cards import bits, byte
        q55, q65 = review_changes.turnaround, review_changes.check_latch
        for build, errors in [(q55.build, 255), (q65.build, 0)]:
            u3 = q55.devices(build("pmem"))["U3"]["pins"]
            latched = u3["11"] == "IR_OPEN"
            pairs = [(2+i, 19-i) for i in range(8)] if latched else q65.A_Y
            pc, wrong = Card("pc"), 0
            for lo in range(256):  # JP A5 実行中、RUN↓ により PD 下位が先に変わる
                def edge(clk, data):
                    pins = {u3[str(y)]: data[u3[str(d)]] for d, y in pairs}
                    return byte(pc.eval(dict(pins, PCK=clk, PC_EN=1, PC_LD_n=0, RST_n=1)), "PC")
                old = bits("PD", 0xA5, 8)
                edge(0, old)
                wrong += edge(1, old if latched else bits("PD", lo, 8)) != 0xA5
            self.assertEqual(wrong, errors)
        for name, limit in (("ACK", 32), ("RSEL", 94)):
            self.assertGreater(q55.margins(skew=limit)[name], 0)
            self.assertLess(q55.margins(skew=limit+1)[name], 0)

    def test_unwired_isolation_trial(self):
        for ref in ("nixie_scan.U11", "nixie_iso.U20", "nixie_iso.U21"):
            self.assertEqual(self.rows[ref][2:4], ("回路・基板変更", "未作図"))
        self.assertEqual(len(self.rows), 119)
        self.assertEqual(len(list(review_changes.review())), len(self.rows))
