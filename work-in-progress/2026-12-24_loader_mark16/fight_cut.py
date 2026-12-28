"""82 個の形で、IC どうしの出力のぶつかりが続く二重故障を洗い出し、続かないように切る配線を比べる（机上の模型。審査前、採用していない）。

    python3 -B fight_cut.py good [形 …]          正常な 2 語（語 4 × 種 3）と、正常なときのぶつかりの最長、片側が書けない語
    python3 -B fight_cut.py sweep 形 [種]        二重故障の一巡（4 並列）。1 つ目 = FIRST の線か IC、2 つ目 = 制御の線 1 本の L・H と、IC 1 個の全出力の L・H
    python3 -B fight_cut.py alarm 形 [種]        故障 1 つ（制御の線・IC の全部）で、異常の印が出た後の PD の持ち主
    python3 -B fight_cut.py one 形 stuck|open|all FILE   故障 1 つの一巡（guard.py の同じ名前の試験と同じ故障・時刻・見方）。FILE（jsonl）へ足し、続きから走れる
    python3 -B fight_cut.py diff FILE1 FILE2     one の 2 つの結果で、同じ故障の結果が変わったものだけを並べる

形:
    82    guard.py の 82 個の形のまま
    m     個別の停止のうち MOE2_n の 1 回路を、S3 から X2（74x32）の空きへ移す。U19 と N1 の許可が別の IC から出る（IC 0 増）
    mr    m ＋ 異常の印で LOE_n を L にし、記憶に PD を離させる（IC 0 増。反転だけに使っていた X1 の 3 つ目の 74x10 で LOEW_n・REC_n・ERR_n をまとめ、反転 2 つは X3 の空きへ）
    mrs   mr ＋ 異常の印で実行も止める（IC 0 増。M12 の空いた AND に RUNREQ と ERR_n を入れ、U14 の 2 番へ）
    mrsb  mrs ＋ 異常の印で、ローダの出力（BUF_SAFE_n）と、写しから RQ への出力（M7・M8 の 1 番）も切る（IC 0 増）。印の後は PD も RQ も誰も出さない
    mrsb1 mrsb ＋ 実行を止める印を、2 つ目の印（ERRX = ERR OR KEEP の反転）に替える。反転は X3 の空き 13 → 12 番（IC 0 増）
    mrsb4 mrsb ＋ 実行を止める印を、S2 とは別に作った ERR OR KEEP の反転に替える（X2 の空き 12・13 → 11 番、X3 の空き 13 → 12 番。IC 0 増）
    mrsb5 mrsb ＋ KEEP の反転を、U22 の印とは別の門で実行に効かせる（IC 0 増）。X2 の空きで RUN_K OR KEEP_n、X3 の空きで反転して RUNK を作り、U13 の 4・9 番へ RUNREQ の代わりに入れる。U14 の 2 番は RUNREQ と ERR_n のまま
    mc    m ＋ PD の切離し Z1・Z2 74x541。BUSY_n と LBUF_n が両方 L の間だけ PD へ出す（IC 2 増）
mr・mrs は異常の印の後の PD、mrsb は PD と RQ、mc は切り替えの間の PD を、誰も出さない（模型では H と置く）。PD には pmem の RN4・RN5（47 kΩ、VCC へ引上げ）が既にあるので、足す抵抗は mrsb の RQ の 16 本。82・m は要らない。
「続く」は、故障から 10 ms 後の 6 ms の間にもぶつかっていること。続いていれば、さらに 230 ms（1 語の時間切れ N17 の約 234 ms を過ぎるまで）進めて同じ見方をする。
"""
import re, sys
from collections import Counter, defaultdict
from copy import deepcopy
from multiprocessing import Pool
import guard as G
import shut as V
from joint import MS, WI

R, H = V.R, V.H; LA, WORD, OLD = 0x35, 0xA55A, 0x2F00
FORMS = {"82": 82, "m": 82, "mr": 82, "mrs": 82, "mrsb": 82, "mrsb1": 82, "mrsb4": 82, "mrsb5": 82, "mc": 84}
SRC = ("U19", "U20", "U31", "U32", "U33", "U34", "N1")
BUS = re.compile(r"(PDI?|RQ)\d+$"); DATA = re.compile(r"(PDI?|RQ|CQ|LD|WC|AC|ND|LC|LA|K|COL|ROW)\d+(_n)?$")
FIRST = ("BUF_SAFE_n", "BUSY_n", "LBUF_n", "TOFF", "@U38", "@S1", "@S2", "@S3", "@X2", "@M9")
WHEN = ("待機中", "実行中", 30, 100); LATE = 230


