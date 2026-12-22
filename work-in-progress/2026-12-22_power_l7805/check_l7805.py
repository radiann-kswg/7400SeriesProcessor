"""L7805 で 12 V から 5 V を作る案の計算（所有者 2026-12-22 の検討案）。審査前。

数字の出どころ
- 負荷: ../2026-12-22_order/power.py（左 1.530＋J11 0.380、右 0.910＋J12・13 0.500）と
  entry2_review の左 0.12 A。どれも資料の最大値を足した見積もりで、実測ではない。
- L7805: ST DS0422 Rev 38（2025-02）表 1・2・3・10 と 6.1 節。文字で読んだ段階で、頁の目視は未了。
- 入口の降下（線・ヒューズ・スイッチ 0.15 Ω、D1 0.55 V）は power_entry2/check_power.py と同じ仮定。
"""
import math
import sys

LEFT, LEFT_J11, LEFT_LED = 1.530, .380, .120
RIGHT, RIGHT_J = .910, .500
SET, J10_DROP = 5.130, .010                 # 出力の設定と、出力から J10 までの降下
TJ, RJC, RCS, RJA = 125, 5, .5, 50          # 表 1・表 2。RCS（絶縁板とグリス）0.5 ℃/W は仮定
ID, VD = .008, 2.0                          # 静止電流の最大、落差（1 A・25 ℃、代表値しか無い）
I_GUAR, I_ABS = 1.0, 1.5                    # 出力電圧を保証する範囲、「1.5 A まで」
R_IN, V_D1 = .15, .55
out = []
say = lambda s="": out.append(s)


def pin(adapter, total, tol=0.0):
    return adapter * (1 + tol) - R_IN * total - V_D1


def heat(vpin, io):
    return (vpin - SET) * io + vpin * ID


def sink(p, ta):
    return (TJ - ta) / p - RJC - RCS


def lim(x):
    """熱抵抗の上限は切り捨てて書く（切り上げると目標の温度を超える）。"""
    return math.floor(x * 10) / 10


loads = [("右だけ（本体）", RIGHT), ("右＋J12・13", RIGHT + RIGHT_J), ("左だけ（本体）", LEFT), ("左＋J11", LEFT + LEFT_J11),
         ("左＋J11＋表示", LEFT + LEFT_J11 + LEFT_LED), ("全部を 2 個で半分ずつ", (LEFT + LEFT_J11 + LEFT_LED + RIGHT + RIGHT_J) / 2)]
total = LEFT + LEFT_J11 + LEFT_LED + RIGHT + RIGHT_J

say("## 1　電流（1 個あたり）")
say()
say(f"全体 {total:.2f} A。L7805 は出力電圧を保証する範囲が {I_GUAR:.0f} A まで、資料の表題は「{I_ABS} A まで」。")
say()
say("|受け持ち|電流|1 A まで（電圧の保証）|1.5 A まで|")
say("|---|---:|---|---|")
for name, io in loads:
    say(f"|{name}|{io:.2f} A|{'入る' if io <= I_GUAR else '**超える**'}|{'入る' if io <= I_ABS else '**超える**'}|")

say()
say("## 2　発熱と放熱板")
say()
say(f"損失 = （入力 − {SET} V）× 電流 ＋ 入力 × 8 mA。入力はアダプタ +5% から入口の降下を引いた値。")
say(f"放熱板の熱抵抗の上限 = （{TJ} ℃ − 周囲）÷ 損失 − {RJC} − {RCS} ℃/W。0 以下は放熱板では足りない。")
say()
say("|アダプタ|受け持ち|電流|端子の入力|損失|周囲 35 ℃|周囲 50 ℃|")
say("|---|---|---:|---:|---:|---:|---:|")
for adapter in (12, 9):
    vp = pin(adapter, total, .05)
    for name, io in loads:
        p = heat(vp, io)
        cell = lambda ta: f"{lim(sink(p, ta)):.1f} ℃/W" if sink(p, ta) > 0 else "**足りない**"
        say(f"|{adapter} V|{name}|{io:.2f} A|{vp:.2f} V|{p:.1f} W|{cell(35)}|{cell(50)}|")
