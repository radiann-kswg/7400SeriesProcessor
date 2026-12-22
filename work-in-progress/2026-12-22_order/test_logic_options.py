"""D36 比較表の分母、電気条件を区別する表記、タイミングの比較対象を固定する。"""
import unittest
from collections import Counter

import logic_options as logic


class Options(unittest.TestCase):
    def test_supply_comparison(self):
        def choices(groups):
            return {pos: mpn for group in groups.values() for pos, _, mpn, *_ in group}
        base = choices(logic.groups())
        alt = choices(logic.groups(supply=True))
        self.assertEqual({p: name for p, name in alt.items() if name != base[p]},
                         {"ctrl.U13":"SN74LS74AN", "nixie_scan.U11":"CD74HCT240E"})
        self.assertEqual(alt["ctrl.U4"], "SN74ALS74AN")
        self.assertEqual(alt["clk.U5"], "SN74ACT74N")
        self.assertEqual(alt["nixie_iso.U20"], "SN74ACT240N")
        self.assertEqual({n for n, k in Counter(alt.values()).items() if k > 1}, {"SN74S181NC"})
        self.assertEqual(choices(logic.groups()), base)

    def test_select_decode_buffer(self):
        data = logic.groups()
        for number, n in (("74x157", 8), ("74x138", 3), ("74x244", 4)):
            self.assertEqual(len({r[2] for r in data[number]}), n)
        receivers = {k: name for k, _, name, *_ in data["74x138"]}
        self.assertEqual(receivers, {"io.U1": "SN74F138N", "io.U2": "CD74ACT138E",
                                    "hex_mux.U8": "SN74HCT138N"})
        self.assertEqual({r[0]: r[2] for r in data["74x244"]}, {
            "io.U3": "SN74ALS244AN", "bsel.U3": "SN74AHCT244N",
            "pmem.U3": "SN74LS244N", "pmem.U4": "CD74ACT244E"})
        io = logic.json.loads((logic.WIP.parent / "hw/cards/io/card.json").read_bytes())
        pins = {x["ref"]: x["pins"] for x in io["components"] if "pins" in x}
        for k, signal in (("U1", "INRD_n"), ("U2", "OSTB_n")):
            self.assertEqual([pins[k][str(i)] for i in range(1, 7)],
                             ["IR8", "IR9", "IR10", signal, "GND", "IR11"])
        self.assertEqual(pins["U2"]["15"], "OSTB8_n")
        for pin in ("1", "19"):
            self.assertEqual(pins["U3"][pin], pins["U1"]["15"])

    def test_loadout(self):
        data = logic.groups()
        self.assertEqual((len(data), sum(map(len, data.values()))), (22, 73))
        self.assertEqual((len(data["74x74"]), len(data["74x240"])), (6, 10))
        names = Counter(row[2] for rows in data.values() for row in rows)
        self.assertEqual({n: k for n, k in names.items() if k > 1}, {"SN74S181NC": 2})

    def test_receivers(self):
        options = {k: (name, src, kind) for rows in logic.groups().values()
                   for k, _, name, src, kind, _ in rows}
        self.assertEqual(options["ctrl.U4"][0], "SN74ALS74AN")
        self.assertEqual(options["clk.U5"][0], "SN74ACT74N")
        self.assertEqual(options["pmem.U13"][0], "SN74HCT74N")
        for i in (13, 14, 16, 17):
            self.assertIn("TTL入力", options[f"hex_mux.U{i}"][2])
        for name, src, kind in options.values():
            if "CMOS入力" in kind:
                self.assertNotIn("TTL", src, name)


if __name__ == "__main__":
    unittest.main()
