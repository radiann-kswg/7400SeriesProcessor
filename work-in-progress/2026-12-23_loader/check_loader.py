"""ローダの配線（card.json）を動かして、キー操作から記憶の中身までを確かめる。引数: 種の数（省くと 12）、fault を付けると故障の試験だけ（後ろに数字を並べると、その種の遅れで 1 回ずつ。省くと種 7。dump=ファイル を付けると、固着ごとの結果を JSON に書く）。"""
import json, random, sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

from sim_loader import CARD, Sim

AS, WI, RI, RD = 16, 17, 18, 19
OLD = 0x2F00            # HLT でない語
ACT = {"AS_n", "WI_n", "RI_n", "RD_n", "LDCK"}


def done(s, limit=200):
    """書込みが終わるまで待つ。終わらなければ False。"""
    for _ in range(limit):
        if not s.v["LOCK"]: return True
        s.go(1_000_000)
    return False


class Model:
    """使う人から見た動き。"""
    def __init__(m, s): m.la, m.ld, m.mem = s.num("LC", 8), s.num("LD", 16), {a: s.word(a) for a in range(256)}

    def key(m, k, write):
        if k < 16: m.ld = (m.ld << 4 | k) & 0xFFFF
        elif k == AS: m.la = m.ld & 255
        elif k == RI: m.la = (m.la + 1) & 255
        elif k == RD: m.la = (m.la - 1) & 255
        elif k == WI and write:
            m.mem[0] = 0xF800 | m.la; m.mem[m.la] = m.ld; m.la = (m.la + 1) & 255

    def diff(m, s):
        return [(n, hex(a), hex(b)) for n, a, b in (("LA", m.la, s.num("LC", 8)), ("LD", m.ld, s.num("LD", 16)),
                *((f"mem {a:02X}", m.mem[a], s.word(a)) for a in range(256))) if a != b]


def keys(seed):
    """1 個ずつ押す。揺れは 5 ms 以内。"""
    s = Sim(seed, lambda a: OLD); m = Model(s); r = random.Random(seed); write = False; n = 0
    for _ in range(24):
        if r.random() < .15: write = not write; s.switch(write=write)
        k = r.choice([*range(16), AS, WI, WI, WI, RI, RD])
        s.press(k); m.key(k, write); n += 1
        if not done(s) or m.diff(s): return n, ("1 個ずつ", seed, k, write, m.diff(s)[:3], s.v["ERR"]), s
    return n, None, s


def chord(seed):
    """2〜3 個を少しずつずらして押し、ばらばらに離す。動くのは高々 1 回で、押したキーのどれか。"""
    s = Sim(seed, lambda a: OLD); r = random.Random(seed); s.switch(write=True); n = 0; hit = Counter()
    for _ in range(12):
        m = Model(s); s.watch, s.log = ACT, []
        ks = r.sample([*range(20)], r.choice((2, 3))); held = set()
        for k in ks: s.bounce(set(held), held | {k}); held.add(k); s.go(r.randint(0, 25_000_000))
        s.go(r.randint(0, 40_000_000))
        for k in r.sample(ks, len(ks)): s.bounce(set(held), held - {k}); held.discard(k); s.go(r.randint(0, 25_000_000))
        s.go(25_000_000); ok = done(s); n += 1
        acts = sum(x == (1 if net == "LDCK" else 0) for _, net, x in s.log); hit[acts] += 1
        good = not m.diff(s)
        for k in ks if acts else ():
            m2 = Model.__new__(Model); m2.la, m2.ld, m2.mem = m.la, m.ld, dict(m.mem); m2.key(k, True); good |= not m2.diff(s)
        if not ok or acts > 1 or not good: return n, ("同時押し", seed, ks, acts, s.v["ERR"]), s
    return n, None, s


def race(seed):
    """WI と、RUN・READ/WRITE の切替を、ばらばらの時刻に重ねる。書いている間に実行が始まらないこと。"""
    s = Sim(seed, lambda a: OLD); r = random.Random(seed); n = wrote = 0
    for _ in range(8):
        s.switch(run=False, write=True); done(s); s.go(5_000_000)
        m = Model(s); s.watch, s.log = {"LOCK"}, []
        todo = sorted([(r.randint(0, 60_000_000), "wi"), (r.randint(0, 90_000_000), "run"), (r.randint(0, 90_000_000), "read")])
        t = 0
        for at, what in todo:
            s.go(at - t); t = at
            if what == "wi": s.set_keys({WI})
            elif what == "run":
                for _ in range(r.randint(0, 4)): s.put("RUN_K", 0, "ext"); s.go(r.randint(1, 90) * 1000); s.put("RUN_K", 1, "ext"); s.go(r.randint(1, 90) * 1000)
                s.put("RUN_K", 0, "ext")
            else: s.put("WR_K", 1, "ext"); s.go(300_000); s.put("RD_K", 0, "ext")
        s.go(150_000_000); n += 1
        if any(x for _, _, x in s.log): m.key(WI, True); wrote += 1
        s.set_keys(set()); s.go(30_000_000)
        ran = s.v["RUN_SW"] and s.run
        if m.diff(s) or s.bad or not ran or s.v["ERR"]: return n, ("実行と書込みの競合", seed, m.diff(s)[:3], s.bad[:2], ran, s.v["ERR"]), s
        s.put("RUN_K", 1, "ext"); s.go(1_000_000)
        if s.v["RUN_SW"]: return n, ("STOP が効かない", seed), s
    s.wrote = wrote
    return n, None, s


