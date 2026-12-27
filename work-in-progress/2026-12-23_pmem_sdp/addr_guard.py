"""SRAM の案で、書く瞬間に番地を比べて止める形（机上。審査待ち・未採用。README 2 章の終わり）。

    python3 -B addr_guard.py            正常な 1 語（番地 256 × PC 4 通り × 遅れの種）と、番地の切替 U1・U2（74x157）の足 1 本の故障（4 並列、約 3 分）

配線: 最終段（final_stage.json の 22 個）に、番地の切替 U1・U2 と、次の 2 個を足す。
    AC = 74x688   保持した番地 HA0〜7 と、切替の後の PA0〜7 を比べる。EQ_n
    AG = 74x132   MIS_n = NAND(EQ_n, RESP)（RESP は PWE_n の反転。書込みの要求の間だけ見る。CPU が読む間は、番地が違うのが普通）、BADA・OKA = 覚えるラッチ（INIT_n の L で消す）。1 回路余る
    つなぎ替え 2 か所: Y2.13（VCC）→ MIS_n。X2 の空きの OR で SELA_n = SEL_n OR BADA を作り、SRAM の CE_n・X2.10・R1.2 の SEL_n を SELA_n へ替える
部品ごとに 5〜45 ns の乱数の遅れ。台本は check_select.mjs の正常な 1 語（1 段 500 ns）。書いた番地は、CE_n と WE_n が両方 L の間に一瞬でも出た番地を全部数える（悪い方に見る）。
見ていない: 保持している FF や HA の線そのものの故障（比べる両側が同じになる）、比べた後から SRAM の足までの断線、レベル、実物の遅れ。
"""
import heapq, json, random, sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "2026-12-23_loader"))
from sim_loader import logic as _logic  # noqa: E402
import sram_addr as A  # noqa: E402

STEP = 500
T = [{"TICK": 1}, {"TICK": 0}]; W = [{}] + T
ONE = [{"INIT0_n": 1}, {"A": 1, "B": 1, "PF_n": 1}, {"GRANT": 1, "TICK": 1}, {"GRANT": 0, "TICK": 0}, {"PREARM": 1}, {"PREARM": 0}, {"INIT_n": 1}, *T, {"LOG": 1}, *T, {"GRANT": 1}, *T, {"GRANT": 0}, *T,
       {"PROBE": 1}, *T, {"PWE_n": 0}, *T, {"TRACK": 1}, *T, {"FIRE": 1}, *T, *W, *W, *W, {"FIRE": 0}, *T, {"TRACK": 0}, *T, {"PROBE": 0}, *T, {"PWE_n": 1}, *T, *W, *W, *W]
START = dict(INIT0_n=0, INIT_n=0, A=0, B=0, PF_n=0, STOP=1, FIX=1, Z=1, LOG=0, GRANT=0, TICK=0, WATCH=0, PREARM=0, PROBE=0, TRACK=0, FIRE=0, LOE_n=1, PWE_n=1, HOT=0, HOT2=0, RUN=0, VCC=1, GND=0)
PINS = [(r, k) for r in ("MU1", "MU2") for k in (1, 2, 3, 5, 6, 10, 11, 13, 14, 15)]                 # M は pmem の側の U1・U2（最終段の U1・U2 とは別）


def logic(part, g, q, up):
    if part == "74x132": part = "74x00"
    return _logic(part, g, q, up)


def parts(new):
    out = {c["ref"]: (c["part"], {int(k): n for k, n in c["pins"].items()}) for c in json.loads((HERE / "final_stage.json").read_text(encoding="utf-8"))}
    out |= {"M" + r: ("74x157", {int(k): n.replace("LA", "HA") for k, n in p.items()}) for r, p in A.ICS.items()}
    g = {4: "GND", 5: "GND", 9: "GND", 10: "GND", 7: "GND", 14: "VCC"}                  # 電源の監視と、出口のスイッチ A・B（トランジスタ 2 個）はゲートで置く
    out |= {"MON": ("74x11", g | {1: "A", 2: "B", 13: "PF_n", 12: "PWR", 3: "GND", 11: "GND"}), "SW": ("74x132", g | {1: "PULSE", 2: "OPEN", 3: "WE_n", 12: "GND", 13: "GND"})}
    if new:
        out["AC"] = "74x688", {1: "GND", 10: "GND", 19: "EQ_n", 20: "VCC"} | {k: f"HA{i}" for i, k in enumerate((2, 4, 6, 8, 11, 13, 15, 17))} | {k: f"PA{i}" for i, k in enumerate((3, 5, 7, 9, 12, 14, 16, 18))}
        out["AG"] = "74x132", {1: "EQ_n", 2: "RESP", 3: "MIS_n", 4: "MIS_n", 5: "OKA", 6: "BADA", 9: "BADA", 10: "INIT_n", 8: "OKA", 12: "GND", 13: "GND", 11: "NC", 7: "GND", 14: "VCC"}
        def move(r, k, a, b): assert out[r][1][k] == a, (r, k, out[r][1][k]); out[r][1][k] = b
        move("Y2", 13, "VCC", "MIS_n"); move("X2", 12, "GND", "SEL_n"); move("X2", 13, "GND", "BADA"); move("X2", 11, "NC", "SELA_n"); move("X2", 10, "SEL_n", "SELA_n"); move("R1", 2, "SEL_n", "SELA_n")
    return out


