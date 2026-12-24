"""7400sCCP16 の命令表の案（16-A28〜A35）を、位相ごとに動くモデルで試す。論理だけで、遅れ・電圧・実測は含まない。
使い方: リポジトリの直下で  py -3 -B work-in-progress/2026-12-23_ccp16_requirements/isa16.py　標準ライブラリのみ。外れたら assert で止まる。"""
import random, re, sys
from collections import Counter
from fractions import Fraction
from math import gcd
import req16
sys.path.insert(0, str(req16.ROOT))
from sim.ic74.ic74181 import ic74181

W16 = 0xFFFF
G = {n: i for i, n in enumerate('LOG ARI ARC ARK SHF LD ST PUSH POP JP CALL RET IN OUT MUL EXT'.split())}   # [15:12]。74x154 の 16 本
# T0 は全命令で「IR と PC」、T1 は全命令で「B に Rs、2 語なら X に次の語」。ここは T2 から。1 区切りが 1 位相
PUSHING = ' | [SP]=A | [SP]=A WE | [SP]=A | '; PUSHPC = PUSHING.replace('=A', '=PC')                        # 戻り先は PC から結果の線へ直接出す（16-A38）
SEQ = dict(LOG='A<Rd | Rd<ALU', SHF='SHIFT | Rd<S', LD='X<[EA] | Rd<ALU', JP='- | PC<EA?', IN='- | Rd<PORT', OUT='A<Rd | PORT<ALU',
           ST='A<Rd | [EA]=A | [EA]=A WE | [EA]=A | -', PUSH='A<Rd SP-' + PUSHING + '-', CALL='SP-' + PUSHPC + 'PC<EA',
           POP='X<[SP] SP+ | Rd<ALU', RET='X<[SP] SP+ | PC<X', EXT='X<[EA] CHECK | SP-' + PUSHPC + 'PC<X',
           MUL='- | X<0' + ' | STEP'*63 + ' | R1<X+A | R0<S')                        # STEP は 1 位相。右辺の 1 桁に 16 位相で、中身は step()
for g in ('ARI', 'ARC', 'ARK'): SEQ[g] = SEQ['LOG']
SEQ = {g: [p.split() for p in s.split(' | ')] for g, s in SEQ.items()}
LEN = {g: 2 + len(s) for g, s in SEQ.items()}
assert {k: LEN[g] for k, g in dict(alu='ARI', ld='LD', st='ST', br='JP', mul='MUL').items()} == req16.COST

# 名前 -> (群, FN, 書き戻さない)
OPS = dict(NOT=('LOG',0,0), AND=('LOG',0xB,0), OR=('LOG',0xE,0), XOR=('LOG',6,0), MOV=('LOG',0xA,0), TST=('LOG',0xB,1),
           ADD=('ARI',9,0), SUB=('ARI',6,0), CMP=('ARI',6,1), CLC=('ARI',9,1), ADC=('ARC',9,0), SBC=('ARC',6,0), CPC=('ARC',6,1),
           INC=('ARK',0,0), DEC=('ARK',0xF,0), ADK=('ARK',9,0), SBK=('ARK',6,0),
           SHL=('SHF',0,0), SHR=('SHF',1,0), RCL=('SHF',2,0), RCR=('SHF',3,0), SAR=('SHF',5,0), ROL=('SHF',6,0), ROR=('SHF',7,0),
           LD=('LD',0xA,0), ST=('ST',0xF,0), PUSH=('PUSH',0xF,0), POP=('POP',0xA,0), CALL=('CALL',0xF,0), RET=('RET',0,0),
           JMP=('JP',0,0), JZ=('JP',1,0), JNZ=('JP',2,0), JC=('JP',3,0), JNC=('JP',4,0), HLT=('JP',0xF,0),
           IN=('IN',3,0), OUT=('OUT',0xF,0), MUL=('MUL',3,0), EXT=('EXT',0xF,0))

def enc(g, fn, x, d, n, s, regs=8):
    """8 本以下は 16 進 1 桁ずつが 群・FN・X と宛先・N と元。16 本は番号だけで 8 bit を使い X と N が入らないので、比較用に 18 bit で持つ"""
    if regs <= 8: return g << 12 | fn << 8 | x << 7 | d << 4 | n << 3 | s
    return g << 14 | fn << 10 | x << 9 | n << 8 | d << 4 | s
def dec(w, regs=8):
    if regs <= 8: return w >> 12, w >> 8 & 15, w >> 7 & 1, w >> 4 & 7, w >> 3 & 1, w & 7
    return w >> 14, w >> 10 & 15, w >> 9 & 1, w >> 4 & 15, w >> 8 & 1, w & 15

