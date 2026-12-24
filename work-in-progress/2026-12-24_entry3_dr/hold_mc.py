"""降圧器が止まった後の J10 の下がりを、式を絞った模型で大量に振って数える（numpy。--torch を付けると PyTorch、GPU があれば GPU）。

    python -B hold_mc.py check [--torch]            hold_step.py（ngspice）と同じ条件を 12 通り解いて、下がりの差を出す（ngspice が要る。4 コアで約 3 分）
    python -B hold_mc.py grid out.npz [--torch] [--n=50000] [--chunk=1000000]
                                                    J10 側の保持の値 60 通りごとに、部品のばらつきと負荷の立上りを n 通り振る
    python -B hold_mc.py report out.npz             grid の結果の表
    python -B hold_mc.py confirm out.npz            grid の保持の値 60 通りのそれぞれで J10 が一番低くなった 1 通りを、同じ値のまま ngspice にかけて比べる（ngspice が要る）
    python -B hold_mc.py card card.json             回路の文から読んだ値を書き出す。ngspice も図も無い機械では grid に --card=card.json を付けて、これを読む

模型: 降圧器が止まった後の、コンデンサ 5 組・コイル 1 個・配線の抵抗・一定の電流の負荷だけの回路（状態 6 個）を台形則で 20 ns ずつ 250 µs まで解く。
D6 は check_entry3.py と同じ式の電流を 1 刻み遅れで入れる。監視は、分圧のコンデンサの遅れ（1 次）と比較器の遅れ（1 次、1.9 µs）だけを持つ。
止まる直前に許可が出ているのは、「無負荷の電圧（出力の設定）が 3 つの監視の上昇のしきい値を超えていて（一度は許可が出た）、止まる直前の電圧が下降のしきい値より上」の組だけ。
書込みの終わりは 2 通り数える: PWR が L になってから 0.83・10.5 µs 後（e）と、D149 の「止まって 5 µs 後に誤って始まる書込み」を入れて、PWR が L か 5 µs の遅いほうから数えた同じ長さ（d）。
値は ../2026-12-23_power_entry3/check_entry3.py が作る回路の文から読む（図と検査は変えない）。降圧器が動いている間の動き・リップル・温度は入っていない。
範囲を絞るための計算で、合否は ngspice と実物で確かめる。
"""
import importlib.util, json, math, re, sys, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
H, T_ALL = 20e-9, 250e-6                                  # 刻みと、見る長さ
TQ = 1.9e-6                                               # 比較器の模型の遅れ（check_dual.py の CMP: 1 kΩ × 1.9 nF）
T_END = (0.83e-6, 10.5e-6)                                # PWR が L になってから書込みが終わるまで（hold_step.py と同じ 2 通り）
KEYS = ("v", "c3", "e3", "c4", "e4", "ccr", "ecr", "ccl", "ecl", "r21", "L", "rl", "r10", "cj", "ej", "far", "iright", "ileft", "i0", "di", "at", "rise", "thv", "thr", "thl")
T_BAD = 5e-6                                              # D149: 止まってから誤った書込みが始まるまで
LINE = 5.0                                                # J10 が守る電圧（D134）