class Sim:
    def __init__(s, new, seed, addr, pc, cut=None):
        """cut = (IC, 足, 値, 外れる時刻, 戻る時刻)。時刻は ns、台本の始めが 0"""
        s.rnd = random.Random(seed); s.ics = parts(new); s.ce = "SELA_n" if new else "SEL_n"; s.t, s.n, s.heap = -20_000, 0, []
        s.v = {n: 0 for _, p in s.ics.values() for n in p.values()} | START | {f"HA{i}": addr >> i & 1 for i in range(8)} | {f"PC{i}": pc >> i & 1 for i in range(8)}
        s.fan = {}; [s.fan.setdefault(n, set()).add(r) for r, (_, p) in s.ics.items() for n in p.values()]; s.q = {r: [0] * 8 for r in s.ics}; s.pin = {}; s.off = {}
        s.d = {(r, k): s.rnd.randint(5, 45) for r, (_, p) in s.ics.items() for k in p}; s.wrote = {}; s.log = []; s.low = None
        for r in s.ics: s.eval(r, ())
        for i, e in enumerate(ONE): s.at(i * STEP, ("in", e))
        for i in range(len(ONE)): s.at(i * STEP + STEP // 2, ("in", {"WATCH": i // 3 & 1}))
        if cut: r, k, x, a, b = cut; s.at(a, ("cut", r, k, x)); b is not None and s.at(b, ("cut", r, k, None))
        while s.heap:
            s.t, _, j = heapq.heappop(s.heap)
            if j[0] == "in": [s.put(n, x) for n, x in j[1].items()]
            elif j[0] == "cut":
                _, r, k, x = j; old = s.get(r, k); s.off.pop((r, k), None)
                if x is not None: s.off[r, k] = x
                if s.get(r, k) != old: s.eval(r, (k if s.get(r, k) else -k,))
            else: s.put(s.ics[j[1]][1][j[2]], j[3])

    def at(s, t, j): s.n += 1; heapq.heappush(s.heap, (t, s.n, j))
    def get(s, r, k): return s.off.get((r, k), s.v[s.ics[r][1][k]])
    def pa(s): return sum(s.v[f"PA{i}"] << i for i in range(8))

    def put(s, n, x):
        if n == "NC" or s.v[n] == x: return
        s.v[n] = x; s.log.append((s.t, n, x)); low = not s.v["WE_n"] and not s.v[s.ce]
        if n[:2] == "PA" or n in ("WE_n", s.ce):
            if s.low is not None and s.low[1] >= 0: s.wrote[s.low[0]] = s.wrote.get(s.low[0], 0) + s.t - s.low[1]
            s.low = (s.pa(), s.t) if low else None
        for r in s.fan.get(n, ()): s.eval(r, tuple(k if x else -k for k, m in s.ics[r][1].items() if m == n and (r, k) not in s.off))

    def eval(s, r, up):
        p, pin = s.ics[r]
        for k, x in logic(p, lambda k: s.get(r, k), s.q[r], up).items():
            if pin.get(k, "NC") != "NC": s.at(s.t + s.d[r, k], ("out", r, k, x))


def seen(s):
    """異常として分かるか。(書いたことを見る印が立たない, 番地の番が覚えた, 読み直しの選択が閉じている)"""
    return not s.v["SEEN"], bool(s.v.get("BADA")), not s.v["BADR_n"]


def one(job):
    new, seed, addr, pc, cut = job; s = Sim(new, seed, addr, pc, cut); w = {a for a, d in s.wrote.items() if d > 0}
    mark = any(seen(s)); return job, "ほかの番地へ書いた" if w - {addr} else "正しく書けた" if w else "書かない", "印あり" if mark else "印なし"


def window(new, seed):
    s = Sim(new, seed, 0x35, 0xCA); f = [t for t, n, x in s.log if n == "WS_n" and not x and t > 0]; r = [t for t, n, x in s.log if n == "WS_n" and x and t > 0]; o = [(t, x) for t, n, x in s.log if n == "OPEN" and t > 0]; return f, r, o


def table(pool, title, jobs):
    c = Counter((j[0], a, b) for j, a, b in pool.imap_unordered(one, jobs, chunksize=32)); n = Counter(j[0] for j in jobs)
    print(f"\n### {title}（{n[0]} 通りずつ）\n\n|結果|いままで|番地の番あり|\n|---|---:|---:|")
    for k in sorted({k[1:] for k in c}): print(f"|{'・'.join(k)}|{c[0, *k]}|{c[1, *k]}|", flush=True)


def cuts(new, when, seeds, addrs=(0x35, 0x00, 0xFF, 0xA6)):
    """when(WS_n の立下り, 立上り) が (外れる, 戻る) の組を返す"""
    for s in seeds:
        (f,), (r,), _ = window(new, s)
        for r_, k in PINS:
            for x in (0, 1):
                for a in addrs:
                    for a0, b0 in when(f, r): yield new, s, a, 255 - a, (r_, k, x, a0, b0)


if __name__ == "__main__":
    f, r, _ = window(1, 1); print(f"書込みのパルス（種 1）: {f}〜{r} ns、最後の時刻 {len(ONE) * STEP} ns")
    with Pool(4) as pool:
        table(pool, "正常な 1 語: 番地 256 × PC 4 通り × 種 4", [(n, s, a, p, None) for n in (0, 1) for s in range(1, 5) for a in range(256) for p in (0, a, 255 - a, a ^ 1)])
        two = lambda when, seeds: [j for n in (0, 1) for j in cuts(n, when, seeds)]
        table(pool, "外れたまま", two(lambda f, r: [(0, None)], range(1, 9)))
        table(pool, "書く前から切れて、書いた後に戻る（立下りの 6000〜500 ns 前から、500 ns ごと。立上りの 250 ns 後に戻る）", two(lambda f, r: [(f - d, r + 250) for d in range(500, 6001, 500)], range(1, 5)))
        table(pool, "書いている最中に 100 ns だけ切れる（立下りの 100 ns 後から、立上りの 200 ns 前まで 100 ns ごと）", two(lambda f, r: [(t, t + 100) for t in range(f + 100, r - 200, 100)], range(1, 5)))
        added = [("AC", k) for k in range(1, 19) if k != 10] + [("AG", k) for k in (1, 2, 4, 5, 9, 10)] + [("Y2", 13), ("X2", 10), ("X2", 12), ("X2", 13), ("R1", 2)]      # 入力の足だけ
        c = Counter(); who = {}
        for j, a, b in pool.imap_unordered(one, [(1, s, a, 255 - a, (r, k, x, 0, None)) for s in range(1, 5) for a in (0x35, 0x00, 0xFF, 0xA6) for r, k in added for x in (0, 1)], chunksize=32):
            c[a, b] += 1; who.setdefault((a, b), set()).add(f"{j[4][0]}.{j[4][1]}={'LH'[j[4][2]]}")
        print("\n### 足した部品の足 1 本が、外れたまま（番地の番ありの形だけ。番地 4 × 種 4）\n\n|結果|数|足|\n|---|---:|---|")
        for k, n in sorted(c.items()): print(f"|{'・'.join(k)}|{n}|{'、'.join(sorted(who[k]))}|", flush=True)
        res = {}
        for n in (0, 1):
            jobs = list(cuts(n, lambda f, r: [(f + d, r + 250) for d in range(-300, 101, 10)], range(1, 9))); F = {s: window(n, s)[0][0] for s in range(1, 9)}
            for j, a, b in pool.imap_unordered(one, jobs, chunksize=32): res.setdefault((n, a, b), []).append(j[4][3] - F[j[1]])
        print("\n### 立下りの近くで切れて、書いた後に戻る（−300〜+100 ns、10 ns ごと、種 8）\n\n|形|結果|数|立下りからの時刻|\n|---|---|---:|---|")
        for (n, a, b), d in sorted(res.items()): print(f"|{'番地の番あり' if n else 'いままで'}|{a}・{b}|{len(d)}|{min(d)}〜{max(d)} ns|")
