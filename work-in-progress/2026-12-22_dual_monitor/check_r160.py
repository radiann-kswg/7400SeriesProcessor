"""R40・R60 を 100 Ω から 160 Ω に替えたときの、許可が出る電圧の幅、断予告から J10 が下がるまでの時間、負荷の段差（D149〜151）。

    python -B check_r160.py        （ngspice 42、4 コアで約 1 分）
    python -B check_r160.py lag    J10 がゆっくり下がるときの、しきい値から許可が切れるまでの遅れ（約 30 秒）
    python -B check_r160.py all [10100]   159 件の故障すべてで、部品が悪い側のときの 12 V の遮断。数字は R45・R65 [Ω]

しきい値の幅は Codex の cutoff.md（d3eae51）と同じ広い条件。動きの計算は check_dual.py の模型。card.json は変えない。
"""
import concurrent.futures as cf, itertools, os, re
from pathlib import Path
from runpy import run_path

D = run_path(str(Path(__file__).resolve().parent / "check_dual.py")); E, sim, N, setr, both, BACK = (D[k] for k in ("E", "sim", "N", "setr", "both", "BACK"))
_net = E["netlist"]; E["netlist"] = lambda s, *a, **k: _net(D["NOR"] + s, *a, **k)

def trip(top):
    """J10 のしきい値。抵抗 ±1.25%、基準 ±3.795 mV、入力差 ±4 mV、入力電流 ±475 nA（両向き）、出力 0〜5.25 V。(下降の最小, 最大, 上昇の最小, 最大)"""
    out = []
    for lo, hi in ((0, .2), (5.0, 5.25)):
        x = []
        for v, s, w, i, j, a, b, c, d in itertools.product((lo, hi), *[(-1, 1)] * 8):
            k = lambda q: 1 + q * .0125
            r, rs, rh = 5 + s * 3.795e-3, 100 * k(c), 150e3 * k(d)
            p = r + (v - r) * rs / (rs + rh) + j * 475e-9 * rs + w * 4e-3
            x.append(p * (1 + top * k(a) / (9530 * k(b))) - i * 475e-9 * top)
        out += [min(x), max(x)]
    return out

RIP, SETERR, TOPV, PATH = .0275, .009, 5.25, .0275     # 上側のリップル、合わせる誤差、上限、コイルと経路 27.5 mΩ
def room(top, amp): return TOPV - RIP - SETERR - trip(top)[3] - amp * PATH

GOOD = dict(L=10, cj=560, ej=35, e3=50, eb=200, tol=.8, sat=.7)   # Codex が優先する J10 側 560 µF・35 mΩ
def mod(top): return both(setr("R40", top), setr("R60", top))
def centre(top, k):
    """公称の回路の中心を、しきい値の幅の端（k = 0 下降の最小、3 上昇の最大）へ寄せる上の抵抗。"""
    t = trip(top); mid = lambda r: (5 - (4.8 if k == 0 else -.1) * 100 / 150100) * (1 + r / 9530)
    lo, hi = 0, 1000
    for _ in range(50):
        m = (lo + hi) / 2; lo, hi = (m, hi) if mid(m) < t[k] else (lo, m)
    return round(lo, 2)
def start(a):
    """起動して許可が出る、いちばん低い降圧器の設定。しきい値が一番高い個体。"""
    top, amp = a; r = centre(top, 3); f = mod(r); g = lambda w: sim(f(N(E["ON"], "60m", [".meas tran v FIND V(vcc) AT=59m", ".meas tran j FIND V(j10) AT=59m", ".meas tran p FIND V(pwr) AT=59m", ".meas tran jm MAX V(j10)"], step="10u", wiper=w, ij=amp, **GOOD)))
    lo, hi = 0, 6000; best = g(lo)
    if best["p"] < 2.5: return top, amp, None
    while hi - lo > 40:
        m = (lo + hi) // 2; x = g(m); lo, hi, best = (m, hi, x) if x["p"] > 2.5 else (lo, m, best)
    return top, amp, best["v"], best["j"]
PARTS = {"公称 470 µF・30 mΩ": dict(L=10, cj=470, ej=30), "悪い側 470 µF・50 mΩ": dict(L=10, cj=470, ej=50, e3=50, eb=200, tol=.8, sat=.7), "悪い側 560 µF・35 mΩ": GOOD}
def cut(a):
    """12 V の遮断。broken = 断予告が効かない（U10 の短絡）。そのときは手前の監視（R45・R65 = rv）が、しきい値の一番低い個体で知らせる。"""
    top, broken, rv, parts, low = a; f = mod(centre(top, 0) if low else top)
    lowv = D["both"](setr("R45", rv - (1e4 - D["LOW"]) * low), setr("R65", rv - (1e4 - D["LOW"]) * low)); g = D["both"](lowv, dict(D["F"])["U10 の短絡"]) if broken else lowv
    m = [".meas tran tp WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran j FIND V(j10) WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran v FIND V(vcc) WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran tb WHEN V(j10)=5.0 FALL=1 TD=40m"]
    r = sim(g(f(N(BACK, "48m", m, step=".5u", ij=.42, **PARTS[parts]))))
    return f"{top} Ω、断予告{'なし' if broken else 'あり'}、R45 {rv/1e3:.1f}k、{parts}、しきい値{'最低' if low else '中心'}: L のとき VCC {r['v']:.4f}・J10 {r['j']:.4f} V、5.00 V まで {1e6*(r['tb']-r['tp']):.1f} µs"