say()
bare = (TJ - 35) / RJA
say(f"放熱板なし（{RJA} ℃/W）で出せるのは、周囲 35 ℃ で {bare:.1f} W まで。12 V では約 {bare / (pin(12, total, .05) - SET):.2f} A。")
p_all = sum(heat(pin(12, total, .05), io) for io in (LEFT + LEFT_J11 + LEFT_LED, RIGHT + RIGHT_J))
say(f"12 V で左右 1 個ずつなら、2 個の損失の合計は {p_all:.1f} W。アダプタから出る電力は {12.6 * (total + 2 * ID):.1f} W（降圧器の案は約 {SET * total / .88:.1f} W）。")
say(f"12 V 側の電流は {total + 2 * ID:.2f} A。降圧器の案の F1 3.15 A とアダプタの定格は、この電流では足りない。D1 の損失は {V_D1 * total:.1f} W。")

say()
say("## 3　入力を下げられる下限")
say()
say(f"調整できる入力の下限は、資料の保証の条件が 7 V（L7805C）と 7.5 V（L7805A）、落差は {VD:.0f} V（1 A・25 ℃ の代表値）。出力を {SET} V に持ち上げると、その分 {SET - 5:.2f} V 上がる。")
say()
say("|アダプタ（−5%）|端子の入力|L7805C の下限 7.13 V まで|L7805A の下限 7.63 V まで|")
say("|---|---:|---:|---:|")
for adapter in (12, 9, 7.5):
    vp = pin(adapter, total, -.05)
    say(f"|{adapter} V|{vp:.2f} V|{vp - 7 - (SET - 5):+.2f} V|{vp - 7.5 - (SET - 5):+.2f} V|")
C1 = 1000e-6 * .8
for warn in (9.38,):
    t = C1 * (warn - 7 - (SET - 5)) / total
    say()
    say(f"12 V のとき、断予告（VBULK 9.38 V）から下限 7.13 V まで {t * 1e6:.0f} µs（C1 1000 µF −20%、{total:.2f} A 一定。D1 の先で見るので降下は入れない）。9 V では予告のしきい値を置く場所が無い。")

say()
say("## 4　J10 の 5.00 V と上限 5.25 V")
say()
win = 5.25 - (5.00 + J10_DROP)
say(f"右の出力が動いてよい幅は {5.00 + J10_DROP:.3f}〜5.250 V の {win * 1e3:.0f} mV。")
say()
say("|数え方|L7805C|L7805A|")
say("|---|---:|---:|")
say(f"|資料が保証する帯（5 mA〜1 A、0〜125 ℃）|4.75〜5.25 V = 500 mV|4.80〜5.20 V = 400 mV|")
rows = []
for dtj in (115, 75):
    c, a = 100 + 50 + 1.1 * dtj, 100 + 25 + 1.1 * dtj
    rows.append((dtj, c, a))
    say(f"|初期値を合わせた後の変動の上限（負荷 100＋入力 50／25＋温度 −1.1 mV/℃ × {dtj} ℃）|{c:.0f} mV|{a:.0f} mV|")
say()
say(f"- 幅 {win * 1e3:.0f} mV に対して、保証の帯はどちらも収まらない。初期値を 1 個ずつ合わせても、接合部の温度が {rows[0][0]} ℃ 動けば上限の和は {rows[0][1]:.0f}／{rows[0][2]:.0f} mV で収まらない。")
say(f"- 接合部を 85 ℃ 以下に抑える放熱（周囲 10 ℃ から数えて {rows[1][0]} ℃）なら {rows[1][1]:.0f}／{rows[1][2]:.0f} mV で、残りは {win * 1e3 - rows[1][1]:.0f}／{win * 1e3 - rows[1][2]:.0f} mV。温度の係数は代表値しか無く、1 A を超える負荷は保証の外。")
say("- つまり資料の数字では保証できず、個体を測って決めることになる。J10 を受け持つ 1 個は、複数の中から測って選ぶ。")
r1 = 120
say()
say(f"持ち上げ（資料の図 10）: VO = VXX（1＋R2/R1）＋Id·R2、R1 の電流は Id の 5 倍以上。R1 = {r1} Ω（{5 / r1 * 1e3:.1f} mA）のとき、")
say()
say("|個体の出力（25 ℃）|5.130 V にする R2|Id の変化 1.3 mA の影響|")
say("|---:|---:|---:|")
for vxx in (4.80, 4.90, 5.00, 5.10, 5.13, 5.20):
    r2 = (SET - vxx) / (vxx / r1 + .006)
    say(f"|{vxx:.2f} V|{f'{r2:.2f} Ω' if r2 >= 0 else '下げられない'}|{f'{1.3 * r2:.1f} mV' if r2 >= 0 else '—'}|")
