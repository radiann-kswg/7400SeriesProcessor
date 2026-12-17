"""clk の実配線をエッジごとに評価。VCO と RC は整定後の入力で与える。"""
from scripts.gen_card import check_card, load_card
from .netlist import _m157


class ClockCard:
    def __init__(self):
        components, _, warnings = check_card(load_card("clk"))
        if warnings:
            raise ValueError(warnings)
        self.pins = {}
        for component in components:
            d = component["def"]
            if "part" in d:
                spec = component["spec"]["pins"]
                self.pins[d["part"]] = {spec[k]["name"]: net for k, net in d["pins"].items()}
            elif d["kind"] == "TAP":
                self.taps = {int(component["spec"]["pins"][str(i)]["name"]): d["pins"][str(i)]
                             for i in (1, 3, 5, 7)}
                self.common, = {d["pins"][str(i)] for i in (2, 4, 6, 8)}
        self.q = (0, 0, 0)  # 初期化は reset=1 で行う。分周器の初期値は試験用。
        self.div = [0, 0]
        self.last = {}

    def eval(self, *, step=0, reset=0, run_sw=0, manual=1, osc=0, tap=256):
        """step は STEP_I、reset は RST_I。osc は 1Y の値。切替中の波形は含まない。"""
        n = {"VCC": 1, "GND": 0, "MAN": manual, "STEP_I": step, "RST_I": reset,
             "RUN_SW": run_sw, self.pins["74x124"]["1Y"]: osc}

        def read(ic, pin):
            return n[self.pins["74x" + ic][pin]]

        def put(ic, pin, value):
            net = self.pins["74x" + ic][pin]
            if net != "NC":
                n[net] = value

        def edge(ic, pin, level):
            value = read(ic, pin)
            old = self.last.get((ic, pin))
            self.last[ic, pin] = value
            return value == level and old == 1 - level

        # 393 は負縁。下段の QD を決めてから上段の A を見る。
        for i, g in enumerate("12"):
            fall = edge("393", g + "A", 0)
            self.div[i] = 0 if read("393", g + "CLR") else (self.div[i] + fall) % 16
            for bit, suffix in enumerate("ABCD"):
                put("393", g + "Q" + suffix, self.div[i] >> bit & 1)
        n[self.common] = n[self.taps[tap]]
        for g in "34":
            put("05", g + "Y", 1 - read("05", g + "A"))
        for g in "1234":
            put("132", g + "Y", 1 - (read("132", g + "A") & read("132", g + "B")))

        def settle():
            for g, q in zip("12", self.q[:2]):
                put("74", g + "Q", q)
                put("74", g + "QN", 1 - q)
                put("05", g + "Y", 1 - read("05", g + "A"))
            put("109", "1Q", self.q[2])
            for g in "12":
                select = 2 * read("139", g + "B") + read("139", g + "A")
                for i in range(4):
                    put("139", g + "Y" + str(i), int(read("139", g + "G") or select != i))
            mux = {p: n[v] for p, v in self.pins["74x157"].items() if v in n}
            for pin, val in _m157(mux).items():
                put("157", pin, val)

        settle()
        # 3 個とも同じ縁の直前の D、J、K_n から次の状態を決める。
        updated = []
        for ic, g, old in zip(("74", "74", "109"), "121", self.q):
            rise = edge(ic, g + "CLK", 1)
            if not read(ic, g + "CLR"):
                value = 0
            elif not read(ic, g + "PRE"):
                value = 1
            elif not rise:
                value = old
            elif ic == "74":
                value = read(ic, g + "D")
            else:
                value = read(ic, "1K" if old else "1J")
            updated.append(value)
        self.q = tuple(updated)
        settle()
        return n
