"""機械から語を送り込む口（16-D17）を、8 のローダの配線（../2026-12-23_loader/card.json）に重ねて動かす。論理と順番だけ。電圧・絶縁・書込みの保護は入っていない。審査待ち。
使い方: python -B port.py [flow] [human] [cut] [stuck] [time] [lamp] [alias]   引数なしなら全部。8 の card.json は書き換えない。
重ねるもの: U38 = 74x174（受けた符号 5 本と合図 1 本を、走査の周の終わりに取り込む）、U39 = 74x688（走査の位置と符号、合図と受付の印を比べる）、U40 = 74x157（キーか機械かの切替）、
U41 = 74x74（1 打を受け付けるたびに反転する印 TGL と、それを周の終わりに写した返事 ACK）、U30 の空き（受付の合図）。送る側は「符号を置く → REQ を反転 → ACK が REQ と同じになるまで待つ → LOCK が L になるまで待つ」。"""
import copy, json, random, sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent/'2026-12-23_loader'))
import sim_loader
from sim_loader import Sim
BASE = copy.deepcopy(sim_loader.CARD); MS = 1_000_000; SCAN = 256/32768*1e9; AS, WI, RI = 16, 17, 18; OLD = 0x2F00

def wire(form):
    """form = sel: 157 でキーか機械かを選ぶ。and: 74x08 で両方を並べる（どちらを押しても受ける）"""
    c = copy.deepcopy(BASE); u = {x['ref']: x['pins'] for x in c['components'] if 'part' in x}
    assert u['U5']['7'] == 'HIT_n' and (u['U30']['11'], u['U30']['12'], u['U30']['13']) == ('NC', 'GND', 'GND')
    u['U5']['7'] = 'HITK_n'; u['U30'].update({'11': 'TAKE_n', '12': 'PH1_n', '13': 'ACC_n'})
    add = lambda ref, part, w: c['components'].append(dict(ref=ref, part=part, pins={str(i): n for i, n in enumerate(w.split(), 1)}))
    add('U38', '74x174', 'PEN Q0 PK0 PK1 Q1 PK2 Q2 GND UPD Q3 PK3 Q4 PK4 PREQ QREQ VCC')
    add('U39', '74x688', 'PEN_n S0 Q0 S1 Q1 S2 Q2 S3 Q3 GND S4 Q4 QREQ TGL_n VCC VCC VCC VCC PHIT_n VCC')
    add('U40', '74x157', 'PEN HITK_n PHIT_n HIT_n GND GND NC GND NC GND GND NC GND GND GND VCC') if form == 'sel' else add('U40', '74x08', 'HITK_n PHIT_n HIT_n GND GND NC GND NC GND GND NC GND GND VCC')
    add('U41', '74x74', 'PEN TGL_n TAKE_n VCC TGL TGL_n GND NC ACK VCC UPD TGL PEN VCC')
    return c
PORT = ['PK0', 'PK1', 'PK2', 'PK3', 'PK4', 'PREQ', 'PEN', 'PEN_n', 'Q0', 'Q1', 'Q2', 'Q3', 'Q4', 'QREQ', 'PHIT_n', 'HITK_n', 'HIT_n', 'TAKE_n', 'TGL', 'TGL_n', 'ACK']
BACK = ['ACK', 'LOCK', 'EQW_n', 'WRM']                                                             # 送る側へ返す 4 本

