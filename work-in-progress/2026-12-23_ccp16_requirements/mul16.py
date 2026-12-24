"""7400sCCP16 の MUL の中の動きの案（16-A33〜A35）を確かめる。論理と枠の足し算だけで、実測ではない。
使い方: リポジトリの直下で  py -3 -B work-in-progress/2026-12-23_ccp16_requirements/mul16.py　標準ライブラリのみ。外れたら assert で止まる。"""
import contextlib, io, random
import isa16, req16
from sim.ic74.ic74181 import ic74181
from sim.ic74.ic74189 import Ic74189
from sim.ic74.ic74284_285 import ic74284, ic74285
from sim.ic74.ic7489 import Ic7489
W16 = isa16.W16
EDGE = [0, 1, 2, 0xF, 0x10, 0xFF, 0x100, 0xFFF, 0x1000, 0x7FFF, 0x8000, 0xFFFE, 0xFFFF, 0xAAAA, 0x5555, 0x1234, 0x5678, 0xF0F0, 0x0F0F, 0xF000]
RND = random.Random(1616)
PAIRS = [(a, b) for a in EDGE for b in EDGE] + [(RND.randrange(65536), RND.randrange(65536)) for _ in range(1000)]

def ctl(k):
    """k 番目（0〜63）と書戻しの 1 つ目（64）の制御信号。ISA16 6 章の表と同じ式。k=0 だけは、足す代わりに X を 0 にする"""
    u, h, j = k & 7, k >> 3 & 1, k >> 4 & 3; last = k == 64; u2 = u >> 2; add = u == 0
    return dict(adr=u2 << 3 | h << 2 | j, digit=u2 << 1 | h, wr=u in (2, 5), lo=u == 3, hi=u == 6, a=u == 7, b=add and not h, shift=h == 1 and not u2, x=(add or (h == 1 and not u2)) and not last,
                s=0b1001 if add else 0b1010, m=int(not add), q='299' if add and not h else '受け' if u == 7 else 'R0' if u else '-', r1=last)

def pins(a, b, ram):
    """同じ手順を IC のピンのモデルで動かす。284・285、89・189、181 ×4（240 は反転の式）。1 位相ごとの X・A・右辺・299 を返す"""
    lo4, hi4 = Ic7489(), Ic74189(); X, S, B, A, lo, hi = 0, b, b, 0, 0, 0; out = []
    for k in range(1, 65):
        c = ctl(k); f, cn = 0, int(c['s'] >> 3)                                          # 桁上げの入力は FN の最上位の反転（L で桁上げあり）
        for n in range(4): o = ic74181(A >> 4*n & 15, X >> 4*n & 15, c['s'], c['m'], cn); f |= o.f << 4*n; cn = o.cn4
        top = int(not (cn or c['m']))                                                    # 02 の 1 回路。足すときの桁上げだけを通す
        w = f >> 1 | top << 15 if c['shift'] else f
        d, e = a >> 4*c['digit'] & 15, B & 15; p = ic74284(d, e) << 4 | ic74285(d, e)
        if c['wr'] and ram: lo4.eval(c['adr'], p & 15, 0, 0); hi4.eval(c['adr'], p >> 4, 0, 0)
        if c['lo'] or c['hi']: v = ~(hi4.eval(c['adr'], 0, 0, 1) << 4 | lo4.eval(c['adr'], 0, 0, 1)) & 255 if ram else p
        if c['lo']: lo = v
        if c['hi']: hi = v
        if c['a']: A = hi << 8 | lo
        if c['r1']: return out, w, S, [hi4.mem[n] << 4 | lo4.mem[n] for n in range(16)] if ram else None
        if c['b']: B = S
        if c['shift']: S = S >> 1 | (f & 1) << 15
        if c['x']: X = w
        out.append((X, A, B, S))

def run(a, b, ram, watch=False):
    """命令モデルで 1 回。watch なら、どの位相で止めてもレジスタ・C・Z・主記憶が元のままかを見る"""
    c = isa16.CPU(isa16.asm('MUL ; HLT')[0]); c.r[0], c.r[2], c.r[1] = a, b, 0xBEEF; c.c, c.z = 1, 0
    if not ram: c.pp = None
    if watch:
        keep = (c.r[:], 1, 0, 0x8000, c.m[:]); tick = c.tick; seen = []
        def look(): tick(); seen.append((c.r[:], c.c, c.z, c.sp, c.m) == keep)
        c.tick = look; c.run(); same = seen[:isa16.LEN['MUL']]
        assert all(same[:-2]) and not same[-2]                                           # 最後の 2 位相だけがレジスタに書く
    else: c.run()
    assert (c.r[1] << 16 | c.r[0], c.r[2]) == (a*b, b) and c.r[3:] == [0x5555]*5 and (c.c, c.z, c.sp, c.n) == (1, 0, 0x8000, isa16.LEN['MUL'] + 4), (a, b)
    return c

