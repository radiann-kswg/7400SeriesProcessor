"""16 の実行中の書込み（ST・CALL）が停電や番地の誤りに出会ったときの対策を比べる（16-R6・16-A23）。概算と論理だけで、実測ではない。
使い方: リポジトリの直下で  py -3 -B work-in-progress/2026-12-23_ccp16_requirements/run_write.py　標準ライブラリのみ。外れたら assert で止まる。"""
import contextlib, io
from itertools import product
import isa16

PH = 10.0                                   # 1 位相 us（16-D14）
# 8 の J10 の下がり方。power_entry3/README の「悪い側」: 止まってから 10・20 us 後の下がり mV、許可が落ちるしきい値の下端 V。負荷は 8 のもの
DROP, THRESH = {10: 8.3, 20: 24.7}, 5.040

# ---- 1. 停電が書込みの最中に当たる割合と、1 語ごとに記録を残す案の待ち時間
def loop(body, regs, words=0):
    """小さな繰返しを機械語で走らせる"""
    m = isa16.CPU(isa16.asm(body + '\nHLT')[0]); m.r[:len(regs)] = regs; m.m[0x4000:0x4000+words] = range(1, words+1); return m.run()
COPY = 'L: ; LD R3,[R0] ; ST R3,[R1] ; INC R0 ; INC R1 ; DEC R2 ; JNZ L'
def exposure():
    with contextlib.redirect_stdout(io.StringIO()): big, small, *_ = isa16.compare()[8]
    print('## 1. 計算中に電源を切ったとき、書込みの最中（WE_n が L）に当たる割合。命令は isa16.py の案')
    rec = 3*3 + 3 + 3                       # 番地・値・印を 1 語ずつ書く 3×3 ＋ 読み返し 3 ＋ 印を消す 3（D107 と同じ手順を 16 bit 幅で組んだ仮定）
    for n, m in (('分数の足し算の最大', big), ('1/3 ＋ 1/6', small), ('100 語の写し', loop(COPY, [0x4000, 0x5000, 100], 100))):
        p, st = m.n, isa16.writes(m); q = p + rec*st
        print(f'{n}: 書込み {st} 回、{p:,} 位相。1 位相ずっと L なら {st/p:.2%}（{p/st:.0f} 回に 1 回）、1 us だけ L なら {st/p/PH:.3%}。記録つきなら {p*PH/1e6:.3f} → {q*PH/1e6:.3f} 秒（{q/p:.2f} 倍）')
    for f in (1, 10, 100): print(f'  位相を毎秒 {f} 回に落として 1 位相ずっと L にすると、WE_n は {1000/f:g} ms 下がったまま')
    print(f'8 の保持（悪い側）を当てはめると、許可が落ちてから 10 us 後 {THRESH-DROP[10]/1000:.3f} V、20 us 後 {THRESH-DROP[20]/1000:.3f} V。5.00 V を切らないので、10 us の書込み 1 回は終えられる')
    assert THRESH - DROP[20]/1000 >= 5.0

# ---- 2. 領域の区切り。74x139 の残り半分に A15 と (A14 または LOAD) を入れ、Y1 だけを書込みの許可にする
NODES = ('A15_src', 'A14_src', 'A14_ram', 'A15_dec', 'A14_dec', 'LOAD', 'B', 'Y1_n')
def write(a15, a14, load, gate, fault=(None, 0)):
    """書込みの要求 1 回。戻り値は実際に書かれる領域（プログラム・データ）か None。62256 に A15 の足は無い"""
    f = lambda n, v: fault[1] if n == fault[0] else v
    a15, a14, load = f('A15_src', a15), f('A14_src', a14), f('LOAD', load)
    ram = f('A14_ram', a14)
    if gate:
        b = f('B', f('A14_dec', a14) | load)
        if f('Y1_n', int(not (f('A15_dec', a15) == 0 and b == 1))): return None
    return 'data' if ram else 'prog'
def region():
    print('\n## 2. 実行中はプログラムの領域（0000〜3FFF）に書けなくする回路')
    want = {(0,0,0): None, (0,1,0): 'data', (1,0,0): None, (1,1,0): None, (0,0,1): 'prog', (0,1,1): 'data', (1,0,1): None, (1,1,1): None}
    assert all(write(*k, True) == v for k, v in want.items())
    print('故障なし: 実行中に書けるのは 4000〜7FFF だけ、停止中のローダは 0000〜7FFF、8000 以上はどちらも書かない（8 通りとも期待どおり）')
    fold = [write(1, a, 0, False) for a in (0, 1)]; assert fold == ['prog', 'data']
    print('区切りが無いと、8000〜BFFF への書込みは 0000〜3FFF に折り返してプログラムを壊す')
    faults = [(n, v) for n in NODES for v in (0, 1)]
    ok = lambda g, a: [f'{n}={v}' for n, v in faults if (g or n in ('A14_src', 'A14_ram')) and write(*a, 0, g, (n, v)) == 'prog']
    print(f'正しいプログラム（データの領域にだけ書く）＋固着 1 か所でプログラムが壊れる: 区切りなし {ok(False,(0,1))}、区切りあり {ok(True,(0,1))}')
    assert ok(False,(0,1)) == ['A14_src=0', 'A14_ram=0'] and ok(True,(0,1)) == ['A14_ram=0']
    bad = sorted({x for a in product((0,1),(0,1)) if a != (0,1) for x in ok(True, a)})
    print(f'誤った番地に書くプログラム＋固着 1 か所: 区切りありで抜けるのは {bad}。故障が無ければ 0')
    # 停電で番地の線が崩れ、WE_n が L のまま上位 2 本がばらばらに L へ落ちる場合
    fall = [(k15, k14) for k15, k14 in product((0,1),(0,1))]
    g = lambda gate: sum(write(0 & k15, 1 & k14, 0, gate) == 'prog' for k15, k14 in fall)
    print(f'データを書いている途中で番地の線が L へ崩れる 4 通り: プログラムに書くのは 区切りなし {g(False)}、区切りあり {g(True)}（論理だけ。電圧が下がった IC の動きは含まない）')
    assert (g(False), g(True)) == (2, 0)

