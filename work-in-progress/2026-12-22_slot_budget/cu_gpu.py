"""銅箔の格子の計算を GPU で解く（多重格子で前処理した共役勾配）。cu_matrix.py から `gpu` の指定で呼ぶ（torch の入った python が要る。CUDA が無ければ CPU）。
模型は 2026-12-22_main_route/cu_solve.py と同じ（銅 35 µm、層の間は格子の V）。違いは 1 つだけ: 穴の極と、そのマスを 1 つの点にまとめる（cu_solve.py は 0.01 mΩ でつなぐ）。
直接法（splu）では重い 0.1 mm・0.05 mm の格子を解くためのもの。
使い方: python cu_gpu.py <表 a.json> <表 b.json>   … 2 つの表の差と、power_recount.py の割り当てを流したときの差を出す"""
import json, sys, time
from pathlib import Path

import numpy as np

GC = 1/(1.72e-8/35e-6)                                    # 隣のマスとの間 S（cu_solve.py と同じ）


def reach(C, V, cells, P, ent):
    """入口の極から銅でつながる点（マスと極）。横に続くマスを 1 つの塊にして、塊どうしのつながりをたどる。"""
    st = C.copy(); st[:, :, 1:] &= ~C[:, :, :-1]
    run = np.cumsum(st.reshape(-1)).reshape(C.shape) - 1; R = int(st.sum())
    m, v = C[:, :-1] & C[:, 1:], C[0] & C[1] & (V > 0); k, li, r, c = cells.T
    e = np.unique(np.concatenate([np.stack([run[:, :-1][m], run[:, 1:][m]], 1), np.stack([run[0][v], run[1][v]], 1), np.stack([R + k, run[li, r, c]], 1)]), axis=0).tolist()
    up = list(range(R + P))
    def top(i):
        while up[i] != i: up[i] = up[up[i]]; i = up[i]
        return i
    for a, b in e: up[top(a)] = top(b)
    good = {top(R + i) for i in ent}
    hit = np.array([top(i) in good for i in range(R + P)])
    return np.concatenate([hit[run[C]], hit[R:]])


