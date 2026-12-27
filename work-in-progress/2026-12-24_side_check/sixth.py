#!/usr/bin/env python3
"""番地の番（AC 74x688・AG 74x132）が働くかを、起動の点検の 6 つ目の試験で見る（机上。審査待ち・未採用。回路は設計していない）。README 7 章。

    python3 -B sixth.py model.json 作業用の名前            （model.json は check_select.mjs に addr と gpu= を付けて書いたもの。作業用の名前.json と .npz を書く）

five.py の 5 つの試験の前に、試験 6 を足す（流す順は 6・1・2・3・4・5）: 番の返事（RESP）が H の間に、比べる IC の許可の足（AC の 1 番）を一度だけ H にして「不一致」を作り、
戻してから、書くはずだった時に SEL_n を読む。番が覚えていれば SEL_n は H のまま。PULSE と DRIVE は番があってもふつうに H になるので、2 本だけでは番を見られない。
そのため SEL_n を 3 本目の読む線にし（SRAM の足で選択を閉じる手前）、正しい値を「試験 2 の H の読みだけ L、ほかは H」とする。
試験 2 には、RESP が L の間の不一致を 1 回足す（設計側〈Codex〉の 2026-12-27 09:46 の案を、試験を増やさずに試験 2 へ重ねた）。番は見てはいけない時の不一致を覚えず、
試験 6 で覚えた分はリセットで消えているはずなので、H の読みで SEL_n は L になる。
AF（書込みの終わりを数える 74x74。check_select.mjs の again）があれば、最後の正常な 1 語の前に試験 7 を足す: INIT_n で消さずに 2 語続けて書き、1 語めの後は SEL_n が L、2 語めの後は H。
模型に無い AC は、出力 EQ_n を外からの入力に替えて表す（1 番の足の H で EQ_n も H）。
"""
import copy, json, sys
import numpy as np
import five as V
P, T = V.P, V.T
ON, OFF, READ, WIN = 22, 24, 29, 3                      # 1 語の台本の行: 不一致を作る・戻す、読む窓の始め（ふつうなら書く 29〜31 行）
HOLD = 12                                               # 試験 7 の 2 語めで、TWICE_T を L に戻す行（INIT_n の立上りの後、書く前）
EARLY = 15, 18                                          # 試験 2 で、RESP が L の間に不一致を作る・戻す行（要求 PWE_n の立下りは 21 行）


def inputs(d):
    """EQ_n を GND から入力へ。故障に「EQ_n の固着」2 種を足す"""
    d["inputs"].insert(-2, "EQ_n"); hit = 0
    for gs in [d["base"]] + [f["gates"] for f in d["faults"] if f["gates"]]:
        for g in gs:
            if g["model"] == "NAND" and g["in"][0] == "GND" and g["out"] in ("MIS_n", "AGcut3"): g["in"][0] = "EQ_n"; hit += gs is d["base"]
    assert hit == 1
    if any(f["name"].startswith("AF") for f in d["faults"]):                                  # KD の 2 番（ふだん L）を入力 TWICE_T へ
        d["inputs"].insert(-2, "TWICE_T"); hit = 0
        for gs in [d["base"]] + [f["gates"] for f in d["faults"] if f["gates"]]:
            for g in gs:
                if g["model"] == "OR" and g["out"] in ("CLR1_n", "KDcut3") and g["in"][1] == "GND": g["in"][1] = "TWICE_T"; hit += gs is d["base"]
        assert hit == 1
    for v in (0, 1):
        gs = copy.deepcopy(d["base"]); next(g for g in gs if g["out"] == "MIS_n")["in"][0] = ("GND", "VCC")[v]
        d["faults"].append(dict(name="AG.1=" + "LH"[v], chip=False, o=dict(fault=dict(ref="AG", pin="1", v=v)), gates=gs))


def build(d, pulse=True, early=True, keep=True):
    seq, at = V.build(d); r = [dict(e) for e in d["one"][:READ + WIN - 1]]; two = at[0] + WIN + 2 * V.IDLE          # 試験 2 の台本の始め
    assert r[21] == {"PWE_n": 0} and seq[two:two + 22] == d["one"][:22]
    if pulse: r[ON]["EQ_n"], r[OFF]["EQ_n"] = 1, 0
    if early: seq[two + EARLY[0]] = dict(seq[two + EARLY[0]], EQ_n=1); seq[two + EARLY[1]] = dict(seq[two + EARLY[1]], EQ_n=0)
    r += [dict(V.BACK, EQ_n=0)] + [{"TICK": 1}, {"TICK": 0}] * V.IDLE
    if "TWICE_T" in d["inputs"]:                         # 試験 7（最後の正常な 1 語の前）: INIT_n で消さずに 2 語続ける。TWICE_T は 1 語めを読んだ後に H、2 語めの INIT_n が上がったら L
        n = len(d["one"]); w = [dict(e) for e in d["one"]]; two = w + [{"TWICE_T": int(keep)}, dict(V.BACK)] + [{"TICK": 1}, {"TICK": 0}] * V.IDLE + [dict(e) for e in w]
        two[HOLD - n] = dict(two[HOLD - n], TWICE_T=0)
        head, last = seq[:-n], seq[-n:]; assert last == d["one"]; q = len(r) + len(head); two += [dict(V.BACK)] + [{"TICK": 1}, {"TICK": 0}] * V.IDLE
        return r + head + two + last, [len(r) + a for a in at] + [READ, q + n - WIN + 1, q + n + 2 + 2 * V.IDLE + n - WIN + 1]
    return r + seq, [len(r) + a for a in at] + [READ]


