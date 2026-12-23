"""7400sCCP16 の要件定義の裏づけ計算（概算。実測でも保証値でもない）。標準ライブラリのみ。
使い方: リポジトリの直下で  py -3 -B work-in-progress/2026-12-23_ccp16_requirements/req16.py
8 の枠は 2026-12-22_slot_budget/slot_budget.py の表を読む（写さない）。前提が崩れたら assert で止まる。"""
import json, random, re, sys
from collections import Counter
from math import gcd
from pathlib import Path

ROOT = next(p for p in [Path.cwd(), *Path(__file__).resolve().parents] if (p/'hw/system.json').exists())
sys.path.insert(0, str(ROOT/'work-in-progress/2026-12-22_slot_budget'))
import slot_budget as s8

WIRE = 0.24                       # 配線と未計算の取り分。8 の 1 - 3800/5000 と同じ割合
PHASES = (2500, 5000, 10000)      # 1 位相の長さ ns。2500 が 8 の 1 位相（8 の 100 kHz は命令の速さで、4 位相 = 10 us。SYSTEM 5.3）
elec = lambda n: json.loads((ROOT/f'hw/elec/{n}.json').read_text('utf-8'))

def paths():
    """1 位相ごとに結果を保持する前提で、8 の遅れの枠をそのまま足して 1 位相に入るかを見る"""
    ck, mem, reg, sel, mul, alu, out, z = [frame for *_, frame, _ in s8.DELAY]
    rows = [('命令・データの読出し（番地 → 記憶 → 保持）', ck + mem + sel),
            ('レジスタの読出し → 左辺・右辺の保持', ck + reg + sel),
            ('4 bit の積 → 選択 → 保持', ck + sel + mul + out),
            ('ALU 1 枚（181×4＋182）→ 選択 → C・Z', ck + sel + alu + out + z),
            ('ALU 2 枚（8 の alu8 を直列）→ 選択 → C・Z', ck + sel + 2*alu + out + z)]
    print('## 1 位相に入るか（8 の枠の合計。使ってよい時間は 1 位相の 76%）')
    for n, t in rows: print(f'{n}: {t} ns　' + '、'.join(f'{p/1000:g} us {"○" if t <= p*(1-WIRE) else "×"}' for p in PHASES))
    assert [t <= 2500*(1-WIRE) for _, t in rows] == [True]*4 + [False] and rows[-1][1] <= 5000*(1-WIRE)
    a, c = elec('SN74S181')['delay_ns']['paths'], elec('SN74S182')['delay_ns']['paths']
    d = lambda p, x, y, m=None: next(q['max'] for q in p if q['from'] == x and q['to'].startswith(y) and q.get('mode') == m)
    pg, la, cf, cc, co = d(a,'A, B','Y','DIFF'), d(c,'G, P','Cn+x'), d(a,'Cn','F'), d(c,'Cn','Cn+x'), d(a,'Cn','Cn+4')
    print(f'表値の単純和: 1 枚 {pg+la+cf} ns、2 枚 {pg+la+co+cc+cf} ns（25 ℃・15 pF。保証値ではない）')

