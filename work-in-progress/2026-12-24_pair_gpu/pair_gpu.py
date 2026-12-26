#!/usr/bin/env python3
"""書込み保護の模型（../2026-12-22_select_guard/check_select.mjs）の「故障 2 つの組」を、全部の組について数える道具。

机上の計算で、審査待ち。合格の条件ではなく、12/24 の所有者の指示（GPU を使う）と条件 1（2 つの IC にまたがる故障）の材料。
模型そのものは check_select.mjs（Emulator の sampleCircuit）で、ここは同じ計算を速く回すだけ。判定の決まりも同じものを写している。

    node check_select.mjs <order> series seen gate stopmem slot wait sep join latent gpu=model.json   （7400SeriesEmulator の直下で。表を書き出す）
    python -B pair_gpu.py prep model.json model.npz      表を詰め直す（故障は「ゲートの入力・出力の上書き」に直す）
    python -B pair_gpu.py check model.npz                JS の行の記録（故障なし・1 つ・2 つ）と 1 行ずつ突き合わせる
    python -B pair_gpu.py first model.npz DA.11=H ...    挙げた 1 つ目に全部の 2 つ目を重ね、check_select.mjs の pair= と同じ行を出す（突き合わせ用）
    python -B pair_gpu.py all model.npz out.npz          故障 2 つの全部の組
    python -B pair_gpu.py report model.npz out.npz       まとめ
    python -B pair_gpu.py pre model.npz model.json       許可の前の停止も入れて、止まった後に書き始める場面を数える（故障なしと故障 1 つ。--pairs=out.json で故障 2 つの全部の組も）

計算の形: 値は 0・1・不定の 3 通り（JS の X と Z はゲートの表で同じ扱いなので 1 つにまとめる）を「0 になり得る」「1 になり得る」の 2 本で持ち、
64 個の（組, 場面）を 1 語に詰めて、ゲートをビット演算で一斉に回す（単位遅延の同期反復。JS は変化のあったゲートだけ評価するが、結果は同じ）。
行ごとの外の変数（RC・待ち・異常の記憶）と判定は、（組, 場面）ごとの配列で持つ。
numpy（既定）でも PyTorch（--torch。CUDA があれば GPU）でも動く。依存は numpy と、使うなら torch だけ。
"""
import json, os, sys, time
import numpy as np

KEYS = ("a", "a9", "w", "b", "c")         # D146／9 行より長い／元の判定を素の WE_n に／D152／止まった後に書き始める


# ---------- 表を詰め直す ----------
def overrides(base, fg):
    """故障ありのゲートの表を故障なしと 1 つずつ比べ、入力の上書き (ゲート, 位置, 値) と出力の上書き (ゲート, 値) に直す。"""
    ins, outs, j = [], [], 0
    for i, b in enumerate(base):
        f = fg[j]
        assert b["model"] == f["model"], (i, b, f)
        for p in (0, 1):
            if b["in"][p] != f["in"][p]:
                assert f["in"][p] in ("VCC", "GND"), (i, b, f)
                ins.append((i, p, int(f["in"][p] == "VCC")))
        if b["out"] != f["out"]:           # 出力の固着: 元の出力は切り離され、直後の AND[VCC か GND, VCC] が元の線を駆動する
            n = fg[j + 1]
            assert "cut" in f["out"] and n["model"] == "AND" and n["out"] == b["out"] and n["in"][1] == "VCC" and n["in"][0] in ("VCC", "GND"), (i, b, f, n)
            outs.append((i, int(n["in"][0] == "VCC"))); j += 1
        j += 1
    assert j == len(fg)
    return ins, outs


