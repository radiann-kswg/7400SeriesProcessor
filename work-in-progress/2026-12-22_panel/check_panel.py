"""card.json の配線をそのまま動かして、ニキシー走査と 16 進表示の働きを確かめる。電気的な値と時間は見ない。引数: リポジトリの根"""
import json, sys, pathlib, random
root = pathlib.Path(sys.argv[1])
class Net:
    def __init__(s, name):
        s.c = json.loads((root/'hw/cards'/name/'card.json').read_text(encoding='utf8'))
        s.p = {c['ref']: c['pins'] for c in s.c['components']}; s.part = {c['ref']: c.get('part') for c in s.c['components']}
        s.v = {'VCC': 1, 'GND': 0}; s.ext = {}; s.st = {}; s.clk = {}; s.pull = {}
        for c in s.c['components']:
            if c.get('kind') == 'RN':
                for n in list(c['pins'].values())[1:]: s.pull[n] = 1
            if c.get('kind') == 'R' and c['pins']['1'] == 'VCC': s.pull[c['pins']['2']] = 1
    def g(s, r, n): return s.v.get(s.p[r][str(n)], 1)
    def outs(s, r):
        g = lambda n: s.g(r, n); t = s.part[r]; o = {}
        if t == '74x139':
            for G, A, B, Y in ((1,2,3,(4,5,6,7)), (15,14,13,(12,11,10,9))):
                for i, y in enumerate(Y): o[y] = int(not (g(G) == 0 and g(A)+2*g(B) == i))
        elif t in ('74x170','74x670'):
            m = s.st.setdefault(r, [[None]*4 for _ in range(4)])
            if g(12) == 0: m[g(14)+2*g(13)] = [g(15), g(1), g(2), g(3)]
            w = m[g(5)+2*g(4)]
            for b, y in enumerate((10,9,7,6)):
                if g(11) == 0:
                    if w[b] is None: o[y] = 'X'
                    elif t == '74x670' or w[b] == 0: o[y] = w[b]
        elif t in ('74x273','74x377'):
            q = s.st.setdefault(r, [random.randint(0,1) for _ in range(8)])
            D, Q = (3,4,7,8,13,14,17,18), (2,5,6,9,12,15,16,19); c = g(11)
            if t == '74x273' and g(1) == 0: q[:] = [0]*8
            elif c and not s.clk.get(r, c) and (t == '74x273' or g(1) == 0): q[:] = [g(d) for d in D]
            s.clk[r] = c; o = dict(zip(Q, q))
        elif t == '74x175':
            q = s.st.setdefault(r, [random.randint(0,1) for _ in range(4)]); c = g(9)
            if g(1) == 0: q[:] = [0]*4
            elif c and not s.clk.get(r, c): q[:] = [g(4), g(5), g(12), g(13)]
            s.clk[r] = c; o = dict(zip((2,7,10,15), q)) | dict(zip((3,6,11,14), [1-x for x in q]))
        elif t == '74x74':
            assert g(1) and g(10) and g(13) and not (g(11) or g(12))
            c = g(3)
            if not g(4): s.st[r] = 1
            elif c and not s.clk.get(r, c): s.st[r] = g(2)
            s.clk[r] = c
            o = {5: s.st.get(r, 1)}
        elif t == '74x157':
            o = {y: 0 if g(15) else g(b if g(1) else a) for a, b, y in ((2,3,4),(5,6,7),(11,10,9),(14,13,12))}
        elif t in ('74x151','74x251'):
            x = g((4,3,2,1,15,14,13,12)[g(11)+2*g(10)+4*g(9)])
            if g(7) == 0: o = {5: x, 6: 1-x}
            elif t == '74x151': o = {5: 0, 6: 1}
        elif t == '74x393':
            for k, C, R, Q in (('a',1,2,(3,4,5,6)), ('b',13,12,(11,10,9,8))):
                n = s.st.setdefault(r+k, random.randint(0,15)); c = g(C)
                if s.clk.get(r+k, c) and not c: n = (n+1) % 16
                if g(R): n = 0
                s.clk[r+k] = c; s.st[r+k] = n
                for b, q in enumerate(Q): o[q] = n >> b & 1
        elif t == '74x163':
            n = s.st.setdefault(r, random.randint(0,15)); c = g(2)
            if c and not s.clk.get(r, c): n = 0 if not g(1) else (g(3)+2*g(4)+4*g(5)+8*g(6) if not g(9) else (n+1) % 16 if g(7) and g(10) else n)
            s.clk[r] = c; s.st[r] = n
            for b, q in enumerate((14,13,12,11)): o[q] = n >> b & 1
        elif t == '74x11': o = {12: g(1)&g(2)&g(13), 6: g(3)&g(4)&g(5), 8: g(9)&g(10)&g(11)}
        elif t == '74x155':
            i = g(13)+2*g(3)
            for k, y in enumerate((7,6,5,4)): o[y] = int(not (g(1) and not g(2) and i == k))
            for k, y in enumerate((9,10,11,12)): o[y] = int(not (not g(15) and not g(14) and i == k))
        elif t == '74x240':
            for G, P in ((1,((2,18),(4,16),(6,14),(8,12))), (19,((11,9),(13,7),(15,5),(17,3)))):
                if g(G) == 0:
                    for a, y in P: o[y] = 1-g(a)
        elif t == '74x541':
            if not g(1) and not g(19): o = {20-a: g(a) for a in range(2,10)}
        elif t == '74x17': o = {y: 0 for a, y in ((1,2),(3,4),(5,6),(9,8),(11,10),(13,12)) if g(a) == 0}
        elif t == '74x14': o = {y: 1-g(a) for a, y in ((1,2),(3,4),(5,6),(9,8),(11,10),(13,12)) if s.p[r][str(y)] != 'OSC'}
        elif t == '74x138':
            i = g(1)+2*g(2)+4*g(3); e = not g(4) and not g(5) and g(6)
            for k, y in enumerate((15,14,13,12,11,10,9,7)): o[y] = int(not (e and i == k))
        elif t == '74x154':
            i = g(23)+2*g(22)+4*g(21)+8*g(20); e = not g(18) and not g(19)
            for k in range(16): o[k+1 if k < 11 else k+2] = int(not (e and i == k))
        else: raise SystemExit(t)
        return o
    def run(s, **ext):
        s.ext.update(ext)
        for _ in range(60):
            d = {}
            for r, t in s.part.items():
                if t:
                    for pin, x in s.outs(r).items():
                        n = s.p[r][str(pin)]
                        if n != 'NC': d.setdefault(n, []).append((x, r))
            new = {'VCC': 1, 'GND': 0, **s.pull}; bad = None
            for n, xs in d.items():
                vals = {x for x, _ in xs}; bad = bad or (len(vals) > 1 and (n, xs)); new[n] = min(vals, key=str)
            new.update(s.ext)
            for c in s.c['components']:      # ダイオードと列抵抗
                if c.get('kind') == 'DIODE' and new.get(c['pins']['1']) == 0 and c['pins']['2'] in s.pull: new[c['pins']['2']] = 0
            if new == s.v:
                assert not bad, ('衝突', bad); return s
            s.v = new
        raise AssertionError('落ち着かない')
