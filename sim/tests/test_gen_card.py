"""カード生成器の参照名・直流駆動経路検査。"""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.gen_card import CardError, check_card, load_card, net_purposes, passive_spec, write_schematic


class TestCardValidation(unittest.TestCase):
    def test_ctrl_sheet_fits_layers_and_has_stable_ids(self):
        card = load_card("ctrl")
        components, _, warnings = check_card(card)
        self.assertEqual(warnings, [])
        with tempfile.TemporaryDirectory() as tmp, patch("scripts.gen_card.CARDS", Path(tmp)):
            (Path(tmp) / "ctrl").mkdir()
            text = write_schematic("ctrl", card, components).read_text(encoding="utf-8")
            self.assertEqual(write_schematic("ctrl", card, components).read_text(encoding="utf-8"), text)
        self.assertIn('(paper "A2")', text)
        ids = re.findall(r'\(uuid "([^"]+)"\)', text)
        self.assertEqual(len(ids), len(set(ids)))
        body = text.split("  (symbol (lib_id", 1)[1]
        for x, y in re.findall(r'\((?:at|xy) ([-\d.]+) ([-\d.]+)', body):
            self.assertTrue(10 <= float(x) <= 584 and 10 <= float(y) <= 410, (x, y))

    def test_multicolumn_notes_have_unique_ids(self):
        card = load_card("clk")
        components, _, warnings = check_card(card)
        self.assertEqual(warnings, [])
        with tempfile.TemporaryDirectory() as tmp, patch("scripts.gen_card.CARDS", Path(tmp)):
            (Path(tmp) / "clk").mkdir()
            text = write_schematic("clk", card, components).read_text(encoding="utf-8")
        self.assertGreater(text.count('(text "Nets:'), 1)
        ids = re.findall(r'\(uuid "([^"]+)"\)', text)
        self.assertGreater(len(ids), 0)
        self.assertEqual(len(ids), len(set(ids)))

    def test_pc_fixed_output_enable(self):
        path = Path(__file__).resolve().parents[2] / "hw/cards/pc/card.json"
        card = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(check_card(card)[2], [])
        latch = next(c for c in card["components"] if c["part"] == "74x573")
        latch["pins"]["1"] = "VCC"
        self.assertEqual(sum("駆動元が無い" in w for w in check_card(card)[2]), 8)
        latch["pins"]["1"] = "GND"
        latch["pins"]["12"] = "PC0"
        self.assertTrue(any("PC0 にトーテムポール出力が 2" in w for w in check_card(card)[2]))

    def test_led_polarity_and_no_dc_path(self):
        pins = passive_spec("LED")["pins"]
        self.assertEqual((pins["1"]["name"], pins["2"]["name"]), ("K", "A"))
        self.assertTrue(any("FLOAT に駆動元が無い" in w for w in self.check_input_path("VCC", kind="LED")))

    def test_connector_ref_must_be_unique(self):
        data = {"components": [{"ref": "J1"}], "connector": {"ref": "J1", "signals": []}}
        with self.assertRaisesRegex(CardError, "参照名が重複"):
            check_card(data)

    def test_net_range_keeps_suffix(self):
        self.assertEqual(net_purposes({"nets": {"RQ0..1_n": "x", "A0..1": "y"}}),
                         {"RQ0_n": "x", "RQ1_n": "x", "A0": "y", "A1": "y"})

    def check_input_path(self, second_terminal, *, kind="R", connector=None, extra_resistor=False):
        components = [
            {"ref": "U1", "part": "TEST", "pins": {"1": "FLOAT", "2": "OUT"}},
            {"ref": "X1", "kind": kind, "pins": {"1": "FLOAT", "2": second_terminal}},
        ]
        if second_terminal == "NC":
            components[1]["nc"] = {"2": "intentionally unconnected"}
        if extra_resistor:
            components.append({
                "ref": "X2", "kind": "R", "pins": {"1": "NC", "2": "VCC"},
                "nc": {"1": "intentionally unconnected"},
            })
        data = {
            "components": components,
            "nets": {"FLOAT": "入力", "OUT": "出力"},
        }
        if connector:
            data["connector"] = connector
        pinspec = {"pins": {
            "1": {"name": "IN", "dir": "input"},
            "2": {"name": "OUT", "dir": "output"},
        }}
        with patch("scripts.gen_card.load_pinspec", return_value=(pinspec, None)):
            return check_card(data)[2]

    def test_capacitor_does_not_provide_dc_drive(self):
        warnings = self.check_input_path("VCC", kind="C")
        self.assertTrue(any("FLOAT に駆動元が無い（直流経路なし）" in w for w in warnings))

    def test_resistor_to_supply_provides_dc_drive(self):
        warnings = self.check_input_path("VCC")
        self.assertFalse(any("FLOAT に駆動元が無い" in w for w in warnings))

    def test_resistor_to_output_provides_dc_drive(self):
        warnings = self.check_input_path("OUT")
        self.assertFalse(any("FLOAT に駆動元が無い" in w for w in warnings))

    def test_resistor_to_connector_provides_dc_drive(self):
        warnings = self.check_input_path("EXT", connector={"ref": "J1", "signals": ["EXT"]})
        self.assertFalse(any("FLOAT に駆動元が無い" in w for w in warnings))

    def test_unconnected_resistor_terminal_does_not_create_dc_path(self):
        warnings = self.check_input_path("NC", extra_resistor=True)
        self.assertTrue(any("FLOAT に駆動元が無い（直流経路なし）" in w for w in warnings))

    def check_network(self, common):
        """入力 FLOAT と出力 OUT を、共通端子型の集合抵抗 RN1 の素子につなぐ。"""
        data = {
            "components": [
                {"ref": "U1", "part": "TEST", "pins": {"1": "FLOAT", "2": "OUT"}},
                {"ref": "RN1", "kind": "RN", "pins": {"1": common, "2": "FLOAT", "3": "SPARE"}},
            ],
            "nets": {"FLOAT": "入力", "OUT": "出力", "SPARE": "予備"},
        }
        if common == "NC":
            data["components"][1]["nc"] = {"1": "intentionally unconnected"}
        pinspec = {"pins": {
            "1": {"name": "IN", "dir": "input"},
            "2": {"name": "OUT", "dir": "output"},
        }}
        with patch("scripts.gen_card.load_pinspec", return_value=(pinspec, None)):
            return check_card(data)[2]

    def test_network_common_to_supply_provides_dc_drive(self):
        warnings = self.check_network("VCC")
        self.assertFalse(any("FLOAT に駆動元が無い" in w for w in warnings))

    def test_network_without_common_does_not_create_dc_path(self):
        warnings = self.check_network("NC")
        self.assertTrue(any("FLOAT に駆動元が無い（直流経路なし）" in w for w in warnings))

    def test_network_needs_three_pins(self):
        data = {"components": [{"ref": "RN1", "kind": "RN", "pins": {"1": "VCC", "2": "X"}}]}
        with self.assertRaisesRegex(CardError, "3 ピン以上"):
            check_card(data)


if __name__ == "__main__":
    unittest.main()