# ---- 3. 起動時にプログラムの合計を確かめる時間と、残したいデータを 2 面に書く時間
def check():
    print('\n## 3. 起動時の照合と、データを残す場合の 2 面の保存')
    for w in (1024, 4096, 16384):
        m = loop('L: ; LD R3,[R0] ; ADD R1,R3 ; INC R0 ; DEC R2 ; JNZ L', [0, 0, w]); assert m.r[1] == sum(m.m[:w]) & 0xFFFF
        print(f'プログラム {w:,} 語の合計: {m.n*PH/1e6:.2f} 秒（1 語 {m.n//w} 位相）')
    m = loop(COPY + ' ; ST R3,[0x5100] ; ST R3,[0x5101]', [0x4000, 0x5000, 100], 100); assert m.m[0x5000:0x5064] == m.m[0x4000:0x4064]
    print(f'盤面 100 語を 2 面の片方に写し、印を書く: {m.n*PH/1000:.0f} ms')
    # 1 語だけ壊れたときは、差が 65,536 の倍数にならないので 16 bit の合計に必ず出る
    assert all((d % 65536) for d in range(-65535, 65536) if d)

# ---- 4. データ線の駆動元。M 主記憶、C CPU 側の 245、L ローダの 541、- だれも出さない
SEQ = {f'{g}（{1+two} 語）': isa16.drivers(g, two) for g in isa16.G for two in (0, 1)} | {'ローダの書込みと読戻し': ('M-LLL-M', '...W...')}
RELEASE = {'主記憶（6264 の tOHZ。62256 は未照合）': 20, 'SN74HCT541N': 38, 'SN74AHCT541N': 12, 'SN74HCT245N': 50, 'SN74AHCT245N': 16.5}   # ns、slot_budget README 8.7 節
def bus():
    print('\n## 4. データ線を駆動する IC（1 文字が 1 位相。M 主記憶、C 245、L ローダの 541、- 空き、W 書込み）')
    for (n1, (d1, w1)) in SEQ.items():
        for n2, (d2, _) in SEQ.items():
            line = d1 + d2
            assert all(a == b or '-' in (a, b) for a, b in zip(line, line[1:])), (n1, n2, line)       # 駆動元が替わる所に必ず空きがある
        for i, x in enumerate(w1):
            if x == 'W': assert d1[i-1] == d1[i] == d1[i+1] in ('C', 'L')                            # 書く前後も同じ IC が値を出し続ける
        if n1[:2] in ('LD', 'ST', 'CA', 'EX', 'ロー') and '1 語' not in n1: print(f'{n1}: {d1}　書込み {w1}')
    print(f'{len(isa16.G)} 群の 1 語・2 語とローダの、続けて動く {len(SEQ)**2} 通りのどれでも、駆動元が替わる所に空きがある')
    worst = max(RELEASE.values())
    print(f'放すのに最大 {worst:g} ns。空き 1 位相 {PH*1000:,.0f} ns（2.5 us の母板でも 2,500 ns）の中に収まる。空きを作らず同じ縁で替えると、最大 {worst:g} ns 重なりうる')
    vih, vil = 2.4, 0.6
    for n, h, l in (('SN74HCT541N', 3.84, 0.33), ('SN74AHCT541N', 3.8, 0.44)): print(f'{n} → 62256: H の余り {h-vih:.2f} V、L の余り {vil-l:.2f} V'); assert h > vih and l < vil
    print(f'62256 → TTL 入力（H 2.0 V、L 0.8 V）: 余り {2.4-2.0:.1f}・{0.8-0.4:.1f} V。TTL の 541 で主記憶へ書くと H の余りは {2.4-vih:.1f} V')
    cm, ls = 16*2.9 + 16*1.5, 2*95
    print(f'245 ×2 の電流の上限: HCT＋AHCT {cm:.1f} mA（TTL の電圧を受ける入力 32 本の増分だけ）、LS {ls} mA。片方向の IC で両方向を作ると 4 個要り、245 なら 2 個')

if __name__ == '__main__':
    exposure(); region(); check(); bus()