def stuck(job):
    """1 本を固定して 1 語を書く。表示されている番地と入力語が正。job の 4 つめは遅れの乱数の種（省くと 7）。"""
    net, x, at, *seed = job
    s = Sim(seed[0] if seed else 7, lambda a: OLD); s.load(0x35, 0xA55A); s.switch(write=True)
    if at is None: s.fault(net, x); s.go(20_000_000)
    la, ld = s.num("LA", 8), s.num("LD", 16)
    s.set_keys({WI}); s.go(25_000_000 if at is None else at)
    if at is not None: s.fault(net, x)
    s.go(140_000_000); s.set_keys(set()); s.go(20_000_000)
    want = {a: OLD for a in range(256)}; want[0] = 0xF800 | la; want[la] = ld
    got = {a: s.word(a) for a in range(256)}
    halt = got[0] >> 11 == 31
    other = any(got[a] != OLD for a in range(1, 256) if a != la)
    if got == want: k = "正しく書けた"
    elif all(v == OLD for v in got.values()): k = "何も書かない"
    else: k = ("語は書けた" if got[la] == ld else "語が違う") + ("、00 は HLT で止まる" if halt else "、00 が HLT でない")
    if other: k += "、別の番地も壊れた"
    if s.v["ERR"]: k += "、異常の印あり"
    elif s.v["LOCK"]: k += "、書込み中のまま"
    elif got != want and s.num("LA", 8) == (la + 1) & 255: k = "誤ったまま次へ進む（" + k + "）"
    return k, job


if __name__ == "__main__":
    n = next((int(a) for a in sys.argv[1:] if a.isdigit()), 12)
    fail = 0
    with Pool(3) as pool:
        if "fault" not in sys.argv:
            for name, f in (("1 個ずつ押す", keys), ("同時押し", chord), ("RUN・READ と WI の競合", race)):
                got = pool.map(f, range(1, n + 1)); bad = [b for _, b, _ in got if b]; fail += len(bad)
                ss = [s for _, _, s in got]
                print(f"{name}: {sum(k for k, _, _ in got)} 回、外れ {len(bad)}。FF の前後の余り {min(s.setup for s in ss)}・{min(s.hold for s in ss)} ns、"
                      f"書込みの前後 {min(s.we_margin for s in ss)} ns、線のぶつかり 最長 {max([0, *(x for s in ss for x in s.fight.values())])} ns")
                if f is race: print(f"   うち書込みになった {sum(getattr(s, 'wrote', 0) for s in ss)} 回")
                for b in bad: print("  ", b)
        else:
            nets = sorted({x for c in CARD["components"] if "part" in c for x in c["pins"].values()} - {"VCC", "GND", "NC", "XI", "XO"})
            late = [a for a in ("RUNQ", "RUNX", "UOE_n") if a in nets]; nets = [a for a in nets if a not in late] + late   # 後から足した線は末尾。前からある線の「途中から」の時刻を変えないため
            seeds = [int(a) for a in sys.argv[1:] if a.isdigit()] or [7]     # fault の後ろに種を並べると、その数だけ回す（1 つ約 7 分）
            r = random.Random(1); mid = [r.randint(1, 120) * 1_000_000 for _ in range(2 * len(nets))]
            quiet = {}                                                    # 印が出ないまま誤った固着 → その種
            dump = next((a[5:] for a in sys.argv[1:] if a.startswith("dump=")), None); kept = {}   # dump=ファイル: 固着ごとの結果を JSON に書く（配線を変える前後の突き合わせ用）
            for seed in seeds:
                for title, jobs in (("始めから固定", [(a, x, None, seed) for a in nets for x in (0, 1)]), ("途中から固定", [(a, x, mid[2 * i + x], seed) for i, a in enumerate(nets) for x in (0, 1)])):
                    tally = {}
                    for k, j in pool.imap_unordered(stuck, jobs, chunksize=4): tally.setdefault(k, []).append(j); kept[f"{seed} {title[:4]} {j[0]}={j[1]}"] = k
                    print(f"{title}: {len(jobs)} 通り" + (f"（種 {seed}）" if seeds != [7] else ""))
                    for k, v in sorted(tally.items()):
                        marked = any(w in k for w in ("異常の印", "書込み中", "正しく", "何も書かない"))
                        names = " ".join(f"{a}={x}" for a, x, *_ in sorted(v))
                        print(f"  {k}: {len(v)}" + ("" if marked else f" [{names}]"))
                        if not marked:
                            for a, x, *_ in v: quiet.setdefault((title[:4], a, x), []).append(seed)
            if dump: Path(dump).write_text(json.dumps(kept, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
            if len(seeds) > 1:
                print(f"印が出ないまま誤った固着（種 {seeds} のどれかで）: {len(quiet)} 通り")
                for (t, a, x), ss in sorted(quiet.items()): print(f"  {t} {a}={x}: {len(ss)}/{len(seeds)}" + ("" if len(ss) == len(seeds) else f"（種 {sorted(ss)}）"))
    raise SystemExit(bool(fail))
