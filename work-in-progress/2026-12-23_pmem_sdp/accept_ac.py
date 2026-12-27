"""番地を比べる IC（AC、74x688）の受入の試験: 21 通りの入力で、どの故障まで見えるかを数える（論理だけの模型。審査待ち。README 2 章の終わり）。

    python3 -B accept_ac.py

入力: Q（切替の後の番地）を 00 と FF の 2 通りにし、それぞれで P（保持した番地）を「同じ値」と「1 bit だけ違う値 8 通り」にする（18 通り）。P = Q = 55 と AA（隣の足との橋絡を見るため）と、1 番を H にした P = Q = 00 を足して 21 通り。1 番が L で P = Q なら EQ_n = L、ほかは H が正しい。
故障: 足 17 本の L・H 固着、出力の固着、ある bit の違いだけを見落とす 8 種（両向き・片向き）、隣の足とのはんだの橋絡（弱い方が負ける 2 通りと、どちらかが勝つ 2 通り）。
見ていない: レベル、遅れ、2 つ同時の故障、離れた足どうしの短絡、出力と隣の入力（18-19）の橋絡。
"""
P = (2, 4, 6, 8, 11, 13, 15, 17); Q = (3, 5, 7, 9, 12, 14, 16, 18); ONE_BIT = [(q ^ d, q, 0) for q in (0, 255) for d in (0, *(1 << i for i in range(8)))]; TESTS = ONE_BIT + [(0x55, 0x55, 0), (0xAA, 0xAA, 0), (0, 0, 1)]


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

if __name__ == "__main__":
    assert [eq_n(*t) for t in TESTS] == [int(p != q or g) for p, q, g in TESTS] and len(TESTS) == 21
    sets = [(0, 0, 0), (255, 255, 0)], ONE_BIT, TESTS
    print("|故障|数|一致の 2 通りだけ|1 bit ずつの 18 通り|21 通り|\n|---|---:|---:|---:|---:|")
    for name, fs in FAULTS.items():
        print(f"|{name}|{len(fs)}|" + "|".join(str(sum(any(eq_n(*t, f) != eq_n(*t) for t in ts) for f in fs)) for ts in sets) + "|")
        for f in fs:
            if all(eq_n(*t, f) == eq_n(*t) for t in TESTS): print("  見えない:", f)
