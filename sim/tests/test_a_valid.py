"""A VALID（A レジスタが書き込み済みかを示す LED）の案の確認（Issue #6。採用前の試作案）。

案: エッジトリガの FF 1 個（74x74 の片側を想定）。CLR_n = RST_n、D = H、CK = ACK。Q を A VALID として LED に出す。
A の値は A レジスタ（74x374）が保持して A バスへ出し続けるので、別の保持ラッチは置かない。
このテストは、位相ごとの ACK = NAND(T3, A_LD) を sim.structural の A_LD から作り、FF をその波形で動かす。
"""
import unittest

from sim import isa
from sim.structural import Structural

A_WRITERS = set(range(0x0, 0x8)) | {isa.MULI, isa.MULM, isa.IN}   # docs/design/SYSTEM.md 4 章の「A 更新」に ○ のある OP


class AValid:
    """エッジトリガ FF（非同期クリアつき）。クリアはクロックより優先する。"""

    def __init__(self) -> None:
        self.q = 0          # 電源投入時はリセットで L にする
        self._ck = 1

    def eval(self, rst_n: int, ack: int) -> int:
        if rst_n == 0:
            self.q = 0
        elif ack and not self._ck:          # ACK の立ち上がり（T3 → T0）
            self.q = 1
        self._ck = ack
        return self.q


def run_instruction(s: Structural, ff: AValid) -> list[tuple[str, int, int]]:
    """1 命令を位相ごとに進め、(位相, A の LED の値, A VALID) を返す。最後の要素は次の命令の T0。"""
    a_before = s.a
    s.cycle()
    trace = []
    for phase in ("T0", "T1", "T2", "T3"):
        ack = 0 if (phase == "T3" and s.a_ld) else 1     # ACK = NAND(T3, A_LD)
        trace.append((phase, a_before, ff.eval(1, ack)))  # A は T3 の終わりまで変わらない
    trace.append(("T0", s.a, ff.eval(1, 1)))              # T3 → T0: ACK が H に戻る
    return trace


class TestAValid(unittest.TestCase):
    def test_issue_sequence(self):
        """消灯 → 3C を書くと点灯 → A に書かない命令で保持 → 00 を書いても点灯のまま。"""
        rom = [
            isa.encode(isa.ST, 0, 0),                       # A に書かない
            isa.encode(isa.LOGI, isa.F_B, 0x3C),            # LD 3C
            isa.encode(isa.OUT, 0, 0),                      # A に書かない
            isa.encode(isa.TSTI, isa.F_A_MINUS_B, 0x3C),    # CMP（A は不変）
            isa.encode(isa.JP, isa.COND_ALWAYS, 5),         # A に書かない
            isa.encode(isa.LOGI, isa.F_ZERO, 0),            # CLR（A <- 00）
        ]
        s, ff = Structural(rom), AValid()
        self.assertEqual(ff.eval(0, 1), 0, "リセット中は消灯")
        self.assertEqual(ff.eval(1, 1), 0, "リセット解除だけでは点かない")

        t = run_instruction(s, ff)                          # ST
        self.assertEqual([v for _, _, v in t], [0] * 5)

        t = run_instruction(s, ff)                          # LD 3C
        self.assertEqual([v for _, _, v in t], [0, 0, 0, 0, 1], "点くのは T3 の終わり")
        self.assertEqual(t[-1][1], 0x3C)

        for name in ("OUT", "CMP", "JMP"):
            t = run_instruction(s, ff)
            self.assertEqual([(a, v) for _, a, v in t], [(0x3C, 1)] * 5, name)

        t = run_instruction(s, ff)                          # CLR
        self.assertEqual(t[-1][1:], (0x00, 1), "有効な 00 は点灯のまま")

        self.assertEqual(ff.eval(0, 1), 0, "リセットで消灯")
        self.assertEqual(s.a, 0x00, "A はリセットで変わらない（D34）")

    def test_sets_only_on_a_writing_ops(self):
        for op in range(16):
            s, ff = Structural([isa.encode(op, 0, 0)]), AValid()
            ff.eval(0, 1)
            ff.eval(1, 1)
            valid = run_instruction(s, ff)[-1][2]
            self.assertEqual(valid, int(op in A_WRITERS), f"OP {op:X}")

    def test_reset_overrides_clock(self):
        """A に書く命令の T3（ACK = L）でリセットすると位相が T0 に戻り ACK が立ち上がるが、クリアが優先する。"""
        ff = AValid()
        ff.eval(1, 0)
        self.assertEqual(ff.eval(0, 1), 0)
        self.assertEqual(ff.eval(1, 1), 0)

    def test_stop_keeps_state(self):
        """停止中は位相が T0 に留まり ACK は H のまま（5.2 節）。ローダの操作は ACK に関わらない。"""
        for q in (0, 1):
            ff = AValid()
            ff.q = q
            for _ in range(8):
                self.assertEqual(ff.eval(1, 1), q)


if __name__ == "__main__":
    unittest.main()
