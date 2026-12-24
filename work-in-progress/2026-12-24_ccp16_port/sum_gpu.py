"""起動時のプログラムの照合（16-A26）を、機械の口（16-D17）の入れ間違いで試す。式の比べだけで、実測ではない。審査待ち。
使い方: 端末 Halvan で  <_gpu-env の python> -B work-in-progress/2026-12-24_ccp16_port/sum_gpu.py　GPU が無ければ CPU で動く（遅い）。
相手は ../2026-12-23_ccp16_requirements/isa16.py が作る分数の足し算の 1,048 語。どの照合も、全語の和 T と、後ろから数えた番号を掛けた和 W だけで決まるので、間違い 1 つぶんの T と W のずれを総当たりする。"""
import contextlib, io, sys, time
from pathlib import Path
import torch
sys.dont_write_bytecode = True; sys.path.insert(0, str(Path(__file__).resolve().parent.parent/'2026-12-23_ccp16_requirements'))
import isa16
DEV = 'cuda' if torch.cuda.is_available() else 'cpu'; M = 65536
LOOP = {'合計だけ': 'L: ; LD R3,[R0] ; ADD R1,R3 ; INC R0 ; DEC R2 ; JNZ L',
        '合計と、その途中の値の合計': 'L: ; LD R3,[R0] ; ADD R1,R3 ; ADD R4,R1 ; INC R0 ; DEC R2 ; JNZ L',
        '同じ。桁上げも 2 つめに足す': 'L: ; LD R3,[R0] ; ADD R1,R3 ; ADC R4,R1 ; INC R0 ; DEC R2 ; JNZ L',
        '同じ。どちらも桁上げを自分へ戻す': 'L: ; LD R3,[R0] ; ADD R1,R3 ; ADC R1,#0 ; ADD R4,R1 ; ADC R4,#0 ; INC R0 ; DEC R2 ; JNZ L'}
