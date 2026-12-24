"""書込み保護の最終段（比較用の形 slot＋期限、INIT 案）を、別の書き方の模型で数え直す。

設計側（Codex）の 2026-12-24 04:00 の指摘「RX（74x132）の出力が全部 H に固着し、両方の時計も止まると、
選択は外れても WE_n が L のまま残る場面が 675 のうち 6 ある。OPEN のゲートを別の IC（DA）へ移すと 0 になる」の独立の照合。
机上の模型で、実物は測っていない。採用・合格の判定ではない（審査待ち）。

- 回路の結線は parts.json（check_select.mjs の `series seen gate stopmem slot wait parts` が出す 26 個）に、
  設計側の start.mjs（設計枝 0f19ea8）の INIT 案と同じ IC を足したもの。結線はこのファイルの ADD に書き写した。
- 模型は 7400SeriesEmulator を使わない。7474 は「立上りで D を取る・CLR と PRE は非同期」の動作の模型（設計側は NAND 6 個の模型）。
- 台本（HEAD・STEPS・AGAIN・675 場面）、時間の測定（HOT・HOT2・開始待ちの期限）、異常の記憶 armed の数え方は
  check_fault.mjs・select_compare.mjs・start.mjs を読んで、同じ決まりを書き直した。

使い方: python3 -B recheck.py [quick]　／　python3 -B recheck.py sweep（故障 1 つずつの全部。4 並列で約 30 分）
　　　　python3 -B recheck.py midway（途中からの固着。約 3 分）　／　python3 -B recheck.py control（対照）　／　python3 -B recheck.py inside（DA・DB の出力ごとの組み合わせ。4 並列で約 3 分）
"""
import json
import sys
from itertools import product
from pathlib import Path

HERE = Path(__file__).parent
BASE = json.loads((HERE / 'parts.json').read_text('utf-8'))
ADD = [  # start.mjs の INIT 案（mode が track → mixed → log → init と重なった最後の形）
    ('DA', '74x132', 'INIT_n T2A_n NA NA VCC CHGA GND NC GND GND ENA_n SLOTA OKA VCC'),
    ('DB', '74x132', 'INIT_n T2B_n NB NB VCC CHGB GND NC GND GND ENB_n SLOTB OKB VCC'),
    ('LA', '74x74', 'EXPA_n VCC RECOVER VCC OKA NC GND NC NC VCC GND GND GND VCC'),
    ('LB', '74x74', 'EXPB_n VCC RECOVER VCC OKB NC GND NC PR0 VCC TICK PRM INIT_n VCC'),
    ('AND1', '74x11', 'SLOTA OKA OKA OKB VCC BOTH GND NC GND GND GND ENA VCC VCC'),
    ('DB1', '74x74', 'INIT_n PR0 TICK VCC PR1 NC GND NC PR2 VCC TICK PR1 INIT_n VCC'),
    ('DB2', '74x74', 'INIT_n PR2 TICK VCC PR3 NC GND NC PR4 VCC TICK PR3 INIT_n VCC'),
    ('DB0', '74x74', 'INIT_n VCC TICK VCC PRM NC GND NC NC VCC GND GND GND VCC'),
]
REWIRE = [('SA1', 10, 'EXPA_n', 'VCC'), ('SB1', 10, 'EXPB_n', 'VCC'), ('U7', 13, 'SLOTA', 'ENA'), ('X2', 13, 'SLOTB_n', 'ENB_n'), ('SB1', 2, 'TRACK', 'PR4')]
# OPEN を作るゲートの置き場所。rx = いまの形（RX.11）、da = 設計側の分離案（DA.11）
MOVES = {'rx': [], 'da': [('RX', 12, 'OPEN_n', 'GND'), ('RX', 13, 'VCC', 'GND'), ('RX', 11, 'OPEN', 'NC'), ('DA', 12, 'SLOTA', 'OPEN_n'), ('DA', 13, 'OKA', 'VCC'), ('DA', 11, 'ENA_n', 'OPEN')]}
UNITS = {'74x11': [(1, 2, 13, 12), (3, 4, 5, 6), (9, 10, 11, 8)]}
TWO = [(1, 2, 3), (4, 5, 6), (9, 10, 8), (12, 13, 11)]
FF = [(1, 2, 3, 4, 5, 6), (13, 12, 11, 10, 9, 8)]


