"""2 組目の印と本来の語で同じバイトがあるとき、片側の EEPROM の書込みが欠けても照合が通るかを見る（設計側の 12/23 21:59 の指摘の確かめ）。

python -B check_marker.py        約 1 分

check_sdp.py の Bench（ローダ → J12 → pmem → EEPROM 2 個）をそのまま使い、片側の WE_n だけを H に固定する。
「成立」は、最後の組でその EEPROM が実際にその番地へ書いたこと。照合が通ったのに成立していない場合を数える（D154）。
印の作り方と読み返しの見方を 4 通り比べる。論理と順序だけで、電圧・波形・書込みの時間は見ない。
"""
import random
from collections import Counter

import check_sdp
from check_sdp import AGAIN, MARK, SEE, Bench, cell, num

OP = 31     # 1 組（書いて読み返す）の刻みの数。check_sdp.Bench.op の長さ


class Logged(check_sdp.Eeprom):
    """書いた番地を、時間切れ（書込みの実行）ごとに覚える。"""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.wrote = []

    def finish(self):
        before = dict(self.cells)
        loaded = [adr for adr, _ in self.load]
        super().finish()
        # 並びが正しくて受け付けた番地（値が同じでも「書いた」）
        if loaded and tuple(x for x in loaded[:3]) == tuple(a for a, _ in check_sdp.UNLOCK):
            self.wrote.append(set(loaded[3:]))
        elif before != self.cells:
            self.wrote.append({a for a in self.cells if self.cells[a] != before.get(a)})
        else:
            self.wrote.append(set())


check_sdp.Eeprom = Logged


def second(v, mode):
    """2 組目の印。now: いまの下書き（F9 と番地）。inv: 上位の bit 9 を本来の語と逆に、下位を本来の語の補数に（HLT のまま）。"""
    return None if mode == "now" else AGAIN | (~v & 0x0200) | (~v & 0xFF)


MODES = {
    "いまの下書き（印 F9aa、上位 6 bit だけ比べる）": ("now", "mask"),
    "印を語から作る（bit 9 を逆、下位を補数）、比べるのは上位 6 bit": ("inv", "mask"),
    "印を語から作り、印も 16 bit 比べる": ("inv", "full"),
    "印を語から作り、読み返しが本来の語と上位・下位とも違うことを見る": ("inv", "differ"),
    "いまの印のまま、読み返しが本来の語と上位・下位とも違うことを見る": ("now", "differ"),
}


def peek(b):
    for _ in range(4):
        n = b.tick(b.k); b.k += 1
    return num(n, "PD", 16)


def session(a, v, old, faults, mark, see):
    """1 語を 3 組で書く。返すのは (完了と判定したか, 最後の組で両方の EEPROM が書いたか, 中身が正しいか)。"""
    b = Bench("eeprom", a, v, old, faults)
    m2 = second(v, mark) if mark != "now" else AGAIN | a
    ok = b.op(0, MARK | a, SEE)
    if ok:
        ok = b.op(a, m2, 0xFFFF if see == "full" else SEE)
        if ok and see == "differ":
            got = peek(b)
            ok = (got ^ v) & 0xFF != 0 and (got ^ v) >> 8 != 0
    made = [False, False]
    if ok:
        n0 = [len(m.wrote) for m in b.mem]
        ok = b.op(a, v)
        made = [any(cell(a) in w for w in m.wrote[k:]) for m, k in zip(b.mem, n0)]
    right = all(m.cells[cell(a)] == v >> s & 255 for m, s in zip(b.mem, (0, 8)))
    return ok, all(made), right


def main():
    a = 0x35
    # 語: 印と同じバイトが無い・下位が番地と同じ・上位が F9・両方。設計側の例（1235h、F934h、F935h）を含む
    words = [0xA55A, 0x1235, 0xF934, 0xF935, 0x0035, 0xF900, 0xFB35, 0xF0CA]
    # 前の中身: 関係ない語、下位が同じ、上位が同じ、同じ語
    olds = {"別の語": lambda v: (v ^ 0x5AC3) & 0xFFFF, "下位が同じ": lambda v: v ^ 0x4200, "上位が同じ": lambda v: v ^ 0x0042, "同じ語": lambda v: v}
    windows = {"最後の組だけ": (2 * OP, 3 * OP), "2 組目だけ": (OP, 2 * OP), "2 組目から": (OP, 10**9), "始めから": (0, 10**9)}
    print("番地", f"{a:02X}h、語", " ".join(f"{v:04X}h" for v in words), "、前の中身", "・".join(olds), "、片側の WE_n を H に固定する区間", "・".join(windows))
    for title, (mark, see) in MODES.items():
        t, bad, stops = Counter(), [], 0
        for v in words:
            for oname, of in olds.items():
                old = lambda i, x=of(v): x if i == a else (i * 0x0101 ^ 0x5AC3) & 0xFFFF
                ok, made, right = session(a, v, old, {}, mark, see)
                if not (ok and made and right):
                    stops += 1
                for chip in ("U8", "U9"):
                    for wname, (t0, t1) in windows.items():
                        ok, made, right = session(a, v, old, {chip + ".WE_n": (1, t0, t1)}, mark, see)
                        k = "止まる" if not ok else "完了・成立" if made else "完了と判定したが、最後の組で片側が書いていない"
                        t[k] += 1
                        if ok and not made:
                            bad.append(f"{v:04X}h {oname} {chip} {wname}" + ("" if right else "（中身も誤り）"))
        print("==", title)
        print("  故障なしで止まる・成立しない:", stops, "/", len(words) * len(olds))
        print("  片側の WE_n が H:", "、".join(f"{k} {n}" for k, n in sorted(t.items())))
        if bad:
            print("   ", len(bad), "件:", " ｜ ".join(bad[:12]), "…" if len(bad) > 12 else "")
    # 数え上げ: 印と本来の語で同じバイトがある語の数（番地 1 つあたり）
    same = sum(1 for v in range(65536) if (v ^ (AGAIN | a)) & 0xFF == 0 or (v ^ (AGAIN | a)) >> 8 == 0)
    inv = sum(1 for v in range(65536) if (v ^ second(v, "inv")) & 0xFF == 0 or (v ^ second(v, "inv")) >> 8 == 0)
    halt = all(second(v, "inv") >> 11 == 0x1F for v in range(65536))
    print(f"数え上げ: いまの印 F9aa と上位か下位が同じ語 {same} / 65,536（番地ごと）。語から作る印では {inv}。語から作る印の上位 5 bit はどれも 1（停止の命令）: {halt}")
    print(f"  印の読み返しで比べる {SEE:04X}h に合う語は {sum(1 for v in range(65536) if not (v ^ AGAIN) & SEE):,} 語")
    # 故障なしで、乱数の語を全部の形で書けるか
    r = random.Random(1)
    for title, (mark, see) in MODES.items():
        n = sum(1 for _ in range(60) for a2, v in [(r.randrange(256), r.randrange(65536))]
                if session(a2, v, lambda i: (i * 0x0101 ^ 0x5AC3) & 0xFFFF, {}, mark, see) != (True, True, True))
        print("  故障なし・乱数の番地と語 60 組で書けない:", n, "（" + title + "）")


if __name__ == "__main__":
    main()