def card():
    """check_entry3.py の悪い側の回路の文から、この模型が使う値を読む。"""
    spec = importlib.util.spec_from_file_location("hold_step", HERE / "hold_step.py"); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
    C = S.C; t = C.net(C.ON + S.STOP, "40.1m", [], step="0.1u", **C.BAD)
    def num(s):
        m = re.fullmatch(r"([-\d.e]+)(m|u|n|p|k)?", s); return float(m[1]) * {"m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "k": 1e3, None: 1}[m[2]]
    def two(name): return num(re.search(rf"^{name} \S+ \S+ (\S+)$", t, re.M)[1])
    load = lambda n: float(re.search(rf"^B{n} \S+ 0 I=([\d.]+)\*", t, re.M)[1])
    par = lambda a, b: a * b / (a + b)
    # VCC から監視へ流れる分: 分圧 3 本と、L を出している比較器の出力 7 本の引き上げ（4.7 kΩ）
    mon = 5.14 * (1 / (two("RR24") + two("RR25")) + 1 / (two("RR45") + two("RR46")) + 1 / (two("RR65") + two("RR66")) + 7 / two("RR44"))
    low = 5.14 * 80 / (two("RR44") + 80)                  # 比較器が L を出しているときの出力の電圧（模型は 80 Ω）
    kv = two("RR46") / (two("RR45") + two("RR46")); kr = two("RR41") / (two("RR40") + two("RR41")); kl = two("RR51") / (two("RR50") + two("RR51"))
    base = dict(v=5.140, c3=two("CC3"), e3=two("RC3e"), c4=two("CC4"), e4=two("RC4e"), ccr=two("Ccr"), ecr=two("Rcr"), ccl=two("Ccl"), ecl=two("Rcl"), r21=two("Rj21"),
                L=two("LL2"), rl=two("RL2"), r10=two("Rj10"), cj=two("CC19") + two("CC20"), ej=two("RC19e") / 2, far=1.0,
                iright=load("right") + mon, ileft=load("left") + 5.0 / two("Rlb"), i0=load("j10"), di=0.0, at=5e-6, rise=10e-9,
                thv=(2.5 + (low - 2.5) * two("RR47") / (two("RR47") + two("RR48"))) / kv, thr=(5.0 + (low - 5.0) * two("RR42") / (two("RR42") + two("RR43"))) / kr,
                thl=(2.5 + (low - 2.5) * two("RR52") / (two("RR52") + two("RR53"))) / kl)
    tau = dict(v=par(two("RR45"), two("RR46")) * two("CC45"), r=par(two("RR40"), two("RR41")) * two("CC40"), l=par(two("RR50"), two("RR51")) * two("CC50"), k=(kv, kr, kl))
    up = lambda ref, a, b, k: (ref + (5.14 - ref) * two(a) / (two(a) + two(b) + two("RR44"))) / k                     # 上昇: 比較器の出力は引き上げ（4.7 kΩ）を通して 5.14 V。個体のしきい値が動くと同じ比で動く
    tau["up"] = [up(2.5, "RR47", "RR48", kv) / base["thv"], up(5.0, "RR42", "RR43", kr) / base["thr"], up(2.5, "RR52", "RR53", kl) / base["thl"]]
    tau["th"] = dict(thv=(C.Vt[0][0], C.Vt[0][2]), thr=(C.D["R"][0][0], C.D["R"][0][2]), thl=(C.D["L"][0][0], C.D["L"][0][2]))    # 下降のしきい値の最小と最大（部品の許容差。check_dual.py の計算）
    return S, base, tau


class NP:
    name = "numpy"
    f = staticmethod(lambda a: np.asarray(a, dtype=np.float64)); zeros = staticmethod(lambda *s: np.zeros(s)); stack = staticmethod(lambda a, d: np.stack(a, d))
    inv = staticmethod(np.linalg.inv); where = staticmethod(np.where); minimum = staticmethod(np.minimum); maximum = staticmethod(np.maximum); exp = staticmethod(np.exp)
    clip = staticmethod(np.clip); eye = staticmethod(lambda n: np.eye(n)); np = staticmethod(lambda a: a); full = staticmethod(lambda n, v: np.full(n, v))


class TH:
    def __init__(s):
        import torch; s.t = torch; s.dev = "cuda" if torch.cuda.is_available() else "cpu"; s.name = f"torch {torch.__version__} {s.dev}"
        s.stack, s.where, s.minimum, s.maximum, s.exp, s.inv = torch.stack, torch.where, torch.minimum, torch.maximum, torch.exp, torch.linalg.inv
    f = lambda s, a: s.t.as_tensor(np.asarray(a, dtype=np.float64), device=s.dev)
    zeros = lambda s, *sh: s.t.zeros(sh, dtype=s.t.float64, device=s.dev); eye = lambda s, n: s.t.eye(n, dtype=s.t.float64, device=s.dev)
    clip = lambda s, a, lo, hi: s.t.clamp(a, lo, hi); np = lambda s, a: a.cpu().numpy(); full = lambda s, n, v: s.t.full((n,), v, dtype=s.t.float64, device=s.dev)


def solve(xp, P, tau):
    """P: KEYS の名前 → 長さ N の配列。戻り: pre・d5・d10・d15（mV）・tl（PWR が L になる時刻。ならなければ inf）・e083・e105（L の後の 2 通りの終わりまでの J10 の最低 V）・d083・d105（L か 5 µs の遅いほうから数えた同じもの）・t5（同じ起点から J10 が 5.00 V を切るまで。切らなければ inf）・idmax（D6 の電流の山）"""
    p = {k: xp.f(P[k]) for k in KEYS}; N = p["v"].shape[0]; far = p["far"] > 0.5
    g3, g4, gcr, gcl, g21, g10, gj = (1 / p[k] for k in ("e3", "e4", "ecr", "ecl", "r21", "r10", "ej"))
    z = xp.zeros(N); gjf = xp.where(far, gj, z); gjn = gj - gjf
    # 節点: VCC・左・コイルの後（VJ10）・J10。コンデンサは far なら VJ10、そうでなければ J10 の端子につく
    G = xp.stack([xp.stack([g3 + g4 + gcr + g21, -g21, z, z], 1), xp.stack([-g21, g21 + gcl, z, z], 1),
                  xp.stack([z, z, g10 + gjf, -g10], 1), xp.stack([z, z, -g10, g10 + gjn], 1)], 1)
    Gi = xp.inv(G)

    def nodes(x, ij, idi):
        b = xp.stack([g3 * x[:, 0] + g4 * x[:, 1] + gcr * x[:, 2] - x[:, 5] + idi - p["iright"], gcl * x[:, 3] - p["ileft"], x[:, 5] - idi + gjf * x[:, 4], gjn * x[:, 4] - ij], 1)
        return (Gi @ b[:, :, None])[:, :, 0]

    def deriv(x, ij, idi):
        n = nodes(x, ij, idi); vj = xp.where(far, n[:, 2], n[:, 3])
        return xp.stack([g3 * (n[:, 0] - x[:, 0]) / p["c3"], g4 * (n[:, 0] - x[:, 1]) / p["c4"], gcr * (n[:, 0] - x[:, 2]) / p["ccr"], gcl * (n[:, 1] - x[:, 3]) / p["ccl"],
                         gj * (vj - x[:, 4]) / p["cj"], (n[:, 0] - n[:, 2] - p["rl"] * x[:, 5]) / p["L"]], 1)

    x0 = xp.zeros(N, 6); f0 = deriv(x0, z, z)                                   # x' = A x + f0 + bj·ij + bd·id
    A = xp.stack([deriv(xp.stack([xp.full(N, 1.0 if i == k else 0.0) for i in range(6)], 1), z, z) - f0 for k in range(6)], 2)
    one = xp.full(N, 1.0); bj = deriv(x0, one, z) - f0; bd = deriv(x0, z, one) - f0
    I = xp.eye(6)[None]; Mi = xp.inv(I - A * (H / 2)); M1 = Mi @ (I + A * (H / 2)); M2 = Mi * H
    # 止まる前: VCC は設定の値、コイルには J10 の負荷の電流
    vj10 = p["v"] - p["rl"] * p["i0"]; j10 = vj10 - p["r10"] * p["i0"]; left = p["v"] - p["r21"] * p["ileft"]; vcap = xp.where(far, vj10, j10)
    x = xp.stack([p["v"], p["v"], p["v"], left, vcap, p["i0"]], 1)
    fv, fr, fl = p["v"] + 0, j10 + 0, left + 0; q = xp.stack([one, one, one], 1); pre = j10 + 0
    inf = xp.full(N, math.inf); tl = inf + 0; low = j10 + 0; idi = z + 0; idmax = z + 0; out = {}
    marks = {round(u * 1e-6 / H): f"d{u}" for u in (5, 10, 15)}; e = [j10 + 0 for _ in range(4)]; t5 = inf + 0
    for k in range(round(T_ALL / H)):
        t = k * H; ij = p["i0"] + p["di"] * xp.clip((t + H / 2 - p["at"]) / p["rise"], 0.0, 1.0)
        x = (M1 @ x[:, :, None] + M2 @ (f0 + bj * ij[:, None] + bd * idi[:, None])[:, :, None])[:, :, 0]
        ij1 = p["i0"] + p["di"] * xp.clip((t + H - p["at"]) / p["rise"], 0.0, 1.0); n = nodes(x, ij1, idi); t += H
        idi = 2e-6 * (xp.exp(xp.clip((n[:, 2] - n[:, 0]) / (1.05 * 0.025865), -5.0, 30.0)) - 1); idmax = xp.maximum(idmax, idi)   # DS: IS 2 µA、N 1.05（直列 0.04 Ω は入れない）
        fv = fv + (n[:, 0] - fv) * (H / tau["v"]); fr = fr + (n[:, 3] - fr) * (H / tau["r"]); fl = fl + (n[:, 1] - fl) * (H / tau["l"])
        d = xp.stack([(fv - p["thv"]) * tau["k"][0], (fr - p["thr"]) * tau["k"][1], (fl - p["thl"]) * tau["k"][2]], 1)                # 比較器の入力の差（分圧の後）
        q = q + (1 / (1 + xp.exp(xp.clip(-d / 0.2e-3, -40.0, 40.0))) - q) * (H / TQ)                                                  # CMP の模型と同じ: 0.2 mV の幅で切り替わり、1.9 µs の 1 次遅れ
        tl = xp.where((tl == inf) & (q.min(1) < 0.5 if xp is NP else q.min(1).values < 0.5), xp.full(N, t), tl)
        low = xp.minimum(low, n[:, 3])
        s0 = xp.where(tl > T_BAD, tl, xp.full(N, T_BAD)); t5 = xp.where((t5 == inf) & (t >= s0) & (low < LINE), t - s0, t5)
        for i, end in enumerate(T_END): e[i + 2] = xp.where(t <= s0 + end + 0.5e-6, xp.minimum(e[i + 2], n[:, 3]), e[i + 2])
        for i, end in enumerate(T_END): e[i] = xp.where(t <= tl + end + 0.5e-6, xp.minimum(e[i], n[:, 3]), e[i])     # hold_step.py と同じく 0.5 µs 先まで含める
        if k + 1 in marks: out[marks[k + 1]] = 1e3 * (pre - low)
    u = tau["up"]; ok = (p["v"] > p["thv"]) & (j10 > p["thr"]) & (left > p["thl"]); was = (p["v"] > p["thv"] * u[0]) & (p["v"] > p["thr"] * u[1]) & (p["v"] > p["thl"] * u[2])
    out.update(pre=pre, tl=tl, e083=e[0], e105=e[1], d083=e[2], d105=e[3], t5=t5, idmax=idmax, fall=xp.where(ok, one, z), ok=xp.where(ok & was, one, z))     # ok: 止まる直前に許可が出ている。fall: 戻り幅を見ない前の数え方
    return {k: xp.np(v) for k, v in out.items()}


def cases(base, **over):
    """同じ長さの配列か 1 個の値を、KEYS の全部に広げる"""
    n = max([np.size(v) for v in over.values()] + [1]); return {k: np.broadcast_to(np.asarray(over.get(k, base[k]), dtype=np.float64), (n,)).copy() for k in KEYS}


def check(xp):
    S, base, tau = card(); bad = S.C.BAD; tol = bad["tol"]
    print(f"[{xp.name}] 読んだ値: " + "、".join(f"{k} {base[k]:.4g}" for k in ("c3", "e3", "ccr", "ccl", "r21", "L", "rl", "r10", "iright", "ileft", "thv", "thr", "thl")) + "、遅れ " + "・".join(f"{1e6*tau[k]:.2f}" for k in "vrl") + " µs")
    A = [dict(c=352, esr=25), dict(c=352, esr=25, far=True), dict(c=352, esr=5), dict(c=1000, esr=5), dict(c=2200, esr=2), dict(c=1000, esr=5, at=0.0), dict(c=352, esr=25, at=10.0),
         dict(c=352, esr=25, rise=5.0), dict(c=1000, esr=5, i0=0.545, di=0.255), dict(c=352, esr=25, i0=0.545, di=0.0), dict(c=352, esr=25, di=0.40), dict(c=1000, esr=5, v=5.060)]
    ref = S.pmap(S.run, A)
    P = cases(base, cj=[a["c"] * 1e-6 for a in A], ej=[a["esr"] * 1e-3 for a in A], far=[float(a.get("far", False)) for a in A], i0=[a.get("i0", 0.0) for a in A], di=[a.get("di", 0.80) for a in A],
              at=[a.get("at", 5.0) * 1e-6 for a in A], rise=[a.get("rise", 0.01) * 1e-6 for a in A], v=[a.get("v", 5.140) for a in A])
    r = solve(xp, P, tau); fix = late = lo = hi = 0.0
    print("\n|条件|15 µs まで mV（ngspice／この模型）|PWR が L µs|L の 0.83 µs 後まで mV|L の 10.5 µs 後まで mV|")
    print("|---|---:|---:|---:|---:|")
    for i, (a, s) in enumerate(zip(A, ref)):
        d = [(s["d"][15], r["d15"][i]), (s.get("tp", math.inf), 1e6 * r["tl"][i]), (s[0.83][0], 1e3 * (r["pre"][i] - r["e083"][i])), (s[10.5][0], 1e3 * (r["pre"][i] - r["e105"][i]))]
        fix = max(fix, abs(d[0][0] - d[0][1])); late = max(late, abs(d[1][0] - d[1][1])); lo = min(lo, *(w - u for u, w in d[2:])); hi = max(hi, *(w - u for u, w in d[2:]))
        print("|" + "、".join(f"{k} {v}" for k, v in a.items()) + "|" + "|".join(f"{u:.1f}／{w:.1f}" for u, w in d) + "|")
    print(f"\n15 µs までの下がりの差は最大 {fix:.2f} mV、PWR が L になる時刻の差は最大 {late:.2f} µs。L の後の窓は、この模型 − ngspice が {lo:+.2f}〜{hi:+.2f} mV"
          f"（hold_step.py は 0.5 µs 刻みの標本で窓の終わりを切り捨てるので、この模型の方が長く見る）。D6 の電流の山 {1e3*r['idmax'].max():.1f} mA")
    return fix < 0.5 and late < 0.2 and -0.5 < lo and hi < 3.5


GRID = [(c, e, far) for far in (0, 1) for c in (352, 500, 750, 1000, 1500, 2200) for e in (25, 15, 10, 5, 2)]


def draw(base, tau, n, rng, c, e, far):
    """仮の分布（どれも一様）。c・e は hold_step.py と同じ「悪い側の合成の値」で、容量はそこから +50 % まで、直列抵抗はその 0.3〜1 倍を振る。
    出力の設定は 5.05〜5.15 V（合わせた値 5.140 V から下がった個体・状態も含める）、監視のしきい値は許容差の幅、負荷の立上りは止まって 0〜100 µs 後。"""
    u = lambda lo, hi: rng.uniform(lo, hi, n); i0 = np.where(rng.random(n) < 0.5, 0.0, u(0.0, 0.545)); th = tau["th"]
    return cases(base, cj=c * 1e-6 * u(1.0, 1.5), ej=e * 1e-3 * u(0.3, 1.0), far=float(far), c3=base["c3"] * u(1.0, 1.5), e3=u(0.010, 0.050), ccr=base["ccr"] * u(0.8, 1.2), ccl=base["ccl"] * u(0.8, 1.2),
                 r21=u(0.040, 0.070), L=base["L"] * u(1.0, 1.7), rl=u(0.010, 0.020), r10=u(0.005, 0.010), v=u(5.050, 5.150), iright=base["iright"] * u(0.5, 1.0), ileft=base["ileft"] * u(0.5, 1.0),
                 i0=i0, di=0.80 - i0, at=u(0.0, 100e-6), rise=10 ** u(-8, math.log10(5e-6)), **{k: u(*th[k]) for k in ("thv", "thr", "thl")})


def grid(xp, path, n, src=None, chunk=1000000):
    if src: j = json.loads(Path(src).read_text(encoding="utf-8")); base, tau = j["base"], j["tau"]
    else: S, base, tau = card()
    rng = np.random.default_rng(20261224); t0 = time.time(); Ps = [draw(base, tau, n, rng, c, e, far) for c, e, far in GRID]
    P = {k: np.concatenate([q[k] for q in Ps]) for k in KEYS}; N = len(P["v"]); parts = []                 # 刻みごとの手間が大きいので、保持の値をまたいでまとめて解く
    for i in range(0, N, chunk):
        parts.append(solve(xp, {k: v[i:i + chunk] for k, v in P.items()}, tau)); print(f"  {min(i + chunk, N):,}／{N:,} 通り、{time.time() - t0:.0f} 秒", flush=True)
    r = {k: np.concatenate([q[k] for q in parts]).reshape(len(GRID), n) for k in ("tl", "e083", "e105", "d083", "d105", "t5", "pre", "ok", "fall", "idmax")}; r["v"] = P["v"].reshape(len(GRID), n)
    w = np.argmin(np.where(r["ok"] > 0, r["d105"], 9), 1)                                                  # 許可が出ている中で J10 が一番低くなる 1 通り
    keep = [[Ps[i][k][w[i]] for k in KEYS] + [r["d083"][i, w[i]], r["d105"][i, w[i]], r["tl"][i, w[i]]] for i in range(len(GRID))]
    np.savez_compressed(path, grid=np.array(GRID), worst=np.array(keep), keys=np.array(KEYS), **{k: v.astype(np.float32) for k, v in r.items()}); print(f"[{xp.name}] {len(GRID)} × {n:,} 通り、{time.time() - t0:.0f} 秒 → {path}")


def report(path):
    z = np.load(path); G = z["grid"]; ok = z["ok"] > 0; n = ok.shape[1]; W = z["worst"]; K = list(z["keys"])
    print(f"保持の値 {len(G)} 通り × {n:,} 通り（うち止まる直前に許可が出ているもの {100 * ok.mean():.1f} %。戻り幅を見ない前の数え方では {100 * (z['fall'] > 0).mean():.1f} %）。J10 の最低は、許可が出ている中で、書込みが終わるまでに見た値。D149 込み = 止まって 5 µs 後に始まる誤った書込みも入れて、PWR が L か 5 µs の遅いほうから数えたもの。D6 の電流の山は最大 {1e3 * z['idmax'].max():.0f} mA")
    for far in (0, 1):
        print(f"\n### コンデンサを{'J10 までの配線（5〜10 mΩ）の手前に置く' if far else 'J10 の端子の横に置く'}\n")
        print("|合成の値（悪い側）|PWR が L µs（最小〜最大）|0.83 µs 後まで: 最低 V|同、D149 込み|10.5 µs 後まで: 最低 V|5.00 V を切る割合|同、D149 込み: 最低 V|5.00 V を切る割合|D149 込みの起点から 5.00 V を切るまで: 最小 µs|一番低い 1 通り（設定 V・立上り µs 後・立上りの時間 µs・始めの負荷 A）|")
        print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
        for i, (c, e, f) in enumerate(G):
            if f != far: continue
            m = ok[i]; a, b, da, db, t5, tl = (z[k][i][m] for k in ("e083", "e105", "d083", "d105", "t5", "tl")); pc = lambda q: f"{100 * q.mean():.3f} %" if q.any() else "0"; w = dict(zip(K, W[i]))
            print(f"|{c} µF・{e} mΩ|{1e6*tl.min():.1f}〜{1e6*tl.max():.1f}|{a.min():.4f}|{da.min():.4f}|{b.min():.4f}|{pc(b < 5)}|{db.min():.4f}|{pc(db < 5)}|{1e6*t5.min():.1f}|{w['v']:.3f}・{1e6*w['at']:.1f}・{1e6*w['rise']:.2f}・{w['i0']:.2f}|")


def spice(S, base, w, far):
    """grid の 1 通り（部品の値・負荷・監視のしきい値まで）を hold_step.py と同じ回路の文に写して ngspice で解く。
    しきい値は、分圧の上側の抵抗（監視 2 組とも）を比で動かして合わせる。2 回走らせる: PWR が L になる時刻 → その後の窓（この模型と同じく 0.5 µs 先まで）の J10 の最低。"""
    C = S.C; sw = S.swap1
    def go(meas):
        t = C.net(C.ON + S.STOP, "40.27m", [".meas tran pre FIND V(j10) AT=39.99m", ".meas tran pb FIND V(pwr) AT=39.99m", *meas], step="0.1u", **C.BAD, v=round(w["v"], 5))
        t = S.patch(t, 1e6 * w["cj"], 1e3 * w["ej"], None, far)
        for name in ("RC3e e3", "CC3 c3", "Ccr ccr", "Ccl ccl", "Rj21 r21", "LL2 L", "RL2 rl", "Rj10 r10"):
            name, k = name.split(); t = sw(t, rf"^{name} (\S+) (\S+) \S+$", rf"{name} \1 \2 {w[k]:.6e}")
        for name, k in (("right vcc", "iright"), ("left left", "ileft")):                                  # 負荷は、模型が足している分（監視・ブリーダ）を除いた差だけ動かす
            t = re.sub(rf"^B{name} 0 I=([\d.]+)\*", lambda m: f"B{name} 0 I={float(m[1]) + w[k] - base[k]:.5f}*", t, flags=re.M)
        for k, pairs in (("thv", ("45 46", "65 66")), ("thr", ("40 41", "60 61")), ("thl", ("50 51", "70 71"))):
            for up, dn in (q.split() for q in pairs):
                ru, rd = (float(re.search(rf"^RR{n} \S+ \S+ (\S+)$", t, re.M)[1]) for n in (up, dn)); kk = rd / (ru + rd) * base[k] / w[k]
                t = sw(t, rf"^RR{up} (\S+) (\S+) \S+$", rf"RR{up} \1 \2 {rd * (1 / kk - 1):.4f}")
        at, rise = 1e6 * w["at"], 1e6 * w["rise"]
        return C.sim(sw(t, r"^Bj10 j10 0 I=[\d.]+\*", f"Vstep step 0 PWL(0 0 {40 + at/1000:.6f}m 0 {40 + (at + rise)/1000:.6f}m {w['di']:.4f})\nBj10 j10 0 I=({w['i0']:.4f}+V(step))*"))
    g = go([".meas tran tp WHEN V(pwr)=2.5 FALL=1 TD=40m"])
    if g["pb"] < 2.5 or "tp" not in g: return dict(pre=g["pre"], on=g["pb"] > 2.5)
    tl = 1e6 * (g["tp"] - .04); h = go([f".meas tran m{i} MIN V(j10) FROM=40m TO={40 + (max(tl, 1e6 * T_BAD) + 1e6 * e + .5) / 1000:.6f}m" for i, e in enumerate(T_END)])
    return dict(pre=g["pre"], on=True, tl=tl, lo=[h["m0"], h["m1"]])


def confirm(path):
    """grid の 60 通りのそれぞれで J10 が一番低くなった 1 通りを、同じ値のまま ngspice で解いて比べる"""
    S, base, tau = card(); z = np.load(path); G = z["grid"]; K = list(z["keys"]) + ["d083", "d105", "tl"]; W = [dict(zip(K, map(float, r))) for r in z["worst"]]
    ref = S.pmap(lambda i: spice(S, base, W[i], bool(G[i][2])), [dict(i=i) for i in range(len(G))]); d = []; off = 0
    print("grid の保持の値 60 通りのそれぞれで、J10 が一番低くなった 1 通りを、部品・負荷・しきい値とも同じ値で ngspice にかけた（左: この模型、右: ngspice）\n")
    print("|J10 側（悪い側の合成の値）|設定 V・始めの負荷 A・立上り µs 後・立上りの時間 µs|PWR が L µs|D149 込み 0.83 µs 後までの最低 V|同 10.5 µs 後まで|差 mV（模型 − ngspice）|")
    print("|---|---|---:|---:|---:|---:|")
    for (c, e, far), w, g in zip(G, W, ref):
        head = f"|{c} µF・{e} mΩ、{'配線の手前' if far else '端子の横'}|{w['v']:.3f}・{w['i0']:.2f}・{1e6*w['at']:.1f}・{1e6*w['rise']:.2f}|"
        if not g["on"]: off += 1; print(head + "ngspice では止まる直前に許可が出ていない|—|—|—|"); continue
        if "tl" not in g: off += 1; print(head + "ngspice では 270 µs までに PWR が L にならない|—|—|—|"); continue
        x = [1e3 * (w["d083"] - g["lo"][0]), 1e3 * (w["d105"] - g["lo"][1])]; d += x
        print(head + f"{1e6*w['tl']:.1f}／{g['tl']:.1f}|{w['d083']:.4f}／{g['lo'][0]:.4f}|{w['d105']:.4f}／{g['lo'][1]:.4f}|{x[0]:+.1f}／{x[1]:+.1f}|")
    print(f"\n比べられた {len(d)//2} 通りで、最低の電圧の差（模型 − ngspice）は {min(d):+.1f}〜{max(d):+.1f} mV。ngspice で許可が出ていない・L にならないもの {off} 通り")
    return max(map(abs, d)) < 3.0


if __name__ == "__main__":
    opts = [a for a in sys.argv[1:] if a.startswith("--")]; argv = [a for a in sys.argv[1:] if not a.startswith("--")]; xp = TH() if "--torch" in opts else NP
    if argv[:1] == ["check"]: raise SystemExit(not check(xp))
    if argv[:1] == ["grid"]: grid(xp, argv[1], int(next((a[4:] for a in opts if a.startswith("--n=")), 50000)), next((a[7:] for a in opts if a.startswith("--card=")), None), int(next((a[8:] for a in opts if a.startswith("--chunk=")), 1000000))); report(argv[1])
    elif argv[:1] == ["card"]: S, base, tau = card(); Path(argv[1]).write_text(json.dumps(dict(base=base, tau=tau), indent=2), encoding="utf-8", newline="\n")
    elif argv[:1] == ["report"]: report(argv[1])
    elif argv[:1] == ["confirm"]: raise SystemExit(not confirm(argv[1]))
    else: print(__doc__)