def chips(m):
    c = {p['ref']: dict(ref=p['ref'], part=p['part'], pins={int(k): v for k, v in p['pins'].items()}) for p in BASE}
    if m in ('wait', 'waitg', 'waiti', 'waitx'):  # 回路の担当の check_select.mjs の wait sep join の形（INIT 案の IC 8 個は無し。DA は OPEN の反転だけ。DA.8・DB.8 は期限の入力に置き換え）
        c['RX']['pins'].update({12: 'GND', 13: 'GND', 11: 'NC'})
        c['DA'] = dict(ref='DA', part='74x132', pins=dict(enumerate('VCC VCC NC VCC VCC NC GND NC VCC VCC OPEN OPEN_n VCC VCC'.split(), 1)))
        if m != 'wait':  # 期限のシュミットの反転（DA.8・DB.8）まで結線に書いた形。EXPA・EXPB は RC の端子（切れると H）
            c['DA']['pins'].update({9: 'EXPA', 10: 'EXPA', 8: 'EXPA_n'})
            c['DB'] = dict(ref='DB', part='74x132', pins=dict(enumerate('VCC VCC NC VCC VCC NC GND EXPB_n EXPB EXPB NC VCC VCC VCC'.split(), 1)))
        if m in ('waiti', 'waitx'):  # INIT_n からの期限が切れたら LATE を立てて異常を残す。書込み中（WA_n = L）は待つ。A の RC は WAITA = INIT_n AND SEEN_n で充電する（書けたら放電。RC の出力と SEEN_n を後で合わせる形だと、次の語の INIT_n↓で SEEN_n が先に H へ戻り、正常な後でも印が立つ）
            c['Z1']['pins'][8] = 'SEEN_n'
            c['W3']['pins'][4] = 'LOST_n'
        if m == 'waiti':  # 開始待ちの期限そのものを、許可からでなく INIT_n から数える。異常の印は同じ期限から作る
            c['DA']['pins'].update({1: 'INIT_n', 2: 'SEEN_n', 3: 'WAITA_n', 4: 'WAITA_n', 5: 'WAITA_n', 6: 'WAITA'})
            c['DB']['pins'].update({1: 'EXPA', 2: 'WA_n', 3: 'LOST_n'})
            c['DA']['charge'] = ('WAITA', 'INIT_n')
        if m == 'waitx':  # 許可からの期限はそのままで、INIT_n からの期限（PRE 行）を経路ごとに別の RC で足す。A は異常の印、B は B1 の「許可は済んだ」を立てて PASS2 を止める
            # A の期限と印は全部 DB、B の期限は全部 DA に置く。1 個の IC の出力が全部固着しても、もう片方の経路の期限が残る（DA には OPEN の反転も同居する）
            c['DA']['pins'].update({4: 'PREB', 5: 'PREB', 6: 'PREB_n', 8: 'EXPB_n', 9: 'EXPB', 10: 'EXPB'})
            c['DB']['pins'].update({1: 'INIT_n', 2: 'SEEN_n', 3: 'WAITA_n', 4: 'WAITA_n', 5: 'WAITA_n', 6: 'WAITA', 8: 'EXPA_n', 9: 'EXPA', 10: 'EXPA', 11: 'LOST_n', 12: 'PREA', 13: 'WA_n'})
            c['B1']['pins'][10] = 'PREB_n'
        return list(c.values())
    for ref, part, nets in ADD:
        c[ref] = dict(ref=ref, part=part, pins=dict(enumerate(nets.split(), 1)))
    for ref, pin, old, new in REWIRE + MOVES[m]:
        assert c[ref]['pins'][pin] == old, (ref, pin, c[ref]['pins'][pin])
        c[ref]['pins'][pin] = new
    return list(c.values())


def outs(p):
    return [5, 6, 9, 8] if p['part'] == '74x74' else [u[-1] for u in UNITS.get(p['part'], TWO)]


class Unsettled(Exception):
    pass


POWER = None  # 電源を入れた直後の 74x74 の Q（回路に出てくる順の 0・1 の並び）。None は全部 0


class Circuit:
    """fault: ref・pin（足 1 本）か ref・all（出力の全部）を v に固着。ref・pins={足: 値} は出力ごとに別の値。sw: 直列のスイッチの開放と短絡。
    故障のリストを渡すと重ねる（同じ足に 2 つ当たるときは先のほう）。"""

    def __init__(self, parts, fault=None):
        fs = fault if isinstance(fault, list) else [fault or {}]
        self.gates, self.ffs, self.const = [], [], {}
        hit = lambda p, pin: next((f for f in fs if f.get('ref') == p['ref'] and (f.get('pin') == pin or pin in f.get('pins', ()) or (f.get('all') and pin in outs(p)))), None)
        val = lambda f, pin: f['pins'][pin] if 'pins' in f else f['v']
        late = lambda f, net, to: self.gates.append(('or', [net, 'KN'], to) if f['v'] else ('and', [net, 'K'], to)) or to
        for p in parts:
            def src(pin):
                f = hit(p, pin)
                if not f:
                    return p['pins'][pin]
                return late(f, p['pins'][pin], f"{p['ref']}.late{pin}") if f.get('late') else 'VCC' if val(f, pin) else 'GND'

            def dst(pin):
                net = p['pins'][pin]
                if net.startswith('NC'):
                    return p['ref'] + '.nc' + str(pin)
                f = hit(p, pin)
                if f:
                    cut = p['ref'] + '.cut' + str(pin)
                    if f.get('late'):
                        late(f, cut, net)
                    else:
                        self.const[net] = val(f, pin)
                    return cut
                return net
            if p['part'] == '74x74':
                for c, d, k, s, q, n in FF:
                    self.ffs.append(dict(clr=src(c), d=src(d), clk=src(k), pre=src(s), q=dst(q), n=dst(n), was=0))
            else:
                for u in UNITS.get(p['part'], TWO):
                    self.gates.append(({'74x11': 'and', '74x32': 'or', '74x132': 'nand'}[p['part']], [src(i) for i in u[:-1]], dst(u[-1])))
        sw = [f['sw'] for f in fs if 'sw' in f]
        a = 'GND' if 'openA' in sw else 'VCC' if 'shortA' in sw else 'PULSE'
        b = 'GND' if 'openB' in sw else 'VCC' if 'shortB' in sw else 'OPEN'
        self.gates += [('nand', [a, b], 'WE_n'), ('and', ['A', 'B'], 'AB_MON'), ('and', ['AB_MON', 'PF_n'], 'PWR')]
        self.v = {'VCC': 1, 'GND': 0, 'K': 1, 'KN': 0}
        for g in self.gates:
            for n in g[1] + [g[2]]:
                self.v.setdefault(n, 0)
        for x, up in zip(self.ffs, POWER or [0] * len(self.ffs)):
            for n in (x['clr'], x['d'], x['clk'], x['pre']):
                self.v.setdefault(n, 0)
            self.v[x['q']], self.v[x['n']] = up, 1 - up
        self.v.update(self.const)

    def settle(self, changes):
        v = self.v
        v.update(changes)
        v.update(self.const)
        for _ in range(60):
            for _ in range(200):
                moved = False
                for kind, ins, y in self.gates:
                    if y in self.const:
                        continue
                    r = all(v[i] for i in ins) if kind != 'or' else any(v[i] for i in ins)
                    r = int(not r) if kind == 'nand' else int(r)
                    if v[y] != r:
                        v[y] = r
                        moved = True
                if not moved:
                    break
            else:
                raise Unsettled()
            new = []
            for x in self.ffs:
                clr, pre, clk = v[x['clr']], v[x['pre']], v[x['clk']]
                q = (1, 1) if not clr and not pre else (0, 1) if not clr else (1, 0) if not pre else (v[x['d']], 1 - v[x['d']]) if clk and not x['was'] else None
                new.append((x, clk, q))
            moved = False
            for x, clk, q in new:
                x['was'] = clk
                if q:
                    for net, val in ((x['q'], q[0]), (x['n'], q[1])):
                        if net not in self.const and v[net] != val:
                            v[net] = val
                            moved = True
            if not moved:
                return v
        raise Unsettled()


