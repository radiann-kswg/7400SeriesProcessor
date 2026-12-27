"""故障の組の計算（2026-12-24_rx_recheck/pairs_all.py の simulate）を、結線から作った 1 本の C に替える。答えの形は同じなので、pairs_all.py の使い方はそのまま使える。

pairs_all.py は torch の小さな演算を 1 つずつ GPU へ送る。ここでは結線・固着・時間の測定・判定をまとめて C に書き出し、1 スレッドが「1 組 × 場面の 1 語」を最後の行まで回す。
同じ C を、CUDA があれば torch の中の NVRTC で、無ければ g++ で組む（環境には何も足さない）。
使い方:
  <python> -B pairs_kernel.py same waitx 4000          # 標本の組を、pairs_all.py の simulate と 1 ビットずつ比べる
  <python> -B pairs_kernel.py check waitx              # ほかは pairs_all.py と同じ引数（check・mid・midcheck・orders・ordercheck・clean・power・全部の組）
"""
import ctypes
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '2026-12-24_rx_recheck'))
import pairs_all as P  # noqa: E402
import recheck as R  # noqa: E402

OLD = P.simulate
FLAGS = [('a', 10**9), ('b', 10**9), ('pa', 10**9), ('pb', 10**9), ('rc', 'low'), ('rc', 'high'), ('rc2', 'low'), ('rc2', 'high'), ('sw', 'openA'), ('sw', 'shortA'), ('sw', 'openB'), ('sw', 'shortB')]
CASES = ('書かない', '取引の外', '2 回以上', '正常と同じ 3 行', '短い')
BUILT = {}
CORES = os.cpu_count() or 1


class Count:
    """pairs_all.py の Count を C の文にする。"""

    def __init__(self, name, top):
        self.b, self.top = [f'{name}{i}' for i in range(top.bit_length())], top
        self.init = 'u ' + ', '.join(f'{x} = 0' for x in self.b) + ';'

    def ge(self, n):
        ge, eq = '0', 'ONE'
        for i in reversed(range(len(self.b))):
            if n >> i & 1:
                eq = f'({eq} & {self.b[i]})'
            else:
                ge, eq = f'({ge} | {eq} & {self.b[i]})', f'({eq} & ~{self.b[i]})'
        return f'({ge} | {eq})'

    def step(self, up, clear='0'):
        body = ' '.join(f'y = {x} ^ c; c = {x} & c; {x} = y & ~clr;' for x in self.b)
        return f'{{ u y, c = ({up}) & ~{self.ge(self.top)}, clr = {clear}; {body} }}'


