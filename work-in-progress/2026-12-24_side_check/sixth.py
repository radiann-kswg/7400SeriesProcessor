#!/usr/bin/env python3
"""番地の番（AC 74x688・AG 74x132）が働くかを、起動の点検の 6 つ目の試験で見る（机上。審査待ち・未採用。回路は設計していない）。README 7 章。

    python3 -B sixth.py model.json 作業用の名前            （model.json は check_select.mjs に addr と gpu= を付けて書いたもの。作業用の名前.json と .npz を書く）

five.py の 5 つの試験と正常な 1 語の間に、次の試験を足す: 番の返事（RESP）が H の間に、比べる IC の許可の足（AC の 1 番）を一度だけ H にして「不一致」を作り、
戻してから、書くはずだった時に SEL_n を読む。番が覚えていれば SEL_n は H のまま。PULSE と DRIVE は番があってもふつうに H になるので、2 本だけでは番を見られない。
そのため SEL_n を 3 本目の読む線にし（SRAM の足で選択を閉じる手前）、正しい値を「試験 2 の H の読みだけ L、ほかは H」とする。
模型に無い AC は、出力 EQ_n を外からの入力に替えて表す（1 番の足の H で EQ_n も H）。
"""
import copy, json, sys
import numpy as np
import five as V
P, T = V.P, V.T
ON, OFF, READ, WIN = 22, 24, 29, 3                      # 1 語の台本の行: 不一致を作る・戻す、読む窓の始め（ふつうなら書く 29〜31 行）


def inputs(d):
    """EQ_n を GND から入力へ。故障に「EQ_n の固着」2 種を足す"""
    d["inputs"].insert(-2, "EQ_n"); hit = 0
    for gs in [d["base"]] + [f["gates"] for f in d["faults"] if f["gates"]]:
        for g in gs:
            if g["model"] == "NAND" and g["in"][0] == "GND" and g["out"] in ("MIS_n", "AGcut3"): g["in"][0] = "EQ_n"; hit += gs is d["base"]
    assert hit == 1
    for v in (0, 1):
        gs = copy.deepcopy(d["base"]); next(g for g in gs if g["out"] == "MIS_n")["in"][0] = ("GND", "VCC")[v]
        d["faults"].append(dict(name="AG.1=" + "LH"[v], chip=False, o=dict(fault=dict(ref="AG", pin="1", v=v)), gates=gs))


def build(d, pulse=True):
    seq, at = V.build(d); n = len(d["one"]); r = [dict(e) for e in d["one"][:READ + WIN - 1]]
    if pulse: r[ON]["EQ_n"], r[OFF]["EQ_n"] = 1, 0
    return seq[:-n] + r + [dict(V.BACK, EQ_n=0)] + [{"TICK": 1}, {"TICK": 0}] * V.IDLE + seq[-n:], at + [1 + len(seq) - n + READ - 1]


def main(src, tmp):
    d = json.load(open(src, encoding="utf-8")); inputs(d); full = {k: d[k] for k in ("scenes", "one")}; F = [f["name"] for f in d["faults"]]; ix = {n: i for i, n in enumerate(F)}
    (seq, at), (bad, _) = build(full), build(full, False)
    d["scenes"] = [dict(kind="点検", x=dict(cut=0), script=s) for s in (seq, bad)]; d["traces"] = []; json.dump(d, open(tmp + ".json", "w"))
    P.prep(tmp + ".json", tmp + ".npz"); M = P.load(tmp + ".npz"); _, _, idx = T.nets(tmp + ".json", M); M["names"] = ["PULSE", "DRIVE", "SEL_n", "WE_n"]; M["nameidx"] = [idx[k] for k in M["names"]]; nf = M["nf"]; xp = P.NP()
    read = [(i, range(q, q + WIN), (0, 0, 1)) for i, q in enumerate(at[:5])] + [(1, range(at[1] - 2, at[1]), (1, 1, 0)), (5, range(at[5], at[5] + WIN), (1, 1, 1))]

    def marks(g, lines):
        """窓のどの行で読んでも、読む線のどれかが確かに違う試験"""
        return sorted({i + 1 for i, rows, want in read if all(any(g[r, k] == 1 - want[k] for k in lines) for r in rows)})
    g0, g1 = T.grid(xp, M, nf, [0, 1])
    assert not marks(g0, (0, 1, 2)) and all(tuple(g0[r, :3]) == w for _, rows, w in read for r in rows), "故障なしで印が出る"
    assert (g0[at[5] + WIN:, 3] == 0).any(), "点検の後の 1 語が書けない"; assert marks(g1, (0, 1, 2)) == [6] and marks(g1, (0, 1)) == []
    print(f"故障なし: 印は出ず、点検の後の 1 語も書ける。読む行 {at}。不一致を作る線が動かないとき: 試験 6 に印（PULSE と DRIVE だけなら印は出ない）")
    one = len(d["scenes"])                              # 正常な 1 語だけを流す場面
    def alive(f):
        g = T.grid(xp, M, f, [one])[0]; return ((g[:, 2] == 0) & (g[:, 3] == 0)).any()
    print("|番の故障|番が点検されないまま、正常な 1 語は書ける|5 つの試験で PULSE・DRIVE だけ|6 つの試験で SEL_n も|\n|---|---|---|---|"); lost = []
    for n in [x for x in F if x.startswith(("AG", "Y2.13"))]:
        g = T.grid(xp, M, ix[n], [0])[0]; a, b, ok = [i for i in marks(g, (0, 1)) if i < 6], marks(g, (0, 1, 2)), alive(ix[n]); lost += [n] if ok and not b else []
        print(f"|{n}|{'書ける' if ok else '書けない'}|{'・'.join(map(str, a)) or '出ない'}|{'・'.join(map(str, b)) or '**出ない**'}|")
    print("書けるのに印が出ない番の故障: " + ("、".join(lost) or "無い"))
    q = [n for n in T.quiet46() if n in ix]; r = {n: marks(T.grid(xp, M, ix[n], [0])[0], (0, 1, 2)) for n in q}
    print(f"前からの 46 種: 印が出る {sum(map(bool, r.values()))}。出ない: " + "、".join(n for n in q if not r[n]))


if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    main(*sys.argv[1:])