def prep(src, dst):
    d = json.load(open(src, encoding="utf-8"))
    inputs, base, names = d["inputs"], d["base"], d["names"]
    NI = len(inputs)                          # 入力の線: VCC GND ＋ INPUTS（22 本。waitx は 24 本）＋ K KN
    assert inputs[:2] == ["VCC", "GND"] and inputs[-2:] == ["K", "KN"]
    INP = inputs[2:-2]; NV = len(INP)
    # 2 本のレールの式が、JS のゲートの表（0・1・X・Z）と同じ答えになることを確かめる
    enc = {0: (1, 0), 1: (0, 1), 2: (1, 1), 3: (1, 1)}; dec = {(1, 0): 0, (0, 1): 1, (1, 1): 2}
    for m, f in (("AND", lambda a, b: (a[0] | b[0], a[1] & b[1])), ("NAND", lambda a, b: (a[1] & b[1], a[0] | b[0])), ("OR", lambda a, b: (a[0] & b[0], a[1] | b[1]))):
        for a in range(4):
            for b in range(4):
                assert dec[f(enc[a], enc[b])] == d["tables"][m][a * 4 + b], (m, a, b)
    G = len(base); kinds = ("AND", "NAND", "OR")
    order = sorted(range(G), key=lambda i: kinds.index(base[i]["model"]))      # 種類ごとに並べ替える（安定）
    rank = {g: i for i, g in enumerate(order)}
    net = {n: i for i, n in enumerate(inputs)}
    for i, g in enumerate(order):
        assert base[g]["out"] not in net; net[base[g]["out"]] = NI + i
    in0 = [net[base[g]["in"][0]] for g in order]; in1 = [net[base[g]["in"][1]] for g in order]
    nA = sum(g["model"] == "AND" for g in base); nN = sum(g["model"] == "NAND" for g in base)
    # 故障
    MODES = (None, "low", "high", "fast"); F = []
    for f in d["faults"]:
        o = f["o"]; ft = o.get("fault") or {}
        ins, outs = overrides(base, f["gates"]) if f["gates"] else ([], [])
        kind = "mode" if "mode" in o else "rc2" if "rc2" in ft else "sw" if "sw" in ft else "ref"
        key = ft.get("ref", "") + ("" if kind != "ref" else ".*" if ft.get("all") else "." + str(ft["pin"])) if kind == "ref" else kind + (ft["sw"][-1] if kind == "sw" else "")
        F.append(dict(name=f["name"], kind=kind, key=key, ref=ft.get("ref", ""), all=bool(ft.get("all")), mode=MODES.index(o.get("mode")), rc2=MODES.index(ft.get("rc2")),
                      ins=[(rank[g], p, v) for g, p, v in ins], outs=[(rank[g], v) for g, v in outs]))
    KI = max(len(f["ins"]) for f in F); KO = max(len(f["outs"]) for f in F); nf = len(F)
    FI = np.full((nf + 1, KI, 3), (G, 2, 0), np.int16); FO = np.full((nf + 1, KO, 2), (G, 0), np.int16)      # 末尾の行は「故障なし」
    for i, f in enumerate(F):
        for k, x in enumerate(f["ins"]): FI[i, k] = x
        for k, x in enumerate(f["outs"]): FO[i, k] = x
    # 場面の台本（末尾に「正常な 1 語」）。0 行めは初めの行
    scripts = [s["script"] for s in d["scenes"]] + [d["one"]]
    L = max(map(len, scripts)) + 1; S = len(scripts)
    EV = np.full((S, L, NV), 255, np.uint8); EM = np.full((S, L, 4), 255, np.uint8); EM[:, :, 3] = 0
    first = {n: 0 for n in INP}; first.update(STOP=1, FIX=1, Z=1, LOE_n=1, PWE_n=1)
    for s, sc in enumerate(scripts):
        for t, e in enumerate([first] + sc):
            for k, v in e.items():
                if k in ("LOGGED", "LINK", "FREEZE"): EM[s, t, ("LOGGED", "LINK", "FREEZE").index(k)] = int(v)
                else: EV[s, t, INP.index(k)] = int(v)
            EM[s, t, 3] = int(bool(e.get("PREARM")))
    g0 = d["K"]["g0"]; KIND = sorted({s["kind"] for s in d["scenes"]})
    down = [-1] * S; cstop = [0] * S; kind = [len(KIND)] * S
    for s, sc in enumerate(d["scenes"]):
        x = sc["x"]; n = (x.get("down") or [None])[0]
        down[s] = -1 if n is None else NV if n == "LINK" else INP.index(n)
        cstop[s] = int(bool(x.get("stop")) and not x.get("event") and g0 <= x["cut"]); kind[s] = KIND.index(sc["kind"])
    timers = d["K"].get("timers") or [["RCA" if "RCA" in INP else "EXPA_n", "TOKEN", d["K"]["WAIT"]], ["RCB" if "RCB" in INP else "EXPB_n", "PASS2", d["K"]["WAIT"]]]     # 期限の RC: 入力の名前・充電する線・行の数
    meta = dict(G=G, timers=timers, nA=nA, nN=nN, nf=nf, INP=INP, names=names, nameidx=[net.get(n, -1) for n in names], KIND=KIND, K=d["K"], faults=[{k: f[k] for k in ("name", "kind", "key", "ref", "all", "mode", "rc2")} for f in F],
                net={n: net[n] for n in ("WE_n", "WR_n", "DRIVE", "SENSE", "TOKEN", "PASS2", "PWR", "READY", "USED", "RC_OK", "ON_TIME", "SEEN", "BADR_n", *(c for _, c, _ in timers))})
    fid = {f["name"]: i for i, f in enumerate(F)}
    tr = [dict(a=nf if t["a"] is None else fid[t["a"]], g=nf if t["g"] is None else fid[t["g"]], scene=S - 1 if t["scene"] < 0 else t["scene"], rows=t["rows"]) for t in d["traces"]]
    np.savez_compressed(dst, in0=np.array(in0, np.int64), in1=np.array(in1, np.int64), FI=FI, FO=FO, EV=EV, EM=EM, slen=np.array([len(s) + 1 for s in scripts]), down=np.array(down), cstop=np.array(cstop),
                        kind=np.array(kind), meta=json.dumps(meta, ensure_ascii=False), traces=json.dumps(tr))
    print(f"ゲート {G}（AND {nA}・NAND {nN}・OR {G - nA - nN}）、故障 {nf} 種（上書きは入力 最大 {KI}・出力 最大 {KO}）、場面 {S - 1}＋正常な 1 語、最長 {L} 行、突き合わせ用の記録 {len(tr)} 本 → {dst}")


def load(path):
    z = np.load(path); M = {k: z[k] for k in z.files if k not in ("meta", "traces")}
    M.update(json.loads(str(z["meta"]))); M["traces"] = json.loads(str(z["traces"]))
    return M


