"""書込みの割れに印を出す形（addr_guard.py の AF）で、両方の時計（TICK・WATCH）が止まったときも印が残るか（机上。審査待ち・未採用。README 2 章の終わり）。

    python3 -B stop_split.py      （4 並列、約 9 分）

止まる所は、FIRE の 4 行前から 11 行後まで（1 行 500 ns）。止まり方は 3 通り:
    動く   … 台本ごと 40 行止まり、また動く
    止まる … 台本ごと止まったまま
    片方   … 時計 2 本だけ止まったまま、ローダの線（FIRE・PWE_n など）は進む
出しすぎを止める 2 つの RC（HOT・HOT2）は、DRIVE・SENSE が H のまま 4 行（2 µs）続いたら H、L に戻ったら 100 ns 後に L と置く（実物の時間ではない）。
足 1 本の切れは 100 ns だけ。書込みの区間（WE_n と SEL_n が両方 L）の始まりの 100 ns 後から終わりまで、200 ns ごと。
"""
from collections import Counter
from multiprocessing import Pool
import addr_guard as G

BASE, F = list(G.ONE), G.ONE.index({"FIRE": 1}); GAP = 40


def script(how, g):
    head, tail = BASE[:g], BASE[g:]
    if how == "動く": return head + [{}] * GAP + tail, (g, g + GAP)
    if how == "止まる": return head + [{}] * GAP, (g, 10**6)
    return head + [{k: v for k, v in e.items() if k != "TICK"} for e in tail] + [{}] * GAP, (g, 10**6)


class Sim(G.Sim):
    """時計を止める区間と、HOT・HOT2 の RC を足す"""
    def __init__(s, new, seed, how, g, cut=None):
        G.ONE, (a, b) = script(how, g); s.dead = a * G.STEP, b * G.STEP; s.up = {"DRIVE": 0, "SENSE": 0}
        super().__init__(new, seed, 0x35, 0xCA, cut)
    def put(s, n, x):
        if n == "WATCH" and s.dead[0] <= s.t < s.dead[1]: return
        if isinstance(n, tuple):                       # RC の時刻が来た。印した立上りがまだ続いていれば H
            if s.up[n[0]] == x: super().put(n[1], 1)
            return
        was = s.v.get(n); super().put(n, x)
        if n in s.up and was != x:
            s.up[n] = s.t if x else None; h = {"DRIVE": "HOT", "SENSE": "HOT2"}[n]
            s.at(s.t + (4 * G.STEP if x else 100), ("in", {(n, h): s.t} if x else {h: 0}))


def one(job):
    new, seed, how, g, cut = job; s = Sim(*job); p = G.pulses(s)
    return job, len(p), "定まらない" if s.ring else f"BADR_n {'L' if not s.v['BADR_n'] else 'H'}・SEEN {'H' if s.v['SEEN'] else 'L'}", bool(s.v.get("BAD2") if new == 2 else s.v["BADA"]), {a for a, d in s.wrote.items() if d > 0} <= {0x35}


if __name__ == "__main__":
    WAYS, STEPS = ("動く", "止まる", "片方"), range(F - 4, F + 12)
    s = G.Sim(2, 1, 0x35, 0xCA); n = 0
    pins = {new: [(r, k) for r, (p, pin) in G.parts(new).items() for k, m in pin.items() if m not in ("NC", "GND") and not (m == "VCC" and k in (14, 16, 20)) and k not in G.logic(p, lambda i: 1, s.q[r], ())] for new in (1, 2)}
    with Pool(4) as pool:
        for new in (1, 2):
            base = {j: G.pulses(Sim(*j)) for j in [(new, sd, how, g, None) for sd in (1, 2) for how in WAYS for g in STEPS]}
            print(f"\n### {G.NAME[new]}\n\n故障なし（時計の停止だけ、{len(base)} 通り）: 書込みの区間の数 {dict(Counter(len(p) for p in base.values()))}", flush=True)
            c = Counter(o[1:3] + (o[3],) for o in map(one, base)); [print(f"  {k}: {v}") for k, v in sorted(c.items())]
            jobs = [(*j[:4], (r, k, x, t, t + 100)) for j, p in base.items() if p for r, k in pins[new] for x in (0, 1) for t in range(p[0][0] + 100, min(p[-1][1], p[0][0] + 6000), 200)]
            c, who = Counter(), {}
            for j, n, m, held, ok in pool.imap_unordered(one, jobs, chunksize=32):
                k = j[2], "割れる" if n > 1 else "割れない" if n else "書かない", m, "番か AF が覚えた" if held else "覚えない", "" if ok else "ほかの番地も"; c[k] += 1
                if n > 1: who.setdefault(k, Counter())[f"{j[4][0]}.{j[4][1]}={'LH'[j[4][2]]}"] += 1
            print(f"\n足 1 本の切れを重ねた {len(jobs)} 通り\n\n|時計|書込み|完了のときに読む印|ラッチ||通り|\n|---|---|---|---|---|---:|")
            for k, v in sorted(c.items()): print("|" + "|".join(k) + f"|{v}|")
            for k, v in sorted(who.items()):
                if "BADR_n H" in k[2] : print("- " + "・".join(x for x in k if x) + ": " + "、".join(f"{a}×{b}" for a, b in v.most_common(14)))
