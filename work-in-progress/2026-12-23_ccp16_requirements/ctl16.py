"""7400sCCP16 の制御信号の式（16-A36〜）を、ゲート 1 個ずつに書いて確かめる。論理と枠の足し算だけで、実測ではない。
使い方: リポジトリの直下で  py -3 -B work-in-progress/2026-12-23_ccp16_requirements/ctl16.py　標準ライブラリのみ。外れたら assert で止まる。"""
import contextlib, io, json, random, re
from collections import Counter
import isa16, req16
W16, G = isa16.W16, isa16.G

# 1 行が「出力 = 部品 入力…」。00・10・30 は NAND、11 は AND、32 は OR。入力が足りない足は同じ線につなぐ。_n は L で有効。末尾の * は MUL のためだけの行
# 入力: G0_n〜GF_n（74x154。群）、H0_n〜HF_n（もう 1 個の 74x154。群のうち T3 のときだけ）、U0_n〜U7_n（74x138。数え役の下 3 bit）、c0〜c7（74x161 ×2。c6・c7 は MUL の途中）、
# 命令語の bit、q0〜q3（1 位相を 4 つに分けたもの）
NET = '''
RUN = 32 c6 c7 *          ; T0_n = 32 U0_n RUN *      ; T1_n = 32 U1_n RUN *      ; T0 = 00 T0_n               ; T01 = 00 T0_n T1_n        ; T01_n = 00 T01
AR_n = 11 G1_n G2_n G3_n  ; G8B_n = 11 G8_n GB_n      ; XM_n = 11 G8B_n G5_n GF_n ; W_n = 11 G6_n G7_n GA_n    ; PCG = 00 GA_n GF_n
XM2_n = 32 XM_n U2_n      ; MRD_n = 11 T0_n T1_n XM2_n; u345_n = 11 U3_n U4_n U5_n; u456_n = 11 U4_n U5_n U6_n ; DW_n = 32 W_n u345_n      ; DE_n = 32 GF_n u456_n
MWR = 00 DW_n DE_n        ; WW_n = 32 W_n U4_n        ; WE5_n = 32 GF_n U5_n      ; WE = 00 WW_n WE5_n
PCR_n = 10 PCG MRD_n q0_n ; rr = 11 MRD_n PCR_n q0_n  ; RRELH = 00 rr             ; RRELL = 00 rr HC_n
EX2_n = 32 GF_n U2_n      ; g10 = 11 g1 g0            ; spg = 32 g3 g10           ; SPS = 11 spg EX2_n         ; PCA_n = 32 T01_n LOAD
x_n = 00 x                ; T1x_n = 32 T1_n x_n       ; PCE = 00 T0_n T1x_n       ; CA6_n = 32 GA_n U6_n       ; EX7_n = 32 GF_n U7_n      ; pcl = 11 CA6_n HB_n EX7_n
SPG_n = 11 G8B_n G7_n GA_n; SP2_n = 32 SPG_n U2_n     ; SPE_n = 11 SP2_n HF_n     ; UP = 00 G8B_n
U0h_n = 32 U0_n c3 *      ; SB_n = 11 U0h_n H4_n      ; QR_n = 10 SB_n U7_n q0_n  ; bl = 00 T1_n SB_n          ; BLE = 11 bl q12
c2_n = 00 c2 *            ; SHM_n = 00 c3 c2_n *      ; SHM = 00 SHM_n *          ; J = 00 HE_n *              ; xe = 11 MRD_n U0_n SHM_n  ; XEN = 00 xe HE_n
FN0_n = 00 FN0            ; SH2_n = 32 G4_n U2_n      ; SR2_n = 32 SH2_n FN0_n    ; SL2_n = 32 SH2_n FN0       ; SMR = 10 T1_n SR2_n SHM_n ; SML = 00 T1_n SL2_n
RUN_n = 00 RUN *          ; OVR = 00 G4_n RUN_n       ; U0 = 00 U0_n *            ; ma = 32 U0_n GE_n *        ; M = 11 AR_n ma           ; MH = 11 AR_n ma
XM = 00 XM_n              ; sx = 00 XM U2_n           ; E81_n = 00 c7 c0 *        ; sm = 00 RUN E81_n *        ; SELX = 10 x_n sx sm
a1 = 11 H0_n H3_n H4_n    ; AC3_n = 11 H1_n H2_n      ; a5 = 11 a1 AC3_n H5_n     ; Z3_n = 11 a5 HC_n          ; CEN = 00 AC3_n SH2_n
a8 = 11 a5 H8_n           ; rw_n = 32 a8 N            ; c7_n = 00 c7 *            ; RW = 10 rw_n HC_n c7_n     ; GW_n = 00 RW q2           ; e80 = 11 c7 E81_n *       ; WA0 = 32 d0 e80 *
LG = 10 W_n GE_n GF_n     ; EN3_n = 32 U3_n LG        ; EN6_n = 32 U6_n W_n       ; en = 11 EN3_n EN6_n EX7_n  ; LD_n = 11 en E81_n HE_n
wr = 00 U2_n U5_n *       ; RWR_n = 10 wr c6 q2 *     ; SP_n = 00 T01_n SPS       ; EA_n = 00 T01_n SP_n
'''
# 戻ってくる線（C・Z、桁上げ、送り出した bit、結果の線、番地）を使う行。JC・C_IN・FILL・CN_n は 74x151、NOPROG・NODATA は 74x139 の出力。
# ZL_n・ZH_n は 2 枚の rsel のゼロ、ZD_n は 16 bit のゼロで、74x74 に入れる（反転の出力が Z）
LATE = '''
PCL_n = 11 pcl JC_n       ; COUT = 00 COUT_n          ; FILLR = 00 FILL_n fr *    ; fr = 00 F0 RUN *           ; tp = 32 COUT_n M *        ; TOP = 00 tp *
FN3_n = 00 FN3            ; HLT_n = 32 H9_n FN3_n     ; ff = 32 FFL_n FFH_n       ; NOENT_n = 32 ff EX2_n      ; MRD = 00 MRD_n            ; AE0_n = 00 T0 NOPROG
AE1_n = 00 MRD A15        ; WER_n = 00 MWR NODATA     ; ZD_n = 32 ZL_n ZH_n       ; st = 11 HLT_n NOENT_n AE0_n ; STOP = 10 st AE1_n WER_n
'''
# クロックの門（16-A53）。取り込みは 2 回に分ける。CAP_n は、位相を進める最後の q3 の前半だけ L で、q3 の真ん中で立ち上がる。32 は L で有効な許可、00 は H で有効な許可から、その縁を 1 発ずつ作る。
# M と MH は同じ式。alu8 の M は 1 枚 4 mA なので、2 枚を 1 個のゲートでは駆動しきれない。下位と上位で分ける（2026-12-24_ccp16_drive/drive16.py）。
# WEQ は書込みの要求で、H で有効。主記憶の板の見張り（2026-12-24_ccp16_drive/watch16.py）が、WEQ の立上りから決まった長さだけ WE_n を L にする。
# 299 は C と端の bit を入れ替えるので、C と同じ縁で動かす（SHCK。CCK と同じ種類のゲートを 1 つ通す）。
# 左辺の保持（acc の ACK）と PC・SP・数え役は、許可を分けずに毎位相の終わり（q3 → q0。clock16.py の SCK の立上り）で動かす。左辺は使う直前の位相にいつも正しい値が来る。
# CAP_n・SCK・q0〜q3 と、止まる条件（STOP）で q2 に留める門は、2026-12-24_ccp16_clock/clock16.py にある。
# q0 のあいだは 138 を止めるので、U と H から作った信号はどれも出ない。c や命令語から直に作る線だけ、ここで止める
CLOCK = '''
q0 = 00 q0_n              ; q2 = 00 q2_n              ; CAP = 00 CAP_n            ; IRCK = 32 T0_n CAP_n       ; XCK = 00 XEN CAP         ; CCK = 00 CEN CAP
ZCK = 32 Z3_n CAP_n       ; PRL = 32 U3_n CAP_n *     ; PRH = 32 U6_n CAP_n *      ; DOEL_n = 32 c2 q0 *       ; DOEH_n = 32 c2_n q0 *
B245_n = 11 MRD_n DW_n DE_n ; OSTB_n = 32 HD_n CAP_n  ; SHCK = 00 CAP             ; DATA = 00 NODATA          ; WEQ = 11 WE q12 DATA
'''
PER = {'00': 4, '10': 3, '11': 3, '30': 1, '32': 4}
def parse(text): return [(o, t, a, bool(star)) for o, t, a, star in re.findall(r'(\w+) = (\d\d) ([\w ]+?) *(\*?)\s*(?:;|$)', text, re.M)]
def build(text, name):
    """式を Python の関数にする。前の行の出力を後の行が使えるように並べ替える"""
    rows, known, out = parse(text), set(), []; made = {r[0] for r in rows}; assert len(made) == len(rows)
    while rows:
        ready = [r for r in rows if all(i in known or i not in made for i in r[2].split())]; assert ready, rows
        for r in ready: known.add(r[0]); rows.remove(r); out.append(r)
    body = '\n'.join(f" v['{o}'] = " + (' | ' if t == '32' else ' & ').join(f"v['{i}']" for i in a.split()) + ('' if t in ('11', '32') else ' ^ 1') for o, t, a, _ in out)
    env = {}; exec(f'def {name}(v):\n{body}\n return v', env); return env[name]
