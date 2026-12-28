"""EEPROM の案・82 個の形で、記憶か記録の IC 1 個にだけ、書込みの合図（WE_n）の 1 回か 1 組が届かなかった場合（机上の模型。審査前、採用していない）。

    python3 -B one_we.py [種]        約 5 分（3 並列、240 通り。種の既定は 7）。種の後ろに both と付けると、記憶の 2 個へ同じ回から後ろが全部、または 1 回だけ届かない場合（144 通り、約 3 分。12 V 入口の許可を pmem で受けて止めた形に当たる）。設計側（Codex）の 2026-12-28 09:47 の頼み

語・番地・前の中身は、2 つの印（00h に書く F800h ＋番地、番地に書く F800h ＋語の下位の反転）と語が、前の中身や互いと同じになる場合を選んだ。同じ値だと、書けていなくても読戻しが合う。
"""
import sys
from collections import Counter
from multiprocessing import Pool
import guard as G
from joint import MS, WI

G.init("82"); Q = G.V.K.Q
CASES = {                                               # 番地、語、前の中身（番地 → 値）
    "ふつうの語": (0x35, 0xA55A, lambda a: Q.OLD ^ a),
    "前の中身と同じ語": (0x35, 0xA55A, lambda a: 0xA55A if a == 0x35 else Q.OLD ^ a),
    "前の中身が 2 つ目の印と同じ": (0x35, 0xA55A, lambda a: 0xF800 | ~0xA55A & 0x7FF if a == 0x35 else Q.OLD ^ a),
    "00h が前から 1 つ目の印と同じ": (0x35, 0xA55A, lambda a: 0xF835 if a == 0 else Q.OLD ^ a),
    "番地 00h、2 つの印が同じ語 FFFFh": (0x00, 0xFFFF, lambda a: Q.OLD ^ a),
    "番地 00h、2 つの印が同じ語 07FFh": (0x00, 0x07FF, lambda a: Q.OLD ^ a),
}


def one(job):
    name, kind, chip, skip, seed = job; la, word, old = CASES[name]; s = Q.Sim(seed, old); s.load(la, word); s.switch(write=True); before = {a: s.word(a) for a in range(256)}
    lost = [1, 1]
    def cut(i, m):
        step = m.step; n, was, lost[i] = 0, 1, 0
        def f(t, adr, dq, we, oe, x):
            nonlocal n, was
            hit = we if kind == "記憶" else we or x                            # 記録は CE_n も見る
            n += was and not hit; was = hit
            if not hit and n in skip: lost[i] = 1; we = 1
            step(t, adr, dq, we, oe, x)
        m.step = f
    for i, m in enumerate(s.mem if kind == "記憶" else s.rec):
        if chip in (i, 2): cut(i, m)
    Q.write(s)
    want = before | {0: 0xF800 | la}; want[la] = word
    good = {a: s.word(a) for a in range(256)} == want; other = any(s.word(a) != before[a] for a in range(256) if a not in (0, la))
    fwd = s.num("LA", 8) == la + 1 & 255 and not s.v["LOCK"]
    return job, all(lost), f"{'印あり' if G.H.lamp(s) else '印なし'}、{'次へ進む' if fwd else '止まる'}、{'中身は正しい' if good else '中身が違う'}{'、ほかの番地も変わった' if other else ''}{'、記録が違う' if s.rword(la) != word else ''}"


if __name__ == "__main__":
    seed = int(sys.argv[1]) if sys.argv[1:] else 7
    jobs = [(c, "記憶", h, s, seed) for c in CASES for h in (0, 1) for s in [(k,) for k in range(1, 13)] + [tuple(range(4 * g + 1, 4 * g + 5)) for g in range(3)]]
    jobs += [(c, "記録", h, s, seed) for c in CASES for h in (0, 1) for s in [(k,) for k in range(1, 5)] + [(1, 2, 3, 4)]]
    if "both" in sys.argv: jobs = [(c, "記憶", 2, s, seed) for c in CASES for k in range(1, 13) for s in ((k,), tuple(range(k, 13)))]
    with Pool(3) as p: got = p.map(one, jobs, chunksize=2)
    none = [j for j, l, _ in got if not l]; assert not none, none
    print(f"## 合図の欠け {len(got)} 通り（種 {seed}）\n\n|語と前の中身|記憶で欠けた所|記憶の結果|記録の結果|\n|---|---|---|---|")
    where = lambda s: f"{(s[0] - 1) // 4 + 1} 組目"
    bad = [r for _, _, r in got if "印なし" in r and ("違" in r or "ほか" in r or "止まる" in r)]
    for c in CASES:
        for g in ("1 組目", "2 組目", "3 組目"):
            a = Counter(r for (n, k, _, s, _), _, r in got if n == c and k == "記憶" and where(s) == g); b = Counter(r for (n, k, _, _, _), _, r in got if n == c and k == "記録") if g == "1 組目" else {}
            print(f"|{c}|{g}|" + "<br>".join(f"{k}: {v}" for k, v in a.items()) + "|" + "<br>".join(f"{k}: {v}" for k, v in b.items()) + "|")
    print(f"\n印が出ないまま、中身か記録が違う: {len(bad)}"); raise SystemExit(bool(bad))