def step(a):
    """降圧器は動いたまま、J10 の負荷だけが増える。J10 の谷と、しきい値が中心の個体で許可が切れるか。"""
    top, i0, i1 = a; m = [".meas tran j0 FIND V(j10) AT=39.9m", ".meas tran lo MIN V(j10) FROM=40m TO=45m", ".meas tran p MIN V(pwr) FROM=40m TO=45m", ".meas tran p0 FIND V(pwr) AT=39.9m"]
    r = sim(mod(top)(N(E["ON"] + f"\nIst j10 0 PWL(0 0 40m 0 40.001m {i1-i0})", "45m", m, step="0.5u", ij=i0, **GOOD)))
    return top, i0, i1, r["j0"], r["lo"], r["p0"] > 2.5, r["p"] > 2.5

def lag(a):
    """J10 を傾き k [mV/µs] で下げ、許可が切れた瞬間の J10。コイルは切り離して J10 の監視だけを見る。しきい値は一番低い個体、C40・C60 は +20%（時定数は抵抗 +1.25% に合わせる）。slow は比較器の応答の倍率（1 = 代表値 1.3 µs。資料に最大値は無い）。"""
    top, k, slow = a; f = mod(centre(top, 0)); t0 = trip(top)[0]; w = max(20, 40 / k)
    s = f(N(E["ON"] + f"\nVrp rp 0 PWL(0 0 1m 5.2 39.9m 5.2 40m {t0 + .02} {40000 + w}u {t0 + .02 - k * 1e-3 * w})\nRrp rp j10 1m", "41m", [".meas tran j FIND V(j10) WHEN V(pwr)=2.5 FALL=1 TD=39.95m"], step=".2u", ij=.42, **{**GOOD, "L": 1e6}))
    for c in ("C40", "C60"): s, n = re.subn(rf"^(C{c} \S+ \S+) \S+", rf"\1 {12 * top * 1.0125 / centre(top, 0)}n", s, flags=re.M); assert n == 1
    assert s.count("Cq q 0 1.9n") == 1; s = s.replace("Cq q 0 1.9n", f"Cq q 0 {1.9 * slow}n")
    return top, k, slow, t0, sim(s)["j"]

def worst(a):
    """故障 1 つ＋悪い側の部品＋手前の監視のしきい値が最低。(名前, 前から L なら None、L のときの J10, 5.00 V までの余裕 [µs])"""
    (n, f), rv = a; c = f if isinstance(f, set) else set(); g = f if callable(f) else (lambda t: t); r45 = rv - 1e4 + D["LOW"]
    t = N(BACK, "48m", [".meas tran pb FIND V(pwr) AT=39.9m", ".meas tran tp WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran j FIND V(j10) WHEN V(pwr)=2.5 FALL=1 TD=40m", ".meas tran tb WHEN V(j10)=5.0 FALL=1 TD=40m"], step="1u", contact=c, ij=.42, **PARTS["悪い側 470 µF・50 mΩ"])
    for r in ("R45", "R65"):
        if not n.startswith(r): t = setr(r, r45)(t)
    r = sim(g(t))
    return n, None if r["pb"] < 2.5 else (r.get("j", 0), 1e6 * (r["tb"] - r.get("tp", 9)))

if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["lag"]:
        with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
            for top, k, slow, t0, j in ex.map(lag, itertools.product((100, 160), (.5, 2), (1, 2))):
                d = 1e3 * (t0 - j); print(f"{top} Ω、J10 が {k} mV/µs で低下、比較器 {1.3*slow:.1f} µs: しきい値 {t0:.4f}、許可が切れたとき J10 {j:.4f} V（{d:.2f} mV、{d/k:.2f} µs 遅れ）。許せる傾き [mV/µs]" + "、".join(f" {v} V まで {1e3*(t0-v)/(d/k):.1f}" if t0 > v else f" {v} V は静止でも不足" for v in (5.065, 5.06125)))
        raise SystemExit
    if sys.argv[1:2] == ["all"]:
        rv = float((sys.argv[2:] + ["1e4"])[0])
        with cf.ThreadPoolExecutor(os.cpu_count()) as ex: res = list(ex.map(worst, [(f, rv) for f in D["F"]]))
        live = sorted((r[1][1], r[1][0], r[0]) for r in res if r[1])
        print(f"R45・R65 {rv:.0f} Ω: {len(res)-1} 件と正常のうち、遮断の前から不許可 {len(res)-len(live)}、余裕 0.83 µs 未満 {sum(x[0] < .83 for x in live)}")
        for t, j, n in live:
            if t < 200: print(f"  {n}: L のとき J10 {j:.4f} V、5.00 V まで {t:.1f} µs")
        raise SystemExit
    T = (100, 160)
    for t in T: print(f"{t} Ω: 下降 {trip(t)[0]:.4f}〜{trip(t)[1]:.4f} V、上昇 {trip(t)[2]:.4f}〜{trip(t)[3]:.4f} V。線路・負荷・温度の変動に残る幅 [mV]: " + "、".join(f"J10 {a} A {1e3*room(t, a):.0f}" for a in (0, .42, .8)))
    with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
        a = ex.map(start, itertools.product(T, (.05, .42, .8))); b = ex.map(cut, [(t, False, 1e4, "悪い側 560 µF・35 mΩ", True) for t in T] + [(160, True, rv, q, low) for q in PARTS for rv in (1e4, 10.1e3, 10.2e3) for low in (False, True)] + [(100, True, 1e4, "悪い側 470 µF・50 mΩ", True)]); c = ex.map(step, itertools.product(T, (.05, .42), (.62, .8)))
        for r in a: print("起動の許可に要る VCC・J10:", *[round(x, 4) if isinstance(x, float) else x for x in r])
        for r in b: print("12 V の遮断:", r)
        for r in c: print("負荷の段差 [Ω, 前 A, 後 A, 前の J10, 谷, 前の許可, 許可が続く]:", *[round(x, 4) if isinstance(x, float) else x for x in r])
