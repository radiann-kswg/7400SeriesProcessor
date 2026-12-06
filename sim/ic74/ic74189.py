"""74LS189A: 64bit RAM（16 語 × 4bit、反転出力・3 ステート）の動作モデル。"""
from __future__ import annotations

from .ic7489 import Ic7489

VERIFIED = True  # 照合済み（2026-12-04）: 機能表（D2417 5-19 頁）


class Ic74189(Ic7489):
    """記憶の動作は 74x89 と同じ（S が ME、R/W が WE に当たる。どちらも L アクティブ）。

    出力は 3 ステート。読み出し（S = L、R/W = H）のときだけ記憶内容の反転を出し、
    書き込み中と非選択のときは Hi-Z（None を返す）。
    """

    def eval(self, addr: int, d: int, me: int, we: int) -> int | None:
        q = super().eval(addr, d, me, we)
        return q if (me == 0 and we == 1) else None
