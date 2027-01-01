"""7400sCCP16 の表示: 小数点の移動と接頭辞の併用の規則を 3 通り並べる（机上の比べ）。

2027-01-01 の決定（16-D38）: 整数値は案 2、実数値は案 1。
同日の決定（16-D39〜D41）: 整数値どうしの割り算で割り切れなかった場合か、整数値でない値が用いられた場合は実数値。
整数値は右を 0 で埋めない。10⁻¹³〜10⁻⁶ の値は左を 0 で埋めて表示だけする。
読みを仮に置いた所: 整数値は右へ寄せて上の桁を消灯。一度実数値になった値は実数値のまま。16-D41 の値の範囲の読みは未決。
同日 12:26 の決定（16-D42）: 数は、整数値も実数値も、データとして有効数字 8 桁に収まる範囲で処理する。表示は示せる範囲で丸める。
実数値になった値が実数値のままであることは、所有者が確認した。指数の端（−13〜＋13）、8 桁を超えた整数値を実数値へ移すこと、
分数の形を持たないことは推奨で、未決。

前提（16-D35・D36）: 数字 8 桁、小数点の位置 1〜8、接頭辞は µ・m・なし・K・М の 5 段、整数部は 8 桁まで。
表示基板の種類には依らない。有効 8 桁へ四捨五入してから形を選ぶ（丸めの順は未決で、ここでは仮に置いた）。
使い方: py -3.14 rule.py
"""
from decimal import Decimal as D, Context, ROUND_HALF_UP

PRE = {-6: 'µ', -3: 'm', 0: '', 3: 'K', 6: 'М'}
NAMES = {1: '案 1 工学表記が基本', 2: '案 2 8 桁に入る間は接頭辞なし', 3: '案 3 接頭辞をなるべく小さく'}
C8 = Context(prec=8, rounding=ROUND_HALF_UP)
C40 = Context(prec=40)


