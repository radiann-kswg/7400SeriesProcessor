"""7400sCCP16 の書込みの見張り（16-A58）そのものの故障に気づく点検の手順と、WE_n が L に固まったときの守り方（16-A59）を比べる。論理と時刻だけで、電圧・配線・実測は含まない。
使い方: リポジトリの直下で  py -3 -B work-in-progress/2026-12-24_ccp16_selftest/selftest16.py　標準ライブラリのみ。外れたら assert で止まる。
見張りの式は ../2026-12-24_ccp16_drive/watch16.py、制御の式は ctl16.py を読み込む。ここには写さない。"""
import random, sys
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.dont_write_bytecode = True
for d in ('2026-12-24_ccp16_drive', '2026-12-23_ccp16_requirements'): sys.path.insert(0, str(HERE.parent/d))
import watch16 as W, ctl16, isa16

ALL = [(n, x) for n in W.WLINE for x in (0, 1)]                                          # 見張りの線 14 本の固着 28 通り
SILENT = [('WEQ_n', 1), ('PERMIT_n', 0), ('PERMIT', 1), ('MONO_i', 1), ('BAD', 0), ('INH', 0), ('T2_n', 0), ('T2_n', 1), ('ARM', 1), ('FAULT', 0), ('FAULT_n', 1), ('PWROK', 1)]   # watch16.py の 4 章で、窓が変わらず印も付かないもの
name = W.name

# ==== 1. 点検の手順。人が動かすのはスイッチとボタン、見るのは「表示が進むか」と灯 2 つ（異常 = FAULT、許可 = PERMIT_n が L で点く）だけ
SLOW = 1e5                                                                               # 点検のときの 1 区切り 0.1 秒。us
START = next(int(t) for t, x, _ in W.wave()[0] if x)                                     # 初めて要求 WEQ が出る区切り
lamp = lambda w: (w['FAULT'], 1 - w['PERMIT_n'])
def look(P, tw, t2, fix):
    """手順ごとに、見えるもの。正しい回路で同じ手順をした答えと比べる"""
    kw = dict(wfix=fix); out = {}; end = 60*P; s = {end - 1: None}
    w, *_ = W.sim(P, tw, t2, see=s, **kw); out['普段の運転'] = (len(w) > 0, lamp(s[end - 1]))
    s = {end - 1: None}; w, *_ = W.sim(P, tw, t2, power=((0, 0),), see=s, **kw); out['A 許可を落として書く'] = (len(w) > 0, lamp(s[end - 1]))
    # B・C は、時計を遅い刻みに替えて回す。異常の印が付くと遅い刻みが止まるので、要求が出たままで待つ
    t = START*SLOW; at = [t + 1e3, t + 4e3, t + 5.5e3, t + 7e3]; s = dict.fromkeys(at)
    W.sim(SLOW, tw, t2, cells=START + 1, clear=((t + 2e3, 0), (t + 3e3, 1)), power=((t + 5e3, 0), (t + 6e3, 1)), see=s, **kw)
    out['B 要求を長くする'] = lamp(s[at[0]]); out['C 解除し、要求が出たまま許可を戻す'] = tuple(lamp(s[k]) for k in at[1:])
    s = {end - 1: None}; W.sim(P, W.rc(7.5, 11)[tw == W.TW[1]], t2, see=s, **kw); out['D MONO を延ばす（コンデンサ 10 nF を重ねる）'] = lamp(s[end - 1])
    s = {START*P + d: None for d in (5, 25)}
    W.sim(P, tw, t2, see=s, **kw); out['運転中に T2 の動きを毎回見る'] = tuple(v['T2_n'] for v in s.values())
    return out
