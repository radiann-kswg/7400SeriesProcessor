"""7400sCCP16 のクロックまわりを、ゲート 1 個ずつの遅れをばらつかせて動かし、取り込みの線と書込みの線に余分な縁（ひげ）が出ないかを GPU で見る。
ゲートの遅れだけの計算で、配線・電圧・立上りの傾き・実測は含まない。使い方: 端末 Halvan で  <_gpu-env の python> -B work-in-progress/2026-12-24_ccp16_clock/race16.py [並べる数] [区切りの数]"""
import random, sys, time
from collections import Counter
from pathlib import Path
import torch
HERE = Path(__file__).resolve().parent; sys.dont_write_bytecode = True
for p in (HERE, HERE.parent/'2026-12-23_ccp16_requirements'): sys.path.insert(0, str(p))
import clock16, ctl16, isa16
DEV = 'cuda' if torch.cuda.is_available() else 'cpu'; U8 = torch.uint8
# いちばん遅い値 ns。ctl16.SLOW と、hw/elec の 74・138・139・157・244。いちばん速い値は資料に無いものが多いので、どれも 1 ns から
MAX = {**ctl16.SLOW, '30': 35, '157': 30, '138': 22, '139': 38, '154': 44, 'FF': 44, 'buf': 18, 'inv': 11}
HALF = 320                                                                                # 時計の半分 ns。実物は 1,250 ns 以上なので、計算の方が厳しい
WATCH = 'IRCK XCK CCK ZCK PRL PRH OSTB_n SHCK SCK'.split(); LOW, HIGH = 'GW_n RWR_n'.split(), 'BLE WEQ'.split()   # 立上りで取り込む線。L の間だけ書く線。H の間は素通しの BLE と、書込みの要求 WEQ

def netlist(form):
    """(出力, 種類, OR か, 反転か, 入力) の一覧と、保持の一覧。form = '今'、'途中'（直す前。q0_n に Q1 を入れず、CAP_n に GO が入っている）、'前'（main 1a09b3f まで。q3 の終わりだけで全部を動かす）"""
    g = []; clock = {'今': ctl16.CLOCK.replace('CAP_n', 'CAPb_n'), '途中': ctl16.CLOCK}.get(form, ctl16.CLOCK.replace('CAP_n', 'q3_n').replace('CAP', 'q3'))
    for o, t, a, _ in ctl16.parse(ctl16.NET) + ctl16.parse(clock): g.append((o, t, t == '32', t not in ('11', '32'), a.split()))
    for o, t, a in clock16.ROWS:
        if form == '途中' and o == 'CAP_n': a = ['last_n', 'CF']
        g.append((o, '11', False, True, a) if t == '132' else (o, t, t == '32', t != '32', a) if t != '157' else (o, t, None, None, a))
    g += [(o, t, False, t == '00', a) for o, t, a in clock16.SEND if form == '今' or o == 'SCK']   # 板へ配る。前の形も、数え役は q3 の終わりで動く
    g.append(('q0_n', '139', False, True, {'今': ['SCK', 'k2b', 'k1b'], '途中': ['SCK', 'Q2_n']}.get(form, ['Q1', 'Q2_n'])))   # 今: 配ったあとの SCK も条件に入れるので、線を放すのは必ず取り込みの後。途中: Q1 を入れないと、q2 → q3 で SCK が遅れて落ちる間だけ q0 に見える
    g += [(f'k{i}', 'inv', False, True, [f'c{i}']) for i in range(3)] + [(f'k{i}', 'inv', False, True, [f'g{i-12}']) for i in range(12, 16)]
    if form == '今': g += [('k1b', 'inv', False, True, ['Q1b_n']), ('k2b', 'inv', False, True, ['Q2b'])]   # 139 の中の反転
    g = [(o, t, r, n, [('Q2b' if form == '今' else 'Q2') if i == 'q12' else i for i in a]) for o, t, r, n, a in g]      # 書込みの窓 q12 は、保持 Q2 を配ったもの（前は Q2 の出力そのもの）
    pick = lambda i, n, hi, lo: [hi(b) if i >> b & 1 else lo(b) for b in range(n)]
    g += [(f'U{i}_n', '138', False, True, pick(i, 3, 'c{}'.format, 'k{}'.format) + ['q0_n']) for i in range(8)]
    for i in range(16):
        a = pick(i, 4, 'g{}'.format, lambda b: f'k{b+12}'); g += [(f'G{i:X}_n', '154', False, True, a), (f'H{i:X}_n', '154', False, True, a + ['U3', 'RUNq'])]
    g += [('U3', 'inv', False, True, ['U3_n']), ('RUNq', 'inv', False, True, ['RUN'])]     # 154 の許可 2 本（L で有効）
    ff = [('Q1', 'CK', 'D1'), ('Q2', 'CK', 'D2'), ('SY', 'CK', 'go'), ('GO', 'CK', 'SY'), ('RS', 'CK', 'RST'), ('CF', 'CK_n', 'last'), ('RF', 'CF_n', 'RS'), ('RQ', 'RQCK', 'ONE')]
    return g + [('last', 'inv', False, True, ['last_n'])], ff
