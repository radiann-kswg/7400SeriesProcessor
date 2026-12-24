"""7400sCCP16 の制御の式・MUL・ALU を GPU で総当たりする。論理だけで、遅れ・電圧・実測は含まない。
使い方: 端末 Halvan で  <_gpu-env の python> -B work-in-progress/2026-12-24_ccp16_carry/gpu16.py [small|state|mul|stuck|pair|echo|alu]…
引数なしなら全部。どの回も、先に small（いまの CPU の道具と同じ答えになるか）を通す。式の正本は 2026-12-23_ccp16_requirements/ctl16.py で、ここには写さない。外れたら assert で止まる。"""
import itertools, random, sys, time
from collections import Counter
from pathlib import Path
import torch
HERE = Path(__file__).resolve().parent; sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent/'2026-12-23_ccp16_requirements'))
import ctl16, isa16, mul16
from isa16 import W16, G
DEV = 'cuda' if torch.cuda.is_available() else 'cpu'
I = torch.int32

# ---- 式。ctl16.py の行を並べ替えて、GPU の配列（1 要素 1 状態、または 64 状態）に当てる
def order(text):
    rows, made, known, out = ctl16.parse(text), {r[0] for r in ctl16.parse(text)}, set(), []
    while rows:
        ready = [r for r in rows if all(i in known or i not in made for i in r[2].split())]; assert ready, rows
        for r in ready: known.add(r[0]); rows.remove(r); out.append((r[0], r[1], r[2].split()))
    return out
# 前の式（main 0584785）は、区切りの外への書込みを「止める」ことだけで防いでいた。いまの式は、区切り（139 の Y1）を WEQ のゲートにも直に入れる（16-A43）。WEQ は書込みの要求で、主記憶の板の見張りが WE_n にする（2026-12-24_ccp16_drive/watch16.py）。ここでは WEQ が H の間を WE_n の L とみる
BEFORE = ctl16.CLOCK.replace('WEQ = 11 WE q12 DATA', 'WEQ = 11 WE q12'); assert BEFORE != ctl16.CLOCK
NET, LATE, CLOCK = order(ctl16.NET), order(ctl16.LATE), {'前': [r for r in order(BEFORE) if r[0] != 'DATA'], '今': order(ctl16.CLOCK)}
def inj(k, x, bad):
    """線 k を、要素ごとの印に従って 0 か 1 に固める。bad[k] = (固めない要素, 1 に固める要素)"""
    return x & bad[k][0] | bad[k][1] if k in bad else x
def ev(v, rows, bad={}):
    for o, t, a in rows:
        x = v[a[0]]
        for i in a[1:]: x = x | v[i] if t == '32' else x & v[i]
        v[o] = inj(o, x if t in ('11', '32') else ~x, bad)

# ---- 1. 制御の全状態。命令語 65,536 × 数え役 256 × 番地の上 2 bit 4 × 1 位相の 4 分の 1 ずつ
def state(form='今'):
    t0 = time.time(); n = 1 << 18; idx = torch.arange(n, device=DEV); full = torch.tensor(-1, device=DEV); zero = torch.tensor(0, device=DEV)
    lane = [sum(1 << i for i in range(64) if i >> k & 1) for k in range(6)]; lane = [x - (1 << 64) if x >> 63 else x for x in lane]
    bit = [torch.full((1, 1), x, device=DEV) for x in lane] + [-(idx >> k & 1)[None] for k in range(18)]; w, c = bit[:16], bit[16:]           # w = 命令語、c = 数え役
    q = lambda *r: torch.tensor([[-x] for x in r], device=DEV)
    ones_ = torch.tensor([i.bit_count() for i in range(256)], device=DEV); pop = lambda x: int(ones_[x.contiguous().view(torch.uint8).long()].sum())
    res = Counter()
    for a15 in (0, 1):
        for a14 in (0, 1):
            v = {'q0_n': q(0,1,1,1), 'q2_n': q(1,1,0,1), 'CAP_n': q(1,1,1,0), 'q12': q(0,1,1,0), 'q2': q(0,0,1,0), 'LOAD': zero, 'x': w[7], 'N': w[3], 'd0': w[4], 'A15': full if a15 else zero,
                 'NOPROG': zero if a15 == a14 == 0 else full, 'NODATA': zero if (a15, a14) == (0, 1) else full}
            v |= {f'c{i}': c[i] for i in range(8)} | {f'g{i}': w[12+i] for i in range(4)} | {f'FN{i}': w[8+i] for i in range(4)}
            dec = lambda b, i: (b[0] if i & 1 else ~b[0]) & (b[1] if i & 2 else ~b[1]) & (b[2] if i & 4 else ~b[2])
            for i in range(8): v[f'U{i}_n'] = ~(dec(c, i) & v['q0_n'])
            t3 = ~v['U3_n'] & ~(c[6] | c[7])
            for i in range(16): g = dec(w[12:], i) & (w[15] if i & 8 else ~w[15]); v[f'G{i:X}_n'] = ~g; v[f'H{i:X}_n'] = ~(g & t3)
            v |= dict.fromkeys(('JC_n', 'FFL_n', 'FFH_n', 'ZL_n', 'ZH_n', 'COUT_n', 'FILL_n'), full) | {'F0': zero}
            ev(v, NET); ev(v, LATE); ev(v, CLOCK[form])
            def one(*d):                                                          # (2 つ以上が出す, 1 つも出さない)
                a = b = torch.zeros((4, n), dtype=torch.int64, device=DEV)
                for x in d: b = b | a & x; a = a | x
                return b, ~a
            bus = {'読出し線': (~v['QR_n'], ~v['SB_n'], ~v['U7_n']), '結果の線 下': (~v['RRELL'], ~v['MRD_n'], ~v['PCR_n'], ~v['HC_n']), '結果の線 上': (~v['RRELH'], ~v['MRD_n'], ~v['PCR_n'])}
            for name, d in bus.items():
                two, none = one(*d); res[name + ' 2 つ以上'] += pop(two); res[name + ' q0 に出る'] += pop(~none[:1]); res[name + ' q1〜q3 に空き'] += pop(none[1:])
            two, none = one(~v['PCA_n'], ~v['SP_n'], ~v['EA_n']); res['番地 1 つでない'] += pop(two) + pop(none); res['読みと書きが重なる'] += pop((~v['MRD_n'] & v['MWR']).expand(4, n))
            if (a15, a14) != (0, 1): res['区切りの外で WE_n が L'] += pop(v['WEQ'].expand(4, n)); res['そのうち T4・T5 より前'] += pop((v['WEQ'] & v['U4_n'] & v['U5_n']).expand(4, n))
    total = 1 << 28; print(f'\n## 制御の全状態（{form}の式）: {total:,} 状態（命令語 65,536 × 数え役 256 × 番地の上 2 bit × 4 分の 1 ずつ）、{time.time()-t0:.1f} 秒\n' + '\n'.join(f'{k}: {x:,}' for k, x in res.items()))
    assert not any(x for k, x in res.items() if k != '区切りの外で WE_n が L' or form == '今'), res