def procedure():
    print('## 1. 点検の手順と、見つかる故障'); good = [look(*c, {}) for c in W.CORNER]; assert all(g == good[0] for g in good); g = good[0]
    for k, v in g.items(): print(f'  正しい回路: {k} → {v}')
    assert g['普段の運転'] == (True, (0, 1)) and g['A 許可を落として書く'] == (False, (0, 0)) and g['B 要求を長くする'] == (1, 0) and g['C 解除し、要求が出たまま許可を戻す'] == ((0, 1), (0, 0), (0, 1))
    seen = [x for k, v in g.items() if k[0] in '普AB' for x in (v if isinstance(v[1], tuple) else [(None, v)])]
    assert {l[0] for l in (g['普段の運転'][1], g['B 要求を長くする'])} == {0, 1} == {l[1] for l in (g['普段の運転'][1], g['B 要求を長くする'])}   # 灯は 2 つとも、点く所と消える所の両方を見る。切れた灯にも気づく
    hit = {k: [] for k in g}; some = {k: [] for k in g}
    for f in ALL:
        r = [look(*c, dict([f])) for c in W.CORNER]
        for k in g: n = sum(x[k] != g[k] for x in r); (hit if n == len(r) else some)[k].append(f) if n else None
    for k in g: print(f'  {k}: 必ず見つかる {len(hit[k])} 通り、うち黙っている 12 通りの中では {len([f for f in hit[k] if f in SILENT])} 通り（{name([f for f in hit[k] if f in SILENT])}）' + (f'。条件しだい {name(some[k])}' if some[k] else ''))
    # B では要求を 0.1 秒より長く出し続ける。その間 WE_n が L のままになる故障は、先に普段の運転か A で見つかっていないといけない
    risky = []
    for f in ALL: t = START*SLOW + 1e3; s = {t: None}; W.sim(SLOW, *W.CORNER[0][1:], cells=START + 1, see=s, wfix=dict([f])); risky += [f] if not s[t]['WE_n'] else []
    assert set(risky) <= set(hit['普段の運転']) | set(hit['A 許可を落として書く']); print(f'  B の間 WE_n が L のままになる故障は {name(risky)}。どちらも、先にする普段の運転か A で見つかる')
    return hit
def plans(hit):
    print('\n## 2. 案ごとに、黙っている 12 通りのうちいくつ見つかるか'); K = list(hit); base = set(hit[K[0]])
    for title, ks in (('何もしない', K[:1]), ('A だけ', K[:2]), ('B だけ', [K[0], K[2]]), ('A と B', K[:3]), ('A・B・C', K[:4]), ('A・B・C と、組み立てたときに 1 回だけ D', K[:5]), ('運転中に T2 を見るだけ', [K[0], K[5]])):
        got = set().union(*(hit[k] for k in ks)); left = [f for f in SILENT if f not in got]; print(f'  {title}: {12 - len(left)}/12。28 通り全部では {len(got)}。残り {name(left)}')
        if title.endswith('D'): assert not left and len(got) == 28
        if title == 'A・B・C': assert left == [('MONO_i', 1)] and ('MONO', 1) in hit[K[1]]    # MONO_i の役目は MONO=1 に気づくこと。それは A でも見つかる

def slow_clock():
    """点検の時計の替え方が、普段と同じ順で位相を進めるか。区切りの時計の代わりに、STEP のボタンと遅い刻みの線 RQCK を入れる。RQCK の立上りは、STEP の受付 RQ も同時に動かす"""
    import clock16 as C; a = b = C.RESET_; e = {**C.ENV, 'FAST': 1}; k = 0
    for i in range(400):
        e['T'] = int(k % 5 == 0); q = C.q(a); a = C.fall(C.rise(a, e), e); b = C.fall(C.rise(C.press(b, e), e), e); b2 = C.fall(C.press(C.rise(b, e), e), e) if i % 7 == 0 else None
        assert a[:4] == b[:4] and a[5:7] == b[5:7], i; k += q == 'q3' and C.q(a) == 'q0'
    assert k > 80; print(f'\n点検の時計（RQCK を区切りの時計にする）でも、{k} 位相の進み方は普段と同じ')

