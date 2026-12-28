"""違う差し方の傾きの余裕を、横のずれ・回転・寸法の誤差を重ねて総当たりする。GPU（PyTorch）でも CPU でも同じ式で動く。
python tilt_gpu.py check <tilt.c の結果.json>   tilt.c と同じ姿勢・同じ点で 121 対を計算し、比べる
python tilt_gpu.py guard                        Codex の別の計算と同じ条件で 1 回
python tilt_gpu.py scan parts.json [p:q …]      縁の置き方の升目 × 回転 × 誤差の組で、いちばん長い距離と、入口に届く傾きを出す

考え方は tilt.c と同じ。筒の縁が輪とソケットの上面に載り、載る所の凸包から「端子の近くへ来たピン」までの距離 d のぶん、てこで下がる。
届く傾き = atan(入口までの残り ÷ d)。残りは高さの寸法だけで決まるので、部品の型番が決まったら、寸法を替えて割り直すだけでよい。
見ていない当たり（筒の側面と輪の内壁、切り欠きの天井、ボス）は支えに数えない。どれも止まる向きなので、答えは厳しい側に出る。
傾けたときに縁とピンの先が横へずれる分は、ピンを近いとみなす距離を SLIDE × sin(傾き) だけ広げて入れる（縁とピンの先の高さの差は SLIDE）。"""
import itertools, json, math, os, sys, time
import torch
import shell_geom as g

DEV = os.environ.get("TILT_DEV") or ("cuda" if torch.cuda.is_available() else "cpu")
if DEV == "cuda": torch.cuda.set_per_process_memory_fraction(4e9/torch.cuda.get_device_properties(0).total_memory)     # 使い回しの分も入れて 4 GB まで（ほかの計算と分け合うため）
CHUNK = 6e7 if DEV == "cuda" else 2e7                   # 1 回に置く要素の数（float32 で 0.24 GB。中間の値を合わせて VRAM 3 GB ほど）
P, HY, NM = g.P, g.HY, list(g.N)
CODE = {tuple(k.split(":")): tuple(v) for k, v in json.load(open("code.json")).items()}
E = 0.001
SLIDE = g.SKIRT - g.PIN_OUT
T = lambda x: torch.as_tensor(x, dtype=torch.float32, device=DEV)
# 寸法（mm）。e: 囲いの面ごとの太り（負は痩せ）、end・half: ソケットの端の張出しと幅の半分、hole: 端子の口の幅の半分（支えに数えない。0 で口なし）、
# near: ピンが端子の中心からこの距離までに来る所を危ないとみなす、ring・head: 輪とソケット、筒とヘッダの芯のずれ（各軸 ±）
BASE = dict(e=0.0, end=1.27, half=2.54, hole=0.0, near=0.9, ring=0.0, head=0.0, pit=3.8)

def rim(c, d, st=0.6, lines=3):
    """筒の縁の点（カードの座標）。厚さの方向に lines 本、長さの方向に st 刻み。切り欠きは除く。"""
    e, L, r, out = d["e"], g.L(c), g.ribs(c, CODE), []
    si, so = (g.END - e, g.SI[1] - e, g.SI[2] + e), (g.SO[0] + e, g.SO[1] + e, g.SO[2] - e)
    for w in range(lines):
        ex, yf, yb = (a + (b - a)*w/(lines - 1) for a, b in zip(si, so)); m = int((L + 2*ex)/st) + 1
        for i in range(m + 1):
            x = -ex + (L + 2*ex)*i/m
            for s, y in (("F", yf), ("B", yb)):
                if not any(f == s and abs(x - a) < g.SLOT_W/2 - e + E for a, f in r): out.append((x, y))
        m = int((yf - yb)/st) + 1
        for i in range(1, m): y = yb + (yf - yb)*i/m; out += [(-ex, y), (L + ex, y)]
    return T(out)

