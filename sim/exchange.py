"""換装時に比較する機能モデル。8 の命令実装・比較機 v0.1 は変更しない。"""
from .machine import Machine


def compare8(x: int, y: int) -> int:
    """下位から小、等、大。8 bit の減算と借りなしの桁上げを使う。"""
    carry, diff = divmod(x + (y ^ 255) + 1, 256)
    return (1 - carry) | ((diff == 0) << 1) | ((carry and diff != 0) << 2)


def shift16(value: int, c: int, right: bool) -> tuple[int, int]:
    """二つのバイト間は同じ更新前の端ビットを渡す。"""
    hi, lo = divmod(value, 256)
    if right:
        return ((hi >> 1 | c << 7) << 8) | (lo >> 1 | (hi & 1) << 7), lo & 1
    return (((hi << 1 | lo >> 7) & 255) << 8) | ((lo << 1 | c) & 255), hi >> 7


def mul16(x: int, y: int, scratch: Machine) -> int:
    """16 語の専用作業領域を全て使用。比較試験では 8 の IC モデルを再利用する。"""
    for i in range(4):
        for j in range(4):
            part = scratch.multiply(x >> (4*i) & 15, y >> (4*j) & 15)
            scratch.ram_write(4*i + j, part)
    result = 0
    for addr in range(16):
        i, j = divmod(addr, 4)
        result += scratch.ram_read(addr) << (4*(i + j))
    return result
