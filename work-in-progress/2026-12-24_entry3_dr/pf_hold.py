"""断予告（12 V が切れたことを先に知らせる道）が 1 か所壊れた個体で 12 V を切り、PWR が L になってから J10 が 5.00 V を切るまでの時間を、C19・C20 の値ごとに見る（ngspice）。審査前・未採用。

    python -B pf_hold.py [D5]      1 コアで数分

stop_gate.py all の右端の列と同じ計算（部品は悪い側、コイルの手前の監視のしきい値は一番低い個体）で、C19・C20 と J10 の負荷だけを替える。
問い H の答えで守る時間が 0.83 µs から約 31 µs（D149 の 5 µs 遅れを入れて 36 µs）に延びたので、前に「余裕が減る」とした故障を数え直すため。
"""
import re, sys
import stop_gate as G
C = G.C; P = (sys.argv + ["D5"])[1]; G.S.use(G.PLANS[P]); F = {"故障なし": None} | {n: f for n, f in G.names(P) if n.startswith(("R73 短絡", "R8 短絡", "U7 の GND 開放（出力が全部 L", "U7 PF の出力が L", "R6 短絡", "R36 開放", "R7 開放", "R15 開放", "Q6 短絡（G-D"))}
CAPS = [("いまの図", 352, 25), ("", 1088, 10), ("", 1600, 10), ("", 2176, 10), ("", 3200, 10)]      # 悪い側の合成の値（µF, mΩ）
assert len(F) == 10, list(F)
def one(load, c, e, a):
    for k in ("C19", "C20"): C.NEWVAL[k] = c / 2e6 / C.BAD["tol"]
    C.BAD["ej"] = 2 * e; C.LOADS["j10"] = load; return C.worst(a)[1]
base = C.LOADS["j10"]; print(f"### {P}。PWR が L になってから J10 が 5.00 V を切るまで µs（かっこは L になったときの J10 [V]）")
for load in (base, .445):
    print(f"\nJ10 の負荷 {load:g} A\n\n|故障|" + "|".join(f"{n + '（' if n else ''}{c} µF・{e} mΩ{'）' if n else ''}" for n, c, e in CAPS) + "|\n|---|" + "---:|" * len(CAPS))
    for a in F.items(): print(f"|{a[0]}|" + "|".join("前から不許可" if r is None else f"{r[1]:.0f}（{r[0]:.3f}）" for r in (one(load, c, e, a) for _, c, e in CAPS)) + "|", flush=True)