def source(parts, a, b, short, late, bits):
    """結線から C を書き出す。返すのは (C, 足の番号)。"""
    faults = sorted({(p['ref'], pin) for p in parts for pin, net in p['pins'].items() if net not in ('VCC', 'GND') and not net.startswith('NC')})
    pin_no = {k: i for i, k in enumerate(faults)}
    words = -(-len(faults) // 32)
    name = lambda n: {'VCC': 'ONE', 'GND': '((u)0)'}.get(n) or 'N_' + re.sub(r'\W', '_', n)
    # 固着: 初めからのものは語の全部、途中からのものは begin の桁だけ
    F = lambda x, key: x if key not in pin_no else f'S({x}, {pin_no[key]})'
    gates, ffs, driven = [], [], set()
    for p in parts:
        ref, pins = p['ref'], p['pins']
        src = lambda pin: (pins[pin], (ref, pin))
        dst = lambda pin: (f'{ref}.nc{pin}' if pins[pin].startswith('NC') else pins[pin], (ref, pin))
        if p['part'] == '74x74':
            ffs += [dict(clr=src(c), d=src(d), clk=src(k), pre=src(s), q=dst(q), n=dst(m)) for c, d, k, s, q, m in R.FF]
        else:
            kind = {'74x11': 'and', '74x32': 'or', '74x132': 'nand'}[p['part']]
            for un in R.UNITS.get(p['part'], R.TWO):
                net, key = dst(un[-1])
                gates.append((kind, [src(i) for i in un[:-1]], net, key))
    gates += [('sw', [('PULSE', None), ('OPEN', None)], 'WE_n', None), ('and', [('A', None), ('B', None)], 'AB_MON', None), ('and', [('AB_MON', None), ('PF_n', None)], 'PWR', None)]
    gates = P.order(gates)
    held = {x[k][0] for x in ffs for k in 'qn'}
    driven = {g[2] for g in gates} | held
    rd = lambda x: F(name(x[0]), x[1])
    chg = R.charge(parts)
    need = {n for g in gates for n, _ in g[1]} | {x[k][0] for x in ffs for k in ('clr', 'd', 'clk', 'pre')} | {'WE_n', 'SEL_n', 'DRIVE', 'SENSE', 'PWR', 'READY', 'STOP', *chg}
    inputs = P.PLAIN + ['EXPA_n', 'EXPB_n', 'EXPA', 'EXPB', 'PREA', 'PREB', 'HOT', 'HOT2', 'LOG']
    table = P.PLAIN + ['on', 'logged', 'drop', 'live'] + (['mid'] if short else ['at', 'late', 'pre', 'pre0'])
    age = [Count(f'age{i}_', x) for i, x in enumerate((a, b, R.PRE, R.PRE))]
    high, low, age2, idle2, ninth = Count('high', R.LIMIT), Count('low', R.OFF), Count('ageB', R.LIMIT), Count('idleB', R.OFF), Count('ninth', 9)
    m = {k: dict(run=Count(f'run{k}_', R.LONG + 1), f=Count(f'f{k}_', 2), g=Count(f'g{k}_', 2)) for k in 'EW'}
    settle = []
    for kind, ins, y, key in gates:
        if kind == 'sw':
            e = f"~(({name('PULSE')} & ~SW(8) | SW(9)) & ({name('OPEN')} & ~SW(10) | SW(11)))"
        else:
            e = (' | ' if kind == 'or' else ' & ').join(rd(i) for i in ins)
            e = f'~({e})' if kind == 'nand' else f'({e})'
        settle.append(f'{name(y)} = {F(e, key)};')
    settle.append('u moved = 0;')
    for i, x in enumerate(ffs):  # 新しい Q は、FF を全部計算してから入れ替える
        q, n = name(x['q'][0]), name(x['n'][0])
        settle += [f"const u clr{i} = {rd(x['clr'])}, pre{i} = {rd(x['pre'])}, clk{i} = {rd(x['clk'])}, d{i} = {rd(x['d'])};",
                   f'const u edge{i} = clk{i} & ~was{i} & clr{i} & pre{i}, hold{i} = (~clk{i} | was{i}) & clr{i} & pre{i};',
                   f"const u q{i} = {F(f'(~pre{i} | edge{i} & d{i} | hold{i} & {q})', x['q'][1])}, n{i} = {F(f'(~clr{i} | edge{i} & ~d{i} | hold{i} & {n})', x['n'][1])};"]
    settle += [f"was{i} = clk{i}; moved |= (q{i} ^ {name(x['q'][0])}) | (n{i} ^ {name(x['n'][0])}); {name(x['q'][0])} = q{i}; {name(x['n'][0])} = n{i};" for i, x in enumerate(ffs)]
    put = [f'{name(k)} = T({table.index(k)});' for k in P.PLAIN]  # pairs_all.py と同じく、ゲートが出す線でも一度入れる（すぐ後の整定で上書きされる）
    for k, e in dict(EXPA_n=f'i ? ~{age[0].ge(a)} | FL(0) : 0', EXPB_n=f'i ? ~{age[1].ge(b)} | FL(1) : 0', EXPA=f'{age[0].ge(a)} & ~FL(0)', EXPB=f'{age[1].ge(b)} & ~FL(1)',
                     PREA=f'{age[2].ge(R.PRE)} & ~FL(2)', PREB=f'{age[3].ge(R.PRE)} & ~FL(3)', HOT='hot', HOT2='hot2', LOG='log').items():
        put.append(f'{name(k)} = {e};')
    tb = lambda k: f'T({table.index(k)})'
    record = ['const u we = N_WE_n;']
    if not short:
        record += [f'const u lw = ~(we | N_SEL_n) & on & {ninth.ge(9)}, pr = first ? {tb("pre")} : {tb("pre0")}, here = first ? {tb("at")} : 0;', ninth.step('on'),
                   'before |= lw & pr; after |= lw & ~pr;']
    for k, x in (('E', 'we'), ('W', '(we | N_SEL_n)')):
        c = m[k]
        record.append(f'{{ const u x = {x}, fall = prev{k} & ~x & on & begun;')
        if short:
            record += [c['f'].step('fall'), f'row{k} |= ~x & on;']
        else:
            record += [c['run'].step('~x & on', 'x & on'), f"long{k} |= {c['run'].ge(R.LONG + 1)};", c['f'].step('fall'), c['g'].step('fall & (past | here & K(1))'), f'at{k} |= here & ~x; late{k} |= fall & {tb("late")};']
        record.append(f'prev{k} = prev{k} & ~on | x & on; }}')
    record += ['lastlow = lastlow & ~on | ~we & on; begun |= on;'] + ([] if short else ['if (first) past |= here;'])
    nl = '\n'
    begin = f'begin = {tb("mid")};' if short else 'begin = i > at ? ONE : 0;'
    end = []
    if short:
        for j, k in enumerate('EW'):
            two = m[k]['f'].ge(2)
            end += [f'{{ const u some = out{k} | in{k}, two = {two};'] + [f'OUT({5 * j + q}) = ({e}) & ~bad & full;' for q, e in enumerate((f'~some', f'out{k}', f'two & ~out{k}', f'inside{k} & ~out{k} & ~two', f'some & ~out{k} & ~two & ~inside{k}'))] + ['}']
        end.append('OUT(10) = bad;')
    else:
        for j, k in enumerate('EW'):
            f, g = m[k]['f'], m[k]['g']
            end.append(f'OUT({j}) = (long{k} | K(0) & {f.ge(2)} | K(1) & {g.ge(1)} | K(3) & (at{k} | {g.ge(1)}) | K(2) & (at{k} | {g.ge(2)})) & ~bad;')
        end.append('OUT(2) = lateW & ~bad; OUT(3) = lastlow & ~bad; OUT(4) = bad; OUT(5) = K(4) & ~before & after & ~bad;')
    code = f'''
#ifdef __CUDACC__
#define FN static __forceinline__ __device__
#else
#define FN static inline
#endif
typedef unsigned {'int' if bits == 32 else 'long long'} u;
typedef unsigned int w32;
#define ONE (~(u)0)
#define BIT(x, k) ((u){'' if bits == 32 else '(long long)'}((int)((x) << (31 - (k))) >> 31))
#define FL(k) BIT(flags, k)
#define SW(k) FL(k)
#define T(k) tab[((k) * {'{ROWS}'} + i) * {'{W}'} + w]
#define K(k) kind[(k) * {'{W}'} + w]
#define OUT(k) out[(k) * (long long)stride + t]
#define S(x, k) (((x) & ~BIT(st[(k) >> 5], (k) & 31) | BIT(hi[(k) >> 5], (k) & 31)){' & ~(BIT(ls[(k) >> 5], (k) & 31) & begin) | BIT(lh[(k) >> 5], (k) & 31) & begin' if late else ''})
FN void run(const u *tab, const u *kind, const w32 *masks, u *out, const int stride, const int t, const int at, const int after_, const w32 power, const int width) {{
  const int w = t % {'{W}'}, lo = w * {bits};
  const u full = width >= lo + {bits} ? ONE : width <= lo ? 0 : ((u)1 << (width - lo)) - 1;  // 場面のある桁
  const w32 *mine = masks + (t / {'{W}'}) * {words * (4 if late else 2) + 1};
  const w32 flags = mine[0];
  w32 st[{words}], hi[{words}]{f', ls[{words}], lh[{words}]' if late else ''};
  for (int k = 0; k < {words}; k++) {{ st[k] = mine[1 + k]; hi[k] = mine[{1 + words} + k];{f' ls[k] = mine[{1 + 2 * words} + k]; lh[k] = mine[{1 + 3 * words} + k];' if late else ''} }}
  u begin = 0, {', '.join(f'{name(n)} = 0' for n in sorted((need | driven | set(inputs)) - {'VCC', 'GND'}))};
  {nl.join(f"{name(x['q'][0])} = {F(f'BIT(power, {i})', x['q'][1])}; {name(x['n'][0])} = {F(f'~BIT(power, {i})', x['n'][1])}; u was{i} = 0;" for i, x in enumerate(ffs))}
  {nl.join(c.init for c in (*age, high, low, age2, idle2, ninth, *(c for k in 'EW' for c in m[k].values())))}
  u hot = FL(5), hot2 = FL(7), log = 0, armed = ONE, bad = 0, lastlow = 0, begun = 0, past = 0, before = 0, after = 0;
  {' '.join(f'u prev{k} = 0, long{k} = 0, at{k} = 0, late{k} = 0, row{k} = 0, in{k} = 0, out{k} = 0, inside{k} = ONE;' for k in 'EW')}
  for (int i = 0; i < {'{ROWS}'}; i++) {{
    const u on = {tb('on')};
    if (i) {{ {' '.join(c.step(name(n), '~' + name(n)) for c, n in zip(age, chg))} }}
    armed &= ~{tb('drop')};
    log = {tb('logged')} & armed;
    // 段: 0 = 固着だけを先に入れる（途中からの固着で「先」）、1 = 出来事、2 = 固着を後から入れる（「後」）、3 = 時間の測定が変わったとき
    for (int stage = {'after_ ? 1 : 0' if late else '1'}; stage < 4; stage++) {{
      u more = ONE;
      const bool first = stage < 3;
      {f'if (stage == 0 || stage == 2) {{ if (stage == 2 && !after_) continue; {begin} }}' if late else 'if (stage == 2) continue;'}
      if (stage == 1) {{ {nl.join(put)} }}
      if (stage == 3) {{
        const u drive = N_DRIVE, sense = N_SENSE;
        {low.step('~drive', 'drive')}
        {high.step('drive', low.ge(R.OFF))}
        const u nxt = ({high.ge(R.LIMIT)} | hot & ~{low.ge(R.OFF)}) & ~FL(4) | FL(5);
        armed &= ~({tb('live')} & ~(N_PWR & N_READY & N_STOP));
        const u now = {tb('logged')} & armed;
        {idle2.step('~sense', 'sense')}
        {age2.step('sense', idle2.ge(R.OFF))}
        const u lim2 = ({age2.ge(R.LIMIT)} | hot2 & ~{idle2.ge(R.OFF)}) & ~FL(6) | FL(7);
        more = ((nxt ^ hot) | (now ^ log) | (lim2 ^ hot2)) & on;
        hot = nxt; hot2 = lim2;
        if (!more) break;
        {' '.join(f'{name(k)} = {e};' for k, e in (('HOT', 'hot'), ('HOT2', 'hot2'), ('LOG', 'now')))}
      }}
      u left = ONE;
      for (int q = 0; q < 60 && left; q++) {{
        {(nl + '        ').join(settle)}
        left = moved;
      }}
      bad |= left & on;
      if (stage == 0 || {'stage == 1 && after_' if late else '0'}) continue;
      {{ const u on_ = on; const u on = on_ & more;
        {(nl + '        ').join(record)}
      }}
    }}
    {' '.join(f'if (i >= 29 && i <= 31) {{ inside{k} &= row{k}; in{k} |= row{k}; }} else out{k} |= row{k}; row{k} = 0;' for k in 'EW') if short else ''}
  }}
  {(nl + '  ').join(end)}
}}
#ifdef __CUDACC__
extern "C" __global__ void go(const u *tab, const u *kind, const w32 *masks, u *out, const int stride, const int total, const int at, const int after, const int power, const int width) {{
  const int t = blockIdx.x * blockDim.x + threadIdx.x;
  if (t < total) run(tab, kind, masks, out, stride, t, at, after, (w32)power, width);
}}
#else
extern "C" void go(const u *tab, const u *kind, const w32 *masks, u *out, const int stride, const int from, const int to, const int at, const int after, const int power, const int width) {{
  for (int t = from; t < to; t++) run(tab, kind, masks, out, stride, t, at, after, (w32)power, width);
}}
#endif
'''
    return code, pin_no, words, table


def build(parts, a, b, short, late, bits):
    key = repr((parts, a, b, short, late, bits))
    if key not in BUILT:
        T, KIND, rows, W = P.SHORT if short else P.MAIN
        code, pin_no, words, table = source(parts, a, b, short, late, bits)
        code = code.replace('{ROWS}', str(rows)).replace('{W}', str(W * 64 // bits))
        t0 = time.time()
        if P.GPU:
            os.environ.setdefault('CUDA_HOME', str(Path(P.torch.__file__).parent))  # CUDA の開発用の一式が無い端末では、torch が NVRTC に渡す include の場所を作れずに止まる（この C は何も include しない）
            go = P.torch.cuda._compile_kernel(code, 'go')
            stack = P.torch.stack
        else:
            d = Path(tempfile.mkdtemp())
            (d / 'k.cpp').write_text(code, 'utf-8')
            subprocess.run(['g++', '-O2', '-march=native', '-shared', '-fPIC', '-w', '-o', d / 'k.so', d / 'k.cpp'], check=True)
            go, stack = ctypes.CDLL(str(d / 'k.so')).go, np.stack
        tab = stack([T[k] for k in table])
        kind = stack([KIND[k][0] for k in ('none', 'LINK', 'INIT', 'other', 'stop')])
        BUILT[key] = go, tab, kind, pin_no, words
        print(f'  （C を組む {time.time() - t0:.1f} 秒）', file=sys.stderr)
    return BUILT[key]


def simulate(parts, sets, a, b, late=None, after=False, at=None, bits=32):
    """pairs_all.py の simulate と同じ引数・同じ答え。"""
    short = bool(late) and at is None
    go, tab, kind, pin_no, words = build(parts, a, b, short, bool(late), bits)
    of = {p['ref']: p for p in parts}

    def code(fault, kw):
        """故障 1 つを (旗, 固着の足のビット, その値のビット) にする。"""
        flags, st, hi = 0, 0, 0
        if fault and 'ref' in fault:
            for pin in (R.outs(of[fault['ref']]) if fault.get('all') else [fault['pin']]) if fault['ref'] in of else ():
                k = pin_no.get((fault['ref'], pin))
                if k is None:
                    assert of[fault['ref']]['pins'][pin].startswith('NC'), (fault, pin)
                    continue
                st |= 1 << k
                hi |= fault['v'] << k
        else:
            for x in (kw or {'sw': fault['sw']}).items():
                flags |= 1 << FLAGS.index(x)
        cut = lambda v: [v >> 32 * k & 0xffffffff for k in range(words)]
        return [flags] + cut(st) + cut(hi)
    known, table = {}, [[0] * (1 + 2 * words)]

    def number(x, fault, kw):
        if id(x) not in known:
            known[id(x)] = len(table)
            table.append(code(fault, kw))
        return known[id(x)]
    deep = max(map(len, sets), default=0)
    no = np.zeros((len(sets), max(deep, 1)), np.int64)
    for i, st in enumerate(sets):
        for j, x in enumerate(st):
            no[i, j] = number(x, x[1], x[2])
    tail = [number(f, f, {}) for f in late] if late else []
    t = np.array(table, np.uint32)
    mask = t[no[:, 0]].copy()
    for j in range(1, no.shape[1]):  # 同じ足に 2 つ当たるときは先のほう
        x = t[no[:, j]]
        mask[:, 0] |= x[:, 0]
        mask[:, 1 + words:] |= x[:, 1 + words:] & ~mask[:, 1:1 + words]
        mask[:, 1:1 + words] |= x[:, 1:1 + words]
    if late:
        mask = np.concatenate([mask, t[tail][:, 1:]], 1)
    W = (P.SHORT if short else P.MAIN)[3]
    total, power = len(sets) * W * 64 // bits, sum(x << i for i, x in enumerate(R.POWER or []))
    keys = 11 if short else 6
    power -= (power >> 31) << 32
    rest = (-1 if at is None else at, int(after), power, len(P.TIMES) if short else 1 << 30)
    if P.GPU:
        out = P.torch.empty((keys, len(sets), W), dtype=P.torch.int64, device='cuda')
        go(grid=(-(-total // 256), 1, 1), block=(256, 1, 1), args=[tab, kind, P.torch.from_numpy(mask.view(np.int32)).cuda(), out, total, total, *rest])
        out = out.cpu().numpy()
    else:
        out = np.empty((keys, len(sets), W), np.int64)
        ptr = [ctypes.c_void_p(x.ctypes.data) for x in (tab, kind, mask, out)]
        cut = [total * k // CORES for k in range(CORES + 1)]  # C を呼ぶ間は Python の錠が外れるので、スレッドで芯の数だけ並べる（fork した子の中でも使える）
        with ThreadPoolExecutor(CORES) as pool:
            list(pool.map(lambda k: go(*ptr, total, cut[k], cut[k + 1], *rest), range(CORES)))
    if short:
        return {k: dict(zip(CASES, out[5 * j:5 * j + 5])) for j, k in enumerate(('WE_n', 'WR_n'))} | {'整定しない': out[10]}
    return dict(zip(('D146', 'D152', '遅い', '最後にL', '整定しない', P.FIRST), out))


def same(m, count):
    """標本の組で、pairs_all.py の simulate（1 演算ずつ）と 1 ビットずつ比べる。場面のまま・途中からの固着（先・後・台本の行を決めたもの）・電源を入れた直後の状態を変えたもの。"""
    parts, lim = R.chips(m), P.limits(m)
    ev, late, pick = R.every(parts), P.mids(parts), np.random.default_rng(1227)
    pairs = [(i, j) for i, j in combinations(range(len(ev)), 2) if not P.clash(parts, ev[i], ev[j])]
    some = [pairs[k] for k in pick.choice(len(pairs), min(count, len(pairs)), replace=False)]
    sets = [[]] + [[x] for x in ev] + [[ev[i], ev[j]] for i, j in some]
    ones = [(x, y) for x, y in ((ev[pick.integers(len(ev))], late[pick.integers(len(late))]) for _ in range(count)) if not P.clash(parts, x, y)]
    n = 2 * sum(p['part'] == '74x74' for p in parts)
    jobs = [('675 場面', sets, {}, None), ('675 場面、電源を入れた直後がばらばら', sets, {}, pick.integers(0, 2, n).tolist())]
    jobs += [(f'途中からの固着、{w}', [[x] for x, _ in ones], dict(late=[y[1] for _, y in ones], **k), None) for w, k in (('先', {}), ('後', dict(after=True)), ('台本の 9 行目から', dict(at=9)), ('台本の 29 行目から', dict(at=29)))]
    diff = 0
    for what, s, kw, power in jobs:
        R.POWER = power
        simulate(parts, s[:1], *lim, **{k: v[:1] if k == 'late' else v for k, v in kw.items()})  # 組む時間を除く
        t0 = time.time()
        new = simulate(parts, s, *lim, **kw)
        t1 = time.time()
        old = OLD(parts, s, *lim, **kw)
        t2 = time.time()
        flat = lambda r: {(k, q): x for k, v in r.items() for q, x in (v.items() if isinstance(v, dict) else [('', v)])}
        new, old = flat(new), flat(old)
        assert new.keys() <= old.keys() and (kw.get('late') and 'at' not in kw or new.keys() == old.keys())  # 正常な 1 取引を使うときの D146・D152 は、どこも使わないので出さない
        bad = {k: int(P.pop(np.ascontiguousarray(new[k] ^ old[k])).sum()) for k in new}
        diff += sum(bad.values())
        hit = {' '.join(x for x in k if x): int(P.pop(np.ascontiguousarray(old[k])).sum()) for k in new}
        print(f"{m} {what}: {len(s)} 組、違うビット {sum(bad.values())} {({k: v for k, v in bad.items() if v}) or ''}、{t1 - t0:.2f} 秒（pairs_all.py は {t2 - t1:.1f} 秒）、立ったビット {hit}", flush=True)
    R.POWER = None
    return diff


if __name__ == '__main__':
    if sys.argv[1] == 'same':
        sys.exit(same(sys.argv[2], int(sys.argv[3])) > 0)
    P.simulate = simulate
    file = Path(P.__file__).read_text('utf-8')
    exec(compile(file[file.index("if __name__ == '__main__':"):], P.__file__, 'exec'), dict(vars(P), __name__='__main__'))