def answers():
    print('## 1. 答えと、途中で止めたとき')
    for a, b in PAIRS:
        for ram in (True, False): run(a, b, ram)
    for a, b in PAIRS[-40:] + [(W16, W16), (0, 0), (0x1234, 0x5678)]:
        for ram in (True, False):
            c = run(a, b, ram, True)
            if ram: assert c.pp == [(a >> 4*i & 15)*(b >> 4*j & 15) for i in range(4) for j in range(4)]
    c = run(0x1234, 0x5678, True); assert (c.pp[0], c.pp[15], c.r[1], c.r[0]) == (0x20, 0x05, 0x0626, 0x0060)
    print(f'{len(PAIRS):,} 組 × 2 構成（ram カードあり・直結）で一致。どちらも {isa16.LEN["MUL"]} 位相。最後の 2 位相の前は、どの位相で止めてもレジスタ・C・Z・SP・主記憶は元のまま')
    print('終わったあと、ram カードには 16 個の積が番地 4i＋j に残る（1234 × 5678 なら 00 番地 20、0F 番地 05）')
    # 桁の幅を 1・2 bit に縮めた同じ手順を、全部の組で確かめる
    for w in (1, 2):
        n = 1 << 4*w
        for a in range(n):
            for b in range(n): assert narrow(a, b, w)[0] == a*b
        print(f'桁を {w} bit に縮めた同じ手順: {n*n:,} 組の全部で一致')
    v, over, total = narrow(W16, W16, 4); assert v == W16*W16 and over < 1 << 17 and total <= W16
    print(f'いちばん大きい FFFF × FFFF でも、送る前の和は {over:X}（17 bit）、送らない和は {total:X}（16 bit）まで。はみ出す 1 bit は桁上げで受ける')

def narrow(a, b, w):
    """手順だけを式で書いたもの。戻り値は積、送る前の和の最大、送らない和の最大"""
    dg = lambda v, i: v >> w*i & (1 << w) - 1; x = low = over = total = 0
    for j in range(4):
        p = [dg(a, i)*dg(b, j) for i in range(4)]
        t = x + (p[2] << 2*w | p[0]); over = max(over, t); low |= (t & (1 << w) - 1) << w*j
        x = (t >> w) + (p[3] << 2*w | p[1]); total = max(total, x)
    return x << 4*w | low, over, total

def circuit():
    print('\n## 2. 制御信号の式と IC のピンのモデル')
    for a, b in PAIRS[::7] + [(W16, W16)]:
        for ram in (True, False):
            log, r1, r0, mem = pins(a, b, ram); assert (r1 << 16 | r0) == a*b, (a, b)
            c = isa16.CPU({}); c.r[0], c.r[2], c.b, c.d = a, b, b, 0; c.m_zero(); c.pp = [None]*16 if ram else None
            for k, want in enumerate(log):
                c.step(); assert (c.X, c.a, c.b, c.s) == want, (a, b, k)
            assert not ram or mem == c.pp
    print(f'284・285、89・189、181 ×4 で {len(PAIRS[::7]) + 1} 組 × 2 構成。途中の 63 位相のどれでも、X・左辺・右辺・299 が命令モデルと一致')
    print('番目（u）: 読出し線に出すもの／積／X と 299')
    for h in (0, 1):
        for u in range(8):
            c = ctl(16 | h << 3 | u); act = '積を用意' if u in (1, 4) else '積を書く' if c['wr'] else '受け（下）へ' if c['lo'] else '受け（上）へ' if c['hi'] else '左辺 ← 受け' if c['a'] else '右辺 ← 299' if c['b'] else ''
            print(f'  {"前後"[h]}半 {u}: {c["q"]:3} {("桁 " + str(c["digit"])) if 1 <= u <= 6 else "":4} {act:12} ' + (('X ← (X＋左辺)' if u == 0 else 'X ← X') + (' を 1 bit 右へ' if c['shift'] else '') if c['x'] else ''))

