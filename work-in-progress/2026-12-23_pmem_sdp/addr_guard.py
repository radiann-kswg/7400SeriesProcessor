"""SRAM の案で、書く瞬間に番地を比べて止める形（机上。審査待ち・未採用。README 2 章の終わり）。

    python3 -B addr_guard.py            正常な 1 語（番地 256 × PC 4 通り × 遅れの種）と、番地の切替 U1・U2（74x157）の足 1 本の故障（4 並列、約 3 分）
    python3 -B addr_guard.py split      最終段の入力の足 1 本が、書いている最中に一瞬だけ切れたとき、書込みが途中で割れるか（設計側〈Codex〉の 2026-12-27 09:50 の反例。約 1 分）
    python3 -B addr_guard.py again      番地の番だけの形と、書込みの終わりを 2 回まで数える形（下の AF）を、最初の表と同じ試験で並べる

配線: 最終段（final_stage.json の 22 個）に、番地の切替 U1・U2 と、次の 2 個を足す。
    AC = 74x688   保持した番地 HA0〜7 と、切替の後の PA0〜7 を比べる。EQ_n
    AG = 74x132   MIS_n = NAND(EQ_n, RESP)（RESP は PWE_n の反転。書込みの要求の間だけ見る。CPU が読む間は、番地が違うのが普通）、BADA・OKA = 覚えるラッチ（INIT_n の L で消す）。1 回路余る
    つなぎ替えは 1 か所: Y2.13（VCC）→ OKA。違ったら SEL_n を H にし、INIT_n まで開かない
    AF = 74x74    （形 2。未採用の案）書込みの終わり（X2.8 の WS_n の立上り）を 2 回まで数える。1 回目で ENDED、2 回目で BAD2。OKA が L の間はプリセットで BAD2 = H のまま。Y2.13 は OKA でなく OK2 へ
    KD            （形 2）CLR1_n = INIT_n または TWICE_T（抵抗 1 本とダイオード 1 本で作る想定。ここでは 74x32 で置く）。TWICE_T は起動の点検が「消さないまま 2 語続ける」ときだけ H、ふだん L
出力の端子ごとに 5〜45 ns の乱数の遅れ。台本は check_select.mjs の正常な 1 語（1 段 500 ns）。書いた番地は、CE_n と WE_n が両方 L の間に一瞬でも出た番地を全部数える（悪い方に見る）。正しい番地へは 1 ns でも届けば書けたと数える（幅と回数は split で見る）。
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
        if new == 2:
            out["AF"] = "74x74", {1: "CLR1_n", 2: "VCC", 3: "WS_n", 4: "VCC", 5: "ENDED", 6: "NC", 13: "INIT_n", 12: "ENDED", 11: "WS_n", 10: "OKA", 9: "BAD2", 8: "OK2", 7: "GND", 14: "VCC"}
            out["KD"] = "74x32", {1: "INIT_n", 2: "TWICE_T", 3: "CLR1_n", 4: "GND", 5: "GND", 9: "GND", 10: "GND", 12: "GND", 13: "GND", 7: "GND", 14: "VCC"}
        def move(r, k, a, b): assert out[r][1][k] == a, (r, k, out[r][1][k]); out[r][1][k] = b
        move("Y2", 13, "VCC", "OK2" if new == 2 else "OKA")
    return out


class Sim:
    def __init__(s, new, seed, addr, pc, cut=None):
        """cut = (IC, 足, 値, 外れる時刻, 戻る時刻)。時刻は ns、台本の始めが 0"""
        s.rnd = random.Random(seed); s.ics = parts(new); s.ce = "SEL_n"; s.t, s.n, s.heap = -20_000, 0, []
        s.v = {n: 0 for _, p in s.ics.values() for n in p.values()} | START | {f"HA{i}": addr >> i & 1 for i in range(8)} | {f"PC{i}": pc >> i & 1 for i in range(8)}
        s.fan = {}; [s.fan.setdefault(n, set()).add(r) for r, (_, p) in s.ics.items() for n in p.values()]; s.q = {r: [0] * 8 for r in s.ics}; s.pin = {}; s.off = {}
        s.d = {(r, k): s.rnd.randint(5, 45) for r, (_, p) in s.ics.items() for k in p}; s.wrote = {}; s.log = []; s.low = None; s.ring = False
        for r in s.ics: s.eval(r, ())
        for i, e in enumerate(ONE): s.at(i * STEP, ("in", e))
        for i in range(len(ONE)): s.at(i * STEP + STEP // 2, ("in", {"WATCH": i // 3 & 1}))
        if cut: r, k, x, a, b = cut; s.at(a, ("cut", r, k, x)); b is not None and s.at(b, ("cut", r, k, None))
        while s.heap:
            s.t, _, j = heapq.heappop(s.heap)
            if s.t > len(ONE) * STEP + 5000: s.ring = True; break                 # ラッチの輪の遅れより短いパルスが回り続ける（実物では値が定まらない）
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
    return not s.v["SEEN"], bool(s.v.get("BADA") or s.v.get("BAD2")), not s.v["BADR_n"]


def one(job):
    new, seed, addr, pc, cut = job; s = Sim(new, seed, addr, pc, cut); w = {a for a, d in s.wrote.items() if d > 0}
    mark = any(seen(s)); return job, "ほかの番地へ書いた" if w - {addr} else "正しく書けた" if w else "書かない", "ラッチが定まらない" if s.ring else "印あり" if mark else "印なし"


def window(new, seed):
    s = Sim(new, seed, 0x35, 0xCA); f = [t for t, n, x in s.log if n == "WS_n" and not x and t > 0]; r = [t for t, n, x in s.log if n == "WS_n" and x and t > 0]; o = [(t, x) for t, n, x in s.log if n == "OPEN" and t > 0]; return f, r, o


NAME = "いままで", "番地の番あり", "番地の番と、終わりを数える形"; TWO = (1, 2) if "again" in sys.argv else (0, 1)


def table(pool, title, jobs):
    c = Counter((j[0], a, b) for j, a, b in pool.imap_unordered(one, jobs, chunksize=32)); n = Counter(j[0] for j in jobs)
    print(f"\n### {title}（{n[TWO[0]]} 通りずつ）\n\n|結果|{NAME[TWO[0]]}|{NAME[TWO[1]]}|\n|---|---:|---:|")
    for k in sorted({k[1:] for k in c}): print(f"|{'・'.join(k)}|{c[TWO[0], *k]}|{c[TWO[1], *k]}|", flush=True)


def cuts(new, when, seeds, addrs=(0x35, 0x00, 0xFF, 0xA6)):
    """when(WS_n の立下り, 立上り) が (外れる, 戻る) の組を返す"""
    for s in seeds:
        (f,), (r,), _ = window(new, s)
        for r_, k in PINS:
            for x in (0, 1):
                for a in addrs:
                    for a0, b0 in when(f, r): yield new, s, a, 255 - a, (r_, k, x, a0, b0)


def pulses(s):
    """SRAM に届く書込み（SEL_n と WE_n が両方 L）の区間"""
    v, out, a = {"WE_n": 1, s.ce: 1}, [], None
    for t, n, x in s.log:
        if n not in v: continue
        was = not any(v.values()); v[n] = x; now = not any(v.values())
        if now and not was: a = t
        if was and not now and t > 0: out.append((a, t))
    return out


def cutone(job):
    s = Sim(*job); return job, pulses(s), any(seen(s)), {a for a, d in s.wrote.items() if d > 0} == {job[2]}


def split(pool):
    keep = set()                                        # 細かく試す足は、前の形で印の出なかった足も続けて使う
    for new in (0, 1, 2):
        ics, base = parts(new), {s: pulses(Sim(new, s, 0x35, 0xCA))[0] for s in range(1, 5)}; q = Sim(new, 1, 0x35, 0xCA).q
        pins = [(r, k) for r, (p, pin) in ics.items() for k, n in pin.items() if n not in ("NC", "GND") and not (n == "VCC" and k in (14, 16, 20)) and k not in logic(p, lambda i: 1, q[r], ())]
        def jobs(ps, ds, ws): return [(new, s, 0x35, 0xCA, (r, k, x, base[s][0] + d, base[s][0] + d + w)) for s in base for r, k, x in ps for d in ds for w in ws]
        first = jobs([(r, k, x) for r, k in pins for x in (0, 1)], (100, 400, 700, 1000), (100,)); c, who = Counter(), {}
        for j, p, m, ok in pool.imap_unordered(cutone, first, chunksize=32):
            b = base[j[1]]; w = sum(y - x for x, y in p); k = ("割れる" if len(p) > 1 else "書かない" if not p else "幅が 20 ns より大きく変わる" if abs(w - b[1] + b[0]) > 20 else "変わらない", "印あり" if m else "印なし", "" if ok or not p else "ほかの番地も")
            c[k] += 1; who.setdefault(k, set()).add((j[4][0], j[4][1], j[4][2]))
        print(f"\n### {NAME[new]}: 入力の足 {len(pins)} 本、{len(first)} 通り（種 1〜4、立下りの 100・400・700・1000 ns 後に 100 ns だけ切れる。ふつうの幅は {min(b - a for a, b in base.values())}〜{max(b - a for a, b in base.values())} ns）\n")
        for k, n in c.most_common(): print(f"- {'・'.join(x for x in k if x)}: {n}（足 {len(who[k])}）" + ("" if len(who[k]) > 12 else " " + "、".join(f"{r}.{p}={'LH'[x]}" for r, p, x in sorted(who[k]))))
        keep |= set().union(*(who[k] for k in who if k[1] == "印なし" and k[0] != "変わらない")); bad = sorted(keep); res = pool.map(cutone, jobs(bad, range(-100, 1601, 50), (50, 100, 300)), chunksize=16)
        q = [p for _, p, m, _ in res if p and not m]; two = [p for p in q if len(p) > 1]
        print(f"- 印の出なかった足 {len(bad)} 本（前の形の分も）を、立下りの −100〜+1600 ns（50 ns ごと）、50・100・300 ns の幅で: {len(res)} 通り、割れる {sum(len(p) > 1 for _, p, _, _ in res)}、うち印なし {len(two)}、ほかの番地へ書く {sum(not ok for *_, ok in res)}。印の無いもののうち、いちばん長い区間は最短でも {min((max(b - a for a, b in p) for p in q), default="—")} ns、割れた切れ端の最短 {min((b - a for p in two for a, b in p), default="—")} ns", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["split"]:
        with Pool(4) as pool: split(pool)
        sys.exit()
    f, r, _ = window(1, 1); print(f"書込みのパルス（種 1）: {f}〜{r} ns、最後の時刻 {len(ONE) * STEP} ns")
    with Pool(4) as pool:
        table(pool, "正常な 1 語: 番地 256 × PC 4 通り × 種 4", [(n, s, a, p, None) for n in TWO for s in range(1, 5) for a in range(256) for p in (0, a, 255 - a, a ^ 1)])
        two = lambda when, seeds: [j for n in TWO for j in cuts(n, when, seeds)]
        table(pool, "外れたまま", two(lambda f, r: [(0, None)], range(1, 9)))
        table(pool, "書く前から切れて、書いた後に戻る（立下りの 6000〜500 ns 前から、500 ns ごと。立上りの 250 ns 後に戻る）", two(lambda f, r: [(f - d, r + 250) for d in range(500, 6001, 500)], range(1, 5)))
        table(pool, "書いている最中に 100 ns だけ切れる（立下りの 100 ns 後から、立上りの 200 ns 前まで 100 ns ごと）", two(lambda f, r: [(t, t + 100) for t in range(f + 100, r - 200, 100)], range(1, 5)))
        added = [("AC", k) for k in range(1, 19) if k != 10] + [("AG", k) for k in (1, 2, 4, 5, 9, 10)] + [("AF", k) for k in (1, 2, 3, 4, 10, 11, 12, 13) if TWO[1] == 2] + [("Y2", 13)]      # 入力の足だけ
        c = Counter(); who = {}
        for j, a, b in pool.imap_unordered(one, [(TWO[1], s, a, 255 - a, (r, k, x, 0, None)) for s in range(1, 5) for a in (0x35, 0x00, 0xFF, 0xA6) for r, k in added for x in (0, 1)], chunksize=32):
            c[a, b] += 1; who.setdefault((a, b), set()).add(f"{j[4][0]}.{j[4][1]}={'LH'[j[4][2]]}")
        print(f"\n### 足した部品の足 1 本が、外れたまま（{NAME[TWO[1]]}だけ。番地 4 × 種 4）\n\n|結果|数|足|\n|---|---:|---|")
        for k, n in sorted(c.items()): print(f"|{'・'.join(k)}|{n}|{'、'.join(sorted(who[k]))}|", flush=True)
        res = {}
        for n in TWO:
            jobs = list(cuts(n, lambda f, r: [(f + d, r + 250) for d in range(-300, 101, 10)], range(1, 9))); F = {s: window(n, s)[0][0] for s in range(1, 9)}
            for j, a, b in pool.imap_unordered(one, jobs, chunksize=32): res.setdefault((n, a, b), []).append(j[4][3] - F[j[1]])
        print("\n### 立下りの近くで切れて、書いた後に戻る（−300〜+100 ns、10 ns ごと、種 8）\n\n|形|結果|数|立下りからの時刻|\n|---|---|---:|---|")
        for (n, a, b), d in sorted(res.items()): print(f"|{NAME[n]}|{a}・{b}|{len(d)}|{min(d)}〜{max(d)} ns|")
