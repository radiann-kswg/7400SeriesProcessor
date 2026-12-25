"""PD がぶつかり続ける故障を、故障 1 つと 2 つに分けて、5 V の供給の側から数える（机上の模型と理想の出力。実測ではない。README 8.7 節）。
形と故障の入れ方は回路の担当の ../2026-12-24_loader_mark16（mark16.py、pd_drivers.py の whole）と同じ。こちらは状態・語・抵抗の置き方を振り、ローダの 5 V から出る分と、記憶（J10）の 5 V から出る分を分ける。
使い方: python3 -B pd_two.py [1本 | IC | 許可 | 保持]
  既定 = 二重故障（下の TWO）の表と J10 の降下。1本 = 線 1 本の固着を全部の線で（約 20 分）。IC = 共通の許可の L 固着と、IC 1 個の出力が全部 L。どれも 4 並列。
  許可 = 共通の許可の L 固着に、個別の許可 5 本のどれかの組の L を重ねる（約 6 分）。許可を止めるゲートを IC へどう分けるかの比べ
  保持 = 二重故障の間に降圧器だけが止まったときの J10（ngspice 42 が要る）"""
import math, sys
from collections import Counter
from itertools import combinations, product
from multiprocessing import Pool
from loader_forms import OUT, P, mark16
from check_loader import WI
import power_recount as R

FORM = 'watchx+mark16+rec+x'                               # 8.7 節の表の 52 個の形
TWO = ('BUF_SAFE_n', 'PWE_n', 'MOE_n', 'WOE_n')            # 共通の許可の L 固着と、U25（74x139）の出力が全部 L
STATE = ('停止、READ の位置', '停止、WRITE の位置（待機中）', '実行中', '書込み中')
WAYS = {'56 本 680 Ω': (680, 0), '56 本 1 kΩ': (1000, 0), '56 本＋J12 の手前 16 本、どちらも 620 Ω': (620, 620)}   # (出力ごと, J12 の手前) Ω。どれも −5 %
WORDS = [(w, m, a) for w in (0xFFFF, 0x0000, 0x00FF, 0xFF00) for m, a in ((0x0000, 0xFF), (0xFFFF, 0x00))] + [(0xF8FF, 0x0700, 0x35)]   # 入力語、記憶の前の中身、番地（印の下位が番地を出す形もあるので振る）。終わりは Codex の例
PUSH = '待機中のあと WRITE INST'


class Bus(mark16.Sim):
    """PD の 16 本について (ローダの H の数, L の数, 記憶の値か None) の組と、その組だった時間の合計。走査に合わせて出す値が替わる故障もあるので、続いた長さでは切らない。"""
    def __init__(s, *a): s.seg, s.sig, s.t0 = Counter(), None, 0; super().__init__(*a)

    def put(s, net, x, who):
        super().put(net, x, who)
        if net.startswith('PD') and net[2:].isdigit(): s.mark()

    def mark(s, end=False):
        sig = tuple(s.line(i) for i in range(16))
        if sig != s.sig or end:
            if s.sig: s.seg[s.sig] += s.t - s.t0
            s.sig, s.t0 = sig, s.t

    def line(s, i):
        d = dict(s.drv.get(f'PD{i}', {})); m = d.pop('mem', None); d.pop('fault', None); v = [y for y in d.values() if y is not None]
        return sum(v), len(v) - sum(v), m


def amps(sig, r1, r2):
    """(ローダの 5 V から mA, 記憶の 5 V から mA, 記憶が吸い込む mA, 記憶の足 1 本の最大 mA)。出力は理想（L 0 V、H 5.25 V）。"""
    ldr = mem = sink = pin = 0
    for a, b, m in sig:
        n = a + b
        if not n: continue
        g1, g2 = 1/(.95*r1), (0 if m is None else 1/(.95*r2) if r2 else 1e9)
        v = 5250*(a*g1 + (m or 0)*g2)/(n*g1 + g2); i = 0 if m is None else (5250*n*g1*m - 5250*a*g1)/(1 + n*g1/g2)   # 記憶から線へ流れ出す mA
        ldr += a*(5250 - v)*g1; mem += max(i, 0); sink += max(-i, 0); pin = max(pin, abs(i))
    return ldr, mem, sink, pin