def asm(text, sym=None, org=0, regs=8):
    """1 行 1 命令。名札は「L:」。右側は Rn・[Rn]・#値・[番地]・番地"""
    sym = dict(sym or {}); code, fix = {}, []; pc = org
    for ln in text.replace(';', '\n').split('\n'):
        ln = ln.strip()
        if not ln: continue
        if ln.endswith(':'): sym[ln[:-1]] = pc; continue
        name, _, rest = ln.partition(' '); a = [t.strip() for t in rest.split(',')] if rest else []
        if name == 'WORD': fix.append((pc, a[0])); pc += 1; continue
        gname, fn, n = OPS[name]; d = s = x = 0
        if gname in ('IN', 'OUT', 'EXT'): v = int(a[0 if gname == 'EXT' else 1], 16); n, s = v >> 3, v & 7
        if gname in ('LOG','ARI','ARC','ARK','SHF','LD','ST','PUSH','POP','IN','OUT'): d = int(a[0][1:])
        if gname == 'MUL': s = 2                                                         # 機械語は E302。左辺 R0、右辺 R2。FN＝3 は 0 を出す（16-A37）
        src = {'JP': a[:1], 'CALL': a[:1], 'EXT': a[1:], 'IN': [], 'OUT': []}.get(gname, a[1:])
        if src and (m := re.fullmatch(r'\[?R(\d+)\]?', src[0])): s = int(m[1])
        elif src: x = 1; fix.append((pc + 1, src[0].strip('[]#')))
        assert max(d, s) < regs, ln
        code[pc] = enc(G[gname], fn, x, d, n, s, regs); pc += 1 + x
    for at, e in fix: code[at] = eval(e, {}, sym) & W16
    return code, sym