say()
say(f"R2 が開くと GND の端子が浮き、出力は入力 − 落差（12 V なら約 {pin(12, total) - VD:.1f} V）まで上がる。R2 の短絡と R1 の開放は 5.0 V 付近へ下がる。")

say()
say("## 5　個数を増やして分ける場合")
say()
say("出力どうしをつなぐと電流が偏るので、1 個ごとに 5 V の幹線を切り分け、決まったカードの組だけを受け持たせる。")
say(f"1 個の損失は 12 V（+5%）で 1 A あたり {heat(pin(12, total, .05), 1):.1f} W。持ち上げの R1 に 1 個あたり {5 / r1 * 1e3:.0f} mA が余分に流れる。")
say()
say("|分け方|個数|1 個の電流の最大|1 個の損失|放熱板（接合部 125 ℃ まで、周囲 35 ℃）|放熱板（接合部 85 ℃ まで）|")
say("|---|---:|---:|---:|---:|---:|")
LT, RT = LEFT + LEFT_J11 + LEFT_LED, RIGHT + RIGHT_J
plans = [("左 1＋右 1", (LT,), (RT,)), ("左 2＋右 1", (LT / 2,) * 2, (RT,)), ("左 2＋右 2", (LT / 2,) * 2, (RT / 2,) * 2), ("左 3＋右 2", (LT / 3,) * 3, (RT / 2,) * 2)]
vp = pin(12, total, .05)
need = {}
for name, l, r in plans:
    imax = max(l + r)
    p = heat(vp, imax + 5 / r1)
    hot, cool = (TJ - 35) / p - RJC - RCS, (85 - 35) / p - RJC - RCS
    need[name] = (len(l + r), imax)
    mark = "" if imax <= I_GUAR else ("（1 A を超える）" if imax <= I_ABS else "（**1.5 A を超える**）")
    say(f"|{name}|{len(l + r)}|{imax:.2f} A{mark}|{p:.1f} W|{lim(hot):.1f} ℃/W|{f'{lim(cool):.1f} ℃/W' if cool > 0 else '足りない'}|")
say()
n = 5
iin = total + n * (ID + 5 / r1)
say(f"- どの 1 個も 1 A 以下になるのは「左 3＋右 2」の {n} 個から。ここは左右を等分した値。カード単位で割り当てた検算は ../2026-12-22_order/linear_7805.md（最大 749 mA、接合部 85 ℃ までなら 4.72 ℃/W 以下、入口の降下を見込まない 12.6 V では 3.27 ℃/W 以下）で、放熱板はそちらの数字で選ぶ。")
say(f"- 損失の合計は個数を増やしても変わらず、{n} 個で約 {heat(vp, total + n * 5 / r1) + (n - 1) * vp * ID:.0f} W。12 V 側の電流は {iin:.2f} A（ニキシーの昇圧部 約 {3.75 / 10.5:.2f} A を足すと {iin + 3.75 / 10.5:.2f} A）。")
say("- 幹線を切り分けるので、母板の 5 V の配線と、5 V の監視（D119）の本数が個数ぶん増える。J10 を受け持つ 1 個には 4 章の条件がそのまま掛かる。")
assert need["左 3＋右 2"][1] <= I_GUAR < need["左 2＋右 2"][1]

assert all(io > I_GUAR for _, io in loads[1:]) and loads[0][1] <= I_GUAR
assert total / 2 > I_ABS and LEFT > I_ABS
assert sink(heat(pin(12, total, .05), LEFT + LEFT_J11), 50) < 1
assert rows[0][2] > win * 1e3 > rows[1][1]
text = "\n".join(out) + "\n"
print(text)
if len(sys.argv) > 1:
    open(sys.argv[1], "w", encoding="utf-8", newline="\n").write(text)
