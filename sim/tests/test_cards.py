"""カード定義の配線どおりに組んだモデルを、命令レベルエミュレータ（sim/machine.py）と突き合わせる。"""
import json
import random
import unittest
from pathlib import Path

from scripts.gen_card import check_card, load_card
from sim import isa
from sim.machine import Machine
from sim.netlist import Card
from sim.structural import Structural


def bits(prefix: str, value: int, n: int, start: int = 0) -> dict:
    return {f"{prefix}{start + i}": (value >> i) & 1 for i in range(n)}


def byte(nets, prefix):
    return sum(nets[f"{prefix}{i}"] << i for i in range(8))


def system_signals():
    path = Path(__file__).resolve().parents[2] / "hw/system.json"
    return {n["name"]: n for n in json.loads(path.read_text(encoding="utf-8"))["signals"]}


class TestAlu8Card(unittest.TestCase):
    def test_matches_machine_alu(self):
        card = Card("alu8")
        rnd = random.Random(7400)
        pairs = [(0, 0), (0xFF, 0xFF), (0, 0xFF), (0xFF, 0), (0x0F, 0x01), (0xF0, 0x10), (0x7F, 0x01), (0x80, 0x80)]
        pairs += [(rnd.randrange(256), rnd.randrange(256)) for _ in range(100)]
        for s in range(16):
            for m in (0, 1):
                for cn_n in (0, 1):
                    for a, b in pairs:
                        v = card.eval({**bits("A", a, 8), **bits("B", b, 8), **bits("IR", s, 4, 8),
                                       "M": m, "CN_n": cn_n})
                        f = sum(v[f"F{i}"] << i for i in range(8))
                        want_f, want_c = Machine.alu(a, b, s, m, 1 - cn_n)
                        self.assertEqual((f, v["COUT_n"]), (want_f, 1 - want_c), (a, b, s, m, cn_n))


class TestMulCard(unittest.TestCase):
    def test_matches_machine_multiply(self):
        card = Card("mul")
        for a in range(16):
            for b in range(16):
                v = card.eval({**bits("A", a, 4), **bits("B", b, 4)})
                p = sum(v[f"P{i}"] << i for i in range(8))
                self.assertEqual(p, Machine.multiply(a, b), (a, b))

    def test_open_collector_needs_pullup(self):
        card = Card("mul")
        card.pullups.clear()  # RN1 が無い配線
        with self.assertRaises(ValueError):
            card.eval({**bits("A", 15, 4), **bits("B", 15, 4)})


class TestAccCard(unittest.TestCase):
    @staticmethod
    def read_a(nets):
        return sum(nets[f"A{i}"] << i for i in range(8))

    def test_all_opcodes_against_machine(self):
        # A と RAM[3] を既知にして全 OP・FN を 1 命令ずつ試す。
        for op in range(16):
            for fn in range(16):
                rom = [isa.encode(isa.LOGI, isa.F_B, 0x39), isa.encode(isa.ST, 0, 3),
                       isa.encode(isa.LOGI, isa.F_B, 0xA6), isa.encode(op, fn, 3)]
                ports = list(range(16))
                machine, wiring, card = Machine(rom, ports), Structural(rom, ports), Card("acc")
                for _ in rom:
                    before = machine.a
                    machine.step()
                    wiring.cycle()
                    r = bits("R", wiring.r, 8)
                    t3 = card.eval({**r, "ACK": 1 - wiring.a_ld})
                    if machine.cycles > 1:
                        self.assertEqual(self.read_a(t3), before, (op, fn))
                    t0 = card.eval({**r, "ACK": 1})
                    self.assertEqual(self.read_a(t0), machine.a, (op, fn))

    def test_lamps_follow_a(self):
        data = load_card("acc")
        _, connections, warnings = check_card(data)
        self.assertEqual(warnings, [])
        parts = {c["ref"]: c for c in data["components"]}
        rn = parts["RN1"]
        self.assertEqual((rn["kind"], rn["pins"]["1"]), ("RN", "VCC"))
        # 各陽極の接続先は RN1 の対応素子と LED の 2 端子だけ。VCC 直結や枝の共有を検出する。
        for i in range(8):
            led = parts[f"D{i + 1}"]
            self.assertEqual(led["kind"], "LED")
            anode = led["pins"]["2"]
            self.assertEqual(anode, rn["pins"][str(i + 2)])
            self.assertEqual(len(connections[anode]), 2, anode)
        card = Card("acc")
        for value in range(256):
            card.eval({**bits("R", value, 8), "ACK": 0})
            nets = card.eval({**bits("R", value, 8), "ACK": 1})
            for i in range(8):
                led = parts[f"D{i + 1}"]
                self.assertEqual(nets[led["pins"]["1"]], 1 - ((value >> i) & 1))

    def test_ack_rising_edge_and_hold(self):
        card = Card("acc")

        def sample(ack, r):
            nets = card.eval({**bits("R", r, 8), "ACK": ack})
            return self.read_a(nets)

        # D34。投入時の A は比較せず、最初の ACK↑ で既知の値にする。
        sample(1, 0xFF)
        sample(0, 0x55)
        self.assertEqual(sample(1, 0xA5), 0xA5)
        prior = 0xA5
        for value in range(256):
            self.assertEqual(sample(1, value), prior)
            self.assertEqual(sample(0, value), prior)
            self.assertEqual(sample(0, value ^ 255), prior)
            self.assertEqual(sample(1, value), value)
            prior = value


class TestRamCard(unittest.TestCase):
    """RAM は記憶を持つので、書き込み（WR_n = L）と読み出し（WR_n = H）を 1 回ずつの評価として順に与える。"""

    @staticmethod
    def cycle(card, addr: int, wr_n: int, a: int) -> dict:
        return card.eval({**bits("IR", addr, 4), **bits("A", a, 8), "WR_n": wr_n})

    def test_matches_machine_ram(self):
        card, m = Card("ram"), Machine([])
        rnd = random.Random(7489)
        ops = [(addr, v) for v in (0x00, 0xFF, 0x55, 0xAA) for addr in range(16)]   # 全番地・全ビットの 0 と 1
        ops += [(rnd.randrange(16), rnd.randrange(256)) for _ in range(500)]
        written = set()
        for addr, v in ops:
            self.cycle(card, addr, 0, v)
            m.ram_write(addr, v)
            written.add(addr)
            r = rnd.choice(sorted(written))   # 書いた番地以外も読む（電源投入直後の内容は不定なので、書いた番地だけ）。A は何でもよい
            do = self.cycle(card, r, 1, rnd.randrange(256))
            self.assertEqual(sum(do[f"DO{i}"] << i for i in range(8)), m.ram_read(r), (addr, v, r))

    def test_released_outputs_need_pullup(self):
        card = Card("ram")
        card.pullups.clear()  # RN1 が無い配線。書き込み中は 7489 の出力が一部オフ、74LS189A の出力が Hi-Z になる
        with self.assertRaises(ValueError):
            self.cycle(card, 0, 0, 0x00)


if __name__ == "__main__":
    unittest.main()