class Stop(Exception): pass
class CPU:
    def __init__(s, code, regs=8, data=None):
        s.regs, s.m = regs, [0xDEAD]*0x8000
        for k, v in {**code, **(data or {})}.items(): s.m[k] = v
        s.r, s.a, s.b, s.x, s.pc, s.sp, s.c, s.z = [0x5555]*regs, 0, 0, 0, 0, 0x8000, 0, 0    # SP は RESET で 8000。最初に積むのは 7FFF
        s.n, s.bus, s.ports, s.trace, s.ops = 0, 'M', {}, None, {n: getattr(s, f) for n, f in OPMAP.items()}
        s.count, s.k, s.lo, s.hi, s.pp = Counter(), 0, 0, 0, [None]*16                   # MUL の何番目か、積の受け 2 個、ram カード（None なら直結）
    def rd(s, a):
        s.drv = 'M'
        if a > 0x7FFF: raise Stop('番地', s.at)
        return s.m[a]
    ea = property(lambda s: s.X if s.x_ else s.b)
    def alu(s):
        """74x181 の式を 16 bit に広げたもの。桁上げ入力は ARC が C、ほかは FN の最上位の反転"""
        a, b, f = s.a, s.X if s.x_ or s.g in ('LD', 'POP') else s.b, s.fn; nb = b ^ W16
        p = a | (b if f & 1 else 0) | (nb if f & 2 else 0); q = a & ((b if f & 8 else 0) | (nb if f & 4 else 0))
        if s.g not in ('ARI', 'ARC', 'ARK'): return ~(p ^ q) & W16, None                 # M = 論理
        t = p + q + (s.c if s.g == 'ARC' else f < 8); return t & W16, t >> 16
    def a_rd(s): s.a = s.r[s.d]
    def w_alu(s):
        v, c = s.alu()
        if not s.nw: s.r[s.d] = v
        if s.g != 'POP': s.z = int(v == 0)                                               # Z は LOG・ARI・ARC・ARK・SHF・LD
        if s.g in ('ARI', 'ARC'): s.c = c                                                # C は ARI・ARC・SHF だけ
    def shift(s):
        v, left = s.b, not s.fn & 1; out = v >> 15 if left else v & 1                    # 299 は T1 で B と同じ値を取り込む
        fill = (0, s.c, v >> 15, out)[s.fn >> 1 & 3]
        s.s = (v << 1 & W16 | fill) if left else (v >> 1 | fill << 15); s.c = out
    def w_s(s):
        if not s.nw: s.r[s.d] = s.s
        s.z = int(s.s == 0)
    def x_ea(s): s.X = s.rd(s.ea)
    def x_sp(s): s.X = s.rd(s.sp)
    def sp_dec(s): s.sp = s.sp - 1 & W16
    def sp_inc(s): s.sp = s.sp + 1 & W16
    def drive(s):
        s.drv = 'C'; s.wa = s.sp if s.g in ('PUSH', 'CALL', 'EXT') else s.ea
        if not 0x4000 <= s.wa <= 0x7FFF: raise Stop('書込み', s.at)                      # 16-A24。書く前の位相で分かる
    def write(s): s.m[s.wa] = s.pc if s.g in ('CALL', 'EXT') else s.alu()[0]
    def check(s):
        if s.X == W16: raise Stop('未登録', s.at)                                        # 74x30 ×2。SP と記憶を変える前
    def pc_ea(s): s.pc = s.ea
    def pc_x(s): s.pc = s.X
    def pc_if(s):
        if s.fn & 8: raise Stop('HLT', s.at)
        if (1, s.z, not s.z, s.c, not s.c, 0, 0, 0)[s.fn]: s.pc = s.ea
    def p_in(s): s.r[s.d] = s.ports.get(s.nw << 3 | s.s_, 0) & 0xFF; s.z = int(s.r[s.d] == 0)
    def p_out(s): s.ports[s.nw << 3 | s.s_] = s.alu()[0] & 0xFF
    def m_zero(s): s.X, s.s, s.k = 0, s.b, 1                                      # 299 は T1 で右辺を取り込んである
    def step(s):
        """MUL の 1 位相。k の下 3 bit が 0〜7 番目、その上の h が前半・後半、いちばん上の 2 bit が右辺の桁 j"""
        u, h, j = s.k & 7, s.k >> 3 & 1, s.k >> 4; i = u >> 1 & 2 | h; n = 4*i + j; s.k += 1
        if 1 <= u <= 6:                                                                  # 積を 1 つ: 用意 → 記憶へ書く → 読んで受ける
            p = (s.r[s.d] >> 4*i & 15)*(s.b & 15)
            if u in (2, 5) and s.pp: s.pp[n] = p
            if u in (3, 6): v = s.pp[n] if s.pp else p; s.lo, s.hi = (v, s.hi) if u == 3 else (s.lo, v)
        t = s.X + (s.a if u == 0 else 0)                                                 # 足すのは u=0 だけ。後半の u=0〜3 は 1 bit ずつ右へ送る
        if h and u < 4: s.X, s.s = t >> 1, s.s >> 1 | (t & 1) << 15
        elif u == 0: assert t <= W16; s.X, s.b = t, s.s
        if u == 7: s.a = s.hi << 8 | s.lo
    def m_high(s): s.r[s.d | 1] = s.X + s.a
    def m_low(s): s.r[s.d] = s.s
    def nop(s): pass
    def tick(s):
        """1 位相の終わり。データ線に値を出す IC が替わるなら、間に空きが要る（16-A27）"""
        assert s.drv == s.bus or '-' in (s.drv, s.bus), (s.g, s.bus, s.drv)
        s.bus = s.drv; s.n += 1
        if s.trace is not None: s.trace.append((s.g, s.drv))
        s.drv = '-'
    def run(s, limit=2_000_000):
        ops, regs = s.ops, s.regs
        try:
            while s.n < limit:
                s.at = s.pc; s.drv = 'M'
                if s.pc > 0x3FFF: raise Stop('番地', s.at)                               # プログラムの領域の外から命令を読まない
                g, s.fn, s.x_, s.d, s.nw, s.s_ = dec(s.m[s.pc], regs); s.g = GN[g]; s.pc += 1; s.tick(); s.count[s.g] += 1
                s.b = s.r[s.s_]
                if s.x_: s.X = s.rd(s.pc); s.pc += 1
                s.tick()
                for phase in SEQ[s.g]:
                    for op in phase: ops[op]()
                    s.tick()
            raise AssertionError('終わらない')
        except Stop as e: s.why, s.where = e.args; s.n += 1                              # 止まった位相も数える
        return s
GN = list(G)
OPMAP = {'A<Rd': 'a_rd', 'Rd<ALU': 'w_alu', 'SHIFT': 'shift', 'Rd<S': 'w_s', 'X<[EA]': 'x_ea', 'X<[SP]': 'x_sp', 'SP-': 'sp_dec', 'SP+': 'sp_inc',
         '[EA]=A': 'drive', '[SP]=A': 'drive', '[SP]=PC': 'drive', 'WE': 'write', 'CHECK': 'check', 'PC<EA': 'pc_ea', 'PC<X': 'pc_x', 'PC<EA?': 'pc_if',
         'Rd<PORT': 'p_in', 'PORT<ALU': 'p_out', '-': 'nop',
         'X<0': 'm_zero', 'STEP': 'step', 'R1<X+A': 'm_high', 'R0<S': 'm_low'}