def loads():
    i = lambda n, pin: next((abs(g['IIL_mA']), g['IIH_uA']) for g in elec(n)['inputs'] if pin in g['pins'])
    o = lambda n: (elec(n)['output']['IOL_mA'], abs(elec(n)['output']['IOH_mA'])*1000)
    add = lambda *v: tuple(sum(x) for x in zip(*v)); k = lambda n, v: tuple(n*x for x in v)
    fn, m, cn, a = i('SN74S181','S0'), i('SN74S181','M'), i('SN74S181','Cn'), i('SN74S181','A0')
    rows = [('FN 1 本で 181×4', k(4, fn), s8.DRIVE['IR'][1:], '8 の IR8..11 の保証'),
            ('FN を 2 組に分けた 1 組', k(2, fn), s8.DRIVE['M'][1:], '8 の M・CN_n の保証'),
            ('M で 181×4', k(4, m), s8.DRIVE['M'][1:], '同上'),
            ('C8 → 上位の alu8（181 と 182 の Cn）', add(cn, i('SN74S182','Cn')), s8.DRIVE['COUT_n'][1:], '8 の COUT_n の保証'),
            ('同じ線を今の alu8 の U2 で駆動', add(cn, i('SN74S182','Cn')), o('SN74S181'), 'SN74S181 の規格'),
            ('62256 の出力が 181 の A を直接駆動', a, (2, 1000), 'AS6C62256 の規格（hw/parts_non74.json）')]
    print('\n## 線の負荷（L mA / H uA）')
    for n, l, g, src in rows:
        ok = l[0] <= g[0] and l[1] <= g[1]
        print(f'{n}: {l[0]:g}/{l[1]:g} に対し {g[0]:g}/{g[1]:g}（{src}）{"収まる" if ok else "超える"}')

def icc(j):
    v = j.get('icc_mA') or {}
    return max((x for d in [v, *[q for q in v.values() if isinstance(q, dict)]] for k, x in d.items()
                if k in ('max','high_max','low_max','disabled_max','static_max') and isinstance(x, (int, float))), default=None)

def power_area():
    """INHERIT16 の表の個数で電源電流と面積を見る。同じ番号の資料が複数あれば最小〜最大"""
    n = Counter()
    for num, q in re.findall(r'\| 74x(\d+) ×(\d+) \|', (ROOT/'docs/design/INHERIT16.md').read_text('utf-8')): n[num] += int(q)
    by = {}
    for p in (ROOT/'hw/elec').glob('*.json'):
        j = json.loads(p.read_text('utf-8')); v = icc(j)
        for num in re.findall(r'74x(\d+)', j.get('part','')) or re.findall(r'(?:74[A-Z]*)(\d+)', p.stem):
            if v is not None: by.setdefault(num, []).append(v)
    known = {k: q for k, q in n.items() if k in by}; miss = {k: q for k, q in n.items() if k not in by}
    lo, hi = (sum(q*f(by[k]) for k, q in known.items())/1000 for f in (min, max))
    print(f'\n## 電源と面積（INHERIT16 の {len(n)} 種 {sum(n.values())} 個）')
    print(f'資料のある {len(known)} 種 {sum(known.values())} 個の ICC 最大: 軽い型番 {lo:.2f} A 〜 重い型番 {hi:.2f} A')
    print(f'資料の無い {len(miss)} 種 {sum(miss.values())} 個: ' + '、'.join(f'{k}×{q}' for k, q in sorted(miss.items(), key=lambda x: int(x[0]))))
    size = dict(alu8=(81,63), mul=(61,46), ram=(94,42), acc=(72,49), bsel=(94,51), rsel=(94,67), ctrl=(132,89), pc=(94,44), clk=(114,90), pmem=(136,129))   # slot_budget README 3.4（io は J11 の先）
    area = {k: a*b/100 for k, (a, b) in size.items()}; ics = 58 - 3; boards = (189 + 297)*210/100; a4 = 297*210/100
    need = sum(n.values())/ics*boards
    print(f'8: カード {sum(area.values()):.0f} cm2、IC {ics} 個、母板 2 枚 {boards:.0f} cm2 → 16 の {sum(n.values())} 個を同じ密度で置くと {need:.0f} cm2 = A4 の {need/a4:.1f} 枚分')
    twice, once = ['alu8','acc','bsel','rsel'], ['mul','ram']; tot = lambda f: 2*sum(map(f, twice)) + sum(map(f, once))
    print(f'8 の先行 6 枚を共用（4 種 ×2、2 種 ×1）: カード {tot(area.get):.0f} cm2 = A4 の {tot(area.get)/a4:.2f}、電源電流 今の値 {tot(lambda c: s8.AMPS[c][0])} mA・枠 {tot(lambda c: s8.AMPS[c][1])} mA')
    per = sum(area.values())/ics; half = sum(map(area.get, twice)) + 5*per; b5 = 182*257/100     # 5 個 = 670 ×4 と 299 ×1（8 bit 分）
    print(f'8 bit の計算板（4 種＋5 個＋mul か ram）: {half + area["mul"]:.0f}〜{half + area["ram"]:.0f} cm2 = B5 の {(half + area["mul"])/b5:.2f}〜{(half + area["ram"])/b5:.2f}。8 の母板は {sum(area.values())/boards:.2f}')
    # 制御・番地・記憶の IC。INHERIT16 の表に無い番地の選択 8（4 つの要求元を 3 ステートで）と命令語・拡張語の保持 4 を足し、保護は 8 の検討と同じ 16 個とみる
    ctl = dict(pc_sp=8, ctrl_clk_led=15, ir=4); mem = dict(addr_sel=8, sram=2, guard=16); c, m = sum(ctl.values()), sum(mem.values())
    print(f'IC 1 個あたり {per:.2f} cm2。制御の板 {c} 個 {c*per:.0f} cm2 = B5 の {c*per/b5:.2f}、主記憶の板（保護 {mem["guard"]} 個を含む）{m} 個 {m*per:.0f} cm2 = B5 の {m*per/b5:.2f}。1 枚にまとめると A4 の {(c + m)*per/a4:.2f}')
    assert (c + m)*per > a4 and max(c, m)*per < .75*b5
    c8 = Counter()
    for c in twice*2 + once:
        for p in json.loads((ROOT/f'hw/cards/{c}/card.json').read_text('utf-8'))['components']:
            if 'part' in p: c8[p['part'][3:]] += 1
    print('  番号ごとの個数（共用 / INHERIT16）: ' + '、'.join(f'{k} {v}/{n.get(k,0)}' for k, v in sorted(c8.items(), key=lambda x: int(x[0]))))
    assert len(n) == 45 and sum(n.values()) == 80, (len(n), sum(n.values()))

