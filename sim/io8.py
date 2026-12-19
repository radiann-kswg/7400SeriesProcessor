"""io と reg8_574 の配線モデル。整定後のみ。遅延・接点バウンスを含まない。"""

from scripts.gen_card import load_card


class Io8:
    def __init__(self) -> None:
        board, latch = load_card("io"), load_card("reg8_574")
        self.pin = {c["ref"]: c["pins"] for c in board["components"]}
        connectors = {j["ref"]: j["signals"] for j in board["extra_connectors"]}
        socket = dict(zip(latch["connector"]["signals"], connectors["J3"], strict=True))
        self.reg = {p: socket[s] for p, s in latch["components"][0]["pins"].items()}
        self.probes = connectors["J4"][::2]
        self.q: int | None = None  # 574 は最初の書き込みまで不定
        self.output: int | None = None  # J4、SW9 は初期開放
        self._clk = 1

    def eval(self, fn: int, inrd_n: int, ostb_n: int, a: int, switches: int,
             *, enable: bool = False) -> int | None:
        """FN は IR11..8。スイッチは電圧の論理値。戻り値は R の駆動値、None は解放。"""
        n = dict(VCC=1, GND=0, INRD_n=inrd_n, OSTB_n=ostb_n)
        n.update({f"IR{i+8}": fn >> i & 1 for i in range(4)})
        n.update({f"A{i}": a >> i & 1 for i in range(8)})
        for ref in ("RN1", "R9"):
            resistor = self.pin[ref]
            for p in range(2, len(resistor)+1):
                n[resistor[str(p)]] = n[resistor["1"]]
        for i in range(9):
            closed = enable if i == 8 else not (switches >> i & 1)
            if closed:
                sw = self.pin[f"SW{i+1}"]
                n[sw["1"]] = n[sw["2"]]

        # 両 138 の Y0。番号比較の期待値は試験側で独立に求める。
        for ref in ("U1", "U2"):
            decoder = self.pin[ref]
            n[decoder["15"]] = int(not n[decoder["6"]] or
                                   any(n[decoder[p]] for p in ("1", "2", "3", "4", "5")))
        clk = n[self.reg["11"]]
        if self._clk == 0 and clk == 1:
            self.q = sum(n[self.reg[str(i+2)]] << i for i in range(8))
        self._clk = clk
        self.output = None
        if self.q is not None and not n[self.reg["1"]]:
            for i in range(8):
                n[self.reg[str(19-i)]] = self.q >> i & 1
            self.output = sum(n[s] << i for i, s in enumerate(self.probes))

        buf = self.pin["U3"]
        if n[buf["1"]] != n[buf["19"]]:
            raise ValueError("244 の片側だけが有効")
        if n[buf["1"]]:
            return None
        for p in (2, 4, 6, 8, 11, 13, 15, 17):
            n[buf[str(20-p)]] = n[buf[str(p)]]
        return sum(n[f"R{i}"] << i for i in range(8))