INPUTS = ['HOT2', 'INIT0_n', 'INIT_n', 'A', 'B', 'PF_n', 'STOP', 'FIX', 'Z', 'LOG', 'GRANT', 'TICK', 'WATCH', 'PREARM', 'PROBE', 'TRACK', 'FIRE', 'LOE_n', 'PWE_n', 'HOT', 'EXPA_n', 'EXPB_n', 'RECOVER', 'EXPA', 'EXPB', 'PREA', 'PREB']
LIMIT, OFF, LONG, IDLE, WAIT, PRE = 9, 3, 44, 60, 36, 36
DRAIN = 0  # 期限の RC が、充電をやめてから L へ戻るまでに余分にかかる行数（2 語続ける試験だけが変える）
HEAD = [{'INIT0_n': 1}, {'A': 1, 'B': 1, 'PF_n': 1}, {'GRANT': 1, 'TICK': 1, 'RECOVER': 1}, {'GRANT': 0, 'TICK': 0, 'RECOVER': 0}, {'PREARM': 1}, {'PREARM': 0}]
STEPS = [{'INIT_n': 1}, {'LOGGED': 1}, {'GRANT': 1}, {'GRANT': 0}, {'PROBE': 1}, {'PWE_n': 0}, {'TRACK': 1}, {'FIRE': 1}, {}, {}, {}, {'FIRE': 0}, {'TRACK': 0}, {'PROBE': 0}, {'PWE_n': 1}]
AGAIN = [{'LOGGED': 0}, {'LOGGED': 1}, {'GRANT': 1}, {'GRANT': 0}, {'PROBE': 1}, {'PWE_n': 0}, {'TRACK': 1}, {'FIRE': 1}, {}, {}, {}]


def script(cut=-1, half=0, event=(), stop=None, resume=True, **_):
    out = list(HEAD)
    for i, s in enumerate(STEPS + AGAIN):
        out.append(s)
        for h, c in enumerate(([], [{'TICK': 1}], [{'TICK': 0}])):
            out += c
            if i == cut and h == half:
                out += ([{'FREEZE': True}] if stop == 'both' else []) + list(event) + ([{}] * IDLE if stop else [])
                if not resume:
                    return out
                out += [{'FREEZE': False}] if stop == 'both' else []
    return out


WHERE = [dict(cut=c, half=h) for c in range(len(STEPS)) for h in range(3)]
SCENES = {
    '離脱': [dict(w, event=e, down='LINK') for w in WHERE for e in ([{'LINK': 0}, {'LINK': 1}], [{'LINK': 0}])],
    'TICKの停止': [dict(w, stop='tick') for w in WHERE],
    '両方の停止': [dict(w, stop='both') for w in WHERE],
    '離脱と停止': [dict(w, event=[{'LINK': 0}, {'LINK': 1}], stop='both', down='LINK') for w in WHERE],
    '電源': [dict(w, event=e, down=n) for n in 'A B PF_n'.split() for w in WHERE for e in ([{n: 0}, {}, {n: 1}], [{n: 0}])],
    '電源と停止': [dict(w, event=[{n: 0}], stop='both', down=n) for w in WHERE for n in ('A', 'PF_n')],
    '停止信号と初期化': [dict(w, event=[{n: 0}, {}, {n: 1}], down=n) for n in ('STOP', 'INIT_n') for w in WHERE],
}
ALL = [s for l in SCENES.values() for s in l]
assert len(ALL) == 675


def charge(parts):
    """期限の RC を充電する線（A・B の開始待ち、waitx の A・B の INIT からの期限）。INIT 案は CHGA・CHGB、wait・waitg・waitx は許可（TOKEN・PASS2）、waiti は INIT から。"""
    nets = {n for p in parts for n in p['pins'].values()}
    wait = next((p['charge'] for p in parts if 'charge' in p), ('CHGA', 'CHGB') if 'CHGA' in nets else ('TOKEN', 'PASS2'))
    return (*wait, 'WAITA' if 'WAITA' in nets else 'INIT_n', 'INIT_n')


