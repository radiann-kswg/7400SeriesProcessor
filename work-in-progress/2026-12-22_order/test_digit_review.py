import json
from pathlib import Path
import unittest

import digit_review as digit


class DigitReview(unittest.TestCase):
    def test_driver_to_tube_by_function(self):
        # 原資料 図1 の端子表を使い、コネクタの通し番号とは分ける。
        here = Path(__file__).resolve().parent

        def card(folder):
            return json.loads((folder / "card.json").read_text(encoding="utf-8"))

        driver = card(here.parents[1] / "hw/cards/nixie_141")
        display = card(here.parent / "2026-12-22_nixie_iso")
        u1, = (c["pins"] for c in driver["components"] if c["ref"] == "U1")
        j2, = (c["signals"] for c in driver["extra_connectors"] if c["ref"] == "J2")
        ports = {c["ref"]: c["signals"] for c in display["extra_connectors"]}
        self.assertEqual(j2, ports["J2"])
        self.assertEqual(len(j2), 10)
        for i in range(1, 9):
            tube = ports[f"J{10+i}"]
            self.assertEqual(len(tube), 12)
            self.assertEqual((tube[0], tube[11]), (f"TA{i}", "DPK"))
            for digit, pin in enumerate((16, 15, 8, 9, 13, 14, 11, 10, 1, 2)):
                contact = 10 if digit == 0 else digit
                tube_pin = 12 - contact
                net = f"K{digit}"
                self.assertEqual((u1[str(pin)], j2[contact - 1], tube[tube_pin - 1]),
                                 (net, net, net), (i, digit))

    def test_pinout(self):
        pins = digit.standard()
        self.assertEqual(pins, {1:"V12C",23:"GND",24:"GND",12:"GNDS",13:"V12S"})
        self.assertNotIn(2,pins)

    def test_light(self):
        self.assertLess(digit.current(200,.05,15000,.05)["margin"],0)
        c = digit.current(226,.01,22000,.01)
        self.assertLess(c["short"],24)
        self.assertGreater(c["margin"],0)
        self.assertLess(digit.current(226,.01,22000,.01,ctr=.17)["margin"],0)
        self.assertLess(c["nominal"],1.4)

    def test_open(self):
        self.assertEqual(digit.open_bcd(),(512,256,120,80,56))
        self.assertEqual(digit.parity(),(128,640,320))
