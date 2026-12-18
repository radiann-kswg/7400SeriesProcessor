"""CTRL の配線をゲートごとに評価する。伝搬遅延と LED の電流は扱わない。"""
from graphlib import TopologicalSorter

from scripts.gen_card import check_card, load_card


def _mux(a, b, c, g, *data):
    return 0 if g else data[a + 2 * b + 4 * c]


def _gates(part):
    """ピン名による (出力, 入力, 論理)。None は出力の解放。"""
    if part == "74x154":
        for i in range(16):
            yield (f"Y{i}", ("A", "B", "C", "D", "G1", "G2"),
                   lambda a, b, c, d, g1, g2, k=i: int(g1 or g2 or a + 2 * b + 4 * c + 8 * d != k))
    elif part == "74x151":
        pins = ("A", "B", "C", "G", *(f"D{i}" for i in range(8)))
        yield "Y", pins, _mux
        yield "W", pins, lambda *x: 1 - _mux(*x)
    elif part == "74x241":
        for i in range(1, 5):
            yield f"1Y{i}", ("1OE", f"1A{i}"), lambda oe, a: None if oe else a
            yield f"2Y{i}", ("2OE", f"2A{i}"), lambda oe, a: a if oe else None
    else:
        groups, pins, op = {
            "74x00": ("1234", "AB", lambda a, b: 1 - (a & b)),
            "74x05": ("123456", "A", lambda a: 0 if a else None),
            "74x11": ("123", "ABC", lambda a, b, c: a & b & c),
            "74x30": (("",), "ABCDEFGH", lambda *x: int(not all(x))),
            "74x32": ("1234", "AB", lambda a, b: a | b),
        }[part]
        for group in groups:
            yield group + "Y", tuple(group + p for p in pins), op


class CtrlCard:
    def __init__(self):
        components, _, warnings = check_card(load_card("ctrl"))
        if warnings:
            raise ValueError(warnings)
        self.bias = {"VCC": 1, "GND": 0}
        self.ffs = []
        gates = {}
        for component in components:
            d = component["def"]
            if "kind" in d:
                if d["kind"] in ("R", "RN"):
                    common = d["pins"]["1"]
                    for num, net in d["pins"].items():
                        if num == "1" or net == "NC":
                            continue
                        if net in ("VCC", "GND"):
                            self.bias[common] = self.bias[net]
                        elif common in ("VCC", "GND"):
                            self.bias[net] = self.bias[common]
                continue
            spec = component["spec"]["pins"]
            pins = {spec[num]["name"]: net for num, net in d["pins"].items()}
            if d["part"] == "74x74":
                for g in "12":
                    self.ffs.append(tuple(pins[g + p] for p in ("D", "CLK", "CLR", "PRE", "Q", "QN")))
            else:
                for out, args, op in _gates(d["part"]):
                    if pins[out] != "NC":
                        gates[pins[out]] = (tuple(pins[p] for p in args), op)
        # U7 と U12 では同じパッケージ内の出力を入力に使う。
        order = TopologicalSorter({out: args for out, (args, _) in gates.items()}).static_order()
        self.gates = [(out, *gates[out]) for out in order if out in gates]
        self.q = [0] * len(self.ffs)  # 使用前に RST_n = 0 を与える
        self.clocks = [None] * len(self.ffs)

    def eval(self, inputs: dict[str, int]) -> dict[str, int | None]:
        """J1 の入力を与え、整定後のネットを返す。EXTC 未接続時は配線上の抵抗で決まる。"""
        n = self.bias | inputs

        def settle():
            for (*_, q, qn), value in zip(self.ffs, self.q):
                if q != "NC":
                    n[q] = value
                if qn != "NC":
                    n[qn] = 1 - value
            for out, args, op in self.gates:
                values = [n[net] for net in args]
                if None in values:
                    raise ValueError(f"{out} の入力が浮いている: {args}")
                v = op(*values)
                n[out] = self.bias.get(out) if v is None else v

        settle()
        # 全 FF が更新直前の入力を取り込み、その後に CSEL と COND を再評価する。
        updated = self.q.copy()
        for i, (d, clk, clr, pre, _, _) in enumerate(self.ffs):
            if not n[clr] and not n[pre]:
                raise ValueError("74x74 の CLR と PRE が同時に L")
            if not n[clr]:
                updated[i] = 0
            elif not n[pre]:
                updated[i] = 1
            elif self.clocks[i] == 0 and n[clk]:
                updated[i] = n[d]
            self.clocks[i] = n[clk]
        if updated != self.q:
            self.q = updated
            settle()
        return n