def others():
    print('\n## 3. ほかの足し方との比較')
    def eight(a, b):                                         # 記憶を通さず 右辺の 1 桁を 8 位相に詰める。積の受けと足し算を重ねる
        x = av = lo = hi = 0; s = bv = b; dg = lambda i: (a >> 4*i & 15)*(bv & 15)
        for k in range(1, 33):
            u = k & 7; t = x + (av if u in (0, 4) else 0)
            if u == 0: x, bv = t, s
            if u >= 4: x, s = t >> 1, s >> 1 | (t & 1) << 15
            if u in (1, 4): lo = dg(u // 4)
            if u in (2, 5): hi = dg(2 + u // 4)
            if u in (3, 6): av = hi << 8 | lo
        return x << 16 | s, 4 + 31 + 2
    def bits(a, b):                                          # 1 bit ずつ。mul カードを使わない
        x, s = 0, b
        for _ in range(16): t = x + (a if s & 1 else 0); x, s = t >> 1, s >> 1 | (t & 1) << 15
        return x << 16 | s, 4 + 16 + 2
    for a, b in PAIRS: assert eight(a, b)[0] == bits(a, b)[0] == a*b, (a, b)
    soft = isa16.asm('''EXT 0,[TABLE] ; HLT
        MULS: ; PUSH R3 ; MOV R3,#16 ; MOV R1,#0 ; SHR R0,R0
        L: ; JNC N ; ADD R1,R2
        N: ; RCR R1,R1 ; RCR R0,R0 ; DEC R3 ; JNZ L ; POP R3 ; RET
        TABLE: ; WORD MULS''')[0]
    most = 0
    for a, b in PAIRS:
        c = isa16.CPU(soft); c.r[0], c.r[2] = a, b; c.run(); assert (c.r[1] << 16 | c.r[0], c.r[2], c.r[3]) == (a*b, b, 0x5555); most = max(most, c.n - 4)
    with contextlib.redirect_stdout(io.StringIO()): per, lo, hi, _, b5, a4 = req16.power_area(); big = isa16.compare()[8][0]
    import ctl16; ctrl = ctl16.gates(False)[1] + sum(ctl16.MSI.values()) - 1; g = ctl16.GATE_CM2     # MUL の無い制御だけの個数。1 個は MUL のための 2 個目の数え役
    lo, hi = lo + 2*per, hi + 2*per                           # 計算板の片側に、右辺の保持 573 と X の保持 574 を足す（ctl16.py 4 章）
    assert ctl16.gates()[1] + sum(ctl16.MSI.values()) - ctrl == 8
    n = big.count['MUL']; rest = big.n - n*isa16.LEN['MUL']
    for name, ph, calc, ct in (('桁ごと。積を記憶に通せる（案）', isa16.LEN['MUL'], 2, 8), ('桁ごと。積を直接足すだけ', eight(1, 1)[1], 2, 8), ('1 bit ずつ。mul カードなし', bits(1, 1)[1], 0, 5), ('基本命令だけのルーチン', most, 0, 0)):
        print(f'{name}: {ph} 位相（{ph/100:.2f} ms）、分数の足し算の最大 {(rest + n*ph)*1e-5:.2f} 秒。計算板 1 枚に ＋{calc}（B5 の {(lo + calc*per)/b5:.0%}〜{(hi + calc*per)/b5:.0%}）、制御の板 ＋{ct}（{ctrl + ct} 個、B5 の {(ctrl + ct)*g/b5:.0%}、A4 の {(ctrl + ct)*g/a4:.0%}）')

def times():
    print('\n## 4. 1 位相に入るか（8 の枠の合計。使ってよいのは 1 位相の 76%）')
    ck, mem, reg, sel, mul, alu, out, z = [frame for *_, frame, _ in req16.s8.DELAY]
    for n, t in (('R0 → 桁の選択 → 積 → 記憶の入力', ck + reg + sel + mul), ('記憶の読出し → 積の受け', ck + mem), ('X と左辺の和 → 1 bit 右 → データ線 → X', ck + sel + 2*alu + out + sel), ('299 → 右辺 → ALU → R0', ck + reg + sel + sel + 2*alu + out)):
        print(f'{n}: {t:,} ns　' + '、'.join(f'{p/1000:g} us {"○" if t <= p*(1 - req16.WIRE) else "×"}' for p in req16.PHASES)); assert t <= 5000*(1 - req16.WIRE)

if __name__ == '__main__':
    answers(); circuit(); others(); times()