# ==== 3. 黙って壊れたままにしておくと、次の 1 つで何が起きるか
def harm():
    print('\n## 3. 黙って壊れたあとに、もう 1 つ起きたとき'); hang = [f for f in W.names() + W.OUTER if f in W.HANG or f[0] in ('CK', 'HOLD', 'hold_n', 'wait_n', 'Q2b', 'WEQ')]; res = {}
    CC = [(P, W.TW[1], b) for P in W.CELL for b in W.T2]; ON = W.ONSET[::2]
    base = [(c, o, f) for f in hang for c in CC for o in ON if any(x[1] > 2*c[0] + 1e-3 for x in W.sim(c[0], con=o, guard=False, cells=100, **W.fixes(f))[0]) and W.sim(*c, con=o, cells=100, **W.fixes(f))[1]]
    drops = [(c, 20*c[0] + i*c[0]/8) for c in CC for i in range(0, 160, 3)]
    for f in [None] + SILENT:
        fx = dict([f]) if f else {}; full = lambda c: min(2*c[0], c[1])
        mute = sum(not W.sim(*c, con=o, cells=100, wfix=fx, **W.fixes(g))[1] for c, o, g in base)                                      # クロックが壊れたのに、印が付かない
        new = sum(any(x > t for x, *_ in W.sim(*c, power=((t, 0),), cells=60, wfix=fx)[0]) for c, t in drops)                          # 許可が落ちたのに、次の書込みが始まる
        cut = sum(any(L < full(c) - 1e-3 for _, L, *_ in W.sim(*c, power=((t, 0), (t + 1, 1)), cells=60, wfix=fx)[0]) for c, t in drops)  # 許可が戻った時に、途中から短く書く
        more = sum(len([x for x, *_ in W.sim(*c, con=30.25, cells=100, line=(('WEQ', 1),), clear=((60*c[0], 0), (62*c[0], 1)), wfix=fx)[0] if x >= 60*c[0]]) for c in CC)   # 要求の線が H に固まったあと、解除を押すたびにもう 1 回書く
        res[f] = (mute, new, cut, more); print(f'  {name([f]) if f else "見張りが正しい"}: 印が付かない {mute}/{len(base)}、許可が落ちたのに書き始める {new}/{len(drops)}、途中から短く書く {cut}/{len(drops)}、解除のあとにもう 1 回書く {more}/{len(CC)}')
    assert res[None] == (0, 0, 0, 0); return res

# ==== 4. WE_n が L に固まったとき。主記憶の板で、SRAM の選択 CE_n をどう作るか
# 案ごとの選択の式。書き方は watch16.py と同じで、どれも NAND。WE_n は最後のゲートの出力そのものを見る。PROG_n は、停止中のローダに 0000〜3FFF への書込みを許す線（L で許す。CPU が動いている間は H）
SEL = {
 'いつも選ぶ（いまの案）': '',
 '印が付いたら選択を外す': 'CE_n = FAULT_n',
 '読むときと書込みの窓だけ選ぶ': 'MRD = MRD_n ; RD_n = MRD ; WR_n = WEQ MONO ; CE = RD_n WR_n ; CE_n = CE',
 '読む側の選択に WE_n が H の条件を足す': 'MRD = MRD_n ; RD_n = MRD WE_n ; WR_n = WEQ MONO ; CE = RD_n WR_n ; CE_n = CE',
 'さらに、書く側の選択に番地の条件を足す（16-A59）': 'MRD = MRD_n ; RD_n = MRD WE_n ; A14_n = A14 ; AREA = A14_n PROG_n ; WR_n = WEQ MONO AREA ; CE = RD_n WR_n ; CE_n = CE',
}
rows = lambda net: [(o.strip(), a.split()) for o, a in (r.split('=') for r in net.split(' ; ') if r)]
def sel(net, e, fix={}):
    """入力 e（MRD_n・WEQ・MONO・A14・PROG_n・FAULT_n）と固めた線から、(CE_n, WE_n, 全部の線)。入力の線も固められる"""
    v = {k: fix.get(k, x) for k, x in e.items()}; v['WE_n'] = fix.get('WE_n', 1 - (v['WEQ'] & v['MONO'])); v['CE_n'] = fix.get('CE_n', 0)
    for o, a in rows(net): v[o] = fix[o] if o in fix else (v[a[0]] if o == 'CE_n' and a == ['FAULT_n'] else 1 - all(v[i] for i in a))
    if 'FAULT_n' in net: v['CE_n'] = fix.get('CE_n', 1 - v['FAULT_n'])
    return v['CE_n'], v['WE_n'], v