# ---- 2. ALU。alu8 カード 2 枚（181 ×4、182 ×2）を J1 の線でつないだ形の、A 65,536 × B 65,536 × 桁上げ 2
def alu_gate(a, b, s, m, cn):
    """card.json の配線どおり: 下位スライスの X・Y と Cn から 182 の Cn+x、上位スライスの Cn+4 が COUT_n。式は sim/ic74 の 181・182 と同じ論理を 16 bit まとめて計算する"""
    nb = b ^ W16; p, g = a.clone(), torch.zeros_like(a)
    if s & 1: p |= b
    if s & 2: p |= nb
    if s & 8: g |= a & b
    if s & 4: g |= a & nb
    car = torch.zeros_like(a); c = cn                                          # car = 各 bit に入る桁上げ（正論理）、c = スライスの Cn の足（L で桁上げあり）
    for k in range(4):
        P, K = p >> 4*k & 15, g >> 4*k & 15; b0 = 1 - c
        c1 = K & 1 | P & b0 & 1; c2 = K >> 1 & 1 | P >> 1 & (K & 1 | P & b0) & 1; c3 = K >> 2 & 1 | P >> 2 & (K >> 1 | P >> 1 & (K & 1 | P & b0)) & 1
        car |= (b0 | c1 << 1 | c2 << 2 | c3 << 3) << 4*k
        gg = K >> 3 & 1 | P >> 3 & (K >> 2 | P >> 2 & (K >> 1 | P >> 1 & K)) & 1; allp = (P == 15).to(I)
        if k & 1: c = 1 - (gg | allp & b0)                                      # Cn+4 → COUT_n → 次のカードの CN_n
        else: X, Y = (K != 0).to(I), gg | allp; c = (1 - Y) | (1 - X) & c       # 182 の Cn+x ＝ /Y ＋ /X・Cn
    return ((p ^ g) ^ W16 if m else p ^ g ^ car), c
MEAN = {9: ('A＋B', lambda a, b: a + b), 6: ('A−B−1', lambda a, b: a + (W16 - b)), 0: ('A', lambda a, b: a), 15: ('A−1', lambda a, b: a + W16)}
LOGIC = {10: ('B', lambda a, b: b), 11: ('A・B', lambda a, b: a & b), 14: ('A＋B', lambda a, b: a | b), 6: ('A⊕B', lambda a, b: a ^ b), 0: ('/A', lambda a, b: a ^ W16), 15: ('A', lambda a, b: a), 3: ('0', lambda a, b: a*0)}
def alu():
    t0 = time.time(); arith = sorted({fn for g, fn, _ in isa16.OPS.values() if g in ('ARI', 'ARC', 'ARK')} | {9}); logic = sorted({fn for g, fn, _ in isa16.OPS.values() if g not in ('ARI', 'ARC', 'ARK', 'SHF', 'JP', 'RET')})
    assert set(arith) == set(MEAN) and set(logic) <= set(LOGIC), (arith, logic); a = torch.arange(1 << 16, dtype=I, device=DEV)[None].expand(1 << 10, -1); n = 0
    for lo in range(0, 1 << 16, 1 << 10):
        b = torch.arange(lo, lo + 1024, dtype=I, device=DEV)[:, None].expand(-1, 1 << 16)
        for s in arith:
            for cn in (0, 1):
                f, co = alu_gate(a, b, s, 0, torch.tensor(cn, dtype=I, device=DEV)); t = MEAN[s][1](a, b) + 1 - cn
                assert bool(((f == (t & W16)) & (co == 1 - (t >> 16))).all()), (s, cn, lo); n += a.numel()
        for s in logic: assert bool((alu_gate(a, b, s, 1, torch.tensor(1, dtype=I, device=DEV))[0] == LOGIC[s][1](a, b)).all()), (s, lo); n += a.numel()
    print(f'\n## ALU: alu8 2 枚のゲートの式と整数の計算が {n:,} 組で一致（加減の機能 {len(arith)} × 桁上げ 2、論理の機能 {len(logic)}、それぞれ A・B の全 {1 << 32:,} 組）、{time.time()-t0:.1f} 秒')

