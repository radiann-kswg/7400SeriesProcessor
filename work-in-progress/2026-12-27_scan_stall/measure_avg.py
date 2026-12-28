"""LTV-851 の切れる時間を、オシロスコープ無しで、テスターの平均の電圧から読む手順（measure.md）の机上の値。部品の置き方は opto_fall.py と同じ 15 通り。
使い方: python3 -B work-in-progress/2026-12-27_scan_stall/measure_avg.py（4 並列で約 30 秒。ngspice が要る。後ろに 1000 と付けると、電池の抵抗を直す前の 1 kΩ で計算する）
受光の側だけの回路: 電池 ─ 3.3 kΩ ─ C、E ─ 負荷 ∥（1 MΩ ─ 0.1 µF ∥ テスター 10 MΩ）。LED は半分ずつ点滅。尾 = （平均 ÷ 点けたまま − 0.5）× 周期。
点けたままの値は、点滅中の最大ではなく、別に点けたままにした同じ回路から取る。0.1 µF の電圧は 1 周期ではほとんど動かないので、平均の値の電源に置き換え、1 回目の答えで置き直す（設計側の 12/28 09:49 の指摘で直した）。
"""
import sys
from itertools import product
from multiprocessing import Pool
import opto_fall as F

RC = float(sys.argv[1]) if sys.argv[1:] else 3300                      # 電池の + の直後
LOADS = (("15 kΩ", 15e3), ("100 kΩ", 1e5)); HZ = 128, 512; VS = 21, 27, 29
MODELS = ((500, .5, 0), (200, .5, 0), (1500, .5, 0), (500, .33, 0), (500, .5, 2e-13))


def one(job):
    (name, rl, ic, want), (bf, m, low) = job; c = F.fit(bf, m, low, rl, ic, want); out = {}
    for V, (ln, load), hz in product(VS, LOADS, HZ):
        T = 1e6 / hz; n = 6; ib = 10e-3 / bf         # µs。6 周期流して最後の 1 周期の平均
        vm = .55 * V
        for _ in range(3):
            r = F.run(f"* avg\nVH h 0 {V}\nRC h c {RC}\nQ1 c b e Q\nIB 0 b PULSE(0 {ib} 0 .1u .1u {T / 2 - .1}u {T}u)\nRL e 0 {load}\nRF e m 1meg\nVM m 0 {vm}\nCE e 0 15p\n"
                      f"RD h d {RC}\nQ2 d f g Q\nI2 0 f {ib}\nRG g 0 {load}\nRH g 0 11meg\n{F.q(c, bf, m, low)}"
                      f".options method=gear reltol=1e-5 abstol=1e-14 vntol=1e-8\n.tran 1u {n * T}u {(n - 1) * T}u {T / 1000}u\n.meas tran a avg v(e) from={(n - 1) * T}u to={n * T}u\n.meas tran p avg v(g)\n.end\n")
            vm = r["a"] * 10 / 11
        out[V, ln, hz] = (r["a"] / r["p"] - .5) * T, r["a"] / r["p"]
    return name, out


if __name__ == "__main__":
    with Pool(4) as p: got = p.map(one, [(f, m) for f in F.FITS for m in MODELS], 1)
    print("|負荷|点滅 Hz|" + "|".join(n for n, *_ in F.FITS) + "|\n|---|---:|---:|---:|---:|")
    for ln, hz in product([n for n, _ in LOADS], HZ):
        z = [sorted(o[V, ln, hz] for n, o in got if n == name for V in VS) for name, *_ in F.FITS]
        print(f"|{ln}|{hz}|" + "|".join(f"{x[0][0]:,.0f}〜{x[-1][0]:,.0f} µs（{x[0][1]:.3f}〜{x[-1][1]:.3f}）" for x in z) + "|")