class Cells(list):
    """SRAM。読むときは、選ばれていて WE_n が H のときだけ値を出す。書くときは、選ばれていて WE_n が L のときだけ入る"""
    def __init__(m, x, owner): super().__init__(x); m.owner = owner
    def __getitem__(m, a): s = m.owner; ce, we, _ = s.pins(a, MRD_n=0); return list.__getitem__(m, s.wire(a)) if not ce and we else s.floats
    def __setitem__(m, a, x):
        ce, we, _ = m.owner.pins(a, WEQ=1, MONO=1)
        if not ce and not we: list.__setitem__(m, m.owner.wire(a), x); m.owner.wrote.add(m.owner.wire(a))
class Board(ctl16.Machine):
    """制御の機械に、SRAM の足の先の動きを足す。fix = 主記憶の板の線の固着、floats = 値を出すものが無いときに、データの線が見せる値"""
    def __init__(s, code, net, data=None): super().__init__(code, data); s.net, s.fix, s.floats, s.hit, s.wrote, s.alarm = net, {}, 0xFFFF, set(), set(), 0; s.m = Cells(s.m, s)
    def copy(s):
        n = object.__new__(Board); n.__dict__.update(s.__dict__); n.r, n.pp, n.ports, n.hit, n.wrote, n.qlog, n.hist = list(s.r), list(s.pp), dict(s.ports), set(), set(), Counter(), []; n.m = Cells(list.__iter__(s.m), n); return n
    def pins(s, a, MRD_n=1, WEQ=0, MONO=0): return sel(s.net, dict(MRD_n=MRD_n, WEQ=WEQ, MONO=MONO, A14=a >> 14 & 1, PROG_n=1, FAULT_n=1 - s.alarm), s.fix)
    def wire(s, a): return a & 0xBFFF | s.fix['A14'] << 14 if 'A14' in s.fix else a       # A14 の線が固まると、SRAM の番地も変わる
    def look(s, q): v = s.last = super().look(q); return v
    def phase(s):
        ok = super().phase(); v = s.v if ok else s.last; a = v['ma'] & 0x7FFF; s.hist.clear()
        for q in range(4):                                                               # q0 は値も書込みの要求も出ない。q1・q2 で書き、q3 は書込みを閉じた後
            w = int(ok and q in (1, 2) and bool(v['WE'])); ce, we, _ = s.pins(a, 1 if q == 0 else v['MRD_n'], w, w)
            if not ce and not we and not w: s.hit.add(s.wire(a)); list.__setitem__(s.m, s.wire(a), v['R'] if v['MWR'] and q else s.floats)   # 要求していないのに書かれた語
        if ok and v['WE'] and s.fix.get('WE_n') == 0: s.alarm = 1                         # T2 の終わりに WE_n が L のままなら印が付く。いちばん早い場合として、その位相の終わりに付ける
        return ok