def wire(form, was):
    def more(part):
        new = was(part); by = {n[0]: n[3] for n in new}
        def put(ref, k, a, b): d, p = (by[ref], "p") if ref in by else (part[ref]["pins"], ""); assert d.get(f"{p}{k}", "NC") == a, (ref, k, d.get(f"{p}{k}")); d[f"{p}{k}"] = b
        if "m" in form:
            put("X2", 9, "GND", "MOE2_n"); put("X2", 10, "GND", "BUSY_n"); put("X2", 8, "NC", "S_MOE2_n"); put("S3", 4, "MOE2_n", "GND"); put("S3", 5, "BUSY_n", "GND"); put("S3", 6, "S_MOE2_n", "NC")
        if "r" in form:                                 # LOE_n = NOT(NAND(LOEW_n, REC_n, ERR_n))。停止の IC（S1〜S3・X2）の全出力 L と一緒に失われないように、別の IC で作る
            for k, a in ((9, "LOEW_n"), (10, "REC_n"), (11, "ERR_n")): put("X1", k, "NOKZ", a)
            put("X1", 8, "OKZ2", "LOEX"); put("X3", 9, "GND", "NOKZ"); put("X3", 8, "NC", "OKZ2"); put("X3", 11, "GND", "LOEX"); put("X3", 10, "NC", "LOE_n")
            put("M12", 1, "LOEW_n", "RUNREQ" if "s" in form else "GND"); put("M12", 2, "REC_n", "ERR_n" if "s" in form else "GND"); put("M12", 3, "LOE_n", "RUNOK" if "s" in form else "NC")
        if "s" in form: put("U14", 2, "RUNREQ", "RUNOK")
        if "b" in form:                                 # 異常の印で、ローダの出力も全部切る。U38 の 1 回路（ALM_n = LOCK OR ALLH）を S3 の空きへ移し、空いた回路で LBUF_n と ERR をまとめる。U38 は BUF_SAFE_n を作る IC なので、出力の許可を作る IC（U30・N5・停止の IC）と一緒には失われない
            put("S3", 4, "GND", "LOCK"); put("S3", 5, "GND", "ALLH"); put("S3", 6, "NC", "ALM_n")
            for k, a, b in ((12, "LOCK", "LBUF_n"), (13, "ALLH", "ERR"), (11, "ALM_n", "LBX")): put("U38", k, a, b)
            put("U38", 10, "LBUF_n", "LBX"); put("M7", 1, "GND", "ERR"); put("M8", 1, "GND", "ERR")
        if form[-1] == "4": put("X2", 12, "GND", "ERR"); put("X2", 13, "GND", "KEEP_n"); put("X2", 11, "NC", "ERRY"); put("X3", 13, "GND", "ERRY"); put("X3", 12, "NC", "ERRY_n"); put("M12", 2, "ERR_n", "ERRY_n")
        if form[-1] == "5": put("X2", 12, "GND", "RUN_K"); put("X2", 13, "GND", "KEEP_n"); put("X2", 11, "NC", "RUNK_n"); put("X3", 13, "GND", "RUNK_n"); put("X3", 12, "NC", "RUNK"); put("U13", 4, "RUNREQ", "RUNK"); put("U13", 9, "RUNREQ", "RUNK")
        if form[-1] == "1":                           # 2 つ目の印でも止める（設計側〈Codex〉の 2026-12-28 15:57 の反例: 実行中の KEEP_n の H 固着で、灯はつくが実行が止まらない）
            put("X3", 13, "GND", "ERRX"); put("X3", 12, "NC", "ERRX_n"); put("M12", 2, "ERR_n", "ERRX_n")
        if "c" in form:
            for r in SRC:
                for k in range(11, 19): d, p = (by[r], "p") if r in by else (part[r]["pins"], ""); assert d[f"{p}{k}"].startswith("PD"); d[f"{p}{k}"] = "PDI" + d[f"{p}{k}"][2:]
            new += [(f"Z{h + 1}", "74x541", 20, dict(p1="BUSY_n", p19="LBUF_n") | {f"p{i + 2}": f"PDI{8 * h + i}" for i in range(8)} | {f"p{18 - i}": f"PD{8 * h + i}" for i in range(8)}) for h in (0, 1)]
        return new
    return more