def run(job):
    nets, state, word, old, la, *more = job
    mark16.set_form(FORM); s = Bus(7, lambda a: old); s.load(la, word)
    if state in (*STATE[1::2], PUSH): s.switch(write=True)
    if state == STATE[2]: s.switch(write=False); s.switch(run=1); assert s.v['RUN'] == 1      # 実行は READ の位置から
    if state == STATE[3]: s.set_keys({WI}); s.go(more[0]*1_000_000)
    s.seg.clear(); s.t0 = s.t
    for x in nets: s.fault(*(x if isinstance(x, tuple) else (x, 0)))
    s.go(200_000_000 if len(nets) > 1 else 60_000_000)
    if state == PUSH: s.set_keys({WI}); s.go(140_000_000)
    s.mark(True)
    return job, dict(s.seg), s.v['ERR']


def top(seg, way, least=1_000_000):
    """合計の時間が least ns 以上の組のうち、両方の 5 V から出る分の計が一番大きいもの。"""
    return max(((*amps(g, *WAYS[way]), g, t) for g, t in seg.items() if t >= least), key=lambda x: (x[0] + x[1], x[0]), default=(0, 0, 0, 0, None, 0))


def self_check():
    one = 5250/(.95*680)
    assert abs(amps([(1, 0, 0)], 680, 0)[0] - one) < 1e-3 and abs(amps([(0, 1, 1)], 680, 0)[1] - one) < 1e-3
    assert max(map(abs, amps([(2, 0, 1)], 680, 0))) < 1e-3 and abs(amps([(1, 1, None)], 680, 0)[0] - one/2) < 1e-3
    assert abs(amps([(2, 0, 0)], 620, 620)[3] - 5250/(.95*930)) < 1e-6        # 2 枝が並列のあと 1 本。check は手計算の 5.94 mA


def pick(got, st, way='56 本 680 Ω'):
    """状態 st の中で、(計, ローダの側, 記憶の側) がそれぞれ一番大きい語。"""
    rows = [(top(seg, way), job, err) for job, seg, err in got if job[1] == st]
    return [max(rows, key=k) for k in (lambda r: r[0][0] + r[0][1], lambda r: r[0][0], lambda r: r[0][1])]


def j10(base_ma, ldr, mem, sink):
    """J13 に片寄せした悪い側の、J10 の一番悪い極の降下 (VCC, GND) mV と谷の余り。ぶつかりの分は VCC と GND で別の道を通る。"""
    v = dict(R.slot_amps('alloc', 'J13')); g = dict(v); v['J13'] = (base_ma + ldr)/1000; g['J13'] = (base_ma + ldr + mem - sink)/1000
    v['J10'] += mem/1000; g['J10'] += sink/1000; assert abs(sum(v.values()) - sum(g.values())) < 1e-9
    a, b = R.copper(v)['J10'][0], R.copper(g)['J10'][1]
    return a, b, 5130*(1 - R.power.TOL) - 27.5 - a - b - 5000, sum(v.values())