def load(path, ent, tol=1e-6):
    """cu_solve.py を run_path したときと同じ名前（lu・pos・refs・keep・n・free・names）の dict を返す。"""
    import torch
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    d = np.load(path)
    C, V, names, cells = d['C'], d['V'], list(d['names']), d['cells']
    n, P = int(C.sum()), len(names)
    idx = -np.ones(C.shape, np.int64); idx[C] = np.arange(n)
    root = np.arange(n + P)
    k, li, r, c = cells.T
    ok = C[li, r, c]; root[idx[li[ok], r[ok], c[ok]]] = n + k[ok]
    I, J, W = [], [], []
    def add(a, b, w): I.append(root[a]); J.append(root[b]); W.append(np.broadcast_to(w, a.shape).astype(float))
    m = C[:, :, :-1] & C[:, :, 1:]; add(idx[:, :, :-1][m], idx[:, :, 1:][m], GC)
    m = C[:, :-1] & C[:, 1:]; add(idx[:, :-1][m], idx[:, 1:][m], GC)
    m = C[0] & C[1] & (V > 0); add(idx[0][m], idx[1][m], V[m])
    I, J, W = map(np.concatenate, (I, J, W))
    m = I != J; I, J, W = (torch.from_numpy(x[m]).to(dev) for x in (I, J, W))
    N = n + P
    def csr(i, j, w, size): return torch.sparse_coo_tensor(torch.stack([torch.cat([i, j]), torch.cat([j, i])]), torch.cat([w, w]), (size, size)).coalesce().to_sparse_csr()
    ep = [n + names.index(e) for e in ent.split(',')]
    keep = torch.from_numpy(reach(C, V, cells[ok], P, [names.index(e) for e in ent.split(',')])).to(dev)
    keep &= torch.from_numpy(root == np.arange(N)).to(dev); keep[ep] = False
    free = keep.nonzero()[:, 0]; F = len(free)
    pos = torch.full((N,), -1, device=dev); pos[free] = torch.arange(F, device=dev)
    a, b = pos[I], pos[J]; m = (a >= 0) & (b >= 0)
    g = torch.zeros(F, dtype=torch.float64, device=dev)   # 入口へ直接つながる分
    for u, v in ((a, b), (b, a)): e = (u >= 0) & (v < 0); g.index_add_(0, u[e], W[e])
    # 荒い段: 2×2 マスを 1 点にまとめることを繰り返す（まとめ方は前処理にだけ効き、答えは変わらない）
    lay, y, x = (np.zeros(N, np.int64) for _ in range(3)); lay[:n], y[:n], x[:n] = np.nonzero(C)
    first = np.unique(k[ok], return_index=True); lay[n + first[0]], y[n + first[0]], x[n + first[0]] = (q[ok][first[1]] for q in (li, r, c))
    xyz = [torch.from_numpy(q).to(dev)[free] for q in (lay, y, x)]
    I, J, W, levels = a[m], b[m], W[m], []
    while True:
        size = len(g)
        diag = g.clone().index_add_(0, I, W).index_add_(0, J, W)[:, None]
        if size <= 1500 or len(levels) > 12: break
        lv = dict(off=csr(I, J, W.float(), size), diag=diag.float())   # 前処理は単精度で足りる
        if not levels: exact = csr(I, J, W, size), diag
        lay, y, x = xyz; key = (y//2*(NX := C.shape[2]) + x//2)*2 + lay
        uniq, up = torch.unique(key, return_inverse=True); lv.update(up=up, size=len(uniq)); levels.append(lv)
        g = torch.zeros(len(uniq), dtype=torch.float64, device=dev).index_add_(0, up, g)
        xyz = [uniq % 2, uniq//2//NX, uniq//2 % NX]
        W = torch.where(lay[I] == lay[J], W/2, W); g = g/2     # 同じ面のつながりは、倍の大きさのマスでも 1 マス分（まとめた和の半分）
        I, J = up[I], up[J]; m = I != J; e = torch.stack([torch.minimum(I[m], J[m]), torch.maximum(I[m], J[m])])
        t = torch.sparse_coo_tensor(e, W[m], (len(uniq),)*2).coalesce(); (I, J), W = t.indices(), t.values()
    dense = torch.diag(diag[:, 0]); dense.index_put_((I, J), -W, accumulate=True); dense.index_put_((J, I), -W, accumulate=True)
    chol = torch.linalg.cholesky(dense).float()

    def cycle(r, l=0):
        """1 往復の多重格子（ならし 2 回ずつ、荒い段は 2 往復）。対称な前処理。"""
        if l == len(levels): return torch.cholesky_solve(r, chol)
        v = levels[l]; w = .7/v['diag']; x = w*r
        x = x + w*(r - v['diag']*x + v['off'] @ x)
        d = torch.zeros(v['size'], r.shape[1], device=dev).index_add_(0, v['up'], r - v['diag']*x + v['off'] @ x)
        e = cycle(d, l + 1)
        if 0 < l < len(levels) - 1:
            q = levels[l + 1]; e = e + cycle(d - q['diag']*e + q['off'] @ e, l + 1)
        x = x + e[v['up']]
        for _ in range(2): x = x + w*(r - v['diag']*x + v['off'] @ x)
        return x

    class Solver:
        def solve(self, rhs, cols=max(1, int(2e7/F))):
            """多重格子で前処理した共役勾配。残りの力が rhs の tol 倍を切るまで。点が多いときは列を分けて GPU のメモリーを抑える。"""
            if rhs.shape[1] > cols: return np.concatenate([self.solve(rhs[:, i:i + cols]) for i in range(0, rhs.shape[1], cols)], 1)
            t0, B = time.time(), torch.from_numpy(rhs).to(dev); size0 = B.norm(dim=0)
            A = lambda x: exact[1]*x - exact[0] @ x; M = lambda r: cycle((r/size0).float()).double()*size0
            x = torch.zeros_like(B); r = B.clone(); z = M(r); p = z.clone(); rz = (r*z).sum(0)
            goal, it = tol*B.norm(dim=0), 0
            while it < 3000 and not bool((r.norm(dim=0) <= goal).all()):
                q = A(p)
                al = rz/(p*q).sum(0); x += al*p; old = r; r = r - al*q
                z = M(r); new = (z*(r - old)).sum(0); rz1 = (r*z).sum(0); p = z + new/rz*p; rz = rz1; it += 1
            true = float(((B - A(x)).norm(dim=0)/B.norm(dim=0)).max())
            print(f'  {Path(path).name}: 点 {F}、段 {len(levels) + 1}、{it} 回、残り {true:.1e}、{time.time() - t0:.0f} 秒（{dev}）', flush=True)
            assert true < 100*tol, '収束していない'
            return x.cpu().numpy()
    refs = {}
    for i, nm in enumerate(names): refs.setdefault(nm.split('.')[0], []).append(i)
    return dict(lu=Solver(), pos=pos.cpu().numpy(), refs=refs, keep=keep.cpu().numpy(), n=n, free=free.cpu().numpy(), names=names)


def main(a, b):
    import power_recount as R
    A, B = (json.loads(Path(x).read_text('utf-8')) for x in (a, b))
    d = [(abs(x - y), s, net, k) for s in 'LR' for net in ('VCC', 'GND') for k in A[s][net] for x, y in zip(A[s][net][k], B[s][net][k])]
    print(f'{A["grid_mm"]} mm と {B["grid_mm"]} mm: 極 {sum(len(A[s][net]) for s in "LR" for net in ("VCC", "GND"))} 本、表の差の最大 {max(d)[0]:.4f} mΩ（{" ".join(max(d)[1:])}）')
    print('| コネクタ | 流し方 | ' + ' | '.join(f'{x["grid_mm"]} mm の格子 mV' for x in (A, B)) + ' | 差 |\n|---|---|---:|---:|---:|')
    for j, case, ld in (('J1', 'alloc', 'J12'), ('J11', 'alloc', 'J12'), ('J9', 'alloc', 'J13'), ('J10', 'now', 'J12'), ('J10', 'alloc', 'J12'), ('J10', 'alloc', 'J13'), ('J13', 'alloc', 'J13')):
        v = []
        for t in (A, B):
            R.CU = t; v.append(sum(R.copper(R.slot_amps(case, ld))[j]))
        print(f'| {j} | {dict(now="今", alloc="仮の割り当て込み")[case]}、{ld} に片寄せ | {v[0]:.2f} | {v[1]:.2f} | {v[1] - v[0]:+.2f} |')


if __name__ == '__main__': main(*sys.argv[1:3])