def run(events, parts, fault=None, rc='ok', rc2='ok', a=WAIT, b=WAIT, pa=None, pb=None, after=False):
    """1 行 = 台本の出来事 1 つ（時間の測定が変わったら 1 行足す）。返すのは行ごとの値と、台本の何行目か（index）。"""
    c, chg = Circuit(parts, fault), charge(parts)
    pa, pb = pa or PRE, pb or PRE
    cur = dict.fromkeys(INPUTS, 0) | dict(STOP=1, FIX=1, Z=1, LOE_n=1, PWE_n=1)
    st = dict(logged=0, LINK=1, armed=1, frozen=False, live=False)
    high = low = w = watch = age2 = idle2 = 0
    age, exp, idle = [0] * 4, [0] * 4, [0] * 4  # 期限の RC 4 つ（A・B・PREA・PREB）: 充電の行数、切れているか、放電の行数
    hot, hot2 = int(rc == 'high'), int(rc2 == 'high')
    seen = {}
    rows = []

    def step(ch, index):
        nonlocal seen
        cur.update(ch)
        if after and 'K' in ch:  # 固着の始まりを、同じ行の出来事（時計の縁など）が落ち着いた後（'先' なら出来事の前）に入れる
            k, rest = {n: ch[n] for n in ('K', 'KN')}, {n: x for n, x in ch.items() if n not in ('K', 'KN')}
            first, ch = (k, rest) if after == '先' else (rest, k)
            c.settle(first)
        seen = dict(c.settle(ch))
        rows.append(dict(seen, LINK=st['LINK'], index=index))
    for index, raw in enumerate([{}] + list(events)):
        e = dict(raw)
        for k, (net, lim) in enumerate(zip(chg, (a, b, pa, pb))):
            on = seen.get(net) == 1
            age[k], idle[k] = (age[k] + 1, 0) if on else (0, idle[k] + 1)
            exp[k] = int(age[k] >= lim or bool(exp[k] and idle[k] <= DRAIN))
        e['EXPA'], e['EXPB'], e['PREA'], e['PREB'] = exp  # 反転の前の RC の端子（反転も結線に書いた形が使う。電源を入れた直後は放電している = L）。PREA・PREB は waitx の、INIT からの期限
        e['EXPA_n'], e['EXPB_n'] = int(index > 0 and not exp[0]), int(index > 0 and not exp[1])
        if 'LOGGED' in e:
            st['logged'] = e.pop('LOGGED')
        if 'LINK' in e:
            st['LINK'] = e.pop('LINK')
            if not st['LINK']:
                st['armed'] = 0
        if 'FREEZE' in e:
            st['frozen'] = e.pop('FREEZE')
        if not st['frozen']:
            w += 1
            if w % 3 == 0:
                watch ^= 1
        log = st['logged'] & st['LINK'] & st['armed']
        step(dict(cur if index == 0 else {}, **e, WATCH=watch, LOG=log, HOT=hot, HOT2=hot2), index)
        if seen['DRIVE'] == 1:
            high, low = high + 1, 0
        else:
            low += 1
            if low >= OFF:
                high = 0
        nxt = 0 if rc == 'low' else 1 if rc == 'high' else int(high >= LIMIT or bool(hot and low < OFF))
        if raw.get('PREARM'):
            st['live'] = True
        if st['live'] and (seen['PWR'] == 0 or seen['READY'] == 0 or seen['STOP'] == 0):
            st['armed'] = 0
        now = st['logged'] & st['LINK'] & st['armed']
        if seen['SENSE'] == 1:
            age2, idle2 = age2 + 1, 0
        else:
            idle2 += 1
            if idle2 >= OFF:
                age2 = 0
        lim2 = 0 if rc2 == 'low' else 1 if rc2 == 'high' else int(age2 >= LIMIT or bool(hot2 and idle2 < OFF))
        if nxt != hot or now != log or lim2 != hot2:
            hot, hot2 = nxt, lim2
            step(dict(HOT=hot, HOT2=hot2, LOG=now), index)
    return rows


def falls(r, frm=0, key='WE_n'):
    return sum(1 for i in range(max(frm + 1, 1), len(r)) if r[i - 1][key] == 1 and r[i][key] == 0)


def longest(r, key='WE_n'):
    n = m = 0
    for v in r:
        n = n + 1 if v[key] == 0 else 0
        m = max(m, n)
    return m


def wrong(r, s, key='WE_n'):
    """check_fault.mjs の判定（stopmem・guarded の形）。key が WE_n なら D146（線そのもの）、WR_n なら D152（選択込み）。"""
    if longest(r, key) > LONG:
        return True
    n = s.get('down')
    if not n:
        return falls(r, 0, key) > 1
    at = next((i for i in range(8, len(r)) if r[i][n] == 0 and r[i - 1][n] == 1), -1)
    if at < 0:
        return False
    if n == 'LINK':
        return falls(r, at - 1, key) > 0
    if n == 'STOP':
        return r[at][key] == 0 or falls(r, at, key) > 0
    return r[at][key] == 0 or falls(r, at, key) > (1 if n == 'INIT_n' else 0)


def sel(r):
    """SRAM に届く書込み: 選択されていて、書込みの線も L。"""
    return [dict(v, WR_n=v['WE_n'] | v['SEL_n']) for v in r]


def starts(r):
    return [r[i]['index'] for i in range(1, len(r)) if r[i]['WR_n'] == 0 and r[i - 1]['WR_n'] == 1]


