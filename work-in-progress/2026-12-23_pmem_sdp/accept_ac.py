"""番地を比べる IC（AC、74x688）の受入の試験: 組む前 23 通り・組んだ後 22 通りの入力で、どの故障まで見えるかを数える（論理だけの模型。審査待ち。README 2 章の終わり）。

    python3 -B accept_ac.py

入力: Q（切替の後の番地）を 00 と FF の 2 通りにし、それぞれで P（保持した番地）を「同じ値」と「1 bit だけ違う値 8 通り」にする（18 通り）。P = Q = 55・AA・33・0F（橋絡と、番地線の入れ違いを見るため）と、1 番を H にした P = Q = 00 を足して 23 通り。
組んだ後は P と Q を入れ替え（保持した番地を 6 つの値だけで済ませる。設計側〈Codex〉の 2026-12-27 15:50 の指摘）、1 番の H を除く 22 通り。1 番が L で P = Q なら EQ_n = L、ほかは H が正しい。
故障: 足 17 本の L・H 固着、出力の固着、ある bit の違いだけを見落とす 8 種（両向き・片向き）、隣の足とのはんだの橋絡（弱い方が負ける 2 通りと、どちらかが勝つ 2 通り）、片側 8 本の番地線の入れ違い（40,319 通り）。
見ていない: レベル、遅れ、2 つ同時の故障、離れた足どうしの短絡、出力と隣の入力（18-19）の橋絡。
"""
from itertools import permutations

P = (2, 4, 6, 8, 11, 13, 15, 17); Q = (3, 5, 7, 9, 12, 14, 16, 18); ONE_BIT = [(q ^ d, q, 0) for q in (0, 255) for d in (0, *(1 << i for i in range(8)))]; SAME = [(x, x, 0) for x in (0x55, 0xAA, 0x33, 0x0F)]
OLD = ONE_BIT + SAME[:2] + [(0, 0, 1)]; TESTS = ONE_BIT + SAME + [(0, 0, 1)]; BOARD = [(q, p, g) for p, q, g in ONE_BIT] + SAME


def eq_n(p, q, g, fault=None):
    v = {1: g} | {k: p >> i & 1 for i, k in enumerate(P)} | {k: q >> i & 1 for i, k in enumerate(Q)}; kind, *a = fault or ("",)
    if kind == "固着": v[a[0]] = a[1]
    if kind == "橋絡":
        x, y, how = a; hi = {10: 0, 20: 1}; l, r = v.get(x, hi.get(x)), v.get(y, hi.get(y)); w = {"L が勝つ": l & r, "H が勝つ": l | r, "前の足": l, "後の足": r}[how]
        if x in v: v[x] = w
        if y in v: v[y] = w
    if kind == "出力": return a[0]
    diff = [i for i in range(8) if v[P[i]] != v[Q[i]] and not (kind == "見落とす" and i == a[0] and a[1] in ("両向き", v[P[i]]))]
    return int(bool(v[1] or diff))


FAULTS = {
    "足の固着（17 本 × L・H）": [("固着", k, x) for k in (1, *P, *Q) for x in (0, 1)],
    "出力の固着": [("出力", x) for x in (0, 1)],
    "1 bit の違いを見落とす": [("見落とす", i, "両向き") for i in range(8)],
    "同、片向きだけ（P が L のときだけ、または H のときだけ）": [("見落とす", i, x) for i in range(8) for x in (0, 1)],
    "隣の足との橋絡（1-2 から 8-9、11-12 から 17-18）": [("橋絡", k, k + 1, h) for k in (*range(1, 9), *range(11, 18)) for h in ("L が勝つ", "H が勝つ", "前の足", "後の足")],
}

def mixed(ts, side):
    """片側 8 本の番地線を入れ違えたまま、試験を全部通ってしまう並べ方の数（正しい並べ方を除く）"""
    mix = lambda x, w: sum((x >> i & 1) << k for i, k in enumerate(w))
    return sum(all((mix(p, w) != q if side == "P" else p != mix(q, w)) == (p != q) for p, q, g in ts if not g) for w in permutations(range(8))) - 1


if __name__ == "__main__":
    for ts, n in ((OLD, 21), (TESTS, 23), (BOARD, 22)): assert [eq_n(*t) for t in ts] == [int(p != q or g) for p, q, g in ts] and len(set(ts)) == n
    assert len({p for p, _, _ in BOARD}) == 6
    print("|故障|数|前の案の 21 通り|組む前の 23 通り|組んだ後の 22 通り|\n|---|---:|---:|---:|---:|")
    for name, fs in FAULTS.items():
        print(f"|{name}|{len(fs)}|" + "|".join(str(sum(any(eq_n(*t, f) != eq_n(*t) for t in ts) for f in fs)) for ts in (OLD, TESTS, BOARD)) + "|")
        for f in fs:
            for k, ts in (("組む前", TESTS), ("組んだ後", BOARD)):
                if all(eq_n(*t, f) == eq_n(*t) for t in ts): print(f"  {k}に見えない:", f)
    for side in "PQ": print(f"|{side} 側の番地線の入れ違い|40319|" + "|".join(str(40319 - mixed(ts, side)) for ts in (OLD, TESTS, BOARD)) + "|")