def init(form):
    G.init("82")
    if form != "82": n = R.SET(R.L.BASE, wire(form, G.wire("82", V.swap("79", V.K.wire(), 1)))) + 2; assert n == FORMS[form], n


def boot(form, seed, when, word=WORD, old=OLD):
    init(form); s = G.S(seed, lambda a: old); s.load(LA, word); s.switch(write=when != "実行中")
    if when == "実行中": s.switch(run=1); assert s.v["RUN"] == 1
    if isinstance(when, int): s.set_keys({WI}); s.go(when * MS)
    assert not H.lamp(s); return s


def outs(s, r):
    part, pin = s.ics[r]; k = R.K.logic(part, lambda n: s.v[pin[n]], list(s.q[r]), ()); return sorted({pin[x] for x in k} - {"NC", "OSC"})


def expand(s, what):
    """線の名前か @IC を、(線, 値) の並びへ。値は末尾の =0/=1（無ければ 0）。PD・RQ そのものは除く。"""
    name, _, x = what.partition("="); x = int(x or 0)
    return [(n, x) for n in (outs(s, name[1:]) if name[0] == "@" else [name]) if not BUS.match(n)]


def kinds(s, nets):
    """続いているぶつかりの相手。"""
    c = Counter()
    for a in nets:
        who = {w for w, x in s.drv[a].items() if x is not None}; bus = re.sub(r"\d+", "", a)
        c["PD: 記憶とローダ" if "mem" in who else "PD: ローダどうし" if bus == "PD" else "PDI: ローダどうし" if bus == "PDI" else "RQ: 記録と写し"] += 1
    return tuple(sorted(c.items()))


def drain(s, acc):
    """線ごとに、ぶつかっていた時間（ns）を acc へ足し、数え直しにする。"""
    got = {a: s.clash.get(a, 0) + (s.t - s.bump[a] if a in s.bump else 0) for a in {*s.clash, *s.bump} if BUS.match(a)}
    s.clash.clear(); s.bump = {a: s.t for a in s.bump}
    for a, x in got.items(): acc[a] += x
    return [a for a, x in got.items() if x > 2_000]
def probe(s, acc, wait):
    """wait 待ち、次の 6 ms にぶつかっていた線。"""
    s.go(wait * MS); drain(s, acc); s.go(6 * MS); return drain(s, acc)


def sweep_one(job, late=False):
    form, seed, when, a, b = job; key = (form, seed, when); s = CACHE.get(key)
    if s is None: CACHE.clear(); s = CACHE[key] = boot(form, seed, when)
    s = deepcopy(s)
    for n, x in {**dict(expand(s, a)), **dict(expand(s, b) if b else [])}.items(): s.fault(n, x)
    acc = Counter(); s.clash.clear(); s.bump = {a: s.t for a in s.bump}; nets = probe(s, acc, 10)
    if nets or late: nets = probe(s, acc, LATE)                 # 書込み中は、印が出るのが 1 語の終わりか、時間切れ（N17。約 234 ms）になる
    return job, kinds(s, nets), max(acc.values(), default=0), H.lamp(s), s.v["ERR"]


CACHE = {}


def second(s):
    n = sorted({n for _, p in s.ics.values() for n in p.values()} - {"VCC", "GND", "NC", "OSC", "XI", "XO"}); n = [x for x in n if not DATA.match(x)]
    return [f"{x}={v}" for x in n for v in (0, 1)] + [f"@{r}={v}" for r in s.ics for v in (0, 1)]


def show(got):
    by = defaultdict(lambda: defaultdict(set)); lamp = Counter()
    for (f, seed, when, a, b), k, first, e, _ in got:
        if k: by[a, tuple(x for x, _ in k)][str(when)].add(b); lamp[bool(e)] += 1
    print(f"続く組 {sum(lamp.values())}/{len(got)}（印あり {lamp[True]}、印なし {lamp[False]}）")
    for (a, k), w in sorted(by.items(), key=str): print(f"- {a} × ［{'、'.join(k)}］: " + "｜".join(f"{t}: {' '.join(sorted(b))}" for t, b in w.items()))
    top = sorted(got, key=lambda r: -r[2] if not r[1] else 1)[:5]; print("止まった組のうち、故障の後のぶつかりの合計が長いもの: " + "、".join(f"{r[2] / 1e6:.1f} ms（{r[0][2]}、{r[0][3]} × {r[0][4]}）" for r in top))
    for e in (0, 1): x = [r for r in got if r[1] and bool(r[3]) == bool(e)]; print("印なしで続く:" if not e else "", sorted({(r[0][2], r[0][3], r[0][4]) for r in x}, key=str)[:40] if not e else "")


