"""7400sCCP16 の書込みの窓を、クロックの外から見張る回路の案（16-A58）。主記憶の板に置く IC 4 個。論理と時刻だけで、電圧・配線・実測は含まない。
使い方: リポジトリの直下で  py -3 -B work-in-progress/2026-12-24_ccp16_drive/watch16.py　標準ライブラリのみ。外れたら assert で止まる。"""
import functools, sys
from collections import Counter, defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.dont_write_bytecode = True
for d in ('2026-12-23_ccp16_requirements', '2026-12-24_ccp16_clock'): sys.path.insert(0, str(HERE.parent/d))
import clock16, ctl16, isa16

# ---- 回路。1 行が NAND 1 個。入力 2 本は 74x132（シュミット。前の 4 行）、3 本までは 74x10（後の 3 行）。ほかに 74x221（2 つとも使う）と 74x74（2 つとも使う）
GATE = '''
WEQ_n = WEQ ; WE_n = WEQ MONO ; PERMIT_n = PWROK FAULT_n ; PERMIT = PERMIT_n
MONO_i = MONO ; BAD = WEQ_n MONO_i WE_n ; INH = ARM PERMIT
'''
# 74x221 の前半 MONO と後半 T2: INH が L のとき、WEQ の立上りで両方が始まる。INH の立下りでも WEQ が H なら始まる部品なので、ARM で防ぐ
# 74x74 の片方 ARM:   PRE_n = WEQ、CLR_n = PERMIT。許可が落ちたあとは、WEQ が一度 L になるまで始めさせない
# 74x74 の片方 FAULT: CLK = T2_n の立上り、D = BAD、CLR_n = 解除の押しボタン。T2 が終わった時に、WEQ か MONO が H のまま、または WE_n が L のままなら 1
# FAULT は 1 本でクロックの板へ戻す。HALT_n = 05(FAULT)、「速い」のスイッチの戻り先 = 05(HALT_n)。命令の切れ目で止まる。線が抜けると受け側のプルアップで FAULT と同じになる
ROWS = [(o.strip(), a.split()) for o, a in (r.split('=') for r in GATE.strip().replace('\n', ' ; ').split(' ; '))]
WLINE = 'WEQ WEQ_n WE_n PERMIT_n PERMIT MONO_i BAD INH MONO T2_n ARM FAULT FAULT_n PWROK'.split()   # 固める線。221 の使わない出力 MONO_n・T2 は含めない

# ---- 時間。us。係数は 74x221 の資料の保証（0.1 uF・10 kΩ、−40〜85 ℃）を当て、R ±1 %・C ±5 %。足される時間 0〜0.2 us は代表値の 2 倍（2026-12-23_ir_open/README.md と同じ取り方）
K = (0.602, 0.798); rc = lambda kohm, nf: (K[0]*kohm*.99*nf*.95, K[1]*kohm*1.01*nf*1.05 + .2)
TW, T2 = rc(7.5, 1), rc(20, 1); CELL = (2.5, 5.0)                                        # 7.5 kΩ × 1 nF、20 kΩ × 1 nF。CELL は 1 区切りの範囲（16-A52）
NEED = 3.8                                                                               # q1 の始まりから、主記憶へ書く値が落ち着くまでに見込む時間。8 の枠の合計（ctl16.py の times）
STEPS, WRITE = 5, 3                                                                      # 5 位相の命令をくり返し、4 番目の位相で書く

def watch(v, fix):
    """ゲートと ARM を落ち着くまで計算する"""
    v = v | {k: x for k, x in fix.items() if k in v}
    for _ in range(6):
        old = dict(v)
        for o, a in ROWS: v[o] = fix[o] if o in fix else 1 - all(v[i] for i in a)
        if 'ARM' not in fix: v['ARM'] = 1 if not v['WEQ'] else 0 if not v['PERMIT'] else v['ARM']
        if v == old: return v
    raise AssertionError('落ち着かない')