early, late = build(NET, 'early'), build(LATE, 'late')

class Machine:
    """上の信号だけを見て動く機械。命令の名前も位相の表も使わない。どの線も、値を出すものが 1 つ以下かを毎位相たしかめる"""
    memo = {}
    def __init__(s, code, data=None):
        s.m = [0xDEAD]*0x8000
        for k, v in {**code, **(data or {})}.items(): s.m[k] = v
        s.r, s.a, s.b, s.x, s.s, s.pc, s.sp, s.c, s.z, s.cnt, s.ir = [0x5555]*8, 0, 0, 0, 0, 0, 0x8000, 0, 0, 0, 0
        s.n, s.lo, s.hi, s.pp, s.ports, s.why, s.qlog, s.hist = 0, 0, 0, [0]*16, {}, None, Counter(), []
    def signals(s, q=2):
        k = s.ir, s.cnt, q; v = s.memo.get(k)
        if v is None:
            b = lambda v, i: v >> i & 1; w, c, _ = k; v = {f'G{i:X}_n': int(w >> 12 != i) for i in range(16)} | {f'H{i:X}_n': int(w >> 12 != i or c != 3) for i in range(16)} | {f'U{i}_n': int(c & 7 != i) for i in range(8)} | {f'c{i}': b(c, i) for i in range(8)}
            v |= {f'g{i}': b(w, 12 + i) for i in range(4)} | {f'FN{i}': b(w, 8 + i) for i in range(4)} | dict(x=b(w, 7), N=b(w, 3), d0=b(w, 4), LOAD=0, q0_n=1, q12=int(q == 2), q2=int(q == 2))   # 値が落ち着いたあとの q2 か q3 で見る
            v = s.memo[k] = early(v)
        return v.copy()
    def look(s, q):
        """いまの保持の中身から、線に出る値と制御信号を決める。q = 2 は書込みが開いている間、3 は閉じた後"""
        v = s.signals(q); w = s.ir; fn, d, src = w >> 8 & 15, w >> 4 & 7, w & 7
        # 読出し線。670 は 139 で 2 組のどちらか。桁の選択と積
        ra = src if not v['T1_n'] else d; q = [n for n, on in ((f'670-{ra >> 2}', not v['QR_n']), ('299', not v['SB_n']), ('積の受け', not v['U7_n'])) if on]; assert len(q) == 1, q
        Q = s.r[ra] if q[0][0] == '6' else s.s if q[0] == '299' else s.hi << 8 | s.lo
        if v['BLE']: s.b = Q                                                             # 573 は素通し
        p = (Q >> 4*(v['c2'] << 1 | v['c3']) & 15)*(s.b & 15); adr = s.cnt >> 2 & 1; adr = adr << 3 | v['c3'] << 2 | s.cnt >> 4 & 3
        if not v['RWR_n']: s.pp[adr] = p
        # bsel → alu8 ×2 → rsel ×2。181 の式は isa16（ピンのモデルと照合ずみ）と同じ
        ea = s.x if v['SELX'] else s.b; S = (8 | v['U0_n'] << 1 | v['U0']) if v['OVR'] else fn; nb = ea ^ W16
        cn_n = (1 - s.c) if not v['G2_n'] else S >> 3                                    # 151: 桁上げ付きなら C、ほかは S3
        P = s.a | (ea if S & 1 else 0) | (nb if S & 2 else 0); K = s.a & ((ea if S & 8 else 0) | (nb if S & 4 else 0)); t = P + K + 1 - cn_n
        F = ~(P ^ K) & W16 if v['M'] else t & W16; v['COUT_n'] = 1 - (t >> 16); v['F0'] = F & 1; assert v['M'] == v['MH']
        # 主記憶の番地。T0・T1 は PC。ほかは 139 の半分が SP か右辺の番地を選ぶ
        ma = [a for a, on in ((s.pc, not v['PCA_n']), (s.sp, not v['SP_n']), (ea, not v['EA_n'])) if on]; assert len(ma) == 1; ma = ma[0]; v['A15'] = ma >> 15; v['NOPROG'], v['NODATA'] = int(ma >> 14 != 0), int(ma >> 14 != 1)
        # 戻ってくる線。結果の線がそろう前と後の 2 回見る（17 bit 目 TOP は前に、FFFF かどうかは後に決まる）
        q15, q0b = s.s >> 15, s.s & 1; fill = (0, 0, s.c, s.c, 0, q15, q15, q0b)[fn & 7]; v['FILL_n'] = 1 - (fill and not v['RUN'])       # FILL の 151 は RUN で止める
        v['JC_n'] = 1 if v['H9_n'] else 1 - (1, s.z, 1 - s.z, s.c, 1 - s.c, 0, 0, 0)[fn & 7]; v['FFL_n'] = v['FFH_n'] = v['ZL_n'] = v['ZH_n'] = 1; late(v)
        # 結果の線。上下 8 bit を別に見る
        out = F >> 1 | v['TOP'] << 15 if v['SHM'] else F
        mem = s.m[ma & 0x7FFF] if not v['MRD_n'] else 0; port = s.ports.get(w & 15, 0) & 255; R = 0; own = []
        for half, rel in ((0, 'RRELL'), (8, 'RRELH')):
            o = [(n, val) for n, val, on in (('rsel', out, not v[rel]), ('主記憶', mem, not v['MRD_n']), ('PC', s.pc, not v['PCR_n']), ('ポート', port, not v['HC_n'] and not half)) if on]
            assert len(o) == 1, (o, f'{w:04X}', s.cnt); R |= (o[0][1] >> half & 255) << half; own.append(o[0][0])
        assert v['MRD_n'] or not v['MWR']; v['FFL_n'], v['FFH_n'], v['ZL_n'], v['ZH_n'] = int(R & 255 != 255), int(R >> 8 != 255), int(R & 255 != 0), int(R >> 8 != 0); late(v)
        v.update(Q=Q, R=R, ea=ea, ma=ma, adr=adr, own=own, src=q[0]); return v
    def phase(s):
        v = s.look(2); own = v['own']; d, w = s.ir >> 4 & 7, s.ir
        s.qlog[v['src'], own[0], own[1]] += 1; s.n += 1; s.hist.append((v['src'], tuple(own), 'M' if not v['MRD_n'] else 'C' if v['MWR'] else '-')); s.v = v
        if v['STOP']: assert v['GW_n'] and v['RWR_n'] and v['HD_n'] and not v['WE']; s.why = [n for n, k in (('番地', 'AE0_n'), ('番地', 'AE1_n'), ('書込み', 'WER_n'), ('HLT', 'HLT_n'), ('未登録', 'NOENT_n')) if not v[k]][0]; return False
        # q2 の終わり。書込みの窓が閉じる（主記憶、670、積の記憶、右辺の保持）
        if v['WE']: assert v['MWR'] and v['ma'] >> 14 == 1; s.m[v['ma']] = v['R']
        if not v['GW_n']: s.r[d & 6 | v['WA0']] = v['R']
        # q3 の真ん中（CAP_n の立上り）。許可のある保持だけが、いま線にある値を取り込む
        v = s.look(3); assert v['GW_n'] and v['RWR_n'] and not v['BLE']; R = v['R']; old, c, fn = s.s, s.c, w >> 8 & 15; q15, q0b = old >> 15, old & 1
        if not v['HD_n']: s.ports[w & 15] = R & 255
        if not v['Z3_n']: s.z = 1 - v['ZD_n']
        if v['CEN']: s.c = v['COUT'] if v['G4_n'] else q0b if fn & 1 else q15            # 151: SHF なら 299 から出る bit
        if not v['T0_n']: s.ir = R
        if not v['U3_n']: s.lo = s.pp[v['adr']] & 255
        if not v['U6_n']: s.hi = s.pp[v['adr']] & 255
        if v['XEN']: s.x = R
        if v['SMR'] and v['SML']: s.s = v['Q']                                           # 299 は C と端の bit を入れ替えるので、C と同じ縁（SHCK）で動かす
        elif v['SMR']: s.s = old >> 1 | (v['FILLR'] if v['RUN'] or not v['SH2_n'] else 0) << 15
        elif v['SML']: s.s = old << 1 & W16 | (0, 0, c, c, 0, q15, q15, q0b)[fn & 7]
        # 位相の終わり（SCK の立上り）。左辺・PC・SP・数え役は、取り込んだ後の値と信号で動く
        v = s.look(3)
        s.a = v['Q']; s.pc = v['ea'] if not v['PCL_n'] else s.pc + v['PCE'] & W16
        if not v['SPE_n']: s.sp = s.sp + (1 if v['UP'] else -1) & W16
        s.cnt = v['J']*0x41 if not v['LD_n'] else s.cnt + 1 & 255; return True
    def run(s, limit=2_000_000):
        s.at = 0
        while s.n < limit:
            if s.cnt == 0: s.at = s.pc
            if not s.phase(): s.where = s.at; return s
        raise AssertionError('終わらない')