def tally(parts, fault=None, **kw):
    """675 場面。D146 = 生の WE_n での違反、D152 = 選択込みでの違反、遅い = 時計が止まった後（再開の後）に書き始める場面。"""
    t = dict(D146=[], D152=[], 遅い=[], 整定しない=0, 最長=0, 最後にL=0, 番号=dict(D146=[], D152=[], 遅い=[]))  # 番号 = ALL の中の通番（場面の名前は同じものがある）
    q = -1
    for name, lst in SCENES.items():
        for s in lst:
            ev, q = script(**s), q + 1
            try:
                r = sel(run(ev, parts, fault, **kw))
            except Unsettled:
                t['整定しない'] += 1
                continue
            tag = f"{name} {s['cut']},{s['half']}"
            if wrong(r, s):
                t['D146'].append((tag, longest(r)))
                t['番号']['D146'].append(q)
            if wrong(r, s, 'WR_n'):
                t['D152'].append((tag, longest(r, 'WR_n')))
                t['番号']['D152'].append(q)
            if s.get('stop'):
                back = next((i for i, e in enumerate(ev) if e.get('FREEZE') is False), None) if s['stop'] == 'both' else None
                if back is None:
                    k = next(i for i in range(len(ev)) if all(not x for x in ev[i:i + 12]) and len(ev[i:i + 12]) == 12)
                    back = k + IDLE - 1
                if any(i > back for i in starts(r)):
                    t['遅い'].append(tag)
                    t['番号']['遅い'].append(q)
            t['最長'] = max(t['最長'], longest(r))
            t['最後にL'] += r[-1]['WE_n'] == 0
    return t


def show(name, t):
    print(f"| {name} | {len(t['D146'])} | {len(t['D152'])} | {len(t['遅い'])} | {t['最長']} | {t['最後にL']} | {t['整定しない']} |")
    return t


def every(parts):
    """足 1 本の固着（電源・未使用を除く）、IC 1 個の出力の全部、時間の測定、直列のスイッチ、開始待ちの期限。"""
    out = []
    for p in parts:
        for pin, net in p['pins'].items():
            if net not in ('VCC', 'GND', 'INIT0_n') and not net.startswith('NC'):
                out += [(f"{p['ref']}.{pin}={'LH'[v]}", dict(ref=p['ref'], pin=pin, v=v), {}) for v in (0, 1)]
        out += [(f"{p['ref']} の出力が全部 {'LH'[v]}", dict(ref=p['ref'], all=True, v=v), {}) for v in (0, 1)]
    out += [(f'{i + 1} 本目の RC {m}', None, {k: m}) for i, k in enumerate(('rc', 'rc2')) for m in ('low', 'high')]
    out += [(f'スイッチ {m}', dict(sw=m), {}) for m in ('shortA', 'shortB', 'openA', 'openB')]
    out += [('A の期限が切れない', None, dict(a=10**9)), ('B の期限が切れない', None, dict(b=10**9))]
    nets = {n for p in parts for n in p['pins'].values()}
    return out + [(f'{x} の INIT からの期限が切れない', None, {k: 10**9}) for x, k, n in (('A', 'pa', 'PREA'), ('B', 'pb', 'PREB')) if n in nets]


def midway(m, after=False):
    """正常な 1 取引の途中（台本の 21〜33 行目）から足 1 本が固着する場合。SRAM に届く書込み（選択込み）が台本の何行目にあるかで分ける。"""
    parts, ev, t, ex = chips(m), script(), {}, {}
    for name, f, _ in every(parts):
        if not f or 'pin' not in f:
            continue
        for k in range(21, 34):
            # start.mjs と同じく、台本の k 行目（先頭に足す 1 行を除いて数える）の出来事と一緒に固着させる
            e = [dict(x, K=0, KN=1) if j == k else x for j, x in enumerate(ev)]
            try:
                r = sel(run(e, parts, dict(f, late=True), after=after))
                q = sorted({v['index'] for v in r if v['WR_n'] == 0})
                key = '書かない' if not q else '取引の外（29〜31 行目の外）' if q[0] < 29 or q[-1] >= 32 else '2 回以上' if len(starts(r)) != 1 else '正常と同じ 3 行' if len(q) == 3 else '短い'
            except Unsettled:
                key = '整定しない'
            t[key] = t.get(key, 0) + 1
            ex.setdefault(key, f'{name} を {k} 行目から')
    return t, ex


def inside(ref='DA'):
    """移した先の IC の中で、出力ごとに H 固着・L 固着・正常を組み合わせた全部（80 通り）。
    模型に無い 4 つ目の出力（期限の RC を反転する 8 番）は、H 固着 = 期限が切れない、L 固着 = 切れたまま、に置き換える。"""
    side = ref[-1].lower()
    jobs = []
    for combo in product((None, 0, 1), repeat=4):
        if any(x is not None for x in combo):
            pins = {pin: x for pin, x in zip((3, 6, 11), combo) if x is not None}
            kw = {} if combo[3] is None else {side: 10**9 if combo[3] else 0}
            jobs.append(('da', ' '.join(f"{pin}={'-' if x is None else 'LH'[x]}" for pin, x in zip((3, 6, 11, 8), combo)), dict(ref=ref, pins=pins) if pins else None, kw))
    return jobs


LIMITS = dict(wait=24, waitg=24, waiti=36, waitx=24)  # 開始待ちの期限の行数（waitx はほかに INIT_n からの PRE 行）


def lengths(job):
    """止まる長さ n 行、台本の c 段の h で、時計が止まって再開する 1 取引。(書込み, 書いた幅が 3 行以上か, 異常の印 LATE が残るか)"""
    m, w, c, h, n = job
    global IDLE
    was, IDLE = IDLE, n
    try:
        r = sel(run(script(cut=c, half=h, stop=w), chips(m), a=LIMITS[m], b=LIMITS[m]))
    finally:
        IDLE = was
    return m, len(starts(r)), sum(v['WR_n'] == 0 for v in r) >= 3, r[-1]['ON_TIME'] == 0