def marks(T, W): return {'合計だけ': (T % M,), '合計と、その途中の値の合計': (T % M, W % M), '同じ。桁上げも 2 つめに足す': (T % M, (W + T//M) % M), '同じ。どちらも桁上げを自分へ戻す': (T % (M-1), W % (M-1))}

code, _ = isa16.Gen(8).build(); w = [code.get(i, 0) for i in range(max(code) + 1)]; n = len(w); assert n == 1048
T0, W0 = sum(w), sum((n - i)*x for i, x in enumerate(w)); BASE = marks(T0, W0)
def loops():
    """命令のモデルで走らせ、1 語の位相の数と、式どおりの値になることを確かめる"""
    print('## 1. 照合の繰返し。1 語の位相と、かかる時間（1 位相 10 us）')
    for name, body in LOOP.items():
        m = isa16.CPU(isa16.asm(body + '\nHLT', org=0x3000)[0]); m.pc = 0x3000; m.m[:n] = w; m.r[:5] = [0, 0, n, 0, 0]; m.run(); got = (m.r[1], m.r[4])[:len(BASE[name])]
        assert all(g == b or (g, b) == (M-1, 0) for g, b in zip(got, BASE[name])), (name, got, BASE[name]); k = round(m.n/n)
        print(f'{name}: {k} 位相。4,096 語 {4096*k*1e-5:.2f} 秒、16,384 語 {16384*k*1e-5:.2f} 秒')
def miss(tot, T, W, real):
    """ずれ T・W のうち、中身は変わったのに照合の値が変わらないものを数える"""
    for name, v in marks(T0 + T, W0 + W).items():
        same = real.clone()
        for a, b in zip(v, BASE[name]): same &= a == b
        tot[name] = tot.get(name, 0) + int(same.sum())
    tot['数'] = tot.get('数', 0) + int(real.sum())
def show(what, tot): k = tot.pop('数'); print(f'{what}（{k:,} 通り）: ' + '、'.join(f'{v:,}' for v in tot.values()))

def run():
    t0 = time.time(); w_ = torch.tensor(w, device=DEV); c = n - torch.arange(n, device=DEV)                        # c = W の重み
    dig = torch.stack([w_ >> s & 15 for s in (12, 8, 4, 0)], 1).flatten(); place = torch.tensor([4096, 256, 16, 1], device=DEV).repeat(n); cd = c.repeat_interleave(4)
    print('\n## 2. 見逃す数。並びは ' + '、'.join(LOOP))
    e = torch.arange(16, device=DEV)[None] - dig[:, None]; dT = (e*place[:, None]).flatten(); dW = dT*cd.repeat_interleave(16); at = torch.arange(4*n, device=DEV).repeat_interleave(16); keep = dT != 0; dT, dW, at = dT[keep], dW[keep], at[keep]
    tot = {}; miss(tot, dT, dW, dT != 0); show('1 桁を読み違える', tot)
    tot = {}
    for i in range(0, len(dT), 512): miss(tot, dT[i:i+512, None] + dT[None], dW[i:i+512, None] + dW[None], at[i:i+512, None] < at[None])
    show('2 桁を読み違える', tot)
    tot, one = {}, torch.ones(1, 1, dtype=torch.bool, device=DEV)
    for b in (1, 2, 4, 8):                                                                                       # 符号の線 1 本が、ある桁から別の桁までの間だけ L か H に固まる
        for x in ((dig | b) - dig, (dig & ~b) - dig):
            p = lambda v: torch.cat([v.new_zeros(1), v.cumsum(0)]); t, u, k = p(x*place), p(x*place*cd), p((x != 0).long()); j = torch.arange(4*n + 1, device=DEV)
            for i in range(0, 4*n, 512): s = slice(i, min(i + 512, 4*n)); miss(tot, t[None] - t[s, None], u[None] - u[s, None], (j[None] > j[s, None]) & (k[None] > k[s, None]) & ((x != 0)[s, None]))
    show('符号の線 1 本が途中から途中まで固まる', tot)
    tot = {}; d = w_[None] - w_[:, None]; i = torch.arange(n, device=DEV); miss(tot, torch.zeros_like(d), d*(c[:, None] - c[None]), (i[:, None] < i[None]) & (d != 0)); show('2 語が入れ替わる', tot)
    S, U = (torch.cat([w_.new_zeros(1), v.cumsum(0)]) for v in (w_, w_*c)); rnd = torch.tensor([(k*40503 + 12345) % M for k in range(n)], device=DEV)
    for name, old in (('前の中身が 0000', torch.zeros_like(w_)), ('前の中身が FFFF', torch.full_like(w_, M-1)), ('前の中身が乱数', rnd)):
        ks = torch.arange(1, n, device=DEV); V = torch.stack([w_, old])
        def mem(sel):                                                                                             # sel(行, 番地) = 元の番号。負なら前の中身
            r, a = torch.arange(n - 1, device=DEV)[:, None], torch.arange(n, device=DEV)[None]; q = sel(r, a); v = torch.where((q >= 0) & (q < n), w_[q.clamp(0, n-1)], old[a.expand_as(q)]); return (v - w_).sum(1), ((v - w_)*c).sum(1), (v != w_).any(1)
        for what, sel in (('WI が 1 回抜ける', lambda r, a: torch.where(a < r, a, a + 1)), ('WI が 1 回多い', lambda r, a: torch.where(a <= r, a, a - 1)), ('初めの番地がずれる', lambda r, a: a - r - 1)):
            tot = {}; miss(tot, *mem(sel)); show(f'{what}（{name}）', tot)
    print(f'{DEV}、{time.time()-t0:.1f} 秒' + (f'、GPU の記憶は最大 {torch.cuda.max_memory_allocated()/2**20:,.0f} MiB' if DEV == 'cuda' else ''))
if __name__ == '__main__': loops(); run()