# ---- 3. MUL。mul16.py の 64 位相（制御の式は mul16.ctl）を、左辺・右辺の全部の組で
def mul(size=1 << 25, pairs=None):
    t0 = time.time(); plan = [mul16.ctl(k) for k in range(1, 65)]; n = 0
    for lo in ([0] if pairs else range(0, 1 << 32, size)):
        if pairs: a, b = (torch.tensor(x, dtype=I, device=DEV) for x in zip(*pairs))
        else: i = torch.arange(lo, lo + size, device=DEV); a, b = (i >> 16).to(I), (i & W16).to(I); del i
        X = torch.zeros_like(a); S, B, A, lob, hib = b.clone(), b.clone(), X.clone(), X.clone(), X.clone()
        for c in plan:
            w = X + A if c['s'] == 9 else X; f0 = w & 1                          # S＝9 で桁上げなしなら X＋左辺、S＝A・論理なら X
            if c['shift']: w = w >> 1                                            # 17 bit 目は 02 の 1 回路を通って上の端に入る
            elif c['x']: assert int(w.max()) <= W16, c                           # 送らない和が 17 bit 目へはみ出したら、桁上げを捨てることになる
            if c['lo'] or c['hi']:
                p = (a >> 4*c['digit'] & 15)*(B & 15)
                if c['lo']: lob = p
                else: hib = p
            if c['a']: A = hib << 8 | lob
            if c['r1']: r1, r0 = w, S
            if c['b']: B = S
            if c['shift']: S = S >> 1 | f0 << 15
            if c['x']: X = w
        assert int(r1.max()) <= W16 and bool(((r1.long() << 16 | r0) == a.long()*b).all()), lo; n += a.numel()
    if not pairs: print(f'\n## MUL: 左辺・右辺の全 {n:,} 組で、64 位相の手順の答えが整数の積と一致。送らない和が 16 bit を超える組は 0、{time.time()-t0:.1f} 秒')
    return n

# ---- 4. 固着。機械（ctl16.Machine と同じ動き）を、1 要素 1 命令で並べて動かす
WORDS = sorted({isa16.enc(G[g], fn, x, d, (src >> 1 & 1) if g in ('IN', 'OUT', 'EXT') else n, src) for g, fn, n in isa16.OPS.values() for d in range(8) for src in range(8) for x in (0, 1)
                if not (x and g in ('SHF', 'MUL')) and (g != 'MUL' or (d, src) == (0, 2))})
STEM = [f'c{i}' for i in range(8)] + [f'g{i}' for i in range(4)] + [f'FN{i}' for i in range(4)] + ['x', 'N', 'd0'] + [f'U{i}_n' for i in range(8)] + [f'G{i:X}_n' for i in range(16)] + [f'H{i:X}_n' for i in range(16)] + ['q0_n', 'q2_n', 'CAP_n', 'q12', 'q2', 'NOPROG', 'NODATA', 'JC_n', 'COUT_n', 'FILL_n', 'FFL_n', 'FFH_n', 'ZL_n', 'ZH_n', 'F0', 'A15']
def SITES(form):
    """固める線。制御の式の入力のうち式が実際に使うものと、ゲートの出力の全部"""
    rows = NET + LATE + CLOCK[form]; made = [r[0] for r in rows]; used = {i for r in rows for i in r[2]} | {'G4_n', 'c4', 'c5'}   # c4・c5 は積の記憶の番地、G4_n は桁上げの元の選択に使う
    return [(o, v) for o in [k for k in STEM if k in used and k not in made] + made for v in (0, 1)]
SILENT = {'IRCK', 'q0', 'q0_n', 'q2_n', 'q12', 'DOEL_n', 'DOEH_n', 'B245_n'}   # この模型に効き目が無い線（命令の取り込み、4 分の 1 の境目の重なり、点の表示、ローダとの向き）。気づけるかは決められない
near = (0x4000, 0x7FFF, 0x5000, 0x0100, 0x3FFF, 0x8000)
def start(words, seed=16):
    """命令 1 個ずつの始めの状態。番地・PC・SP には、領域の外を指すものを混ぜる"""
    g = torch.Generator(DEV); g.manual_seed(seed); n = len(words); rnd = lambda hi, *s: torch.randint(0, hi, s or (n,), generator=g, device=DEV, dtype=I)
    pick = lambda t: torch.tensor(t, dtype=I, device=DEV)[rnd(len(t)).long()]; w = torch.tensor(words, dtype=I, device=DEV); addr = lambda: torch.where(rnd(10) < 3, pick(near), torch.where(rnd(10) < 7, 0x4000 + rnd(0x4000), rnd(65536)))
    edge = lambda: torch.where(rnd(10) < 4, pick((0, 1, 0x7FFF, 0x8000, W16, 0x4000)), rnd(65536)); r = torch.stack([edge() for _ in range(8)]); grp = w >> 12; mem = (grp == 5) | (grp == 6) | (grp == 9) | (grp == 10) | (grp == 15)
    r.scatter_(0, (w & 7).long()[None], torch.where(mem, addr(), r.gather(0, (w & 7).long()[None])[0])[None])
    stray = lambda v: torch.where((rnd(40) == 0) & (grp != 14), rnd(65536), v)
    return dict(w=w, r=r, pc=stray(rnd(0x3FFE)), sp=stray(torch.where((grp == 8) | (grp == 11), 0x4000 + rnd(0x3FFF), 0x4002 + rnd(0x3FFE))), c=rnd(2), z=rnd(2), imm=torch.where(mem, addr(), torch.where(rnd(4) < 3, rnd(0x4000), rnd(65536))), salt=rnd(1 << 30), x=rnd(65536), s=rnd(65536), a=rnd(65536), b=rnd(65536))