# ---- 拡張命令 DIV（32÷16）。基本命令だけで書き、R0〜R2 と C・Z のほかは変えない
DIV = '''DIV: ; CMP R1,R2 ; JC DIVX ; PUSH R3 ; MOV R3,#16
DIV1: ; SHL R0,R0 ; RCL R1,R1 ; JC DIV2 ; CMP R1,R2 ; JNC DIV3
DIV2: ; SUB R1,R2 ; INC R0
DIV3: ; DEC R3 ; JNZ DIV1 ; POP R3 ; CLC R0,#0
DIVX: ; RET
TABLE: ; WORD DIV ; WORD 65535'''

def accept():
    print('## 1. 受入例（位相ごとに動かし、データ線の空きも毎回確かめる）')
    go = lambda t, **k: CPU(asm(t + '\nHLT\n' + DIV)[0], **k)
    def regs(c, **v):
        for n, x in v.items(): c.r[int(n[1:])] = x
        return c
    c = go('MOV R0,#0x2710').run(); assert c.r[0] == 0x2710 and c.at == 2 and c.n == 4 + 4        # 1 命令 2 語 4 位相と、HLT の 4 位相
    c = go('MOV R0,#0xFFFF ; MOV R1,#0 ; ADD R0,#1 ; ADC R1,#0 ; MOV R2,#0 ; SUB R2,#1 ; SBC R1,#0').run(); assert c.r[:3] == [0, 0, 0xFFFF]
    # 4 語の足し算。番地を進める・残りを数える命令が桁上げを壊さない（16-A22）
    d = {0x4000+i: v for i, v in enumerate([0xFFFF, 0xFFFF, 0xFFFF, 0x1234])} | {0x4010+i: v for i, v in enumerate([1, 0, 0, 1])}
    c = go('MOV R0,#0x4000 ; MOV R1,#0x4010 ; MOV R2,#4 ; CLC R0,#0\nL: ; LD R3,[R0] ; LD R4,[R1] ; ADC R3,R4 ; ST R3,[R0] ; INC R0 ; INC R1 ; DEC R2 ; JNZ L', data=d).run()
    assert c.m[0x4000:0x4004] == [0, 0, 0, 0x1236] and c.r[0] == 0x4004
    for op, v, cin, want in (('RCL',0x8080,1,(0x0101,1)), ('RCR',0x0101,1,(0x8080,1)), ('SHL',0x8001,1,(2,1)), ('SHR',0x8001,1,(0x4000,1)), ('SAR',0x8002,1,(0xC001,0)), ('ROL',0x8001,0,(3,1)), ('ROR',0x8001,0,(0xC000,1))):
        c = go(f'{op} R3,R4'); regs(c, R4=v); c.c = cin; c.run(); assert (c.r[3], c.c, c.r[4]) == (*want, v), op
    c = regs(go('MUL'), R0=W16, R2=W16).run(); assert c.r[:3] == [1, 0xFFFE, W16]
    c = regs(go('MOV R5,#0x5AA5 ; OUT R5,8 ; IN R6,9'), R0=1); c.ports[9] = 0xA5; c.run(); assert c.ports[8] == 0xA5 and c.r[6] == 0xA5
    # DIV。境界の 216 組と乱数。商あふれと 0 で割る場合は R0〜R2 を保って C=1
    edge = (0, 1, 0x7FFF, 0x8000, 0xFFFE, 0xFFFF); rnd = random.Random(16); worst = 0
    code = asm('EXT 0,[TABLE]\nHLT\n' + DIV)[0]
    for h, l, v in [(h, l, v) for h in edge for l in edge for v in edge] + [tuple(rnd.randrange(65536) for _ in range(3)) for _ in range(500)] + [(1, 0xFFFF, 2), (2, 0, 2), (2, 0, 0)]:
        c = regs(CPU(code), R0=l, R1=h, R2=v).run(); keep = c.r[3:] == [0x5555]*5 and c.sp == 0x8000 and c.why == 'HLT'
        ok = [h, l, v, 1] if h >= v else [*divmod(h << 16 | l, v)[::-1], v, 0]
        assert keep and [c.r[1], c.r[0], c.r[2], c.c] == ok, (h, l, v); worst = max(worst, c.n - 4)
    # 入れ子の CALL の中から DIV を呼び、順に戻る。戻り先は 2 語の CALL の直後
    c = regs(go('CALL S1 ; MOV R7,#1 ; HLT\nS1: ; CALL S2 ; MOV R6,#1 ; RET\nS2: ; EXT 0,[TABLE] ; MOV R5,#1 ; RET'), R0=W16, R1=1, R2=2).run()
    assert c.r[:3] == [W16, 1, 2] and c.r[5:] == [1, 1, 1] and c.sp == 0x8000 and c.m[0x7FFF] == 2 and c.m[0x7FFE] == 7 and c.why == 'HLT'
    # 未登録の拡張命令は、SP・スタック・レジスタを変える前に止まる。書いてはいけない番地も同じ
    c = go('MOV R4,#0x3FFF ; EXT 1,[TABLE+1]'); before = c.m[:]; c.run(); assert (c.why, c.where, c.sp, c.m) == ('未登録', 2, 0x8000, before)
    for a in (0, 0x3FFF, 0x8000, 0xFFFF):
        c = regs(go('ST R4,[R3]'), R3=a); before = c.m[:]; c.run(); assert (c.why, c.where, c.m) == ('書込み', 0, before)
    c = go('L: ; PUSH R0 ; JMP L'); c.run(); assert c.why == '書込み' and c.sp == 0x3FFF                          # スタックのあふれ
    c = go('CMP R0,R0 ; PUSH R0 ; MOV R1,#1 ; CMP R0,R0 ; POP R2'); c.run(); assert (c.c, c.z) == (1, 1)             # POP は C・Z を変えない
    # ALU の式を 74x181 のピンのモデル 4 個と突き合わせる
    k = 0
    for g, fn in {(g, f) for g, f, _ in OPS.values() if g in ('LOG','ARI','ARC','ARK','LD','ST')}:
        for a, b in [(x, y) for x in (0, 1, 0x00FF, 0x7FFF, 0x8000, 0xFFFF) for y in (0, 1, 0x0F0F, 0x8000, 0xFFFF)]:
            for cf in (0, 1):
                c = CPU({}); c.g, c.fn, c.a, c.b, c.X, c.x_, c.c = g, fn, a, b, b, 0, cf; v, co = c.alu()
                cn = 1 - (cf if g == 'ARC' else int(fn < 8)); f = 0
                for i in range(4): o = ic74181(a >> 4*i, b >> 4*i, fn, int(co is None), cn); f |= o.f << 4*i; cn = o.cn4
                assert v == f and (co is None or co == 1 - cn), (g, fn, a, b); k += 1
    print(f'全部合格。DIV 719 組（最大 {worst} 位相）、CALL の入れ子、未登録と書込み禁止の停止、74x181 ×4 との一致 {k} 組')
    return worst

