"""D88。長い手前の案内が 1 本だけ効く場合を D88_front で再検査する。"""
from itertools import combinations, product
from math import cos, hypot, radians, sin, sqrt
from pathlib import Path
import runpy
import sys

import pcbnew


def diagonal(parts, board, xy):
    """H1・H2・G・F がすべて板の外に逃げる反例。左板の全 24 本を見る。"""
    def origin(k):
        return xy(board.FindFootprintByReference(f"J{k}").FindPadByNumber("1").GetPosition())

    angle = radians(32)
    rot = complex(cos(angle), sin(angle))
    src = parts["mul"]
    lo, hi = src["corner1"], src["corner2"]
    start = origin(1) + parts["alu8"]["J1.2"] - rot * src["J1.23"]
    gaps = []
    for k, name in enumerate(("alu8", "mul", "ram", "acc", "bsel", "rsel"), 1):
        data = parts[name]
        mid = (sum(i.startswith("J1.") for i in data) // 2 - 1) * 1.27
        g = complex(mid, -9.27 - 1.5 * (k - 1))
        for post in (data["H1"], data["H2"], g, complex(mid, 6.5)):
            p = (origin(k) + post - start) / rot
            gaps.append(hypot(max((lo-p).real, (p-hi).real, 0), max((lo-p).imag, (p-hi).imag, 0)))
    print("mul J1.23 -> alu8 J1.2", start, sorted(gaps)[:2])
    assert len(gaps) == 24 and min(gaps) > 1.5


def one(card, slot, same, play=0.35, touch=0.45):
    """手前 1 本が H1〜H4 のどれかに入り、相方が外に逃げる条件。"""
    lo, hi = card["corner1"], card["corner2"]
    for a, u in product(("H1", "H2", "H3", "H4"), ("H1", "H2")):
        x, m = card[a], slot[u]
        baseline = slot["H2" if u == "H1" else "H1"] - m
        for i, p in card.items():
            if not i.startswith("J1."):
                continue
            for j, q in slot.items():
                if not j.startswith("J1.") or (same and i == j):
                    continue
                r, s = abs(p-x), abs(q-m)
                if abs(r-s) > play + touch + 1e-6:
                    continue
                rot = (q-m) / (p-x) * r/s
                center = x + baseline / rot
                # 半径差を除いた角度の弦長を相方の移動量に換算
                chord = sqrt(max(0, (play+touch)**2 - (r-s)**2)/(r*s))
                inner = min((center-lo).real, (center-lo).imag, (hi-center).real, (hi-center).imag)
                if inner <= play + abs(baseline)*chord + 1e-6:
                    yield a, u, i, j, rot, center, abs(r-s), inner


def check_positions(parts, board, xy):
    for k, card in enumerate(("alu8", "mul", "ram", "acc", "bsel", "rsel"), 1):
        ref = f"J{k}"
        fp = board.FindFootprintByReference(ref)
        origin = xy(fp.FindPadByNumber("1").GetPosition())
        actual = {"J1." + pad.GetNumber(): xy(pad.GetPosition()) - origin for pad in fp.Pads()}
        for h in ("H1", "H2", "H3", "H4"):
            actual[h] = xy(board.FindFootprintByReference(ref+h).GetPosition()) - origin
        data = parts[card]
        assert actual.keys() == data.keys() - {"corner1", "corner2"}
        # KiCad の内部単位 (nm) に戻す。生成時の丸め差は 1 単位まで記録する。
        delta = {name: round(abs(pos - data[name]) * 1e6) for name, pos in actual.items()}
        print(card, "nm", {name: v for name, v in delta.items() if v})
        assert max(delta.values()) <= 1, card


def keyed():
    # 電気端子と別の外枠。入口で横ずれを止め、8 区画の 2 突起と 2 溝を照合する仮定。
    def mirror(pair):
        a, b = pair
        return 9-b, 9-a

    keys = [p for p in combinations(range(1, 9), 2) if p < mirror(p)][:11]
    assert len(keys) == 11
    for plug, socket in product(keys, repeat=2):
        assert not set(mirror(plug)) <= set(socket)
        assert (set(plug) <= set(socket)) == (plug == socket)
    # 端止めがなければ 1 区画の横ずれだけでも別の溝に入る。
    assert any((a+1, b+1) in keys for a, b in keys)
    print("keys for J1..J10 and io.J3:", keys)


if __name__ == "__main__":
    base = runpy.run_path(str(Path(__file__).resolve().parents[1] / "2026-12-22_d88.py"))
    parts = base["load"](Path(sys.argv[1]))
    board = pcbnew.LoadBoard(sys.argv[2])
    check_positions(parts, board, base["xy"])
    diagonal(parts, board, base["xy"])
    for holes in (("H1", "H2"), ("H3", "H4")):
        pairs = count = 0
        for src, dst in product(parts, repeat=2):
            card, slot = parts[src], parts[dst]
            assert not list(base["candidates"](card, slot, src == dst))
            cases = [c for c in one(card, slot, src == dst) if c[0] in holes]
            count += len(cases)
            pairs += bool(cases)
            if src == "acc" and dst == "ram" and "H3" in holes:
                example, = (w for w in cases if w[:4] == ("H3", "H2", "J1.4", "J1.1"))
                print("rear example", example)
                assert example[6] < 0.006 and example[7] < -5
        print(holes, pairs, "of 49 pairs,", count, "post / hole / pin combinations")
    for dst, hole, indices in (("alu8", "H1", (2, 2)), ("rsel", "H2", (1, 19))):
        card, slot = parts["acc"], parts[dst]
        shift = slot[hole] - card[hole]
        aligned = [(i, j) for i in range(1, 23) for j in range(1, 41)
                   if abs(card[f"J1.{i}"] + shift - slot[f"J1.{j}"]) < 1e-6]
        assert len(aligned) == 22 and indices in aligned
        lo, hi = card["corner1"] + shift, card["corner2"] + shift
        for h in {"H1", "H2", "H3", "H4"} - {hole}:
            p = slot[h]
            assert max((lo-p).real, (lo-p).imag, (p-hi).real, (p-hi).imag) > 1.5
        print("acc", dst, hole, "shift", shift.real, aligned[0], aligned[-1])
    keyed()
