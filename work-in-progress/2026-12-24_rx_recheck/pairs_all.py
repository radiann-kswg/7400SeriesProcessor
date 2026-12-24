"""故障 2 つの全部の組 × 675 場面を、GPU（無ければ NumPy）のビット演算で数える。

回路・台本・時間の測定・判定は recheck.py と同じもの（結線と台本は recheck.py から読む）。675 場面を 64 個ずつ 1 語に詰め、組を縦に並べて一度に回す。
使い方:
  python3 -B pairs_all.py check da          # recheck.py の答えと組ごとに突き合わせる（標本）
  <torch の入った python> -B pairs_all.py da out.json [batch]   # 全部の組。形は da・rx・wait（torch が無ければ NumPy を芯の数だけ並べる）
  python3 -B pairs_all.py report out.json   # 表と、2 つの側の分け方だけを出し直す
"""
import json
import sys
import time
from itertools import combinations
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


def pack(bits):
    """[..., S] の 0/1 を [..., W] の int64 に詰める。"""
    b = np.zeros(bits.shape[:-1] + (W * 64,), np.uint8)
    b[..., :S] = bits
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


def tables():
    """台本だけで決まるもの（故障によらない）を、行 × 場面のビットにする。"""
    ev = [[{}] + R.script(**s) for s in R.ALL]
    n = max(map(len, ev))
    plain = ['INIT0_n', 'INIT_n', 'A', 'B', 'PF_n', 'STOP', 'FIX', 'Z', 'GRANT', 'TICK', 'WATCH', 'PREARM', 'PROBE', 'TRACK', 'FIRE', 'LOE_n', 'PWE_n', 'RECOVER']
    t = {k: np.zeros((n, S), np.uint8) for k in plain + ['on', 'logged', 'drop', 'live', 'at', 'late']}
    for s, rows in enumerate(ev):
        cur = dict.fromkeys(plain, 0) | dict(STOP=1, FIX=1, Z=1, LOE_n=1, PWE_n=1)
        link, frozen, live, logged, w, watch, spec = 1, False, 0, 0, 0, 0, R.ALL[s]
        back = None
        if spec.get('stop'):
            sc = rows[1:]
            back = next((i for i, e in enumerate(sc) if e.get('FREEZE') is False), None) if spec['stop'] == 'both' else None
            if back is None:
                back = next(i for i in range(len(sc)) if all(not x for x in sc[i:i + 12]) and len(sc[i:i + 12]) == 12) + R.IDLE - 1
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
    kind = {k: np.array([[f(s.get('down')) for s in R.ALL]], np.uint8) for k, f in (
        ('none', lambda d: not d), ('LINK', lambda d: d == 'LINK'), ('INIT', lambda d: d == 'INIT_n'), ('other', lambda d: bool(d) and d not in ('LINK', 'INIT_n')))}
    return plain, {k: put(pack(v)) for k, v in t.items()}, {k: put(pack(v)) for k, v in kind.items()}, n


PLAIN, T, KIND, ROWS = tables()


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