def drivers(g, two):
    """1 文字が 1 位相。データ線に値を出すもの（M 主記憶、C CPU、- 空き）と、書く位相 W"""
    d = ['M' if any(o.startswith('X<[') for o in p) else 'C' if any(o.endswith((']=A', ']=PC')) for o in p) else '-' for p in SEQ[g]]
    return 'M' + '-M'[two] + ''.join(d), '..' + ''.join('W' if 'WE' in p else '.' for p in SEQ[g])

def table():
    print('\n## 2. 命令ごとの位相（M 主記憶が出す、C CPU が出す、- 空き。1 文字が 1 位相）')
    ex = dict(LOG='AND R1,R2', LD='LD R1,[R3]', ST='ST R1,[0x4000]', PUSH='PUSH R1', POP='POP R1', JP='JMP 2', CALL='CALL 2', RET='RET', EXT='EXT 0,[8]', SHF='SHL R1,R1', IN='IN R1,0', OUT='OUT R1,0', MUL='MUL')
    for g, t in ex.items():
        c = CPU({**asm(t)[0], 8: 9}, data={0x7FFF: 2, 0x4000: 0}); c.r[3] = 0x4000; c.trace = []
        if g in ('POP', 'RET'): c.sp = 0x7FFF
        try: c.run(1)
        except AssertionError: pass
        line = ''.join(d for n, d in c.trace); assert line == drivers(g, len(asm(t)[0]) == 2)[0], (g, line)
        print(f'{t:16}{" ".join(f"{v:04X}" for v in asm(t)[0].values()):10} {len(line)} 位相  {line}')
    # 使う命令語がすべて別の値で、読み戻すと元の欄になる
    seen = {}
    for name, (g, fn, n) in OPS.items():
        for d in range(8):
            for s in range(8):
                for x in (0, 1):
                    w = enc(G[g], fn, x, d, n, s); assert dec(w) == (G[g], fn, x, d, n, s) and w < 65536
                    assert seen.setdefault(w, (g, fn, n)) == (g, fn, n), name