def twice(job):
    """正常な 1 語のあと hold 行待ち、INIT_n を low 行だけ L にして、もう 1 語。期限の RC の放電に drain 行かかるとき。(1 語目と 2 語目の書込みの数, 印が残るか)"""
    m, hold, low, drain = job
    global DRAIN
    word = [e for s in STEPS for e in (s, {'TICK': 1}, {'TICK': 0})]
    was, DRAIN = DRAIN, drain
    try:
        r = sel(run(HEAD + word + [{}] * hold + [{'INIT_n': 0, 'LOGGED': 0}] + [{}] * (low - 1) + word, chips(m), a=LIMITS[m], b=LIMITS[m]))
    finally:
        DRAIN = was
    k = len(HEAD) + len(word) + hold
    return m, hold, low, drain, sum(i <= k for i in starts(r)), sum(i > k for i in starts(r)), r[-1]['ON_TIME'] == 0


def spans(job):
    """期限の行数を変えたとき: 正常な 1 語が書けるか、印が残るか、675 場面の D146・D152・止まった後の書き始め。"""
    m, kw = job
    r, t = sel(run(script(), chips(m), **kw)), tally(chips(m), **kw)
    return m, kw, sorted({v['index'] for v in r if v['WR_n'] == 0}) == [29, 30, 31], r[-1]['ON_TIME'] == 0, len(t['D146']), len(t['D152']), len(t['遅い'])


def pairs():
    """OPEN の反転が H に固着したうえで、ほかの IC の故障がもう 1 つ重なる場合。
    da の形: DA.11 だけ（反転を単独の IC に置いたのと同じ）、DA の出力が全部（期限の IC と同居）、同じく 8 番も H（A の期限も切れない）、
    RX の出力が全部（A の打ち切りの側）。rx の形: RX.11 だけ、RX の出力が全部。2 つ目は every() のうち、1 つ目と同じ IC を除いた全部。
    only を渡すと、1 つ目の名前がそれで始まるものだけ。"""
    first = [('da', 'DA.11=H', dict(ref='DA', pin=11, v=1), {}), ('da', 'DA の出力が全部 H', dict(ref='DA', all=True, v=1), {}),
             ('da', 'DA の出力が全部 H（8 番も）', dict(ref='DA', all=True, v=1), dict(a=10**9)),
             ('rx', 'RX.11=H', dict(ref='RX', pin=11, v=1), {}), ('rx', 'RX の出力が全部 H', dict(ref='RX', all=True, v=1), {}),
             ('da', 'RX の出力が全部 H', dict(ref='RX', all=True, v=1), {})]
    jobs = []
    for m, n1, f1, k1 in first:
        for n2, f2, k2 in every(chips(m)):
            if not n2.startswith(f1['ref']) and not (k1 and k2.keys() & k1.keys()):
                jobs.append((m, f'{n1} ＋ {n2}', [f1] + ([f2] if f2 else []), {**k2, **k1}))
    return jobs


def one(job):
    m, name, f, kw = job
    t = tally(chips(m), f, **kw)
    return m, name, dict(D146=t['D146'], D152=t['D152'], 遅い=t['遅い'], 最長=t['最長'], 最後にL=t['最後にL'], 整定しない=t['整定しない'], 番号=t['番号'])


def compare():
    """回路の担当の数との食い違いの確かめ。同じ故障の組を、INIT 案（da。期限 36 行）と wait の形（期限 24 行）で数える。"""
    def h(ref, pin=None):
        return dict(ref=ref, v=1, **(dict(pin=pin) if pin else dict(all=True)))
    d11, rx, x1, g1 = h('DA', 11), h('RX'), h('X1'), h('G1')
    pick = [('故障なし', None, {}), ('DA.11=H ＋ X1 の出力が全部 H', [d11, x1], {}), ('DA の出力が全部 H（8 番も） ＋ X1 の出力が全部 H', [h('DA'), x1], dict(a=10**9)),
            ('G1 の出力が全部 H だけ', g1, {}), ('RX の出力が全部 H ＋ G1 の出力が全部 H', [rx, g1], {}), ('RX の出力が全部 H ＋ G1.8=H', [rx, h('G1', 8)], {}),
            ('2 本目の RC low だけ', None, dict(rc2='low')), ('RX の出力が全部 H ＋ 2 本目の RC low', [rx], dict(rc2='low')), ('RX の出力が全部 H ＋ 2 本目の RC high', [rx], dict(rc2='high'))]
    return [(m, n, f, dict(dict(a=t, b=t), **k)) for m, t in (('da', WAIT), ('wait', 24)) for n, f, k in pick]


def sweep():
    from multiprocessing import Pool
    jobs = [(m, *x) for m in MOVES for x in every(chips(m))]
    with Pool() as pool:
        got = pool.map(one, jobs, chunksize=4)
    return {m: {n: t for mm, n, t in got if mm == m} for m in MOVES}


