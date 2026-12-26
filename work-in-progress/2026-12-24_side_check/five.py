#!/usr/bin/env python3
"""46 種の故障のうち 45 種を見つける点検を、5 つの短い試験にして、電源を切らずに続けて流す（机上。審査待ち。回路は設計していない）。

    python3 -B five.py model.json 作業用の名前            （model.json は pair_gpu の README 4 章。作業用の名前.json と .npz を書く）
    python3 -B five.py model.json rows           試験 2 で TICK を止める・止めないとき、FIRE・TICK・INIT0_n がずっと H のまま続く行（H と L を両方とも読める区間）

どの試験も「1 語の書込みを始め、途中で外乱を 1 つ入れ、決めた時に PULSE と DRIVE が両方 L かを 1 回読む」。TICK を止める試験だけは、止めた
打ち切りの前に両方が H かも読む（読む側が L に固着した故障と、時計が止まっていない故障を見つけるため）。印は、どの行で読んでも（幅 3 行の窓の
どこで読んでも）確かに値が違うときだけ「出る」と数える。試験の間に INIT0_n（電源投入のリセット）を L にし、そのとき異常の記憶（この模型では
回路の外の変数 armed）も消えるとした。記憶の選択は、SRAM の足のすぐ手前で閉じてある前提。WE_n と SEL_n を読む回路（SENSE・Z1・R1）へは閉じる手前の線を渡すので、模型の値は変わらない。
"""
import json, re, sys
from itertools import combinations
import numpy as np
import strobe as T
P = T.P
PICK = [(12, 31, "離脱（LINK）"), (112, 37, "TICK だけ停止"), (269, 30, "電源の監視 A の一時低下"), (607, 30, "STOP の一時停止"), (636, 32, "INIT_n の一時停止")]     # 場面、読む行、名前
X = {12: {"cut": 2, "half": 0, "event": [{"LINK": 0}, {"LINK": 1}]}, 112: {"cut": 7, "half": 1, "stop": "tick"}, 269: {"cut": 7, "half": 1, "event": [{"A": 0}, {}, {"A": 1}]},
     607: {"cut": 7, "half": 1, "event": [{"STOP": 0}, {}, {"STOP": 1}]}, 636: {"cut": 2, "half": 0, "event": [{"INIT_n": 0}, {}, {"INIT_n": 1}]}}
BACK = {"INIT0_n": 0, "FIRE": 0, "TRACK": 0, "PROBE": 0, "PWE_n": 1, "LOGGED": 0, "GRANT": 0, "TICK": 0, "INIT_n": 0, "A": 1, "B": 1, "STOP": 1, "LINK": 1}
IDLE = 10                                               # 試験の間に空ける TICK の数（RC が戻るのを待つ）
_s = open(P.__file__, encoding="utf-8").read(); _a = "        logged = xp.where(m & (lg != 255), xp.i32(lg), logged)\n"; assert _s.count(_a) == 1
_b = '        rst = m & (ev[ix["INIT0_n"]] == 0); armed = xp.where(rst, 1, armed); live &= ~rst\n'                      # リセットで異常の記憶を消す
exec(compile(_s.replace(_a, _b + _a), P.__file__, "exec"), P.__dict__)


def sides():
    """side_check.md の「A の側 38 種」「B の側 28 種」。単独で気づけるものも含む"""
    t = (T.HERE / "side_check.md").read_text(encoding="utf-8")
    out = [[x.replace("〔気づける〕", "").strip() for x in re.search(rf"^- {z} の側 \d+ 種（[^）]*）: (.+)$", t, re.M).group(1).split("、")] for z in "AB"]
    assert [len(x) for x in out] == [38, 28]; return out


def build(d, skip=(), win=3, hold=()):
    """5 つの試験と、最後の正常な 1 語をつないだ台本。skip 番目の外乱は入れない（行の数は同じ）。hold は、点検の間ずっと 0（TICK は 0 か 1）に止まった線 {名前: 値}。"""
    seq, at = [], []
    for i, (s, p, _) in enumerate(PICK):
        x = d["scenes"][s]["x"]; assert {k: x[k] for k in x if k != "down"} == X[s], (s, x)
        r = [dict(e) for e in d["scenes"][s]["script"][:p + win - 1]]
        if i in skip:
            if s == 112:                                # 時計を止めない: 正常な 1 語の台本に替える
                r = [dict(e) for e in d["one"][:p + win - 1]]
            else:
                j = next(k for k, e in enumerate(r) if e == X[s]["event"][0])
                for k in range(j, j + len(X[s]["event"])): r[k] = {}
        at.append(1 + len(seq) + p - 1); seq += r + [dict(BACK)] + [{"TICK": 1}, {"TICK": 0}] * IDLE
    seq += [dict(e) for e in d["one"]]
    seq[0].update(hold)                                 # 台本で触る前から、初めの行で止める
    return [{k: dict(hold).get(k, v) for k, v in e.items()} for e in seq], at