def keep(st, m): return {k: v[..., m] for k, v in st.items()}
EV = ('読出し線', '結果の線', '番地', '読みと書き')
CONST = {}
def W(cond, t, f):
    t, f = (x if torch.is_tensor(x) else CONST.setdefault(x, torch.tensor(x, dtype=I, device=DEV)) for x in (t, f)); return torch.where(cond, t, f)
def go(st, fix={}, form='今', limit=9):
    """全部の要素を、1 命令が終わるか止まるまで進める。戻り値は終わりの状態と、起きたこと"""
    n = st['w'].numel(); T = lambda x: torch.tensor(bool(x), device=DEV); F = lambda k, x: inj(k, x, fix)
    q = lambda k, *r: F(k, torch.tensor([[bool(x)] for x in r], device=DEV)); Q4 = dict(q0_n=q('q0_n',0,1,1,1), q2_n=q('q2_n',1,1,0,1), CAP_n=q('CAP_n',1,1,1,0), q12=q('q12',0,1,1,0), q2=q('q2',0,0,1,0), LOAD=T(0))
    r, pc, sp, c, z, x, s, a, b = (st[k].clone() for k in 'r pc sp c z x s a b'.split()); ir, cnt = st['w'].clone(), torch.zeros(n, dtype=I, device=DEV); lo = hi = torch.zeros_like(pc); pp = torch.zeros((16, n), dtype=I, device=DEV)
    live = torch.ones(n, dtype=torch.bool, device=DEV); why = torch.zeros_like(pc); ph = torch.zeros_like(pc); port = torch.zeros_like(pc) - 1; wlog = torch.zeros(n, dtype=torch.int64, device=DEV)
    ev_ = {k: torch.zeros(n, dtype=torch.bool, device=DEV) for k in EV + ('止まったまま取り合う', 'プログラムへ書く', 'データへ折り返して書く')}; pc0 = st['pc']
    row = lambda t, i: t if t.dim() < 2 else t[min(i, t.shape[0]-1)]; B_ = lambda v, i: (v >> i & 1).bool()
    def read(ad):                                                                # 命令は pc0、2 語めは imm、ほかは番地と乱数の種から決まる値（8 回に 1 回は FFFF）
        h = (ad.long()*40503 + st['salt'].long())*2654435761 >> 13; v = (h & W16).to(I); v = W(h >> 20 & 7 == 0, W16, v); return W(ad == pc0, st['w'], W(ad == pc0 + 1, st['imm'], v))
    for _ in range(limit):
        cb = [F(f'c{i}', B_(cnt, i)) for i in range(8)]
        num = lambda bits: sum((t.to(I) << i for i, t in enumerate(bits)), torch.zeros((), dtype=I, device=DEV))
        def front(ir):                                                               # 命令語と数え役だけで決まる線
            v = dict(Q4) | {f'c{i}': cb[i] for i in range(8)} | {f'g{i}': F(f'g{i}', B_(ir, 12+i)) for i in range(4)} | {f'FN{i}': F(f'FN{i}', B_(ir, 8+i)) for i in range(4)} | dict(x=F('x', B_(ir, 7)), N=F('N', B_(ir, 3)), d0=F('d0', B_(ir, 4)))
            u, gr = num(cb[:3]), num([v[f'g{i}'] for i in range(4)])
            for i in range(8): v[f'U{i}_n'] = F(f'U{i}_n', ~((u == i) & v['q0_n']))
            t3 = ~v['U3_n'] & ~(cb[6] | cb[7])
            for i in range(16): v[f'G{i:X}_n'] = F(f'G{i:X}_n', gr != i); v[f'H{i:X}_n'] = F(f'H{i:X}_n', ~((gr == i) & t3))
            ev(v, NET, fix); return v
        v = front(ir); fn = num([v[f'FN{i}'] for i in range(4)]); d, src = ir >> 4 & 6 | v['d0'].to(I), ir & 7; on = lambda k: ~v[k]
        def wire(*dr):                                                           # 値を出すものを全部重ねる。重なれば L が勝つ、無ければ H とみる
            val = torch.full((n,), W16, dtype=I, device=DEV); a_ = b2 = torch.zeros(1, dtype=torch.bool, device=DEV)
            for en, x_ in dr: val = val & (x_ | W(row(en, 2), 0, W16)); b2 = b2 | a_ & en; a_ = a_ | en
            return val, b2
        ra = W(on('T1_n') if v['T1_n'].dim() < 2 else on('T1_n')[2], src, d); rd = r.gather(0, ra.long().expand(n)[None])[0]
        Q, two = wire((on('QR_n'), rd), (on('SB_n'), s), (on('U7_n'), hi << 8 | lo)); clash = {'読出し線': two}
        ble = v['BLE']; b = W(row(ble, 1) | row(ble, 2) | row(ble, 3), Q, b)
        dig = row(v['c2'], 2).to(I) << 1 | row(v['c3'], 2).to(I); prod = (Q >> 4*dig & 15)*(b & 15); adr = (cb[2].to(I) << 3 | cb[3].to(I) << 2 | cb[5].to(I) << 1 | cb[4].to(I)).expand(n)
        rw = ~v['RWR_n']; rw = row(rw, 1) | row(rw, 2) | row(rw, 3); pp.scatter_(0, adr.long()[None], W(rw, prod, pp.gather(0, adr.long()[None])[0])[None]); got = pp.gather(0, adr.long()[None])[0]
        ea = W(row(v['SELX'], 2), x, b); S = W(row(v['OVR'], 2), 8 | row(v['U0_n'], 2).to(I) << 1 | row(v['U0'], 2).to(I), fn); ne = ea ^ W16; cn_n = W(row(v['G2_n'], 2), S >> 3, 1 - c)
        P = a | W(S & 1 > 0, ea, 0) | W(S & 2 > 0, ne, 0); K = a & (W(S & 8 > 0, ea, 0) | W(S & 4 > 0, ne, 0)); t = P + K + 1 - cn_n; Fv = W(row(v['M'], 2), ~(P ^ K) & 255, t & 255) | W(row(v['MH'], 2), ~(P ^ K) & 0xFF00, t & 0xFF00)
        v['COUT_n'] = F('COUT_n', t >> 16 == 0); v['F0'] = F('F0', B_(Fv, 0)); q15, q0b = s >> 15, s & 1; k7 = fn & 7; run = row(v['RUN'], 2)
        fill = W(k7 < 2, 0, W(k7 < 4, c, W(k7 == 4, 0, W(k7 == 7, q0b, q15)))); v['FILL_n'] = F('FILL_n', ~((fill > 0) & ~run)); jc = W(k7 == 0, 1, W(k7 == 1, z, W(k7 == 2, 1 - z, W(k7 == 3, c, W(k7 == 4, 1 - c, 0))))); v['JC_n'] = F('JC_n', v['H9_n'] | (jc == 0))
        sel = (on('PCA_n'), on('SP_n'), on('EA_n')); ma, clash['番地'] = wire((sel[0], pc), (sel[1], sp), (sel[2], ea))
        v['A15'] = F('A15', ma >> 15 > 0); v['NOPROG'] = F('NOPROG', ma >> 14 != 0); v['NODATA'] = F('NODATA', ma >> 14 != 1); v['FFL_n'] = v['FFH_n'] = v['ZL_n'] = v['ZH_n'] = T(1); ev(v, LATE, fix)
        out = W(row(v['SHM'], 2), Fv >> 1 | row(v['TOP'], 2).to(I) << 15, Fv); mem = read(ma & 0x7FFF)
        RL, tl = wire((on('RRELL'), out | 0xFF00), (on('MRD_n'), mem | 0xFF00), (on('PCR_n'), pc | 0xFF00), (on('HC_n'), 0xFF00 | 0x11*(ir & 15))); RH, th = wire((on('RRELH'), out | 255), (on('MRD_n'), mem | 255), (on('PCR_n'), pc | 255)); R = RL & RH
        clash['結果の線'] = tl | th; clash['読みと書き'] = on('MRD_n') & v['MWR']; v['FFL_n'], v['FFH_n'] = F('FFL_n', R & 255 != 255), F('FFH_n', R >> 8 != 255); v['ZL_n'], v['ZH_n'] = F('ZL_n', R & 255 != 0), F('ZH_n', R >> 8 != 0); ev(v, LATE, fix); ev(v, CLOCK[form], fix)
        held = row(v['STOP'], 2); ph += live.to(I); any4 = lambda t: t.any(0) if t.dim() == 2 else t
        stop = live & held; anyc = torch.zeros(1, dtype=torch.bool, device=DEV)
        for k, t_ in clash.items(): ev_[k] |= live & any4(t_); anyc = anyc | row(t_, 2)
        ev_['止まったまま取り合う'] |= stop & anyc
        we = v['WEQ']; we = live & (row(we, 0) | row(we, 1) | row(we, 2) | row(we, 3) & ~held); ev_['プログラムへ書く'] |= we & (ma & 0x4000 == 0); ev_['データへ折り返して書く'] |= we & (ma >= 0xC000)
        wlog = W(we, wlog*1000003 + (ma.long() << 16 | R.long()) + 1, wlog); why = W(stop, ph*0 + 1 + (row(v['HLT_n'], 2)).to(I) + 2*(row(v['NOENT_n'], 2)).to(I), why)
        gw = ~v['GW_n']; gw = live & (row(gw, 0) | row(gw, 1) | row(gw, 2) | row(gw, 3) & ~held); wa = (ir >> 4 & 6 | v['WA0'].to(I)).expand(n) if v['WA0'].dim() < 2 else ir >> 4 & 6 | row(v['WA0'], 2).to(I); r.scatter_(0, wa.long()[None], W(gw, R, r.gather(0, wa.long()[None])[0])[None])
        # q3 の真ん中。クロックの門は、最後の区切り（Q4 の 4 番目）から、開いて H の区切り（1 番目）へ立ち上がるときに取り込む
        mv = live & ~held; edge = lambda k: mv & ~row(v[k], 3) & row(v[k], 0); one = lambda k, i=3: row(v[k], i)
        port = W(edge('OSTB_n'), (ir & 15) << 8 | R & 255, port); nc = W(one('G4_n'), one('COUT').to(I), W(fn & 1 > 0, q0b, q15)); z, c = W(edge('ZCK'), (~one('ZD_n')).to(I), z), W(edge('CCK'), nc, c)
        smr, sml = one('SMR'), one('SML'); sh = edge('SHCK')
        s = W(sh, W(smr & sml, Q, W(smr, s >> 1 | one('FILLR').to(I) << 15, W(sml, s << 1 & W16 | (~one('FILL_n')).to(I), s))), s)
        lo, hi = W(edge('PRL'), got & 255, lo), W(edge('PRH'), got & 255, hi); x = W(edge('XCK'), R, x); ir = W(edge('IRCK'), R, ir)
        # q3 の終わり（SCK）。替わった後の値と命令語で、左辺・PC・SP・数え役を進める
        v2 = front(ir); v2 |= {k: v[k] for k in ('JC_n', 'COUT_n', 'FILL_n', 'FFL_n', 'FFH_n', 'ZL_n', 'ZH_n', 'F0', 'A15', 'NOPROG', 'NODATA')}; ev(v2, LATE, fix); two_ = lambda k: row(v2[k], 3); rd = r.gather(0, ra.long().expand(n)[None])[0]
        Q, _ = wire((on('QR_n'), rd), (on('SB_n'), s), (on('U7_n'), hi << 8 | lo)); ea = W(row(v['SELX'], 2), x, b); a = W(mv, Q, a); pc = W(mv, W(~two_('PCL_n'), ea, pc + two_('PCE').to(I) & W16), pc)
        sp = W(mv & ~two_('SPE_n'), sp + 2*two_('UP').to(I) - 1 & W16, sp); cnt = W(mv, W(~two_('LD_n'), two_('J').to(I)*0x41, cnt + 1 & 255), cnt)
        live = mv & (cnt != 0)
        if not bool(live.any()): break
    return dict(r=r, pc=pc, sp=sp, c=c, z=z, why=why, ph=ph, port=port, w=wlog, live=live.to(I), pp=pp), ev_