def place(e, rule):
    """四捨五入後の最上位の桁の指数 e から、(接頭辞の指数, 整数部の桁数) を返す。"""
    if e < -6:
        return -6, 1                      # µ のまま、0.xxxxxxx
    if rule in (2, 3) and 0 <= e <= 7:    # 8 桁に入る間は接頭辞なしで、小数点だけ動かす
        return 0, e + 1
    if rule == 3 and e >= 8:              # 入る中でいちばん小さい接頭辞
        p = 3 if e <= 10 else 6
        return p, e - p + 1
    if e >= 9:                            # М のまま、整数部を 4〜8 桁へ伸ばす
        return 6, e - 5
    p = 3 * (e // 3)                      # 工学表記。整数部は 1〜3 桁
    return p, e - p + 1


def show(v, rule):
    if v == 0:
        return '0'
    if v < 0:                             # 符号は別の管。絶対値で形と桁数を決める
        return '-' + show(-v, rule)
    r = C8.plus(v)                        # 有効 8 桁へ四捨五入
    e = r.adjusted()
    if e >= 14:
        return '範囲の外（上）'
    p, k = place(e, rule)
    src = r if e >= -6 else v             # 10⁻⁶ 未満は、元の値を小数 7 桁へ丸める
    s = C40.divide(src, D(10) ** p).quantize(D(1).scaleb(-(8 - k)), rounding=ROUND_HALF_UP)
    if s == 0:
        return '範囲の外（下。0 に丸まる）'
    t = f'{s:f}'
    sig = len(t.replace('.', '').lstrip('0'))
    return f'{t} {PRE[p]}'.rstrip() + ('' if e >= -6 else f'（有効 {sig} 桁）')


def show_kind(v, is_int):
    """16-D38: 整数値は案 2（小数点を優先）、実数値は案 1（接頭辞を優先）。小数部の 0 は出す形で書く（未決）。"""
    return show(v, 2 if is_int else 1)


CASES = [
    ('14', D(14)), ('0.125', D('0.125')), ('1÷3', C40.divide(D(1), D(3))),
    ('1500', D(1500)), ('65,535', D(65535)), ('1,500,000', D(1500000)),
    ('99,999,999', D(99999999)), ('99,999,999.5', D('99999999.5')),
    ('100,000,000', D(10) ** 8), ('2,147,483,647', D(2 ** 31 - 1)),
    ('4,294,967,295', D(2 ** 32 - 1)), ('999.999996', D('999.999996')),
    ('99,999,999 М', D(99999999) * D(10) ** 6), ('9.99999995×10¹³', D('9.99999995e13')),
    ('2⁶⁴−1', D(2 ** 64 - 1)), ('10⁻⁶', D('1e-6')), ('10⁻⁷', D('1e-7')), ('10⁻⁹', D('1e-9')),
    ('1.5×10⁻¹³', D('1.5e-13')), ('4×10⁻¹⁴', D('4e-14')),
]

# 手で書き下した例（規則の文から直接。計算の式からは作っていない）
EXPECT = [
    (D(1500), 1, '1.5000000 K'), (D(1500), 2, '1500.0000'), (D(1500), 3, '1500.0000'),
    (D(10) ** 8, 1, '100.00000 М'), (D(10) ** 8, 2, '100.00000 М'), (D(10) ** 8, 3, '100000.00 K'),
    (D(2 ** 32 - 1), 2, '4294.9673 М'), (D(99999999), 2, '99999999'),
    (D('0.125'), 2, '125.00000 m'), (D('1e-9'), 1, '0.0010000 µ（有効 5 桁）'),
    (D(10) ** 14, 1, '範囲の外（上）'), (D('4e-14'), 2, '範囲の外（下。0 に丸まる）'),
]


def is_int_value(crit, v, tag_int, exact):
    """整数値を見分ける基準（未決）。1 = 数の種類の印、2 = 正確で分母が 1、3 = 有効 8 桁へ丸めて小数部が無い。"""
    if crit == 1:
        return tag_int
    if crit == 2:
        return exact and v == v.to_integral_value()
    r = C8.plus(v)
    return r == r.to_integral_value()


def show_int(v, zeros):
    """整数値の小数部の 0（未決）。1 = 出す、2 = 出さず右へ寄せる、3 = 出さず左へ寄せる。_ は消灯。8 桁に入る値だけ。"""
    if zeros == 1:
        return show(v, 2)
    if v < 0:                             # 符号は別の管。数字 8 桁の外に置く
        return '-' + show_int(-v, zeros)
    d = f'{v:f}'
    assert '.' not in d and len(d) <= 8
    return d.rjust(8, '_') if zeros == 2 else d.ljust(8, '_')


# 基準の例: (名前, 値, 数の種類の印が整数値か, 正確か, 基準 1〜3 で出る形)。形は手で書き下した
SEQ = [
    ('1500', D(1500), True, True, ('1500.0000', '1500.0000', '1500.0000')),
    ('1500.5', D('1500.5'), False, True, ('1.5005000 K', '1.5005000 K', '1.5005000 K')),
    ('1501', D(1501), False, True, ('1.5010000 K', '1501.0000', '1501.0000')),
    ('1501÷3', D(1501) / D(3), False, True, ('500.33333', '500.33333', '500.33333')),
    ('1501（3 を掛けて戻る）', D(1501), False, True, ('1.5010000 K', '1501.0000', '1501.0000')),
    ('6000÷3（正確に 2000）', D(2000), False, True, ('2.0000000 K', '2000.0000', '2000.0000')),
    ('近似の 1500', D(1500), False, False, ('1.5000000 K', '1.5000000 K', '1500.0000')),
    ('近似の 1499.99999999', D('1499.99999999'), False, False, ('1.5000000 K', '1.5000000 K', '1500.0000')),
]
EXPECT_ZERO = [(D(1500), ('1500.0000', '____1500', '1500____')), (D(14), ('14.000000', '______14', '14______')),
               (D(99999999), ('99999999', '99999999', '99999999'))]


def d39_is_int(op, a, a_int, b, b_int):
    """16-D39: 整数値どうしの割り算で割り切れなかった場合か、整数値でない値が用いられた場合は実数値。加減乗除だけ。"""
    assert op in '+-*/'
    if not (a_int and b_int):
        return False
    return a % b == 0 if op == '/' else True


def show_d(v, is_int):
    """16-D38・D40・D41 の形。整数値は 8 桁に入る間、右を 0 で埋めない（右へ寄せ、上の桁は消灯と読んだ）。"""
    if is_int and abs(v) < 10 ** 8:
        return show_int(v, 2)
    return show_kind(v, is_int)


def run(start, steps):
    """(値, 整数値か) から始め、(演算, 相手の値, 相手が整数値か) を順に当てる。"""
    v, k = start
    for op, b, b_int in steps:
        k = d39_is_int(op, v, k, b, b_int)
        if op == '/':                     # 選んだ演算だけを評価する（相手が 0 の足し算で割り算をしない）
            v = C40.divide(v, b)
        else:
            v = v + b if op == '+' else v - b if op == '-' else v * b
    return v, k


H = D('0.5')
# 16-D39〜D41 の例: (名前, 始めの値, 演算の並び, 整数値か, 出る形)。形は手で書き下した
D39 = [
    ('1500 を入れる', (D(1500), True), [], True, '____1500'),
    ('0.5 を足す（1500.5）', (D(1500), True), [('+', H, False)], False, '1.5005000 K'),
    ('もう一度 0.5 を足す（1501）', (D(1500), True), [('+', H, False), ('+', H, False)], False, '1.5010000 K'),
    ('6000÷3', (D(6000), True), [('/', D(3), True)], True, '____2000'),
    ('1501÷3', (D(1501), True), [('/', D(3), True)], False, '500.33333'),
    ('7÷2 に 2 を掛ける（7）', (D(7), True), [('/', D(2), True), ('*', D(2), True)], False, '7.0000000'),
    ('99,999,999 に 1 を足す', (D(99999999), True), [('+', D(1), True)], True, '100.00000 М'),
    ('1.25×10⁻⁷', (D('1.25E-7'), False), [], False, '0.1250000 µ（有効 7 桁）'),
]


def data8(v):
    """16-D42: データは有効数字 8 桁。四捨五入で丸める。"""
    return C8.plus(v)


def in_range(v):
    """推奨（未決）: 十進の指数は −13〜＋13。"""
    return v == 0 or -13 <= v.adjusted() <= 13


THIRD = data8(C40.divide(D(1), D(3)))
# 16-D42 の推奨の形の例: (名前, 持っている値, 整数値か, 出る形)。形は手で書き下した
D42 = [
    ('1÷3', THIRD, False, '333.33333 m'),
    ('1÷3 に 3 を掛ける', data8(THIRD * 3), False, '999.99999 m'),
    ('99,999,999 に 2 を足す（8 桁を超える）', data8(D(99999999) + 2), False, '100.00000 ' + PRE[6]),
    ('4,294,967,295', data8(D(2 ** 32 - 1)), False, '4294.9673 ' + PRE[6]),
    ('1.2345678×10⁻⁷', D('1.2345678E-7'), False, '0.1234568 ' + PRE[-6] + '（有効 7 桁）'),
    ('最大 9.9999999×10¹³', D('9.9999999E13'), False, '99999999 ' + PRE[6]),
    ('最小 1.0000000×10⁻¹³', D('1.0000000E-13'), False, '0.0000001 ' + PRE[-6] + '（有効 1 桁）'),
]

# 16-D38 の形。手で書き下した例
EXPECT_D38 = [
    (D(1500), True, '1500.0000'), (D(1500), False, '1.5000000 K'), (D('1500.5'), False, '1.5005000 K'),
    (D(9003), True, '9003.0000'), (D(9003), False, '9.0030000 K'),
    (D(999), True, '999.00000'), (D(999), False, '999.00000'),
]
D38_CASES = [('14', D(14)), ('999', D(999)), ('1500', D(1500)), ('65,535', D(65535)), ('99,999,999', D(99999999)),
             ('100,000,000', D(10) ** 8), ('4,294,967,295', D(2 ** 32 - 1))]

if __name__ == '__main__':
    for v, is_int, want in EXPECT_D38:
        assert show_kind(v, is_int) == want, (v, is_int, show_kind(v, is_int), want)
    for name, v, tag, exact, want in SEQ:
        got = tuple(show_kind(v, is_int_value(c, v, tag, exact)) for c in (1, 2, 3))
        assert got == want, (name, got, want)
    for v, want in EXPECT_ZERO:
        assert tuple(show_int(v, z) for z in (1, 2, 3)) == want, (v, want)
    for name, start, steps, want_int, want in D39:
        v, k = run(start, steps)
        assert (k, show_d(v, k)) == (want_int, want), (name, k, show_d(v, k), want)
    for e in range(-6, 14):               # 2 つの形が分かれるのは、1000 以上 10⁸ 未満（指数 3〜7）だけ
        assert (place(e, 1) != place(e, 2)) == (3 <= e <= 7), e
    for v, rule, want in EXPECT:
        assert show(v, rule) == want, (v, rule, show(v, rule), want)
    for r in NAMES:                       # 境目: 形は e だけで決まるので、同じ値に規則ごとの形は 1 つ
        for e in range(-6, 14):
            p, k = place(e, r)
            assert p in PRE and 1 <= k <= 8 and e == p + k - 1, (r, e, p, k)
    print('| 値 | ' + ' | '.join(NAMES.values()) + ' |')
    print('|---|---|---|---|')
    for name, v in CASES:
        print(f'| {name} | ' + ' | '.join(show(v, r) for r in NAMES) + ' |')
    print()
    print('| 値 | 整数値（案 2） | 実数値（案 1） |')
    print('|---|---|---|')
    for name, v in D38_CASES:
        print(f'| {name} | {show_kind(v, True)} | {show_kind(v, False)} |')
    print()
    print(f'手で書いた例 {len(EXPECT) + len(EXPECT_D38)} 件と一致。整数値と実数値の形が分かれるのは指数 3〜7 だけ。')
    print()
    print('| 値 | 基準 1 | 基準 2 | 基準 3 |')
    print('|---|---|---|---|')
    for name, v, tag, exact, want in SEQ:
        print(f'| {name} | ' + ' | '.join(show_kind(v, is_int_value(c, v, tag, exact)) for c in (1, 2, 3)) + ' |')
    print()
    print(f'基準の例 {len(SEQ)} 件、小数部の 0 の例 {len(EXPECT_ZERO)} 件も、手で書いた形と一致。')
    print()
    print('| 操作 | 種類 | 表示 |')
    print('|---|---|---|')
    for name, start, steps, want_int, want in D39:
        v, k = run(start, steps)
        print(f"| {name} | {'整数値' if k else '実数値'} | {show_d(v, k)} |")
    print()
    print(f'16-D39〜D41 の例 {len(D39)} 件も、手で書いた種類と形に一致。')
    # 負の値と、相手が 0 の演算（形は手で書き下した。符号は数字 8 桁の外）
    assert show_d(D(-99999999), True) == '-99999999'
    assert show_d(D(-1500), True) == '-____1500'
    assert show_d(D('-1500.5'), False) == '-1.5005000 K'
    assert show_d(D('-1E-13'), False) == '-0.0000001 ' + PRE[-6] + '（有効 1 桁）'
    assert run((D(1), True), [('+', D(0), True), ('-', D(0), True), ('*', D(0), True)]) == (D(0), True)
    print('負の値 4 件と、相手が 0 の足し算・引き算・掛け算も、手で書いた形に一致。')
    assert THIRD == D('0.33333333') and data8(THIRD * 3) == D('0.99999999')
    assert data8(D(99999999) + 2) == D('1.0000000E+8')
    assert in_range(D('1E-13')) and in_range(D('9.9999999E13'))
    assert not in_range(D('1E14')) and not in_range(D('9.9999999E-14'))
    print()
    print('| 値 | 持っている値（8 桁） | 表示 |')
    print('|---|---|---|')
    for name, v, k, want in D42:
        assert data8(v) == v and in_range(v), name
        assert show_d(v, k) == want, (name, show_d(v, k), want)
        print(f'| {name} | {v:E} | {show_d(v, k)} |')
    print()
    print(f'16-D42 の推奨の形の例 {len(D42)} 件も、手で書いた形に一致。持てる数の両端は、8 桁と接頭辞で示せる。')
    print(f'手で書いた例 {len(EXPECT)} 件と一致。3 案とも、指数 −6〜13 で整数部 1〜8 桁に入り、接頭辞は 5 段のどれか')
