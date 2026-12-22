"""TI The TTL Data Book Vol. 2 (1985) p.3-539 とカードの端子を別々に照合する。"""
import json
import unittest
from pathlib import Path

from sim.ic74.ic74141 import VERIFIED, ic74141

HW = Path(__file__).resolve().parents[2] / "hw"


class Nixie141(unittest.TestCase):
    def test_socket(self):
        spec = json.loads((HW / "pinspec/74x141.json").read_text("utf8"))
        board = json.loads((HW / "cards/nixie_141/card.json").read_text("utf8"))
        build = json.loads((HW / "builds/default.json").read_text("utf8"))
        ic, cap = board["components"]
        self.assertEqual(ic["device"], "SN74141N")
        self.assertIn(ic["device"], spec["device_sources"])
        assignment = next(r for r in build["assignments"] if r["slot"] == "NIXIE")
        self.assertEqual((assignment["card"], assignment["device"]), (board["card"], ic["device"]))
        pins = {int(k): v for k, v in ic["pins"].items()}
        self.assertEqual([pins[p] for p in (3, 6, 7, 4, 12, 5)], board["connector"]["signals"])
        self.assertEqual([pins[p] for p in (3, 6, 7, 4)], ["BCD0", "BCD1", "BCD2", "BCD3"])
        self.assertEqual((pins[5], pins[12]), ("VCC", "GND"))
        self.assertEqual(cap["pins"], {"1": pins[5], "2": pins[12]})
        self.assertTrue(VERIFIED)
        j2 = board["extra_connectors"][0]["signals"]
        for value, leg in enumerate([16, 15, 8, 9, 13, 14, 11, 10, 1, 2] + [None] * 6):
            digit = ic74141(value)
            if leg is None:
                self.assertIsNone(digit)
                continue
            self.assertEqual(digit, value)
            self.assertEqual(spec["pins"][str(leg)]["dir"], "open_collector")
            self.assertEqual(pins[leg], f"K{digit}")
            self.assertEqual(j2[(value - 1) % 10], pins[leg])