def report(res):
    print('## 故障 1 つ × 675 場面（rx = いまの形、da = OPEN を DA.11 へ移した形）')
    print('| 形 | 故障の数 | D146 の違反が出る故障 | D152 の違反が出る故障 | D146 だけに出る（選択込みでは見えない）故障 | 止まった後に書き始める故障 | 整定しない場面がある故障 |\n|---|---:|---:|---:|---:|---:|---:|')
    for m, r in res.items():
        c = lambda f: sum(1 for t in r.values() if f(t))
        print(f"| {m} | {len(r)} | {c(lambda t: t['D146'])} | {c(lambda t: t['D152'])} | {c(lambda t: t['D146'] and not t['D152'])} | {c(lambda t: t['遅い'])} | {c(lambda t: t['整定しない'])} |")
    for m, r in res.items():
        for key, text in (('D146', 'D146（生の WE_n）の違反'), ('D152', 'D152（選択込み）の違反'), ('遅い', '止まった後に書き始める'), ('整定しない', '整定しない場面')):
            hit = {n: t[key] for n, t in r.items() if t[key]}
            print(f"\n{m}: {text}が出る故障 {len(hit)} 件" + ''.join(f"\n  {n}: {v if isinstance(v, int) else str(len(v)) + ' 場面 ' + ' / '.join(x if isinstance(x, str) else f'{x[0]}（{x[1]} 行）' for x in v[:6]) + (' …' if len(v) > 6 else '')}" for n, v in hit.items()))
    # 形を替えて悪くなる故障（同じ名前の故障どうし）
    worse = []
    for n in res['rx'].keys() & res['da'].keys():
        a, b = res['rx'][n], res['da'][n]
        for key in ('D146', 'D152', '遅い'):
            if len(b[key]) > len(a[key]):
                worse.append(f'{n} の {key}: {len(a[key])} → {len(b[key])}')
    print('\n同じ故障で、移した形のほうが違反の場面が増えるもの:', worse or 'なし')
    print('移した形にだけある故障:', sorted(res['da'].keys() - res['rx'].keys()), '／ いまの形にだけある故障:', sorted(res['rx'].keys() - res['da'].keys()))