class Stop(Exception): pass
class Sender:
    """送る側。slow = 応答の遅れの上限 ns"""
    chk = True
    def __init__(m, seed, form='sel', slow=200_000):
        sim_loader.CARD = wire(form); m.s = s = Sim(seed, lambda a: OLD); m.r = random.Random(seed); m.slow, m.req, m.n, m.ev, m.gap, m.lie = slow, 0, 0, [], [], {}
        for i in range(5): s.put(f'PK{i}', 1, 'far')
        s.put('PREQ', 0, 'far'); m.enable(0); m.enable(1); s.switch(write=True)
    def enable(m, x): m.s.put('PEN', x, 'ext'); m.s.put('PEN_n', 1 - x, 'ext'); m.s.go(9*MS)
    def see(m, net): return m.lie.get(net, m.s.v[net])
    def run(m, d):
        """時間を進める。予定の割り込み（人の操作など）があれば、その時刻に入れる"""
        end = m.s.t + d
        while m.ev and m.ev[0][0] <= end: at, f = m.ev.pop(0); m.s.go(max(0, at - m.s.t)); f()
        m.s.go(max(0, end - m.s.t))
    def wait(m, ok, limit, why):
        end = m.s.t + limit
        while not ok():
            if m.s.t > end: raise Stop(why)
            m.run(100_000)
        m.run(m.r.randint(1000, m.slow))
    def key(m, k):
        for i in m.r.sample(range(5), 5): m.s.put(f'PK{i}', k >> i & 1, 'far'); m.run(m.r.randint(0, 2000))
        m.run(20_000); m.req ^= 1; t = m.s.t; m.s.put('PREQ', m.req, 'far')
        m.wait(lambda: m.see('ACK') == m.req, 60*MS, 'ACK'); m.n += 1; m.wait(lambda: not m.see('LOCK'), 200*MS, 'LOCK'); m.gap.append((k, m.s.t - t))
    def word(m, x): [m.key(x >> i & 15) for i in (12, 8, 4, 0)]
    def load(m, a, words):
        """書く回と、READ に切り替えて全語を読み直す回。合わなければ止まる。読み直しの初めに、符号の線を 1 本ずつ変えた語を 4 つ送り、4 つとも「不一致」が返ることを確かめる（CHK）"""
        if not m.see('WRM'): raise Stop('WRM')
        m.word(a); m.key(AS)
        for x in words: m.word(x); m.key(WI)
        m.s.switch(write=False)
        if m.see('WRM'): raise Stop('WRM')
        m.word(a); m.key(AS)
        for d in (0x1111, 0x2222, 0x4444, 0x8888) if m.chk else ():
            m.word(words[0] ^ d)
            if not m.see('EQW_n'): raise Stop('CHK')
        for x in words:
            m.word(x)
            if m.see('EQW_n'): raise Stop('EQ')
            m.key(RI)
def verdict(m, a, words, stop):
    s = m.s; s.go(200*MS); got = {i: s.word(i) for i in range(1, 256)}; want = {a + i: x for i, x in enumerate(words)}
    right = all(got[i] == want.get(i, OLD) for i in got); wrong = [i for i in got if got[i] not in (OLD, want.get(i, OLD))]
    return ('最後まで。' if not stop else f'止まった（{stop}）。') + ('正しい' if right else '違う語が残る' if wrong else '書けた所まで正しい')
def go(m, a, words):
    try: m.load(a, words); return ''
    except Stop as e: return str(e)

def flow(job):
    seed, slow = job; m = Sender(seed, slow=slow); words = [m.r.randrange(65536) for _ in range(6)]; a = m.r.randrange(1, 240); t = m.s.t; stop = go(m, a, words); dt = m.s.t - t
    return verdict(m, a, words, stop), m.n, dt, min(g for _, g in m.gap), m.s.setup, m.s.hold, max(g for k, g in m.gap if k == WI)
def human(job):
    """送っている途中で、人がキーを 3 回押す"""
    seed, form = job; m = Sender(seed, form); s = m.s; words = [m.r.randrange(65536) for _ in range(3)]; t = s.t + 10*MS
    for _ in range(3):
        k = m.r.randrange(20); m.ev += [(t, lambda k=k: s.set_keys({k})), (t + m.r.randint(20, 80)*MS, lambda: s.set_keys(set()))]; t += m.r.randint(150, 500)*MS
    return form, verdict(m, 0x40, words, go(m, 0x40, words))