def bits(name, v, n): return {f'{name}{i}': v >> i & 1 for i in range(n)}

def nixie():
    N = Net('nixie_scan'); idle = dict(OSTB_n=1, OSC=1, POR_RC=0, **{f'IR{i}': 0 for i in (8,9,10,11)}, **bits('A',0,8))
    N.run(**idle)
    def tick():
        # 7 → 0 では 393 の下位ビットが先に変わる。両側の半周期に桁を出さない。
        wrap = all(N.v[x] for x in ('T0', 'T1', 'T2'))
        if wrap: assert N.v['BLANK'] and not dig()
        N.run(OSC=0)
        if wrap: assert N.v['BLANK'] and not dig()
        N.run(OSC=1)
    def dig(): return [i for i in range(8) if N.v[f'DIG{i}'] == 1]
    for _ in range(64): tick(); assert not dig()
    N.run(POR_RC=1)
    for _ in range(64): tick(); assert not dig(), '電源投入直後に点灯'
    def out(port, val):   # D113: 4 = 小数点、5 = 点灯許可
        N.run(**{f'IR{8+i}': port >> i & 1 for i in range(4)}, **bits('A',val,8)); N.run(OSTB_n=0); N.run(OSTB_n=1); N.run(**bits('A', random.randint(0,255), 8))
    def frame():
        seen = {}; on = 0
        for _ in range(64):
            tick(); d = dig(); assert len(d) <= 1; t = N.v['T0']+2*N.v['T1']+4*N.v['T2']; assert not (d and t == 7)
            if d:
                on += 1; x = (sum(N.v[f'BCD{b}'] << b for b in range(4)), N.v['DP_SEL']); assert seen.setdefault(d[0], x) == x
        return seen, on
    for n in range(4): out(n, 0x21)
    out(5, 255); seen, on = frame(); assert seen == {i: (1 + i % 2, 0) for i in range(8)}, ('投入後に点灯だけ書くと小数点が出る', seen)
    for _ in range(60):
        v = [random.randint(0,9) for _ in range(8)]; en, dp = random.randint(0,255), random.randint(0,255)
        jobs = [(n, v[2*n] | v[2*n+1] << 4) for n in range(4)] + [(4, dp), (5, en)]; random.shuffle(jobs)
        for j in jobs: out(*j)
        for p in range(6,16): out(p, random.randint(0,255))
        seen, on = frame(); assert seen == {i: (v[i], dp >> i & 1) for i in range(8) if en >> i & 1}, (seen, v, en, dp); assert on == 7*bin(en).count('1')
    return 'ニキシー: 60 通りの 8 桁と小数点（OUT 4）と点灯（OUT 5）、6〜15 番の書込みで変化なし、電源投入時は全消灯、投入後に OUT 5 だけ書いても小数点は出ない、桁の替わり目は消灯、出力の衝突なし'

