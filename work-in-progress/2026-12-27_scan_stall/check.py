"""8 桁の走査が止まる・固着する故障で、何が何本点いたままになり、どれだけ電流が流れるか。机上の計算だけ。
配線は 2026-12-22_panel の nixie_scan をそのまま動かし、見張り（74HC14 の空き 3 つと 74x11 の空き 1 つ）を足した形と比べる。
使い方: python -B work-in-progress/2026-12-27_scan_stall/check.py"""
import copy, json, math, random, runpy, shutil, sys, tempfile
from itertools import product
from pathlib import Path

W = Path(__file__).resolve().parent.parent
CARD = json.loads((W / "2026-12-22_panel/cards/nixie_scan/card.json").read_text(encoding="utf8"))
ok = lambda name, cond: print(("  合 " if cond else "  不合格 ") + name) or bool(cond)
res = []

# ---- 1. 発振の周期の幅。TI SN74HC14 SCLS085L p.5 の 4.5 V の行（VT+ 1.55〜3.13、VT- 0.9〜2.45、幅 0.4〜2.1 V）
def period(h, l, r=18e3, c=10e-9): return r * c * (math.log((4.5 - l) / (4.5 - h)) + math.log(h / l))
grid = [(h / 100, l / 100) for h in range(155, 314) for l in range(90, 246) if 40 <= h - l <= 210]
lo, hi = min(period(*x) for x in grid) * .95 * .9, max(period(*x) for x in grid) * 1.05 * 1.1
typ = period(2.5, 1.6)
print(f"1. 発振の周期: 代表 {typ*1e6:.0f} µs、閾値と R ±5 %・C ±10 % の端で {lo*1e6:.0f}〜{hi*1e6:.0f} µs")
print(f"   BLANK の解除の間隔（8 周期）: {8*lo*1e3:.2f}〜{8*hi*1e3:.2f} ms、S2 の 1 周（64 周期）: {64*lo*1e3:.1f}〜{64*hi*1e3:.1f} ms、消灯 1 周期: {lo*1e6:.0f}〜{hi*1e6:.0f} µs")
print(f"   期限 1,350 µs に収まる周期の上限: {1350/8:.0f} µs、1,650 µs では {1650/8:.0f} µs（伝達の遅れの差 0 のとき）")

# ---- 2. 電流と電力。値は nixie_iso・boost_stop の下書きのもの。昇圧は「出力の電力 ≤ R60 を通せる電力 × 効率」で抑える
PMAX = 12.228 ** 2 / (4 * 30 * .99)      # W。効率 1 と置いた上限
def lit(n, short, v0, vt, r):
    """n 本点灯、うち short 本は管の端子が短絡（0 V）。戻り: 高圧、点いている管 1 本、短絡の管 1 本、合計（mA）、R 1 本の最大 W"""
    def cur(v): return max(0, v - vt) / r, v / r
    def tot(v): a, b = cur(v); return a * (n - short) + b * short
    v = v0
    if v * tot(v) > PMAX:
        a, b = 0., v0
        for _ in range(60):
            v = (a + b) / 2
            a, b = (a, v) if v * tot(v) > PMAX else (v, b)
    a, b = cur(v)
    if n == short: a = 0
    return v, a * 1e3, b * 1e3 * bool(short), tot(v) * 1e3, max(a * a, b * b * bool(short)) * r
print(f"2. 点いたままの電流（R60 を通せる電力の上限 {PMAX:.2f} W、効率 1 と置いた）")
WORST = (178 * 1.03, 135, 15e3 * .95)
for name, n, s in (("1 本", 1, 0), ("2 本", 2, 0), ("3 本", 3, 0), ("8 本", 8, 0), ("1 本、管が短絡", 1, 1), ("2 本、うち 1 本が短絡", 2, 1)):
    v, a, b, t, w = lit(n, s, *WORST); q = lit(n, s, 178, 145, 15e3)
    print(f"   {name:<14} 悪い側: 高圧 {v:5.1f} V、管 {a:4.2f} mA、陰極の合計 {t:5.2f} mA、陽極の抵抗 {w:4.2f} W ／ 公称: 管 {q[1]:4.2f} mA、合計 {q[3]:5.2f} mA、{q[4]:4.2f} W")