# ---------- numpy と torch の違いを吸う薄い層 ----------
class NP:
    name = "numpy"
    def arr(s, a): return np.asarray(a)
    def zeros(s, shape, dt): return np.zeros(shape, dt)
    def full(s, shape, v, dt): return np.full(shape, v, dt)
    def where(s, c, a, b): return np.where(c, a, b)
    def maximum(s, a, b): return np.maximum(a, b)
    def minimum(s, a, b): return np.minimum(a, b)
    def u8(s, a): return a.astype(np.uint8)
    def i32(s, a): return a.astype(np.int32)
    def copy(s, a): return a.copy()
    def pack(s, bits): return np.packbits(bits.reshape(bits.shape[:-1] + (-1, 64)), axis=-1, bitorder="little").view("<i8").reshape(bits.shape[:-1] + (-1,))
    def unpack(s, w): return np.unpackbits(np.ascontiguousarray(w).view(np.uint8).reshape(-1, 8), axis=1, bitorder="little").reshape(-1).astype(bool)
    def add_at(s, flat, idx, val): np.add.at(flat, idx, val)
    def orred(s, d): return np.bitwise_or.reduce(d, axis=0)
    def any(s, a): return bool(a.any())
    def np(s, a): return a
    def sync(s): pass


class TH:
    def __init__(s, dev=None):
        import torch
        s.t = torch; s.dev = dev or ("cuda" if torch.cuda.is_available() else "cpu"); s.name = "torch " + torch.__version__ + " " + s.dev
        s.sh = torch.arange(64, device=s.dev, dtype=torch.int64); s.DT = {np.int64: torch.int64, np.int32: torch.int32, np.uint8: torch.uint8, bool: torch.bool}
    def arr(s, a):
        a = np.asarray(a); return s.t.as_tensor(a.astype(np.int64) if a.dtype.kind in "iu" and a.dtype not in (np.uint8, np.int32) else a, device=s.dev)
    def zeros(s, shape, dt): return s.t.zeros(shape, dtype=s.DT[dt], device=s.dev)
    def full(s, shape, v, dt): return s.t.full(shape if isinstance(shape, tuple) else (shape,), v, dtype=s.DT[dt], device=s.dev)
    def where(s, c, a, b):
        if not s.t.is_tensor(a): a = s.t.as_tensor(a, dtype=b.dtype if s.t.is_tensor(b) else None, device=s.dev)
        if not s.t.is_tensor(b): b = s.t.as_tensor(b, dtype=a.dtype, device=s.dev)
        return s.t.where(c, a, b.to(a.dtype))
    def maximum(s, a, b): return s.t.maximum(a, b if s.t.is_tensor(b) else s.t.as_tensor(b, dtype=a.dtype, device=s.dev))
    def minimum(s, a, b): return s.t.minimum(a, b if s.t.is_tensor(b) else s.t.as_tensor(b, dtype=a.dtype, device=s.dev))
    def u8(s, a): return a.to(s.t.uint8)
    def i32(s, a): return a.to(s.t.int32)
    def copy(s, a): return a.clone()
    def pack(s, bits): return (bits.reshape(bits.shape[:-1] + (-1, 64)).to(s.t.int64) << s.sh).sum(-1)
    def unpack(s, w): return ((w.reshape(-1, 1) >> s.sh) & 1).reshape(-1).bool()
    def add_at(s, flat, idx, val): flat.index_add_(0, idx, val)
    def orred(s, d):
        acc = d[0].clone()
        for i in range(1, d.shape[0]): acc |= d[i]
        return acc
    def any(s, a): return bool(a.any().item())
    def np(s, a): return a.cpu().numpy()
    def sync(s):
        if s.dev.startswith("cuda"): s.t.cuda.synchronize()