def cut(job):
    """途中で 1 回だけ、RUN を要求する・READ に替える・口の切替を切る・線が抜ける（符号は引上げで 31、合図は L か H に落ちる。線ごとに 0〜3 us ずれる）"""
    seed, what = job; m = Sender(seed); s = m.s; words = [m.r.randrange(65536) for _ in range(3)]; at = s.t + m.r.randint(1, 900)*MS + m.r.randrange(MS)
    def drop(x):
        for n in m.r.sample(PORT[:6], 6): s.put(n, None, 'far'); s.put(n, x if n == 'PREQ' else 1, 'open'); s.go(m.r.randint(0, 600))
        m.lie = dict(m.lie, ACK=1, LOCK=1, EQW_n=1, WRM=1)                                       # 返りの線も抜け、送る側は H と読む
    f = {'RUN': lambda: s.put('RUN_K', 0, 'ext'), 'READ': lambda: s.switch(write=False), '口を切る': lambda: (s.put('PEN', 0, 'ext'), s.put('PEN_n', 1, 'ext')), '抜け L': lambda: drop(0), '抜け H': lambda: drop(1)}[what]
    m.ev = [(at, f)]; stop = go(m, 0x40, words); return what, verdict(m, 0x40, words, stop) + ('' if not s.bad else '。**書込みと実行が重なった**')
def stuck(job):
    net, x, at, far, chk = job; m = Sender(7); m.chk = chk; s = m.s; words = [0xA55A, 0x1234, 0xF00F]
    hit = (lambda: m.lie.__setitem__(net, x)) if far else (lambda: s.fault(net, x))
    if at is None: hit()
    else: m.ev = [(s.t + at, hit)]
    return verdict(m, 0x40, words, go(m, 0x40, words)), f"{net}{'（返り）' if far else ''}={x}"

def times():
    """1 打 3 周。WI は、書込みと照合が終わるまでの 11 周が足されて 14 周（flow の回で見た値。応答が 0.2 ms 以内のとき）"""
    ms = SCAN/1e6; print(f'\n## 時間。1 周 {ms:.4f} ms、1 打 3 周、WI だけ 14 周')
    for w in (256, 1048, 4096, 16384):
        a, b = ((5 + 5*w)*3 + 11*w)*ms/6e4, (5 + 16 + 5*w)*3*ms/6e4; print(f'{w:,} 語: 書く回 {a:.1f} 分、全語の読み直し {b:.1f} 分、合わせて {a+b:.1f} 分。語ごとに 1 周で渡す速い口なら {w*(1 + 11 + 1)*ms/6e4:.1f} 分、人が 1 秒に 2 個打つと書く回だけで {w*5/2/3600:.2f} 時間')

def lamp():
    """口で続けて送る間、「処理中」（LOCK）が立っている時間と戻っている時間。8 で灯を延ばす回路の案（終わってから 0.58〜6.45 秒。../2026-12-27_write_lamp）を当てる。30 分ごとの区切りも出す"""
    m = Sender(3); m.word(0x40); m.key(AS); m.s.watch.add('LOCK'); m.s.log.clear()
    for x in (0x1234, 0xA55A, 0xF00F, 0x0001): m.word(x); m.key(WI)
    t = [x[0]/1e9 for x in m.s.log if x[1] == 'LOCK']; d = [b - a for a, b in zip(t, t[1:])]; on, off = d[::2], d[1::2]; assert len(t) == 8
    print(f'\n## 灯。続けて送る 4 語: 「処理中」が立つ {min(on)*1e3:.1f}〜{max(on)*1e3:.1f} ms、次に立つまで {min(off)*1e3:.1f}〜{max(off)*1e3:.1f} ms'); ms, n = SCAN/1e9, 16384
    for x in (.5, .58, 6.45): w = max(on) + x; print(f'灯が終わりから {x} 秒残る: {"つきっぱなし" if x > max(off) else "語ごとに消える"}。消えるのを待って次を書くと 1 語 {w:.2f} 秒、{n:,} 語の書く回は {n*w/3600:.1f} 時間')
    print(f'30 分で送れる語: 書く回だけ {int(1800/(26*ms)):,}、書く回と読み直し {int(1800/(41*ms)):,}')

