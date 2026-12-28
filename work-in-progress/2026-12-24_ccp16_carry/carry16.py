"""8 で決まったこと・机上で見えたことを、16 の幅と板の数に置き直して数える。標準ライブラリだけ。数えただけで、回路も配置も無い。審査待ち。
使い方: python -B work-in-progress/2026-12-24_ccp16_carry/carry16.py [dr1228]
8 の数は 8 の道具から読み、ここには写さない（同じ式に 8 の幅を入れると 8 の表に戻ることを確かめてから、16 の幅を入れる）。"""
import contextlib, io, json, math, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; WIP = HERE.parent; ROOT = WIP.parent; sys.dont_write_bytecode = True
sys.path[:0] = [str(WIP/'2026-12-23_ccp16_requirements'), str(WIP/'2026-12-23_pmem_sdp')]
with contextlib.redirect_stdout(io.StringIO()):
    import plan_a, ctl16, req16, run_write
    PER, CALC_L, CALC_H, _, B5, A4 = req16.power_area(); CTL = ctl16.count()
AMPS = req16.s8.AMPS; up = lambda a, b: -(-a//b); rng = lambda t: f'{t[0]}' if t[0] == t[1] else f'{t[0]}〜{t[1]}'; add = lambda *t: tuple(map(sum, zip(*t)))

# ---- 1. 書込みの保護（8 の案 A）を、番地 a bit・語 w bit で数える
def guard(a, w, echo=False):
    """{働き: ((全体の少・多), (SRAM と同じ板の少・多))}。echo = 受けた値を同じデータ線で送り返し、ローダの既にある比較で照合する形（8 には無い。比べるための案）"""
    b = a + w; hold = up(b, 8); three = 2*up(b, 4); size = 2*(up(a, 8) + up(w, 8)) + 2                 # 記録は 番地・語・それぞれの補数と、印 2 バイト（journal.py）
    record = (1 + size - 1 + 1 + 1,)*2                                                               # SRAM、バイトの切替（1 バイトは切替なし）、読み返しの比較、番地の計数
    out = {'最終段': (plan_a.BLOCKS[0][1], plan_a.BLOCKS[0][2])}                                       # 番地と語の幅によらない
    if echo: out |= {'番地と語の保持': ((hold,)*2, (hold,)*2), '持った番地をデータ線へ返す 541': ((up(a, 8),)*2, (up(a, 8),)*2)}   # 語の保持は 3 ステートの出力がそのままデータ線へ出る
    else: out |= {'番地と語の保持と照合': ((2*hold,)*2, (2*hold,)*2), '3 回送る値。送る側': ((three,)*2, (0, 0)), '3 回送る値。受ける側': ((three,)*2, (three,)*2)}
    return out | {'復旧記録': (record, record), 'パルスの見張り': ((0, 1), (0, 1))}
total = lambda g: tuple(add(*(v[k] for v in g.values())) for k in (0, 1))
def protect():
    g8 = guard(8, 16); assert [v for v in g8.values()] == [(b[1], b[2]) for b in plan_a.BLOCKS], g8     # 8 の表の 6 行がそのまま戻る
    extra = tuple(add(*(e[k] for e in plan_a.EXTRA)) for k in (1, 2)); g16, ge = guard(16, 16), guard(16, 16, True); print('## 1. 書込みの保護の IC（全体／SRAM と同じ板）')
    for n, g in (('8（番地 8・語 16）', g8), ('16 で同じ形（番地 16・語 16）', g16), ('16 で送り返す形（案）', ge)):
        t = total(g); m = add(t[0], extra[0]), add(t[1], extra[1]); print(f'{n}: ' + '、'.join(f'{k} {rng(v[0])}／{rng(v[1])}' for k, v in g.items()) + f'。計 {rng(t[0])}／{rng(t[1])}、8 で比べている形も足すと {rng(m[0])}／{rng(m[1])}')
    assert guard(14, 16) == g16                                                                      # 番地を 14 bit に絞っても IC の数は変わらない
    return total(g16), total(ge), extra

# ---- 2. 主記憶の板に入るか。広さは 3 通り: 8 のカードの平均、制御のカードと同じ詰め方、IC だけを詰めたとき（配線の余地なし）
BASE = 8                                                                                             # 62256 ×2、245 ×2、ローダの受け口 4（ctl16.boards の 24 個から保護 16 を引いた数）
def board(g16, ge, extra):
    dens = {'8 のカードの平均': PER, '制御のカード': ctl16.GATE_CM2, 'IC だけ': plan_a.TIGHT/100}; assert 24 - 16 == BASE
    print(f'\n## 2. 主記憶の板（保護のほかに {BASE} 個）。1 個あたり ' + '、'.join(f'{k} {v:.1f} cm2' for k, v in dens.items()) + '。今の案は 24 個')
    for n, t in (('今の見込み（保護 16）', (16, 16)), ('8 と同じ形', add(g16[1], extra[1])), ('送り返す形', add(ge[1], extra[1])), ('8 と同じ形で、受ける側と記録を別の板へ', (10 + 8, 11 + 8))):
        ic = [BASE + x for x in t]; print(f'{n}: IC {rng(ic)} 個。' + '、'.join(f'{k} B5 {rng([f"{i*v/B5:.0%}" for i in ic])}・A4 {rng([f"{i*v/A4:.0%}" for i in ic])}' for k, v in dens.items()))
    six = [x - y for x, y in zip(add(g16[1], extra[1]), (10 + 8, 11 + 8))]; print(f'そのときの別の板: IC {rng(six)} 個。' + '、'.join(f'{k} B5 {rng([f"{i*v/B5:.0%}" for i in six])}' for k, v in dens.items()))
    avg = lambda a4: ((5 - a4)*B5 + a4*A4)/5/B5; print(f'5 枚の平均（B5＝1）: A4 が制御だけ {avg(1):.2f}、制御と主記憶 {avg(2):.2f}。保護だけの 6 枚目を B5 で足す {((4*B5 + A4) + B5)/6/B5:.2f}（合計は B5 {(5*B5 + A4)/B5:.2f} 枚分）')
    print(f'平均 1.00 を守る分け方（5 枚とも B5。番地の選択 8 個を主記憶の板へ）は、保護を別の板へ出しても主記憶の板が IC {10 + 8 + BASE + 8}〜{11 + 8 + BASE + 8} 個、B5 の {rng([f"{(x + BASE + 8)*PER/B5:.0%}" for x in (18, 19)])}')
    assert (BASE + g16[1][0])*ctl16.GATE_CM2 > B5                                                     # 8 と同じ形は、制御のカードの詰め方でも B5 に入らない

# ---- 3. 電源電流。資料か 8 の数えがある分だけを足し、無いものは名前を出す
def power():
    s = lambda k, *cs: sum(AMPS[c][k] for c in cs); four = ('alu8', 'acc', 'bsel', 'rsel'); each = AMPS['ctrl'][0]/13, AMPS['ctrl'][1]/13   # ctrl カードは IC 13 個
    x = 3.2 + 17*2.9, 100                                                                            # 保護: 8 の枠の計算（slot_budget README 8.12）の、HCT 級で TTL の H を受ける入力 17 本のときと、仮の割り当て。16 の回路は無い
    rows = {'計算の下位（mul あり）': [(s(k, *four, 'mul') + 4*50) for k in (0, 1)], '計算の上位（ram あり）': [(s(k, *four, 'ram') + 4*50) for k in (0, 1)],
            '制御': [CTL*each[k] for k in (0, 1)], '番地とクロック': [s(k, 'clk') + 18*each[k] for k in (0, 1)], '主記憶': [s(k, 'pmem') + x[k] for k in (0, 1)]}
    print('\n## 3. 5 V の電流 mA（今の値／8 の仮の枠）。670 は 1 個 50（SDLS193、目視は 8 の資料の担当）、制御と番地は 8 の ctrl カードの 1 個あたりの平均')
    for n, (a, b) in rows.items(): print(f'{n}: {a:.0f}／{b:.0f}')
    t = [sum(v[k] for v in rows.values()) for k in (0, 1)]; print(f'5 枚の合計: {t[0]:.0f}／{t[1]:.0f}。ほかに操作・表示とローダ（8 では 870〜880）を足すと {t[0]+870:.0f}／{t[1]+880:.0f}。入っていないもの: 299・573・574・257 の計算板 1 枚 5 個分、点の表示、動的な消費')
    worst = max(rows.values(), key=lambda v: v[1]); all_ = t[1] + 880; print(f'いちばん多い板 {worst[1]:.0f} mA。5 V を 1 つで作ると {all_/1000:.1f} A（8 の降圧器は上限 6 A、8 で見ている 4.02 A で損失 2.4 W）。板ごとなら 1 つ {worst[1]/1000:.1f} A 以下')
    loss = 5*1.45; w = lambda a: a*5 + 3.75                                                           # 1.45 W = PTN78020W の 2 A の損失（slot_budget README 8.9。TI SLTS228C p.7 の曲線）、3.75 W = 高圧の絶縁電源（同 8.2）
    assert round((w(4.02) + 2.4)/12, 1) == 2.2                                                       # 8 の表の値に戻る
    print(f'12 V 側（板ごとに降圧器 5 個、高圧の 3.75 W を含む）: 12 V で {(w(all_/1000) + loss)/12:.1f} A、9.38 V まで下がると {(w(all_/1000) + loss)/9.38:.1f} A。8 は 2.2・2.9 A')
    assert all_ > 4140                                                                               # 8 で数えたいちばん多い場合（4.14 A）を超える
    return rows

# ---- 4. 書込みの間の電圧。主記憶の板だけで 5 V を持てば、落ち方は電流に比例して小さくなる（容量だけの式。直列の抵抗とコイルは入れない）
def hold(rows):
    print('\n## 4. 5 V を保つ時間'); i8, m = 4.02, rows['主記憶'][1]/1000
    for t, mv in run_write.DROP.items(): print(f'{t} us: 8 の計算 {mv} mV（5 V 全体 {i8} A を 1 つの降圧器で持つとき。**見直し中**）→ 同じ容量で主記憶の板だけ {m:.2f} A なら約 {mv*m/i8:.1f} mV')
    for c in (220, 440, 470): print(f'容量 {c} uF だけで {m:.2f} A を持つと 20 us で {m*20/c*1000:.0f} mV、8 の停止後の段差 0.80 A なら 15 us で {.8*15/c*1000:.0f} mV')

# ---- 5. ローダ。8 の IC と、16 の幅で増える分。入れる時間
def loader():
    c8 = json.loads((WIP/'2026-12-23_loader/card.json').read_text('utf-8'))['components']; n8 = len([c for c in c8 if c['ref'][0] == 'U' and int(c['ref'][1:]) <= 20])
    more = {'番地の計数 193': 2, '番地を出す 541': 2}; print(f'\n## 5. ローダ\n8 の共通部 {n8} 個。16 で増えるもの: ' + '、'.join(f'{k} +{v}' for k, v in more.items()) + '（番地は 8 bit → 16 bit。語は 16 bit のまま）')
    for n, send in (('3 回送る形', guard(16, 16)['3 回送る値。送る側'][0][0]), ('送り返す形', 0)): lo = n8 + sum(more.values()) + 7 + send; print(f'{n}: {rng((lo + (0 if send else 2), lo + 2))} 個（手順 7、送る側 {send}、読み返しの比較 2' + ('。無くす数え方もある）' if send else '。必ず要る）'))
    assert n8 + 7 + 12 == 39                                                                          # 8 の README の下の数に戻る
    scan = 1/32768*256; key = 3*scan; print(f'1 周 {scan*1000:.2f} ms、1 つのキーの受付 3 周 {key*1000:.1f} ms。1,048 語は分数の足し算の命令モデル（isa16.py）の大きさ')
    for w in (256, 1048, 4096, 16384): print(f'{w:,} 語: 人が 1 秒に 2 個打って {w*4/2/3600:.2f} 時間、機械が受付の速さで送って {w*4*2*key/60:.1f} 分（押す・離すで 2 回）、語ごとに 1 周なら {w*scan:.0f} 秒')

# ---- 6. 寸法の決まりを 16 の板に当てる
def size():
    print('\n## 6. 寸法')
    for land in (1.80, 2.05): gap = 2.54 - land; print(f'J1 のランド {land:.2f} mm: 足の間のすき間 {gap:.2f} mm。0.20 mm ずつ離すと、間を通せる線は {max(0, gap - .4):.2f} mm まで（製造の下限 0.127 mm）' + ('' if gap - .4 >= .127 else '。**通せない**'))
    print(f'環の幅（穴 1.30 mm）: ' + '、'.join(f'ランド {l:.2f} で {(l - 1.3)/2:.3f} mm' for l in (1.80, 2.05)))
    pins = [72, 76, 86, 68, 40]; print('60 極（信号 26＋予備 3）の組: ' + '、'.join(f'{p} 本 → {up(p, 26)} 組' for p in pins) + f'。端の数 {sum(up(p, 26) for p in pins)}')

# ---- 7. 8 の 12/28 の集計（compare_1228.md）を 16 の幅で数え直す。引数 dr1228 でこの節だけを出す。どの数も未配線の見積もりを含む
def dr1228():
    r = lambda n: (n, n); sub = lambda a, b: (a[0] - b[0], a[1] - b[1]); area = lambda t, v, *b: rng([f'{x*v/sum(b):.0%}' for x in t])
    near, far = (tuple(sum(e[k][i] for e in plan_a.EXTRA) for i in (0, 1)) for k in (2, 1)); far = sub(far, near)     # slot と期限のうち、SRAM の隣／別の板
    late = {'手順と停止と見張り': r(24), '灯': r(1)}; check = (18, 24)                                                    # 手順 24 = 11＋停止 1＋見張り 1＋受け直し 6＋消去 3＋受付 2。点検 18〜24 は 8 の見積もりのまま
    def sram(a, comp):
        t, s = total(guard(a, 16)); send = r(2*up(a + 16, 4)); final = plan_a.BLOCKS[0]
        load = add(r(20), r(4 if a > 8 else 0), send, (0, 2), *late.values())                                          # 共通部 20、番地の計数と出力 +4、読み返しの比較 0〜2
        rest = add(sub(sub(t, s), send), far)                                                                        # 最終段の残りと、slot・期限の「別の板」の側
        hold = r(2*up(a + 16, 8)); core = add(final[2], hold); aux = sub(add(s, near), core)
        return dict(load=load, core=core, aux=aux, rest=rest, check=check, comp=comp, all=add(load, core, aux, rest, check, comp))
    s8, s16 = sram(8, (2, 2)), sram(16, (2, 3)); assert s8['all'] == (132, 144) and add(s8['core'], s8['aux']) == (39, 42) and s8['rest'] == (16, 17), s8   # 8 の幅なら 8 の集計と板の表に戻る
    print('\n## 7. 8 の 12/28 の集計を 16 の幅で\n### 7.1 8 が SRAM の案のとき')
    for n, d in (('8', s8), ('16', s16)): print(f'{n}: 計 {rng(d["all"])}。ローダ {rng(d["load"])}、最終段の SRAM の隣と保持 {rng(d["core"])}、受ける側と記録 {rng(d["aux"])}、**最終段などの残り {rng(d["rest"])}**、点検 {rng(d["check"])}、番地の番 {rng(d["comp"])}')
    main = add(s16['core'], s16['comp'], r(BASE + 4 + 2)); old = s16['aux']; miss = add(old, s16['rest']); full = add(miss, check); mem = add(main, full)
    print(f'主記憶の板（元からの {BASE}、窓の見張り 4、選択 2、番地の番を入れて）{rng(main)} 個、B5 の {area(main, PER, B5)}')
    for n, t in (('12-24 の数え（残りの置き場所が抜けていた）', old), ('残りも載せる。点検なし', miss), ('点検も載せる', full)):
        print(f'補助の板。{n}: {rng(t)} 個。' + '、'.join(f'{k} {area(t, PER, *b)}（制御の詰め方なら {area(t, ctl16.GATE_CM2, *b)}）' for k, b in (('B5 1 枚', [B5]), ('A4 1 枚', [A4]), ('B5 2 枚', [B5, B5]), ('A4＋B5', [A4, B5]))))
    print(f'主記憶と補助を合わせて {rng(mem)} 個')
    cpu = 3*B5 + A4                                                                                                  # 主記憶の板を除く 4 枚
    for n, b in (('B5 1＋補助 B5 1（16-D19 の仮枠）', [B5]*2), ('B5 1＋補助 B5 2', [B5]*3), ('B5 1＋補助 A4 1・B5 1', [B5, A4, B5]), ('B5 1＋補助 B5 3', [B5]*4), ('B5 1＋補助 A4 1', [B5, A4])):
        print(f'  {n}: 母板 {4 + len(b)} 枚、平均 {(cpu + sum(b))/(4 + len(b))/B5:.2f}、合計 {(cpu + sum(b))/B5:.2f}、主記憶と補助の板を均して {area(mem, PER, *b)}（制御の詰め方なら {area(mem, ctl16.GATE_CM2, *b)}）')
    print('### 7.2 8 が EEPROM の案のとき（プログラムの領域だけ EEPROM に替える形）')
    e8 = (82, 83); wide = {'番地の計数 193': 2, '番地の切替 157': 2, '番地の表示へ出す 541': 1, '番地の写し 273': 1, '番地を比べる 688': 1}
    e16 = add(e8, r(sum(wide.values()))); m = add((2, 5), r(BASE + 4 + 2)); print(f'ローダ {rng(e8)} → {rng(e16)} 個（' + '、'.join(f'{k} +{v}' for k, v in wide.items()) + f'）、B5 の {area(e16, PER, B5)}。SRAM の案のローダは {rng(s16["load"])} 個、{area(s16["load"], PER, B5)}')
    print(f'主記憶の板: 32 K × 8 を 2 個か、8 K × 8 を 4 個と選択 1 個で {rng(m)} 個、B5 の {area(m, PER, B5)}。補助の板は無し。母板 5 枚、平均 {(4*B5 + A4)/5/B5:.2f}、合計 {(4*B5 + A4)/B5:.2f}')
    m8 = add(m, r(8)); print(f'5 枚とも B5 にして、番地の選択 8 個を主記憶の板へ移すと {rng(m8)} 個、B5 の {area(m8, PER, B5)}。制御の板と番地の板は ctl16.py の案 4 のまま（77%・81%）')
    print('### 7.3 ローダの口の線（60 極 1 組に信号 26 本）'); p8 = 8 + 16 + 5; p16 = 16 + 16 + 5; assert p8 == 29        # 番地、語、RUN・RUN_SW・PWE_n・LOE_n・LBUF_n
    for n, k in (('足す前', 0), ('SRAM の案 +11', 11), ('EEPROM の案 +1', 1), ('SRAM の案 +11 と PANEL_OK', 12)): print(f'{n}: 8 は {p8 + k} 本、16 は {p16 + k} 本 → {up(p16 + k, 26)} 組（席 {26*up(p16 + k, 26)}）')
    print('主記憶の板 ↔ 補助の板: 番地 16＋語 16＋最終段を分けた線 25〜30（8 の split）= ' + f'{rng((57, 62))} 本 → {rng((up(57, 26), up(62, 26)))} 組。ローダからの 11 本も通すと {rng((68, 73))} 本 → {rng((up(68, 26), up(73, 26)))} 組。点検の線は入っていない')
    print('### 7.4 16,384 語を入れて照合する時間'); lap = 256/32768                                                     # port.py: 書く回 26 周（うち「処理中」11 周）、読み直し 15 周
    assert round(41*lap*16384/60, 1) == 87.5
    for n, ms in (('SRAM の案、「処理中」6.7 ms', 6.7), ('同 32.6 ms', 32.6), ('いまの要件の数（11 周）', 11*lap*1000), ('EEPROM の案 94 ms', 94), ('同、記録も EEPROM 125 ms', 125)): print(f'{n}: {(30*lap + ms/1000)*16384/60:.0f} 分')
    rom16(lap)

# ---- 8. 8 の本線（82 個の形。2026-12-28 の二者 DR の問い 8・11）を 16 のプログラムの領域 0000〜3FFF に当てる。解錠の番地と書換えの回数は pmem_sdp の README（AT28C64B）の値
def rom16(lap):
    import isa16
    words = 0x4000; print('### 7.5 82 個の形を 16 のプログラムの領域に当てる（8 K × 8 の組 2 つ）')
    hit = lambda top, cell: [a for a in range(top) if cell(a) in (0x1555, 0x0AAA)]
    c8 = lambda a: a | (a & 1)*0x1500 | (a >> 1 & 1)*0x0A00; assert len({c8(a) for a in range(256)}) == 256       # 8 の配線: A8・A10・A12 = PA0、A9・A11 = PA1
    assert hit(256, c8) == [0x55, 0xAA]; h16 = hit(words, lambda a: a & 0x1FFF); print('解錠の番地と重なるプログラムの番地: 8 は 0055h・00AAh、16 は ' + '・'.join(f'{a:04X}h' for a in h16) + f'（{len(h16)} 語）')
    def halts(w, c=isa16.CPU({})):
        c.m[0], c.pc, c.n, c.k, c.bus, c.why = w, 0, 0, 0, 'M', None                                              # 0 番地に置いて 1 命令だけ走らせる
        try: c.run(1)
        except AssertionError: pass
        return c.why == 'HLT'
    stop = [w for w in range(1 << 16) if halts(w)]; free = math.log2(len(stop)); print(f'停止になる語: {len(stop)} 通り（{stop[0]:04X}h〜{stop[-1]:04X}h）。自由に使えるのは {free:g} bit で、番地の {math.log2(words):g} bit に足りない')
    assert stop == list(range(0x9800, 0xA000))
    print('00 番地の書換え（1 回の書き入れで、1 語ごとに 1 回）。10 万回に届くまでの書き入れの回数: ' + '、'.join(f'{n:,} 語 {100000//n}' for n in (256, 1048, 4096, words)))
    print(f'印を初めに 1 回だけ書くなら、0 番地は印・消去・本来の語で 3 回: {100000//3:,} 回。ほかの番地は消去と本来の語で 2 回: {100000//2:,} 回')
    print(f'ローダ: 82 + 7 = 89 個は、記録を 2 個のまま（32 K × 8）としたとき。記録も 8 K × 8 なら 4 個と選択 1 個で {82 + 7 + 3} 個')
    for n, g in (('8 と同じ 4 組（記録、0 番地の印、消去、本来の語）', 4), ('0 番地の印を 1 語ごとに書かない 3 組', 3)): print(f'{n}: 1 語約 {125*g/4:.0f} ms、16,384 語の書き入れと照合で {(30*lap + .125*g/4)*words/60:.0f} 分')

if __name__ == '__main__':
    if sys.argv[1:] == ['dr1228']: dr1228(); sys.exit()
    g16, ge, extra = protect(); board(g16, ge, extra); hold(power()); loader(); size(); dr1228()