def hit(c, x, y, d, sx=0.0, sy=0.0):
    """スロット c の輪・突起・ソケットの上面に載るか。sx, sy は輪に対するソケットのずれ。境目ちょうどは載らない（支えを E だけ小さく見る。tilt.c と同じ）。"""
    e, L = d["e"], g.L(c); u, v = x - sx, y - sy
    sock = (u >= -d["end"] + E) & (u <= L + d["end"] - E) & ((v - HY).abs() <= d["half"] - E)
    if d["hole"]:
        a, b = u - P*(u/P).round().clamp(0, g.N[c]//2 - 1), v + P*(-v/P).round().clamp(0, 1); sock &= (a.abs() >= d["hole"]) | (b.abs() >= d["hole"])
    e -= E; ri, ro = (g.RI[0] - e, g.RI[1] - e, g.RI[2] + e), (g.RO[0] + e, g.RO[1] - e); n = g.NOTCH.get(c, (99, 99))
    top = ~((x > -ri[0]) & (x < L + ri[0]) & (y < ri[1]) & (y > ri[2])) & ~((y <= ri[2]) & (x > n[0] - E) & (x < n[1] + E))
    for a, f in g.ribs(c, CODE): top |= ((x - a).abs() <= g.RIB_W/2 + e) & ((y >= g.SI[1] - e + .2) if f == "F" else (y <= g.SI[2] + e - .2))
    top &= (x >= -g.EX_L + E) & (x <= L + g.EX_R - E) & (y <= ro[0]) & (y >= ro[1])
    if d["pit"]:
        for a in (g.H1X, L + g.H2X): top &= torch.hypot(x - a, y - HY) >= d["pit"] - e
    return sock | top

def pins(c): return T([(P*(i//2), -P*(i % 2)) for i in range(g.N[c])])
def turn(a): a = math.radians(a); return T([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])       # 行ベクトルに右から掛ける
def near_seg(a, b):
    """原点にいちばん近い、線分 ab の点。"""
    s = b - a; k = (-(a*s).sum(1)/(s*s).sum(1).clamp_min(1e-12)).clamp(0, 1); return a + k[:, None]*s

def pose(a, t, sx=0.0, sy=0.0):
    """置き方の表。1 行が (cos, sin, 横, 縦, ソケットのずれ x, y)。カードを a 度回してから t へ動かす。"""
    a = math.radians(a); return torch.cat([T([[math.cos(a), math.sin(a)]]).expand(len(t), -1), t, T([[sx, sy]]).expand(len(t), -1)], 1)

def put(w, r):
    """カードの点 r を、置き方 w ごとにスロットの座標へ。"""
    x, y = r[:, 0], r[:, 1]; return w[:, :1]*x - w[:, 1:2]*y + w[:, 2:3], w[:, 1:2]*x + w[:, :1]*y + w[:, 3:4]

def levers(q, r, c, w, near, d, floor=0.0):
    """置き方 w のそれぞれで、近いピン（near、置き方 × ピン）から支えの凸包までの距離を測り、いちばん長いものを返す。返す値は (距離, 置き方の番号)。
    計算はカードの座標で、GJK 法による（決まった向きだけで測ると、支えが長いときに短く出る）。floor を超え得ない組は途中で捨てる。"""
    top, at, m = floor, -1, max(1, int(CHUNK/len(r))); cr = lambda y, z: y[:, 0]*z[:, 1] - y[:, 1]*z[:, 0]
    for k in range(0, len(w), m):
        h = hit(q, *put(w[k:k + m], r), d, w[k:k + m, 4:5], w[k:k + m, 5:6]); full = ~h.any(1)
        if full.any(): return math.inf, k + int(full.nonzero()[0, 0])
        i, j = near[k:k + m].nonzero(as_tuple=True); o = c[j]; a = r[h.int().argmax(1)[i]] - o; b = v = a
        for n in range(40):
            x = torch.cat([torch.where(h[ii], vv @ r.T, math.inf).argmin(1) for ii, vv in zip(i.split(m), v.split(m))]); p = r[x] - o
            vv = (v*v).sum(1); end = (vv - (v*p).sum(1) <= 1e-5*vv + 1e-6) | (n == 39); z = torch.where(end, vv, 0.); l = int(z.argmax()); u = math.sqrt(float(z[l]))
            if u > top: top, at = u, k + int(i[l])
            ab, bp, pa = cr(a, b), cr(b, p), cr(p, a); inside = ((ab + bp + pa).abs() > 1e-9) & (((ab >= 0) & (bp >= 0) & (pa >= 0)) | ((ab <= 0) & (bp <= 0) & (pa <= 0)))
            va, vb = near_seg(a, p), near_seg(b, p); fa = ((va*va).sum(1) <= (vb*vb).sum(1))[:, None]; a, v, b = torch.where(fa, a, b), torch.where(fa, va, vb), p
            keep = (~end & ~inside & ((v*v).sum(1) > top*top)).nonzero()[:, 0]                # |v| は距離の上の限り
            if not len(keep): break
            i, o, a, b, v = i[keep], o[keep], a[keep], b[keep], v[keep]
    return top, at

def check(path):
    """tilt.c（-DPOCKET=3.8f）の fine=1（0°・180° の前後 3°）と、同じ姿勢だけを計算する。"""
    ref = json.load(open(path)); d = dict(BASE); o = T([(x, y) for y in (-.5, 0, .5) for x in (-.5, 0, .5)]); rows = []; t0 = time.time()
    for p, q in itertools.product(NM, NM):
        r, c, k0 = rim(p, d), pins(p), pins(q); i, j = (z.reshape(-1) for z in torch.meshgrid(torch.arange(len(c), device=DEV), torch.arange(len(k0), device=DEV), indexing="ij")); w, near = [], []
        for a in [b + s for b in (0, 180) for s in range(-3, 4)]:
            t = (k0[j] - (c @ turn(a))[i])[:, None] + o; ok = (i != j) if p == q and a < 90 else i >= 0
            w.append(pose(a, t[ok].reshape(-1, 2))); near.append(torch.nn.functional.one_hot(i[ok], len(c)).bool().repeat_interleave(9, 0))
        far = levers(q, r, c, torch.cat(w), torch.cat(near), d)[0]
        low = 90 if far <= 0 else 0 if math.isinf(far) else math.degrees(math.atan(g.LEAD/far))
        rows.append((abs(low - ref[f"{p} {q}"]), f"{p}→{q}: tilt.c {ref[f'{p} {q}']}、ここ {low:.3f}"))
    rows.sort(reverse=True); print(f"{DEV}: {len(rows)} 対、{time.time() - t0:.1f} 秒。差が 0.02° を超える対 {sum(w > .02 for w, _ in rows)}。大きい順:"); print("\n".join(f"  {w:.3f}  {m}" for w, m in rows[:12]))
    return rows[0][0]

def scan(p, q, d, step=0.1, yaw=(0,), st=0.2):
    """カード p をスロット q へ。返す値は (距離, 回転, 置き方, ソケットのずれ, 置き方の数)。"""
    r, c, k0 = rim(p, d, st), pins(p), pins(q); I = torch.arange(len(c), device=DEV); s = lambda v: [(0., 0.)] + [z for z in itertools.product((-v, v), repeat=2) if v]; W, N = [], []
    for a in [b + y for b in (0, 180) for y in yaw]:
        m = c @ turn(a); ax = [torch.arange(math.floor(float(l)/step), math.ceil(float(h)/step) + 1, device=DEV)*step for l, h in zip(k0.amin(0) - m.amax(0) - 1.5, k0.amax(0) - m.amin(0) + 1.5)]
        t = torch.cartesian_prod(*ax)
        for sx, sy in s(d["ring"]):
            near = torch.zeros(len(t), len(c), dtype=torch.bool, device=DEV)
            for hx, hy in s(d["head"]):                                                  # ヘッダのずれは、縁に対するピンの位置だけを動かす。近いピンの和を取り、距離には後で足す
                x, y = t[:, :1] + m[:, 0] + hx - sx, t[:, 1:] + m[:, 1] + hy - sy; u, e = (x/P).round().clamp(0, g.N[q]//2 - 1), (-y/P).round().clamp(0, 1)
                z = torch.hypot(x - P*u, y + P*e) < d["near"]; near |= z & ((2*u + e) != I) if p == q and abs(a) < 90 else z
            k = near.any(1); W.append(pose(a, t[k], sx, sy)); N.append(near[k])
    w, near = torch.cat(W), torch.cat(N); k = torch.randperm(len(w), device=DEV, generator=torch.Generator(DEV).manual_seed(0)); w, near = w[k], near[k]     # 混ぜておくと、早く長い距離が見つかり、残りを捨てやすい
    v, i = levers(q, r, c, w, near, d); z = w[max(i, 0)].tolist()
    return (v + math.hypot(d["head"], d["head"]) if v > 0 else -9.0), round(math.degrees(math.atan2(z[1], z[0]))), tuple(z[2:4]), tuple(round(u, 2) for u in z[4:]), len(w)

def side(q, r, c, t, near, d):
    """左右の傾きだけを見る。近いピンが、支えの左右の端からどれだけ出ているか。"""
    h = hit(q, r[:, 0] + t[:, :1], r[:, 1] + t[:, 1:], d); x = r[:, 0]; hi, lo = torch.where(h, x, -math.inf).amax(1), torch.where(h, x, math.inf).amin(1)
    v = torch.where(near, torch.maximum(c[:, 0] - hi[:, None], lo[:, None] - c[:, 0]), -math.inf).amax(1); i = v.argmax(); return float(v[i]), tuple(round(z, 2) for z in t[i].tolist())

def guard():
    """Codex の別の計算（guard_wide.csv、2026-12-22）と同じ条件: 先行 6 枚どうし、左右の傾きだけ、ソケットは中央の帯だけを支えに数え、ソケットの上の全部のピンを見る。"""
    six = ("acc", "alu8", "ram", "rsel", "mul", "reg8_574")
    for name, d, o, lead, w in (("誤差なし", {**BASE, "end": 1.0, "half": 0.4}, [(0, 0)], 1.96, .32),
                                ("誤差を重ねる", {**BASE, "e": -.1, "end": .9, "half": .3}, [(0, 0)] + list(itertools.product((-.2, .2), repeat=2)), .45, .36)):
        top = (-9.0,)
        for p, q, b in itertools.product(six, six, (0, 180)):
            M = turn(b); r, c = rim(p, d, .1) @ M, pins(p) @ M
            t = [(x + u + (g.L(p) if b else 0), y + v - (P if b else 0)) for x in {0, g.L(q) - g.L(p)} for x, y in ((x, 0), (x + P, 0), (x - P, 0), (x, P), (x, -P)) if p != q or b or x or y for u, v in o]
            t = T(t); near = ((t[:, :1] + c[:, 0]) >= -2.3) & ((t[:, :1] + c[:, 0]) <= g.L(q) + 2.3); v, at = side(q, r, c, t, near, d)
            top = max(top, (v, p, q, b, at))
        print(name, top, " 水平からの残り:", {a: round(lead - (top[0] + w)*math.sin(math.radians(a)), 3) for a in (.25, .5, 1)}, flush=True)

def left(k):
    """高さの寸法から、縁が載ったときの、ピンの先から入口までの残り（悪い側）。輪に載るときとソケットに載るときの小さいほう。"""
    pin, sock = k["pin_out"] + k["pin_out_tol"] + k["header_float"], k["sock_h"] + k["sock_h_tol"] + k["sock_float"]; s = k["skirt"] - k["skirt_tol"]
    return min(k["ring_h"] - k["ring_h_tol"] + s - pin - sock, s - pin)

def report(path, pairs):
    """寸法.json の場合ごとに、全部の対でいちばん長い距離と、届く傾きを出す。"""
    k = json.load(open(path, encoding="utf8")); slide = SLIDE*math.sin(math.radians(k["tilt_max"])); L = {n: left({**k["heights"], **h}) for n, h in k["height_cases"].items()}
    print("入口までの残り（mm）:", {n: round(v, 2) for n, v in L.items()})
    for n, c in k["cases"].items():
        c = dict(c); yaw, step, st = c.pop("yaw", [0]), c.pop("step", .1), c.pop("st", .2); d = {**BASE, **c}; d["near"] += slide; t0 = time.time(); rows = []
        for p, q in pairs: rows.append((*scan(p, q, d, step, yaw, st), p, q))
        rows.sort(key=lambda r: -r[0]); f = rows[0][0] + slide; drop = [r for r in rows if math.isinf(r[0])]
        print(f"■ {n}（{c}、回転 {yaw}、升目 {step}）{len(pairs)} 対、置き方 {sum(r[4] for r in rows):,}、{time.time() - t0:.0f} 秒"); print(f"  輪の中へ落ちる対 {len(drop)}", [(r[-2], r[-1], r[1]) for r in drop[:6]])
        far = next((r[0] for r in rows if not math.isinf(r[0])), 0) + slide; print(f"  距離の最大 {far:.2f} mm → 届く傾き", {m: round(math.degrees(math.atan(v/far)), 2) for m, v in L.items()})
        for r in [r for r in rows if not math.isinf(r[0])][:4]: print(f"    {r[0]:.2f}  {r[-2]}→{r[-1]} 向き {r[1]}° 置き方 ({r[2][0]:.2f}, {r[2][1]:.2f}) ソケットのずれ {r[3]}", flush=True)

if __name__ == "__main__":
    m, a = sys.argv[1], sys.argv[2:]
    if m == "check": sys.exit(check(a[0]) > 0.05)
    if m == "guard": guard()
    if m == "scan": report(a[0], [tuple(x.split(":")) for x in a[1:]] or list(itertools.product(NM, NM)))
