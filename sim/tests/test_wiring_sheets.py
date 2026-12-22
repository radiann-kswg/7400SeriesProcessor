"""別冊の配線は KiCad の線だけで IC 間を追えること。"""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_handout, wiring_checklist
from scripts import gen_card as g
from scripts.build_wiring_viewer import book, circuit


class WiredSheets(unittest.TestCase):
    def test_pc(self):
        data = g.load_card("pc")
        parts, _, warnings = g.check_card(data)
        self.assertFalse(warnings)
        with tempfile.TemporaryDirectory() as tmp:
            path = g.write_schematic("pc", data, parts, wiring=Path(tmp))
            self.assertEqual(path.parent, Path(tmp))
            text = path.read_text(encoding="utf-8")
            self.assertIn("(junction ", text)
            _, nets = circuit(text)
            self.assertEqual(len(nets["CARRY"]), 1)
            self.assertEqual(len(nets["CK_I"]), 1)
            self.assertEqual(text, (g.ROOT / "hw/wiring/pc/pc.kicad_sch").read_text(encoding="utf-8"))

    def test_all_chips_connected_without_label_hops(self):
        # 実物の DIP 配列から座標を逆算し、ラベルで短絡せずに線の端点だけを探索。
        for f in g.CARDS.glob("*/card.json"):
            card = f.parent.name
            path = g.ROOT / "hw/wiring" / card / (card + ".kicad_sch")
            with self.subTest(card=card):
                text = path.read_text(encoding="utf-8")
                _, groups = circuit(text)
                pins = {}
                for part in g.load_card(card)["components"]:
                    if "kind" in part:
                        continue
                    ref = part["ref"]
                    block = next(b for b in text.split("  (symbol (lib_id ")[1:]
                                 if f'(property "Reference" "{ref}"' in b)
                    x, y = map(float, re.search(r'\(at ([\d.]+) ([\d.]+) 0\)', block).groups())
                    total = len(part["pins"])
                    for pin, net in part["pins"].items():
                        if net in {"NC", "GND", "VCC"}:
                            continue
                        i = int(pin)
                        row = min(i-1, total-i)
                        point = (round(x + (-15.24 if i <= total//2 else 15.24), 4),
                                 round(y + (row-(total//2-1)/2)*2.54, 4))
                        pins.setdefault(net, set()).add(point)
                for net, points in pins.items():
                    self.assertTrue(any(points <= group for group in groups[net]), (card, net))

    def test_viewer_routes(self):
        pages = book()
        self.assertEqual(set(pages), {p.parent.name for p in g.CARDS.glob("*/card.json")})
        # PC の右上から 2 本目。ピン番号を押したときにこの実線の端へ寄る。
        self.assertEqual(pages["pc"]["points"]["U1.15"], (233.68, 53.34))
        self.assertEqual({p[0] for p in pages["nixie_141"]["pins"]["K3"]}, {"U1.9", "J2.3"})
        self.assertNotIn("J12.61", pages["main"]["points"])
        self.assertIn(["reg8_574", "CLK", "J1.3"], pages["io"]["links"]["OSTB8_n"])
        self.assertIn(["ctrl", "ACK", "J1.37"], pages["main"]["links"]["ACK"])
        self.assertNotIn("PANEL_OK", pages["main"]["pins"])
        self.assertNotIn("NC", pages["main"]["links"])

    def test_register_view_follows_both_ends_of_j3(self):
        from scripts.build_wiring_viewer import register_view

        pages = book()
        html = register_view(pages)
        self.assertNotIn("/*SHEETS*/", html)
        embedded, _ = json.JSONDecoder().raw_decode(html.split("const pages=", 1)[1])
        for card in ("io", "reg8_574"):
            self.assertEqual(embedded[card]["svg"], pages[card]["svg"])
        signals = [("OSTB8_n", "CLK", 11), ("OE_n", "OE_n", 1)]
        signals += [(f"A{i}", f"D{i}", 2+i) for i in range(8)]
        signals += [(f"OUT{i}", f"Q{i}", 19-i) for i in range(8)]
        for pin, (io, reg, chip) in enumerate(signals, 3):
            with self.subTest(pin=pin):
                self.assertIn(["io", io, f"J3.{pin}"], pages["reg8_574"]["links"][reg])
                self.assertIn(["reg8_574", reg, f"J1.{pin}"], pages["io"]["links"][io])
                self.assertEqual({p[0] for p in pages["reg8_574"]["pins"][reg]},
                                 {f"J1.{pin}", f"U1.{chip}"})
                for card, net in (("io", io), ("reg8_574", reg)):
                    self.assertIn(f'data-net="{net}"', pages[card]["svg"])
        self.assertEqual({p[0] for p in pages["io"]["pins"]["OSTB8_n"]}, {"U2.15", "J3.3"})

    def test_register_power_links_and_bypasses(self):
        from scripts.build_wiring_viewer import register_view

        html = register_view(book())
        pair, _ = json.JSONDecoder().raw_decode(html.split("const pages=", 1)[1])
        for net, pin, chip in (("VCC", 1, 20), ("GND", 2, 10)):
            reg = pair["reg8_574"]
            io = pair["io"]
            self.assertEqual(reg["links"][net], [["io", net, f"J3.{pin}"]])
            self.assertIn(["reg8_574", net, f"J1.{pin}"], io["links"][net])
            self.assertEqual({p[0] for p in reg["pins"][net]},
                             {f"J1.{pin}", f"U1.{chip}", f"C1.{pin}"})
            self.assertTrue({f"J3.{pin}", f"C4.{pin}"} <= {p[0] for p in io["pins"][net]})
            for page, ref in ((reg, "C1"), (io, "C4")):
                self.assertIn([f"{ref}.{pin}", str(pin), "0.1u"], page["pins"][net])

    def test_same_svg_filename_in_two_chapters(self):
        # 配線図と端子図の両方に main.svg がある。印刷直前の参照を比較する。
        config = {"title": "main", "chapters": [
            {"title": name, "schematic": f"hw/{name}/main/svg/main.svg"}
            for name in ("wiring", "cards")
        ]}

        class BeforePrint(Exception):
            pass

        def check(doc):
            images = re.findall(r'<img class="schem-img" src="([^"]+)"', doc)
            self.assertEqual(len(images), 2)
            self.assertNotEqual(*images)
            raise BeforePrint

        with tempfile.TemporaryDirectory() as out, \
                patch.object(build_handout.shutil, "which", return_value="pandoc"), \
                patch.object(build_handout, "git_state", return_value="test"), \
                patch.object(build_handout, "read_text", return_value=json.dumps(config)), \
                self.assertRaises(BeforePrint):
            build_handout.build("main", "2026-12-21", Path(out), None, False, prepare_print=check)

    def test_review_sheets_match_the_wiring_book(self):
        root = g.ROOT / "docs/handouts"
        config = json.loads((root / "7400sCCP8_checklist.json").read_text(encoding="utf-8"))
        diagrams = json.loads((root / "7400sCCP8_wiring.json").read_text(encoding="utf-8"))
        pages = wiring_checklist.chapters(config["wiring_checklist"], build_handout.repo_path,
                                          build_handout.expand_include)
        counts = [7, 11, 6, 6, 9, 10, 5, 6, 7, 10, 3, 8, 5, 3, 3]
        for page, diagram, size in zip(pages, diagrams["chapters"], counts, strict=True):
            self.assertEqual(page[:2], (diagram["num"], diagram["title"]))
            self.assertEqual(page[3].count('class="tick"'), size)
        self.assertIn('class="later">向き', pages[7][3])
        self.assertEqual(pages[11][3].count('class="later">実測'), 6)
        self.assertIn("99 項目", config["contents"])
        self.assertEqual(sum(wiring_checklist.EXPECTED.values()), sum(counts))
        register = pages[12][3]
        self.assertEqual(register.count(">補足</td>"), 5)
        self.assertIn("項 01〜04 は四者", register)
        self.assertIn("項 05 は所有者と Codex", register)
        design = build_handout.expand_include('hw/cards/reg8_574/DESIGN.md section="## 8."', set())
        for item in re.findall(r"^- \[[ xX]\] (.+)$", design, re.MULTILINE):
            self.assertIn(item, register)

        # 再点検の印刷用。確認状態が混ざっても項番・本文・確認方法は変えない。
        def mixed_checks(spec, images):
            text = build_handout.expand_include(spec, images)
            if spec.startswith(("hw/cards/mul/DESIGN.md", "hw/cards/reg8_574/DESIGN.md")):
                text = text.replace("- [x] ", "- [ ] ").replace("- [ ] ", "- [X] ", 3)
            return text

        reprint = wiring_checklist.chapters(config["wiring_checklist"], build_handout.repo_path,
                                            mixed_checks)
        self.assertEqual(reprint, pages)
        self.assertNotIn("[x]", pages[4][3])
