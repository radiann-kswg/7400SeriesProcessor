"""問い H の答え（2026-12-30: 始まっている書込みの合図が閉じるまで J10 を 5.00 V 以上）に要る、J10 側の C19・C20 の値を細かく振る（ngspice）。審査前・未採用。

    JOBS=4 python -B hold31.py            4 コアで約 80 分

hold_step.py の 6 章の続き。出力の設定（8 通り）× 監視のしきい値 2 通り × J10 の負荷が増える時刻 4 通り × 増え方 2 通りを振り、
許可が出ている組で、PWR が L になってから 31 µs 後と 36 µs 後（止まって 5 µs 後に誤って始まった合図の終わり。D149）までの J10 の最低を見る。部品は悪い側。
コンデンサは、J10 までの配線の抵抗 7.5 mΩ の手前に置く（下がりが大きいほうの置き方）。
"""
import sys
import hold_step as H
V = (5.052, 5.055, 5.058, 5.061, 5.065, 5.070, 5.080, 5.100); AT = (.01, 2, 5, 12); LOAD = ((0, .445), (.288, .157)); END = (31, 36)
CAPS = [(750, 10), (1000, 10), (1000, 15), (1500, 10)] if len(sys.argv) < 2 else [tuple(map(float, a.split("/"))) for a in sys.argv[1:]]
rows = []
for c, e in CAPS:
    J = [dict(c=c, esr=e, i0=i, di=d, v=v, low=lo, at=at, far=True, ends=END) for v in V for lo in (False, True) for at in AT for i, d in LOAD]
    R = [(j, r) for j, r in zip(J, H.pmap(H.run, J))]; on = [(j, r) for j, r in R if r["on"] and "tp" in r]; w = {k: min(on, key=lambda q: q[1][k][1]) for k in END}
    show = lambda k: f"{w[k][1][k][1]:.4f} V（設定 {w[k][0]['v']:.3f} V、しきい値は{'一番低い個体' if w[k][0]['low'] else '中心'}、{w[k][0]['i0']:g} → {w[k][0]['i0'] + w[k][0]['di']:g} A、{w[k][0]['at']:g} µs 後）"
    rows.append([f"{c:g} µF・{e:g} mΩ", show(31), show(36), f"{max(r[31][0] for _, r in on):.1f}", f"{len(on)}/{len(R)}"]); print(rows[-1], file=sys.stderr, flush=True)
H.table(["J10 側（悪い側の合成の値）", "31 µs 後までの最低", "36 µs 後までの最低", "下がりの最大 mV（31 µs）", "許可が出ている組"], rows)
