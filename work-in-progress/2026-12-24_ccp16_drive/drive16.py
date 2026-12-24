"""7400sCCP16 の制御の線を足の番号まで落とし、1 本ごとに「送る側の保証」と「受ける側の合計」を比べる（16-A56）。リセットの線の配り方（16-A57）も、ここで確かめる。
足し算と論理だけで、配線・電圧・実測は含まない。使い方: リポジトリの直下で  py -3 -B work-in-progress/2026-12-24_ccp16_drive/drive16.py　標準ライブラリのみ。外れたら assert で止まる。"""
import contextlib, io, math, random, re, sys
from collections import Counter, defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.dont_write_bytecode = True
for d in ('2026-12-23_ccp16_requirements', '2026-12-24_ccp16_clock'): sys.path.insert(0, str(HERE.parent/d))
import clock16, ctl16, isa16, req16
W16 = isa16.W16

# ---- 1. ゲートのほかの 19 個を、足とつなぐ線で書く。「名前 部品 : 足=線 …」。H・L は VCC と GND。ゲートの行は ctl16.py にあり、写さない
IR = 's0 s1 s2 N d0 d1 d2 x FN0 FN1 FN2 FN3 g0 g1 g2 g3'.split()
bus = lambda pin, net, r: ' '.join(f'{pin}{i}={net}{i + r.start}' for i in range(len(r)))
CHIPS = f'''
IRL 374 : {bus('D', 'R', range(8))} CK=IRCK OE=L {' '.join(f'Q{i}={IR[i]}' for i in range(8))}
IRH 374 : {bus('D', 'R', range(8, 16))} CK=IRCK OE=L {' '.join(f'Q{i}={IR[8+i]}' for i in range(8))}
GRP 154 : A=g0 B=g1 C=g2 D=g3 G1=L G2=L {' '.join(f'Y{i}=G{i:X}_n' for i in range(16))}
GT3 154 : A=g0 B=g1 C=g2 D=g3 G1=U3_n G2=RUN {' '.join(f'Y{i}=H{i:X}_n' for i in range(16))}
CNL 161 : A=J B=L C=L D=L LOAD=LD_n CLR=RST_n CLK=SCK ENP=H ENT=H QA=c0 QB=c1 QC=c2 QD=c3 RCO=TC
CNH 161 : A=L B=L C=J D=L LOAD=LD_n CLR=RST_n CLK=SCK ENP=H ENT=TC QA=c4 QB=c5 QC=c6 QD=c7
PHS 138 : A=c0 B=c1 C=c2 G1=q0_n G2A=L G2B=L {' '.join(f'Y{i}=U{i}_n' for i in range(8))}
RAX 157 : SEL=T1_n G=L 1A=s0 1B=d0 1Y=RA0 2A=s1 2B=d1 2Y=RA1 3A=s2 3B=d2 3Y=RA2 4A=L 4B=L
SXL 157 : SEL=OVR G=L 1A=FN0 1B=U0 1Y=SL0 2A=FN1 2B=U0_n 2Y=SL1 3A=FN2 3B=L 3Y=SL2 4A=FN3 4B=H 4Y=SL3
SXH 157 : SEL=OVR G=L 1A=FN0 1B=U0 1Y=SH0 2A=FN1 2B=U0_n 2Y=SH1 3A=FN2 3B=L 3Y=SH2 4A=FN3 4B=H 4Y=SH3
JCX 151 : A=FN0 B=FN1 C=FN2 G=H9_n D0=H D1=Z D2=Z_n D3=CY D4=CY_n D5=L D6=L D7=L W=JC_n
CNX 151 : A=G2_n B=OVR C=FN3 G=L D0=CY_n D1=L D2=L D3=H D4=CY_n D5=H D6=L D7=H Y=CN_n
CIX 151 : A=G4_n B=FN0 C=L G=L D0=S15 D1=COUT D2=S0 D3=COUT D4=L D5=L D6=L D7=L Y=CI
FIX 151 : A=FN0 B=FN1 C=FN2 G=RUN D0=L D1=L D2=CY D3=CY D4=L D5=S15 D6=S15 D7=S0 Y=FILL W=FILL_n
CZF 74 : 1D=CI 1CLK=CCK 1CLR=RST_n 1PRE=H 1Q=CY 1Q_n=CY_n 2D=ZD_n 2CLK=ZCK 2PRE=RST_n 2CLR=H 2Q=Z_n 2Q_n=Z
GDC 139 : 1G=QR_n 1A=RA2 1B=L 1Y0=RG0_n 1Y1=RG1_n 2G=GW_n 2A=d2 2B=L 2Y0=WG0_n 2Y1=WG1_n
ADC 139 : 1G=L 1A=A14 1B=A15 1Y0=NOPROG 1Y1=NODATA 2G=Q1b_n 2A=SCK 2B=Q2b 2Y1=q0_n
FFL 30 : {' '.join(f'{p}=R{i}' for i, p in enumerate('ABCDEFGH'))} Y=FFL_n
FFH 30 : {' '.join(f'{p}=R{8+i}' for i, p in enumerate('ABCDEFGH'))} Y=FFH_n
'''
OUT = {'374': r'Q\d', '154': r'Y\d+', '161': r'Q[A-D]|RCO', '138': r'Y\d', '157': r'\dY', '151': r'[YW]', '74': r'\dQ(_n)?', '139': r'\dY\d', '30': 'Y'}
chips = {n: (t, dict(x.split('=') for x in p.split())) for n, t, p in re.findall(r'^(\w+) (\d+) : (.+)$', CHIPS, re.M)}
def logic(t, p, v):
    """IC 1 個の出力。p = 足 → 線、v = 線 → 値"""
    x = lambda k: {'H': 1, 'L': 0}.get(p.get(k, 'L'), None) if p.get(k, 'L') in 'HL' else v[p[k]]; num = lambda ks: sum(x(k) << i for i, k in enumerate(ks))
    if t == '154': return {f'Y{i}': int(x('G1') or x('G2') or num('ABCD') != i) for i in range(16)}
    if t == '138': return {f'Y{i}': int(not x('G1') or x('G2A') or x('G2B') or num('ABC') != i) for i in range(8)}
    if t == '157': return {f'{i}Y': 0 if x('G') else x(f'{i}{"B" if x("SEL") else "A"}') for i in range(1, 5)}
    if t == '151': y = 0 if x('G') else x(f'D{num("ABC")}'); return {'Y': y, 'W': 1 - y}
    if t == '139': return {f'{h}Y{i}': int(x(f'{h}G') or x(f'{h}A') + 2*x(f'{h}B') != i) for h in (1, 2) for i in range(4)}
    if t == '30': return {'Y': 1 - all(x(k) for k in 'ABCDEFGH')}