def same(a, b, what):
    x, y = ((c.r, c.pc, c.sp, c.c, c.z, c.n, c.ports, c.why, c.where) for c in (a, b)); assert x == y and a.m == b.m, (what, x, y)
def pair(code, data=None, limit=2_000_000, **k):
    a, b = isa16.CPU(code, data=data), Machine(code, data)
    for c in (a, b):
        for n, v in k.items():
            if n == 'r': c.r[:] = v
            elif n == 'ports': c.ports.update(v)
            else: setattr(c, n, v)
    a.run(limit); b.run(limit); return a, b

def check():
    print('## 1. 式だけで動く機械と命令モデル')
    rnd = random.Random(1636); edge = (0, 1, 0x7FFF, 0x8000, 0xFFFF, 0x4000, 0x3FFF); val = lambda: rnd.choice(edge) if rnd.random() < .4 else rnd.randrange(65536); k = 0; stops = Counter()
    # 命令表の全命令 × 宛先 × 元 × X × C・Z。レジスタ・記憶・SP・ポートは乱数
    for name, (g, fn, n) in isa16.OPS.items():
        for d in range(8):
            for src in range(8):
                for x in (0, 1):
                    if x and g in ('SHF', 'MUL') or g == 'MUL' and (d, src) != (0, 2): continue
                    for cz in range(4):
                        nn = src >> 1 & 1 if g in ('IN', 'OUT', 'EXT') else n; w = isa16.enc(G[g], fn, x, d, nn, src); r = [val() for _ in range(8)]
                        near = lambda: rnd.choice((0x4000, 0x7FFF, 0x5000, 0x0100, 0x3FFF, 0x8000, rnd.randrange(65536)))
                        if g in ('LD', 'ST', 'JP', 'CALL', 'EXT') and rnd.random() < .8: r[src] = near()
                        code = {0x20: w, 0x21: near() if x else 0x9F00, 0x22: 0x9F00}; data = {a: rnd.choice((0x9F00, 0xFFFF, 0x20, rnd.randrange(65536))) for a in (0x4000, 0x7FFF, 0x5000, 0x0100)}; data[0x3FFF] = 0x9F00
                        a, b = isa16.CPU(code, data=data), Machine(code, data)
                        for c in (a, b): c.pc, c.sp, c.r[:], c.c, c.z = 0x20, 0x8000 if g not in ('POP', 'RET') else rnd.choice((0x7FFF,)), r, cz & 1, cz >> 1; c.ports.update({i: 0x11*i for i in range(16)})
                        step(a, b, (name, f'{w:04X}')); stops[a.why] += 1; k += 1
    print(f'全 {len(isa16.OPS)} 命令、{k:,} 組で、レジスタ・PC・SP・C・Z・主記憶・ポート・位相の数・止まり方が一致。途中で止まったのは ' + '、'.join(f'{w} {n:,}' for w, n in sorted((x for x in stops.items() if x[0]), key=str)))
    # 続けて動かす。DIV、入れ子の CALL、分数の足し算、MUL
    code = isa16.asm('EXT 0,[TABLE]\nHLT\n' + isa16.DIV)[0]
    for h, l, v in [(h, l, v) for h in edge for l in edge for v in edge] + [tuple(rnd.randrange(65536) for _ in range(3)) for _ in range(100)]:
        a, b = pair(code, r=[l, h, v] + [0x5555]*5); same(a, b, (h, l, v)); k += 1
    a, b = pair(isa16.asm('CALL S1 ; MOV R7,#1 ; HLT\nS1: ; CALL S2 ; MOV R6,#1 ; RET\nS2: ; EXT 0,[TABLE] ; MOV R5,#1 ; RET\n' + isa16.DIV)[0], r=[W16, 1, 2] + [0]*5); same(a, b, 'CALL')
    for to in (0x3FFF, 0x4000, 0x7FFF, 0x8000, 0xC000):                                    # プログラムの領域の外へ跳んだら、命令を読む位相で止まる
        a, b = pair({**isa16.asm(f'JMP {to}')[0], 0x3FFF: 0x9F00}); same(a, b, to); assert a.why == ('HLT' if to == 0x3FFF else '番地')
    mul = isa16.asm('MUL ; HLT')[0]; import mul16
    for x, y in mul16.PAIRS[::5]:
        a, b = pair(mul, r=[x, 0xBEEF, y] + [7]*5); same(a, b, (x, y)); assert b.pp == a.pp and b.r[1] << 16 | b.r[0] == x*y
    code, _ = isa16.Gen(8).build(); log = Counter()
    for q in (req16.cases(random.Random(16))[0], (1, 3, 1, 6)):
        a, b = pair(code, {isa16.BUF[n]+i: w for n, v in zip('ABCD', q) for i, w in enumerate(isa16.words(v, 4))}); same(a, b, q); log += b.qlog; big = a if q[0] != 1 or q[1] != 3 else big
    print(f'DIV {7**3 + 100} 組、CALL の入れ子、MUL {len(mul16.PAIRS[::5])} 組（ram カードに残る積も）、分数の足し算 2 組（{big.n:,} 位相と {a.n:,} 位相）も一致。どの位相でも、読出し線と結果の線に値を出すものはちょうど 1 つ')
    # 命令表に無い語も入れて、線の取り合いと、区切りの外への書込みが無いことだけを見る
    words = 0; seen = set()
    for w in range(65536):
        key = w & 0xFF88 | (w & 0x70 and 0x10) | (w & 7 and 1)
        if key in seen: continue
        seen.add(key); c = Machine({0x20: w, 0x21: 0x4000, 0x22: 0x9F00}); c.pc = 0x20; before = c.m[:0x4000]; c.at = 0x20
        for _ in range(80):
            if not c.phase() or c.cnt == 0: break
        assert (c.cnt == 0 or c.why) and c.m[:0x4000] == before, f'{w:04X}'; words += 1
    print(f'命令表に無い語も含む {words:,} 通りで、線の取り合いも 4000 番地より下への書込みも無く、必ず次の命令へ進むか止まる')
    return log