one, two, three = (lit(n, 0, *WORST) for n in (1, 2, 3))
sh = lit(1, 1, *WORST)
duty = 14 / 128
print(f"   管の短絡だけ（走査は正常）: 1/8 の時間、平均の上限 {WORST[0]**2/WORST[2]*duty:.2f} W（コンデンサが山を支えると置いた）")
res.append(ok("1 本が点いたままなら、管の電流は代表値の上の端 3.5 mA 以下", one[1] <= 3.5))
res.append(ok("2 本までなら、陰極の合計は 74141 の試験点 7 mA 以下", two[3] <= 7))
print(f"     （3 本では {three[3]:.1f} mA で試験点を超える）")

# ---- 3. 見張りの時間。S2 → Cd → 微分 → 74HC14 → D → Cs（Rs で放電）→ 74HC14 2 段 → 74x11 → U15.4
RD, CD, RI, RC, CS, RS = 10e3, 100e-9, 10e3, 1e3, 1e-6, 220e3
def hold(vcc, vtp, vtn, period_s, side_c, side_r, leak, cold=False):
    """戻り: 立ち上がるまでの周の数、ふだんの谷（V）、止まってから切れるまで（秒）"""
    rs, cs = RS * (1 + side_r * .05), CS * (1 + side_c * .2)
    k = vcc / 4.5; vp, vn = vtp * k, vtn * k
    tw = RD * (1 - .05) * CD * .9 * math.log(vcc / (vcc - vp)) if vp < vcc else 9
    tw = min(tw, period_s / 2)            # S2 が L の間だけ
    top = vcc - .35 - .75                 # 出力の落ち 0.35 V、ダイオード 0.75 V
    v, first, low = 0., None, None
    for n in range(4000):
        v = top - (top - v) * math.exp(-tw / (RC * 1.05 * cs)) if v < top else v
        if first is None and v > vp: first = n
        i = v / rs + leak
        v = max(0., (v + leak * rs) * math.exp(-(period_s - tw) / (rs * cs)) - leak * rs)
        low = v
    peak = top - (top - low) * math.exp(-tw / (RC * 1.05 * cs))
    off = rs * cs * math.log((peak + leak * rs) / (vn + leak * rs))
    return first, low, off, vp, vn
print("3. 見張りの時間")
rows = [hold(v, p, n, t, c, r, l) for v, (p, n), t, c, r, l in
        product((4.75, 5.25), ((1.55, .9), (3.13, 2.45), (3.13, 1.03), (2.85, 2.45), (2.5, 1.6)), (64 * lo, 64 * typ, 64 * hi), (-1, 1), (-1, 1), (0, 1e-6))]
fail = [x for x in rows if x[0] is None or x[1] <= x[4]]
okrows = [x for x in rows if x not in fail]
print(f"   端の組 {len(rows)} 通り、ふだんの谷が下側の閾値を割る・立ち上がらないもの {len(fail)}")
if okrows: print(f"   谷と閾値の差の最小 {min(x[1]-x[4] for x in okrows):.2f} V、止まってから切れるまで {min(x[2] for x in okrows)*1e3:.0f}〜{max(x[2] for x in okrows)*1e3:.0f} ms、立ち上がるまで最大 {max(x[0] for x in okrows)+1} 周")
res.append(ok("ふだんは切れない", not fail))

# ---- 4. 実際の配線での固着。全部の線を H か L に 1 本ずつ固定する
def model(card):
    tmp = tempfile.mkdtemp(); d = Path(tmp) / "hw/cards"
    for n in ("nixie_scan", "nixie_anode", "hex_view"):
        (d / n).mkdir(parents=True); shutil.copyfile(W / f"2026-12-22_panel/cards/{n}/card.json", d / n / "card.json")
    old, sys.argv = sys.argv, ["check_panel.py", tmp]
    out, sys.stdout = sys.stdout, open("/dev/null", "w") if sys.platform != "win32" else open("nul", "w")
    try: m = runpy.run_path(str(W / "2026-12-22_panel/check_panel.py"))
    finally: sys.argv, sys.stdout = old, out
    (d / "nixie_scan/card.json").write_text(json.dumps(card, ensure_ascii=False), encoding="utf8")
    return m, tmp