EXT = 'CK RST HALT_n FAST_n STEP_n TICK_n STOP NODATA LOAD ONE ZERO'.split()
WORDBITS = [(f'FN{i}', 8 + i) for i in range(4)] + [(f'g{i}', 12 + i) for i in range(4)] + [('x', 7), ('N', 3), ('d0', 4)]

def places():
    """命令の (語, 数え役)。命令表の 40 命令を ctl16 の機械で動かし、通った所を全部集める"""
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()): ctl16.check()
    return sorted({k[:2] for k in ctl16.Machine.memo})

TRACE = '--trace' in sys.argv
def run(form, B, cells, seed, known):
    t0 = time.time(); torch.manual_seed(seed); gates, ffs = netlist(form)
    names = EXT + [n for n, _ in WORDBITS] + [f'c{i}' for i in range(8)] + [x for f in ffs for x in (f[0], f[0] + '_n')] + [g[0] for g in gates]; ix = {n: i for i, n in enumerate(names)}; assert len(ix) == len(names)
    ones, zero, E = ix['ONE'], ix['ZERO'], len(EXT); R = lambda *a, **k: torch.randint(*a, device=DEV, **k)
    simple = [g for g in gates if g[1] != '157']; mux = [g for g in gates if g[1] == '157']; K = max(len(g[4]) for g in simple)
    pin = torch.tensor([[ix[i] for i in g[4]] + [zero if g[2] else ones]*(K - len(g[4])) for g in simple], device=DEV); isor = torch.tensor([[int(g[2])] for g in simple], device=DEV, dtype=U8); inv = torch.tensor([[int(g[3])] for g in simple], device=DEV, dtype=U8)
    mp = torch.tensor([[ix[i] for i in g[4]] for g in mux], device=DEV); outs = [g[0] for g in simple] + [g[0] for g in mux]; kinds = [g[1] for g in simple] + ['157']*len(mux)
    stor = [n for n, _ in WORDBITS] + [f'c{i}' for i in range(8)] + [x for f in ffs for x in (f[0], f[0] + '_n')]; outs += stor; kinds += ['FF']*len(stor); where = torch.tensor([ix[n] for n in outs], device=DEV); M = len(outs)
    D = 64; lim = torch.tensor([[MAX[k]] for k in kinds], device=DEV); d = 1 + (torch.rand((M, B), device=DEV)*lim).long().clamp(max=D - 2)      # 1 〜 いちばん遅い値。IC の足ごと、並べた 1 本ごとに別々
    word = torch.tensor([k[0] for k in known], device=DEV); cnt = torch.tensor([k[1] for k in known], device=DEV); pickn = R(0, len(known), (B,)); S_w, S_c, W = word[pickn], cnt[pickn], word[R(0, len(known), (B,))]
    S = {f[0]: torch.zeros(B, dtype=U8, device=DEV) for f in ffs}; S['SY'] += 1; S['GO'] += 1                                          # q3 の最後の区切り、速い運転から始める
    free = torch.arange(B, device=DEV) >= B//2                                             # 後ろ半分は、スイッチをでたらめな時刻に動かす
    V = torch.zeros((len(names), B), dtype=U8, device=DEV); V[ones] = 1; V[ix['HALT_n']] = 1; V[ix['STEP_n']] = 1; V[ix['TICK_n']] = 1
    def func():
        x = V[pin]; a = x.amin(1); o = x.amax(1); y = torch.where(isor == 1, o, a) ^ inv; m = V[mp]; z = torch.where(m[:, 0] == 1, m[:, 2], m[:, 1])
        st = [(S_w >> b & 1).to(U8) for _, b in WORDBITS] + [(S_c >> i & 1).to(U8) for i in range(8)] + [y_ for f in ffs for y_ in (S[f[0]], 1 - S[f[0]])]; return torch.cat([y, z, torch.stack(st)])
    for _ in range(60): V[where] = func()
    ring = func()[None].repeat(D, 1, 1); H = lambda n: V[ix[n]]
    watch = torch.tensor([ix[n] for n in WATCH], device=DEV); low = torch.tensor([ix[n] for n in LOW + HIGH], device=DEV); acc = torch.zeros((len(WATCH), B), dtype=torch.int16, device=DEV); acl = torch.zeros((len(low), B), dtype=torch.int16, device=DEV)
    want = torch.zeros((len(WATCH), B), dtype=torch.int16, device=DEV); wl = torch.zeros((len(low), B), dtype=torch.int16, device=DEV); live = torch.zeros(B, dtype=torch.bool, device=DEV); wide = torch.zeros(B, dtype=torch.int32, device=DEV)
    bad, phases, clash, fight = Counter(), 0, Counter(), torch.zeros(B, dtype=torch.int32, device=DEV); last = {f[0]: torch.full((B,), 10**6, dtype=torch.int32, device=DEV) for f in ffs}; late = Counter(); width = [10**9, 0]; since = torch.full((B,), 10**6, dtype=torch.int32, device=DEV); early = {}
    REL = {'読出し線を放す': ['QR_n', 'SB_n', 'U7_n'], '数え役の許可が動く': ['LD_n', 'J'], 'PC・SP の許可が動く': ['PCE', 'SPE_n', 'pcl']}
    T = 2*HALF*cells + HALF; TR = [n for n in 'Q1 Q2 GO CF RF q0_n SCK CAP_n T0_n WEQ WE DATA NODATA WW_n WE5_n W_n GF_n G6_n G7_n GA_n U4_n U5_n c0 c1 c2 HTD_n'.split()]; tri = torch.tensor([ix[n] for n in TR], device=DEV); hist = torch.zeros((8*HALF, len(TR), B), dtype=U8, device=DEV) if TRACE else None
    for t in range(1, T):
        old = V.clone(); F = func(); ring[t % D] = F; V[where] = ring.gather(0, ((t - d) % D)[None])[0]; ph = t % (2*HALF); V[ix['CK']] = int(ph < HALF)
        if t % 7 == 0:                                                                     # スイッチ。中ほどの列で、平均して数区切りに 1 回
            r = torch.rand((5, B), device=DEV); p = 7/(2*HALF*6); flip = (r < p) & free; V[ix['FAST_n']] ^= flip[0].to(U8); V[ix['HALT_n']] ^= flip[1].to(U8); V[ix['STEP_n']] ^= flip[2].to(U8); V[ix['RST']] ^= (flip[3] & (r[4] < (V[ix['RST']] + .15))).to(U8)
        noise = (S['Q2'] == 0) | ((S['Q1'] == 1) & (ph < HALF)); V[ix['STOP']] = R(0, 2, (B,), dtype=U8)*noise   # STOP は q1 の前半まで落ち着かないものとして、でたらめに動かす
        V[ix['NODATA']] = R(0, 2, (B,), dtype=U8)*((S['Q2'] == 0) & ((S['Q1'] == 0) == (ph >= HALF)))   # 番地の区切りが動くのは、命令語・X が替わる q3 の真ん中から q0 の真ん中まで。窓が開く前に落ち着くこと（ISA16.md 7 章の時間の表）が前提
        up = (V == 1) & (old == 0); dn = (V == 0) & (old == 1); acc += up[watch]; acl[:2] += up[low[:2]]; acl[2:] += dn[low[2:]]
        if hist is not None: hist[t % (8*HALF)] = V[tri]
        for f, ck, dd in ffs:                                                              # 保持。入る値が縁の 20 ns 前から動いていたら、結果はどちらになるか分からない
            ch = V[ix[dd]] != old[ix[dd]]; last[f] = torch.where(ch, 0, last[f] + 1); e = up[ix[ck]]
            if bool(e.any()):
                near = e & (last[f] < 20)
                if f not in ('SY', 'RS'): late[f] += int(near.sum())
                S[f] = torch.where(e, torch.where(near, R(0, 2, (B,), dtype=U8), V[ix[dd]]), S[f])
        S['RQ'] = S['RQ']*H('RQC_n'); sck = up[ix['SCK']]; S_c = torch.where(sck, torch.where(H('LD_n') == 0, H('J').long()*0x41, S_c + 1 & 255), S_c)*(S['RF'] == 0); S_w = torch.where(up[ix['IRCK']], W, S_w)
        since = torch.where(sck, 0, since + 1)
        for name, ns in REL.items():
            for n in ns:
                c = (V[ix[n]] != old[ix[n]]) & (since < HALF) & live
                if bool(c.any()): early[name] = min(early.get(name, 10**9), int(since[c].min()))
        two = ((H('QR_n') == 0).to(U8) + (H('SB_n') == 0).to(U8) + (H('U7_n') == 0).to(U8) > 1) | ((H('MRD_n') == 0).to(U8) + (H('PCR_n') == 0).to(U8) + (H('RRELH') == 0).to(U8) > 1); fight += two & live
        if form == '今': bad['HTD_n'] += int(((H('HTD_n') == 0) & (S['Q1'] | S['Q2'] == 1) & live).sum())      # ローダに渡してよい合図は、q3 の外では出ない
        wide += (H('Q2') == 1); clash['取り合い ns 最長'] = 0
        if ph == HALF:                                                                     # 時計の立下り。q2 の真ん中で、この位相に出るはずの縁を決める。q0 の真ん中で答え合わせ
            q0, q2 = (S['Q1'] == 1) & (S['Q2'] == 0), (S['Q1'] == 0) & (S['Q2'] == 1); b = lambda n: H(n).to(torch.int16)
            w = torch.stack([1 - b('T0_n'), b('XEN'), b('CEN'), 1 - b('Z3_n'), 1 - b('U3_n'), 1 - b('U6_n'), 1 - b('HD_n'), b('ONE'), b('ONE')]); want = torch.where(q2, w, want); wl = torch.where(q2, torch.stack([b('RW'), b('wr') & b('c6'), b('bl'), b('WE')]), wl)
            ok = q0 & live; phases += int(ok.sum())
            for i, n in enumerate(WATCH): bad[n] += int((ok & (acc[i] != want[i])).sum())
            if TRACE and hist is not None:
                for i, n in enumerate(LOW + HIGH):
                    x = (ok & (acl[i] != wl[i])).nonzero()
                    if len(x):
                        c = int(x[0]); h = torch.roll(hist, -(t % (8*HALF)), 0)[:, :, c].cpu(); print('  追跡', form, n, t, c, 'free' if bool(free[c]) else '', '語', f'{int(S_w[c]):04X}', '数え役', int(S_c[c]), '出た', int(acl[i][c]), 'はず', int(wl[i][c]))
                        for j, m in enumerate(TR): e = [(k - 8*HALF, int(h[k, j])) for k in range(1, 8*HALF) if h[k, j] != h[k - 1, j]]; print('   ', m, int(h[0, j]), e[-14:])
                        hist = None; break
            for i, n in enumerate(LOW + HIGH): bad[n] += int((ok & (acl[i] != wl[i])).sum())
            if bool(ok.any()): clash['取り合い'] = max(clash['取り合い'], int(fight[ok].max())); width = [min(width[0], int(wide[ok].min())), max(width[1], int(wide[ok].max()))]
            acc = torch.where(q0, 0, acc); acl = torch.where(q0, 0, acl); fight = torch.where(q0, 0, fight); wide = torch.where(q0, 0, wide); live = live | q0; W = torch.where(q0, word[R(0, len(known), (B,))], W)
    tot = sum(bad.values()); mem = torch.cuda.max_memory_allocated()/2**30 if DEV == 'cuda' else 0
    print(f'{form}の形: {phases:,} 位相 × {len(WATCH) + len(low)} 本。余分な縁・足りない縁 {tot:,}' + ('（' + '、'.join(f'{n} {c:,}' for n, c in bad.most_common() if c) + '）' if tot else '') + f'。保持に入る値が縁の間際に動いた数 {sum(late.values()):,}' + (f'（{dict(late)}）' if sum(late.values()) else '') + f'。窓の幅 {width[0]}〜{width[1]} ns（2 区切り = {4*HALF}）')
    print(f'  SCK が立ち上がってから、' + '、'.join(f'{k}まで最短 {v} ns' for k, v in early.items()) + f'。位相の替わり目に 2 つが線へ出ている時間は最長 {clash["取り合い"]} ns。{time.time()-t0:.0f} 秒、GPU のメモリ {mem:.1f} GB')
    return tot, sum(late.values())
if __name__ == '__main__':
    B, cells = (int(x) for x in ([a for a in sys.argv[1:] if a.isdigit()] + ['65536', '24'][len([a for a in sys.argv[1:] if a.isdigit()]):])[:2]); known = places(); print(f'## 遅れのばらつき（{DEV}、{torch.cuda.get_device_name(0) if DEV == "cuda" else ""}）　命令の途中の所 {len(known):,} か所から、ゲートごとに 1 ns 〜 いちばん遅い値')
    a, m = run('前', B//4, cells, 1, known), run('途中', B//4, cells, 1, known); b = run('今', B, cells, 2, known); assert m[0] > 0 and b == (0, 0), (a, m, b)