# ---- 3. 分数の足し算。req16.py の add_frac と同じ手順を、機械語で最後まで走らせる。v は「R3」か「番地」の置き場所
BUF = {n: 0x4000 + 16*i for i, n in enumerate('A B C D G D1 B1 X Y P NUM DEN REM U V RN ACC MISC'.split())}
class Gen:
    """レジスタの本数ごとに、変数の置き場所だけを変えて同じ手順の命令を並べる。t は作業用"""
    def __init__(s, regs):
        s.o, s.k, s.regs = [], 0, regs; mem = lambda n, k: [f'[{BUF[n]+i}]' for i in range(k)]; R = lambda a, k: [f'R{i}' for i in range(a, a+k)]
        if regs == 4:  s.t = 'R0','R1'; s.gu, s.gv, s.sh = mem('U',4), mem('V',4), 'R2'; s.rem, s.den, s.w, s.cnt, s.ptr = mem('REM',4), mem('DEN',4), 'R2', 'R3', f'[{BUF["MISC"]}]'; s.acc, s.mt = mem('ACC',3), ('R3', None)
        if regs == 8:  s.t = 'R5','R5'; s.gu, s.gv, s.sh = R(0,4), R(4,4), f'[{BUF["MISC"]+1}]'; s.rem, s.den, s.w, s.cnt, s.ptr = R(0,4), mem('DEN',4), 'R4', 'R6', 'R7'; s.acc, s.mt = R(3,3), ('R6', None)
        if regs == 16: s.t = 'R15','R14'; s.gu, s.gv, s.sh = R(0,4), R(4,4), 'R8'; s.rem, s.den, s.w, s.cnt, s.ptr = R(0,4), R(4,4), 'R8', 'R9', 'R10'; s.acc, s.mt = R(3,3), ('R6', None)
    def __call__(s, *lines): s.o += lines
    def lab(s): s.k += 1; return f'Z{s.k}'
    def op(s, name, d, v, keep=True, t=None):
        """d <- d op v。どちらも記憶にあってよい。keep=False は比べるだけ"""
        t0, t1 = t or s.t; r = d
        if d[0] == '[': s(f'LD {t0},{d}'); r = t0
        if v[0] == '[': s(f'LD {t1},{v}'); v = t1
        s(f'{name} {r},{v}')
        if d[0] == '[' and keep: s(f'ST {r},{d}')
    def sh1(s, name, d):
        if d[0] == '[': s(f'LD {s.t[0]},{d}', f'{name} {s.t[0]},{s.t[0]}', f'ST {s.t[0]},{d}')
        else: s(f'{name} {d},{d}')
    def right(s, v): [s.sh1('SHR' if i == 3 else 'RCR', v[i]) for i in (3, 2, 1, 0)]
    def left(s, v): [s.sh1('SHL' if i == 0 else 'RCL', v[i]) for i in range(4)]
    def sub(s, a, b): [s.op('SUB' if i == 0 else 'SBC', a[i], b[i]) for i in range(4)]
    def odd(s, v, yes): s.op('TST', v[0], '#1', False); s(f'JNZ {yes}')
    def copy(s, dst, src, n, t='R0', pad=0):
        if n: s(*[x for i in range(n) for x in (f'LD {t},[{BUF[src]+i}]', f'ST {t},[{BUF[dst]+i}]')])
        if pad: s(f'MOV {t},#0', *[f'ST {t},[{BUF[dst]+n+i}]' for i in range(pad)])
    def bump(s, name, v):
        if v[0] != '[': return s(f'{name} {v}')
        free = s.regs == 4; s(*([] if free else ['PUSH R0']), f'LD R0,{v}', f'{name} R0', f'ST R0,{v}', *([] if free else ['POP R0']))
    def put(s, dst, src):                                   # 置き場所どうしの写し
        for d, v in zip(dst, src):
            if d == v: continue
            if v[0] == '[' and d[0] == '[': s(f'LD {s.t[0]},{v}', f'ST {s.t[0]},{d}')
            elif v[0] == '[': s(f'LD {d},{v}')
            elif d[0] == '[': s(f'ST {v},{d}')
            else: s(f'MOV {d},{v}')
    def gcd(s):
        """U・V（0 でない）→ G。2 で割り切れるだけ右へ送り、大きい方から小さい方を引く"""
        u, v = s.gu, s.gv; both, su, sv, cmp, dif, vu, done, back, end = (s.lab() for _ in range(9)); m = lambda n: [f'[{BUF[n]+i}]' for i in range(4)]
        s('GCD:')
        s(*(['MOV R0,#0', f'ST R0,{s.sh}'] if s.sh[0] == '[' else [f'MOV {s.sh},#0'])); s.put(u, m('U')); s.put(v, m('V'))
        s(f'{both}:'); s.odd(u, sv + 'a'); s.odd(v, su); s.right(u); s.right(v); s.bump('INC', s.sh); s(f'JMP {both}')
        for lab, x in ((su, u), (sv, v)): s(f'{lab}:'); s.right(x); s(f'{lab}a:'); s.odd(x, cmp); s(f'JMP {lab}')
        s(f'{cmp}:')
        for i in (3, 2, 1, 0): s.op('CMP', u[i], v[i], False); s(f'JNZ {dif}')
        s(f'JMP {done}', f'{dif}:', f'JNC {vu}'); s.sub(u, v); s(f'JMP {su}', f'{vu}:'); s.sub(v, u); s(f'JMP {sv}')
        s(f'{done}:'); s.put(m('G'), u)
        s(f'{back}:', *([f'LD R0,{s.sh}', 'CMP R0,#0'] if s.sh[0] == '[' else [f'CMP {s.sh},#0']), f'JZ {end}'); s.left(m('G')); s.bump('DEC', s.sh); s(f'JMP {back}', f'{end}:', 'RET')
    def div(s):
        """NUM（9 語）÷ DEN（4 語）→ 商は NUM、余りは REM。上の 0 の語は飛ばし、1 bit ずつ引く"""
        r, d, w, c, p = s.rem, s.den, s.w, s.cnt, s.ptr; t = s.t[0]; skip, word, bit, take, no, end = (s.lab() for _ in range(6)); m = lambda n: [f'[{BUF[n]+i}]' for i in range(4)]
        ptr = (lambda: s(f'LD {t},{p}')) if p[0] == '[' else (lambda: None); pr = t if p[0] == '[' else p
        s('LDIV:'); s.put(d, m('DEN'))
        s(f'MOV {pr},#{BUF["NUM"]+9}'); s(*([f'ST {pr},{p}'] if p[0] == '[' else []))
        s(f'{skip}:'); s.bump('DEC', p) if p[0] != '[' else s(f'LD {t},{p}', f'DEC {t}', f'ST {t},{p}'); s(f'LD {w},[{pr}]', f'JNZ {word}a', f'CMP {pr},#{BUF["NUM"]}', f'JNZ {skip}', f'{word}a:')
        s(f'MOV {t},#0'); s(*[f'ST {t},{x}' if x[0] == '[' else f'MOV {x},#0' for x in r]); s(f'JMP {word}b')
        s(f'{word}:'); ptr(); s(f'LD {w},[{pr}]', f'{word}b:', f'MOV {c},#16')
        s(f'{bit}:', f'SHL {w},{w}'); [s.sh1('RCL', x) for x in r]; s(f'JC {take}')
        for i in (3, 2, 1, 0): s.op('CMP', r[i], d[i], False); s(f'JNC {no}', *([f'JNZ {take}'] if i else []))
        s(f'{take}:'); s.sub(r, d); s(f'INC {w}', f'{no}:', f'DEC {c}', f'JNZ {bit}')
        ptr(); s(f'ST {w},[{pr}]', f'DEC {pr}'); s(*([f'ST {pr},{p}'] if p[0] == '[' else [])); s(f'CMP {pr},#{BUF["NUM"]-1}', f'JNZ {word}'); s.put(m('REM'), r); s('RET')
    def mac(s):
        """P（9 語）＋＝ X × Y（各 4 語）。下の桁から縦に足す。0 の語は飛ばす"""
        a, t = s.acc, s.mt; s('MAC:'); s(*[f'MOV {x},#0' if x[0] != '[' else f'ST R3,{x}' for x in (a if a[0][0] != '[' else [])])
        if a[0][0] == '[': s('MOV R3,#0', *[f'ST R3,{x}' for x in a])
        for k in range(9):
            for i in range(max(0, k-3), min(4, k+1)):
                z = s.lab(); s(f'LD R0,[{BUF["X"]+i}]', f'JZ {z}', f'LD R2,[{BUF["Y"]+k-i}]', f'JZ {z}', 'MUL')
                s.op('ADD', a[0], 'R0', t=t); s.op('ADC', a[1], 'R1', t=t); s.op('ADC', a[2], '#0', t=t); s(f'{z}:')
            s(f'LD R0,[{BUF["P"]+k}]'); s.op('ADD', a[0], 'R0', t=t); s.op('ADC', a[1], '#0', t=t); s.op('ADC', a[2], '#0', t=t)
            if a[0][0] == '[': s(f'LD R3,{a[0]}', f'ST R3,[{BUF["P"]+k}]', f'LD R3,{a[1]}', f'ST R3,{a[0]}', f'LD R3,{a[2]}', f'ST R3,{a[1]}', 'MOV R3,#0', f'ST R3,{a[2]}')
            else: s(f'ST {a[0]},[{BUF["P"]+k}]', f'MOV {a[0]},{a[1]}', f'MOV {a[1]},{a[2]}', f'MOV {a[2]},#0')
        s('RET')
    def main(s):
        """a/b ＋ c/d。約分を 2 回に分ける（req16.add_frac と同じ）"""
        cp = s.copy; skip = s.lab()
        cp('U','B',4); cp('V','D',4); s('CALL GCD'); cp('DEN','G',4)
        cp('NUM','D',4,pad=5); s('CALL LDIV'); cp('D1','NUM',4); cp('NUM','B',4,pad=5); s('CALL LDIV'); cp('B1','NUM',4)
        cp('P','P',0,pad=9); cp('X','A',4); cp('Y','D1',4); s('CALL MAC'); cp('X','C',4); cp('Y','B1',4); s('CALL MAC')
        cp('NUM','P',9); s('CALL LDIV', f'LD R0,[{BUF["REM"]}]', *[x for i in (1,2,3) for x in (f'LD R1,[{BUF["REM"]+i}]', 'OR R0,R1')], f'JZ {skip}')
        cp('U','REM',4); cp('V','G',4); s('CALL GCD', f'{skip}:'); cp('DEN','G',4)
        cp('NUM','P',9); s('CALL LDIV'); cp('RN','NUM',9); cp('NUM','D',4,pad=5); s('CALL LDIV'); cp('X','B1',4); cp('Y','NUM',4); cp('P','P',0,pad=9); s('CALL MAC', 'HLT')
    def build(s): s.main(); s.gcd(); s.div(); s.mac(); return asm('\n'.join(s.o), regs=s.regs)

