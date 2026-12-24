#!/usr/bin/env python3
"""ローダ（EEPROM の案）で、WI を押していない時の一時的な故障 1 つが、記憶を書き換えるかを数える（机上の模型。審査前）。

    python3 -B brief_fault.py loe [形 …]     LOE_n を L にして戻す。始める時刻 256 通り（走査 1 周）× 長さ × 場面 3 つ。us=30,500 で長さ（既定は 7 通り。形 1 つ約 25 分）
    python3 -B brief_fault.py all [形 …]     線の全部を L か H にして戻す。始める時刻 16 通り × 長さ 3 通り × 場面 3 つ
    python3 -B brief_fault.py stay [形 …]    許可の線を L に固着させたまま、実行 → 停止（Codex の 15:44 の試験）

Codex の追試（伝言板 2026-12-24 15:48）の独立の再現。形と模型は idle_or.py のまま。
場面: 停止（READ の位置のまま RUN を入れて切った後）、読出し（READ の位置で RUN は触っていない）、書込みの位置（WRITE の位置で WI は押していない）。
「書込みの合図」は、記憶に届いた WE_n の立下り（LBUF_n が H なら届かない）。戻してから 12 ms 待って、語 256 個を故障の前と比べる。
"""
import sys
from collections import Counter
from multiprocessing import Pool
import idle_or as I
from idle_or import OLD, Sim

SCENES = ("停止", "読出し", "書込みの位置")
LA, LD, TICK = 0x35, 0xA55A, 30_518           # 走査の 1 目盛り。256 で 1 周


def ready(scene, seed):
    s = Sim(seed, lambda a: OLD); s.load(LA, LD); s.switch(write=scene == "書込みの位置")
    if scene == "停止": s.switch(run=1); assert s.run; s.switch(run=0); assert not s.run
    return s


def brief(job):
    net, x, scene, k, dur, seed = job
    s = ready(scene, seed); s.go(k * TICK); w0 = s.we_seen
    s.fault(net, x); s.go(dur); del s.stuck[net]; s.put(net, None, "fault"); s.go(12_000_000)
    ch = [a for a in range(256) if s.word(a) != OLD]
    if s.v["LOCK"]: s.go(200_000_000); ch = [a for a in range(256) if s.word(a) != OLD]      # 書込みが始まっていたら終わるまで待つ
    return job, s.we_seen - w0, ch, s.v["ERR"], s.v["LOCK"]


def stay(job):
    """線を L に固着させ、20 ms 後に実行、20 ms 後に停止、さらに 40 ms。停止の操作からの WE_n の数。"""
    nets, seed = job
    s = Sim(seed, lambda a: OLD); s.load(LA, LD); s.switch(write=False); s.switch(run=1)
    for n in nets: s.fault(n, 0)
    s.go(20_000_000); w1 = s.we_seen; s.switch(run=0); s.go(20_000_000)
    return nets, seed, w1, s.we_seen - w1, sum(s.word(a) != OLD for a in range(256)), s.v["ERR"]


if __name__ == "__main__":
    durs = next(([int(float(u) * 1000) for u in a[3:].split(",")] for a in sys.argv if a.startswith("us=")), (30_000, 100_000, 200_000, 300_000, 500_000, 1_000_000, 8_000_000))
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode not in ("loe", "all", "stay"): sys.exit(__doc__)
    for form in [a for a in sys.argv[2:] if a in I.FORMS] or ("元", "or", "stop", "watch"):
        n_ic = I.set_form(form); nets = [n for n in I.netlist() if n != "OSC"]
        print(f"\n## 形 {form}（IC {n_ic} 個）\n", flush=True)
        with Pool(4) as pool:
            if mode == "stay":
                print("|L に固着した線|種|実行中の書込みの合図|停止の操作から 40 ms の書込みの合図|変わった語|異常の印|\n|---|---:|---:|---:|---:|---:|")
                for r in pool.imap(stay, [(n, sd) for n in (("LOE_n",), ("LOE_n", "LBUF_n"), ("LBUF_n",)) for sd in (7, 12, 3)]):
                    print(f"|{'・'.join(r[0])}|{'|'.join(map(str, r[1:]))}|")
                continue
            if mode == "loe":
                print("|場面|長さ|書込みの合図が出た|語が変わった|そのうち番地 LA に LD が入った|異常の印が出た|\n|---|---:|---:|---:|---:|---:|")
                for scene in SCENES:
                    for dur in durs:
                        g = pool.map(brief, [("LOE_n", 0, scene, k, dur, 7) for k in range(256)], chunksize=8)
                        print(f"|{scene}|{dur / 1000:g} us|{sum(r[1] > 0 for r in g)}|{sum(bool(r[2]) for r in g)}|{sum(LA in r[2] for r in g)}|{sum(r[3] for r in g)}|", flush=True)
                continue
            jobs = [(n, x, sc, k, d, 7) for n in nets for x in (0, 1) for sc in SCENES for d in (2_000, 500_000, 8_000_000) for k in range(7, 256, 16)]
            tot, quiet, loud, we = Counter(), Counter(), Counter(), Counter()
            for (n, x, sc, k, d, _), w, ch, err, lock in pool.imap_unordered(brief, jobs, chunksize=16):
                key = f"{n}={'LH'[x]}", sc; tot["all"] += 1; tot["we"] += w > 0
                if w: we[key] += 1
                if ch: (loud if err else quiet)[key] += 1
            print(f"線 {len(nets)} 本 × L・H、{tot['all']} 通り。書込みの合図が出たもの {tot['we']}、語が変わったのに印が出ないもの {sum(quiet.values())}、語が変わって印が出たもの {sum(loud.values())}\n")
            for title, c in (("語が変わったのに印が出ない", quiet), ("語が変わって印が出た", loud), ("書込みの合図は出たが語は変わらない（一部の時刻だけのものを含む）", Counter({k: v for k, v in we.items() if k not in quiet and k not in loud}))):
                by = {}
                for (n, sc), v in c.items(): by.setdefault(n, []).append(f"{sc} {v}")
                print(f"- {title}（線と値ごと。数は 48 通りのうち）: " + ("、".join(f"{n}（{'・'.join(sorted(v))}）" for n, v in sorted(by.items())) or "無い"), flush=True)
