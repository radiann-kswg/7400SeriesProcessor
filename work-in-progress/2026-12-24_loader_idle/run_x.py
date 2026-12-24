"""stop・watch の「実行中」の線を、本体から来る RUN でなく RUNX（U30.6 = RUN OR RUNQ）から取ってよいかを見る（机上の模型。審査前）。

    python3 -B run_x.py [形 …]     既定は stop stopx watch watchx（4 並列）

1. 実行が止まる瞬間と WI の重なり: 実行中に WRITE の位置へ替えておき（実行は続く）、RUN のスイッチを切る。切る時刻は走査 1 周の 64 通り、WI を押す時刻は切る 40 ms 前・同時・5 ms 後の 3 通り。
   見るもの: 1 語が正しく書けたか何も書かないか、異常の印、実行と書込みの重なり、書込みの合図の幅、WSAFE_n が下がってから最初の合図までの時間。
2. U30・U38 の故障: 出力を全部 L・全部 H、RUNX だけの固着。停止・読出しの場面で LOE_n を 500 us だけ L にしても書かないか（始める時刻 16 通り）と、そのあとの 1 語。
"""
import sys
from collections import Counter
from multiprocessing import Pool
import idle_or as I
from idle_or import OLD, WI, Sim

TICK = 30_518
U30 = ("WG", "RUNX", "UOE_n")


def edge(job):
    k, lead = job
    s = Sim(7, lambda a: OLD); s.load(0x35, 0xA55A); s.switch(write=False); s.switch(run=1); assert s.run
    s.watch, s.log = {"PWE_n", "WSAFE_n", "LOCK"}, []
    before = {a: s.word(a) for a in range(256)}; la, ld = s.num("LA", 8), s.num("LD", 16)
    if lead < 0: s.set_keys({WI})
    s.put("RD_K", 1, "ext"); s.go(300_000); s.put("WR_K", 0, "ext")
    s.go(40_000_000 + k * 4 * TICK); assert s.run; s.put("RUN_K", 1, "ext")
    if lead == 0: s.set_keys({WI})
    if lead > 0: s.go(lead); s.set_keys({WI})
    s.go(250_000_000); s.set_keys(set()); s.go(20_000_000)
    got = {a: s.word(a) for a in range(256)}; want = dict(before); want[0] = 0xF800 | la; want[la] = ld
    res = "正しく書けた" if got == want else "何も書かない" if got == before else "誤って書いた"
    wide, room, tl, tw = [], [], None, None
    for t, n, x in s.log:
        if n == "WSAFE_n" and not x: tw = t
        if n == "PWE_n":
            if not x:
                tl = t
                if tw is not None: room.append(t - tw); tw = None
            elif tl is not None: wide.append(t - tl); tl = None
    return res, s.v["ERR"], len(s.bad), s.v["LOCK"], min(wide, default=None), min(room, default=None), len(wide)


def broken(job):
    """(線, 値) の組を固着させ、LOE_n を 500 us だけ L にして戻す。そのあと WRITE で 1 語。"""
    name, stuck, scene, k = job
    s = Sim(7, lambda a: OLD); s.load(0x35, 0xA55A); s.switch(write=False)
    if scene == "停止": s.switch(run=1); s.switch(run=0)
    for n, x in stuck: s.fault(n, x)
    s.go(k * 16 * TICK); w = s.we_seen; s.fault("LOE_n", 0); s.go(500_000); del s.stuck["LOE_n"]; s.put("LOE_n", None, "fault"); s.go(12_000_000)
    if s.v["LOCK"]: s.go(200_000_000)
    ch = sum(s.word(a) != OLD for a in range(256)); err = s.v["ERR"]; hit = s.we_seen > w
    s.switch(write=True); return name, scene, hit, ch, err, I.word(s), s.v["ERR"]


if __name__ == "__main__":
    for form in [a for a in sys.argv[1:] if a in I.FORMS] or ("stop", "stopx", "watch", "watchx"):
        print(f"\n## 形 {form}（IC {I.set_form(form)} 個）\n\n|WI を押す時刻|結果（切る時刻 64 通り）|異常の印|実行と書込みの重なり|書込み中のまま|書込みの合図の幅の最短 us|WSAFE_n↓から最初の合図まで 最短 us|\n|---|---|---:|---:|---:|---:|---:|", flush=True)
        u38 = [n for n in ("HOLD_A", "WSAFE_n", "BUF_SAFE_n", "ALM_n") if n in I.netlist()]
        with Pool(4) as pool:
            for lead, title in ((-1, "切る 40 ms 前から"), (0, "切るのと同時"), (5_000_000, "切った 5 ms 後")):
                g = pool.map(edge, [(k, lead) for k in range(64)], chunksize=4); c = Counter(r[0] for r in g)
                us = lambda i: "—" if all(r[i] is None for r in g) else f"{min(r[i] for r in g if r[i] is not None) / 1000:.2f}"
                print(f"|{title}|{'、'.join(f'{k} {v}' for k, v in c.items())}|{sum(r[1] for r in g)}|{sum(r[2] for r in g)}|{sum(r[3] for r in g)}|{us(4)}|{us(5)}|", flush=True)
            cases = [("故障なし", ())] + [(f"{n}={'LH'[x]}", ((n, x),)) for n in ("RUN", "RUNX") for x in (0, 1)] + [(f"{u} の出力が全部 {'LH'[x]}", tuple((n, x) for n in ns)) for u, ns in (("U30", U30), ("U38", u38)) for x in (0, 1)]
            g = pool.map(broken, [(n, st, sc, k) for n, st in cases for sc in ("停止", "読出し") for k in range(16)], chunksize=4)
            print("\n|先にある故障|場面|LOE_n の 500 us で書込みの合図が出た／16|語が変わった|異常の印|そのあとの 1 語|\n|---|---|---:|---:|---:|---|")
            for n, _ in cases:
                for sc in ("停止", "読出し"):
                    r = [x for x in g if x[:2] == (n, sc)]
                    print(f"|{n}|{sc}|{sum(x[2] for x in r)}|{sum(x[3] > 0 for x in r)}|{sum(x[4] for x in r)}|{'、'.join(f'{k} {v}' for k, v in Counter(f'{x[5]}（印 {x[6]}）' for x in r).items())}|", flush=True)