def alias():
    """ローダの側の番地の線 1 本（15 本のどれか）が L か H に外れ、書く瞬間の比較も見落とすとき、終わりの全語の読み直しで分かるか。読み直しも同じ線を通る。CPU は別の線から読む。前の中身は別のプログラム"""
    r = random.Random(16); size = 1 << 15; print('\n## 番地の線 1 本の外れと、終わりの全語の読み直し（線 15 本 × L・H。前の中身は乱数）')
    for n in (256, 1048, 4096, 16384):
        for mark in (False, True):
            c, who = Counter(), set()
            for b in range(15):
                for x in (0, 1):
                    for when in ('いつも', '途中から', '書く間だけ'):
                        mem = [r.randrange(65536) for _ in range(size)]; w = {a: r.randrange(65536) for a in range(n)}
                        if mark: w |= {1 << k: w[0] ^ 0xFFFF ^ k for k in range(15) if 1 << k >= n}   # 語の列より上の、2 の累乗の番地に目印
                        bad = lambda a: a & ~(1 << b) | x << b; k0 = r.randrange(1, n) if when == '途中から' else 0
                        for i, (a, v) in enumerate(w.items()): mem[bad(a) if i >= k0 else a] = v
                        seen = any(mem[a if when == '書く間だけ' else bad(a)] != v for a, v in w.items()); hurt = any(mem[a] != w[a] for a in range(n))
                        c['分かる' if seen else '分からない' if hurt else '害なし'] += 1
                        if hurt and not seen: who.add(f'{when} A{b}={"LH"[x]}')
            print(f'{n:,} 語{"、目印 " + str(len(w) - n) + " 語" if mark else ""}: {dict(c)}{"　" + " ".join(sorted(who)) if who else ""}'); assert not (mark and who)

if __name__ == '__main__':
    do = sys.argv[1:] or ['flow', 'human', 'cut', 'stuck', 'time', 'lamp', 'alias']; bad = 0
    with Pool(4) as p:
        if 'flow' in do:
            for slow in (200_000, 5*MS, 20*MS):
                g = p.map(flow, [(i, slow) for i in range(1, 9)]); c = Counter(x[0] for x in g); bad += c.total() - c['最後まで。正しい']
                print(f'送る側の応答 {slow/MS:g} ms 以内: {dict(c)}。{sum(x[1] for x in g)} 打、いちばん短い 1 打 {min(x[3] for x in g)/MS:.2f} ms、WI は最長 {max(x[6] for x in g)/SCAN:.2f} 周、平均 {sum(x[2] for x in g)/sum(x[1] for x in g)/MS:.2f} ms（書込みの待ちを含む）。FF の前後の余り {min(x[4] for x in g)}・{min(x[5] for x in g)} ns')
        if 'human' in do:
            g = Counter(p.map(human, [(i, f) for f in ('sel', 'and') for i in range(1, 25)])); print('\n## 送っている途中で人がキーを押す'); [print(f'{f}: {v} {n}') for (f, v), n in sorted(g.items())]
            bad += sum(n for (f, v), n in g.items() if f == 'sel' and v != '最後まで。正しい')
        if 'cut' in do:
            g = Counter(p.map(cut, [(i, w) for w in ('RUN', 'READ', '口を切る', '抜け L', '抜け H') for i in range(1, 25)], chunksize=2)); print('\n## 途中で止める'); [print(f'{f}: {v} {n}') for (f, v), n in sorted(g.items())]
        if 'stuck' in do:
            r = random.Random(1); jobs = [(n, x, at, 0) for n in PORT for x in (0, 1) for at in (None, r.randint(50, 900)*MS)] + [(n, x, at, 1) for n in BACK for x in (0, 1) for at in (None, r.randint(50, 900)*MS)]
            for chk in (False, True):
                g = {}; [g.setdefault(v, []).append(k) for v, k in p.map(stuck, [j + (chk,) for j in jobs], chunksize=2)]; print(f'\n## 線 1 本の固着 {len(jobs)} 通り。わざと違えた 4 語を{"送る" if chk else "送らない"}'); [print(f'{v}: {len(k)}　{" ".join(k)}') for v, k in sorted(g.items())]
                bad += chk*len(g.get('最後まで。違う語が残る', []))
    if 'time' in do: times()
    if 'lamp' in do: lamp()
    if 'alias' in do: alias()
    raise SystemExit(bool(bad))