def step(a, b, what):
    """1 命令だけ進めて比べる"""
    a.why = b.why = None
    try:
        a.at = a.pc; a.drv = 'M'; g, a.fn, a.x_, a.d, a.nw, a.s_ = isa16.dec(a.m[a.pc]); a.g = isa16.GN[g]; a.pc += 1; a.tick(); a.b = a.r[a.s_]
        if a.x_: a.X = a.rd(a.pc); a.pc += 1
        a.tick()
        for ph in isa16.SEQ[a.g]:
            for op in ph: a.ops[op]()
            a.tick()
    except isa16.Stop as e: a.why = e.args[0]; a.n += 1
    b.at = b.pc
    while b.phase():
        if b.cnt == 0: break
    x, y = ((c.r, c.sp, c.c, c.z, c.n, c.ports, c.why) for c in (a, b)); assert x == y and a.m == b.m and (a.why or a.pc == b.pc), (what, x, y, a.pc, b.pc)

def isa16_quiet(): return contextlib.redirect_stdout(io.StringIO())

# ---- 2. IC の数。ゲートは上の行を部品ごとに詰めたもの。ほかは 1 行に 1 つの役目
MSI = {'命令語の保持 74x374': 2, '群と、群×T3 の解読 74x154': 2, '数え役 74x161': 2, '位相の解読 74x138': 1, '読む番号の切替 74x157': 1, 'ALU の機能の差し替え 74x157': 2,
       '条件・桁上げ・C・送り込む bit 74x151': 4, 'C・Z 74x74': 1, '読む組・書く組・区切り・q0 74x139': 2, 'FFFF を見分ける 74x30': 2}
