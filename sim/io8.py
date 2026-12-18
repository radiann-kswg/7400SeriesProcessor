"""入出力 8 番の仕様モデル。docs/design/IO8.md を参照。遅延は含まない。"""


class Io8:
    def __init__(self) -> None:
        self.q: int | None = None  # 574 は最初の書き込みまで不定
        self._clk = 1

    def eval(self, fn: int, inrd_n: int, ostb_n: int, a: int, switches: int) -> int | None:
        """FN は IR11..8。スイッチは電圧の論理値。戻り値は R の駆動値、None は解放。"""
        # 138 の G1=IR11、G2B_n=L。各 G2A_n に対応するストローブを入れる。
        y0_selected = (fn >> 3) == 1 and (fn & 7) == 0
        clk = ostb_n if y0_selected else 1
        if self._clk == 0 and clk == 1:
            self.q = a
        self._clk = clk
        return switches if y0_selected and not inrd_n else None