words = lambda v, n: [v >> 16*i & W16 for i in range(n)]
value = lambda c, n, k: sum(c.m[BUF[n]+i] << 16*i for i in range(k))
def add_frac(code, regs, a, b, c, d):
    m = CPU(code, regs, {BUF[n]+i: w for n, v in zip('ABCD', (a, b, c, d)) for i, w in enumerate(words(v, 4))}).run(); assert m.why == 'HLT', (m.why, m.where)
    return m, (value(m, 'RN', 9), value(m, 'P', 9))

def writes(m): return m.count['ST'] + m.count['PUSH'] + m.count['CALL'] + m.count['EXT']
def compare():
    print('\n## 3. 分数の足し算を機械語で走らせる。レジスタの本数で同じ手順を比べる')
    cases = req16.cases(random.Random(16)); out = {}
    for regs, some in ((8, cases), (4, cases[:21]), (16, cases[:21])):
        code, sym = Gen(regs).build(); size = max(code) + 1; best = None; tot = 0
        for q in some:
            m, r = add_frac(code, regs, *q); assert Fraction(*r) == Fraction(q[0], q[1]) + Fraction(q[2], q[3]) and gcd(*r) == 1; tot += m.n
            if best is None or m.n > best.n: best = m
            if regs == 8 and q is cases[20]: first21 = tot/21
        small, r = add_frac(code, regs, 1, 3, 1, 6); assert r == (1, 2)
        out[regs] = (best, small, size, tot/len(some))
        print(f'{regs:2} 本: {len(some)} 組の最大 {best.n:,} 位相 = 10 us で {best.n*1e-5:.2f} 秒（平均 {tot/len(some):,.0f}）、1/3＋1/6 は {small.n:,} 位相、プログラム {size} 語。最大の組は MUL {best.count["MUL"]} 回、主記憶への書込み {writes(best)} 回、読出し {best.count["LD"] + best.count["POP"] + best.count["RET"]} 回')
    print(f'最初の 21 組の平均で比べると、4 本 {out[4][3]/first21:.2f} 倍、16 本 {out[16][3]/first21:.2f} 倍（8 本を 1 とする）')
    m = out[8][0]; print(f'MUL は 1 回 {LEN["MUL"]} 位相。最大の組では全体の {LEN["MUL"]*m.count["MUL"]/m.n:.1%}')
    return out

if __name__ == '__main__':
    accept(); table(); compare()
