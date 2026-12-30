"""問い H の答え（2026-12-30）の窓 31 µs で、J10 側の C19・C20 の値を大量に振る。模型と道具は hold_mc.py のまま（hold_mc.py は変えない）。審査前・未採用。

    python -B hold31_mc.py [--torch] [--n=50000] [--card=card.json] [--chunk=1000000]     card.json は hold_mc.py card で作る
    python -B hold31_mc.py confirm worst.json      各組の一番低い 1 通りを、同じ値のまま ngspice で解いて比べる（ngspice が要る）

hold_mc.py と違うのは 3 つ。書込みの終わりを、PWR が L か、止まって 5 µs（D149 の誤った書込みの始まり）の遅いほうから 31 µs（合図 30.5 µs ＋ 遅れ 0.5 µs）と 35 µs で見る。
J10 の負荷は、止まった後に 0.40 A か 0.445 A（EEPROM の形の仮の枠）になる。保持の値の組は 750 µF のまわりを細かくする。分布はどれも仮で、一様。
"""
import json, sys, time
import numpy as np
import hold_mc as M
M.T_END = (31e-6, 35e-6)
SETS = [(c, e) for c in (500, 600, 700, 750, 800, 900, 1000, 1200, 1500) for e in (20, 15, 10, 5)]; LOAD = (.40, .445)
opt = lambda k, d: next((a.split("=", 1)[1] for a in sys.argv if a.startswith(f"--{k}=")), d)
def draw(base, tau, n, rng, c, e, load):
    P = M.draw(base, tau, n, rng, c, e, 1); u = rng.random((2, n)); P["i0"] = np.where(u[0] < .5, 0., u[1] * load); P["di"] = load - P["i0"]; P["at"] = rng.uniform(0, 40e-6, n); return P
def main(xp):
    n = int(opt("n", 50000)); src = opt("card", None)
    if src: j = json.load(open(src, encoding="utf-8")); base, tau = j["base"], j["tau"]
    else: _, base, tau = M.card()
    rng = np.random.default_rng(20261230); t0 = time.time(); worst = []; out = {}
    G = [(load, c, e) for load in LOAD for c, e in SETS]; Ps = [draw(base, tau, n, rng, c, e, load) for load, c, e in G]; P = {k: np.concatenate([q[k] for q in Ps]) for k in M.KEYS}; N = len(P["v"]); parts = []; size = int(opt("chunk", 1000000))
    for i in range(0, N, size): parts.append(M.solve(xp, {k: v[i:i + size] for k, v in P.items()}, tau)); print(f"  {min(i + size, N):,}／{N:,} 通り、{time.time() - t0:.0f} 秒", file=sys.stderr, flush=True)      # 1 刻みごとの手間が大きいので、組をまたいでまとめて解く
    R = {k: np.concatenate([q[k] for q in parts]).reshape(len(G), n) for k in ("ok", "d083", "d105", "t5")}
    for j, (load, c, e) in enumerate(G):
        r = {k: v[j] for k, v in R.items()}; m = r["ok"] > 0; w = int(np.argmin(np.where(m, r["d083"], 9)))
        out[load, c, e] = (r["d083"][m].min(), 100 * (r["d083"][m] < 5).mean(), r["d105"][m].min(), 1e6 * r["t5"][m].min()); worst.append(dict(c=c, e=e, load=load, d083=float(r["d083"][w]), **{k: float(Ps[j][k][w]) for k in M.KEYS}))
    json.dump(worst, open("worst.json", "w")); print(f"[{xp.name}] {len(out)} 組 × {n:,} 通り、{time.time() - t0:.0f} 秒\n")
    for load in LOAD:
        print(f"\n### 止まった後の J10 の負荷 {load:g} A。31 µs 後までの J10 の最低 V（5.00 V を切る割合）／5.00 V を切るまでの最短 µs\n\n|容量 ＼ 直列抵抗|" + "|".join(f"{e} mΩ" for e in (20, 15, 10, 5)) + "|\n|---|" + "---:|" * 4)
        for c in sorted({c for c, _ in SETS}): print(f"|{c} µF|" + "|".join("{0:.4f}（{1}）／{3}".format(q[0], "0" if not q[1] else f"{q[1]:.3f} %", 0, "切らない" if q[3] == float("inf") else f"{q[3]:.0f}") for q in (out[load, c, e] for e in (20, 15, 10, 5))) + "|")
def confirm(path):
    S, base, tau = M.card(); W = [w for w in json.load(open(path)) if w["load"] == .445 and w["e"] in (20, 10)]; R = S.pmap(lambda i: M.spice(S, base, W[i], True), [dict(i=i) for i in range(len(W))])
    print("|J10 側|この模型の最低 V|ngspice の最低 V|差 mV|\n|---|---:|---:|---:|")
    for w, g in zip(W, R): print(f"|{w['c']} µF・{w['e']} mΩ|{w['d083']:.4f}|" + (f"{g['lo'][0]:.4f}|{1e3 * (w['d083'] - g['lo'][0]):+.1f}|" if "lo" in g else "許可が出ていないか、L にならない|—|"))
if __name__ == "__main__": confirm(sys.argv[2]) if sys.argv[1:2] == ["confirm"] else main(M.TH() if "--torch" in sys.argv else M.NP)