def differ(x, y): return sum(((x[k] != y[k]).any(0) if x[k].dim() == 2 else x[k] != y[k]) for k in x if k != 'pp') > 0

def small():
    """いまの CPU の道具と同じ答えか。機械は ctl16.Machine と 1 命令ずつ、MUL は mul16.pins と、ALU は alu8 の IC のモデルと比べる"""
    t0 = time.time(); rnd = random.Random(3); st = start([rnd.choice(WORDS) for _ in range(3000)]); m = (st['w'] >> 12 != 14); st = keep(st, m); end, e = go(st); assert not any(bool(x.any()) for x in e.values()) and not bool(end['live'].any())
    h = {k: v.cpu() for k, v in st.items()}; f = {k: v.cpu() for k, v in end.items()}; k = 0
    for i in range(len(h['w'])):
        class Mem(dict):
            def __getitem__(s, a):
                if a in s.keys(): return dict.__getitem__(s, a)
                if a == s.at: return s.w
                if a == s.at + 1: return s.imm
                q = (a*40503 + s.salt)*2654435761 >> 13; return W16 if q >> 20 & 7 == 0 else q & W16
        c = ctl16.Machine({}); c.m = Mem(); c.m.at, c.m.w, c.m.imm, c.m.salt = (int(h[n][i]) for n in ('pc', 'w', 'imm', 'salt')); c.r = [int(x) for x in h['r'][:, i]]; c.pc, c.sp, c.c, c.z, c.x, c.s, c.a, c.b = (int(h[n][i]) for n in 'pc sp c z x s a b'.split()); c.ports = {p: 0x11*p for p in range(16)}
        c.ir = int(h['w'][i]); was = dict(c.ports)
        while c.phase() and c.cnt: pass
        mine, theirs = [int(x) for x in f['r'][:, i]] + [int(f[n][i]) for n in ('pc', 'sp', 'c', 'z', 'ph')] + [int(f['why'][i]) > 0], c.r + [c.pc, c.sp, c.c, c.z, c.n, bool(c.why)]
        assert mine == theirs, (f'{int(h["w"][i]):04X}', c.why, mine, theirs, [int(h[n][i]) for n in 'pc sp c z x s a b'.split()], h['r'][:, i].tolist()); k += 1
        out = [(p, v) for p, v in c.ports.items() if was[p] != v]; po = int(f['port'][i]); assert (out == [] and (po < 0 or was[po >> 8] == po & 255)) or out == [(po >> 8, po & 255)]
        lg = 0
        for a_, v_ in c.m.items(): lg = (a_ << 16 | v_) + 1
        assert int(f['w'][i]) == lg
    q = mul16.PAIRS[::5]; mul(pairs=q); w = torch.full((len(q),), 0xE302, dtype=I, device=DEV); s2 = start([0xE302]*len(q)); s2['r'][0], s2['r'][2] = (torch.tensor(x, dtype=I, device=DEV) for x in zip(*q)); en, e = go(s2, limit=80)
    pr = s2['r'][0].long()*s2['r'][2]; assert bool(((en['r'][1].long() << 16 | en['r'][0]) == pr).all()) and int(en['ph'].min()) == int(en['ph'].max()) == isa16.LEN['MUL'] and not any(bool(x.any()) for x in e.values())
    for i, (x_, y_) in enumerate(q[::40]): assert [int(v) for v in en['pp'][:, i*40]] == mul16.pins(x_, y_, True)[3]
    from sim.ic74.ic74181 import ic74181; from sim.ic74.ic74182 import ic74182; j = 0
    for s_, m_, cn in itertools.product(range(16), (0, 1), (0, 1)):                  # 1 組ずつ GPU に渡すと、ほかの計算と同時のときに待ちが積み重なるので、機能ごとにまとめる
        ab = [(rnd.randrange(65536), rnd.randrange(65536)) for _ in range(47)]; ta, tb = (torch.tensor(x, dtype=I, device=DEV) for x in zip(*ab)); g_, co = alu_gate(ta, tb, s_, m_, torch.tensor(cn, dtype=I, device=DEV)); g_, co = g_.tolist(), co.expand(47).tolist()
        for n, (a_, b_) in enumerate(ab):
            c_, F_ = cn, 0
            for card in (0, 8): l = ic74181(a_ >> card & 15, b_ >> card & 15, s_, m_, c_); u = ic74181(a_ >> card + 4 & 15, b_ >> card + 4 & 15, s_, m_, ic74182(c_, (l.p, 1, 1, 1), (l.g, 1, 1, 1)).cnx); F_ |= (l.f | u.f << 4) << card; c_ = u.cn4
            assert (int(g_[n]), int(co[n])) == (F_, c_), (a_, b_, s_, m_, cn); j += 1
    print(f'## 小さな場面: 機械 {k:,} 命令（ctl16.Machine）、MUL {len(q)} 組（mul16.py と、記憶に残る積）、ALU {j:,} 組（sim/ic74 の 181・182）で一致、{time.time()-t0:.1f} 秒')