@functools.lru_cache(None)
def wave(cfix=(), line=(), con=0., cells=60, halt=None):
    """クロックの回路だけを動かす。時刻の単位は区切り。con から cfix（回路の線）・line（板の外の線 WE・DATA・Q2b・WEQ）を固める。halt = 異常の印が届いた時刻。
    返り値は、変わった所だけの (時刻, WEQ, 番地が動いたか) と、進んだ位相の数"""
    s, e, k, q3, out, phases, last = clock16.RESET_, {**clock16.ENV, 'FAST': 1}, 0, 1, [], 0, None; cf = lf = {}
    ev = sorted([(float(i), 1, 'rise') for i in range(cells)] + [(i + .5, 1, 'fall') for i in range(cells)] + [(max(con, 0.), 0, 'con')] + ([(halt, 2, 'halt')] if halt is not None else []))
    for t, _, what in ev:
        if what == 'rise': s = clock16.rise(s, e, cf)
        elif what == 'fall': s = clock16.fall(s, e, cf)
        elif what == 'con': cf, lf = dict(cfix), dict(line)
        else: e['HALT'], e['FAST'] = 1, 0
        e['T'] = int(k == 0); s = clock16.clr(s, e, cf); v = clock16.comb(s, e, cf); moved = 0
        if v['q3_n'] and not q3: k = 0 if s[6] else (k + 1) % STEPS; moved = 1; phases += 1; e['T'] = int(k == 0); v = clock16.comb(s, e, cf)
        if s[6]: k = 0
        q3 = v['q3_n']; q2b = lf.get('Q2b', v['Q2']); we = int(k == WRITE and not (q3 and v['Q1'] and not q2b))   # q0 のあいだは 138 が止まるので、WE は出ない
        weq = lf.get('WEQ', int(all((lf.get('WE', we), q2b, lf.get('DATA', int(k == WRITE))))))
        if weq != last or moved: out.append((t, weq, moved)); last = weq
    return out, phases
def sim(P=2.5, tw=TW[1], t2=T2[0], cfix=(), line=(), con=0., wfix={}, won=0., power=(), cells=60, guard=True, back=False, clear=(), see=None):
    """wave の WEQ を見張りに入れる。con は区切り、won・power・clear（解除のボタン。0 で押す）は us。see に時刻の辞書を渡すと、その時の線の値を書き込む。返り値は 窓ごとの (始まり us, 長さ us, 中で番地が動いた回数, 番地が動く縁と一緒に始まったか) と、FAULT、進んだ位相の数"""
    ws, phases = wave(cfix, line, con, cells); w = dict.fromkeys(WLINE + ['T2'], 0) | dict(MONO_n=1, T2_n=1, FAULT_n=1, PWROK=1, ARM=1, CLR_n=1); end, win, op, wf, tf, last = {}, [], None, {}, None, cells*P
    ev = sorted([(t*P, 1, 'weq', x, m) for t, x, m in ws] + [(won, 0, 'won', 0, 0)] + [(t, 0, 'PWROK', x, 0) for t, x in power] + [(t, 0, 'CLR_n', x, 0) for t, x in clear] + [(t, 2, 'see', 0, 0) for t in see or ()]); i = 0
    while i < len(ev) or end:
        nt = min(end.values(), default=9e9); moved = 0; old = dict(w)
        if i < len(ev) and ev[i][0] < nt:
            t, _, what, x, moved = ev[i]; i += 1
            if what == 'weq': w['WEQ'] = x
            elif what == 'won': wf = wfix
            elif what == 'see': see[t] = dict(w); continue
            else: w[what] = x
            if not w['CLR_n']: w['FAULT'], w['FAULT_n'] = wf.get('FAULT', 0), wf.get('FAULT_n', 1)
        else:
            t = nt; n = next(n for n in end if end[n] == t); del end[n]; bad = w['BAD']; w[n], w[n + '_n'] = wf.get(n, 0), wf.get(n + '_n', 1)
            if n == 'T2' and not old['T2_n'] and w['T2_n'] and bad and w['CLR_n']: w['FAULT'], w['FAULT_n'] = wf.get('FAULT', 1), wf.get('FAULT_n', 0); tf = t if tf is None else tf
        if t >= last: break
        w = watch(w, wf)
        if (w['WEQ'] and not old['WEQ'] and not w['INH']) or (old['INH'] and not w['INH'] and w['WEQ']):
            for n, d in (('MONO', tw), ('T2', t2)):
                if n not in end: end[n] = t + d                                          # 動いている間は、始め直さない部品
                w[n], w[n + '_n'] = wf.get(n, 1), wf.get(n + '_n', 0)
            w = watch(w, wf)
        low = not w['WE_n'] if guard else w['WEQ']
        if low and op is None: op = [t, 0, moved]
        elif low: op[1] += moved
        elif op is not None: win.append((round(op[0], 4), round(t - op[0], 4), *op[1:])); op = None
    if op is not None: win.append((round(op[0], 4), round(last - op[0], 4), *op[1:]))
    if back and tf is not None: phases = wave(cfix, line, con, cells, tf/P)[1]
    return win, w['FAULT'], phases

