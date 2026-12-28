"""定期の消灯（README 9 章の (オ)）で、消してから「全桁が切れた」と読めるまでの時間。8 桁を 1 つで見る形と、4 桁ずつ 2 つに分ける形。机上の計算だけ・未採用。設計側（Codex）の 2026-12-28 09:56 の頼み。
使い方: python3 -B work-in-progress/2026-12-27_scan_stall/dark_time.py（約 15 秒。ngspice が要る）

部品の置き方は opto_fall.py と同じ 15 通り。しきい値と公差は設計側の threshold.py と同じ仮定（V5S 4.75〜5.25 V、抵抗 ±1 %、LM393 ±9 mV・400 nA、SN の漏れ 0.8 µA）。
"""
import subprocess, tempfile
from itertools import product
from multiprocessing import Pool
import opto_fall as F
from measure_avg import MODELS

FORMS = (("8 桁を 1 つで、1.24 kΩ", 8, 1.24), ("8 桁を 1 つで、1.10 kΩ", 8, 1.10), ("8 桁を 1 つで、1.00 kΩ", 8, 1.0), ("4 桁ずつ、820 Ω", 4, .82))
TUBES = (("数字が点く", 145), ("値 10〜15（管が点かない）", 1e6)); SLOT = 8 * 55e-6; HV = F.HV * 1.03; END = 1.0   # 1 枠は短い側（残りが重なる）


def low(r): return 4.75 * .99 * r / (10.1 + .99 * r) - .009 - .0004 * 1.01 * r                                      # kΩ、V。これより下なら必ず「切れた」
def sn(ems): g = 1 / (998 * .99); return (sum(ems) * g * 1e3 + .8) / 1e3 / (1 / 6.262 + len(ems) * g)               # kΩ・mA・V


def wave(job):
    """LED が消えてからの EM（時刻、V）"""
    (name, rl, ic, want), (bf, m, lo), (tube, vt), ra = job; c = F.fit(bf, m, lo, rl, ic, want); on = 10e-3 / bf
    n = (f"* dark\nVH h 0 {HV}\nQ1 h b e Q\nIB h b PWL(0 {on} 5m {on} 5.0001m 0)\nRT e a {F.RT}\nBT a 0 I=0.5*((V(a)-{vt})+sqrt((V(a)-{vt})^2+0.01))/1k\nRA e s {ra}\nRB s 0 {F.RB}\nCE e 0 20p\n{F.q(c, bf, m, lo)}"
         f".options method=gear\n.tran 5u {END} 4.9m 50u\n")
    with tempfile.NamedTemporaryFile("r", suffix=".txt") as f:
        subprocess.run(["ngspice", "-b"], input=n + f".control\nrun\nwrdata {f.name} v(e)\n.endc\n.end\n", capture_output=True, text=True); w = [list(map(float, x.split()))[:2] for x in f]
    assert w[-1][0] > END * .99, (job, w[-1]); return [(t - 5e-3, v) for t, v in w if t >= 5e-3]


def at(w, t):
    a, b = 0, len(w) - 1
    while b - a > 1: k = (a + b) // 2; a, b = (k, b) if w[k][0] <= t else (a, k)
    return w[a][1] if t >= w[a][0] else w[0][1]


def one(job):
    w = wave(job); out = {}
    for f, n, r in FORMS:                                                                                          # 最後の桁が消えた時を 0。ほかの桁は 1 枠ずつ前に消えている
        a, b = 0, END - .006; dark = lambda t: sn([at(w, t + k * SLOT) for k in range(n)]) < low(r)
        if not dark(b): out[f] = float("inf"); continue
        while b - a > 2e-5: k = (a + b) / 2; a, b = (a, k) if dark(k) else (k, b)
        out[f] = b
    return job[0][0], job[2][0], out


def stops(form, short, fault):
    """長い消灯を繰り返しても昇圧を止めるか（論理だけ）。short は短絡した桁（None は正常）、fault は (部品, 組か桁)。組 0 が桁 0〜3、組 1 が 4〜7"""
    k, x = fault or ("", 0); d = [not (short is not None and short // 4 == g and fault != ("検出の枝の開放", short)) for g in (0, 1)]    # その組が「切れた」と読めるか
    if k == "SN か基準の故障でいつも低く読む": d[x] = True
    if form == "並列に放電": seen = [any(d)] * 2                                                                     # どちらかが切れれば共通の CT を放電
    elif form == "両方の一致で放電": seen = [all(v or (k == "検出の出力が離れたまま" and x == g) for g, v in enumerate(d))] * 2
    else: seen = d[:]
    if form != "両方の一致で放電" and k == "検出の出力が離れたまま": seen = [False] * 2 if form == "並列に放電" and not d[1 - x] else [v and (form == "並列に放電" or g != x) for g, v in enumerate(seen)]
    one = form != "組ごとに CT と期限"                                                                               # CT と期限の回路が共通か
    if k in ("CT の短絡か RT の開放", "期限の側の出力の開放"): seen = [v or one or g == x for g, v in enumerate(seen)]
    if k == "LM393 が 1 個まるごと働かない": seen = [True] * 2 if one else [v or g == x for g, v in enumerate(seen)]
    return not all(seen)


KINDS = ("検出の枝の開放", "SN か基準の故障でいつも低く読む", "検出の出力が離れたまま", "CT の短絡か RT の開放", "期限の側の出力の開放", "LM393 が 1 個まるごと働かない")


def logic():
    print("\n短絡した 1 桁（8 通り）と、検出の側の故障 1 つを重ねたとき、止まらない桁の数の最大。（　）は、短絡が無いのに止まる故障\n\n|形|故障なし|" + "|".join(KINDS) + "|\n|---|" + "---:|" * (len(KINDS) + 1))
    for form in ("並列に放電", "両方の一致で放電", "組ごとに CT と期限"):
        assert not stops(form, None, None); miss = lambda f: sum(not stops(form, d, f) for d in range(8))
        cells = [str(miss(None))] + [str(max(miss((k, x)) for x in range(8 if k == KINDS[0] else 2))) + ("（止まる）" if any(stops(form, None, (k, x)) for x in range(8 if k == KINDS[0] else 2)) else "") for k in KINDS]
        print(f"|{form}|" + "|".join(cells) + "|")


if __name__ == "__main__":
    logic(); print()
    jobs = [(f, m, t, F.RA) for f, m, t in product(F.FITS, MODELS, TUBES)]
    with Pool(2) as p: got = p.map(one, jobs, 1)
    print("消してから「切れた」と必ず読めるまで（ms）\n\n|形|管|" + "|".join(n for n, *_ in F.FITS) + "|\n|---|---|" + "---:|" * 3)
    for (f, n, r), (t, _) in product(FORMS, TUBES):
        x = [[o[f] * 1e3 for a, b, o in got if a == name and b == t] for name, *_ in F.FITS]; print(f"|{f}（しきい値の下側 {low(r):.3f} V）|{t}|" + "|".join(f"{min(z):.1f}〜{max(z):.1f}" for z in x) + "|")
