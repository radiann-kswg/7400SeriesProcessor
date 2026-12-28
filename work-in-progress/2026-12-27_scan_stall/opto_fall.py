"""LTV-851 が切れるのに要る時間。受光の側のコレクタ−ベース間の容量が、電流増幅率の分だけ大きく見える効きを入れる。机上の計算だけ。README 9 章。
使い方: python -B work-in-progress/2026-12-27_scan_stall/opto_fall.py（1 分前後。ngspice が要る）
「表の条件で」の列は、決めた容量を p.6 の表の条件（100 Ω、2 mA）に戻したときの立下り。12 µs を超える行は、表の規格に入る部品ではない（Codex の 12/27 16:13 の指摘）。

資料（LITE-ON BNS-OD-C131/A4 Rev. C）に容量と増幅率は無い。立下り時間の値に合うように容量を決め、同じ部品を管の回路へ置く。
"""
import re, subprocess, tempfile

FITS = (("p.6 の表の代表 5 µs", 100, 2e-3, 5), ("p.6 の表の最大 12 µs", 100, 2e-3, 12), ("p.8 図 10 の 1 kΩ、約 90 µs", 1e3, 20e-3, 90))   # 負荷、IC、tf（µs）。どれも VCE 2 V
HV, RA, RT, RB = 178, 998e3, 15e3, 6.2e3


def run(net):
    r = subprocess.run(["ngspice", "-b"], input=net, capture_output=True, text=True).stdout
    return {k: float(v) for k, v in re.findall(r"^(\w+)\s*=\s*([-\d.eE+]+)", r, re.M)}


def q(c, bf, m, low):                                   # low: 弱い電流で増幅率が下がる（0.1 mA で約 1/3）
    return f".model Q NPN(IS=1e-14 BF={bf} BR=1 CJC={c} MJC={m} VJC=.75 CJE=20p" + (f" ISE={low} NE=2" if low else "") + ")\n"


def tf(c, bf, m, low, rl, ic):
    v = 2 + ic * rl
    r = run(f"* tf\nV1 a 0 {v}\nRL a c {rl}\nQ1 c b 0 Q\nIB 0 b PWL(0 {ic / bf * k(low)} 5m {ic / bf * k(low)} 5.0001m 0)\n{q(c, bf, m, low)}.tran 1u 12m 4.9m 1u\n"
            f".meas tran x when v(c)={2 + .1 * ic * rl} rise=1\n.meas tran y when v(c)={2 + .9 * ic * rl} rise=1\n.end\n")
    return (r["y"] - r["x"]) * 1e6 if "x" in r and "y" in r else 1e9


def k(low): return 1.3 if low else 1


def fit(bf, m, low, rl, ic, want):
    a, b = 1e-13, 3e-9
    for _ in range(22):
        c = (a * b) ** .5
        a, b = (c, b) if tf(c, bf, m, low, rl, ic) < want else (a, c)
    return c


def pile(c, bf, m, low, T, n):
    """周期 T µs、消灯 n 周期で走査したとき、前の桁の尾を足した電流の最大（mA）と、0.3 mA 以上流れている桁の数の最大。電流は悪い側の値（高圧 +3 %、維持 135 V、抵抗 −5 %）。1 桁ずつの波形を 8T ごとにずらして足すだけ（高圧の低下・管どうしの影響は無し）"""
    r = tube(c, bf, m, low, vt=135, wave=True, hv=HV * 1.03, rt=RT * .95); slot, lit = 8 * T, (8 - n) * T
    at = lambda t: r[0] if t <= 0 else r[min(len(r) - 1, int(t / 5))]
    best = [[at(t - lit + j * slot) if j or t < lit else at(t - lit) for j in range(8)] for t in range(0, int(slot), 5)]
    return max(map(sum, best)) * 1e3, max(sum(x >= .3e-3 for x in b) for b in best)


def tube(c, bf, m, low, vt=145, cs=20e-12, on=10e-3, wave=False, hv=HV, rt=RT):
    """LED が消えてから、管の電流が 1 mA・0.3 mA を切るまで、EM が 99 V・80 V を切るまで（µs）"""
    n = (f"* tube\nVH h 0 {hv}\nQ1 h b e Q\nIB h b PWL(0 {on / bf} 5m {on / bf} 5.0001m 0)\nRT e a {rt}\nBT a 0 I=0.5*((V(a)-{vt})+sqrt((V(a)-{vt})^2+0.01))/1k\n"
         f"RA e s {RA}\nRB s 0 {RB}\nCS s 0 1n\nCE e 0 {cs}\n{q(c, bf, m, low)}.tran 5u 80m 4.9m 10u\n")
    if wave:                                            # LED が消えてから 5 µs おきの管の電流
        with tempfile.NamedTemporaryFile("r", suffix=".txt") as f:
            subprocess.run(["ngspice", "-b"], input=n + f".control\nrun\nlinearize v(e) v(a)\nwrdata {f.name} v(e) v(a)\n.endc\n.end\n", capture_output=True, text=True)
            w = [list(map(float, x.split())) for x in f]
        return [(x[1] - x[3]) / rt for x in w if x[0] >= 5e-3]
    r = run(n + "".join(f".meas tran {x} when v({p})={v} fall=1\n" for x, p, v in (("i1", "a", vt + 1), ("i3", "a", vt + .3), ("v99", "e", 99), ("v80", "e", 80))) + ".end\n")
    return [(r[x] - 5e-3) * 1e6 if x in r else float("inf") for x in ("i1", "i3", "v99", "v80")]


if __name__ == "__main__":
    print("|合わせた値|増幅率|容量の曲がり|弱い電流での低下|容量|合わせた値の差|表の条件で|管 1 mA 以下|0.3 mA 以下|EM 99 V|80 V|\n|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    all_, fits = {}, []
    for name, rl, ic, want in FITS:
        for bf, m, low in ((500, .5, 0), (200, .5, 0), (1500, .5, 0), (500, .33, 0), (500, .5, 2e-13)):
            c = fit(bf, m, low, rl, ic, want); t = tube(c, bf, m, low); all_.setdefault(name, []).append(t); fits.append((name, c, bf, m, low))
            print(f"|{name}|{bf}|{m}|{'あり' if low else '—'}|{c * 1e12:.1f} pF|{(tf(c, bf, m, low, rl, ic) / want - 1) * 100:+.0f} %|{tf(c, bf, m, low, 100, 2e-3):.0f} µs|" + "|".join(f"{x:,.0f} µs" for x in t) + "|", flush=True)
    print("\nまとめ（µs）"); [print(f"- {n}: " + "、".join(f"{h} {min(z):,.0f}〜{max(z):,.0f}" for h, z in zip(("1 mA", "0.3 mA", "99 V", "80 V"), zip(*t)))) for n, t in all_.items()]
    print("\n漏れ: 切れている 8 個が 1 個 i µA ずつ漏らすと EM は約 i V。SN が基準の下限 0.49 V に届くのは 1 個 " + f"{.49 / 6262 / 8 * 1e6:.1f} µA")
    print("\n前の桁の尾を足した電流（mA）と、0.3 mA 以上の桁の数。5 通りの最大\n|合わせた値|周期 µs|消灯 1 周期|3 周期|\n|---|---:|---:|---:|")
    for name, *_ in FITS:
        for T in (55, 147, 432):
            print(f"|{name}|{T}|" + "|".join("{:.1f} mA、{} 桁".format(*map(max, zip(*(pile(*f[1:], T, n) for f in fits if f[0] == name)))) for n in (1, 3)) + "|", flush=True)