CORNER = [(P, a, b) for P in CELL for a in TW for b in T2]
def normal():
    print(f'## 1. 正しく動いているとき\nWE_n を L にする長さの上限 MONO {TW[0]:.2f}〜{TW[1]:.2f} us（7.5 kΩ × 1 nF）、見届ける時刻 T2 {T2[0]:.1f}〜{T2[1]:.1f} us（20 kΩ × 1 nF）')
    # 本物の命令で、書込みから次の書込みまでの位相の数
    code = isa16.asm('MOV R0,#1 ; PUSH R0 ; PUSH R0 ; CALL A\nA: ; CALL B\nB: ; PUSH R1 ; PUSH R1 ; CALL C\nC: ; HLT')[0]; c = ctl16.Machine(code); c.at = 0; at = []
    while c.phase():
        if c.v['WE']: at.append(c.n)
    gap = min(b - a for a, b in zip(at, at[1:]))
    assert len(at) == 7; print(f'スタックへ続けて積む命令（PUSH・CALL）で、書込みから次の書込みまで最短 {gap} 位相 ＝ {gap*4*CELL[0]:g} us。T2 はそれより短い'); assert T2[1] < gap*4*CELL[0] - 1
    lens = []
    for P, tw, t2 in CORNER:
        w, f, n = sim(P, tw, t2, cells=200); assert not f and len(w) >= 9 and n >= 48 and all(m == z == 0 and abs(d - min(2*P, tw)) < 1e-3 for _, d, m, z in w); lens.append(w[1][1])
    print(f'1 区切り {CELL[0]}〜{CELL[1]} us と、幅の両端の 8 通りで、WE_n は {min(lens):.2f}〜{max(lens):.2f} us。見込む時間 {NEED} us より長く、異常の印は出ない'); assert min(lens) > NEED
    slow = min(P/100 for P in range(250, 900) if sim(P/100, TW[0], T2[0], cells=60)[1]); sure = min(P/100 for P in range(250, 900) if sim(P/100, TW[0], T2[1], cells=60)[1]); print(f'時計が遅くなりすぎると、1 区切り {slow:.2f}〜{sure:.2f} us から上で異常の印が付く（正しい上限は {CELL[1]} us）。速くなりすぎた時計（窓が短い）には気づけない'); assert slow > CELL[1]
    lo, hi = NEED/(7.5*.99*.95), 10/(7.5*1.01*1.05); lo2, hi2 = 2*CELL[1]/(20*.99*.95), (gap*4*CELL[0] - .2)/(20*1.01*1.05); print(f'74x221 の係数が資料の 0.602〜0.798 から外れても、MONO は {lo:.2f}〜{hi:.2f}、T2 は {lo2:.2f}〜{hi2:.2f} なら成り立つ（1 nF での保証が資料に無いので、実測で確かめる）')

HANG = [('D1', 1), ('D2', 1), ('Q1', 1), ('Q2', 1), ('Q2_n', 1), ('STOP', 1)]            # clock16.py の 3 章で「窓が閉じない」に入った 6 通り
OUTER = [(n, x) for n in ('WE', 'DATA', 'Q2b', 'WEQ') for x in (0, 1)]                    # クロックの板から見張りまでの線
ONSET = [i*.5 + .25 for i in range(40, 80)]                                              # 固まる時点。命令 1 つ（20 区切り）の、半区切りごと
def names(): return sorted({(n, x) for n in {r[0] for r in clock16.ROWS} | set(clock16.FF) | {i for r in clock16.ROWS for i in r[2]} for x in (0, 1)})
def fixes(f): return dict(line=(f,)) if f in OUTER else dict(cfix=(f,))
name = lambda l: '、'.join(f'{a}={b}' for a, b in l) or '無し'
def clock_stuck():
    print('\n## 2. クロックの線が 1 か所固まったとき（はじめから、または動作中のどこかで）'); every = names(); assert len(every) == 88; res = {}
    for guard in (False, True):
        long, late, move, head = [], [], [], []
        for f in every + OUTER:
            m = over_ = first = hd = 0
            for P, tw, t2 in (CORNER if guard else [(P, TW[1], T2[1]) for P in CELL]):
                for o in [0.] + ONSET:
                    for _, d, mv, z in sim(P, tw, t2, con=o, guard=guard, cells=100, **fixes(f))[0]:
                        x = d > (tw if guard else 2*P) + 1e-3; over_ += x; first += x and not o; m += mv > 0; hd += z
            if over_: long.append(f)
            if over_ and not first: late.append(f)
            if m: move.append(f)
            if hd: head.append(f)
        print(f'{"見張りあり" if guard else "見張り無し"}: 窓が決まった長さより長くなる {len(long)} 通り（{name(long)}）。うち、動作中に固まったときだけのもの {len(late)} 通り（{name(late)}）。窓が開いている間に番地が動く {len(move)} 通り（{name(move)}）。番地が動く縁と一緒に窓が開く {len(head)} 通り（{name(head)}）'); res[guard] = long
    assert not res[True] and set(HANG) <= set(res[False]); return res[False]