def good(job):
    form, seed, word, old = job; s = boot(form, seed, "待機中", word, old); s.fight.clear(); V.WAIT = G.WAIT; V.press(s); V.press(s)
    return form, [s.word(LA), s.word(LA + 1)] == [word] * 2 and s.num("LC", 8) == LA + 2 and not H.lamp(s), max([x for a, x in s.fight.items() if BUS.match(a)] + [0]), max([x for a, x in s.fight.items() if a.startswith("PD") and not a.startswith("PDI")] + [0])


def one_jobs(what):
    if what == "stuck": return [list(j) for j in R.I.table(R.I.netlist())]
    if what == "all": return [[r, k, x, a, b, 1] for r, k in G.pins() for x in (0, 1) for a, b in ((12, 38), (71, 111))]
    rnd = G.P.random.Random(1); return [[r, k, x, at, 7] for r, k in G.pins() for x in (1, 0) for at in (None, rnd.randint(14, 120) * MS)]
def one(job):
    what, j = job; k = {"stuck": V.Q.stuck, "open": G.P.one, "all": G.back}[what](tuple(j)); return j, (k[1][0] if what == "all" else k[0])


if __name__ == "__main__":
    mode, args = sys.argv[1], sys.argv[2:]
    if mode in ("one", "diff"): import json; from pathlib import Path; load = lambda f: {tuple(j): k for j, k in map(json.loads, Path(f).read_text(encoding="utf-8").splitlines())} if Path(f).exists() else {}
    if mode == "one":
        form, what, f = args; init(form); jobs = one_jobs(what); got = load(f)
        with Pool(4, init, (form,)) as p, open(f, "a", encoding="utf-8") as g:
            for j, k in p.imap_unordered(one, [(what, j) for j in jobs if tuple(j) not in got], chunksize=2): got[tuple(j)] = k; g.write(json.dumps([j, k], ensure_ascii=False) + "\n"); g.flush()
        print(f"## {form}、{what}: {len(jobs)} 通り"); [print(f"- {k}: {n}") for k, n in Counter(got.values()).most_common()]
    if mode == "diff":
        a, b = map(load, args); print(f"両方にあるもの {len(a.keys() & b.keys())}、片方だけ {len(a.keys() ^ b.keys())}"); by = defaultdict(list)
        for j in sorted(a.keys() & b.keys(), key=str):
            if a[j] != b[j]: by[a[j], b[j]].append(j)
        for (x, y), js in sorted(by.items(), key=lambda t: -len(t[1])): print(f"- {x} → {y}: {len(js)}　" + "、".join(map(str, js[:12])))
    if mode == "good":
        for f in args or FORMS:
            with Pool(4) as p: g = p.map(good, [(f, s, *w) for s in (7, 12, 23) for w in ((0xA55A, OLD), (0xF835, 0x0700), (0xF8FF, 0x0700), (0, 0xFFFF))], chunksize=1)
            print(f"- {f}（IC {FORMS[f]}）: 正しい {sum(x[1] for x in g)}/{len(g)}、ぶつかりの最長 {max(x[2] for x in g)} ns、PD だけなら {max(x[3] for x in g)} ns", flush=True)
    if mode in ("sweep", "alarm"):
        f, seed = args[0], int((args[1:] or ["7"])[0]); s = boot(f, seed, "待機中"); two = second(s); first = FIRST if mode == "sweep" else ("",)
        jobs = [(f, seed, w, a or b, b if a else "") for w in WHEN for a in first for b in two]; print(f"## {f}、種 {seed}: 2 つ目 {len(two)} 通り、{len(jobs)} 組", flush=True)
        with Pool(4) as p: got = p.map(sweep_one, jobs, chunksize=max(1, len(jobs) // 400))
        import pickle; pickle.dump(got, open(f"/tmp/fight_{mode}_{f}_{seed}.pkl", "wb")); show(got)
