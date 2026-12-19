"""CTRL の J1、制御信号と表示を命令仕様・既存モデルと照合する。"""
import json
from itertools import product
import unittest

from scripts.gen_card import ROOT, load_card, net_purposes
from sim import isa
from sim.clock import ClockCard
from sim.ctrl import CtrlCard
from sim.machine import Machine
from sim.netlist import Card
from sim.structural import Structural
from sim.tests.test_cards import bits, byte


def drive(card, op, phase, *, fn=0, cout_n=1, zero_n=1, run=1, rst_n=1, ext=None):
    return card.eval({**bits("IR", op, 4, 12), **bits("IR", fn, 4, 8),
                      **{f"T{i}_n": int(i != phase) for i in (0, 2, 3)},
                      "COUT_n": cout_n, "ZERO_n": zero_n, "RUN": run, "RST_n": rst_n,
                      **(bits("EXTC", ext, 3, 5) if ext is not None else {})})


def prepare_flags(card, c, z):
    # リセット後の比較命令で任意の C、Z を作る。A への書き込みはまだない。
    drive(card, isa.TSTI, 0, run=0, rst_n=0)
    for phase in (3, 0):
        drive(card, isa.TSTI, phase, cout_n=1 - c, zero_n=1 - z)


class TestCtrl(unittest.TestCase):
    def test_csel_current_margin(self):
        # 台帳の実型番ごとの試験点。表示側 W は別出力。
        ctrl, alu = load_card("ctrl"), load_card("alu8")
        self.assertEqual(ctrl["connector"]["signals"][26], "CN_n")
        self.assertEqual(alu["connector"]["signals"][27], "CN_n")
        ends = [(board["card"], c["ref"], pin) for board in (ctrl, alu)
                for c in board["components"] for pin, net in c["pins"].items() if net == "CN_n"]
        self.assertCountEqual(ends, [("ctrl", "U2", "5"), ("alu8", "U1", "7"), ("alu8", "U3", "13")])
        devices = {c["ref"]: c["device"] for c in alu["components"] if "device" in c}
        low, high = 0, 0
        for ref, name in (("U1", "SN74S181"), ("U3", "SN74S182")):
            self.assertTrue(devices[ref].startswith(name))
            spec = json.loads((ROOT / f"hw/elec/{name}.json").read_text(encoding="utf-8"))
            load = next(g for g in spec["inputs"] if "Cn" in g["pins"])
            low -= load["IIL_mA"]
            high += load["IIH_uA"]
        driver = next(c for c in ctrl["components"] if c["ref"] == "U2")
        self.assertEqual(driver["pins"]["6"], "CN_POS")
        part = driver["device"].removesuffix("N")
        out = json.loads((ROOT / f"hw/elec/{part}.json").read_text(encoding="utf-8"))["output"]
        self.assertAlmostEqual(out["IOL_mA"] - low, 8)
        self.assertAlmostEqual(-out["IOH_mA"] - high / 1000, 0.7)

    def test_control_drive_and_reset_budget(self):
        chips = {c["ref"]: c for c in load_card("ctrl")["components"] if "device" in c}
        self.assertEqual(chips["U13"]["device"], "SN74ALS74AN")
        for ref, signal, milliamps in (("U2", "CN_n", 12), ("U5", "M", 4.2)):
            chip = chips[ref]
            self.assertIn(signal, chip["pins"].values())
            spec = json.loads((ROOT / "hw/elec" / (chip["device"][:-1] + ".json")).read_text(encoding="utf-8"))
            self.assertGreater(spec["output"]["IOL_mA"], milliamps)
        # clk と PC-B の既知負荷に FLAGS と A VALID の非同期入力を加える。
        low = 2.601
        for ref in ("U4", "U13"):
            chip = chips[ref]
            spec = json.loads((ROOT / "hw/elec" / (chip["device"][:-1] + ".json")).read_text(encoding="utf-8"))
            pins = json.loads((ROOT / "hw/pinspec/74x74.json").read_text(encoding="utf-8"))["pins"]
            for pin, net in chip["pins"].items():
                if net == "RST_n":
                    low -= next(g["IIL_mA"] for g in spec["inputs"] if pins[pin]["name"] in g["pins"])
        self.assertAlmostEqual(low, 3.801)
        self.assertLess(low, 4)

    def test_ctrl_devices_and_roles(self):
        card = load_card("ctrl")
        system = json.loads((ROOT / "hw/system.json").read_text(encoding="utf-8"))
        build = json.loads((ROOT / "hw/builds/default.json").read_text(encoding="utf-8"))
        roles = json.loads((ROOT / "hw/slots.json").read_text(encoding="utf-8"))
        slots = {s["id"]: s for s in roles["slots"]}
        assigned = {a["slot"]: a for a in build["assignments"] if a["card"] == "ctrl"}
        self.assertCountEqual(card["roles"], assigned.keys())
        devices = []
        for block in system["blocks"]:
            if block.get("card") != "ctrl":
                continue
            if block.get("kind") == "led_driver":
                devices.append((block["part"], block["device"]))
                continue
            role = block["slot"]
            parts = assigned[role]["parts"]
            names = assigned[role]["device"].split(" / ")
            self.assertEqual(len(parts), len(names))
            self.assertEqual(len(parts), block["count"])
            self.assertEqual(len(parts), slots[role]["count"])
            self.assertEqual(set(parts), set(block.get("parts", [block["part"]])))
            self.assertTrue(set(parts) <= set(slots[role]["candidates"]))
            devices.extend(zip(parts, names))
        self.assertCountEqual(devices, [(u["part"], u["device"]) for u in card["components"] if "part" in u])

    def test_connector(self):
        system = json.loads((ROOT / "hw/system.json").read_text(encoding="utf-8"))
        inside = {b["id"] for b in system["blocks"] if b.get("card") == "ctrl"}
        inputs, outputs = {}, {}
        for signal in system["signals"]:
            if signal["scope"] == "カード内":
                continue
            source = set(signal["from"])
            target = {t if isinstance(t, str) else t["block"] for t in signal["to"]}
            if source & inside:
                outputs[signal["name"]] = target - inside
            if target & inside and source - inside:
                inputs[signal["name"]] = source
        self.assertEqual(inputs, {"IR8..11": {"PMB"}, "IR12..15": {"PMB"}, "COUT_n": {"ALU"},
                                  "ZERO_n": {"ZDET"}, "T0_n / T2_n / T3_n": {"PHDEC"},
                                  "RUN": {"RUNSYNC"}, "RST_n": {"DEB"}, "EXTC5..7": {"EXTC"}})
        self.assertEqual(outputs, {"M": {"ALU"}, "CN_n": {"ALU", "CLA"}, "SEL_MUL": {"RSEL"},
                                   "IN": {"RSEL"}, "INRD_n": {"PSEL"}, "WR_n": {"RAM"},
                                   "OSTB_n": {"PSEL"}, "ACK": {"ACC"}, "PCK": {"PCBUF"},
                                   "PC_EN": {"PCBUF"}, "PC_LD_n": {"PCBUF"}})
        names = {pin: "" for name in inputs | outputs for pin in name.split(" / ")}
        self.assertCountEqual(load_card("ctrl")["connector"]["signals"],
                              list(net_purposes({"nets": names})) + ["GND"] * 9 + ["VCC"] * 2)
        signals = {s["name"]: s for s in system["signals"]}
        self.assertIn("LEDFLG", signals["RUN"]["to"])
        for name in ("RST_n", "ACK"):
            self.assertIn("AVALID", signals[name]["to"])
        self.assertEqual((signals["A_VALID"]["from"], signals["A_VALID"]["to"]), (["AVALID"], ["LEDFLG"]))
        self.assertIn({"block": "COND", "label": "IR8..10"}, signals["IR8..11"]["to"])
        self.assertIn({"block": "GLUE", "label": "IR11"}, signals["IR8..11"]["to"])

    def test_flags_and_a_valid_edges(self):
        card = CtrlCard()

        def check(op, phase, expected, **pins):
            n = drive(card, op, phase, **pins)
            self.assertEqual((n["C"], n["Z"], n["A_VALID"]), expected, (op, phase, pins))

        check(isa.ST, 0, (0, 0, 0), rst_n=0, run=0)
        check(isa.LOGI, 0, (0, 0, 0), run=0)
        # CMP のフラグ更新では A VALID は消灯。D は CLK↑ でのみ取り込む。
        check(isa.TSTI, 3, (0, 0, 0), zero_n=0)
        check(isa.TSTI, 3, (0, 0, 0))
        check(isa.TSTI, 0, (1, 0, 0), cout_n=0)
        check(isa.TSTI, 0, (1, 0, 0), zero_n=0)
        # LD 00 は Z と A VALID をセットし、C は保持する。
        check(isa.LOGI, 3, (1, 0, 0), fn=isa.F_B, zero_n=0)
        check(isa.LOGI, 0, (1, 1, 1), fn=isa.F_B, zero_n=0)
        for op in range(16):
            check(op, 0, (1, 1, 1), run=0)
        check(isa.ARNI, 3, (1, 1, 1))
        check(isa.ARNI, 0, (0, 0, 0), cout_n=0, zero_n=0, rst_n=0, run=0)
        check(isa.ARNI, 0, (0, 0, 0), cout_n=0, zero_n=0)

    def test_control_matrix(self):
        """8,192 条件。次の T0 は IR を固定し、フラグ更新後の再デコードまで見る。"""
        card = CtrlCard()
        for op, fn, c, z, ext in product(range(16), range(16), range(2), range(2), range(8)):
            prepare_flags(card, c, z)
            mul = op in (isa.MULI, isa.MULM)
            a_ld = op <= isa.ARCM or mul or op == isa.IN
            c_ld = isa.ARNI <= op <= isa.TSTM
            z_ld = a_ld or op in (isa.TSTI, isa.TSTM)
            halt = op == isa.JP and bool(fn & isa.HALT_BIT)
            # EXTC は拡張試験用の外部入力。D32 の未接続時は 5〜7 で分岐しない。
            condition = {0: 1, 1: z, 2: 1 - z, 3: c, 4: 1 - c, 5: ext & 1, 6: ext & 2, 7: ext & 4}
            jump = op == isa.JP and bool(condition.get(fn))
            for i, phase in enumerate((0, 1, 2, 3, 0)):
                # D は保持値の逆にして、更新漏れと不要な書き込みを両方検出する。
                n = drive(card, op, phase, fn=fn, cout_n=c, zero_n=z, ext=ext)
                cf, zf = c ^ (i == 4 and c_ld), z ^ (i == 4 and z_ld)
                carry = op in (isa.ARPI, isa.ARPM, isa.TSTI, isa.TSTM) or (op in (isa.ARCI, isa.ARCM) and cf)
                expected = {
                    **{f"Y{k}_n": k != op for k in range(16)},
                    "M": op in (isa.LOGI, isa.LOGM), "CN_n": not carry, "CN_POS": carry,
                    "SEL_MUL": mul, "IN": op == isa.IN, "INRD_n": op != isa.IN or phase == 0,
                    "WR_n": op != isa.ST or phase != 2, "OSTB_n": op != isa.OUT or phase != 2,
                    "A_LD": a_ld, "C_LD": c_ld, "Z_LD": z_ld,
                    "A_LD_n": not a_ld, "C_LD_n": not c_ld, "Z_LD_n": not z_ld,
                    "ACK": phase != 3 or not a_ld, "CCK": phase != 3 or not c_ld,
                    "ZCK": phase != 3 or not z_ld, "PCK": phase != 3,
                    "G_n": op != isa.JP or halt, "IR11_n": fn < 8,
                    "PC_EN": not halt, "PC_LD_n": not jump, "HLT": halt,
                    "C": cf, "Z": zf, "C_n": 1 - cf, "Z_n": 1 - zf, "A_VALID": i == 4 and a_ld,
                }
                self.assertEqual({k: n[k] for k in expected}, expected, (op, fn, c, z, ext, i))

    def test_card_against_machine(self):
        """EXTC 未接続。T2 と T3 終端を分け、更新前のバスを ACK↑ と ZCK↑ まで保つ。"""
        ctrl = CtrlCard()
        ram, bsel, alu, mul, rsel, acc, pc = map(Card, ("ram", "bsel", "alu8", "mul", "rsel", "acc", "pc"))
        a, operand, data = 0xA6, 0x35, 0x5A
        addr, ports = operand & 15, list(range(16))
        for op, fn, c, z in product(range(16), range(16), range(2), range(2)):
            case = (op, fn, c, z)
            word = isa.encode(op, fn, operand)
            m, s = Machine([word], ports), Structural([word], ports)
            m.a = s.a = a
            m.c, m.z = c, z
            s.cq, s.zq = 1 - c, 1 - z
            m.ram_write(addr, data)
            s.ram_lo.eval(addr, data & 15, me=0, we=0)
            s.ram_hi.eval(addr, data >> 4, me=0, we=0)
            m.step()
            s.cycle()

            prepare_flags(ctrl, c, z)
            for ack in (0, 1):
                acc.eval(dict(bits("R", a, 8), ACK=ack))
            pc.eval(dict(bits("IR", operand, 8), RST_n=0, PCK=1, PC_EN=0, PC_LD_n=1))
            ram.eval({**bits("IR", addr, 4), **bits("A", data, 8), "WR_n": 0})
            ram_pins = {**bits("IR", addr, 4), **bits("A", a, 8)}
            out = [0] * 16
            for phase in (0, 1, 2):
                n = drive(ctrl, op, phase, fn=fn)
                do = ram.eval(dict(ram_pins, WR_n=n["WR_n"]))
                if not n["OSTB_n"]:
                    out[fn] = a
            # ST では DO の変化中も BSEL が即値を選ぶ。
            b = byte(bsel.eval({**bits("IR", word, 8), **bits("DO", byte(do, "DO"), 8),
                                "IR12": op & 1}), "B")
            f = alu.eval({**bits("A", a, 8), **bits("B", b, 8), **bits("IR", fn, 4, 8),
                          "M": n["M"], "CN_n": n["CN_n"]})
            p = mul.eval({**bits("A", a, 4), **bits("B", b, 4)})
            ext = {} if n["INRD_n"] else bits("R", ports[fn], 8)
            bus = rsel.eval({**bits("F", byte(f, "F"), 8), **bits("P", byte(p, "P"), 8), **ext,
                             "SEL_MUL": n["SEL_MUL"], "IN": n["IN"]})
            self.assertEqual(byte(bus, "R"), s.r, case)
            for phase in (3, 0):
                n = drive(ctrl, op, phase, fn=fn, cout_n=f["COUT_n"], zero_n=bus["ZERO_n"])
                count = pc.eval(dict(bits("IR", operand, 8), RST_n=1, PCK=n["PCK"],
                                     PC_EN=n["PC_EN"], PC_LD_n=n["PC_LD_n"]))
                reg = acc.eval(dict(bits("R", byte(bus, "R"), 8), ACK=n["ACK"]))
                state = (byte(count, "PC"), byte(reg, "A"), n["C"], n["Z"])
                self.assertEqual(state, (0, a, c, z) if phase else (m.pc, m.a, m.c, m.z), case)
                self.assertEqual((n["PC_EN"], n["PC_LD_n"], n["A_LD"]), (s.pc_en, s.pc_ld_n, s.a_ld), case)
                self.assertEqual(n["A_VALID"], int(phase == 0 and s.a_ld), case)
            stored = byte(ram.eval(dict(ram_pins, WR_n=n["WR_n"])), "DO")
            self.assertEqual((stored, out), (m.ram_read(addr), m.out), case)

    def test_lamps_and_stop(self):
        ctrl, clk = CtrlCard(), ClockCard()
        leds = {part["ref"]: part["pins"] for part in load_card("ctrl")["components"]
                if part.get("kind") == "LED"}
        self.assertEqual(len(leds), 13)

        def sample(op, clocks):
            pins = {k: clocks[k] for k in ("T0_n", "T2_n", "T3_n", "RUN", "RST_n")}
            n = ctrl.eval({**pins, **bits("IR", op, 4, 12), **bits("IR", 15, 4, 8),
                           "COUT_n": 0, "ZERO_n": 1})
            red = [n[k] for k in ("M", "CN_POS", "SEL_MUL", "IN", "WR_n", "A_LD", "C_LD", "Z_LD")]
            green = [n[k] for k in ("C", "Z", "RUN", "A_VALID")] + [1 - n["PC_EN"]]
            for i, on in enumerate(red + green, 1):
                led = leds[f"D{i}"]
                # 1 は陰極。赤はバッファの H、緑は OC の吸込みで点灯。緑の解放時は RN3 で H。
                expected = (0, on) if i <= 8 else (1 - on, 1)
                self.assertEqual((n[led["1"]], n[led["2"]]), expected, (op, i))
            return n

        for op in range(16):
            sample(op, clk.eval(reset=1))
            prepare_flags(ctrl, op & 1, (op >> 1) & 1)
            sample(op, clk.eval(step=1, run_sw=1))
            for _ in range(4):
                sample(op, clk.eval(step=0))
                stopped = sample(op, clk.eval(step=1))
            # STOP で T0 を保持。ローダが IR を変えても更新しない。
            self.assertEqual(stopped["RUN"], 0)
            for new_op in (isa.ARNI, isa.ST, isa.OUT, isa.IN, isa.JP):
                clk.eval(step=0)
                n = sample(new_op, clk.eval(step=1))
                self.assertEqual([n[k] for k in ("WR_n", "OSTB_n", "INRD_n", "ACK", "PCK", "CCK", "ZCK")],
                                 [1] * 7)
                for key in ("C", "Z", "A_VALID"):
                    self.assertEqual(n[key], stopped[key])
            clk.eval(step=0, run_sw=1)
            resumed = sample(op, clk.eval(step=1, run_sw=1))
            self.assertEqual((resumed["RUN"], resumed["T0_n"]), (1, 0))
            for key in ("C", "Z", "A_VALID"):
                self.assertEqual(resumed[key], stopped[key])