def pins_match():
    """足の表から計算した線が、制御の機械（ctl16.Machine）の使った値と同じか。機械は命令モデルと照合ずみ"""
    assert Counter(t for t, _ in chips.values()) == Counter({k.split('74x')[1]: n for k, n in Counter({}).items()} or {'374': 2, '154': 2, '161': 2, '138': 1, '157': 3, '151': 4, '74': 1, '139': 2, '30': 2}) and len(chips) == sum(ctl16.MSI.values())
    rnd = random.Random(1656); seen = 0; words = [(isa16.enc(ctl16.G[g], fn, x, d, (s >> 1 & 1) if g in ('IN', 'OUT', 'EXT') else n, s)) for g, fn, n in isa16.OPS.values() for d in range(8) for s in range(8) for x in (0, 1) if not (x and g in ('SHF', 'MUL')) and (g != 'MUL' or (d, s) == (0, 2))]
    for w in words + [rnd.randrange(65536) for _ in range(3000)]:
        c = ctl16.Machine({0x20: w, 0x21: rnd.choice((0x4000, 0x9F00, rnd.randrange(65536)))}); c.pc, c.r = 0x20, [rnd.choice((0, W16, 0x4000, 0x7FFE, rnd.randrange(65536))) for _ in range(8)]; c.s, c.a, c.b, c.x, c.c, c.z, c.at = *(rnd.randrange(65536) for _ in range(4)), rnd.randrange(2), rnd.randrange(2), 0x20
        while True:
            m = c.look(3); fn = c.ir >> 8 & 15; v = m | {n: c.ir >> i & 1 for i, n in enumerate(IR)} | {f'R{i}': m['R'] >> i & 1 for i in range(16)} | dict(CY=c.c, CY_n=1 - c.c, Z=c.z, Z_n=1 - c.z, S15=c.s >> 15, S0=c.s & 1, A14=m['ma'] >> 14 & 1, A15=m['ma'] >> 15, SCK=0, Q1b_n=1, Q2b=1)
            S = (8 | v['U0_n'] << 1 | v['U0']) if v['OVR'] else fn; ra = c.ir & 7 if not v['T1_n'] else c.ir >> 4 & 7
            v |= {f'RA{i}': ra >> i & 1 for i in range(3)} | {f'S{h}{i}': S >> i & 1 for h in 'LH' for i in range(4)} | dict(CN_n=(1 - c.c) if not v['G2_n'] else S >> 3, FILL=1 - v['FILL_n'], CI=v['COUT'] if v['G4_n'] else c.s & 1 if fn & 1 else c.s >> 15, q0_n=1)
            v |= {f'RG{i}_n': int(v['QR_n'] or ra >> 2 != i) for i in (0, 1)} | {f'WG{i}_n': int(v['GW_n'] or c.ir >> 6 & 1 != i) for i in (0, 1)}
            for n, (t, p) in chips.items():
                for k, y in (logic(t, p, v) or {}).items():
                    if k in p: assert v[p[k]] == y, (n, k, p[k], f'{w:04X}', c.cnt)
            seen += 1
            if not c.phase() or c.cnt == 0: break
    q = [logic('139', {k: {'2G': 'g', '2A': 'a', '2B': 'b'}.get(k, 'L') for k in ('1G', '1A', '1B', '2G', '2A', '2B')}, dict(g=1 - a, a=int(not (a or b)) ^ 1, b=b))['2Y1'] for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
    assert q == [1, 0, 1, 1]                                                              # (Q1, Q2) = q3・q0・q1・q2。q0 の間だけ L
    print(f'## 1. 足の表\nゲートのほか {len(chips)} 個の足の表から計算した線が、制御の機械の {seen:,} 位相（命令表の全命令と、でたらめな語 3,000）で一致。74x139 は 4 つの半分（読む組・書く組・番地の区切り・q0）で空き無し')

# ---- 2. 線ごとの電流。mA は L、uA は H
TTL = (0.4, 20)                                                                           # 制御の板のゲートと 74x シリーズの入力の上限（案）。LS・ALS・HC・HCT が入り、F・S・AS は入らない
PIN = {('161', 'LOAD'): (1.2, 40), ('161', 'ENT'): (1.2, 40), ('161', 'CLK'): (0.6, 40), ('161', 'CLR'): (0.6, 20), ('74', '1CLR'): (0.8, 40), ('74', '2PRE'): (0.8, 40), ('157', 'SEL'): (1.0, 40)}   # 個別の足。hw/elec の F161A・ALS74A・AS157 と、LS の 2 倍の入力が入る値
SEND = defaultdict(lambda: (8, 400)) | {'154': (4, 4000), '374': (24, 2600), 'SX': (20, 1000), 'CNX': (20, 1000), '161': (20, 1000), '244': (24, 3000)}   # 送る側に求める保証。書いてないものは 8 mA・400 uA（ALS・LS のゲート）
L8 = req16.s8.LIMIT; CARD = lambda sig, card: L8[sig][card]
SLOT = (3.2, 160)                                                                         # 16 だけのスロットの制御線 1 本・1 枚あたりの枠（案）
HALF = (1.6, 80)                                                                          # 受ける IC が 1 枚に 1〜2 個だけの線
# 制御の板から外へ出る線と、受ける相手。計算の板は下位と上位の 2 枚
two = lambda f: [f, f]
EXT = {**{f'SL{i}': [CARD('IR8-11', 'alu8')] for i in range(4)}, **{f'SH{i}': [CARD('IR8-11', 'alu8')] for i in range(4)}, 'M': [CARD('M', 'alu8')], 'MH': [CARD('M', 'alu8')], 'CN_n': [CARD('CN_n', 'alu8')],
       'RA0': two(SLOT), 'RA1': two(SLOT), 'RG0_n': two(SLOT), 'RG1_n': two(SLOT), 'WA0': two(SLOT), 'd1': two(SLOT), 'WG0_n': two(SLOT), 'WG1_n': two(SLOT),
       'SHCK': two(HALF), 'SMR': two(HALF), 'SML': two(HALF), 'SB_n': two(HALF), 'BLE': two(HALF), 'XCK': two(HALF), 'SELX': two(CARD('IR12-15', 'bsel')), 'FILL': [HALF], 'FILLR': [HALF],
       'c2': [CARD('IR0-3', 'ram'), *two(HALF)], 'c3': [CARD('IR0-3', 'ram')], 'c4': [CARD('IR0-3', 'ram')], 'c5': [CARD('IR0-3', 'ram')], 'RWR_n': [CARD('WR_n', 'ram')], 'DOEL_n': [HALF], 'DOEH_n': [HALF], 'PRL': [HALF], 'PRH': [HALF], 'U7_n': two(HALF),
       'SHM': two(CARD('SEL_MUL', 'rsel')), 'TOP': [CARD('P0-7', 'rsel')], 'RRELL': [CARD('IN', 'rsel')], 'RRELH': [CARD('IN', 'rsel')],
       'PCE': two(SLOT), 'PCL_n': two(SLOT), 'SPE_n': two(SLOT), 'UP': two(SLOT), 'PCR_n': two(HALF), 'PCA_n': two(HALF), 'SP_n': two(HALF), 'EA_n': two(HALF),
       'MRD_n': [HALF], 'B245_n': [HALF], 'WEQ': [(0.01, 310)], 'OSTB_n': [CARD('OSTB_n', 'io')], 'HC_n': [CARD('INRD_n', 'io')], 's0': [HALF], 's1': [HALF], 's2': [HALF], 'N': [HALF], 'T0_n': [TTL], 'STOP': [TTL]}   # WEQ は、受け側の引き下げ 10 kΩ に 3.0 V で 300 uA と、HCT の入力
def table(gate=TTL, show=True, merge=()):
    """線ごとの (送る側の種類, 送れる量, 自分の板の受け, 外の受け)。merge = 2 本に分けた線を 1 本に戻して見る組"""
    src, own = {}, defaultdict(list); ren = dict(merge)
    for o, t, a, _ in ctl16.parse(ctl16.NET) + ctl16.parse(ctl16.LATE) + ctl16.parse(ctl16.CLOCK):
        src.setdefault(o, t); full = {'00': 2, '32': 2, '10': 3, '11': 3}[t]; ins = a.split()
        for i, n in enumerate(ins + [ins[-1]]*(full - len(ins))): own[{'q12': 'Q2b', 'CAP_n': 'CAPb_n'}.get(n, n)].append(gate)   # 余った足は同じ線につなぐので、その分も数える
    for c, (t, p) in chips.items():
        for k, n in p.items():
            if re.fullmatch(OUT[t], k): assert n not in src, n; src[n] = 'SX' if c[:2] == 'SX' else c if c == 'CNX' else t
            elif n not in 'HL': own[n].append(PIN.get((t, k), gate))
    ext = defaultdict(list) | {k: list(v) for k, v in EXT.items()}
    for a, b in ren.items(): ext[b] += ext.pop(a)
    add = lambda v: tuple(round(sum(x), 3) for x in zip(*v)) if v else (0, 0); rows = {n: (t, SEND[t], add(own[n]), add(ext[n]), len(own[n])) for n, t in src.items() if n not in ren}
    into = {n: (add(v), len(v)) for n, v in own.items() if n not in src}; return rows, into
over = lambda r: r[2][0] + r[3][0] > r[1][0] + 1e-9 or r[2][1] + r[3][1] > r[1][1] + 1e-9
use = lambda r: max((r[2][0] + r[3][0])/r[1][0], (r[2][1] + r[3][1])/r[1][1])
def loads():
    rows, into = table(); bad = [n for n, r in rows.items() if over(r)]; assert not bad, [(n, rows[n]) for n in bad]
    lines = lambda ns, rs: '、'.join(f'{n} {rs[n][2][0] + rs[n][3][0]:.1f}/{rs[n][2][1] + rs[n][3][1]:.0f}（送る側 {rs[n][1][0]}/{rs[n][1][1]}）' for n in ns)
    top = sorted(rows, key=lambda n: -use(rows[n])); hist = Counter(min(int(use(r)*4), 3) for r in rows.values())
    print(f'\n## 2. 制御の板が送る {len(rows)} 本（うち外へ出るもの {sum(r[3] != (0, 0) for r in rows.values())} 本）。L mA／H uA\n全部が、送る側に求める保証に収まる。使う割合: 25% まで {hist[0]} 本、50% まで {hist[1]} 本、75% まで {hist[2]} 本、100% まで {hist[3]} 本\n重い順に 12 本: ' + lines(top[:12], rows))
    one = table(merge=(('MH', 'M'),))[0]; print('M を 1 個のゲートで 2 枚へ送ると: ' + lines(['M'], one) + ('。**足りない**' if over(one['M']) else '')); assert over(one['M'])
    weak = {n: r for n, r in rows.items() if r[0] in ('SX', 'CNX', '161')}; small = {n: (t, (8, 400), a, b, k) for n, (t, _, a, b, k) in weak.items()}; print('74x157・151・161 を 8 mA・400 uA の品種にすると足りないもの: ' + lines([n for n in small if over(small[n])], small))
    for name, g in (('F（0.6/20）', (0.6, 20)), ('S（2.0/50）', (2.0, 50))): r = table(g)[0]; x = [n for n in r if over(r[n])]; print(f'ゲートの入力を {name} の品種にすると、足りない線が {len(x)} 本: ' + '、'.join(x[:14]) + ('…' if len(x) > 14 else ''))
    hc = {n: (t, (4, 4000), a, b, k) for n, (t, _, a, b, k) in rows.items() if t in ('00', '10', '11', '32', '30')}; x = [n for n in hc if over(hc[n])]; print(f'ゲートを HC・HCT（出力 4 mA）にすると、足りない線が {len(x)} 本: ' + '、'.join(x)); free = [n for n in hc if n not in x]; print(f'HC・HCT でもよいゲートは {len(free)} 個')
    print('外から制御の板へ入る線の受け: ' + '、'.join(f'{n} {l:.1f}/{h:.0f}' for n, ((l, h), _) in sorted(into.items()) if not re.fullmatch(r'R\d+', n)) + f'、R の 1 本 {into["R0"][0][0]:.1f}/{into["R0"][0][1]:.0f}'); return rows, into

# ---- 3. 板へ配る線と、結果の線・読出し線の枠
def spread(into):
    k = lambda n: into[n][0]; plus = lambda *v: tuple(round(sum(x), 2) for x in zip(*v)); acc = CARD('ACK', 'acc'); pc = tuple(2*(a + b) for a, b in zip((1.2, 80), (1.2, 80)))   # 自分の板の 161 ×4 と 169 ×4
    eight = {'SCK 計算の下位': acc, 'SCK 計算の上位': acc, 'SCK 制御': k('SCK'), 'SCK 自分の板（PC・SP）': plus(pc, TTL), 'CAPb_n 制御': k('CAPb_n'), 'Q2b 制御': k('Q2b'), 'RST_n 制御': k('RST_n'), 'RST_n 自分の板（PC・SP）': (4*0.6 + 4*1.2, 4*20 + 4*40)}
    print(f'\n## 3. クロックの板の 74x244 の 8 本（24 mA・3,000 uA）\n' + '、'.join(f'{n} {l:.1f}/{h:.0f}' for n, (l, h) in eight.items())); assert len(eight) == 8 and all(l <= 12 and h <= 3000 for l, h in eight.values())
    print(f'ゲートの出力のまま送るもの: q2_n {k("q2_n")[0]:.1f}/{k("q2_n")[1]:.0f}、Q1b_n {k("Q1b_n")[0]:.1f}/{k("Q1b_n")[1]:.0f}（どちらも 74x00）')
    # データの線。1 bit あたり。16 だけのスロットの枠の案と、8 の枠・自分の板の受けを足す
    R = {'rsel（出していない側も含む 8 の枠）': CARD('R0-7', 'rsel'), 'レジスタ': (0.8, 40), 'X の保持': (0.4, 40), '命令語の保持と FFFF の見分け': into['R0'][0], 'PC を出すバッファの漏れ': (0.4, 40), '主記憶の 245': (0.4, 40), '入出力': CARD('R0-7', 'io'), 'ローダと点検の予備': (0.8, 40)}
    Q = {'acc': CARD('R0-7', 'acc'), 'レジスタの出力の漏れ（2 組）': (0.8, 40), 'シフトと右辺の保持': (0.8, 80), '桁の選択と積の受け': (0.8, 80)}
    E = {'alu8 の B': CARD('B0-7', 'alu8'), '番地の選択と PC の積み': (0.8, 80)}
    for name, d, (sl, sh), who in (('結果の線 R', R, (8, 400), 'rsel の保証'), ('読出し線 Q', Q, (8, 400), 'レジスタ・シフトのスロットに求める保証（案）'), ('右辺 EA', E, req16.s8.DRIVE['B'][1:], 'bsel の保証')):
        l, h = (round(sum(x), 2) for x in zip(*d.values())); print(f'{name}: {l:.1f}/{h:.0f} に対し {sl}/{sh}（{who}）。内わけ ' + '、'.join(f'{n} {a:g}/{b:g}' for n, (a, b) in d.items())); assert l <= sl and h <= sh

# ---- 4. リセット。効かせるのは数え役・PC・SP・C・Z だけで足りるか
def reset():
    print('\n## 4. リセット'); rnd = random.Random(57)
    for w in range(65536):                                                                # T0 に、命令語の保持がどんな値で居ても
        c = ctl16.Machine({0: 0x1234}); c.ir, c.sp = w, 0x8000; c.a, c.b, c.x, c.s = (rnd.randrange(65536) for _ in range(4)); c.lo, c.hi = rnd.randrange(256), rnd.randrange(256); c.r = [rnd.randrange(65536) for _ in range(8)]; r, m = c.r[:], hash(tuple(c.m)) if w % 4096 == 0 else 0
        v = c.look(2); assert not v['MWR'] and v['GW_n'] and v['RWR_n'] and not v['STOP'] and not v['CEN'] and all(v[k] for k in ('Z3_n', 'HD_n', 'U3_n', 'U6_n')), f'{w:04X}'
        assert c.phase() and (c.ir, c.pc, c.sp, c.cnt, c.c, c.z, c.r, c.ports) == (0x1234, 1, 0x8000, 1, 0, 0, r, {}) and (w % 4096 or hash(tuple(c.m)) == m), f'{w:04X}'
    print('T0 に、命令語の保持の 65,536 通りと、でたらめな左右辺・X・シフト・積の受け・レジスタを置いて 1 位相進めた。どれも IR ＝ 0 番地の語、PC ＝ 1、SP ＝ 8000 で、書込み・取り込み・止まる条件・線の取り合いは無い')
    code = isa16.asm('CALL S1 ; MOV R7,#1 ; HLT\nS1: ; CALL S2 ; MOV R6,#1 ; RET\nS2: ; EXT 0,[TABLE] ; MOV R5,#1 ; RET\n' + isa16.DIV)[0]; same = set()
    for i in range(50):
        c = ctl16.Machine(code); c.ir, c.a, c.b, c.x, c.s = (rnd.randrange(65536) for _ in range(5)); c.r[:] = [W16, 1, 2, 0, 0, 0, 0, 0]; c.run(); same.add((tuple(c.r), c.pc, c.sp, c.c, c.z, c.n, c.why))
    assert len(same) == 1; print('入れ子の CALL と割り算を、残った値を 50 通りに変えて走らせても、答えと位相の数は同じ')
    print('リセットを配る先: 制御の板の 161 ×2 と 74 ×1（C・Z）、番地とクロックの板の 161 ×4（PC を 0）と 169 ×4（SP に 8000 を積む）。計算の 2 枚と主記憶の板へは配らない。A・R0〜R7・X・ポートの値は残る（投入直後は不定。8 と同じ）')

# ---- 5. 書込みの途中で、ほかの板の 5 V が落ちたとき。番地・値・書込みの要求は、制御、番地とクロック、計算の 2 枚から来る
def rails():
    sys.path.insert(0, str(HERE.parent/'2026-12-24_ccp16_carry')); import carry16
    with contextlib.redirect_stdout(io.StringIO()): rows = carry16.power()
    print('\n## 5. 板ごとの 5 V を、容量だけで 20 us 持たせると（IC が動く下限は 4.50 V。直列の抵抗と降圧器の応答は入れていない）'); C = 220
    for n, (_, mA) in rows.items(): dv = mA*20/C/1000; print(f'{n}: 仮の枠 {mA:.0f} mA、{C} uF で {dv*1000:.0f} mV 下がる → 監視が落ちる電圧は {math.ceil(450 + dv*100)/100:.2f} V 以上に選ぶ'); assert 4.5 + dv < 4.75
if __name__ == '__main__':
    pins_match(); rows, into = loads(); spread(into); reset(); rails()