def guarded():
    c = copy.deepcopy(CARD); p = {x["ref"]: x["pins"] for x in c["components"]}
    assert [p["U12"][k] for k in ("3", "11", "13")] == ["GND"] * 3 and [p["U12"][k] for k in ("4", "10", "12")] == ["NC"] * 3
    assert [p["U9"][k] for k in ("3", "4", "5", "6")] == ["GND"] * 3 + ["NC"] and p["U15"]["4"] == "POR_n"
    p["U12"].update({"3": "S2E", "4": "ALIVE", "11": "KEEP", "10": "STALL", "13": "STALL", "12": "SCAN_OK"})
    p["U9"].update({"3": "POR_n", "4": "SCAN_OK", "5": "VCC", "6": "PRE_n"}); p["U15"]["4"] = "PRE_n"
    return c
HOLD_HALF = 2 * 64 * 2                    # 見張りが切れるまでを 2 周と置く。論理だけの確かめで、時間の幅は 3 章
class Scan:
    def __init__(s, card, seed=1):
        random.seed(seed); s.m, tmp = model(card); old = s.m["Net"].__init__.__globals__["root"]
        s.m["Net"].__init__.__globals__["root"] = Path(tmp); s.n = s.m["Net"]("nixie_scan"); shutil.rmtree(tmp)
        s.g = "KEEP" in json.dumps(card); s.age = 10 ** 9; s.stuck = {}; s.hist = []
        b = s.m["bits"]
        s.ext = dict(OSTB_n=1, OSC=1, POR_RC=0, **{f"IR{i}": 0 for i in range(8, 12)}, **b("A", 0, 8))
        s.step(OSC=1)
        for _ in range(64): s.tick()
        s.step(POR_RC=1)
        for i in range(4): s.out(i, 0x21 + 0x22 * i)
        s.out(5, 255); s.out(4, 255)
        for _ in range(192): s.tick()
    def step(s, **x):
        s.ext.update(x)
        was = s.n.v.get("S2")
        an = dict(S2E=1, KEEP=int(s.age < HOLD_HALF)) if s.g else {}
        s.n.ext = {}; s.n.run(**{**s.ext, **an, **s.stuck})
        if s.g:
            alive = s.n.v["ALIVE"] if "ALIVE" in s.stuck else 0
            if (was == 1 and s.n.v["S2"] == 0 and s.n.v["ALIVE"] == 0 and "S2E" not in s.stuck and "ALIVE" not in s.stuck) or alive: s.age = 0
            elif s.stuck.get("S2E") == 0: s.age = 0          # 入力が L のまま: 74HC14 の出力が H のまま
            k = int(s.age < HOLD_HALF)
            if k != an["KEEP"]: s.n.run(**{**s.ext, "S2E": 1, "KEEP": k, **s.stuck})
    def out(s, port, val):
        b = s.m["bits"]
        s.step(**{f"IR{8+i}": port >> i & 1 for i in range(4)}, **b("A", val, 8)); s.step(OSTB_n=0); s.step(OSTB_n=1)
    def tick(s):
        for c in (0, 1): s.half(c)
    def half(s, c):
        s.step(OSC=c); s.age += 1
        d = sum(s.n.v[f"DIG{i}"] == 1 and 1 << i for i in range(8)); s.hist.append(d); return d
def judge(s, frames=5, settle=3):
    """固着のあと settle 周を捨て、残りで: 同時に点く桁の最大、切れ目なく点いたままの桁があるか"""
    s.hist = []
    for _ in range(64 * frames): s.tick()
    h = s.hist[128 * settle:]
    n = max(bin(x).count("1") for x in h); always = 0xFF
    for x in h: always &= x
    dutymax = max(sum(x >> i & 1 for x in h) for i in range(8)) / len(h)
    return n, bin(always).count("1"), dutymax
def fork(s):
    t = copy.copy(s); t.n = copy.copy(s.n); t.n.v = dict(s.n.v); t.n.st = copy.deepcopy(s.n.st); t.n.clk = dict(s.n.clk); t.stuck = {}; t.ext = dict(s.ext); t.hist = []
    return t