def judge(st, ref, faults, form, limit, lanes=2_000_000):
    """固着の組のリスト。組ごとに同じ命令の束を 1 つずつ割り当て、まとめて動かす。戻り値は、組ごとに起きたことの集まり"""
    m = st['w'].numel(); out = []; step = max(1, lanes//m)
    for i in range(0, len(faults), step):
        part = faults[i:i+step]; k = len(part); fix = {}; big = lambda d: {a: x.repeat(*[1]*(x.dim() - 1), k) for a, x in d.items()}
        for j, f in enumerate(part):
            for o, v in f: a = fix.setdefault(o, torch.tensor([[1], [0]], dtype=torch.bool).repeat(1, k)); a[:, j] = bool(v)   # 0 固着 (0, 0)、1 固着 (1, 1)
        fix = {o: a.to(DEV).repeat_interleave(m, 1) for o, a in fix.items()}
        end, e = go(big(st), fix, form, limit); e['違い'] = differ(end, big(ref)); hit = {a: x.view(k, m).any(1).tolist() for a, x in e.items()}
        out += [{a for a in hit if hit[a][j]} for j in range(k)]
    return out
def scenes(per, seed=16):
    """正しいプログラム: 命令表にある語だけ、故障なしで動かして止まらないか HLT で終わるもの。誤ったプログラム: 番地の誤りで止まるもの。MUL は別に少数"""
    st = start([w for w in WORDS if w >> 12 != 14]*per, seed); end, e = go(st); assert not any(bool(x.any()) for x in e.values()); hlt = (st['w'] & 0xFF00) == 0x9F00; ok = (end['why'] == 0) | hlt
    good, wrong = keep(st, ok), keep(st, ~ok); m = start([0xE302]*64, seed)
    return {n: (s, go(s, limit=l)[0], l) for n, s, l in (('正しい', good, 9), ('誤った', wrong, 9), ('MUL', m, 74))}
BAD = EV + ('止まったまま取り合う', 'プログラムへ書く', 'データへ折り返して書く')
def stuck(form='今', per=20):
    t0 = time.time(); sc = scenes(per); sites = SITES(form); name = [f'{o}={v}' for o, v in sites]; got = {n: judge(s, ref, [(x,) for x in sites], form, l) for n, (s, ref, l) in sc.items()}
    right = {f: a | b for f, a, b in zip(name, got['正しい'], got['MUL'])}; wrong = dict(zip(name, got['誤った'])); show = lambda f: f'{len(f)} 通り' + (f' {f}' if 0 < len(f) < 45 else '')
    print(f'\n## 1 か所の固着（{form}の式）: {len(name)} 通り × ' + '、'.join(f'{k} {s["w"].numel():,} 命令' for k, (s, _, _) in sc.items()) + f'、{time.time()-t0:.1f} 秒')
    for k in BAD: print(f'{k}: 正しいプログラムで {show([f for f in name if k in right[f]])}　誤ったプログラムのときだけ {show([f for f in name if k in wrong[f] and k not in right[f]])}')
    print('どれかの線を取り合う: ' + show([f for f in name if right[f] & set(EV)])); quiet = [f for f in name if not right[f] and f.split('=')[0] not in SILENT]; seen = [f for f in quiet if wrong[f]]
    print('この模型では決められない: ' + show([f for f in name if not right[f] and f.split('=')[0] in SILENT]))
    print(f'正しいプログラムだけでは何も変わらない: {len(quiet)} 通り。誤ったプログラムで違いが出る {show(seen)}\n　どちらでも出ない {show([f for f in quiet if f not in seen])}'); return right, quiet
def pair(form='今', per=2):
    """正しいプログラムでは気づけない固着が先に 1 か所あり、そのあとにもう 1 か所。どちらか 1 か所だけでは起きなかったことを数える"""
    right, quiet = stuck(form); t0 = time.time(); sc = scenes(per, 17); un = lambda f: (f.split('=')[0], int(f[-1])); ps = [(a, b) for a in quiet for b in right if a.split('=')[0] != b.split('=')[0]]
    got = [set().union(*x) for x in zip(*(judge(s, ref, [(un(a), un(b)) for a, b in ps], form, l) for s, ref, l in (sc['正しい'], sc['MUL'])))]
    print(f'\n## 2 か所の固着（{form}の式）: 気づけない {len(quiet)} 通り × もう 1 か所、{len(ps):,} 組 × {sc["正しい"][0]["w"].numel():,} 命令と MUL、{time.time()-t0:.1f} 秒')
    for k in BAD:
        new = [(a, b) for (a, b), g in zip(ps, got) if k in g and k not in right[b]]; print(f'{k}: 1 か所だけでは起きなかった組 {len(new)}　先にある固着ごと {dict(Counter(a for a, _ in new).most_common())}' + (f'　{new}' if 0 < len(new) < 30 else ''))

# ---- 5. 書込みの前の確かめ方の比較。ローダから主記憶の板へ 16 bit を渡し、板が持った値が違うのに書込みへ進むのは、どの故障のときか
# 故障: 線 = 板の間の線の固着、橋 = 2 本が触れて L が勝つ、持 = 受けた値を持つ FF の出力の固着、比 = 比較器のその bit がいつも「等しい」。1 要素 1 故障（の組）× 値で並べる
# 送り返す形にだけある故障（8 bit の IC ごと）: 押 = ローダの 541 が放さない、残 = 板の 541 が返さない（線はプルアップで H）
ONE = [(k, i, b) for k in ('線', '持') for i in range(16) for b in (0, 1)] + [('橋', i, j) for i in range(16) for j in range(i + 1, 16)] + [('比', i, 1) for i in range(16)]
BACK = [(k, i, 2) for k in ('押', '残') for i in (0, 1)]
FORMS = ('3 回送る', '送り返す', '送り返す＋始めの点検')
def link(form, v, fs):
    """v は値の配列。戻り値は、故障（の組）ごとの（板が持った値, 書込みへ進むか）"""
    col = lambda f: torch.tensor([f(x) for x in fs], dtype=I, device=DEV)[:, None]; mask = lambda k, b: col(lambda x: sum(1 << f[1] for f in x if f[0] == k and f[2] == b))
    l0, l1, h0, h1, see = mask('線', 0), mask('線', 1), mask('持', 0), mask('持', 1), W16 & ~mask('比', 1)
    br = [[next(((f[1], f[2]) for f in x[n:n+1] if f[0] == '橋'), (0, 0)) for x in fs] for n in (0, 1)]; br = [torch.tensor(x, dtype=I, device=DEV) for x in br if any(a != b for a, b in x)]
    def wire(x):
        for p in br: a, b = p[:, :1], p[:, 1:]; low = x >> a & x >> b & 1; x = x & ~(1 << a | 1 << b) | low << a | low << b
        return (x | l1) & ~l0
    rot = lambda x: (x << 1 | x >> 15) & W16; take = lambda x: (wire(x) | h1) & ~h0; h = take(v)
    push, off = (col(lambda x: sum(255 << 8*f[1] for f in x if f[0] == k)) for k in ('押', '残'))
    if form == FORMS[0]: return h, ((wire(v ^ W16) ^ h ^ W16) & see == 0) & ((wire(rot(v)) ^ rot(h)) & see == 0)
    back = lambda x, now: (wire((take(x) | off) & (now | W16 & ~push)) ^ now) & see == 0; ok = back(v, v)   # now = 比べるときにローダが持つ値。比べる相手と、押 のときに線へ出る値は同じもの
    if form == FORMS[2]:                                                       # 書き始める前に 1 回: 0000・FFFF・1 が 1 つの 16 語が返ることと、板が受けたあとでローダの値を 1 bit 変えると「違う」が出ること
        for x in (0, W16, *(1 << i for i in range(16))): ok = ok & back(torch.tensor([[x]], dtype=I, device=DEV), x)
        for i in range(16): ok = ok & ~back(v, v ^ 1 << i)
    return h, ok
def echo(step=256):
    t0 = time.time(); v = torch.arange(1 << 16, dtype=I, device=DEV)[None]; print('\n## 書込みの前の確かめ方（16 bit の全 65,536 値 × 故障。板が持った値が違うのに書込みへ進む値が 1 つでもある故障の数）')
    for form in FORMS:
        one = ONE + (BACK if form != FORMS[0] else []); two = [(f, g) for n, f in enumerate(one) for g in one[n+1:] if f[:2] != g[:2] or f[0] == '橋']
        h, ok = link(form, v, [()]); assert bool((h == v).all() and ok.all()), form; res = []
        for fs in ([(f,) for f in one], two):
            hit = []
            for i in range(0, len(fs), step): h, ok = link(form, v, fs[i:i+step]); hit += (ok & (h != v)).any(1).tolist()
            res.append((sum(hit), len(fs), dict(Counter('＋'.join(sorted(x[0] for x in f)) for f, t in zip(fs, hit) if t))))
        print(f'{form}: 1 か所 {res[0][0]}/{res[0][1]}、2 か所 {res[1][0]}/{res[1][1]:,} {res[1][2]}')
    print(f'{time.time()-t0:.1f} 秒')

if __name__ == '__main__':
    want = sys.argv[1:] or ['state', 'mul', 'pair', 'echo', 'alu']; print(f'{torch.__version__}、{torch.cuda.get_device_name(0) if DEV == "cuda" else "CPU"}'); small()
    for w in want:
        if w in ('state', 'stuck', 'pair'):
            for form in ('前', '今'): globals()[w](form)
        elif w != 'small': globals()[w]()
    if DEV == 'cuda': print(f'\n使った GPU のメモリの最大 {torch.cuda.max_memory_allocated()/2**30:.1f} GB')