PROG = 'CALL S1 ; MOV R7,#1 ; HLT\nS1: ; MOV R4,#5\nL: ; ST R4,[0x5000] ; LD R3,[0x5000] ; DEC R4 ; JNZ L ; CALL S2 ; MOV R6,#1 ; RET\nS2: ; EXT 0,[TABLE] ; MOV R5,#1 ; RET\n' + isa16.DIV
def fresh(net): b = Board(isa16.asm(PROG)[0], net); b.r[:] = [0xFFFF, 1, 2] + [0]*5; b.at = 0; return b
def stuck_low():
    print('\n## 4. WE_n の線が、動いている途中のどこかで L に固まったとき'); res = {}
    for title, net in SEL.items():
        g = fresh(net); snaps = []
        while True:
            snaps.append(g.copy())
            if not g.phase(): break
        assert g.why == 'HLT' and not g.hit and g.n > 500, (title, g.why, g.n)            # 壊れていなければ、どの案でも同じ答えで終わる
        if not res: ref = (g.n, list(g.r), list(list.__iter__(g.m)))
        assert ref == (g.n, list(g.r), list(list.__iter__(g.m)))
        prog, data, go, why = [], [], [], Counter()
        for sn in snaps:
            for fl in (0xFFFF, 0x0000, 0x5555, 0x9F00 ^ 0xFFFF):
                b = sn.copy(); b.fix, b.floats, b.alarm = {'WE_n': 0}, fl, 0; n0 = b.n; end = '続く'
                while b.n - n0 < 200:
                    if b.cnt == 0: b.at = b.pc
                    if not b.phase(): end = '止まる条件'; break
                    if b.alarm and b.cnt == 0: b.phase(); end = '異常の印'; break
                p = {a for a in b.hit if a < 0x4000}; prog.append(len(p)); data.append(len(b.hit) - len(p)); go.append(b.n - n0); why[end] += 1
        res[title] = prog; print(f'  {title}: 固まる時点と線の値 {len(prog):,} 通りのうち、プログラムの語が壊れる {sum(x > 0 for x in prog):,} 通り（最大 {max(prog)} 語）、データの語が壊れる {sum(x > 0 for x in data):,} 通り（最大 {max(data)} 語）。止まり方 ' + '、'.join(f'{k} {v:,}' for k, v in why.most_common()))
    b = fresh(''); b.fix, b.floats = {'WE_n': 0}, 0                                        # 線が 0 に見えると、0000 は「R0 を反転」で、止まらずに次の番地へ進み続ける
    while b.phase(): b.alarm = 0
    n = len([a for a in b.hit if a < 0x4000]); print(f'  いまの案で、値を出すものが無い線が 0000 に見える場合: {b.n:,} 位相（1 位相 10 us で {b.n/1e5:.2f} 秒）でプログラムの {n:,} 語が全部消える'); assert n == 0x4000
    assert not any(res[k][i] for k in list(res)[3:] for i in range(len(prog))) and any(res[list(res)[0]]); return res

CHECK = 'L: ; INC R0 ; ST R0,[0x7F00] ; LD R1,[0x7F00] ; OUT R1,0 ; JMP L'                 # 点検で走らせるプログラム
def check_program():
    seen = []
    for ok in (True, False):
        class M(list): __setitem__ = lambda m, a, x: list.__setitem__(m, a, x) if ok else None   # 書けないときは、中身が変わらない
        b = ctl16.Machine(isa16.asm(CHECK)[0]); b.m = M(b.m); out = []
        while len(out) < 5:
            b.ports.pop(0, None)
            while 0 not in b.ports: assert b.phase()
            out.append(b.ports[0])
        seen.append(out)
    print(f'\n点検のプログラムの表示: 書けるとき {seen[0]}、書けないとき {seen[1]}'); assert all(y == (x + 1) % 256 for x, y in zip(seen[0], seen[0][1:])) and len(set(seen[1])) == 1   # レジスタと記憶の初めの値は決まっていない

