"""故障 2 つの全部の組 × 675 場面を、GPU（無ければ NumPy）のビット演算で数える。

回路・台本・時間の測定・判定は recheck.py と同じもの（結線と台本は recheck.py から読む）。675 場面を 64 個ずつ 1 語に詰め、組を縦に並べて一度に回す。
使い方:
  python3 -B pairs_all.py check da          # recheck.py の答えと組ごとに突き合わせる（標本）
  <torch の入った python> -B pairs_all.py da out.json [batch]   # 全部の組。形は da・rx・wait（torch が無ければ NumPy を芯の数だけ並べる）
  python3 -B pairs_all.py report out.json   # 表と、2 つの側の分け方だけを出し直す
  python3 -B pairs_all.py power wait out.json   # 電源を入れた直後の FF の状態を変えて、故障 1 つと 2 つを数え直す
"""
import json
import sys
import time
from itertools import combinations, product
from pathlib import Path

import numpy as np

import recheck as R

try:
    import torch
    GPU = torch.cuda.is_available()
except ImportError:
    GPU = False
S, W = len(R.ALL), -(-len(R.ALL) // 64)
FULL = -1
FIRST = '最初の書込みが停止の後'  # 回路の担当の「止まった後に書き始める」と同じ数え方


def pack(bits):
    """[..., S] の 0/1 を [..., W] の int64 に詰める。"""
    s = bits.shape[-1]
    b = np.zeros(bits.shape[:-1] + (-(-s // 64) * 64,), np.uint8)
    b[..., :s] = bits
    return np.packbits(b, axis=-1, bitorder='little').view(np.int64)


def unpack(words):
    return np.unpackbits(np.ascontiguousarray(words).view(np.uint8), axis=-1, bitorder='little')[..., :S]


def put(a):
    return torch.from_numpy(np.ascontiguousarray(a)).cuda() if GPU else np.asarray(a)


def get(a):
    return a.cpu().numpy() if GPU else a


class Count:
    """場面ごとの数え上げ（ビットを縦に並べた計数器）。top で止まる。"""

    def __init__(self, zero, top):
        self.b, self.top = [zero] * top.bit_length(), top

    def at_least(self, n):
        ge = eq = None
        for i in reversed(range(len(self.b))):
            x = self.b[i]
            if n >> i & 1:
                eq = x if eq is None else eq & x
            else:
                hit = x if eq is None else eq & x
                ge = hit if ge is None else ge | hit
                eq = ~x if eq is None else eq & ~x
        return eq if ge is None else ge | eq

    def step(self, up, clear=None):
        c = up & ~self.at_least(self.top)
        for i, x in enumerate(self.b):
            y = x ^ c
            c = x & c
            self.b[i] = y if clear is None else y & ~clear


def tables(specs):
    """台本だけで決まるもの（故障によらない）を、行 × 場面のビットにする。"""
    S = len(specs)
    ev = [[{}] + R.script(**s) for s in specs]
    n = max(map(len, ev))
    plain = ['INIT0_n', 'INIT_n', 'A', 'B', 'PF_n', 'STOP', 'FIX', 'Z', 'GRANT', 'TICK', 'WATCH', 'PREARM', 'PROBE', 'TRACK', 'FIRE', 'LOE_n', 'PWE_n', 'RECOVER']
    t = {k: np.zeros((n, S), np.uint8) for k in plain + ['on', 'logged', 'drop', 'live', 'at', 'late', 'pre', 'pre0']}
    for s, rows in enumerate(ev):
        cur = dict.fromkeys(plain, 0) | dict(STOP=1, FIX=1, Z=1, LOE_n=1, PWE_n=1)
        link, frozen, live, logged, w, watch, spec = 1, False, 0, 0, 0, 0, specs[s]
        back = None
        if spec.get('stop'):
            sc = rows[1:]
            back = next((i for i, e in enumerate(sc) if e.get('FREEZE') is False), None) if spec['stop'] == 'both' else None
            if back is None:
                back = next(i for i in range(len(sc)) if all(not x for x in sc[i:i + 12]) and len(sc[i:i + 12]) == 12) + R.IDLE - 1
            tk = [0]
            for e in rows:
                tk.append(e.get('TICK', tk[-1]))
            st = next(i for i in range(9, len(rows)) if len(tk[i + 1:i + 13]) == 12 and len(set(tk[i + 1:i + 13])) == 1)  # check_select.mjs の「止まった行」
            t['pre'][:st + 1, s], t['pre0'][:st, s] = 1, 1
        prev = dict(cur, LINK=1)
        for i in range(n):
            e = rows[i] if i < len(rows) else {}
            logged = e.get('LOGGED', logged)
            link = e.get('LINK', link)
            frozen = e.get('FREEZE', frozen)
            if not frozen and i < len(rows):
                w += 1
                if w % 3 == 0:
                    watch ^= 1
            cur.update({k: v for k, v in e.items() if k in cur})
            cur['WATCH'] = watch
            live |= bool(e.get('PREARM'))
            for k in plain:
                t[k][i, s] = cur[k]
            now = dict(cur, LINK=link)
            t['on'][i, s] = i < len(rows)
            t['logged'][i, s] = logged & link
            t['drop'][i, s] = e.get('LINK') == 0
            t['live'][i, s] = live
            d = spec.get('down')
            t['at'][i, s] = bool(d) and i >= 8 and now[d] == 0 and prev[d] == 1 and not t['at'][:i, s].any()
            t['late'][i, s] = back is not None and i > back
            prev = now
        assert not spec.get('down') or t['at'][:, s].sum() == 1
    kind = {k: np.array([[f(s.get('down')) for s in specs]], np.uint8) for k, f in (
        ('none', lambda d: not d), ('LINK', lambda d: d == 'LINK'), ('INIT', lambda d: d == 'INIT_n'), ('other', lambda d: bool(d) and d not in ('LINK', 'INIT_n')))}
    kind['stop'] = np.array([[bool(s.get('stop')) and not s.get('event') and s['cut'] >= 2 for s in specs]], np.uint8)  # 回路の担当が「止まった後に書き始める」を数える場面
    return plain, {k: put(pack(v)) for k, v in t.items()}, {k: put(pack(v)) for k, v in kind.items()}, n


TIMES = range(21, 34)  # 途中からの固着の始まり（台本の行。recheck.py の midway と同じ）
PLAIN, *MAIN = tables(R.ALL) + (W,)
_, *SHORT = tables([dict(cut=-1)] * len(TIMES)) + (1,)
SHORT[0]['mid'] = put(pack(np.array([[i > k for k in TIMES] for i in range(SHORT[2])], np.uint8)))


def order(gates):
    """ゲートを信号の流れの順に並べる（輪は無いことを確かめる）。1 回なめれば落ち着く。"""
    y, out, st = {g[2]: g for g in gates}, [], {}

    def go(g):
        assert st.get(g[2]) != 1, 'ゲートの輪がある'
        if g[2] in st:
            return
        st[g[2]] = 1
        for n in g[1]:
            if n[0] in y:
                go(y[n[0]])
        st[g[2]] = 2
        out.append(g)
    for g in gates:
        go(g)
    return out


def simulate(parts, sets, a, b, late=None, after=False, at=None):
    """sets は故障の組のリスト（組 = every() の (名前, 故障, 引数) のリスト）。返すのは組 × 場面のビット（dict）。
    late（組ごとに、途中から固着する足の故障）を渡すと、675 場面の代わりに正常な 1 取引を使い、桁 k は「台本の 21＋k 行目から固着」になる（recheck.py の midway と同じ。after は、固着を同じ行の出来事の先に入れるか後に入れるか）。
    at を渡すと、675 場面のまま、どの場面でも台本の at 行目から固着する。"""
    P, (T, KIND, ROWS, W), short = len(sets), SHORT if late and at is None else MAIN, bool(late) and at is None
    idx = {}
    for i, st in enumerate(sets):
        for _, f, k in reversed(st):  # 同じ足に 2 つ当たるときは先のほう（recheck.py と同じ）
            if f and 'ref' in f:
                p = next(q for q in parts if q['ref'] == f['ref'])
                for pin in (R.outs(p) if f.get('all') else [f['pin']]):
                    idx.setdefault((f['ref'], pin), {})[i] = f['v']
            else:
                for key, v in (k or {'sw': f['sw']}).items():
                    idx.setdefault((key, v), {})[i] = 1

    def mask(key, want=None):
        m = np.zeros((P, 1), np.int64)
        for i, v in idx.get(key, {}).items():
            if want is None or v == want:
                m[i] = FULL
        return put(m)

    for i, f in enumerate(late or ()):
        idx.setdefault(('late', f['ref'], f['pin']), {})[i] = f['v']

    def stuck(key):
        """足 key の固着（初めから、途中から）。同じ足に両方当たる組は、使う側で除いてある。"""
        one = [(mask(k), mask(k, 1)) if k in idx else None for k in (key, ('late',) + key)]
        return one if any(one) else None

    def force(x, m):
        if m is None:
            return x
        if m[0]:
            x = x & ~m[0][0] | m[0][1]
        return x & ~(m[1][0] & begin[0]) | m[1][1] & begin[0] if m[1] else x
    zero = put(np.zeros((P, W), np.int64))
    one, begin = ~zero, [zero]  # begin = 途中からの固着が始まっている桁
    gates, ffs, v, out = [], [], {'VCC': one, 'GND': zero}, {}
    for p in parts:
        ref, pins = p['ref'], p['pins']
        src = lambda pin: (pins[pin], stuck((ref, pin)))

        def dst(pin):
            net = f'{ref}.nc{pin}' if pins[pin].startswith('NC') else pins[pin]
            out[net] = stuck((ref, pin)) if not pins[pin].startswith('NC') else None
            return net
        if p['part'] == '74x74':
            ffs += [dict(clr=src(c), d=src(d), clk=src(k), pre=src(s), q=dst(q), n=dst(m), was=zero) for c, d, k, s, q, m in R.FF]
        else:
            kind = {'74x11': 'and', '74x32': 'or', '74x132': 'nand'}[p['part']]
            gates += [(kind, [src(i) for i in u[:-1]], dst(u[-1])) for u in R.UNITS.get(p['part'], R.TWO)]
    sw = {k: mask(('sw', k)) for k in ('shortA', 'shortB', 'openA', 'openB')}
    gates += [('sw', [('PULSE', None), ('OPEN', None)], 'WE_n'), ('and', [('A', None), ('B', None)], 'AB_MON'), ('and', [('AB_MON', None), ('PF_n', None)], 'PWR')]
    out.update(WE_n=None, AB_MON=None, PWR=None)
    gates = order(gates)
    for n in [x[0] for g in gates for x in g[1]] + [x[k][0] for x in ffs for k in ('clr', 'd', 'clk', 'pre')] + [g[2] for g in gates]:
        v.setdefault(n, zero)
    for x, up in zip(ffs, R.POWER or [0] * len(ffs)):
        v[x['q']], v[x['n']] = (one, zero) if up else (zero, one)
    for n, m in out.items():
        v[n] = force(v.get(n, zero), m)

    rd = lambda x: force(v[x[0]], x[1])

    def settle():
        """動かなくなるまで回す。60 回で落ち着かない場面を返す（recheck.py の Unsettled）。"""
        for _ in range(60):
            for kind, ins, y in gates:
                if kind == 'sw':
                    p, o = (v[i[0]] for i in ins)
                    v[y] = ~((p & ~sw['openA'] | sw['shortA']) & (o & ~sw['openB'] | sw['shortB']))
                    continue
                r = rd(ins[0])
                for i in ins[1:]:
                    r = r | rd(i) if kind == 'or' else r & rd(i)
                v[y] = force(~r if kind == 'nand' else r, out[y])
            new, moved = [], zero
            for x in ffs:
                clr, pre, clk, d = rd(x['clr']), rd(x['pre']), rd(x['clk']), rd(x['d'])
                edge = clk & ~x['was'] & clr & pre
                hold = ~clk & clr & pre | x['was'] & clr & pre
                q = ~pre | edge & d | hold & v[x['q']]
                n = ~clr | edge & ~d | hold & v[x['n']]
                new.append((x, clk, force(q, out[x['q']]), force(n, out[x['n']])))
            for x, clk, q, n in new:
                x['was'] = clk
                moved = moved | (q ^ v[x['q']]) | (n ^ v[x['n']])
                v[x['q']], v[x['n']] = q, n
            if not bool((moved != 0).any()):
                return zero
        return moved
    never = {k: mask((k, 10**9)) for k in ('a', 'b', 'pa', 'pb')}
    rc = {k: (mask((k, 'low')), mask((k, 'high'))) for k in ('rc', 'rc2')}
    hot, hot2 = zero | rc['rc'][1], zero | rc['rc2'][1]
    chg = dict(zip('abpq', R.charge(parts)))
    age = {k: Count(zero, x) for k, x in zip('abpq', (a, b, R.PRE, R.PRE))}
    high, low, age2, idle2 = Count(zero, R.LIMIT), Count(zero, R.OFF), Count(zero, R.LIMIT), Count(zero, R.OFF)
    armed, bad, lastlow = one, zero, zero
    m = {k: dict(prev=zero, run=Count(zero, R.LONG + 1), long=zero, f=Count(zero, 2), g=Count(zero, 2), at=zero, late=zero) for k in ('WE_n', 'WR_n')}
    begun = past = before = after_stop = zero
    ninth = Count(zero, 9)
    lows = {'WE_n': [], 'WR_n': []}

    def record(on, i, main):
        nonlocal begun, past, lastlow, before, after_stop
        we = v['WE_n']
        if not short:
            low, pre = ~(we | v['SEL_n']) & on & ninth.at_least(9), T['pre' if main else 'pre0'][i]
            ninth.step(on)
            before, after_stop = before | low & pre, after_stop | low & ~pre
        for key, x in (('WE_n', we), ('WR_n', we | v['SEL_n'])):
            c = m[key]
            fall = c['prev'] & ~x & on & begun
            c['run'].step(~x & on, x & on)
            c['long'] = c['long'] | c['run'].at_least(R.LONG + 1)
            c['f'].step(fall)
            here = T['at'][i] if main else zero
            c['g'].step(fall & (past | here & KIND['LINK']))
            c['at'] = c['at'] | here & ~x
            c['late'] = c['late'] | fall & T['late'][i]
            c['prev'] = c['prev'] & ~on | x & on
            if short:
                lows[key][i:] = [(lows[key][i] if len(lows[key]) > i else zero) | ~x & on]
        lastlow = lastlow & ~on | ~we & on
        begun = begun | on
        if main:
            past = past | T['at'][i]

    for i in range(ROWS):
        on = T['on'][i] | zero
        for k, net in chg.items():
            if i:
                age[k].step(v[net], ~v[net])
        armed = armed & ~T['drop'][i]
        log = T['logged'][i] & armed
        if late and not after:  # 固着だけを先に落ち着かせてから、同じ行の出来事を入れる
            begin[0] = T['mid'][i] | zero if short else one if i > at else zero
            bad = bad | settle() & on
        for k in PLAIN:
            v[k] = T[k][i] | zero
        for k in 'ab':
            v['EXPA_n' if k == 'a' else 'EXPB_n'] = (~age[k].at_least(age[k].top) | never[k]) if i else zero
        v['EXPA'], v['EXPB'] = (age[k].at_least(age[k].top) & ~never[k] for k in 'ab')
        v['PREA'], v['PREB'] = age['p'].at_least(R.PRE) & ~never['pa'], age['q'].at_least(R.PRE) & ~never['pb']
        v['HOT'], v['HOT2'], v['LOG'] = hot, hot2, log
        if late and after:  # 固着の始まりを、同じ行の出来事が落ち着いた後に入れる
            bad = bad | settle() & on
            begin[0] = T['mid'][i] | zero if short else one if i > at else zero
        bad = bad | settle() & on
        record(on, i, True)
        drive, sense = v['DRIVE'], v['SENSE']
        # high は LIMIT で止めてよい（LIMIT 以上かどうかしか使わない）。low が OFF に届いたら high を 0 へ
        low.step(~drive, drive)
        high.step(drive, low.at_least(R.OFF))
        nxt = (high.at_least(R.LIMIT) | hot & ~low.at_least(R.OFF)) & ~rc['rc'][0] | rc['rc'][1]
        armed = armed & ~(T['live'][i] & ~(v['PWR'] & v['READY'] & v['STOP']))
        now = T['logged'][i] & armed
        idle2.step(~sense, sense)
        age2.step(sense, idle2.at_least(R.OFF))
        lim2 = (age2.at_least(R.LIMIT) | hot2 & ~idle2.at_least(R.OFF)) & ~rc['rc2'][0] | rc['rc2'][1]
        more = ((nxt ^ hot) | (now ^ log) | (lim2 ^ hot2)) & on
        hot, hot2 = nxt, lim2
        if bool((more != 0).any()):
            v['HOT'], v['HOT2'], v['LOG'] = hot, hot2, now
            bad = bad | settle() & on
            record(more, i, False)
    res = {}
    for key, name in (('WE_n', 'D146'), ('WR_n', 'D152')):
        c = m[key]
        res[name] = (c['long'] | KIND['none'] & c['f'].at_least(2) | KIND['LINK'] & c['g'].at_least(1)
                     | KIND['other'] & (c['at'] | c['g'].at_least(1)) | KIND['INIT'] & (c['at'] | c['g'].at_least(2))) & ~bad
    if short:
        for key, c in m.items():
            q, inside = lows[key], ~zero
            for i in (29, 30, 31):
                inside = inside & q[i]
            out_ = zero
            for i, x in enumerate(q):
                if not 29 <= i <= 31:
                    out_ = out_ | x
            some = out_ | q[29] | q[30] | q[31]
            res[key] = {'書かない': ~some, '取引の外': out_, '2 回以上': c['f'].at_least(2) & ~out_, '正常と同じ 3 行': inside & ~out_ & ~c['f'].at_least(2)}
            res[key]['短い'] = some & ~out_ & ~c['f'].at_least(2) & ~inside
            res[key] = {k: get(x & ~bad & put(pack(np.ones((1, len(TIMES)), np.uint8)))) for k, x in res[key].items()}
        res['整定しない'] = get(bad)
        return res
    res['遅い'], res['最後にL'], res['整定しない'] = m['WR_n']['late'] & ~bad, lastlow & ~bad, bad
    res[FIRST] = KIND['stop'] & ~before & after_stop & ~bad
    return {k: get(x) for k, x in res.items()}


def clash(parts, x, y):
    """同じ足・同じ測定に 2 つの故障が当たる組（意味が無い）。"""
    def spots(z):
        _, f, k = z
        if f and 'ref' in f:
            return {(f['ref'], p) for p in (R.outs(next(q for q in parts if q['ref'] == f['ref'])) if f.get('all') else [f['pin']])}
        return set(k) if k else {f['sw'][-1]}
    return bool(spots(x) & spots(y))


def limits(m):
    return (24, 24) if m in ('wait', 'waitg', 'waitx') else (R.WAIT, R.WAIT)


def hidden(parts, a, b, x):
    """その故障だけなら、正常な 1 語が書けて、完了と見張りの線も正常なまま（単独では気づけない）。check_select.mjs の quiet と同じ決まり。"""
    _, f, k = x
    try:
        r = R.run(R.HEAD + [e for s in R.STEPS for e in (s, {'TICK': 1}, {'TICK': 0})], parts, f, **dict(dict(a=a, b=b), **k))
    except R.Unsettled:
        return False
    z = r[-1]
    return R.falls(r) == 1 and 3 <= R.longest(r) <= 4 and all(z[n] == 1 for n in 'TOKEN USED WE_n RC_OK ON_TIME READY LOG LOE_n PWE_n SEEN'.split()) and z.get('BADR_n', 1) != 0


def check(m, count=30):
    """標本の組で、recheck.py（1 場面ずつ）と場面ごとに同じ答えになるか。"""
    from multiprocessing import Pool
    parts, (a, b), ev = R.chips(m), limits(m), R.every(R.chips(m))
    pick = np.random.default_rng(12)
    risky = [x for x in ev if x[0] in ('RX の出力が全部 H', 'DA.11=H', 'RX.11=H', 'U2.5=H', 'X1 の出力が全部 H', 'スイッチ shortA', '1 本目の RC low', '2 本目の RC low', 'A の期限が切れない', 'G1.8=H', 'Y1.4=H')]
    sets = [[x, y] for x, y in combinations(risky, 2) if not clash(parts, x, y)]
    while len(sets) < count + 50:
        x, y = (ev[i] for i in pick.choice(len(ev), 2, replace=False))
        if not clash(parts, x, y):
            sets.append([x, y])
    sets = sets[:count + 50]
    t0 = time.time()
    got = {k: unpack(x) for k, x in simulate(parts, sets, a, b).items()}
    t1 = time.time()
    jobs = [(m, ' ＋ '.join(x[0] for x in st), [x[1] for x in st if x[1]], {**dict(a=a, b=b), **{k: v for x in st for k, v in x[2].items()}}) for st in sets]
    diff = 0
    with Pool() as pool:
        for i, (_, n, t) in enumerate(pool.imap(R.one, jobs)):
            for key in ('D146', 'D152', '遅い'):
                want, have = t['番号'][key], np.flatnonzero(got[key][i]).tolist()
                if want != have:
                    diff += 1
                    print('違う', n, key, len(want), len(have))
            if t['最後にL'] != got['最後にL'][i].sum() or t['整定しない'] != got['整定しない'][i].sum():
                diff += 1
                print('違う', n, '最後にL・整定しない', t['最後にL'], got['最後にL'][i].sum(), t['整定しない'], got['整定しない'][i].sum())
    print(f"{m}: {len(sets)} 組 × {S} 場面、違い {diff}、違反のある組 {int(got['D146'].any(1).sum())}（D152 {int(got['D152'].any(1).sum())}）、ビット演算 {t1 - t0:.1f} 秒、1 場面ずつ {time.time() - t1:.0f} 秒")
    return diff


NONE = ('-', dict(ref='-', pin=0, v=0), {})  # 途中の固着なし（1 つ目の故障だけの対照）
CASES = ('取引の外', '2 回以上', '短い')


def mids(parts):
    return [NONE] + [x for x in R.every(parts) if x[1] and 'pin' in x[1]]


def midwork(job):
    """1 つ目（初めからある故障。None は無し）の番号の列 × 途中から固着する足の全部。組ごとに、始まりの行 13 通りのうち何通りがどの外れ方になるかを返す。"""
    first, after = job
    ev, late = JOB['ev'], JOB['late']
    pairs = [(i, j) for i in first for j in range(len(late)) if i is None or not clash(JOB['parts'], ev[i], late[j])]
    r = simulate(JOB['parts'], [[] if i is None else [ev[i]] for i, _ in pairs], *JOB['limit'], late=[late[j][1] for _, j in pairs], after=after)
    n = np.stack([pop(r[key][c]) for key in ('WE_n', 'WR_n') for c in CASES], 1)
    total = {k: int(pop(r['WR_n'][k])[[j > 0 for _, j in pairs]].sum()) for k in r['WR_n']} | {'整定しない': int(pop(r['整定しない'] & ((1 << len(TIMES)) - 1)).sum()), '組': sum(j > 0 for _, j in pairs)}
    return total, [(i, j, *map(int, n[q])) for q, (i, j) in enumerate(pairs) if n[q].any()]


def midway(m, path, step=8):
    """初めからある故障 1 つに、正常な 1 取引の途中からの足 1 本の固着が重なる組の全部。結果の行は (1 つ目, 途中の固着, WE_n の外れ方 3 つの数, WR_n の同じ数)。"""
    from multiprocessing import Pool
    parts, limit = R.chips(m), limits(m)
    ev = R.every(parts)
    JOB.update(parts=parts, ev=ev, late=mids(parts), limit=limit)
    out, t0 = dict(form=m, faults=[x[0] for x in ev], hidden=[hidden(parts, *limit, x) for x in ev], late=[x[0] for x in JOB['late']]), time.time()
    pool = None if GPU else Pool()
    step = 64 if GPU else step
    for name, after in (('先', False), ('後', True)):
        alone, rows = midwork(([None], after))
        total = {}
        for t, r in (pool.imap if pool else map)(midwork, [(range(k, min(k + step, len(ev))), after) for k in range(0, len(ev), step)]):
            rows += r
            for k, v in t.items():
                total[k] = total.get(k, 0) + v
        out[name] = rows
        print(f"{m}（固着は出来事の{name}）: 途中の固着だけ {alone}\n  重なり {total}、{time.time() - t0:.0f} 秒", flush=True)
    Path(path).write_text(json.dumps(out, ensure_ascii=False), 'utf-8')
    midreport(out)


def midreport(d):
    """どちらか 1 つだけでは出ない外れ方が、組にして初めて出るものを数える。"""
    h, late = d['hidden'], d['late']
    single = {n: i for i, n in enumerate(d['faults'])}
    for name in ('先', '後'):
        base = {(i, j): r for i, j, *r in d[name] if i is None or j == 0}
        for side, key in ((0, 'WE_n（線そのもの）'), (3, 'WR_n（選択込み）')):
            for c, label in enumerate(CASES):
                new = [(i, j, r[side + c]) for i, j, *r in d[name] if i is not None and j and r[side + c] > max(base.get((None, j), [0] * 6)[side + c], base.get((i, 0), [0] * 6)[side + c])]
                for hid, what in ((1, '1 つ目が気づけない'), (0, '1 つ目が気づける')):
                    x = [r for r in new if h[r[0]] == hid]
                    print(f"  {d['form']} {name} {key} {label} {what}: {len(x)} 組、{sum(r[2] for r in x)} 通り、1 つ目 {len({r[0] for r in x})} 種、途中 {len({r[1] for r in x})} 種（うち単独で気づけない固着 {len({r[1] for r in x if h[single[late[r[1]]]]})}）")


def orderwork(at):
    parts, ev, limit, jobs = (JOB[k] for k in ('parts', 'ev', 'limit', 'jobs'))
    ys = sorted({y for _, y in jobs})
    # 途中の固着だけの分も一緒に走らせる（1 つ目だけの違反は、どの故障にも無いことを 3 節と 5 節で見た）
    r = simulate(parts, [[ev[x]] for x, _ in jobs] + [[] for _ in ys], *limit, late=[ev[y][1] for _, y in jobs] + [ev[y][1] for y in ys], at=at)['D152']
    alone = dict(zip(ys, r[len(jobs):]))
    return at, [q for q, (_, y) in enumerate(jobs) if pop((r[q] & ~alone[y])[None])[0]]


def orders(path, frm=7):
    """D152 の違反が出る組（recheck の 5 節）で、片方が初めからあり、もう片方の足が取引の途中（台本の frm 行目より後のどこか）で固着する場合。どちらの側が先でも違反が出るか。"""
    d = json.loads(Path(path).read_text('utf-8'))
    m, h, n = d['form'], d['hidden'], d['faults']
    parts, limit, side = R.chips(m), limits(m), sides(d)
    ev = R.every(parts)
    jobs = [(x, y) for r in d['rows'] if r[6] for x, y in (r[:2], r[1::-1]) if ev[y][1] and 'pin' in ev[y][1]]
    JOB.update(parts=parts, ev=ev, limit=limit, jobs=jobs)
    from multiprocessing import Pool
    seen, pool = {}, None if GPU else Pool()
    for at, hit in (pool.imap if pool else map)(orderwork, range(frm, MAIN[2] - 1)):
        for q in hit:
            seen.setdefault(q, []).append(at)
    print('| 先に壊れて残っている側 | 先の故障 | 途中で壊れる足 | 組 | 違反が出る組 | うち 21 行目（書込みの直前）より後の固着で出る組 | 先の故障の種類 | いちばん遅い始まり |')
    print('|---|---|---|---:|---:|---:|---:|---:|')
    for s, first, then in product((0, 1), (1, 0), (1, 0)):
        x = [q for q, (i, j) in enumerate(jobs) if side[i] == s and h[i] == first and h[j] == then]
        y = [q for q in x if q in seen]
        w = ('気づける', '気づけない')
        print(f"| 側 {s + 1} | {w[first]} | {w[then]} | {len(x)} | {len(y)} | {sum(max(seen[q]) >= 21 for q in y)} | {len({jobs[q][0] for q in y})} | {max((max(seen[q]) for q in y), default='-')} |")
    return seen, jobs


def ordercase(job):
    m, x, y, at, q = job
    s = R.ALL[q]
    ev = [dict(e, K=0, KN=1) if i == at else e for i, e in enumerate(R.script(**s))]
    a, b = limits(m)
    r = R.run(ev, R.chips(m), ([x[1]] if x[1] else []) + [dict(y[1], late=True)], after='先', **dict(dict(a=a, b=b), **x[2]))
    return R.wrong(R.sel(r), s, 'WR_n'), R.wrong(r, s)


def ordercheck(path):
    """orders の標本（4 組、9 行目と 29 行目からの固着、675 場面）で、recheck.py（1 場面ずつ）と同じ答えになるか。"""
    from multiprocessing import Pool
    d = json.loads(Path(path).read_text('utf-8'))
    m, h, diff, n = d['form'], d['hidden'], 0, [0, 0]
    parts = R.chips(m)
    ev = R.every(parts)
    some = [r[:2] for r in d['rows'] if r[6] and h[r[0]] and h[r[1]]][::60]
    some = [(ev[i], ev[j]) for i, j in some if ev[j][1] and 'pin' in ev[j][1]][:4]
    with Pool() as pool:
        for at in (9, 29):
            g = simulate(parts, [[x] for x, _ in some], *limits(m), late=[y[1] for _, y in some], at=at)
            have = np.stack([unpack(g[k]) for k in ('D152', 'D146')], -1).reshape(-1, 2)
            want = np.array(pool.map(ordercase, [(m, x, y, at, q) for x, y in some for q in range(S)], chunksize=40))
            diff, n = diff + int((have != want).sum()), n + want.sum(0)
    print(f"{m}: {[x[0] + ' ＋ 途中から ' + y[0] for x, y in some]}、{2 * len(some) * S} 場面、違い {diff}、違反 D152 {n[0]}・D146 {n[1]}")
    return diff


def onecase(job):
    m, fs, kw, late, k, after = job
    ev = [dict(x, K=0, KN=1) if q == k else x for q, x in enumerate(R.script())]
    try:
        rows = R.run(ev, R.chips(m), fs + [dict(late, late=True)], after=after, **kw)
    except R.Unsettled:
        return ['整定しない'] * 2
    got = []
    for key in ('WE_n', 'WR_n'):
        r = R.sel(rows) if key == 'WR_n' else rows
        q = {v['index'] for v in r if v[key] == 0}
        got.append('書かない' if not q else '取引の外' if min(q) < 29 or max(q) > 31 else '2 回以上' if R.falls(r, key=key) > 1 else '正常と同じ 3 行' if len(q) == 3 else '短い')
    return got


def midcheck(m, count=100):
    """標本の組で、recheck.py（1 場面ずつ）と同じ分け方になるか。"""
    from multiprocessing import Pool
    parts, (a, b) = R.chips(m), limits(m)
    ev, late, pick, diff, t = R.every(parts), mids(parts), np.random.default_rng(24), 0, {}
    # 外れ方の出る組は少ないので、必ず入れる
    first, then = ('スイッチ shortA', 'スイッチ shortB', 'U2.5=H', 'U7.8=H', 'X2.4=L', '2 本目の RC high'), ('X2.11=L', 'Y1.2=L', 'Y1.3=L', 'Y1.3=H', 'Y1.5=L', 'Y2.1=H', 'G2.4=L', 'DA.11=H', 'RX.11=H', 'U2.2=H', 'U2.5=H', 'U7.8=H')
    pairs = [(x, y) for x in ev if x[0] in first for y in late if y[0] in then and not clash(parts, x, y)]
    count += len(pairs)
    while len(pairs) < count:
        x, y = ev[pick.integers(len(ev))], late[pick.integers(len(late))]
        if y is not NONE and not clash(parts, x, y):
            pairs.append((x, y))
    with Pool() as pool:
        for name, after in (('先', False), ('後', True)):
            r = simulate(parts, [[x] for x, _ in pairs], a, b, late=[y[1] for _, y in pairs], after=after)
            jobs = [(m, [x[1]] if x[1] else [], dict(dict(a=a, b=b), **x[2]), y[1], k, '先' if name == '先' else True) for x, y in pairs for k in TIMES]
            for q, want in enumerate(pool.imap(onecase, jobs, chunksize=20)):
                i, bit = divmod(q, len(TIMES))
                for key, w in zip(('WE_n', 'WR_n'), want):
                    have = [k for k, x in dict(r[key], 整定しない=r['整定しない']).items() if int(x[i, 0]) >> bit & 1]
                    t[w] = t.get(w, 0) + 1
                    if have != [w]:
                        diff += 1
                        print('違う', name, key, pairs[i][0][0], pairs[i][1][0], TIMES[bit], w, have)
    print(f"{m}: {count} 組 × 始まり {len(TIMES)} 行 × 先と後 × 2 つの線、違い {diff}、内訳 {t}")
    return diff


def cleanrows(job):
    m, fs, kw = job
    try:
        r = R.sel(R.run(R.script(), R.chips(m), fs, **kw))
    except R.Unsettled:
        return None
    return sorted({x['index'] for x in r if x['WR_n'] == 0})


def cleanwork(sets):
    r = simulate(JOB['parts'], sets, *JOB['limit'], late=[NONE[1]] * len(sets))['WR_n']
    return [[k for k, x in r.items() if int(x[q, 0]) & 1] for q in range(len(sets))]


def clean(m, step=512):
    """外乱の無い正常な 1 取引（675 場面には入っていない）で、故障 2 つの組が 29〜31 行目の外でも選択込みで書くか。出た組は recheck.py（1 場面ずつ）で行を出し直す。"""
    from multiprocessing import Pool
    parts, (a, b) = R.chips(m), limits(m)
    ev = R.every(parts)
    pairs = [(i, j) for i, j in combinations(range(len(ev)), 2) if not clash(parts, ev[i], ev[j])]
    JOB.update(parts=parts, limit=(a, b))
    solo = cleanwork([[x] for x in ev])
    sets = [[ev[i], ev[j]] for i, j in pairs]
    with Pool(1 if GPU else None) as pool:  # GPU のときは子を増やさない（Windows では子が 1 本ずつ torch と CUDA を読み込み、端末のメモリを使い切った）
        chunks = [sets[k:k + step] for k in range(0, len(sets), step)]
        got = [x for r in (map if GPU else pool.imap)(cleanwork, chunks) for x in r]
        hit = [q for q, x in enumerate(got) if '取引の外' in x and not any('取引の外' in solo[i] for i in pairs[q])]
        pick = hit + [int(q) for q in np.random.default_rng(5).choice(len(pairs), 200, replace=False)]
        rows = pool.map(cleanrows, [(m, [x[1] for x in sets[q] if x[1]], {**dict(a=a, b=b), **{k: v for x in sets[q] for k, v in x[2].items()}}) for q in pick])
    diff = sum(r is not None and (bool(r) and (r[0] < 29 or r[-1] > 31)) != ('取引の外' in got[q]) for q, r in zip(pick, rows))
    h = [hidden(parts, a, b, x) for x in ev]
    print(f"{m}: 単独で外に書く故障 {sum('取引の外' in x for x in solo)} 種、組 {len(pairs)}、新しく外に書く組 {len(hit)}、1 場面ずつとの違い {diff}（{len(pick)} 組）")
    for what, f in (('起動の間（0〜7 行目）だけ', lambda r: r[0] < 8 and not any(7 < k < 29 or k > 31 for k in r)), ('取引の中（8〜28 行目）から', lambda r: any(7 < k < 29 for k in r)), ('32 行目より後だけ', lambda r: r[0] >= 29)):
        x = [pairs[q] for q, r in zip(hit, rows) if f(r)]
        print(f"  {what}: {len(x)} 組（2 つとも気づけない {sum(h[i] and h[j] for i, j in x)}、片方だけ {sum(h[i] != h[j] for i, j in x)}、2 つとも気づける {sum(not h[i] and not h[j] for i, j in x)}）")
    return m, [(ev[i][0], ev[j][0], h[i], h[j], r) for (i, j), r in zip((pairs[q] for q in hit), rows)]


KEYS = ('D146', 'D152', '遅い')
MORE = []  # 列の後ろに足す判定（power だけが使う）
JOB = {}


def pop(x):
    return np.bitwise_count(x.view(np.uint64)).sum(1)


def work(part):
    ev, solo = JOB['ev'], JOB['solo']
    part = np.array(part)
    r = simulate(JOB['parts'], [[ev[i], ev[j]] for i, j in part], *JOB['limit'])
    new = lambda x: pop(r[x] & ~solo[x][part[:, 0]] & ~solo[x][part[:, 1]])
    cols = [pop(r[x]) for x in KEYS] + [new(x) for x in KEYS] + [new(x) for x in MORE]
    return [[int(part[h, 0]), int(part[h, 1])] + [int(c[h]) for c in cols] for h in np.flatnonzero(sum(cols) > 0)], int((pop(r['整定しない']) > 0).sum()), len(part)


def main(m, path, batch):
    from multiprocessing import Pool
    parts, (a, b) = R.chips(m), limits(m)
    ev = R.every(parts)
    t0 = time.time()
    solo = simulate(parts, [[x] for x in ev], a, b)
    quiet = [hidden(parts, a, b, x) for x in ev]
    pairs = [(i, j) for i, j in combinations(range(len(ev)), 2) if not clash(parts, ev[i], ev[j])]
    JOB.update(parts=parts, ev=ev, solo=solo, limit=(a, b))
    print(m, '故障', len(ev), '種、単独で気づけない', sum(quiet), '種、組', len(pairs), '、装置', torch.cuda.get_device_name(0) if GPU else 'NumPy', flush=True)
    rows, unsettled, done, said = [], 0, 0, t0
    chunks = [pairs[k:k + batch] for k in range(0, len(pairs), batch)]
    pool = None if GPU else Pool()  # NumPy のときは芯の数だけ並べる（JOB は fork で渡る）
    for r, u, n in (pool.imap if pool else map)(work, chunks):
        rows += r
        unsettled, done = unsettled + u, done + n
        if time.time() - said > 30 or done == len(pairs):
            said = time.time()
            print(f'{done}/{len(pairs)} {said - t0:.0f} 秒', flush=True)
    Path(path).write_text(json.dumps(dict(form=m, limit=[a, b], faults=[x[0] for x in ev], hidden=quiet, solo={x: pop(solo[x]).tolist() for x in KEYS},
                                          pairs=len(pairs), unsettled=unsettled, columns=['i', 'j', *KEYS, *(f'新しく {x}' for x in (*KEYS, *MORE))], rows=rows), ensure_ascii=False), 'utf-8')
    report(path)


def powerwork(q):
    """電源を入れた直後の FF の状態 1 通りで、故障なしと故障 1 つの全部。(判定ごとの場面の数, 単独で気づけないか)"""
    R.POWER = q
    parts, ev, lim = JOB['parts'], JOB['ev'], JOB['limit']
    r = simulate(parts, [[]] + [[x] for x in ev], *lim)
    return {k: pop(r[k]) for k in ('D146', 'D152', '整定しない')}, [hidden(parts, *lim, x) for x in ev]


def powerpairs(q):
    """同じく状態 1 通りで、JOB['sets'] の組。どちらの故障も 1 つだけでは出ない違反の場面の数。"""
    R.POWER = q
    parts, ev, lim, sets = JOB['parts'], JOB['ev'], JOB['limit'], JOB['sets']
    solo, i, out = simulate(parts, [[x] for x in ev], *lim), np.array(sets), []
    for k in range(0, len(sets), 256):
        r = simulate(parts, [[ev[x], ev[y]] for x, y in sets[k:k + 256]], *lim)
        out.append([pop(r[x] & ~solo[x][i[k:k + 256, 0]] & ~solo[x][i[k:k + 256, 1]]) for x in ('D146', 'D152')])
    return np.concatenate(out, 1)


def power(m, path):
    """電源を入れた直後の FF の状態（いつもは全部 Q=0）を変えて数え直す。故障 1 つは 128 通り、故障 2 つの全部の組は 7 通り（path が - なら省く）。"""
    from multiprocessing import Pool
    parts, ev = R.chips(m), R.every(R.chips(m))
    n, pick = 2 * sum(p['part'] == '74x74' for p in parts), np.random.default_rng(1224)
    one = [[int(k == i) for k in range(n)] for i in range(n)]
    some = [[0] * n, [1] * n, *one, *([1 - x for x in q] for q in one)]
    some += pick.integers(0, 2, (128 - len(some), n)).tolist()
    JOB.update(parts=parts, ev=ev, limit=limits(m))
    with Pool() as pool:
        got = pool.map(powerwork, some)
    names = ['故障なし'] + [x[0] for x in ev]
    print(f'{m}: FF {n} 個、状態 {len(some)} 通り')
    for k in got[0][0]:
        x = np.array([g[0][k] for g in got])
        print(f'故障 0・1 つで {k} が出るもの:', '、'.join(f'{names[i]}（{(x[:, i] > 0).sum()} 通り）' for i in np.flatnonzero(x.any(0))) or 'なし')
    h = np.array([g[1] for g in got]).sum(0)
    print('単独で気づけるかが状態で変わる故障:', '、'.join(f'{x[0]}（気づけない {c}／{len(some)}）' for x, c in zip(ev, h) if 0 < c < len(some)) or 'なし', flush=True)
    turn = [i for i, c in enumerate(h) if 0 < c < len(some)]  # この故障が入る組だけは、状態の全部で数える
    JOB['sets'] = [(i, j) for i, j in combinations(range(len(ev)), 2) if (i in turn or j in turn) and not clash(parts, ev[i], ev[j])]
    if turn:
        with Pool() as pool:
            x = np.array(pool.map(powerpairs, some))
        for k, key in enumerate(('D146', 'D152')):
            hit = np.flatnonzero(x[:, k].any(0))
            print(f"その故障が入る {len(JOB['sets'])} 組 × 状態の全部で、新しく {key}: {len(hit)} 組（状態で出たり出なかったりするもの:",
                  '、'.join(f"{names[JOB['sets'][s][0] + 1]} ＋ {names[JOB['sets'][s][1] + 1]} {(x[:, k, s] > 0).sum()}／{len(some)}" for s in hit if not x[:, k, s].all()) or 'なし', '）', flush=True)
    if path == '-':
        return
    MORE[:] = [FIRST]
    base, seen = None, {}
    for name, q in (('全部 0', some[0]), ('全部 1', some[1]), ('0 と 1 を交互', [k % 2 for k in range(n)]), *((f'ばらばら {k + 1}', some[-1 - k]) for k in range(4))):
        R.POWER = q
        out = Path(path).with_name(f'{Path(path).stem}_{len(seen)}.json')
        main(m, out, 32768 if GPU else 256)
        d = json.loads(out.read_text('utf-8'))
        sets = {k: {(r[0], r[1]): r[c] for r in d['rows'] if r[c]} for k, c in (('D146', 5), ('D152', 6), (FIRST, 8))}
        base = base or sets
        seen[name] = {k: dict(組=len(x), 増えた=sorted([d['faults'][i], d['faults'][j]] for i, j in x.keys() - base[k].keys()), 減った=sorted([d['faults'][i], d['faults'][j]] for i, j in base[k].keys() - x.keys()),
                              場面の数が違う=sum(x[p] != base[k][p] for p in x.keys() & base[k].keys())) for k, x in sets.items()}
        print('=====', name, {k: (v['組'], len(v['増えた']), len(v['減った']), v['場面の数が違う']) for k, v in seen[name].items()}, '整定しない', d['unsettled'], flush=True)
    R.POWER = None
    Path(path).write_text(json.dumps(dict(form=m, pairs=seen), ensure_ascii=False, indent=1), 'utf-8')


def report(path):
    """気づき方（単独で気づけない故障が 2 つ・1 つ・0）で分けた、新しく違反が出る組の数。"""
    d = json.loads(Path(path).read_text('utf-8'))
    h, n = d['hidden'], len(d['hidden'])
    print(f"## {d['form']}（期限 {d['limit'][0]} 行）: 故障 {n} 種、組 {d['pairs']}、整定しない場面のある組 {d['unsettled']}、単独の違反 {dict((k, sum(x > 0 for x in v)) for k, v in d['solo'].items())}")
    print('| 組の中の、単独では気づけない故障 | 新しく D146 | 新しく D152 | 新しく止まった後に書き始める |')
    print('|---|---:|---:|---:|')
    for c, name in ((2, '2 つとも気づけない'), (1, '片方だけ気づけない'), (0, '2 つとも気づける')):
        x = [r for r in d['rows'] if h[r[0]] + h[r[1]] == c]
        print(f'| {name} | ' + ' | '.join(str(sum(r[k] > 0 for r in x)) for k in (5, 6, 7)) + ' |')
    sides(d)


def sides(d):
    """新しく D152 の違反が出る組を線、故障を点とみて、線が必ず 2 つの側の間に渡るように分ける（分けられなければそう書く）。"""
    n, h, link, side = d['faults'], d['hidden'], {}, {}
    ic = lambda i: n[i].split('.')[0].split(' の出力')[0]
    pairs = [r[:2] for r in d['rows'] if r[6]]
    for i, j in pairs:
        link.setdefault(i, []).append(j)
        link.setdefault(j, []).append(i)
    ok, lumps = True, 0
    for s in link:
        if s in side:
            continue
        side[s], todo, lumps = 0, [s], lumps + 1
        while todo:
            x = todo.pop()
            for y in link[x]:
                if y not in side:
                    side[y] = 1 - side[x]
                    todo.append(y)
                ok &= side[y] != side[x]
    print(f"新しく D152 の違反が出る {len(pairs)} 組: 故障 {len(link)} 種、2 つの側に{'分かれる' if ok else '分けられない'}（つながりのかたまり {lumps}）、同じ IC の中の組 {sum(ic(i) == ic(j) for i, j in pairs)}")
    for k in (0, 1):
        x = sorted(i for i in side if side[i] == k)
        print(f"- 側 {k + 1}: 気づけない {sum(h[i] for i in x)} 種（{'、'.join(n[i] for i in x if h[i])}）、気づける {sum(not h[i] for i in x)} 種（{'、'.join(n[i] for i in x if not h[i])}）")
    return side


if __name__ == '__main__':
    if sys.argv[1] == 'check':
        sys.exit(sum(check(m) for m in sys.argv[2:]) > 0)
    if sys.argv[1] == 'report':
        report(sys.argv[2])
        sys.exit()
    if sys.argv[1] == 'mid':
        midway(sys.argv[2], sys.argv[3])
        sys.exit()
    if sys.argv[1] == 'ordercheck':
        sys.exit(any([ordercheck(p) for p in sys.argv[2:]]))
    if sys.argv[1] == 'orders':
        orders(sys.argv[2])
        sys.exit()
    if sys.argv[1] == 'clean':
        Path(sys.argv[3]).write_text(json.dumps([clean(m) for m in sys.argv[2].split(',')], ensure_ascii=False), 'utf-8')
        sys.exit()
    if sys.argv[1] == 'power':
        power(sys.argv[2], sys.argv[3])
        sys.exit()
    if sys.argv[1] == 'midcheck':
        sys.exit(any([midcheck(m) for m in sys.argv[2:]]))
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 32768 if GPU else 256)