def hexv():
    H = Net('hex_view'); GLY = 'abcdef bc abdeg abcdg bcfg acdfg acdefg abc abcdefg abcdfg abcefg cdefg adef bcdeg adefg aefg'.split()
    comp = {c['ref']: c for c in H.c['components']}; seg = {comp[f'R{11+i}']['pins']['2']: s for i, s in enumerate('abcdefg')}; q = {comp[f'R{11+i}']['pins']['2']: comp[f'R{11+i}']['pins']['1'] for i in range(7)}
    H.run(OSC=1, RUN=0, **bits('LA',0,8), **bits('PD',0,16))
    def show():
        out = {}
        for _ in range(16):
            H.run(OSC=0); assert all(H.v[f'DS{i}_n'] for i in range(6)); H.run(OSC=1)
            low = [i for i in range(6) if H.v.get(f'CC{i}') == 0]; assert len(low) <= 1
            for c in H.c['extra_connectors']:
                sg = c['signals']
                if low and sg[2] == f'CC{low[0]}': out[c['ref']] = ''.join(sorted(seg[n] for n in sg if n in seg and H.v[q[n]]))
        return out
    cases = [(x*17, x*0x1111) for x in range(16)] + [(random.randint(0,255), random.randint(0,65535)) for _ in range(300)]
    for la, pd in cases:
        H.run(**bits('LA',la,8), **bits('PD',pd,16)); s = show(); t = f'{la:02X}{pd:04X}'
        assert s == {f'DS{i+1}': GLY[int(ch,16)] for i, ch in enumerate(t)}, (t, s)
    H.run(RUN=1); assert show() == {}
    return '16 進: 6 桁すべてで 0〜F と乱数 300 組の字形が一致、RUN 中は消灯'
def drive():
    def load(n):
        c = json.loads((root/f'hw/cards/{n}/card.json').read_text(encoding='utf8'))
        return c, {x['ref']: x.get('signals') for x in [c['connector']]+c['extra_connectors']}, {x['ref']: x for x in c['components']}
    c, conn, comp = load('nixie_anode'); _, sj, _ = load('nixie_scan'); ks = [f'K{d}' for d in (1,2,3,4,5,6,7,8,9,0)]
    j141 = {'J1': ['BCD0','BCD1','BCD2','BCD3','GND','VCC'], 'J2': ks}                    # Codex の nixie_141（dd7ab00）
    if (root/'hw/cards/nixie_141/card.json').exists(): assert load('nixie_141')[1] == j141, 'nixie_141 の接続口が変わった'
    assert sj['J3'] == j141['J1'] and conn['J2'] == j141['J2'] and conn['J1'] == sj['J4'], '接続口の並びが違う'
    assert not any('VCC' in x['pins'].values() for x in c['components']), '高圧の基板に 5 V が入っている'
    # https://nixie-tube.com/nixie/data/in-12/IN-12B_data.pdf p.1。管の番号を使う。
    for k in range(1, 9):
        sg = conn[f'J{10+k}']
        assert len(sg) == 12 and sg[0] == f'TA{k}' and sg[11] == 'DPK'
        for digit, pin in enumerate((2, 11, 10, 9, 8, 7, 6, 5, 4, 3)):
            assert sg[pin-1] == j141['J2'][(digit-1) % 10] == f'K{digit}'
        assert comp[f'U{k}']['pins'] == {'1': f'AN{k}', '2': 'GND', '3': f'EM{k}', '4': 'HV'} and set(comp[f'R{10+k}']['pins'].values()) == {f'EM{k}', sg[0]}
    assert comp['U9']['pins'] == {'1': 'DP_LED', '2': 'GND', '3': 'GND', '4': 'DPK_R'} and set(comp['R19']['pins'].values()) == {'DPK', 'DPK_R'}
    return '陽極: IN-12B 8 本の管の端子順（旧直列端子との混同なし）、陽極と小数点の経路、nixie_scan・nixie_141 との接続口の並びが一致、5 V の線なし'
random.seed(7400)
print(nixie()); print(drive()); print(hexv())