def gate(seq, at):
    """読みに FIRE・TICK・INIT0_n がどれも H という門を掛けたとき、試験ごとに読める行"""
    v, ok = {"INIT0_n": 1}, []
    for i, e in enumerate(seq):
        v.update(e)
        if v["INIT0_n"] and v.get("FIRE") and v.get("TICK"): ok.append(i + 1)
    lo = [0] + [next(i for i in range(q, len(seq)) if seq[i].get("INIT0_n") == 0) + 1 for q in at]      # 試験の終わりのリセットの行
    return [[r for r in ok if lo[i] < r < lo[i + 1]] for i in range(len(at))]


STEP = [(0, 0), (1, 1), (1, 0), (2, 0), (3, 0), (4, 0)]   # 段 → (試験, 正しい値)。試験 2 だけ H と L の 2 段


def reach(g, rows, once):
    """段の番号を合格した読みだけで進める計数器が、6 段の終わりに着きうるか。試験は段の番号で選ぶ。門の中の読みは、何回起きても、起きなくてもよい。
    once なら、L の段の合格の後は、次の試験のリセットまで読みを受けない。合わない読みは止まる（失敗を残す FF）ので、進む道だけを数える"""
    seen, todo = set(), [0]
    while todo:
        s = todo.pop()
        if s in seen or s == 6: seen.add(s); continue
        seen.add(s); now = {(s, 1)}
        for row in rows[STEP[s][0]]:
            for n, r in list(now):
                while r and n < 6 and not (g[row, :2] == 1 - STEP[n][1]).any():     # 同じ行で続けて読むことも許す
                    r = not (once and STEP[n][1] == 0); n += 1; now.add((n, r))
        todo += [n for n, _ in now]
    return 6 in seen