def main(src, tmp):
    d = json.load(open(src, encoding="utf-8")); inputs(d); full = {k: d[k] for k in ("scenes", "one", "inputs")}; F = [f["name"] for f in d["faults"]]; ix = {n: i for i, n in enumerate(F)}
    (seq, at), (bad, _), (old, _), (off, _) = build(full), build(full, False), build(full, early=False), build(full, keep=False)
    d["scenes"] = [dict(kind="点検", x=dict(cut=0), script=s) for s in (seq, bad, old, off)]; d["traces"] = []; json.dump(d, open(tmp + ".json", "w"))
    P.prep(tmp + ".json", tmp + ".npz"); M = P.load(tmp + ".npz"); _, _, idx = T.nets(tmp + ".json", M); M["names"] = ["PULSE", "DRIVE", "SEL_n", "WE_n"]; M["nameidx"] = [idx[k] for k in M["names"]]; nf = M["nf"]; xp = P.NP()
    read = [(i, range(q, q + WIN), (0, 0, 1)) for i, q in enumerate(at[:5])] + [(1, range(at[1] - 2, at[1]), (1, 1, 0)), (5, range(at[5], at[5] + WIN), (1, 1, 1))] + [(6, range(q, q + WIN), (0, 0, i)) for i, q in enumerate(at[6:])]

    def marks(g, lines):
        """窓のどの行で読んでも、読む線のどれかが確かに違う試験"""
        return sorted({i + 1 for i, rows, want in read if all(any(g[r, k] == 1 - want[k] for k in lines) for r in rows)})
    g0, g1, g2, g3 = T.grid(xp, M, nf, [0, 1, 2, 3])
    assert not marks(g0, (0, 1, 2)) and all(tuple(g0[r, :3]) == w for _, rows, w in read for r in rows), "故障なしで印が出る"
    assert (g0[-len(full["one"]):, 3] == 0).any(), "点検の後の 1 語が書けない"; assert marks(g1, (0, 1, 2)) == [6] and marks(g1, (0, 1)) == []; assert not marks(g2, (0, 1, 2)); assert marks(g3, (0, 1, 2)) == [7] * (len(at) > 6), "消さない入力が動かないとき"
    print(f"故障なし: 印は出ず、点検の後の 1 語も書ける。読む行 {at}。不一致を作る線が動かないとき: 試験 6 に印（PULSE と DRIVE だけなら印は出ない）")
    one = len(d["scenes"])                              # 正常な 1 語だけを流す場面
    def alive(f):
        g = T.grid(xp, M, f, [one])[0]; return ((g[:, 2] == 0) & (g[:, 3] == 0)).any()
    print("|番の故障|番が点検されないまま、正常な 1 語は書ける|5 つの試験で PULSE・DRIVE だけ|6 つの試験で SEL_n も|試験 2 に早い不一致も|\n|---|---|---|---|---|"); lost = []; none = 0
    for n in [x for x in F if x.startswith(("AG", "AF", "KD", "Y2.13"))]:
        g, h = T.grid(xp, M, ix[n], [0, 2]); a, c, b, ok = [i for i in marks(g, (0, 1)) if i < 6], marks(h, (0, 1, 2)), marks(g, (0, 1, 2)), alive(ix[n]); lost += [n] if ok and not b else []
        print(f"|{n}|{'書ける' if ok else '書けない'}|{'・'.join(map(str, a)) or '出ない'}|{'・'.join(map(str, c)) or '**出ない**'}|{'・'.join(map(str, b)) or '**出ない**'}|"); none += not b
    print("書けるのに印が出ない番の故障: " + ("、".join(lost) or "無い") + f"。印が出ない番の故障は全部で {none} 種")
    q = [n for n in T.quiet46() if n in ix]; r = {n: marks(T.grid(xp, M, ix[n], [0])[0], (0, 1, 2)) for n in q}
    print(f"前からの 46 種: 印が出る {sum(map(bool, r.values()))}。出ない: " + "、".join(n for n in q if not r[n]))


if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    main(*sys.argv[1:])
