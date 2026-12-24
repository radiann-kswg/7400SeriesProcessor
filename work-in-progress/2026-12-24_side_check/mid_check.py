#!/usr/bin/env python3
"""中点 MID_n の抵抗の行き先を H・L に切り替え、両方を同時に閉じずに A・B の導通と短絡を見る点検の、故障の数え上げ（机上の論理だけ。審査待ち）。

    python3 -B mid_check.py
回路（仮）: RAW_n --B-- MID_n --A-- GND。RAW_n に引上げ、MID_n に「引上げより十分大きい抵抗」。その反対側を試験の信号 TM で H か L にする。
ほかの線と故障の点は return_check.py と同じ。足した点: MID、MID@読、TM と、2 本の抵抗の開放・短絡。
決まらない値（浮いた線、強い H と L のぶつかり）は X とし、点検は「合うこともある」なら通る、危険は「L になることもある」なら危険、と数える（どちらも悪い側）。
ただし、ぶつかりの X は、接点と TM が同じ状態の段どうしでは同じ値とする（同じ回路なので）。浮いた線の X は段ごとに別でよい（前の電荷が残るため）。
整定した後の値だけ。時間・途中の値・しきい値・電源の立上りは入っていない。
"""
from itertools import combinations
import return_check as rc

FAULTS = rc.FAULTS + [(p, v) for p in ("MID", "MID@読", "TM") for v in (0, 1)] + [("引上げ", "開放"), ("MIDの抵抗", "開放"), ("MIDの抵抗", "短絡")]
PAIRS = [c for c in combinations(FAULTS, 2) if c[0][0] != c[1][0]]
X = None
# 段 = (TM, TA, TB)
SEQ = {
    "引上げ固定（Codex 21:30 の形）": [(1, 0, 0), (1, 1, 0), (1, 0, 0), (1, 0, 1), (1, 0, 0)],
    "引上げ固定＋両方を閉じる段": [(1, 0, 0), (1, 1, 0), (1, 0, 0), (1, 0, 1), (1, 0, 0), (1, 1, 1), (1, 0, 0)],
    "行き先を切り替える": [(1, 0, 0), (1, 1, 0), (1, 0, 0), (0, 0, 0), (0, 0, 1), (0, 0, 0), (1, 0, 0)],
}
VIEWS = {"RAW_n と MID_n": ["RAW@読1", "MID@読"], "上に、SRAM の足の WE_n・SEL_n": ["RAW@読1", "MID@読", "WE@読", "SEL@読"]}


def level(src):
    """[(強さ, 値)] の一番強い側の値。無ければ・割れれば X。"""
    if not src: return X
    top = {v for s, v in src if s == max(s for s, _ in src)}
    return top.pop() if len(top) == 1 else X


def OR(a, b): return 1 if 1 in (a, b) else X if X in (a, b) else 0


def step(f, tm, ta, tb, inhibit=1, pulse=0, open_=0, selraw=0):
    n = {}
    def put(k, v): n[k] = f.get(k, v); return n[k]
    ga = put("GA", put("PULSE", pulse) | put("TA@OR", put("TA", ta))); gb = put("GB", put("OPEN", open_) | put("TB@OR", put("TB", tb)))
    a = {"短絡": 1, "開放": 0}.get(f.get("SWA"), put("GA@SW", ga)); b = {"短絡": 1, "開放": 0}.get(f.get("SWB"), put("GB@SW", gb))
    raw = [] if f.get("引上げ") == "開放" else [(2, 1)]; mid = [(3, 0)] if a else []
    t = put("TM", tm); r = f.get("MIDの抵抗")
    if r != "開放": mid.append((3 if r == "短絡" else 1, t))
    if "RAW" in f: raw.append((3, f["RAW"]))
    if "MID" in f: mid.append((3, f["MID"]))
    if b: raw = mid = raw + mid
    n["RAW"], n["MID"] = level(raw), level(mid); put("MID@読", n["MID"])
    src = put("RAW@読元", n["RAW"]); put("RAW@読1", src); put("RAW@読2", src)
    inh = put("禁止", inhibit)
    put("WE", OR(put("RAW@WE", n["RAW"]), put("禁止@WE", inh))); put("SEL", OR(put("SELraw", selraw), put("禁止@SEL", inh)))
    n["状態"], n["浮き"] = (a, b, t), not raw or not mid
    put("WE@SRAM", n["WE"]); put("SEL@SRAM", n["SEL"]); put("WE@読", n["WE@SRAM"]); put("SEL@読", n["SEL@SRAM"])
    return n


