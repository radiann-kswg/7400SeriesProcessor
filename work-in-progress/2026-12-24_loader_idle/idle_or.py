"""ローダ（EEPROM の案）の 541 の許可に、別の IC の OR と待機中の見張りを重ねて動かす（机上の模型。審査前）。

    python3 -B idle_or.py            正常な操作、線 1 本の L 固着、2 本の L 固着、時刻の余り（4 並列。形 1 つに約 4 分）
    python3 -B idle_or.py fault      全部の線の固着（始めから・途中から）を、足す前と足した後で比べる（形 1 つに約 7 分）
    python3 -B idle_or.py more       印が出た後の RUN、U38 の出力が全部 L・全部 H、待機中の短いひげ（約 1 分）
    python3 -B idle_or.py gate ff suites fixed=2      正常な操作だけを、足した IC の遅れを 2 ns（か 60 ns）に固定して

../2026-12-23_loader/ の card.json・sim_loader.py・check_loader.py は書き換えない。読み込んだ配線の写しに部品を足して、同じ模型で動かす。
形は 8 つ。
    元     足す前（比べる相手）
    or     U38（74x32。U30 とは別の IC）で BUF_SAFE_n = LOE_n OR LBUF_n を作り、541 の 6 個の許可（LBUF_n をつないでいた側）へ配る
    gate   or に、見張りを足す。U39（74x21）で 6 本の許可の線の AND、U38 の 2 つめの OR で ALM_n = LOCK OR（6 本とも H）。ALM_n は異常の記憶 U22 のプリセット（10 番）へ
    stop   Codex の比較の形（2026-12-24 15:44）。U38 の 3 回路で WSAFE_n = LOCK_n OR RUN OR LOE_n と BUF_SAFE_n = WSAFE_n OR LBUF_n を作る。WSAFE_n は書込みの合図 PWE_n を作る U25 の許可（1 番）へ、BUF_SAFE_n は 541 の許可へ
    watch  stop に、見張りを足す。U39（74x21）で 7 本の許可の線の AND、U38 の残りの OR で ALM_n = LOCK OR（7 本とも H）。ALM_n は U22 のプリセット（10 番）へ
    stopx・watchx  stop・watch の U38 の 2 番を、本体から来る RUN でなく RUNX（U30.6 = RUN OR RUNQ）から取った形（本体の出力につながる入力を増やさない）
    ff     or に、見張りを足す。U39（74x30）で「どれかが L」、U40（74x74 の片方）が周の終わり（UPD）ごとに取り込む。書込み中（LOCK）は消去。Q_n を U22 の 10 番へ
足した IC の足の番号は模型の中の割り当てで、照合済みの端子表から取ったものではない（配線に入れるときに照合する）。
元の IC の遅れは、同じ種なら足す前と同じ値になるようにしてある（足した IC の遅れは別の乱数。fixed で 2 ns・60 ns に固定できる）。
"""
import copy, random, sys, types
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "2026-12-23_loader"))
import sim_loader                       # noqa: E402
import check_loader as CL               # noqa: E402
from check_loader import OLD, WI, Sim   # noqa: E402

BASE = copy.deepcopy(sim_loader.CARD["components"])
LINES = ("LOE_n", "LBUF_n", "WOE_n", "MOE_n", "UOE_n", "BUF_SAFE_n", "WSAFE_n")
MOVED = (("U19", 19), ("U20", 19), ("U33", 19), ("U34", 19), ("U31", 1), ("U32", 1))     # LBUF_n をつないでいた許可の足
FORMS = ("元", "or", "gate", "ff", "stop", "watch", "stopx", "watchx")
_logic = sim_loader.logic


def logic(part, g, q, up):
    if part == "74x21": return {6: g(1) & g(2) & g(4) & g(5), 8: g(9) & g(10) & g(12) & g(13)}
    if part == "74x30": return {8: 1 - (g(1) & g(2) & g(3) & g(4) & g(5) & g(6) & g(11) & g(12))}
    return _logic(part, g, q, up)


class Rnd:
    """Sim の乱数。元の IC の分は足す前と同じ順で同じ値を引き、足した IC の分は別の乱数から引く。"""
    def __init__(s, seed, plan, fixed):
        s.a, s.b, s.plan, s.fixed = random.Random(seed), random.Random(seed ^ 0x5A5A), [list(p) for p in plan], fixed

    def pick(s):
        while s.plan and not s.plan[0][1]: s.plan.pop(0)
        if not s.plan: return s.a
        s.plan[0][1] -= 1
        return s.a if s.plan[0][0] == "a" else s.b

    def getrandbits(s, n): return s.pick().getrandbits(n)

    def randint(s, lo, hi):
        r = s.pick()
        return s.fixed if r is s.b and s.fixed and (lo, hi) == (2, 60) else r.randint(lo, hi)


