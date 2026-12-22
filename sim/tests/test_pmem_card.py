"""電源境界・PD バス・ローダとの受け渡しをカードのピンから検証する。"""
import copy
import json
import unittest
from itertools import product

from scripts.gen_card import ROOT, CardError, check_card, load_card, net_purposes
from sim.pmem import ProgramMemory


class TestProgramCard(unittest.TestCase):
    def test_reset_holds_clock_until_memory_returns(self):
        from sim.clock import ClockCard
        from sim.pmem_card import ProgramCard
        clock, card = ClockCard(), ProgramCard()
        for ce2, step, expected in ((0, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 1), (0, 1, 0)):
            # RESET_SW は開放。D26 と clk の RC が整定した時点。
            reset = card.cycle(ce2=ce2, rst_n=0)["RESET_SW"]
            n = clock.eval(reset=reset, run_sw=1, step=step)
            self.assertEqual((n["RST_n"], n["RUN"], n["T0_n"]), (ce2, expected, 0))

    def test_instruction_fetch(self):
        from sim import isa
        from sim.machine import Machine
        from sim.pmem_card import ProgramCard
        from sim.structural import Structural
        rom = [isa.encode(i >> 4, i & 15, 255-i) for i in range(256)]
        card = ProgramCard()
        card.cycle()
        for i, word in enumerate(rom):
            card.cycle(la=i, loe_n=0, data=word)
            card.cycle(la=i, loe_n=0, data=word, pwe_n=0)
            card.cycle(la=i, loe_n=0, data=word)
        card.cycle()
        for pc in range(256):
            m, s = Machine(rom, list(range(16))), Structural([0]*256, list(range(16)))
            m.pc = s.pc = pc
            m.a = s.a = 0x35
            for cpu in (m, s):
                cpu.ram_lo.eval((255-pc) & 15, 0xA, me=0, we=0)
                cpu.ram_hi.eval((255-pc) & 15, 0x5, me=0, we=0)
            s.rom[pc] = card.cycle(pc=pc, run=1)["ir"]
            self.assertEqual(s.rom[pc], rom[pc])
            m.step()
            s.cycle()
            self.assertEqual((m.pc, m.a, m.c, m.z, m.out, m.ram_lo.mem, m.ram_hi.mem),
                             (s.pc, s.a, s.c, s.z, s.out, s.ram_lo.mem, s.ram_hi.mem), pc)

    def test_sram_by_processor(self):
        hw = ROOT / "hw"
        parts = json.loads((hw / "parts_non74.json").read_text(encoding="utf-8"))["parts"]
        memory = {p["PartNumber"]: p for p in parts if p["PartNumber"] in ("6264", "62256")}
        for pn, cpu, special in (("6264", "7400sCCP8", ["NC", "CE2"]),
                                 ("62256", "7400sCCP16", ["A14", "A13"])):
            entry = memory[pn]
            self.assertEqual(entry["Processor"], cpu)
            spec = json.loads((ROOT / entry["Verified"]["Pinspec"]).read_text(encoding="utf-8"))
            self.assertEqual(spec["part"], pn)
            self.assertIn(spec["source"]["mpn"], entry["Candidates"])
            self.assertEqual([spec["pins"][n]["name"] for n in ("1", "26")], special)

        build = json.loads((hw / "builds/default.json").read_text(encoding="utf-8"))
        slot = next(s for s in build["assignments"] if s["slot"] == "PMM")
        self.assertEqual(slot["parts"], ["6264", "6264"])
        self.assertIn(slot["device"], memory["6264"]["Candidates"])
        components = {c["ref"]: c for c in load_card("pmem")["components"]}
        for ref in ("U8", "U9"):
            chip = components[ref]
            self.assertEqual((chip["part"], chip["device"]), ("6264", slot["device"]))
            self.assertEqual([chip["pins"][n] for n in ("1", "26")], ["NC", "CE2"])

    def test_backup_and_reset_path(self):
        parts = {p["ref"]: p for p in load_card("pmem")["components"]}
        pins = {ref: part["pins"] for ref, part in parts.items()}
        self.assertEqual(pins["BT1"], {"1": "BAT_POS", "2": "GND"})
        self.assertEqual(pins["R10"], {"1": "BAT_POS", "2": "BAT_R"})
        self.assertEqual(pins["D25"], {"1": "VBAT", "2": "BAT_R"})
        self.assertEqual([pins["U10"][str(i)] for i in (1, 2, 3, 4, 12, 13, 15, 16)],
                         ["VBAT", "VCC_SRAM", "VCC", "GND", "CE_n", "GND", "CE2", "POR"])
        self.assertEqual(pins["R11"], {"1": "VCC", "2": "POR"})
        self.assertEqual(pins["D26"], {"1": "RESET_SW", "2": "POR"})
        for i in range(1, 10):
            rail = "VCC_SRAM" if i in (8, 9) else "VCC"
            self.assertEqual(pins[f"C{i}"], {"1": rail, "2": "GND"})
            self.assertEqual(parts[f"C{i}"]["role"], f"U{i}のパスコン")
            if i in (8, 9):
                self.assertEqual(pins[f"U{i}"]["28"], rail)

    def test_loader_cannot_replace_running_instruction(self):
        from sim.pmem_card import ProgramCard
        card = ProgramCard()
        card.cycle()
        card.cycle(la=25, loe_n=0, pwe_n=0, data=0xA55A)
        for run, phase in ((1, 0), (1, 1), (0, 1)):
            n = card.cycle(pc=25, la=25, run=run, t0_n=phase, loe_n=0, pwe_n=0, data=0x1234)
            self.assertEqual((n["ir"], n["OE_n"], n["LBUF_n"], n["WE_n"]), (0xA55A, 0, 1, 1))

    def test_power_rail(self):
        card = load_card("pmem")
        self.assertEqual(check_card(card)[2], [])
        for ref, pin, wrong in (("U8", "28", "VCC"), ("U9", "28", "VBAT"),
                                ("U10", "2", "VCC"), ("U10", "2", "ORPHAN"),
                                ("U1", "16", "VCC_SRAM")):
            broken = copy.deepcopy(card)
            next(c for c in broken["components"] if c["ref"] == ref)["pins"][pin] = wrong
            with self.subTest(ref=ref, pin=pin), self.assertRaises(CardError):
                check_card(broken)

    def test_program_and_fetch(self):
        from sim.pmem_card import ProgramCard
        cpu = ProgramMemory([0] * 256)
        card = ProgramCard()
        card.cycle()
        for i in range(256):
            for run, write, wi in product(range(2), repeat=3):
                pc = 255 - i
                value = (i << 8) | pc
                b = cpu.bus(pc, i, run=run, write=write, wi=wi, data=value)
                a = card.cycle(pc, i, run, 0, b.loe_n, b.pwe_n, value)
                self.assertEqual((a["pa"], a["ir"], a["WE_n"]), (b.pa, b.ir, b.pwe_n))
                self.assertEqual((a["address_led"], a["word_led"]), (b.pa, b.ir))
                self.assertEqual(card.words, cpu.words)
        for i in range(256):
            self.assertEqual(card.cycle(pc=i, run=1, t0_n=1)["ir"], i << 8 | (255-i))

    def test_boundary_and_selection(self):
        from sim.pmem_card import ProgramCard
        card = ProgramCard()
        system = json.loads((ROOT / "hw/system.json").read_text(encoding="utf-8"))
        blocks = {b["id"] for b in system["blocks"] if b.get("card") == "pmem"}
        nets = {}
        for s in system["signals"]:
            receivers = {t if isinstance(t, str) else t["block"] for t in s["to"]}
            peers = set(s["from"]) | receivers
            if peers & blocks and peers - blocks:
                if s["name"] == "T0_n / T2_n / T3_n":
                    self.assertIn({"block": "PMGUARD", "label": "T0_n"}, s["to"])
                    nets["T0_n"] = ""
                else:
                    nets[s["name"]] = ""
        self.assertCountEqual(load_card("pmem")["connector"]["signals"],
                              list(net_purposes({"nets": nets})) + ["GND"]*18 + ["VCC"]*2 + ["NC"])
        for pin in ("1", "2", "21", "23", "24", "25"):
            for u in ("U8", "U9"):
                self.assertEqual(card.pin[u][pin], "NC" if pin == "1" else "GND")
        for i in range(16):
            a = card.cycle(loe_n=0, data=1 << i)
            self.assertEqual(a["ir"], 1 << i)
            self.assertEqual(a["word_led"], a["ir"])

    def test_wait_for_idle_after_loss(self):
        from sim.pmem_card import ProgramCard
        card = ProgramCard()
        card.cycle(loe_n=0, pwe_n=1)
        card.cycle(loe_n=0, pwe_n=0, data=99)
        self.assertEqual(card.words[0], 0)
        card.cycle()
        card.cycle(loe_n=0, pwe_n=0, data=99)
        self.assertEqual(card.words[0], 99)

    def test_power_and_stuck_write(self):
        from sim.pmem_card import ProgramCard
        for ok, early, reset, run, phase, loe, pulse in product(range(2), repeat=7):
            card = ProgramCard()
            card.cycle()
            a = card.cycle(0, 0, run, phase, loe, pulse, 0xA55A, ok, early, reset)
            allow = ok and early and reset and not (run or phase or loe or pulse)
            self.assertEqual(a["WE_n"], int(not allow))
            self.assertEqual(card.words[0], 0xA55A if allow else 0)
            self.assertFalse(a["ram_drive"] and a["loader_drive"])
        for key in ("ce2", "power_good", "rst_n"):
            card = ProgramCard()
            card.cycle()
            card.cycle(loe_n=0, pwe_n=0, data=1, **{key: 0})
            card.cycle(loe_n=0, pwe_n=0, data=2)
            self.assertEqual(card.words[0], 0)
            card.cycle(loe_n=1, pwe_n=1, data=3)
            card.cycle(loe_n=0, pwe_n=0, data=4)
            self.assertEqual(card.words[0], 4)