def sweep(card, label):
    base = Scan(card)
    n0 = judge(fork(base)); print(f"   [{label}] 正常: 同時 {n0[0]} 桁、点いたまま {n0[1]}、1 桁の時間 {n0[2]:.3f}")
    assert n0[:2] == (1, 0) and abs(n0[2] - 14 / 128) < 1e-9
    nets = sorted({x for c in card["components"] if c.get("part") for x in c["pins"].values()} - {"NC", "VCC", "GND"})
    out = {}
    for net, val in product(nets, (0, 1)):
        t = fork(base); t.stuck = {net: val}
        try: out[net, val] = judge(t)
        except AssertionError as e: out[net, val] = ("模型が扱わない", str(e)[:40], 0)
    return out
if __name__ == "__main__":
    print("4. nixie_scan の線を 1 本ずつ H・L に固定（全 8 桁と小数点を点灯許可。固着から 3 周のあとの 2 周を見る）")
    A, B = sweep(CARD, "今の配線"), sweep(guarded(), "見張りつき")
    for label, S in (("今の配線", A), ("見張りつき", B)):
        good = {k: v for k, v in S.items() if v[0] != "模型が扱わない"}
        multi = {k: v for k, v in good.items() if v[0] > 1}; stay = {k: v for k, v in good.items() if v[1]}; long = {k: v for k, v in good.items() if v[2] > .23}
        print(f"   {label}: {len(S)} 通り（模型が扱わないもの {len(S)-len(good)}）、同時に 2 桁 {len(multi)}（最大 {max(v[0] for v in good.values())} 桁）、切れ目なく点いたまま {len(stay)}、1 桁の時間が 2 倍を超える {len(long)}")
        f = lambda d: "、".join(f"{k[0]}={'HL'[1-k[1]]}" for k in sorted(d)) or "なし"
        print("     同時に 2 桁以上:", f(multi)); print("     点いたまま:", f(stay)); print("     2 倍を超える:", f(long))
        print("     扱わない:", f({k: v for k, v in S.items() if k not in good}))
    print("5. 途中で止める（OSC を止める 128 の時点、S0〜S2・BLANK だけが止まる）")
    for label, card in (("今の配線", CARD), ("見張りつき", guarded())):
        base = Scan(card); left = rep = 0
        for at in range(128):
            t = fork(base)
            for k in range(at): t.half(k & 1 ^ 0)
            c = t.ext["OSC"]
            for _ in range(HOLD_HALF + 2): t.step(OSC=c); t.age += 1
            left += any(t.n.v[f"DIG{i}"] == 1 for i in range(8))
            u = fork(base)
            for k in range(at): u.half(k & 1)
            u.stuck = {f"S{i}": u.n.v[f"S{i}"] for i in range(3)}
            u.hist = []
            for _ in range(64 * 5): u.tick()
            rep += any(u.hist[128 * 3:])
        print(f"   {label}: OSC の停止で点いたまま {left}/128、S0〜S2 が止まり BLANK だけ反復で点く {rep}/128")
        if card is not CARD: res.append(ok("見張りつきでは、どちらも 0", left == rep == 0))
    # 再許可: 止まったあと OSC を戻す
    base = Scan(guarded()); bad = 0
    for at in range(128):
        t = fork(base)
        for k in range(at): t.half(k & 1)
        c = t.ext["OSC"]
        for _ in range(HOLD_HALF + 2): t.step(OSC=c); t.age += 1
        t.hist = []; seen = []
        t.half(1 - c)
        for k in range(128 * 3 + 1): seen.append(t.half(c if k % 2 == 0 else 1 - c))
        runs = [(x, sum(1 for _ in g)) for x, g in __import__("itertools").groupby(seen)]
        first = next(i for i, (x, n) in enumerate(runs) if x)
        bad += any(bin(x).count("1") > 1 for x in seen) or runs[first][1] != 14
    res.append(ok("発振が戻ったとき、点灯は桁の頭から始まり、同時に 2 桁点かない（128 の時点）", not bad))
    print("合計:", "すべて合" if all(res) else "不合格あり")
