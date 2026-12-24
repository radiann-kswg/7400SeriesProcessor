#!/usr/bin/env python3
"""「書く前にスイッチを片方ずつ試す点検」そのものが壊れたとき、点検を通ってしまう故障の組を数える（机上の論理だけ。審査待ち）。

点検の順番は Codex の案（設計枝 8238a2d の work-in-progress/2026-12-24_review/preflight.md）。そのコードは使わず、線を書き起こした別の模型。
    python3 -B return_check.py
回路（仮。点検の回路は設計していない）:
  A の指令 = PULSE OR TA、B の指令 = OPEN OR TB。両方のスイッチが閉じると RAW_n = L。
  SRAM の WE_n = RAW_n OR 禁止、SEL_n = SELraw OR 禁止。
故障: 下の POINTS の各点の H／L 固着と、スイッチの短絡・開放、判定が「合」に固着。線は「出す側」と「受ける側」を別の点にする。
RAW@読元 は、2 つの読む場所に分かれる手前の共通の線（Codex のいう「共通の観測点」）。
整定した後の値だけを見る。時間・途中の値・電源の立上りは入っていない。
"""
from itertools import combinations

POINTS = """PULSE OPEN TA TA@OR TB TB@OR GA GA@SW GB GB@SW RAW RAW@読元 RAW@読1 RAW@読2 RAW@WE
SELraw 禁止 禁止@WE 禁止@SEL WE WE@SRAM WE@読 SEL SEL@SRAM SEL@読""".split()
FAULTS = [(p, v) for p in POINTS for v in (0, 1)] + [("SWA", "短絡"), ("SWA", "開放"), ("SWB", "短絡"), ("SWB", "開放"), ("判定", "合")]
# 手順: (TA, TB)。最後の (1, 1) は「両方を閉じて、RAW_n が L になることを確かめる」段（Codex の案には無い）
ONE = [(0, 0), (1, 0), (0, 0), (0, 1), (0, 0)]
BOTH = ONE + [(1, 1), (0, 0)]


def step(f, ta, tb, inhibit=1, pulse=0, open_=0, selraw=0):
    """1 段の整定した値。f は {点: 値}。"""
    n = {}
    def put(k, v): n[k] = f.get(k, v); return n[k]
    ga = put("GA", put("PULSE", pulse) | put("TA@OR", put("TA", ta))); gb = put("GB", put("OPEN", open_) | put("TB@OR", put("TB", tb)))
    a = {"短絡": 1, "開放": 0}.get(f.get("SWA"), put("GA@SW", ga)); b = {"短絡": 1, "開放": 0}.get(f.get("SWB"), put("GB@SW", gb))
    raw = put("RAW", 1 - (a & b)); src = put("RAW@読元", raw); put("RAW@読1", src); put("RAW@読2", src)
    inh = put("禁止", inhibit)
    we = put("WE", put("RAW@WE", raw) | put("禁止@WE", inh)); sel = put("SEL", put("SELraw", selraw) | put("禁止@SEL", inh))
    put("WE@SRAM", we); put("SEL@SRAM", sel)
    return n


# 読む場所。「@」の付く点は、線の受ける側（スイッチの足・SRAM の足）から戻した場合
VIEWS = {
    "RAW_n だけ": ["RAW@読1"],
    "RAW_n を 2 か所＋試験の指令（OR の手前）": ["RAW@読1", "RAW@読2", "TA", "TB"],
    "RAW_n を 2 か所＋スイッチの足": ["RAW@読1", "RAW@読2", "GA@SW", "GB@SW"],
    "上に、SRAM の足の WE_n・SEL_n を足す": ["RAW@読1", "RAW@読2", "GA@SW", "GB@SW", "WE@読", "SEL@読"],
}


def check(f, seq, view):
    """(点検を通るか, 点検の間に実効の書込みが出るか)。通らなければ、そこで止める。"""
    wrote = False
    for ta, tb in seq:
        n, good = step(f, ta, tb), step({}, ta, tb); wrote |= n["WE@SRAM"] == 0 and n["SEL@SRAM"] == 0
        n["WE@読"] = f.get("WE@読", n["WE@SRAM"]); n["SEL@読"] = f.get("SEL@読", n["SEL@SRAM"]); good["WE@読"] = good["SEL@読"] = 1
        if any(n[k] != good[k] for k in view) and "判定" not in f: return False, wrote
    return True, wrote


def bad(f):
    """点検の後、片方の指令だけで RAW_n が L になる（もう片方の打ち切りが効かない）。"""
    return any(step(f, 0, 0, 0, p, o)["RAW"] == 0 for p, o in ((0, 0), (1, 0), (0, 1)))


def stuck_inhibit(f):
    """点検の後に「禁止」を出しても、SRAM の 2 本のどちらも H にできない。"""
    n = step(f, 0, 0, 1, 1, 1); return n["WE@SRAM"] == 0 and n["SEL@SRAM"] == 0


name = lambda c: " ＋ ".join(f"{p}={'HL'[1 - v] if v in (0, 1) else v}" for p, v in c)
pairs = [c for c in combinations(FAULTS, 2) if c[0][0] != c[1][0]]


def main():
    assert not bad({}) and not stuck_inhibit({})
    print(f"故障 {len(FAULTS)} 種、組 {len(pairs)}。片方の打ち切りが効かない: 1 つ {sum(bad(dict([x])) for x in FAULTS)} 種、2 つ {sum(bad(dict(c)) for c in pairs)} 組\n")
    print("|手順|読む場所|1 つ: 打ち切りが効かないのに通る|2 つ: 同じ|2 つ: 「判定が合に固着」を除く|点検の間に実効の書込み（1 つ／2 つ）|1 つで通る故障の全部|\n|---|---|---:|---:|---:|---:|---:|")
    keep = {}
    for sname, seq in (("片方ずつ", ONE), ("片方ずつ＋両方", BOTH)):
        for vname, view in VIEWS.items():
            r1 = {x: check(dict([x]), seq, view) for x in FAULTS}; r2 = {c: check(dict(c), seq, view) for c in pairs}
            assert check({}, seq, view) == (True, False)
            m1 = [x for x in FAULTS if r1[x][0] and bad(dict([x]))]; m2 = [c for c in pairs if r2[c][0] and bad(dict(c))]
            nj = [c for c in m2 if "判定" not in dict(c)]; keep[sname, vname] = (r1, nj, r2)
            print(f"|{sname}|{vname}|{len(m1)}|{len(m2)}|{len(nj)}|{sum(w for _, w in r1.values())}／{sum(w for _, w in r2.values())}|{sum(p for p, _ in r1.values())}|")
    for key, (r1, nj, r2) in keep.items():
        print(f"\n## {key[0]}、{key[1]}\n\n- 1 つで通る故障: " + "、".join(name([x]) for x in FAULTS if r1[x][0]))
        print(f"- 打ち切りが効かないのに通る組（判定の固着を除く {len(nj)}）: " + "、".join(name(c) for c in nj[:40]) + (" ほか" if len(nj) > 40 else ""))
        w = [c for c in pairs if r2[c][1]]
        print(f"- 点検の間に実効の書込みが出る組 {len(w)}: " + "、".join(name(c) for c in w[:40]) + (" ほか" if len(w) > 40 else ""))
        s = [c for c in pairs if r2[c][0] and stuck_inhibit(dict(c)) and "判定" not in dict(c)]
        print(f"- 点検を通るが、その後「禁止」を出しても SRAM の 2 本とも H にできない組 {len(s)}: " + "、".join(name(c) for c in s[:20]) + (" ほか" if len(s) > 20 else ""))


if __name__ == "__main__":
    main()