def simulate(parts, sets, a, b):
    """sets は故障の組のリスト（組 = every() の (名前, 故障, 引数) のリスト）。返すのは組 × 場面のビット（dict）。"""
    P = len(sets)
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

    def stuck(key):
        return (mask(key), mask(key, 1)) if key in idx else None
    force = lambda x, m: x if m is None else x & ~m[0] | m[1]
    zero = put(np.zeros((P, W), np.int64))
    one = ~zero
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
    for x in ffs:
        v[x['q']], v[x['n']] = zero, one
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
    never = {'a': mask(('a', 10**9)), 'b': mask(('b', 10**9))}
    rc = {k: (mask((k, 'low')), mask((k, 'high'))) for k in ('rc', 'rc2')}
    hot, hot2 = zero | rc['rc'][1], zero | rc['rc2'][1]
    chg = ('CHGA', 'CHGB') if any(n == 'CHGA' for n in v) else ('TOKEN', 'PASS2')
    age = {k: Count(zero, x) for k, x in (('a', a), ('b', b))}
    high, low, age2, idle2 = Count(zero, R.LIMIT), Count(zero, R.OFF), Count(zero, R.LIMIT), Count(zero, R.OFF)
    armed, bad, lastlow = one, zero, zero
    m = {k: dict(prev=zero, run=Count(zero, R.LONG + 1), long=zero, f=Count(zero, 2), g=Count(zero, 2), at=zero, late=zero) for k in ('WE_n', 'WR_n')}
    begun = after = zero

    def record(on, i, main):
        nonlocal begun, after, lastlow
        we = v['WE_n']
        for key, x in (('WE_n', we), ('WR_n', we | v['SEL_n'])):
            c = m[key]
            fall = c['prev'] & ~x & on & begun
            c['run'].step(~x & on, x & on)
            c['long'] = c['long'] | c['run'].at_least(R.LONG + 1)
            c['f'].step(fall)
            here = T['at'][i] if main else zero
            c['g'].step(fall & (after | here & KIND['LINK']))
            c['at'] = c['at'] | here & ~x
            c['late'] = c['late'] | fall & T['late'][i]
            c['prev'] = c['prev'] & ~on | x & on
        lastlow = lastlow & ~on | ~we & on
        begun = begun | on
        if main:
            after = after | T['at'][i]

    for i in range(ROWS):
        on = T['on'][i] | zero
        for k, net in zip('ab', chg):
            if i:
                age[k].step(v[net], ~v[net])
            v['EXPA_n' if k == 'a' else 'EXPB_n'] = (~age[k].at_least(age[k].top) | never[k]) if i else zero
        armed = armed & ~T['drop'][i]
        log = T['logged'][i] & armed
        for k in PLAIN:
            v[k] = T[k][i] | zero
        v['HOT'], v['HOT2'], v['LOG'] = hot, hot2, log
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
    res['遅い'], res['最後にL'], res['整定しない'] = m['WR_n']['late'] & ~bad, lastlow & ~bad, bad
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
    return (24, 24) if m == 'wait' else (R.WAIT, R.WAIT)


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
    names = [f"{n} {s['cut']},{s['half']}" for n, l in R.SCENES.items() for s in l]
    diff = 0
    with Pool() as pool:
        for i, (_, n, t) in enumerate(pool.imap(R.one, jobs)):
            for key in ('D146', 'D152', '遅い'):
                want = sorted(x if key == '遅い' else x[0] for x in t[key])
                have = sorted(names[j] for j in np.flatnonzero(got[key][i]))
                if want != have:
                    diff += 1
                    print('違う', n, key, len(want), len(have))
            if t['最後にL'] != got['最後にL'][i].sum() or t['整定しない'] != got['整定しない'][i].sum():
                diff += 1
                print('違う', n, '最後にL・整定しない', t['最後にL'], got['最後にL'][i].sum(), t['整定しない'], got['整定しない'][i].sum())
    print(f"{m}: {len(sets)} 組 × {S} 場面、違い {diff}、違反のある組 {int(got['D146'].any(1).sum())}（D152 {int(got['D152'].any(1).sum())}）、ビット演算 {t1 - t0:.1f} 秒、1 場面ずつ {time.time() - t1:.0f} 秒")
    return diff


KEYS = ('D146', 'D152', '遅い')
JOB = {}


def pop(x):
    return np.bitwise_count(x.view(np.uint64)).sum(1)


def work(part):
    ev, solo = JOB['ev'], JOB['solo']
    part = np.array(part)
    r = simulate(JOB['parts'], [[ev[i], ev[j]] for i, j in part], *JOB['limit'])
    cols = [pop(r[x]) for x in KEYS] + [pop(r[x] & ~solo[x][part[:, 0]] & ~solo[x][part[:, 1]]) for x in KEYS]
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
                                          pairs=len(pairs), unsettled=unsettled, columns=['i', 'j', *KEYS, *(f'新しく {x}' for x in KEYS)], rows=rows), ensure_ascii=False), 'utf-8')
    report(path)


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


if __name__ == '__main__':
    if sys.argv[1] == 'check':
        sys.exit(sum(check(m) for m in sys.argv[2:]) > 0)
    if sys.argv[1] == 'report':
        report(sys.argv[2])
        sys.exit()
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 32768 if GPU else 256)