def two():
    jobs = [(TWO, st, *w, *x) for st in STATE for w in WORDS for x in ([(t,) for t in (30, 60, 90, 120)] if st == STATE[3] else [()])]
    with Pool(4) as pool: got = pool.map(run, jobs, chunksize=1)
    assert all(err == 1 for *_, err in got)                  # どの場合も異常の印は出る
    print(f'二重故障 = {TWO[0]} の L と、U25 の {"・".join(TWO[1:])} の L。形 {FORM}（52 個）、種 7。合計 1 ms 以上だった組のうち、大きいもの（mA、{next(iter(WAYS))}）\n')
    print('| 状態 | 見方 | 入力語 | 記憶 | ローダの 5 V から | 記憶の 5 V から | 計 | 記憶の足 1 本の最大 |\n|---|---|---:|---:|---:|---:|---:|---:|')
    for st in STATE:
        for name, (x, job, _) in zip(('計が最大', 'ローダの側が最大', '記憶の側が最大'), pick(got, st)):
            print(f'| {st} | {name} | {job[2]:04X}h | {job[3]:04X}h | {x[0]:.1f} | {x[1]:.1f} | {x[0] + x[1]:.1f} | {x[3]:.2f} |')
    idle = [(name, x) for name, x in zip(('計が最大', 'ローダの側が最大', '記憶の側が最大'), pick(got, STATE[1]))]
    print('\n抵抗の置き方ごと（待機中、どれも −5 %）\n| 置き方 | 見方 | ローダの 5 V から | 記憶の 5 V から | 記憶の足 1 本の最大 | 記憶の IC 1 個（8 本）が出すか吸い込む計の最大 |\n|---|---|---:|---:|---:|---:|')
    for way, (r1, r2) in WAYS.items():
        for name, (x, _, _) in idle: a = amps(x[4], r1, r2); print(f'| {way} | {name} | {a[0]:.1f} | {a[1]:.1f} | {a[3]:.2f} | {max(max(amps(x[4][k:k + 8], r1, r2)[1:3]) for k in (0, 8)):.1f} |')
    inner = {f'{job[2]:04X}h': sum(a > 0 and b > 0 for a, b, _ in x[4]) for _, (x, job, _) in idle}
    print(f'J12 の手前の 16 本だけなら、ローダの IC どうしが逆を出す線（{"、".join(f"入力語 {k} で {v} 本" for k, v in inner.items())}）は抑えられない。')

    mark16.set_form('元'); ics = P.chips(); grp = {'共通部': ics[:20], '書込みの手順': ics[20:]}; items, _ = P.build(grp)
    est = P.FRAME['LOADER_EST']; ext = P.HEX + P.FRAME['HEX_DICC']
    forms = [(n, next(v[0] for k, v in est.items() if n in k)) for n in ('52 個', '58〜60 個')]
    peak = max(P.at(items, st, tuple(grp)) + P.HEX_BY[st] for st in P.STATES)
    up = lambda x: math.ceil(x - 1e-6)
    print('\nローダ＋16 進表示＋二重故障のぶつかり（ローダの 5 V から出る分だけ。mA、切り上げ）\n| 形 | 置き方 | 単純な和 | 仮の値 500 mA の残り | 状態ごとの最大（停止） | 残り |\n|---|---|---:|---:|---:|---:|')
    for n, board in forms:
        for way in WAYS:
            a = max(amps(x[4], *WAYS[way])[0] for _, (x, _, _) in idle); t, u = board + ext + a, peak + board - 261.653 + a
            print(f'| {n} | {way} | {up(t)} | {500 - up(t)} | {up(u)} | {500 - up(u)} |')
    print('\nJ10 の銅箔（仮の枠＋仮の割り当て、ローダは全部入り〈58〜60 個〉の単純な和を J13 に片寄せ。mV）\n| 置き方 | 見方 | J13 の VCC mA | J10 の VCC mA | J10 の GND mA | 5 V の計 A | VCC 側 | GND 側 | 計 | 谷の余り |\n|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    base = forms[1][1] + ext; own = R.slot_amps('alloc', 'J13')['J10']*1000
    for way, name, a in [('ぶつかり無し', '—', (0, 0, 0, 0))] + [(w, n, amps(x[4], *WAYS[w])) for w in WAYS for n, (x, _, _) in idle]:
        v, g, left, total = j10(base, *a[:3])
        print(f'| {way} | {name} | {up(base + a[0])} | {up(own + a[1])} | {up(own + a[2])} | {total:.2f} | {v:.2f} | {g:.2f} | {v + g:.2f} | {left:+.2f} |')


def sweep(kind):
    """1本: 線 1 本を固着させ、待機中 60 ms のあと WRITE INST を押して 140 ms、または実行中 60 ms。IC: 共通の許可の L 固着と、IC 1 個の出力が全部 L。"""
    mark16.set_form(FORM); ics = {c['ref']: c for c in mark16.sim_loader.CARD['components'] if 'part' in c}
    PD = {f'PD{i}' for i in range(16)}                      # PD そのものの固着（出力の足の故障）は、出す側が決まらないので数えない
    if kind == 'IC':
        sets = {r: tuple(sorted({c['pins'][str(k)] for k in OUT[c['part']] if str(k) in c['pins']} - {'NC', TWO[0]} - PD)) for r, c in ics.items()}
        back = {(TWO[0], *nets): f'{r}（{ics[r]["part"]}）' for r, nets in sets.items() if nets}; states = STATE[1:2]
    else:
        nets = sorted({n for c in ics.values() for n in c['pins'].values()} - {'VCC', 'GND', 'NC', 'XI', 'XO'} - PD)
        back = {((n, v),): f'{n} が {"LH"[v]}' for n in nets for v in (0, 1)}; states = (PUSH, STATE[2])
    best = {}
    def go(pool, sets, words):
        jobs = [(k, st, *w) for k in sets for st in states for w in words]
        for job, seg, err in pool.imap_unordered(run, jobs, chunksize=2):
            x, k = top(seg, '56 本 680 Ω'), back[job[0]]
            if x[0] + x[1] > 1: best.setdefault(k, {}).setdefault(job[1], []).append((x, job, err))
        return len(jobs)
    with Pool(4) as pool:
        n = go(pool, back, ((0xFFFF, 0, 0xFF), (0, 0, 0xFF)))        # 記憶が L なら、ローダの H は必ずぶつかる。540 は入力語の逆を出すので 2 語
        n += go(pool, [k for k, v in back.items() if v in best], WORDS)
    print(f'{kind}: {len(back)} 通り、{n} 回。ぶつかりの組が合計 1 ms 以上あったのは {len(best)} 通り（56 本 680 Ω、mA。それぞれ別の語での最大）\n| 故障 | 状態 | 計の最大 | ローダの側の最大 | 記憶の側の最大 | その組の時間の最長 ms | 異常の印が出た |\n|---|---|---:|---:|---:|---:|---:|')
    rows = [(k, st, *(max(map(f, v)) for f in (lambda r: r[0][0] + r[0][1], lambda r: r[0][0], lambda r: r[0][1], lambda r: r[0][5]/1e6)), f'{sum(r[2] for r in v)}/{len(v)}') for k, d in best.items() for st, v in d.items()]
    for k, st, a, b, c, t, e in sorted(rows, key=lambda r: -r[2]): print(f'| {k} | {st} | {a:.1f} | {b:.1f} | {c:.1f} | {t:.0f} | {e} |')


def enables():
    """5 本の許可の線そのものを L にする（ゲートの手前へ戻る監視の枝は分けていない）。IC 1 個にまとめたゲートの全出力 L は、その組の行を見る。"""
    E = ('WOE_n', 'MOE1_n', 'MOE2_n', 'MOE_n', 'UOE_n'); sets = [c for n in range(1, 6) for c in combinations(E, n)]
    with Pool(4) as pool:
        clash = lambda a, b, m: a > 0 and b > 0 or m is not None and (b if m else a) > 0
        codex = [sum(sum(t for g, t in seg.items() if clash(*g[i])) >= 1_000_000 for i in range(16)) for _, seg, _ in pool.map(run, [((TWO[0], n), STATE[1], 0xA55A, 0x2F00, 0x35) for n in E])]
        assert codex == [7, 4, 4, 6, 16], codex              # Codex の branch_off.py（157eb37）の「追加なし」。線ごとの累計が 1 ms 以上の本数（UOE_n は走査で語が替わり、同時には 9 本）
        got = pool.map(run, [((TWO[0], *c), STATE[1], *w) for c in sets for w in WORDS], chunksize=1)
    assert all(err == 1 for *_, err in got); big = {}
    for c in sets:
        segs = [seg for job, seg, _ in got if job[0][1:] == c]
        big[c] = {w: tuple(max(x[k] for x in xs) for k in (0, 1, 3)) for w in WAYS for xs in [[amps(g, *WAYS[w]) for seg in segs for g, t in seg.items() if t >= 1_000_000]]}
    print('待機中、共通の許可の L 固着と重なったときの最大（mA。それぞれ別の語での最大）\n| L になる許可 | ' + ' | '.join(f'{w}: ローダの 5 V／記憶の 5 V／記憶の足 1 本' for w in WAYS) + ' |\n|---|' + '---:|'*len(WAYS))
    for c in sets: print(f'| {"・".join(c)} | ' + ' | '.join('／'.join(f'{v:.1f}' for v in x) for x in big[c].values()) + ' |')
    for k in (2, 3):
        parts = {frozenset(tuple(e for e, j in zip(E, g) if j == i) for i in range(k)) for g in product(range(k), repeat=5)}
        ways = sorted(((max(max(big[c]['56 本 680 Ω'][:2]) for c in q), sorted(q)) for q in parts if len(q) == k and all(0 < len(c) < 5 for c in q)), key=lambda x: (round(x[0], 3), x[1]))
        print(f'\nIC {k} 個に分ける {len(ways)} 通り: 一番小さい {ways[0][0]:.1f} mA = {ways[0][1]}、一番大きい {ways[-1][0]:.1f} mA = {ways[-1][1]}')
    print('\n切替の途中（1 ms より短い組）も入れた最大（56 本 680 Ω）\n| 1 個の IC にまとめた許可 | ローダの 5 V から mA | 記憶の 5 V から mA | ぶつかっているローダの H の本数 | 落ち着いた後、ローダの IC どうしが逆を出す線 |\n|---|---:|---:|---:|---:|')
    for c in (('MOE1_n', 'UOE_n'), ('WOE_n', 'MOE2_n', 'MOE_n'), ('MOE_n', 'UOE_n'), ('WOE_n', 'MOE2_n'), ('MOE1_n', 'MOE_n'), ('UOE_n',), ('WOE_n',), ('MOE2_n',)):    # 終わりの 2 つは、設計側（Codex）の pd_cut.py の 4 個の分け方
        inner = max(sum(a > 0 and b > 0 for a, b, _ in g) for job, seg, _ in got if job[0][1:] == c for g, t in seg.items() if t >= 1_000_000)
        gs = [g for job, seg, _ in got if job[0][1:] == c for g in seg]; xs = [amps(g, *WAYS['56 本 680 Ω']) for g in gs]
        print(f'| {"・".join(c)} | {max(x[0] for x in xs):.1f} | {max(x[1] for x in xs):.1f} | {max(sum(a for a, b, m in g if b or m == 0) for g in gs)} | {inner} |')
    for w in WAYS: a = big[E[:4]][w]; print(f'{w}: 4 本を 1 個にまとめた場合の J10 の谷の余り ローダの側 {worst(a[0], 0)}、記憶の側 {worst(0, a[1])} mV')


def worst(ldr, mem):
    est = next(v[0] for k, v in P.FRAME['LOADER_EST'].items() if '58〜60 個' in k) + P.HEX + P.FRAME['HEX_DICC']
    return f'{j10(est, ldr, mem, ldr)[2]:+.2f}'              # ローダの H の分は、全部が記憶の側の GND へ帰ると置く（大きい側）


def hold():
    """loader_hold.py と同じ模型・悪い側。負荷は (ローダ mA, J10 へ足す mA)。止まった後に負荷は増えない。"""
    import loader_hold as H
    H.R.nodes = lambda k: dict(H.alloc, right=H.alloc['right'] + (k[0] - H.CAP)/1000, j10=H.alloc['j10'] + k[1]/1000)
    full = next(v[0] for k, v in P.FRAME['LOADER_EST'].items() if '58〜60 個' in k) + P.HEX + P.FRAME['HEX_DICC']
    one = 5250/(.95*680); print('| 場合（56 本 680 Ω） | ローダ mA | J10 へ足す mA | ' + ' | '.join(f'{n} mV' for n, _ in H.WAYS) + ' |\n|---|---:|---:|' + '---:|'*len(H.WAYS))
    for name, k in (('仮の値', (H.CAP, 0)), ('計が最大', (full + 18*one, 6*one)), ('ローダの側が最大', (full + 21*one, 0)), ('記憶の側が最大', (full, 19*one))):
        row = []
        for _, w in H.WAYS: d = H.C.halt(k, w)[0]; assert abs(H.C.hand(k, w) - d) < 1; row.append(f'{H.P.MARGIN - d:+.1f}')
        print(f'| {name} | {math.ceil(k[0])} | {k[1]:.0f} | ' + ' | '.join(row) + ' |')


if __name__ == '__main__':
    self_check(); {'保持': hold, '許可': enables}[sys.argv[1]]() if sys.argv[1:] in (['保持'], ['許可']) else sweep(sys.argv[1]) if sys.argv[1:] else two()