def select_faults():
    """選択の回路の線を 1 本固める。WEQ=1 は、見張りが 1 回だけ窓を開けるので、その 1 回がどの位相に当たっても、で見る"""
    print('\n## 5. 選択の回路そのものの故障'); NOW, *_, NEW = SEL.values(); g = fresh(NEW); phases = []
    while g.phase(): phases.append((g.v['ma'], g.v['MRD_n'], int(bool(g.v['WE']))))
    ref = list(g.r), [list.__getitem__(g.m, a) for a in range(0x8000)]
    for title, net in (('いまの案', NOW), ('16-A59', NEW)):
        b = fresh(net); n = sum(not ce and not we and ma >> 14 & 1 == 0 for ma, rd, w in phases if not w for ce, we, _ in [b.pins(ma, rd, 1, 1)]); m = sum(not w for *_, w in phases)
        print(f'  {title}: 要求 WEQ が H に固まった時の 1 回の書込みが、プログラムの語に当たる位相 {n:,}/{m:,}'); assert n == 0 or net == NOW
        lines = sorted({'WE_n', 'CE_n', 'A14', *(o for o, _ in rows(net)), *(i for _, a in rows(net) for i in a)} - {'WEQ', 'MONO', 'MRD_n'}); kind = {}
        for f in [(x, y) for x in lines for y in (0, 1)]:
            b = fresh(net); b.fix = dict([f]); end = ''
            while b.n < 3000 and b.phase():
                if b.alarm and b.cnt == 0: break
            hurt = {a for a in b.hit | b.wrote if a < 0x4000}; same = (list(b.r), [list.__getitem__(b.m, a) for a in range(0x8000)]) == ref and b.why == 'HLT'
            kind.setdefault('プログラムの語が壊れる' if hurt else '普段の運転では分からない' if same else '答えが変わるか止まる。プログラムは無事', []).append(f)
        for k, v in kind.items(): print(f'    線 1 本の固着 {2*len(lines)} 通りのうち、{k}: {len(v)} 通り（{name(v)}）')
        if net == NEW:
            quiet = kind['普段の運転では分からない']; assert 'プログラムの語が壊れる' not in kind
            # 点検 C の間（書く位相で要求が出たまま、窓は閉じた後）、選択の灯は消えていないといけない
            b = fresh(net); v = {}; ok = b.pins(0x5000, 1, 1, 0)[0]; assert ok == 1
            for f in quiet: b.fix = dict([f]); v[f] = b.pins(0x5000, 1, 1, 0)[0] != ok
            left = [f for f in quiet if not v[f] and f != ('PROG_n', 1)]; print(f'    点検 C で選択 CE_n の灯が消えているかを見ると見つかる {sum(v.values())} 通り。残り {name(left)}。PROG_n=1 は、ローダがプログラムを書けなくなるので、入れる時に分かる')
            for f in left:                                                               # 組み立てたとき: プログラムの番地のまま要求の線を H にして、書かれないことを見る
                b.fix = dict([f]); ce, we, _ = b.pins(0x0100, 1, 1, 1); assert not ce and not we, f
            b.fix = {}; assert b.pins(0x0100, 1, 1, 1)[0] == 1; print(f'    組み立てたときに、プログラムの番地で要求の線を H にして、書かれないことを見ると見つかる {len(left)} 通り')
            for g2 in (('WE_n', 0), ('WEQ', 1)):
                bad = []
                for f in quiet:
                    b.fix = dict([f]) if g2[0] == 'WEQ' else dict([f, g2]); q = 1 if g2[0] == 'WEQ' else 0
                    if any(not ce and not we and not w and not ma >> 14 & 1 for ma, rd, w in phases for ce, we, _ in [b.pins(ma, rd, q, q)]): bad.append(f)
                print(f'    黙って壊れたあとに {g2[0]}={g2[1]} が重なると、プログラムの語が壊れうるもの {len(bad)} 通り（{name(bad)}）')

if __name__ == '__main__':
    plans(procedure()); slow_clock(); check_program(); harm(); stuck_low(); select_faults()
