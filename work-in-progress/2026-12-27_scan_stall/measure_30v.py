"""LTV-851 の切れる時間を 30 V 以下で測るときに、どの値が出るはずか。部品の置き方は opto_fall.py と同じ 15 通り（机上。README 9 章「測るもの」、手順は measure.md）。
使い方: python3 -B work-in-progress/2026-12-27_scan_stall/measure_30v.py（4 並列で約 10 秒。ngspice が要る）
受光の側だけの回路: 30 V ─ C、E ─ 負荷 ∥ プローブ（10 MΩ・15 pF）─ 0 V。LED が消えた時を 0 として、E の電圧が 27・15・3 V を下へ切るまで（µs）。
"""
from multiprocessing import Pool
import opto_fall as F

LOADS = (("15 kΩ", 15e3), ("1 MΩ", 1e6), ("両方", 15e3 * 1e6 / 1.015e6)); ONS = (.275, .4, 3, 100); VS = 27, 15, 3      # ms、V
MODELS = ((500, .5, 0), (200, .5, 0), (1500, .5, 0), (500, .33, 0), (500, .5, 2e-13))


def one(job):
    (name, rl, ic, want), (bf, m, low) = job; c = F.fit(bf, m, low, rl, ic, want); out = {}
    for ln, load in LOADS:
        for on in ONS:
            t0 = 1 + on; end = t0 + 150                 # 1 ms から on の間だけ点ける
            r = F.run(f"* 30V\nVH h 0 30\nQ1 h b e Q\nIB 0 b PWL(0 0 1m 0 1.0001m {10e-3 / bf} {t0}m {10e-3 / bf} {t0 + .0001}m 0)\nRL e 0 {load}\nRP e 0 10meg\nCP e 0 15p\n{F.q(c, bf, m, low)}"
                      f".options method=gear reltol=1e-5 abstol=1e-14 vntol=1e-8\n.tran 1u {end}m {t0 - .1}m 5u\n" + "".join(f".meas tran v{v} when v(e)={v} fall=1\n" for v in VS) + ".end\n")
            out[ln, on] = [(r[f"v{v}"] * 1e3 - t0) * 1e3 if f"v{v}" in r else float("inf") for v in VS]
    return name, out


if __name__ == "__main__":
    with Pool(4) as p: got = p.map(one, [(f, m) for f in F.FITS for m in MODELS], 1)
    print("|合わせた値|負荷|点灯 ms|27 V を切る µs|15 V|3 V|\n|---|---|---:|---:|---:|---:|")
    for name, *_ in F.FITS:
        for ln, _ in LOADS:
            for on in ONS:
                z = list(zip(*(o[ln, on] for n, o in got if n == name)))
                print(f"|{name}|{ln}|{on:g}|" + "|".join(f"{min(x):,.0f}〜{max(x):,.0f}" for x in z) + "|")