def check(f, seq, view):
    wrote, seen = False, {}
    for s in seq:
        n, good = step(f, *s), step({}, *s); wrote |= n["WE@SRAM"] != 1 and n["SEL@SRAM"] != 1
        assert X not in (good[k] for k in view)
        clash = not n["浮き"] and any(n[k] is X and seen.setdefault((k, n["状態"]), good[k]) != good[k] for k in view)
        if (clash or any(n[k] not in (good[k], X) for k in view)) and "判定" not in f: return False, wrote
    return True, wrote


def bad(f):
    """点検の後、片方の指令だけ（または指令なし）で RAW_n が L になりうる。TM はふだんの H。"""
    return any(step(f, 1, 0, 0, 0, p, o)["RAW"] != 1 for p, o in ((0, 0), (1, 0), (0, 1)))


def dead(f):
    """両方の指令を出しても RAW_n が確かに L にはならない（書けない側。危険ではないが、点検の指令が効いた証明が無い）。"""
    return step(f, 1, 0, 0, 0, 1, 1)["RAW"] != 0


def main():
    assert not bad({}) and not dead({})
    # 段の番号 k を 1 本ずつ出す計数器（74x4017 の Q0〜Q6）から、指令と MID_n の正しい値を NOR 2 個で作れること
    for k, s in enumerate(SEQ["行き先を切り替える"]):
        q = [int(i == k) for i in range(7)]; assert s == (1 - (q[3] | q[4] | q[5]), q[1], q[4]) and step({}, *s)["MID"] == 1 - (q[1] | q[3] | q[5]) and step({}, *s)["RAW"] == 1
    # 足した点を使わない範囲では、前の模型と同じ値になること
    for c in [()] + [(x,) for x in rc.FAULTS] + rc.pairs:
        f = dict(c)
        if "RAW" in f: continue   # 前の模型は RAW の固着が必ず勝つ。こちらは GND とぶつかれば X
        for ta, tb in ((0, 0), (1, 0), (0, 1), (1, 1)):
            o, m = rc.step(f, ta, tb), step(f, 1, ta, tb); assert all(o[k] == m[k] for k in o), (c, ta, tb)
    print(f"故障 {len(FAULTS)} 種、組 {len(PAIRS)}。片方の打ち切りが効かない: 1 つ {sum(bad(dict([x])) for x in FAULTS)} 種、2 つ {sum(bad(dict(c)) for c in PAIRS)} 組\n")
    print("|手順|読む場所|1 つ: 効かないのに通る|2 つ: 同じ（判定の固着を除く）|判定の固着との組|点検の間に実効の書込み（1 つ／2 つ）|1 つ: 書けない側の故障で通る|\n|---|---|---:|---:|---:|---:|---:|")
    out = []
    for s, seq in SEQ.items():
        for v, view in VIEWS.items():
            assert check({}, seq, view) == (True, False)
            r1 = {x: check(dict([x]), seq, view) for x in FAULTS}; r2 = {c: check(dict(c), seq, view) for c in PAIRS}
            m1 = [(x,) for x in FAULTS if r1[x][0] and bad(dict([x]))]; m2 = [c for c in PAIRS if r2[c][0] and bad(dict(c))]
            nj = [c for c in m2 if "判定" not in dict(c)]; d = [(x,) for x in FAULTS if r1[x][0] and dead(dict([x]))]
            w1 = [(x,) for x in FAULTS if r1[x][1]]; w2 = [c for c in PAIRS if r2[c][1]]
            print(f"|{s}|{v}|{len(m1)}|{len(nj)}|{len(m2) - len(nj)}|{len(w1)}／{len(w2)}|{len(d)}|"); out.append((s, v, nj, d, w1, w2))
    J = lambda l: "、".join(rc.name(c) for c in l) or "なし"
    for s, v, nj, d, w1, w2 in out:
        print(f"\n## {s}、{v}\n\n- 効かないのに通る 2 つの組（判定の固着を除く）: {J(nj)}\n- 書けない側の 1 つの故障で通るもの: {J(d)}\n- 点検の間に実効の書込み: 1 つ {J(w1)}。2 つ {J(w2)}")


if __name__ == "__main__":
    main()
