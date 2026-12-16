"""7400sCCP8 の PM-A・PM-M・PM-B とローダの整定後の値（D24・D40、SYSTEM 5.2 節）。"""
from __future__ import annotations

from typing import NamedTuple


class Bus(NamedTuple):
    pa: int
    ir: int | None
    loe_n: int
    pwe_n: int


class ProgramMemory:
    def __init__(self, words: list[int]):
        if len(words) > 256 or any(not 0 <= w <= 0xFFFF for w in words):
            raise ValueError("プログラムは 16 bit × 256 語以内")
        self.words: list[int | None] = [*words] + [None] * (256 - len(words))

    def bus(self, pc: int, la: int, *, run: int, write: int = 0, wi: int = 0, data: int = 0) -> Bus:
        """run は RUNSYNC 後の値。停止中は T0 が前提。WI の有効期間を 1 回の呼び出しで表す。"""
        if not (0 <= pc <= 255 and 0 <= la <= 255 and 0 <= data <= 0xFFFF):
            raise ValueError("番地は 8 bit、書き込み値は 16 bit")
        if any(pin not in (0, 1) for pin in (run, write, wi)):
            raise ValueError("RUN・WRITE・WI は 0/1")
        pa = pc if run else la
        loe_n = 1 - (1 - run) * write
        pwe_n = 1 - (1 - loe_n) * wi
        pd = self.words[pa] if loe_n else data
        if not pwe_n:
            self.words[pa] = data
        return Bus(pa, pd, loe_n, pwe_n)