def pins(n, **used):
    return {str(k): "NC" for k in range(1, n + 1)} | {str(n // 2): "GND", str(n): "VCC"} | {k[1:]: v for k, v in used.items()}


def set_form(form, fixed=None):
    """配線の写しを作り直す。Pool を作る前に呼ぶ。"""
    comp = copy.deepcopy(BASE); new = []; run = "RUNX" if form.endswith("x") else "RUN"; form = form.removesuffix("x")
    if form != "元":
        for c in comp:
            for r, k in MOVED:
                if c.get("ref") == r: assert c["pins"][str(k)] == "LBUF_n"; c["pins"][str(k)] = "BUF_SAFE_n"
        u38 = dict(p1="LOE_n", p2="LBUF_n", p3="BUF_SAFE_n", p4="GND", p5="GND", p9="GND", p10="GND", p12="GND", p13="GND")
        if form in ("stop", "watch"):
            for c in comp:
                if c.get("ref") == "U25": assert c["pins"]["1"] == "LOE_n"; c["pins"]["1"] = "WSAFE_n"
            u38 = dict(p1="LOCK_n", p2=run, p3="HOLD_A", p4="HOLD_A", p5="LOE_n", p6="WSAFE_n", p9="WSAFE_n", p10="LBUF_n", p8="BUF_SAFE_n", p12="GND", p13="GND")
        if form == "watch":
            u38 |= dict(p12="LOCK", p13="ALLH", p11="ALM_n")
            new.append({"ref": "U39", "part": "74x21", "pins": pins(14, p1="LOE_n", p2="LBUF_n", p4="WOE_n", p5="MOE_n", p6="ALLH_A", p9="UOE_n", p10="BUF_SAFE_n", p12="ALLH_A", p13="WSAFE_n", p8="ALLH")})
        if form == "gate":
            u38 |= dict(p4="LOCK", p5="ALLH", p6="ALM_n")
            new.append({"ref": "U39", "part": "74x21", "pins": pins(14, p1="LOE_n", p2="LBUF_n", p4="WOE_n", p5="MOE_n", p6="ALLH_A", p9="UOE_n", p10="BUF_SAFE_n", p12="ALLH_A", p13="VCC", p8="ALLH")})
        if form == "ff":
            new.append({"ref": "U39", "part": "74x30", "pins": pins(14, p1="LOE_n", p2="LBUF_n", p3="WOE_n", p4="MOE_n", p5="UOE_n", p6="BUF_SAFE_n", p11="VCC", p12="VCC", p8="ANYL")})
            new.append({"ref": "U40", "part": "74x74", "pins": pins(14, p1="LOCK_n", p2="ANYL", p3="UPD", p4="VCC", p6="ALM_n", p10="VCC", p11="GND", p12="GND", p13="VCC")})
        new.insert(0, {"ref": "U38", "part": "74x32", "pins": pins(14, **u38)})
        if form in ("gate", "ff", "watch"):
            for c in comp:
                if c.get("ref") == "U22": assert c["pins"]["10"] == "VCC"; c["pins"]["10"] = "ALM_n"
    sim_loader.CARD["components"] = comp + new
    nb, icb = sum(len(c["pins"]) for c in comp if "part" in c), sum("part" in c for c in comp)
    k, icn = sum(len(c["pins"]) for c in new), len(new)
    plan = (("a", nb), ("b", k), ("a", 8 * icb), ("b", 8 * icn), ("a", nb), ("b", k))
    sim_loader.random = types.SimpleNamespace(Random=lambda seed: Rnd(seed, plan, fixed))
    sim_loader.logic = logic
    return icb + icn


def tally(s):
    """PD のぶつかり: 合計がいちばん長い線の ms、合計 1 ms 以上の PD の本数。続いているぶつかりも数える。"""
    tot = dict(s.clash)
    for n, t in s.bump.items(): tot[n] = tot.get(n, 0) + s.t - t
    pd = [v for n, v in tot.items() if n.startswith("PD")]
    return max([0, *pd]) / 1e6, sum(v >= 1_000_000 for v in pd)


def clear(s):
    s.fight.clear(); s.clash.clear()
    for n in s.bump: s.bump[n] = s.t


def suite(job):
    """check_loader の正常な操作の試験を 1 種ぶん。異常の印が出ていたら外れに数える。"""
    name, seed = job
    n, bad, s = getattr(CL, name)(seed)
    return name, n, bad or (("異常の印", seed) if s.v["ERR"] else None), s.setup, s.hold, s.we_margin, max([0, *s.fight.values()]), getattr(s, "wrote", 0)


def word(s):
    """WI を 1 回押して、記憶がどうなったか。"""
    la, ld = s.num("LA", 8), s.num("LD", 16)
    before = {a: s.word(a) for a in range(256)}
    s.set_keys({WI}); s.go(165_000_000); s.set_keys(set()); s.go(20_000_000)
    want = dict(before); want[0] = 0xF800 | la; want[la] = ld
    got = {a: s.word(a) for a in range(256)}
    return "正しく書けた" if got == want else "何も書かない" if got == before else "誤って書いた"


def stuck(job):
    """待機中に、線を L に固定する（1 本か 2 本。2 本めは gap ns 後）。異常の印までの時間、最後の固定から 200 ms のぶつかり、そのあとの 1 語。"""
    names, mode, seed, gap = job
    s = Sim(seed, lambda a: OLD); s.load(0x35, 0xA55A); s.switch(write=mode != "実行中")      # 実行は READ の位置でしか始まらない
    if mode == "実行中": s.switch(run=1); assert s.v["RUN_SW"] and s.run, "実行が始まっていない"
    s.go(random.Random(f"{names}{mode}{seed}").randint(0, 8_000_000))        # 走査のどこで起きるかを振る
    clear(s); t0 = s.t; err = [None, None]
    for i, n in enumerate(names):
        if i: s.go(max(0, t0 + gap - s.t))                                  # 2 本めは、1 本めのちょうど gap 後
        s.fault(n, 0); t1 = s.t
        for _ in range(400):                                                # 20 ms まで 50 us 刻みで見る
            if s.v["ERR"] or (i + 1 < len(names) and s.t - t1 >= gap): break
            s.go(50_000)
        err[i] = (s.t - t1) / 1e6 if s.v["ERR"] else None
    first = tally(s)                                                        # 最後の固定から、印が出るまで（出なければ 20 ms）
    s.go(max(0, t1 + 200_000_000 - s.t)); idle = tally(s)                   # 最後の固定から 200 ms
    broke = sum(s.word(a) != OLD for a in range(256))
    out = dict(names=names, mode=mode, seed=seed, gap=gap, err=err, first=first, idle=idle, broke=broke, run=int(s.v["RUN_SW"]))
    if mode == "書込みの位置": clear(s); out["word"] = word(s); out["err2"] = s.v["ERR"]; out["wclash"] = tally(s)
    return out


def timing(seed):
    """正常な書込みの前後で、許可の線と LOCK・UPD の時刻の余り（ns）。"""
    s = Sim(seed, lambda a: OLD); s.switch(write=True); r = random.Random(seed)
    s.watch, s.log = {*LINES, "LOCK", "UPD", "ALM_n", "ANYL"}, []
    for _ in range(4):
        s.go(r.randint(0, 9_000_000)); s.press(WI); CL.done(s)
    low, lock, out = set(), 0, dict(pre=10**9, post=10**9, upd=10**9, idle_low=0, words=0, err=s.v["ERR"])
    t_lock = t_line = None
    for t, n, x in s.log:
        if n == "LOCK":
            lock = x
            if x: t_lock = t; out["words"] += 1
            else:
                t_lock = t
                if t_line is not None: out["post"] = min(out["post"], t - t_line)
        elif n in LINES:
            (low.discard if x else low.add)(n); t_line = t
            if not x and lock: out["pre"] = min(out["pre"], t - t_lock)
            if not x and not lock: out["idle_low"] += 1
        elif n == "UPD" and x and not lock and t_lock is not None: out["upd"] = min(out["upd"], t - t_lock)
    return out


def more(form):
    """見張りの形ごとの補足: 印が出た後の RUN、U38 の出力が全部 L・全部 H、待機中の短いひげ。"""
    out = []
    s = Sim(7, lambda a: OLD); s.load(0x35, 0xA55A); s.switch(write=False); s.fault("WOE_n", 0); s.go(20_000_000)
    e = s.v["ERR"]; s.switch(run=1); s.go(5_000_000)
    out.append(f"- READ の位置で WOE_n を L に固定して 20 ms 後: 異常の印 {e}。そこで RUN のスイッチを入れると RUN_SW {s.v['RUN_SW']}（1 なら実行が始まる）")
    s = Sim(7, lambda a: OLD); s.load(0x35, 0xA55A); s.switch(write=False); s.fault("LBUF_n", 0); s.go(20_000_000)
    e = s.v["ERR"]; s.switch(run=1); s.go(5_000_000)
    out.append(f"- READ の位置で LBUF_n を L に固定して 20 ms 後: 異常の印 {e}。そこで RUN のスイッチを入れると RUN_SW {s.v['RUN_SW']}")
    outs = [a for a in ("BUF_SAFE_n", "ALM_n") if a in s.v]
    for x in (0, 1):
        s = Sim(7, lambda a: OLD); s.load(0x35, 0xA55A); s.switch(write=True)
        for a in outs: s.fault(a, x)
        s.go(20_000_000); e = s.v["ERR"]; clear(s); w = word(s)
        out.append(f"- U38 の出力（{'・'.join(outs)}）を全部 {'HL'[1 - x]} に固定: 20 ms 後の異常の印 {e}、そのあとの 1 語は「{w}」（印 {s.v['ERR']}、書込み中のまま {s.v['LOCK']}）")
    r = random.Random(1)
    for net in ("LBUF_n", "WOE_n"):
        hit = 0; s = Sim(7, lambda a: OLD); s.switch(write=True)
        for _ in range(200):
            s.go(r.randint(0, 9_000_000)); s.fault(net, 0); s.go(r.randint(100, 1000)); del s.stuck[net]; s.put(net, None, "fault"); s.go(100_000)
            if s.v["ERR"]: hit += 1; s = Sim(7, lambda a: OLD); s.switch(write=True)
        out.append(f"- 待機中の {net} に 0.1〜1 us の L のひげを 200 回: 異常の印が立ったのは {hit} 回")
    return out


def table(nets, seed=7):
    """check_loader の fault と同じ並び（始めから・途中から）。足した線は末尾に置き、前からある線の時刻を変えない。"""
    r = random.Random(1); mid = [r.randint(1, 120) * 1_000_000 for _ in range(2 * len(nets))]
    return [(a, x, None, seed) for a in nets for x in (0, 1)] + [(a, x, mid[2 * i + x], seed) for i, a in enumerate(nets) for x in (0, 1)]


def netlist():
    return sorted({x for c in sim_loader.CARD["components"] if "part" in c for x in c["pins"].values()} - {"VCC", "GND", "NC", "XI", "XO"})


if __name__ == "__main__":
    args = sys.argv[1:]
    fixed = next((int(a[6:]) for a in args if a.startswith("fixed=")), None)
    forms = [a for a in args if a in FORMS] or list(FORMS)
    seeds = range(1, 1 + next((int(a) for a in args if a.isdigit()), 12))
    fail = 0
    if "fault" in args:
        set_form("元"); base = netlist(); late = [a for a in ("RUNQ", "RUNX", "UOE_n") if a in base]; base = [a for a in base if a not in late] + late
        res = {}
        for form in forms:
            set_form(form, fixed); nets = base + [a for a in netlist() if a not in base]
            with Pool(4) as pool: res[form] = {(j[0], j[1], j[2] is None): k for k, j in pool.imap_unordered(CL.stuck, table(nets), chunksize=4)}
            quiet = sorted(f"{'始' if b else '途'} {a}={x}" for (a, x, b), k in res[form].items() if not any(w in k for w in ("異常の印", "書込み中", "正しく", "何も書かない")))
            print(f"## 形 {form}: 固着 {len(res[form])} 通り、印が出ないまま誤る {len(quiet)} 通り", flush=True)
            if form != "元":
                diff = sorted((f"{'始' if b else '途'} {a}={x}", res["元"][a, x, b], k) for (a, x, b), k in res[form].items() if (a, x, b) in res.get("元", {}) and res["元"][a, x, b] != k)
                print(f"足す前と結果が違う固着（前からある線）: {len(diff)} 通り")
                for d in diff: print(f"- {d[0]}: {d[1]} → {d[2]}")
                print("足した線の固着:")
                for (a, x, b), k in sorted(res[form].items()):
                    if a not in base: print(f"- {'始' if b else '途'} {a}={x}: {k}")
                if "元" in res: print("印が出ないまま誤る固着の増減: +" + "、".join(sorted(set(quiet) - old)) + " ／ −" + "、".join(sorted(old - set(quiet))))
            else: old = set(quiet)
        raise SystemExit(0)
    if "more" in args:
        for form in forms:
            set_form(form, fixed); print(f"\n## 形 {form}\n"); print("\n".join(more(form)), flush=True)
        raise SystemExit(0)
    for form in forms:
        n_ic = set_form(form, fixed)
        print(f"\n## 形 {form}（IC {n_ic} 個" + (f"、足した IC の遅れ {fixed} ns" if fixed and form != "元" else "") + "）\n", flush=True)
        with Pool(4) as pool:
            got = pool.map(suite, [(f, sd) for f in ("keys", "chord", "race") for sd in seeds])
            for f, title in (("keys", "1 個ずつ押す"), ("chord", "同時押し"), ("race", "RUN・READ と WI の競合")):
                g = [x for x in got if x[0] == f]; bad = [x[2] for x in g if x[2]]; fail += len(bad)
                print(f"- {title}: {sum(x[1] for x in g)} 回、外れ {len(bad)}。FF の前後の余り {min(x[3] for x in g)}・{min(x[4] for x in g)} ns、書込みの前後 {min(x[5] for x in g)} ns、線のぶつかり 最長 {max(x[6] for x in g)} ns"
                      + (f"、書込みになった {sum(x[7] for x in g)} 回" if f == "race" else ""))
                for b in bad: print("  -", b)
            tm = pool.map(timing, seeds); fail += sum(x["idle_low"] + x["err"] for x in tm)
            print(f"- 時刻の余り（書込み {sum(x['words'] for x in tm)} 回）: LOCK が立ってから許可の線が L になるまで 最短 {min(x['pre'] for x in tm) / 1000:.1f} us、許可の線が全部 H に戻ってから LOCK が下がるまで 最短 {min(x['post'] for x in tm) / 1e6:.2f} ms、"
                  f"LOCK が下がってから次の UPD の立上りまで 最短 {min(x['upd'] for x in tm) / 1000:.1f} us。LOCK が L の間に許可の線が L になった回数 {sum(x['idle_low'] for x in tm)}、異常の印 {sum(x['err'] for x in tm)}")
            if "suites" in args: continue
            lines = [a for a in LINES if a in netlist()]
            one = pool.map(stuck, [((a,), m, sd, 0) for a in lines for m in ("書込みの位置", "実行中") for sd in (7, 12, 3)])
            print("\n|L に固定した線|場面|異常の印まで（種 7・12・3。50 us 刻み）|200 ms の PD のぶつかり（合計の最長・1 ms 以上の本数）|記憶が変わった語|そのあとの 1 語|\n|---|---|---|---|---|---|")
            for a in lines:
                for m in ("書込みの位置", "実行中"):
                    g = [x for x in one if x["names"] == (a,) and x["mode"] == m]
                    e = "・".join("出ない" if x["err"][0] is None else f"{x['err'][0]:.2f} ms" for x in g)
                    w = "・".join(f"{x['word']}（印 {x['err2']}）" for x in g) if m == "書込みの位置" else "—"
                    print(f"|{a}|{m}|{e}|{max(x['idle'][0] for x in g):.1f} ms・{max(x['idle'][1] for x in g)} 本|{max(x['broke'] for x in g)}|{w}|")
            firsts = ("WOE_n", "MOE_n", "UOE_n", "LOE_n"); seconds = [a for a in ("LBUF_n", "BUF_SAFE_n") if a in lines]
            two = pool.map(stuck, [((a, b), m, 7, gap) for a in firsts for b in seconds for m in ("書込みの位置", "実行中") for gap in (0, 1_000_000, 50_000_000)])
            two += pool.map(stuck, [((b, a), "書込みの位置", 7, 1_000_000) for a in firsts for b in seconds])
            print("\n|L に固定した 2 本（左が先）|場面|間隔|1 本めの印|2 本めから印まで|2 本めから、印が出るまで（出なければ 20 ms）のぶつかり|2 本めから 200 ms のぶつかり（合計の最長・1 ms 以上の本数）|記憶が変わった語|そのあとの 1 語|\n|---|---|---|---|---|---|---|---|---|")
            for x in two:
                e = ["—" if v is None else f"{v:.2f} ms" for v in x["err"]]
                w = f"{x['word']}（印 {x['err2']}、ぶつかり {x['wclash'][0]:.1f} ms）" if "word" in x else "—"
                print(f"|{x['names'][0]}・{x['names'][1]}|{x['mode']}|{x['gap'] / 1e6:g} ms|{e[0]}|{e[1]}|{x['first'][0]:.2f} ms|{x['idle'][0]:.1f} ms・{x['idle'][1]} 本|{x['broke']}|{w}|")
    print(f"\n外れ {fail}")
    raise SystemExit(bool(fail))