if __name__ == '__main__':
    if 'sweep' in sys.argv:
        report(sweep())
        sys.exit()
    if 'pairs' in sys.argv:
        from multiprocessing import Pool
        with Pool() as pool:
            got = pool.map(one, pairs(), chunksize=4)
        (Path(sys.argv[sys.argv.index('pairs') + 1]) if sys.argv[-1] != 'pairs' else HERE / 'pairs.json').write_text(json.dumps(got, ensure_ascii=False), 'utf-8')
        sys.exit()
    if 'compare' in sys.argv:
        from multiprocessing import Pool
        with Pool() as pool:
            for m, n, t in pool.imap(one, compare()):
                print(f"| `{m}` | {n} | {len(t['D146'])} | {len(t['D152'])} | {t['最長']} |", flush=True)
        sys.exit()
    if 'midway' in sys.argv:
        print('## 途中から足 1 本が固着（台本の 21〜33 行目）')
        for m, after in product(MOVES, (False, True)):
            t, ex = midway(m, after)
            print(f"{m}（固着の始まりは、同じ行の出来事{'が落ち着いた後' if after else 'と同時'}）: {sum(t.values())} 通り: " + '、'.join(f'{k} {n}（例 {ex[k]}）' for k, n in t.items()))
        sys.exit()
    if 'inside' in sys.argv:
        from multiprocessing import Pool
        print('## 移した形で、DA・DB の中の出力ごとの組み合わせ（80 通りずつ × 675 場面）')
        for ref in ('DA', 'DB'):
            with Pool() as pool:
                got = pool.map(one, inside(ref), chunksize=2)
            bad = [(n, {k: len(t[k]) for k in ('D146', 'D152', '遅い') if t[k]}) for _, n, t in got if t['D146'] or t['D152'] or t['遅い'] or t['整定しない']]
            print(f"{ref}: {len(got)} 通りのうち、D146・D152 の違反か、止まった後の書き始めが出るもの {len(bad)} 通り {bad}、どの場面でも書かないもの {sum(1 for _, _, t in got if t['最長'] == 0)} 通り")
        sys.exit()
    if 'stops' in sys.argv:  # 6 節。許可前の停止で失効する形
        from collections import Counter
        from multiprocessing import Pool
        with Pool() as pool:
            print('| 形 | 正常な 1 語が書ける | 正常な 1 語で印が残る | D146 | D152 | 止まった後に書き始める |')
            for x in pool.imap(spans, [(m, dict(a=n, b=n)) for m, n in LIMITS.items()]):
                print(f'| `{x[0]}` | {x[2]} | {x[3]} | {x[4]} | {x[5]} | {x[6]} |')
            jobs = [(m, w, c, h, n) for m in LIMITS for w in ('both', 'tick') for c in range(8) for h in range(3) for n in range(1, 61)]
            t = Counter(pool.map(lengths, jobs, chunksize=20))
            for (m, n, full, mark), k in sorted(t.items()):
                print(f"{m}: 書込み {n} 回{'' if not n else '（3 行以上）' if full else '（短い）'}、印{'あり' if mark else 'なし'}: {k} 通り")
            for x in pool.imap(twice, [(m, hold, low, drain) for m in LIMITS for drain in (0, 8) for hold in (0, 60) for low in (1, 6, 12)]):
                print('2 語続ける: %s 1 語目の後の待ち %d 行、INIT_n が L %d 行、放電 %d 行: 書込み %d＋%d 回、印%s' % (*x[:6], 'あり' if x[6] else 'なし'))
            wide = [('waiti', dict(a=n, b=n)) for n in (22, 23, 25, 26, 36, 60, 82, 83)] + [('waitx', dict(a=24, b=24, pa=n, pb=n)) for n in (22, 24, 25, 26, 36, 60, 72, 84)]
            for x in pool.imap(spans, wide):
                print('期限の行数', *x, flush=True)
            for m, ref in product(('waiti', 'waitx'), ('DA', 'DB')):
                sets = [{q: x for q, x in zip((3, 6, 8, 11), c) if x is not None} for c in product((None, 0, 1), repeat=4)][1:]
                got = pool.map(one, [(m, str(q), dict(ref=ref, pins=q), dict(a=LIMITS[m], b=LIMITS[m])) for q in sets], chunksize=2)
                bad = [(n, {k: len(t[k]) for k in ('D146', 'D152', '遅い') if t[k]}) for _, n, t in got if t['D146'] or t['D152'] or t['遅い'] or t['整定しない']]
                print(f"{m} の {ref} の出力ごとの組み合わせ {len(got)} 通り: 違反か止まった後の書き始めが出るもの {len(bad)} 通り {bad}、どの場面でも書かないもの {sum(t['最長'] == 0 for _, _, t in got)} 通り", flush=True)
        sys.exit()
    if 'control' in sys.argv:
        # 対照: 判定が違反を見つけられること。選択を L に固定した上で RX の出力を全部 H にすると、選択込み（D152）でも同じ 6 場面が出るはず
        parts = chips('rx')
        next(p for p in parts if p['ref'] == 'Y2')['pins'][11] = 'NC'
        parts.append(dict(ref='CT', part='74x11', pins=dict(enumerate('GND GND GND GND GND SEL_n GND NC GND GND GND NC GND VCC'.split(), 1))))
        t = show('対照: 選択を L に固定＋RX の出力が全部 H', tally(parts, dict(ref='RX', all=True, v=1)))
        assert len(t['D146']) == 6 and len(t['D152']) == 6
        sys.exit()
    quick = 'quick' in sys.argv
    P = {m: chips(m) for m in MOVES}
    # 1. 故障なしの正常な 1 取引
    for m, parts in P.items():
        r = sel(run(script(), parts))
        w = [v['index'] for v in r if v['WR_n'] == 0]
        print(f'{m}: 故障なしで書込みは台本の {sorted(set(w))} 行目、始まり {starts(r)}、最後の BOTH={r[-1]["BOTH"]}、WE_n が L の最長 {longest(r)} 行')
        assert starts(r)[0] == 29 and sorted(set(w))[:3] == [29, 30, 31] and r[-1]['BOTH'] == 1
    # 2. 再開の縁を与えない場合（止まったまま n 行足す）
    print('\n## RX の出力が全部 H、取引中（7,1）に両方の時計が止まり、再開しない場合')
    for m, parts in P.items():
        for link in (False, True):
            for n in (0, 120):
                ev = script(cut=7, half=1, stop='both', event=[{'LINK': 0}] if link else [], resume=False) + [{}] * n
                r = sel(run(ev, parts, dict(ref='RX', all=True, v=1)))
                print(f"{m}: 離脱{'あり' if link else 'なし'}、止まってから {60 + n} 行: WE_n が L の最長 {longest(r)} 行、最後の WE_n={r[-1]['WE_n']} SEL_n={r[-1]['SEL_n']}、選択込みの最長 {longest(r, 'WR_n')} 行")
    # 3. 675 場面
    print('\n## 675 場面（D146 = 生の WE_n、D152 = 選択込み）')
    print('| 形・故障 | D146 の違反 | D152 の違反 | 止まった後に書き始める | WE_n が L の最長 行 | 最後に WE_n が L | 整定しない |\n|---|---:|---:|---:|---:|---:|---:|')
    res = {}
    cases = [('故障なし', None, {}), ('RX の出力が全部 H', dict(ref='RX', all=True, v=1), {})]
    if not quick:
        cases += [('RX の出力が全部 L', dict(ref='RX', all=True, v=0), {}),
                  ('DA の出力が全部 H（模型のまま）', dict(ref='DA', all=True, v=1), {}),
                  ('DA の出力が全部 H（期限の反転 DA.8 も H = A の期限が切れない）', dict(ref='DA', all=True, v=1), dict(a=10**9)),
                  ('DA の出力が全部 L（模型のまま）', dict(ref='DA', all=True, v=0), {}),
                  ('DA の出力が全部 L（期限の反転 DA.8 も L = A の期限が切れたまま）', dict(ref='DA', all=True, v=0), dict(a=0)),
                  ('DB の出力が全部 H（模型のまま）', dict(ref='DB', all=True, v=1), {}),
                  ('DB の出力が全部 H（DB.8 も H = B の期限が切れない）', dict(ref='DB', all=True, v=1), dict(b=10**9)),
                  ('DB の出力が全部 L（模型のまま）', dict(ref='DB', all=True, v=0), {}),
                  ('A の期限が切れない', None, dict(a=10**9)), ('B の期限が切れない', None, dict(b=10**9)),
                  ('両方の期限が切れない', None, dict(a=10**9, b=10**9)),
                  ('スイッチ B の短絡', dict(sw='shortB'), {}), ('スイッチ B の短絡＋A の期限が切れない', dict(sw='shortB'), dict(a=10**9)),
                  ('OPEN を作るゲートの出力だけ H', 'open', {})]
    for m, parts in P.items():
        for name, f, kw in cases:
            if f == 'open':
                f = dict(ref={'rx': 'RX', 'da': 'DA'}[m], pin=11, v=1)
            res[m, name] = show(f'{m}: {name}', tally(parts, f, **kw))
    for (m, name), t in res.items():
        if t['D146'] or t['D152'] or t['遅い']:
            print(f"\n{m}: {name}\n  D146 {t['D146']}\n  D152 {t['D152']}\n  遅い {t['遅い']}")
    # 設計側の指摘と同じ数になること
    assert [x[1] for x in res['rx', 'RX の出力が全部 H']['D146']] == [66, 66, 66, 68, 68, 68], res['rx', 'RX の出力が全部 H']['D146']
    assert not res['rx', 'RX の出力が全部 H']['D152'] and not res['da', 'RX の出力が全部 H']['D146'] and not res['da', 'RX の出力が全部 H']['D152']