# 命令ごとの位相数の仮定。読出し口 1 つ、共用の主記憶、書込みは前後に 1 位相ずつ保持
COST = dict(alu=4, ld=4, st=6, br=4, mul=100)
class Tally:
    def __init__(s): s.n = Counter()
    def __call__(s, **k): s.n.update(k)
    phases = property(lambda s: sum(COST[k]*v for k, v in s.n.items()))

def bin_gcd(u, v, t):              # 64 bit 2 個を R0〜R7 に置く
    if not u or not v: return u or v
    sh = 0
    while not (u | v) & 1: u >>= 1; v >>= 1; sh += 1; t(alu=9, br=1)
    while not v & 1: v >>= 1; t(alu=4, br=1)
    while u:
        while not u & 1: u >>= 1; t(alu=4, br=1)
        t(alu=8, br=1)             # 奇数と分かるまで送って戻す
        u -= v; t(alu=4, br=1)
        if u < 0: v += u; u = -u; t(alu=12)
        t(alu=2, br=2)             # ゼロの判定
    return v << sh
def div(a, b, t):                  # 1 bit ずつの引き戻し法。被除数・余りは主記憶
    bits, wa, wb = a.bit_length(), -(-max(a.bit_length(),1)//16), -(-b.bit_length()//16)
    for _ in range(bits):
        t(ld=wa+1, alu=3*(wa+1), st=wa+1, br=wa+1)          # 左へ 1 bit
        t(ld=2*wb, alu=5*wb, st=wb, br=wb+1)                # 引く
    ones = bin(a//b).count('1'); t(ld=2*wb*(bits-ones), alu=5*wb*(bits-ones), st=wb*(bits-ones), br=wb*(bits-ones))
    return divmod(a, b)
def mult(a, b, t):
    w = [-(-max(x.bit_length(),1)//16) for x in (a, b)]; k = w[0]*w[1]
    t(mul=k, ld=4*k, alu=9*k, st=2*k, br=2*k); return a*b
def add_frac(a, b, c, d, t):       # Knuth の分数加算。gcd を 2 回に分け、途中の桁を抑える
    g = bin_gcd(b, d, t); d1, b1 = div(d, g, t)[0], div(b, g, t)[0]
    x = mult(a, d1, t) + mult(c, b1, t); t(ld=10, alu=25, st=5, br=5)
    r = div(x, g, t)[1]; g2 = bin_gcd(r, g, t) if r else g
    return div(x, g2, t)[0], mult(b1, div(d, g2, t)[0], t)

DIRS = (-11,-10,-9,-1,1,9,10,11)
def flips(bd, p, me, t):
    out = []
    for d in DIRS:
        q, run = p + d, []; t(ld=2, alu=7, br=2)
        while bd[q] == -me: run.append(q); q += d; t(ld=1, alu=2, br=1)
        if run: t(alu=1, br=1)
        if run and bd[q] == me: out += run
    return out
def move(bd, me, t):
    for p in range(11, 89):
        t(ld=1, alu=3, br=2)
        if bd[p] == 0:
            f = flips(bd, p, me, t)
            if f: t(ld=2*len(f), alu=3*len(f), st=len(f)+1, br=len(f)); return p, f
    return None, []
def soft():
    from fractions import Fraction
    rnd, top = random.Random(16), 2**64 - 1
    worst = Tally(); big = (12200160415121876738, 7540113804746346429)           # 64 bit に入る最後の隣り合うフィボナッチ数
    cases = [(1, big[0], 1, big[1])] + [(rnd.randrange(1, 2**63), rnd.randrange(2**62, top), rnd.randrange(1, 2**63), rnd.randrange(2**62, top)) for _ in range(200)]
    for a, b, c, d in cases:
        ga, gc = gcd(a, b), gcd(c, d); a, b, c, d = a//ga, b//ga, c//gc, d//gc
        t = Tally(); assert Fraction(*add_frac(a, b, c, d, t)) == Fraction(a, b) + Fraction(c, d)
        worst = max(worst, t, key=lambda x: x.phases)
    small = Tally(); assert add_frac(1, 3, 1, 6, small) == (1, 2)
    turn = Tally()
    for _ in range(300):
        bd = [9 if p//10 in (0,9) or p%10 in (0,9) else 0 for p in range(100)]
        bd[44] = bd[55] = -1; bd[45] = bd[54] = 1; me, passed = 1, 0
        while passed < 2:
            t = Tally()
            if me == 1:
                p, f = move(bd, 1, t)
                if p is None: move(bd, -1, t)                               # 相手も打てないかを見て終局を判定
                turn = max(turn, t, key=lambda x: x.phases)
            else:
                all_ = [(p, f) for p in range(11, 89) if bd[p] == 0 and (f := flips(bd, p, me, t))]
                p, f = rnd.choice(all_) if all_ else (None, [])
            passed = 0 if p else passed + 1
            for q in ([p] + f if p else []): bd[q] = me
            me = -me
    print('\n## ソフトの待ち時間（位相数の仮定 ' + '、'.join(f'{k} {v}' for k, v in COST.items()) + '）')
    done = [('分子・分母 64 bit の分数の加算、201 組の最大', worst), ('1/3 ＋ 1/6', small), ('8×8 盤の 1 手、300 局の最大', turn)]
    for n, t in done:
        p = t.phases
        print(f'{n}: {p:,} 位相 = 2.5 us なら {p*2.5e-6:.2f} 秒、10 us なら {p*1e-5:.2f} 秒')
    assert turn.phases*2.5e-6 < 5
    return done                                                             # run_write.py が書込みの回数を使う

if __name__ == '__main__':
    paths(); loads(); power_area(); soft()