def alarm(long):
    print('\n## 3. 閉じない故障に気づくか')
    for f in long:
        hit = tot = stop = 0
        for P, tw, t2 in CORNER:
            for o in ONSET:
                if not any(x[1] > 2*P + 1e-3 for x in sim(P, con=o, guard=False, cells=100, **fixes(f))[0]): continue
                w, flt, ph = sim(P, tw, t2, con=o, cells=100, back=True, **fixes(f)); tot += 1; hit += flt
        print(f'  {f[0]}={f[1]}: 見張りが無ければ閉じない {tot} 通りのうち、異常の印が付く {hit} 通り'); assert hit == tot or f == ('Q2b', 1)      # Q2b=1 は、窓が 1 位相ぶんの 4 区切りになる。1 区切り 2.5 us なら 10 us で、正しいいちばん長い窓と同じ長さなので、時間では見分けられない
    s = [sim(P, tw, t2, con=ONSET[0], cells=100, wfix={'MONO': 1}, back=True)[2] for P, tw, t2 in CORNER]; free = sim(cells=100)[2]; print(f'クロックが生きていれば、印が付いたあと命令の切れ目で止まる（100 区切りで {free} 位相のところ {min(s)}〜{max(s)} 位相）'); assert max(s) < free/2

def watch_stuck():
    print('\n## 4. 見張りの線が 1 か所固まったとき。クロックは正しい'); out = defaultdict(list); f0 = Counter()
    for n in WLINE:
        for x in (0, 1):
            long = moved = none = tot = flt = over = 0
            for P, tw, t2 in CORNER:
                for o in ONSET:
                    w, f, _ = sim(P, tw, t2, wfix={n: x}, won=o*P, cells=140); late = [y for y in w if y[0] + y[1] > o*P]; tot += 1; flt += f; long += any(y[1] > min(2*P, tw) + 1e-3 for y in late); moved += any(y[2] for y in late); over += any(y[1] > 2*P + tw for y in late); none += not any(y[0] > (o + 20)*P for y in late)
            k = 'WE_n が L のまま。番地が動いても書く' if over else '固まった時に、番地によらず 1 回だけ書く。そのあとは書けない' if moved else '窓の長さは時計まかせに戻る' if long else '書けなくなる' if none == tot else '窓は変わらない'
            out[k, '異常の印が付く' if flt == tot else '印が付くことがある' if flt else '印は付かない'].append((n, x))
    for (k, f), v in out.items(): print(f'  {k}・{f}: {len(v)} 通り（{name(v)}）')
    return out
def pairs():
    print('\n## 5. 見張りが黙って壊れたあとに、クロックの線がもう 1 か所固まったとき'); bad = Counter(); n = 0
    for a in [(m, x) for m in WLINE for x in (0, 1)]:
        for f in names() + OUTER:
            n += 1; bad[a] += any(d > max(2*P, TW[1]) + 1e-3 for P in CELL for o in ONSET for _, d, *_ in sim(P, TW[1], T2[1], con=o, wfix=dict([a]), cells=100, **fixes(f))[0])
    print(f'{n:,} 組のうち、窓が決まった長さより長くなるもの {sum(bad.values())} 組。先の故障ごと: ' + '、'.join(f'{a}={x} {c} 組' for (a, x), c in bad.items() if c)); return bad

def power():
    print('\n## 6. 電源の許可を、いつ落として、いつ戻しても'); n = cut = 0
    for P, tw, t2 in CORNER:
        base = sim(P, tw, t2, cells=80)[0]; full = min(2*P, tw)
        for a in range(200, 480, 7):
            for d in (1, 3, 9, 21, 50, 97):
                t0, t1 = a/10*P/2.5*.25 + 20*P, (a + d)/10*P/2.5*.25 + 20*P + .01; w, f, _ = sim(P, tw, t2, power=((t0, 0), (t1, 1)), cells=120); n += 1
                for x, L, m, _ in w: assert abs(L - full) < 1e-3 and not m, (P, tw, t0, t1, x, L); assert not t0 < x < t1
                off, *_ = sim(P, tw, t2, power=((t0, 0),), cells=120); assert not any(x > t0 for x, *_ in off) and all(abs(L - full) < 1e-3 for _, L, *_ in off)
    print(f'{n:,} 通りの落ち方で、始めた 1 回は切れず、落ちている間は新しく始まらず、戻った時に途中からは始まらない')

if __name__ == '__main__':
    normal(); alarm(clock_stuck()); watch_stuck(); pairs(); power()