def gates(mul=True):
    n = Counter(t for _, t, _, m in parse(NET) + parse(LATE) + parse(CLOCK) if mul or not m); return n, sum(-(-v//PER[t]) for t, v in n.items())
def count():
    (n, ic), (n0, ic0) = gates(), gates(False); m = sum(MSI.values())
    print('\n## 2. 制御に要る IC\nゲート ' + '、'.join(f'74x{t} {v} 回路' for t, v in sorted(n.items())) + f' = {sum(n.values())} 回路、{ic} 個（MUL が無ければ {sum(n0.values())} 回路、{ic0} 個）')
    print(f'ほかに {m} 個: ' + '、'.join(f'{k} ×{v}' for k, v in MSI.items())); print(f'合わせて {ic + m} 個。MUL の分は、ゲート {ic - ic0} 個と数え役 1 個'); return ic + m

# ---- 3. 板をまたぐ線。塊: L・H 計算の下位と上位、C 制御、K クロックと表示、a・b PC・SP・PC を出すバッファの下位と上位、s・t 番地の選択の下位と上位、M 主記憶、P 入出力の別基板
LINES = [('結果 R0〜7', 8, 'LCaMP'), ('結果 R8〜15', 8, 'HCbM'), ('右辺の番地 EA0〜7', 8, 'Las'), ('右辺の番地 EA8〜15', 8, 'Hbt'), ('PC・SP の出力 0〜7', 16, 'as'), ('PC・SP の出力 8〜15', 16, 'bt'),
         ('主記憶の番地 0〜7', 8, 'sM'), ('主記憶の番地 8〜13', 6, 'tM'), ('主記憶の番地 14・15', 2, 'tMC'), ('alu8 の桁上げ', 1, 'LH'), ('上位の桁上げ', 1, 'HC'), ('最下位の桁上げ入力', 1, 'CL'),
         ('S0〜S3 下位', 4, 'CL'), ('S0〜S3 上位', 4, 'CH'), ('M 下位', 1, 'CL'), ('M 上位', 1, 'CH'), ('読む番号・書く番号と組', 8, 'CLH'), ('SHCK・BLE・XCK・SELX', 4, 'CLH'), ('299 の S0・S1・出力、積の受けの出力', 4, 'CLH'), ('右送りの選択', 1, 'CLH'),
         ('結果の線を放す 下位・上位', 1, 'CL'), ('〃', 1, 'CH'), ('ゼロ 下位', 1, 'LC'), ('ゼロ 上位', 1, 'HC'), ('F0・299 の右端', 2, 'LC'), ('299 の左端', 1, 'HC'), ('左送りの入口', 1, 'CL'), ('右送りの入口・17 bit 目', 2, 'CH'),
         ('299 どうし', 2, 'LH'), ('F8（下位の右送りへ）', 1, 'HL'), ('桁の選択 h', 1, 'CLH'), ('桁を出す 下位・積の受け 下位', 2, 'CL'), ('桁を出す 上位・積の受け 上位・記憶の番地 3・書込み', 6, 'CH'), ('R0 の桁', 4, 'LH'), ('積', 8, 'LH'), ('読み戻した積', 8, 'LH'),
         ('PC・SP の数え・積み・向き・出力', 5, 'Cab'), ('PC・SP の桁上げ', 2, 'ab'), ('番地の元（PC・SP・右辺）', 3, 'Cst'), ('主記憶の読み・書き・245', 3, 'CM'), ('位相の終わり SCK（左辺の保持 ACK も）', 1, 'KCLHab'), ('リセット', 1, 'KCab'), ('見張りが異常を見つけた', 1, 'MK'), ('区切り Q1_n・Q2・q2_n と、取り込みの CAP_n', 4, 'KC'), ('命令の切れ目 T0', 1, 'CK'), ('停止の要求・ローダへ渡す', 2, 'CKM'), ('電源と書込みの許可', 2, 'KM'),
         ('ポートの番号と合図', 6, 'CP')]
GATE_CM2 = 132*89/100/13                                                                 # 8 の ctrl カード（13 個）の 1 個あたり
CLOCK_IC = 15                                                                            # 2026-12-24_ccp16_clock/clock16.py の 4 章で数えた、クロックと表示の IC
def boards():
    with isa16_quiet(): per, _, _, _, b5, a4 = req16.power_area()
    cards = {k: a*b/100 for k, (a, b) in dict(alu8=(81,63), acc=(72,49), bsel=(94,51), rsel=(94,67), ram=(94,42)).items()}
    ctl = count(); calc = sum(cards.values()) + 9*per                                    # 9 個 = 670 ×4、299、573、X の保持、257、574。mul か ram は大きい方の ram で見る
    area = dict(L=calc, H=calc, C=ctl*GATE_CM2, K=CLOCK_IC*GATE_CM2, a=5*per, b=5*per, s=4*per, t=4*per, M=24*per, P=0); size = {'B5': b5, 'A4': a4}
    print(f'\n## 3. 板の分け方\n塊の面積: 計算の片側 {calc:.0f} cm2、制御 {ctl} 個 {area["C"]:.0f}（8 の ctrl カードと同じ 1 個 {GATE_CM2:.2f}）、クロックと表示 {CLOCK_IC} 個 {area["K"]:.0f}（同じ広さ）、番地まわり 18 個 {18*per:.0f}、主記憶（保護 16 を含む）24 個 {area["M"]:.0f}。ほかは 1 個 {per:.2f}')
    before = 4 + 15 + 8 + 2 + 8; same_ = ctl + CLOCK_IC + 10                                    # 前の見込みは 命令語の保持・制御とクロックと LED・PC と SP・PC のバッファ・MUL
    print(f'前の見込み {before} 個と同じ範囲（制御＋クロックと表示＋PC・SP・PC のバッファ）で数え直すと {same_} 個。MUL をやめても制御だけで {ctl - 6} 個、B5 の {(ctl - 6)*GATE_CM2/b5:.0%}')
    # 線の数え方では、制御を 2 枚に切る案 5 は面積だけを見る（切り口のぶん、またぐ信号は案 1 より増える）
    plans = {'0 前の案の 4 枚': 'L:B5 H:B5 CKab:A4 stM:B5', '1 番地とクロックを 1 枚にして 5 枚。制御だけ A4': 'L:B5 H:B5 C:A4 Kabst:B5 M:B5', '2 番地も 8 bit ずつ計算の板へ、4 枚とも A4': 'Las:A4 Hbt:A4 C:A4 KM:A4', '3 案 1 の制御も B5': 'L:B5 H:B5 C:B5 Kabst:B5 M:B5'}
    for name, plan in plans.items():
        bs = [x.split(':') for x in plan.split()]; where = {c: i for i, (g, _) in enumerate(bs) for c in g} | {'P': 'P'}; cross = 0; pins = Counter()
        for n, w, at in LINES:
            on = {where[c] for c in at} - {'P'}
            if len(on) > 1: cross += w; pins.update({i: w for i in on})
        fill = [sum(area[c] for c in g)/size[z] for g, z in bs]; avg = sum(size[z] for _, z in bs)/len(bs)/b5
        print(f'{name}: またぐ信号 {cross} 本、いちばん多い板 {max(pins.values())} 本、平均 B5 の {avg:.2f} 倍、合計 {sum(size[z] for _, z in bs):,.0f} cm2　' + '、'.join(f'{g} {z} {f:.0%}（{pins[i]} 本、60 極が {-(-pins[i]//30)} 組）' for i, ((g, z), f) in enumerate(zip(bs, fill))))
    print(f'クロックと表示も 8 のカードの平均の広さ（1 個 {per:.2f}）で見ると、案 1 の番地とクロックの板は {((CLOCK_IC + 18)*per)/b5:.0%}')
    c2 = 13*GATE_CM2; tot = sum(area.values()); print(f'4 5 枚とも B5。制御の 13 個を番地の板へ、番地の選択 8 個を主記憶の板へ: 制御 {(area["C"] - c2)/b5:.0%}、番地 {(area["K"] + 10*per + c2)/b5:.0%}、主記憶 {(area["M"] + 8*per)/b5:.0%}。5 枚の平均 {tot/5/b5:.0%}（8 の母板は 69%）')


# ---- 4. スロットの一覧。（名前, 計算板 1 枚か 1 か所の IC, 数, つながる線の本数）。8 のカードの本数は card.json の J1 から数える
OLD = {'alu8': 'A＝左辺、B＝右辺、IR8〜11＝S（MUL で差し替えた後）、F＝結果', 'acc': 'R の口＝読出し線 Q、A＝左辺', 'bsel': 'IR0〜7 の口＝右辺の保持、DO の口＝X、IR12 の口＝SELX、B＝右辺', 'rsel': 'F の口＝ALU、P の口＝1 bit 右へずらした ALU、SEL_MUL の口＝SHM、IN の口＝結果の線を放す、R＝結果の線',
       'mul': 'A＝R0 の桁、B＝299 の下 4 bit、P＝積', 'ram': 'IR0〜3 の口＝番地 4 本、A の口＝積、DO＝読み戻した積'}
NEW = [('レジスタ（670 ×4）', 2, 4, dict(結果=8, 読出し線=8, 読む番号=2, 読む組=2, 書く番号=2, 書く組=2)), ('シフトと右辺の保持（299・573）', 2, 2, dict(読出し線=8, 右辺=8, 選択=2, 出力=1, 端の出入り=4, 桁送りの時計=1, 取込み=1)),
       ('X の保持（574）', 2, 1, dict(結果=8, X=8, 取込み=1)), ('桁の選択と積の受け（257・574）', 2, 2, dict(読出し線=8, 積=8, 桁=4, 選択=1, 桁の出力=1, 取込み=1, 受けの出力=1)),
       ('番地 8 bit（161 ×2・169 ×2・241 か 541・選択 ×3〜4）', 2, 9, dict(結果=8, 右辺=8, 番地=8, 桁上げ=4, 数えと積み=4, 選択=3, PCを出す=1, 位相の終わり=1, リセット=1))]
def slots():
    print('\n## 4. スロットの一覧（本数は電源と GND を除く。16 専用は、用途を決めない予備 2 本を足す）')
    for c, how in OLD.items():
        sig = json.loads((req16.ROOT/f'hw/cards/{c}/card.json').read_text('utf-8'))['connector']['signals']; n = sum(x not in ('VCC', 'GND') for x in sig)
        print(f'{c} ×{1 if c in ("mul", "ram") else 2}: {len(sig)} 極、信号 {n} 本。{how}')
    for name, q, ic, w in NEW: print(f'{name} ×{q}: IC {ic} 個、信号 {sum(w.values())} ＋ 予備 2 本（' + '、'.join(f'{k} {v}' for k, v in w.items()) + '）')

# ---- 5. 1 位相の中の時間。1 位相を q0〜q3 に 4 等分し、q0 は読出し線・結果の線・記憶のどれも出さない。q3 の真ん中で取り込み、q3 の終わりで左辺・PC・SP・数え役を進めて線を放す（16-A53）
SLOW = {'00': 11, '10': 35, '11': 35, '32': 30}                                          # hw/elec にある品種のいちばん遅い値 ns。10 は資料が無いので 11 と同じとみる
STAY = SLOW['11'] + 2*SLOW['10'] + SLOW['00'] + 30 + 20                                  # 止まる条件をまとめる 11・10、clock16.py の hold_n（10）・HOLD（00）・D1/D2（157）と、保持の準備
def times():
    ck, mem, reg, sel, mul, alu, out, z = [frame for *_, frame, _ in req16.s8.DELAY]; free = req16.s8.IN_RELEASE[1]
    # 命令語だけで決まる線は q0 のうちに落ち着いている。q1 の始まりに動きだすのは、74x138 の出力 U、それを受ける 2 個目の 74x154 の出力 H、q の線
    rows = {o: (k, a.split()) for o, k, a, _ in parse(NET) + parse(CLOCK)}; memo = {}
    def at(n):
        if n in memo: return memo[n]
        if n in rows:
            k, a = rows[n]; w = max((x for x in map(at, a) if x), default=None); v = w and (w[0] + SLOW[k], w[1] + [n])
        else: v = (22, [n]) if re.fullmatch(r'U\d_n', n) else (22 + 44, [n]) if re.fullmatch(r'H._n', n) else (0, [n]) if n[0] == 'q' else None
        memo[n] = v; return v
    path_ = 'QR_n SB_n BLE SELX OVR U0 M MH SHM RRELL RRELH MRD_n PCR_n MWR WEQ B245_n PCA_n SP_n EA_n'.split()    # 値の通り道を決める線。ほかの線（取込みの許可など）は q2 までに落ち着けばよい
    late_ = max(at(n)[0] for n in rows if at(n)); slow, path = max((at(n) for n in path_ if at(n)), key=lambda v: v[0]); print(f'\n## 5. 1 位相の中の時間（8 の枠の合計。使ってよいのは、使える時間の 76%）\n制御の式のいちばん遅い道: q1 の始まりから {slow} ns（' + ' → '.join(path) + f'）。枠 {ck} ns。取込みの許可まで含めると {late_} ns で、使うのは q2（2,500 ns 後）から')
    assert slow <= ck
    longest = ck + reg + 2*sel + 2*alu + out
    need = [('T1・T2 レジスタ → 左辺・右辺の保持', ck + reg + sel, 2), ('主記憶 → 245 → IR・X', ck + mem + sel, 2.5), ('EXT T2 表の値 → FFFF を見分けて、q2 に留める', ck + mem + sel + z + STAY, 2), ('R0 → 桁の選択 → 積 → 記憶の入力', ck + reg + sel + mul, 2), ('X と左辺の和 → 1 bit 右 → X', ck + sel + 2*alu + out + sel, 2.5),
            ('ALU 2 枚 → C・Z', ck + sel + 2*alu + out + z, 2.5), ('ALU 2 枚 → 670', ck + sel + 2*alu + out, 2), ('299 → 右辺 → ALU 2 枚 → 670', longest, 2)]
    late0 = 44 + SLOW['32'] + 18 + 38                                                    # q0 の始まり（保持 Q1）→ q3_n → 板へ配る 244 → 139。線を放し始めるのはこの後
    for ph in (10000, 5000):
        q = ph//4; print(f'1 位相 {ph/1000:g} us（q ＝ {q:,} ns）: すき間 q0 {q:,} ns − 枠（放し始めるまで {late0} ＋ 制御 {ck} ＋ 放す {free}）＝ 余り {q - late0 - ck - free:,} ns、書込みの幅 {2*q:,} ns、閉じてから線が動くまで {q:,} ns、取り込んでから線が動くまで {q//2:,} ns')
        for n, t_, k in need: print(f'  {n}: {t_:,} ns / 使える {k*q*(1 - req16.WIRE):,.0f} ns（q1 から q{int(k + .5)} の{"真ん中" if k % 1 else "終わり"}） {"○" if t_ <= k*q*(1 - req16.WIRE) else "×"}')
    assert all(t_ <= k*2500*(1 - req16.WIRE) for _, t_, k in need); print(f'入る最短の 1 位相: {longest/(1 - req16.WIRE)*2/1000:g} us')

if __name__ == '__main__':
    check(); boards(); slots(); times()
