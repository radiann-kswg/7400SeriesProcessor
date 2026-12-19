"""J1 固定候補を現行配線・システム信号・確認用の端子表と突き合わせる。"""
import unittest

from scripts.gen_card import load_card
from scripts.j1_proposal import TABLE, allocation, render, routes


class TestJ1(unittest.TestCase):
    def test_mates(self):
        pins = allocation()
        for num, card in enumerate("alu8 mul ram acc bsel rsel ctrl pc clk pmem".split(), 1):
            actual = load_card(card)["connector"]["signals"]
            self.assertEqual(pins[card][:len(actual)], actual)
            self.assertEqual(list(pins)[num-1], card)
            self.assertEqual(len(pins[card]), [40,24,28,22,36,40,40,26,22,76][num-1])
        self.assertEqual(pins["pmem"][74:], ["予約", "GND"])
        self.assertEqual(pins["loader"][60], "予約")
        self.assertEqual([i for i, net in enumerate(pins["loader"], 1) if net == "VCC"], [1, 63])
        self.assertEqual(pins["loader"][56:60:2], ["RUN_SW", "RUN"])
        self.assertEqual(pins["panel"][0], "VCC")
        self.assertEqual(sum(map(len, pins.values())), 488)
        self.assertEqual(sum(row.count("予約") for row in pins.values()), 2)
        self.assertNotIn("PANEL_OK", routes(pins))
        self.assertEqual(pins["io"], load_card("io")["extra_connectors"][0]["signals"])
        for port, count in (("loader", 64), ("io", 60), ("panel", 10)):
            self.assertEqual(len(pins[port]), count)
            self.assertEqual(pins[port][1::2], ["GND"] * (count//2))

    def test_paths(self):
        paths = routes(allocation())
        self.assertEqual(len(paths), 125)
        self.assertEqual(paths["PCK"], (["J7.38"], ["J8.3"]))
        self.assertEqual(paths["ACK"], (["J7.37"], ["J4.3"]))
        self.assertEqual(paths["LBUF_n"], (["J10.70"], ["J12.23"]))
        self.assertEqual(paths["PWE_n"], (["J12.21"], ["J10.24"]))
        self.assertEqual(paths["RESET_SW"], (["J10.73", "J13.7"], ["J9.6"]))
        self.assertEqual(paths["PD15"][0], ["J10.45", "J12.55"])
        self.assertEqual(paths["R7"][0], ["J6.35", "J11.47"])

    def test_reject_unpaired_signal(self):
        pins = allocation()
        pins["clk"][9] = "RUN"
        with self.assertRaisesRegex(ValueError, "RUN が重複"):
            routes(pins)
        pins["clk"][9] = "GND"
        with self.assertRaisesRegex(ValueError, "RUN_SW 端子の過不足"):
            routes(pins)

    def test_review_copy(self):
        self.assertEqual(TABLE.read_text(encoding="utf-8"), render(allocation()))
