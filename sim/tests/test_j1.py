"""D49 の接続口をカード・信号辞書・端子表と突き合わせる。"""
import hashlib
import unittest

from scripts.gen_card import CardError, check_card, connectors, load_card
from scripts.j1_proposal import TABLE, allocation, render, routes


class TestJ1(unittest.TestCase):
    def test_revision_a(self):
        # 両端・生成表を同時に変更しても、版 A のビット入替や極数の変化を検出する。
        rows = [mate + ":" + ",".join(pins) for mate, pins in allocation().items()]
        self.assertEqual(hashlib.sha256("\n".join(rows).encode()).hexdigest(),
                         "6f9d5212fde849b3cf76030445603d3d1d169e202187bc599f91d2fd34e2ff81",
                         "D49 の割当と相違。J1_PINS.md の端子順の差分を確認する")

    def test_interface(self):
        for name, count in (("loader_port", 31), ("panel_port", 6)):
            _, nets, warnings = check_card(load_card(name))
            self.assertEqual(warnings, [])
            self.assertEqual(len(nets), count)
            self.assertNotIn("NC", nets)
            for ends in nets.values():
                self.assertEqual(sum(e.startswith("X1.") for e in ends), 1)
                self.assertTrue(any(e.startswith("J1.") for e in ends))

    def test_mates(self):
        pins = allocation()
        for num, card in enumerate("alu8 mul ram acc bsel rsel ctrl pc clk pmem".split(), 1):
            actual = load_card(card)["connector"]["signals"]
            self.assertEqual(pins[card], actual)
            self.assertEqual(list(pins)[num-1], card)
            self.assertEqual(len(pins[card]), [40,24,28,22,36,40,40,26,22,76][num-1])
        self.assertEqual(pins["pmem"][74:], ["NC", "GND"])
        self.assertEqual(pins["loader"][60], "NC")
        self.assertEqual([i for i, net in enumerate(pins["loader"], 1) if net == "VCC"], [1, 63])
        self.assertEqual(pins["loader"][56:60:2], ["RUN_SW", "RUN"])
        self.assertEqual(pins["panel"][0], "VCC")
        self.assertEqual(sum(map(len, pins.values())), 488)
        self.assertEqual(sum(row.count("NC") for row in pins.values()), 2)
        self.assertNotIn("PANEL_OK", routes(pins))
        self.assertEqual(pins["io"], load_card("io")["extra_connectors"][0]["signals"])
        for port, count in (("loader", 64), ("io", 60), ("panel", 10)):
            self.assertEqual(len(pins[port]), count)
            self.assertEqual(pins[port][1::2], ["GND"] * (count//2))

    def test_backplane(self):
        data = load_card("main")
        jacks = connectors(data)
        self.assertEqual([j["ref"] for j in jacks], [f"J{i}" for i in range(1, 14)])
        for jack, card in zip(jacks, "alu8 mul ram acc bsel rsel ctrl pc clk pmem io loader_port panel_port".split(), strict=True):
            self.assertEqual(jack["signals"], load_card(card)["connector"]["signals"])
        _, nets, warnings = check_card(data)
        self.assertEqual(warnings, [])
        self.assertNotIn("NC", nets)
        self.assertEqual((len(nets), len(nets["GND"]), len(nets["VCC"])), (127, 150, 27))
        self.assertEqual(sum(map(len, nets.values())), 486)

    def test_ground_reserves(self):
        for name, neighbours in (("io", "A5 A6 A7 R0 R1 R2 R3 R4 R5"), ("loader_port", "PD1 PD2 PD3 PD4 PD5 PD6 PD7 PD8 PD9")):
            data = load_card(name)
            for jack in connectors(data)[:2]:
                self.assertEqual(set(jack["reserve"]), {str(n) for n in range(28, 45, 2)})
                self.assertEqual(jack["signals"][26:43:2], neighbours.split())
                for n in range(28, 45, 2):
                    self.assertEqual(jack["signals"][n-1], "GND")
                    self.assertTrue(jack["reserve"][str(n)])
            data["connector"]["signals"][27] = "VCC"
            with self.assertRaisesRegex(CardError, "28.*GND"):
                check_card(data)

    def test_isolated_contacts(self):
        for name in ("main", "pmem", "loader_port"):
            data = load_card(name)
            jack = next(j for j in connectors(data) if "NC" in j["signals"])
            i = jack["signals"].index("NC")
            self.assertTrue(jack["nc"][str(i+1)])
            jack["signals"][i] = "GND"
            with self.assertRaisesRegex(CardError, "NC"):
                check_card(data)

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