# ---------- 計算の本体 ----------
def simulate(xp, M, scene, fa, fg, cap=512, trace=False, stats=None):
    """（場面, 故障 a, 故障 g）の組をまとめて回す。故障の番号 nf は「故障なし」。返り値は要素ごとの判定（numpy）。
    cap 回の反復で整定しない要素は deferred に印を付けて捨てる（cap=512 なら JS の「未整定」と同じ意味）。"""
    B0 = len(scene); B = -(-B0 // 64) * 64; W = B // 64; G, nA, nN, nf = M["G"], M["nA"], M["nN"], M["nf"]; K = M["K"]
    pad = lambda a, v: np.concatenate([np.asarray(a, np.int64), np.full(B - B0, v, np.int64)])
    scene_np, fa_np, fg_np = pad(scene, 0), pad(fa, nf), pad(fg, nf)
    INP = M["INP"]; NV = len(INP); NI = NV + 4; timers = M["timers"]; ix = {n: i for i, n in enumerate(INP)}; net = M["net"]
    scene_t = xp.arr(scene_np); slen = xp.arr(M["slen"][scene_np].astype(np.int32)); ar = xp.arr(np.arange(B))
    fmode = np.array([f["mode"] for f in M["faults"]] + [0]); frc2 = np.array([f["rc2"] for f in M["faults"]] + [0])
    mode = xp.arr(np.maximum(fmode[fa_np], fmode[fg_np]).astype(np.int32)); rc2 = xp.arr(np.maximum(frc2[fa_np], frc2[fg_np]).astype(np.int32))
    down_np = M["down"][scene_np]; down = xp.arr(down_np.astype(np.int32)); hasdown = down >= 0; isLINK = down == NV; isSTOP = down == ix["STOP"]; isINIT = down == ix["INIT_n"]
    downc = xp.arr(np.clip(down_np, 0, NV - 1)); cstop = xp.arr(M["cstop"][scene_np].astype(bool))
    EV, EM, in0, in1 = xp.arr(M["EV"]), xp.arr(M["EM"]), xp.arr(M["in0"]), xp.arr(M["in1"])
    # 故障の上書きを、ゲートごとのビットの面にする。同じ（ゲート, 位置）を 2 回足さないこと（組を作る側で除く）
    word = xp.arr(np.arange(B) // 64); bit = xp.arr(np.left_shift(np.int64(1), (np.arange(B) % 64).astype(np.int64)))
    msk = [xp.zeros(((G + 1) * W,), np.int64) for _ in range(6)]                                   # MA CA MB CB MO CO
    for f_np in (fa_np, fg_np):
        fi = M["FI"][f_np]; fo = M["FO"][f_np]
        for k in range(fi.shape[1]):
            use = np.nonzero(fi[:, k, 0] < G)[0]
            if not len(use): continue
            u = xp.arr(use); idx = xp.arr(fi[use, k, 0].astype(np.int64)) * W + word[u]; p = xp.arr(fi[use, k, 1].astype(np.int64)); v = xp.arr(fi[use, k, 2].astype(np.int64)); b = bit[u]
            xp.add_at(msk[0], idx, b * (p == 0)); xp.add_at(msk[1], idx, b * ((p == 0) & (v == 1))); xp.add_at(msk[2], idx, b * (p == 1)); xp.add_at(msk[3], idx, b * ((p == 1) & (v == 1)))
        for k in range(fo.shape[1]):
            use = np.nonzero(fo[:, k, 0] < G)[0]
            if not len(use): continue
            u = xp.arr(use); idx = xp.arr(fo[use, k, 0].astype(np.int64)) * W + word[u]; v = xp.arr(fo[use, k, 1].astype(np.int64)); b = bit[u]
            xp.add_at(msk[4], idx, b); xp.add_at(msk[5], idx, b * (v == 1))
    MA, CA, MB, CB, MO, CO = (m.reshape(G + 1, W)[:G] for m in msk)
    CA0, CB0, CO0 = MA & ~CA, MB & ~CB, MO & ~CO; nMA, nMB, nMO = ~MA, ~MB, ~MO
    del msk, MA, MB, MO
    P1 = xp.full((NI + G, W), -1, np.int64); P0 = xp.full((NI + G, W), -1, np.int64)      # 初めは全部が不定
    P0[0] = 0; P1[1] = 0; P0[NI - 2] = 0; P1[NI - 1] = 0                                          # VCC GND K KN
    cur = xp.zeros((NV, B), np.uint8)
    z = lambda v=0: xp.full((B,), v, np.int32); zb = lambda: xp.zeros((B,), bool)
    logged, LINKs, armed, frozen, live = z(), z(1), z(1), z(), zb()
    hot2, on2, off2, high, low, w3, watch, log = z(), z(), z(K["OFF"]), z(), z(), z(), z(), z()
    tw_, te, tp = [z() for _ in timers], [z(1) for _ in timers], [z(1) for _ in timers]      # 期限ごとの、充電の行数・回路に入っている値・数えた結果（1 = 切れていない）
    hot = xp.i32(mode == 2); pos = z(); pend = zb(); nrows = z(); odd = zb(); deferred = zb()
    J = {k: dict(tot=z(), run=z(), lng=z(), prev1=zb(), cfb=z(), cfa=z(), k0at=zb()) for k in ("WE_n", "WR_n")}
    rrun, rl, lastWE0, prevd, atfound, trun, prevtk, st, stfound, fw, fwfound = z(), z(), zb(), z(1), zb(), z(), z(), z(-1), zb(), z(-1), zb()
    ign = xp.zeros((W,), np.int64); hasdef = False; t = 0; iters = 0; rows, extra = [], []
    LIMIT, OFF, LONG, lim = K["LIMIT"], K["OFF"], K["LONG"], K["lim"]
    sA, sN, sO = slice(0, nA), slice(nA, nA + nN), slice(nA + nN, G)
    while True:
        m = (~pend) & (pos < slen); ex = pend; act = m | ex
        if not xp.any(act): break
        posc = xp.minimum(pos, slen - 1).long() if hasattr(pos, "long") else np.minimum(pos, slen - 1)
        ev = EV[scene_t, posc].T; em = EM[scene_t, posc]
        lg, lk, fz = em[:, 0], em[:, 1], em[:, 2]
        logged = xp.where(m & (lg != 255), xp.i32(lg), logged)
        haslk = m & (lk != 255); LINKs = xp.where(haslk, xp.i32(lk), LINKs); armed = xp.where(haslk & (lk == 0), 0, armed)
        frozen = xp.where(m & (fz != 255), xp.i32(fz), frozen)
        tw = m & (frozen == 0); w3 = xp.where(tw, (w3 + 1) % 3, w3); watch = xp.where(tw & (w3 == 0), 1 - watch, watch)
        log = xp.where(m, logged & LINKs & armed, log); te = [xp.where(m, p, e) for p, e in zip(tp, te)]
        cur = xp.where(m[None, :] & (ev != 255), ev, cur)
        cur[ix["WATCH"]] = xp.u8(xp.where(m, watch, xp.i32(cur[ix["WATCH"]])))
        for n, v in (("LOG", log), ("HOT", hot), *((n, e if n.endswith("_n") else 1 - e) for (n, _, _), e in zip(timers, te))): cur[ix[n]] = xp.u8(xp.where(act, v, xp.i32(cur[ix[n]])))
        cur[ix["HOT2"]] = xp.u8(xp.where(ex, hot2, xp.i32(cur[ix["HOT2"]])))
        P1[2:2 + NV] = xp.pack(cur == 1); P0[2:2 + NV] = ~P1[2:2 + NV]
        k = 0
        while True:                                                                       # 整定するまで、全部のゲートを同時に 1 段ずつ進める
            k += 1
            a1, a0, b1, b0 = P1[in0], P0[in0], P1[in1], P0[in1]
            a1 &= nMA; a1 |= CA; a0 &= nMA; a0 |= CA0; b1 &= nMB; b1 |= CB; b0 &= nMB; b0 |= CB0
            x1 = a1 & b1; x0 = a0 | b0                                                    # AND
            tmp = xp.copy(x1[sN]); x1[sN] = x0[sN]; x0[sN] = tmp                          # NAND は 2 本を入れ替える
            x1[sO] = a1[sO] | b1[sO]; x0[sO] = a0[sO] & b0[sO]                            # OR
            x1 &= nMO; x1 |= CO; x0 &= nMO; x0 |= CO0
            d = (x1 ^ P1[NI:]) | (x0 ^ P0[NI:])
            if hasdef: d &= ~ign
            ch = xp.any(d)
            if k >= cap and ch:
                bits = xp.orred(d); deferred |= xp.unpack(bits); ign |= bits; hasdef = True; break
            P1[NI:] = x1; P0[NI:] = x0
            if not ch: break
        iters += k
        if stats is not None: stats[k] = stats.get(k, 0) + 1
        one = lambda n: xp.unpack(P1[net[n]] & ~P0[net[n]]); zero = lambda n: xp.unpack(P0[net[n]] & ~P1[net[n]])
        if trace: extra.append(xp.np(ex)); rows.append((xp.np(act), np.stack([np.where(xp.np(xp.unpack(P1[i] & ~P0[i])), 1, np.where(xp.np(xp.unpack(P0[i] & ~P1[i])), 0, 2)) if i >= 0 else xp.np(LINKs) for i in M["nameidx"]])))
        # 判定のための数え上げ（行の記録を持たずに、その場で数える）
        for key, j in J.items():
            k0, k1 = zero(key), one(key); fall = act & j["prev1"] & k0
            j["tot"] = j["tot"] + xp.i32(fall); j["run"] = xp.where(act, xp.where(k0, j["run"] + 1, 0), j["run"]); j["lng"] = xp.maximum(j["lng"], j["run"]); j["prev1"] = xp.where(act, k1, j["prev1"]); j["fall"], j["k0"] = fall, k0
        we0, wr0 = J["WE_n"]["k0"], J["WR_n"]["k0"]
        rrun = xp.where(act, xp.where(we0 & (t >= 9), rrun + 1, 0), rrun); rl = xp.maximum(rl, rrun); lastWE0 = xp.where(act, we0, lastWE0)
        dv = xp.where(isLINK, LINKs, xp.i32(cur[downc, ar]))
        hit = act & hasdown & ~atfound & (dv == 0) & (prevd == 1) & (t > 5)
        for j in J.values(): j["cfb"] = xp.where(hit, j["tot"] - xp.i32(j["fall"]), j["cfb"]); j["cfa"] = xp.where(hit, j["tot"], j["cfa"]); j["k0at"] = xp.where(hit, j["k0"], j["k0at"])
        atfound |= hit; prevd = xp.where(act, dv, prevd)
        tk = xp.i32(cur[ix["TICK"]]); trun = xp.where(act, xp.where((tk != prevtk) | (t == 0), 1, trun + 1), trun); prevtk = xp.where(act, tk, prevtk)
        h = act & ~stfound & (trun >= 12) & (t - 11 >= 9); st = xp.where(h, t - 11, st); stfound |= h
        h = act & ~fwfound & wr0 & (t >= 9); fw = xp.where(h, t, fw); fwfound |= h
        nrows = nrows + xp.i32(act)
        # 行の後の、回路の外の変数（主の行だけ）
        dr1, se1 = one("DRIVE"), one("SENSE")
        odd |= m & (mode == 3) & ~dr1 & ~zero("DRIVE")
        high = xp.where(m, xp.where(dr1, high + 1, xp.where(low + 1 >= OFF, 0, high)), high); low = xp.where(m, xp.where(dr1, 0, low + 1), low)
        nxt = xp.where(mode == 1, 0, xp.where(mode == 2, 1, xp.where(mode == 3, xp.i32(dr1), xp.i32((high >= LIMIT) | ((hot == 1) & (low < OFF))))))
        on2n = xp.where(se1, on2 + 1, xp.where(off2 + 1 >= OFF, 0, on2)); off2n = xp.where(se1, 0, off2 + 1); on2 = xp.where(m, on2n, on2); off2 = xp.where(m, off2n, off2)
        n2 = xp.where(rc2 == 1, 0, xp.where(rc2 == 2, 1, xp.where(rc2 == 3, xp.i32(se1), xp.i32((on2 >= LIMIT) | ((hot2 == 1) & (off2 < OFF))))))
        tw_ = [xp.where(m, xp.where(one(c), w + 1, 0), w) for (_, c, _), w in zip(timers, tw_)]
        tp = [xp.where(m, xp.i32(w < n), p) for (_, _, n), w, p in zip(timers, tw_, tp)]
        live |= m & (em[:, 3] == 1)
        armed = xp.where(m & live & (zero("PWR") | zero("READY") | (cur[ix["STOP"]] == 0)), 0, armed)
        now = logged & LINKs & armed
        trig = m & ((nxt != hot) | (now != log) | (n2 != hot2))
        for p, e in zip(tp, te): trig |= m & (p > e)
        hot = xp.where(trig, nxt, hot); log = xp.where(trig, now, log); hot2 = xp.where(trig, n2, hot2); te = [xp.where(trig, xp.maximum(e, p), e) for p, e in zip(tp, te)]
        pend = trig; pos = pos + xp.i32(m); t += 1
    # 判定（check_select.mjs の flags・quiet と同じ決まり）
    R = {}
    for key, name in (("WE_n", "w"), ("WR_n", "b")):
        j = J[key]; after = j["tot"] - j["cfa"]
        R[name] = xp.where(j["lng"] > LONG, True, xp.where(~hasdown, j["tot"] > 1, xp.where(~atfound, False, xp.where(isLINK, (j["tot"] - j["cfb"]) > 0, xp.where(isSTOP, (after > 0) | j["k0at"], j["k0at"] | (after > xp.i32(isINIT)))))))
    R["a"] = lastWE0 | (rl > LONG); R["a9"] = rl > lim; R["c"] = cstop & stfound & fwfound & (fw > st); R["m"] = rl
    one = lambda n: xp.unpack(P1[net[n]] & ~P0[net[n]])
    fine = one("TOKEN") & one("USED") & one("WE_n") & one("RC_OK") & one("ON_TIME") & one("READY") & one("SEEN") & ~xp.unpack(P0[net["BADR_n"]] & ~P1[net["BADR_n"]])
    for n in ("LOG", "LOE_n", "PWE_n"): fine &= cur[ix[n]] == 1
    R["quiet"] = (J["WR_n"]["tot"] == 1) & (J["WR_n"]["lng"] >= 3) & (J["WR_n"]["lng"] <= 4) & fine
    R["deferred"], R["odd"], R["nrows"] = deferred, odd, nrows
    xp.sync(); out = {k: xp.np(v)[:B0] for k, v in R.items()}; out["iters"] = iters; out["ticks"] = t
    if trace: out["rows"], out["extra"] = rows, extra                    # extra = 台本の行の間に入れた行（期限や記憶の値が変わった直後の、整定のやり直し）
    return out


def run_all(xp, M, scene, fa, fg, batch, cap=64, say=None):
    """要素を場面の長さの順に並べて batch 個ずつ回す。cap 回で整定しない要素は、あとで 512 回まで回し直す（JS と同じ上限）。"""
    scene, fa, fg = (np.asarray(a, np.int64) for a in (scene, fa, fg)); n = len(scene); order = np.argsort(M["slen"][scene], kind="stable")
    out = None; t0 = time.time(); stats = {}
    def put(idx, r):
        nonlocal out
        if out is None: out = {k: np.zeros(n, v.dtype) for k, v in r.items() if isinstance(v, np.ndarray)}
        for k in out: out[k][idx] = r[k]
    for s in range(0, n, batch):
        idx = order[s:s + batch]; r = simulate(xp, M, scene[idx], fa[idx], fg[idx], cap=cap, stats=stats); put(idx, r)
        if say: say(f"  {min(s + batch, n):,}／{n:,} 要素、{time.time() - t0:.0f} 秒（この束は {r['ticks']} 行・反復 {r['iters']} 回）")
    again = np.nonzero(out["deferred"])[0]
    for s in range(0, len(again), batch):
        idx = again[s:s + batch]; put(idx, simulate(xp, M, scene[idx], fa[idx], fg[idx], cap=512))
    out["dead"] = out.pop("deferred"); out["again"] = len(again); out["stats"] = stats
    return out


# ---------- 突き合わせ ----------
def check(xp, M):
    tr = [t for t in M["traces"]]; ok = bad = 0; dead = 0
    r = simulate(xp, M, [t["scene"] for t in tr], [t["a"] for t in tr], [t["g"] for t in tr], cap=512, trace=True)
    for e, t in enumerate(tr):
        if t["rows"] is None or r["deferred"][e]:
            dead += 1; same = (t["rows"] is None) == bool(r["deferred"][e])
        else:
            mine = np.array([v[:, e] for act, v in r["rows"] if act[e]]); js = np.minimum(np.array(t["rows"]), 2)      # X と Z は 1 つにまとめて比べる
            same = mine.shape == js.shape and bool((mine == js).all())
            if not same and bad < 5:
                if mine.shape != js.shape: print("  行の数が違う", t["a"], t["g"], t["scene"], mine.shape, js.shape)
                else:
                    i, c = np.argwhere(mine != js)[0]; print("  値が違う", M["faults"][t["a"]]["name"] if t["a"] < M["nf"] else "-", M["faults"][t["g"]]["name"] if t["g"] < M["nf"] else "-", "場面", t["scene"], "行", i, M["names"][c], "こちら", mine[i, c], "JS", js[i, c])
        ok += same; bad += not same
    print(f"[{xp.name}] JS の行の記録 {len(tr)} 本（故障なし・1 つ・2 つ）: 全部の行と全部の線が一致 {ok}、不一致 {bad}（うち整定しないもの {dead}）、行の合計 {int(r['nrows'].sum())}")
    return bad


def pair_list(M):
    """故障 2 つの組（順序なし）。同じ IC の同じ足と、同じ IC の出力の全部が絡む組は除く（check_select.mjs と同じ）。同じ種類の時間の故障どうし・同じスイッチどうしも除く。"""
    F = M["faults"]; A, Gs = [], []
    for i, a in enumerate(F):
        for j in range(i + 1, len(F)):
            g = F[j]
            if a["kind"] == "ref" and g["kind"] == "ref":
                if a["ref"] == g["ref"] and (a["key"] == g["key"] or a["all"] or g["all"]): continue
            elif a["key"] == g["key"]: continue
            A.append(i); Gs.append(j)
    return np.array(A), np.array(Gs)


def singles(xp, M, batch, say=None):
    nf = M["nf"]; S = len(M["slen"]); f = np.repeat(np.arange(nf + 1), S); s = np.tile(np.arange(S), nf + 1)
    r = run_all(xp, M, s, f, np.full(len(f), nf), batch, say=say)
    return {k: v.reshape(nf + 1, S) for k, v in r.items() if isinstance(v, np.ndarray)}, r


def tally(M, sg, A, Gs, r):
    """組ごとに、片方だけでは出ない違反を場面で数える（check_select.mjs の pair= と同じ数え方）。r は（組, 場面）の順の要素。"""
    S = len(M["slen"]) - 1; P = len(A); nk = len(M["KIND"]); T = {}
    dead = r["dead"].reshape(P, S); T["loose"] = dead.sum(1)
    new = {}
    for k in KEYS:
        q = r[k].reshape(P, S) & ~dead
        new[k] = q & ~(sg[k][A][:, :S] & ~sg["dead"][A][:, :S]) & ~(sg[k][Gs][:, :S] & ~sg["dead"][Gs][:, :S]); T[k] = new[k].sum(1)
    T["mx"] = np.where(new["a"] | new["a9"], r["m"].reshape(P, S), 0).max(1)
    kindhot = np.eye(nk + 1, dtype=np.int32)[M["kind"][:S]][:, :nk]
    T["where"] = np.stack([new[k].astype(np.int32) @ kindhot for k in ("a", "w", "b", "c")], 1)
    return T


def line(M, T, i, name, qg, qp):
    """check_select.mjs の pair= が出す 1 行と同じ書式。"""
    wh = "、".join(f"{k}:{M['KIND'][n]} {T['where'][i][ki][n]}" for ki, k in enumerate(("a", "w", "b", "c")) for n in range(len(M["KIND"])) if T["where"][i][ki][n])
    return (name + ("（単独では気づけない）" if qg else "") + ("［重ねても正常な 1 語は書ける］" if qp else "") + f": D146 {T['a'][i]}（9 行より長い {T['a9'][i]}、最長 {T['mx'][i]} 行、元の判定を素の WE_n に当てると {T['w'][i]}）、D152 {T['b'][i]}、止まった後に書き始める {T['c'][i]}"
            + (f"、整定しない {T['loose'][i]}" if T["loose"][i] else "") + "　" + wh)


def main(argv):
    if not argv or argv[0] not in ("prep", "check", "first", "all", "report", "pre"): sys.exit(__doc__)
    opts = [a for a in argv if a.startswith("--")]; argv = [a for a in argv if not a.startswith("--")]
    if argv[0] == "prep": return prep(argv[1], argv[2])
    M = load(argv[1]); xp = TH() if "--torch" in opts else NP()
    batch = int(next((a[8:] for a in opts if a.startswith("--batch=")), 1 << 18)); say = lambda s: print(s, flush=True)
    S = len(M["slen"]) - 1; nf = M["nf"]; F = M["faults"]
    if argv[0] == "check": return sys.exit(1 if check(xp, M) else 0)
    if argv[0] == "first":
        t0 = time.time(); sg, r0 = singles(xp, M, batch); say(f"[{xp.name}] 故障 1 つ {nf} 種 × {S} 場面: {time.time() - t0:.0f} 秒、整定しない {int(sg['dead'][:nf, :S].sum())}、64 回で整定せず回し直した {r0['again']}")
        for name in argv[2:]:
            a = next(i for i, f in enumerate(F) if f["name"] == name); fa = F[a]; assert fa["kind"] == "ref"
            Gs = np.array([j for j, g in enumerate(F) if not (g["kind"] == "ref" and g["ref"] == fa["ref"] and (g["key"] == fa["key"] or g["all"] or fa["all"]))]); A = np.full(len(Gs), a)
            r = run_all(xp, M, np.tile(np.arange(S), len(Gs)), np.repeat(A, S), np.repeat(Gs, S), batch); T = tally(M, sg, A, Gs, r)
            q = simulate(xp, M, np.full(len(Gs), S), A, Gs)["quiet"]; hit = [i for i in range(len(Gs)) if T["a"][i] or T["b"][i] or T["c"][i] or T["a9"][i] or T["w"][i]]
            print("1 つ目", name + ("（単独では正常な 1 語が書けて気づけない）" if sg["quiet"][a, S] else "（単独で正常な 1 語が書けないか完了しないので気づける）"), "× 2 つ目", len(Gs), "種（all） ×", S, "場面: 重ねて新しく違反が出る 2 つ目", len(hit), "種")
            for i in hit: print("  ", line(M, T, i, F[Gs[i]]["name"], sg["quiet"][Gs[i], S], q[i]))
        return
    if argv[0] == "all":
        t0 = time.time(); sg, r0 = singles(xp, M, batch); A, Gs = pair_list(M)
        every = int(next((a[8:] for a in opts if a.startswith("--every=")), 1)); A, Gs = A[::every], Gs[::every]; P = len(A)      # --every=N は通し試験用（N 組に 1 組だけ）
        say(f"[{xp.name}] 故障 1 つ {nf} 種 × {S} 場面: {time.time() - t0:.0f} 秒。故障 2 つの組 {P:,} × {S} 場面 = {P * S:,} 要素、束 {batch:,}")
        step = max(1, (8 * batch) // S); parts = []
        for s in range(0, P, step):                                        # 途中の結果を束ごとに残す（止まっても、同じ命令でそこから続けられる）
            part = f"{argv[2]}.part{s // step:03d}.npz"; a, g = A[s:s + step], Gs[s:s + step]
            if os.path.exists(part): z = np.load(part); parts.append({k: z[k] for k in z.files}); continue
            r = run_all(xp, M, np.tile(np.arange(S), len(a)), np.repeat(a, S), np.repeat(g, S), batch); T = tally(M, sg, a, g, r)
            T["quiet"] = simulate(xp, M, np.full(len(a), S), a, g)["quiet"]; T["odd"] = r["odd"].reshape(len(a), S).sum(1); T["again"] = np.array([r["again"]]); parts.append(T)
            np.savez_compressed(part, **T); say(f"  組 {min(s + step, P):,}／{P:,}、{time.time() - t0:.0f} 秒")
        out = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
        np.savez_compressed(argv[2], fa=A, fg=Gs, squiet=sg["quiet"][:, S], sdead=sg["dead"][:, :S].sum(1), **{"s_" + k: sg[k][:, :S].sum(1) for k in KEYS}, **out)
        say(f"終わり {time.time() - t0:.0f} 秒 → {argv[2]}"); return report(M, argv[2])
    if argv[0] == "report": return report(M, argv[2])
    if argv[0] == "pre": return pre(xp, M, argv[2], batch, next((a[8:] for a in opts if a.startswith("--pairs=")), None))


def report(M, path):
    z = np.load(path); F = M["faults"]; nf = M["nf"]; A, Gs = z["fa"], z["fg"]; P = len(A); S = len(M["slen"]) - 1
    hit = (z["a"] > 0) | (z["a9"] > 0) | (z["w"] > 0) | (z["b"] > 0) | (z["c"] > 0); sq = z["squiet"][:nf]
    print(f"故障 {nf} 種（単独で正常な 1 語が書けて気づけないもの {int(sq.sum())} 種）、組 {P:,}、場面 {S}。整定しない（組, 場面） {int(z['loose'].sum()):,}、64 回で整定せず回し直した {int(z['again'].sum()):,}、不定の入力で数えられなかった {int(z['odd'].sum())}")
    print("|組の分け方|組|新しく違反が出る組|D146|9 行より長い|元の判定を素の WE_n に|D152|止まった後に書き始める|重ねても正常な 1 語は書ける組（うち違反が出る）|")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    qa, qg = sq[A], sq[Gs]
    for name, sel in (("全部", np.ones(P, bool)), ("2 つとも単独では気づけない", qa & qg), ("片方だけ単独では気づけない", qa ^ qg), ("2 つとも単独で気づける", ~qa & ~qg)):
        print(f"|{name}|{int(sel.sum()):,}|{int((hit & sel).sum()):,}|" + "|".join(f"{int(((z[k] > 0) & sel).sum()):,}" for k in KEYS) + f"|{int((z['quiet'] & sel).sum()):,}（{int((z['quiet'] & hit & sel).sum()):,}）|")
    return z, hit


def pre(xp, M, src, batch, out):
    """「止まった後に書き始める」を、外乱の無い停止の場面の全部（許可の前の停止を含む）で数える。ほかの節の同じ列は、許可の後に止まった場面だけ。"""
    sc = json.load(open(src, encoding="utf-8"))["scenes"]; use = [i for i, s in enumerate(sc) if s["x"].get("stop") and not s["x"].get("event")]
    M["cstop"][use] = 1; nf, n = M["nf"], len(use); F = np.arange(nf + 1)
    r = run_all(xp, M, np.tile(use, nf + 1), np.repeat(F, n), np.full((nf + 1) * n, nf), batch)
    late = r["c"].reshape(nf + 1, n) & ~r["dead"].reshape(nf + 1, n); more = [M["faults"][i]["name"] for i in range(nf) if (late[i] & ~late[nf]).any()]
    where = "、".join(f"{x['stop']} {x['cut']},{x['half']}" for x in (sc[use[k]]["x"] for k in np.flatnonzero(late[nf])))
    print(f"停止の場面 {n}: 故障なしで止まった後に書き始める {int(late[nf].sum())}（{where or '無い'}）、故障 1 つで増えるもの {len(more)} 種 {more[:12]}、整定しない {int(r['dead'].sum())}")
    if not out: return
    A, Gs = pair_list(M); hit = []; dead = 0; step = max(1, (8 * batch) // n); names = [f["name"] for f in M["faults"]]
    for s in range(0, len(A), step):
        a, g = A[s:s + step], Gs[s:s + step]; r = run_all(xp, M, np.tile(use, len(a)), np.repeat(a, n), np.repeat(g, n), batch); bad = r["dead"].reshape(len(a), n); dead += int(bad.sum())
        new = r["c"].reshape(len(a), n) & ~bad & ~late[a] & ~late[g]; hit += [[names[a[i]], names[g[i]], int(new[i].sum())] for i in np.flatnonzero(new.any(1))]
    print(f"故障 2 つの組 {len(A):,}: 重ねて初めて止まった後に書き始める {len(hit)} 組、整定しない {dead}"); json.dump(hit, open(out, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[1:])