def main(src, tmp, win=3):
    d = json.load(open(src, encoding="utf-8")); full = {k: d[k] for k in ("scenes", "one")}; xp = P.NP(); side = T.quiet46()

    def model(skip=(), hold=()):
        seq, at = build(full, skip, win, hold); d["scenes"] = [dict(kind="点検", x=dict(cut=0), script=seq)]; d["traces"] = []
        json.dump(d, open(tmp + ".json", "w")); P.prep(tmp + ".json", tmp + ".npz"); M = P.load(tmp + ".npz"); n, rc, idx = T.nets(src, M)
        M["names"] = ["PULSE", "DRIVE", "USED", "WE_n"]; M["nameidx"] = [idx[k] for k in M["names"]]; return M, at, gate(seq, at)

    def run(M, a, g):
        r = P.simulate(xp, M, [0] * len(a), a, g, cap=512, trace=True); act = np.stack([x for x, _ in r["rows"]]); v = np.stack([x for _, x in r["rows"]]); pos = np.cumsum(act & ~np.stack(r["extra"]), 0) - 1
        assert not r["deferred"].any(); G = np.full((len(a), int(M["slen"][0]), 4), 2, np.uint8)
        for e in range(len(a)):
            for t in np.nonzero(act[:, e])[0]: G[e, pos[t, e]] = v[t, :, e]
        return G

    def verdict(g, at):
        """試験 5 つの印と、H の読みの印"""
        return [all((g[q + j, :2] == 1).any() for j in range(win)) for q in at] + [all((g[at[1] - 1 - j, :2] == 0).any() for j in range(2))]
    def shut(g, rows):
        """門の中のどの行で読んでも、どれかの段が決して合わないか（段は 6 つ。試験 2 だけ H と L の 2 回）"""
        return any(all((g[r, :2] == 1 - w).any() for r in rows[i]) for i, w in STEP)
    M, at, rows = model(); nf = M["nf"]; F = [f["name"] for f in M["faults"]]; ix = {n: i for i, n in enumerate(F)}
    b = run(M, [nf], [nf])[0]
    assert not any(verdict(b, at)) and all((b[q + j, :2] == 0).all() for q in at for j in range(win)) and all((b[at[1] - 1 - j, :2] == 1).all() for j in range(2)), "故障なしで印が出る"
    assert b[-1, 2] == 1 and (b[at[-1] + win:, 3] == 0).any(), "点検の後の 1 語が書けない"
    print(f"故障なし: 印は出ない。点検の後の正常な 1 語は書ける。台本 {len(b)} 行、読む行 {at}")
    q = [ix[n] for n in side if n in ix]; V = [verdict(g, at) for g in run(M, q, [nf] * len(q))]
    print(f"門の中で読める行（試験ごと）: {rows}"); assert not shut(b, rows) and all(q in x for q, x in zip(at, rows)) and at[1] - 1 in rows[1]
    R46 = run(M, q, [nf] * len(q)); Z = [shut(g, rows) for g in R46]; assert reach(b, rows, 1) and [not reach(g, rows, 1) for g in R46] == Z
    print(f"読みが重なってもよいとき、計数器だけの形で止まる {sum(not reach(g, rows, 0) for g in R46)} 種、試験ごとに 1 回だけ受ける形で {sum(Z)} 種")
    print(f"門の中のどこで読んでも、単独で気づけない {len(q)} 種のうち止まる {sum(Z)} 種。止まらない: " + "、".join(F[i] for i, v in zip(q, Z) if not v))
    print(f"単独で気づけない {len(q)} 種: 印が出る {sum(map(any, V))} 種。出ない: " + "、".join(F[i] for i, v in zip(q, V) if not any(v)))
    print("  試験ごとの数: " + "、".join(f"{n} {sum(v[i] for v in V)}" for i, (_, _, n) in enumerate(PICK)) + f"、H の読み {sum(v[5] for v in V)}")
    A, B = ([ix[n] for n in z] for z in sides()); pairs = [(a, g) for a in A for g in B]; bad = []; late = more = 0
    for i in range(0, len(pairs), 64):
        c = pairs[i:i + 64]
        G = run(M, [a for a, _ in c], [g for _, g in c]); x = [reach(r, rows, 1) for r in G]; assert x == [not shut(r, rows) for r in G]; late += sum(x); more += sum(reach(r, rows, 0) for r in G)
        bad += [(F[a], F[g]) for (a, g), r in zip(c, G) if not any(verdict(r, at))]
    print(f"A の側と B の側の両方が、点検の前から壊れている {len(pairs)} 組: 印が出ない {len(bad)} 組 {bad[:10]}。門の中のどこかで読めば通りうる {late} 組、読みが重なってもよい計数器だけの形なら {more} 組")
    q = [i for i in A + B if F[i] not in side]; V = [verdict(g, at) for g in run(M, q, [nf] * len(q))]; print(f"同じ側の、単独で気づける {len(q)} 種: 印が出る {sum(map(any, V))} 種")
    names = [n for *_, n in PICK]; ways = [(f"外乱「{n}」が入らない", (k,), ()) for k, n in enumerate(names)] + [("外乱が 2 つ以上入らない（残りの 26 通り）", c, ()) for m in (2, 3, 4, 5) for c in combinations(range(5), m)]
    ways += [(f"{n} が {v} に固着", (), ((n, v),)) for n, v in (("LINK", 0), ("A", 0), ("STOP", 0), ("INIT_n", 0), ("TICK", 0), ("TICK", 1))]; out = {}
    for t, skip, hold in ways: M2, at2, r2 = model(skip, hold); g = run(M2, [nf], [nf])[0]; out.setdefault(t, []).append((any(verdict(g, at2)), shut(g, r2), not reach(g, r2, 0)))
    for t, v in out.items(): print(f"{t}: 印が出る {sum(a for a, *_ in v)}／{len(v)}、門の中のどこで読んでも止まる {sum(z for _, z, _ in v)}／{len(v)}、読みが重なってもよい計数器だけの形で {sum(z for *_, z in v)}／{len(v)}")


def rows(src):
    d = json.load(open(src, encoding="utf-8"))
    for t, skip in (("止める", ()), ("止めない", (1,))):
        r = gate(*build(d, skip))[1]; run = [[r[0]]]
        for x in r[1:]: run[-1].append(x) if x == run[-1][-1] + 1 else run.append([x])
        print(f"TICK を{t}台本: 試験 2 で読める行 {r}。途切れずに続く区間 {run}")


if __name__ == "__main__":
    if sys.argv[2:] == ["rows"]: sys.exit(rows(sys.argv[1]))
    if len(sys.argv) != 3: sys.exit(__doc__)
    main(*sys.argv[1:])
