"""降圧器だけが止まったときの J10 の余りを戻す手を、同じ負荷・同じ悪い側で比べる（D134）。ngspice 42 が要る。

    python -B compare_hold.py

負荷は 2026-12-22_slot_budget の nodes()（未承認の仮の割り当てを含む）。模型と悪い側の置き方は power_sim.py・check_hold.py のまま。
部品の模型は簡単なもので、実物の試験の代わりにはならない。部品の型番は選んでいない。
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from math import pi
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "2026-12-22_slot_budget"))
import power_sim as P

H, E = P.H, P.E
FLOOR, OLD, RIPPLE = 5.040, 12.5, 55          # J10 の監視の下降しきい値の下端 V、元の余り mV（谷 5.0125 V から）、VCC のリップル mVpp の仮定
BOARD, TAIL = 517, 10                         # 各カードの電解の合計と、集計に含める 10 µF（hold_step.md）
JUMP = "\nIjump j10 0 PWL(0 0 40m 0 40.0001m .2)"
# 名前, 負荷, 変えるもの（esr は悪い側・公称の mΩ。コイルの後ろの電解）
WAYS = (
    ("今の案: 10 µH・470 µF", "alloc", {}),
    ("コイル 15 µH", "alloc", dict(L=15)),
    ("コイル 22 µH", "alloc", dict(L=22)),
    ("コイル 22 µH、巻線 40 mΩ", "alloc", dict(L=22, dcr=40)),
    ("J10 側 560 µF", "alloc", dict(cj=560)),
    ("J10 側 680 µF、出口 330 µF", "alloc", dict(cj=680, c3=330)),
    ("J10 側 470 µF を ESR 半分に", "alloc", dict(esr=(25, 15))),
    ("J10 側 220 µF を 2 個並列", "alloc", dict(cj=440, esr=(25, 15))),
    ("J10 側 220 µF 2 個、コイル 15 µH", "alloc", dict(cj=440, esr=(25, 15), L=15)),
    ("枠を詰める: 仮の割り当て無し", "frame", {}),
    ("枠を詰める: 今の値まで", "now", {}),
)


def args(k, bad):
    k = dict(k); esr = k.pop("esr", (50, 30))
    return k | (P.WORST | dict(ej=esr[0]) if bad else dict(ej=esr[1]))


def halt(load, k, bad=True, jump=False):
    """下がり mV。10 µs と 20 µs、左が 4.75 V を切るまで µs、止まる前の J10。"""
    m = [".meas tran v0 FIND V(j10) AT=39.99m", *[f".meas tran d{a} FIND V(j10) AT={40 + a/1000}m" for a in (10, 20)], ".meas tran tl WHEN V(left)=4.75 FALL=1 TD=40m"]
    g = H.sim(P.net(P.R.nodes(load), E["ON"] + H.STOP + JUMP * jump, "40.2m", m, step="0.2u", **args(k, bad)))
    return 1e3 * (g["v0"] - g["d10"]), 1e3 * (g["v0"] - g["d20"]), 1e6 * (g.get("tl", 9) - .04), g["v0"]


def hand(load, k, t=10e-6, dt=5e-9):
    """ngspice を使わない確かめ。降圧器が開放になった後の、コンデンサ 4 個とコイルだけの回路を刻んで解く（悪い側）。下がり mV。"""
    n, a = P.R.nodes(load), args(k, True)
    L, r, tol, ej, e3, eb, rl = a.get("L", 10) * a["sat"] * 1e-6, a.get("dcr", 20) / 1e3 + .0075, a["tol"] * 1e-6, a["ej"] / 1e3, a["e3"] / 1e3, a["eb"] / 1e3, .055
    c3, cr, cl, cj = (x * tol for x in (a.get("c3", 470), 282, 235, a.get("cj", 470)))
    vc = 5.14; i = n["j10"]; vj = start = vc - r * i; v3 = vr = vc; vl = vc - rl * n["left"]
    for _ in range(round(t / dt)):
        # 左: (V−U)/rl + (vl−U)/eb = 左の電流。V = VCC、U = 左。先に U を V で表して VCC の式へ入れる
        g = 1 / rl + 1 / eb
        num = v3 / e3 + vr / eb - n["right"] - i + (vl / eb - n["left"]) / rl / g
        v = num / (1 / e3 + 1 / eb + 1 / rl - 1 / rl ** 2 / g)
        u = (v / rl + vl / eb - n["left"]) / g
        v3 -= dt * (v3 - v) / e3 / c3; vr -= dt * (vr - v) / eb / cr; vl -= dt * (vl - u) / eb / cl
        vj += dt * (i - n["j10"]) / cj
        i += dt * (v - r * i - vj - ej * (i - n["j10"])) / L
    return 1e3 * (start - vj - ej * (i - n["j10"]))


def side(load, k):
    """公称での副作用: J10 の 0.2 A の増減の揺れ mV、起動の山 V。"""
    n = P.R.nodes(load)
    s = E["ON"] + "\nIst j10 0 PWL(0 0 40m 0 40.001m .2 45m .2 45.001m 0)"
    b = H.sim(P.net(n, s, "50m", [".meas tran v0 FIND V(j10) AT=39.9m", ".meas tran lo MIN V(j10) FROM=40m TO=45m", ".meas tran hi MAX V(j10) FROM=45m TO=50m"], step="1u", **args(k, False)))
    a = H.sim(P.net(n, E["ON"], "60m", [".meas tran jm MAX V(j10)"], step="2u", **args(k, False)))
    return 1e3 * (b["v0"] - b["lo"]), 1e3 * (b["hi"] - b["v0"]), a["jm"]


def leak(k, f=200e3):
    """コイルと J10 側の電解を通ったあとのリップルの片側 mV（悪い側、f は低めの仮定）。"""
    a = args(k, True); w = 2 * pi * f
    z = a["ej"] / 1e3 + 1 / (1j * w * a.get("cj", 470) * a["tol"] * 1e-6)
    return RIPPLE / 2 * abs(z / (z + 1j * w * a.get("L", 10) * a["sat"] * 1e-6))


def caps(k):
    return 1.2 * (k.get("c3", 470) + k.get("cj", 470) + BOARD + TAIL)


def row(way):
    name, load, k = way
    d, late, left, _ = halt(load, k)
    both = halt(load, k, jump=True)[0]
    nom, *_ = halt(load, k, bad=False)
    assert abs(hand(load, k) - d) < 1, (name, hand(load, k), d)      # 別の解き方と 1 mV 以内
    return name, nom, d, late, both, left, *side(load, k), caps(k), leak(k)


def main():
    with ThreadPoolExecutor(4) as pool: rows = list(pool.map(row, WAYS))
    top = 1e3 * (FLOOR - 5)
    print("## 止まって 10 µs の J10（下がり mV。悪い側 = 電解 −20%、コイル −30%、ESR 大きめ）\n")
    print("|手|公称|悪い側|同 20 µs|悪い側＋0.2 A 増が重なる|余り: 谷 5.0125 V から|余り: 監視の下端 5.040 V から|同、0.2 A 増が重なる|左が 4.75 V を切るまで µs|\n|---|" + "---:|" * 8)
    for n, nom, d, late, both, left, lo, hi, jm, c, rip in rows:
        print(f"|{n}|{nom:.1f}|{d:.1f}|{late:.1f}|{both:.1f}|{OLD - d:+.1f}|{top - rip - d:+.1f}|{top - rip - both:+.1f}|{left:.0f}|")
    print("\n## 副作用（公称）\n\n|手|0.2 A 増減の揺れ mV|起動の山 V|電解の合計 +20% µF（上限 2,000）|残るリップル 片側 mV|\n|---|---|---:|---:|---:|")
    for n, nom, d, late, both, left, lo, hi, jm, c, rip in rows:
        print(f"|{n}|−{lo:.1f}／+{hi:.1f}|{jm:.3f}|{c:.0f}{' 超過' if c > 2000 else ''}|{rip:.2f}|")


    print("\nngspice を使わない計算との差は、10 µs の悪い側で最大", f"{max(abs(hand(w[1], w[2]) - r[2]) for w, r in zip(WAYS, rows)):.2f} mV")


if __name__ == "__main__": main()
