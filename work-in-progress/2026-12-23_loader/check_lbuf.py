"""ローダの LBUF（片方向の 74x541 ×2 に決定。はじめに検討した 74x245 との比較つき）を TTL 入力の CMOS にしたときの、レベル・受け渡しの時間・電源電流。計算だけで、実測ではない。
使い方: リポジトリ直下で  python -B work-in-progress/2026-12-23_loader/check_lbuf.py
後ろに series を付けると、PD の直列抵抗（D159）の値と本数の比較を出す。
値は 4.75〜5.25 V、0〜70 ℃を含む保証（4.5 V・−40〜85 ℃の列）。出典の頁は README の表。"""
import math, runpy, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = runpy.run_path(str(HERE.parent/'2026-12-22_slot_budget/power_recount.py'))

# 型番: VOH, VOL（V, 括弧の mA で）, 出力の最大 mA, 許可・解放の最大 ns, 静止 mA（出力 L の最大）, 1 入力の増分 mA（TTL の電圧が来たとき。許可中, 解放中）
IC = {
    'SN74HCT245N':  dict(voh=3.84, vol=.33, io=6, ten=58, tdis=50, icc=(.08, .08), d=(2.9, 2.9)),
    'SN74AHCT245N': dict(voh=3.8, vol=.44, io=8, ten=16, tdis=16.5, icc=(.04, .04), d=(1.5, 1.5)),
    'SN74ABT245BN': dict(voh=2.5, vol=.55, io=3, ten=6.2, tdis=5.9, icc=(30, .25), d=(1.5, .05)),   # BiCMOS。VOH は 3 mA、VOL は 64 mA の欄
    # 片方向の 74x541。端子の並びは 245 と同じで、1 番だけ DIR → /OE1。出力の足に入力段が無い（pd=0）
    'SN74HCT541N':  dict(voh=3.84, vol=.33, io=6, ten=38, tdis=38, icc=(.08, .08), d=(2.9, 2.9), pd=0),   # SCLS306E p.5
    'SN74AHCT541N': dict(voh=3.8, vol=.44, io=8, ten=12, tdis=12, icc=(.02, .02), d=(1.5, 1.5), pd=0),    # SCLS269Q p.5
    'SN74LS245N':   dict(voh=2.4, vol=.5, io=3, ten=40, tdis=25, icc=(90, 95), d=(0, 0)),          # 比較用。遅れは 5 V・25 ℃ の値
}
SRAM_IH, SRAM_IL = 2.4, .6                      # hw/elec/AS6C6264.json
LD_H, LD_L = {'LS273': 2.7, 'HCT273': 3.84}, {'LS273': .5, 'HCT273': .33}
# PD 1 本の負荷: 47 kΩ −5 %、IR 側の入力 1 個（LS244 0.2 mA・573 の F 0.6 mA の重い方）、SRAM と検査の漏れ
PD_L, PD_H = 5.25/44.65 + .6, .020 + .001 + .010
# pmem の受け渡し: 4.7 kΩ ±5 % × 1 nF ±10 % を HCT132 のしきい値まで（pmem/DESIGN.md 6.2 節と同じ式）
RC = 4.0185*math.log((5.25 - .33)/(5.25 - 1.2)), 5.4285*math.log(3.84/(3.84 - 2.1))      # us
TOHZ, PANEL = 20, 30_000                                                                # ns
R_VOUT, I_SRAM, DROP = 1.2, 2*45 + .3, 20       # MAX691A の内部 Ω、VCC_SRAM の mA、J10 のコイルと銅の mV（仮に 20）


def supply(lo, hi, ld, oe=0):
    """LBUF 2 個の mA。読出し・実行中（解放）と書込み中（許可）。LD 側は 273 が LS のとき、PD 側は解放中に TTL の電圧とみなす。
    oe は、許可の足を TTL の電圧で引く前提にしたときの足の数（245 は 1、541 は 2）。"""
    out = []
    for on in (0, 1):
        s = 0 if on else 1
        out.append(sum(IC[k]['icc'][s] + (8*(ld == 'LS273') + 8*(not on)*IC[k].get('pd', 1) + oe*(2 - IC[k].get('pd', 1)))*IC[k]['d'][s] for k in (lo, hi)))
    return out


def main():
    bad = []
    def need(ok, what):
        if not ok: bad.append(what)
    print('| 型番 | H の余り V | L の余り V | 電流の余り | SRAM が離れてから許可まで ns | ローダが離れてから SRAM まで ns |\n|---|---:|---:|---|---:|---:|')
    for k, v in IC.items():
        h, l = v['voh'] - SRAM_IH, SRAM_IL - v['vol']
        a, b = RC[0]*1e3 - TOHZ, RC[0]*1e3 - v['tdis']
        print(f'| {k} | {h:.2f} | {l:.2f} | {PD_L:.2f} / {v["io"]} mA | {a:.0f} | {b:.0f} |')
        if 'HCT' in k: need(h >= .4 and l >= .1 and PD_L < v['io'] and min(a, b) > 0, k)
        need(RC[1]*1e3 + v['ten'] < PANEL, k + ' 許可の待ち')
    for q in LD_H: print(f'LD の {q} → 245 の入力: H の余り {LD_H[q] - 2:.2f} V、L の余り {.8 - LD_L[q]:.2f} V')
    up = R_VOUT*I_SRAM + DROP
    print(f'CMOS 出力の H は VCC まで上がる。VCC_SRAM との差 {up:.0f} mV、上限 300 mV に余り {300 - up:.0f} mV'); need(up < 300, 'PD の上限')

    ls = P['LOADER_LS']; rest = sum(n*ma for k, (n, ma, _) in ls.items() if k not in ('245', '273'))
    led = 16*(5.25 - 1.6)/1.235                                   # 1.3 kΩ −5 %・VF 1.6 V。pmem の LED と同じ付け方
    print(f'\nローダ全体の mA（245 と 273 以外は全部 LS の上限 {rest:.1f}、174 は HC、hex_view2 {P["HEX_VIEW"]}、LED 16 灯 {led:.1f}、RUN_SW の出力 {5.25/.2565:.1f}）')
    print('| LBUF（下位・上位） | LD の 273 | LBUF 読出し中 | LBUF 書込み中 | 273 | 全体（多い方） | 仮の値 500 の残り | 許可の足も TTL の電圧なら |\n|---|---|---:|---:|---:|---:|---:|---:|')
    for lo, hi in (('SN74LS245N',)*2, ('SN74HCT245N',)*2, ('SN74HCT245N', 'SN74AHCT245N'), ('SN74HCT245N', 'SN74ABT245BN'), ('SN74HCT541N', 'SN74AHCT541N')):
        for ld in ('LS273', 'HCT273'):
            r, w = supply(lo, hi, ld)
            f = 2*ls['273'][1] if ld == 'LS273' else 2*.08 + 8*2.9    # HCT273 の入力のうち TTL の電圧が来るのは KD 4 本と CLK・CLR 各 2 本
            t = rest + max(r, w) + f + P['HEX_VIEW'] + led + 5.25/.2565
            print(f'| {lo}・{hi} | {ld} | {r:.1f} | {w:.1f} | {f:.1f} | {t:.0f} | {500 - t:.0f} | {t - max(r, w) + max(supply(lo, hi, ld, 1)):.1f} |')
            if 'LS245' not in lo: need(t < 500, f'{lo}・{hi} {ld}')
    print(f'\n外れ {len(bad)} 件', bad or '')
    return bool(bad)


# ---- PD の直列抵抗（D159。所有者 2026-12-24 09:06「入れる方針で進める」。値と本数は審査で決める）
PULL = 44.65                                    # kΩ。pmem の RN4・RN5 47 kΩ −5 %（hw/cards/pmem/DESIGN.md の PD の行）
# 桁: 出す型番、出力 1 本と電源の足の絶対最大 mA、PD 1 本に入る漏れ µA（解放中のほかの 541 の出力 2 本、SRAM 1、比較と pmem の CMOS の入力）
SIDE = {'下位': ('SN74HCT541N', 35, 70, 2*5 + 1 + 2), '上位': ('SN74AHCT541N', 25, 75, 2*2.5 + 1 + 3)}
RX = {'いまの受け': {'下位': .2, '上位': .1}, 'CMOS の受け': {'下位': .001, '上位': .001}}   # mA。SN74LS244N・SN74ALS244CN の L の入力電流、HCT244 の漏れ
RX_ALS = {'下位': .1, '上位': .1}               # 比較だけ。下位の受けも上位と同じ SN74ALS244CN にした場合（pmem の変更になるので、ここでは決めない）
MEM_IO, MEM_PD = 50, 1000                       # SRAM の出力 1 本の絶対最大 mA と、許容損失 mW（AS6C6264 v2.0 p.2）
PICK = (680, 1)                                 # 「絶対最大まで」の条件で、いまの受けのまま通る値（Ω、±%）。「保証の欄まで」の条件では下位が外れる（下の表）


def low(vol, r, i):
    """抵抗 r kΩ の先の L の電圧。VOL は定格の電流の欄（保証値の上限）を、流れる電流が小さくてもそのまま使う。"""
    return (vol + r*(i + 5.25/PULL))/(1 + r/PULL)


def series():
    """下限の条件は 2 通り並べる（どちらで判定するかは審査で決める。2026-12-24 時点でそろっていない）。
    絶対最大まで: IC 1 個の 8 本が全部ぶつかっても、電源と GND の足の絶対最大以下（この下書きの初めの条件）。
    保証の欄まで: ぶつかった 1 本が、資料が VOL・VOH を保証する欄の電流（HCT541 6 mA、AHCT541 8 mA）以下（設計側の 2026-12-24 09:52 の条件）。"""
    bad = []
    fit = lambda bot, top: [f'{bot/(1 - t/100):.0f}〜{top/(1 + t/100):.0f}' if bot/(1 - t/100) <= top/(1 + t/100) else 'なし' for t in (5, 1)]
    print('L を保てる抵抗の上限（最大値で）と、ぶつかったときの電流で決まる下限（最小値で）。下限は 2 通り')
    print('| 桁 | 受け | L 0.6 V 以下の上限 Ω | 下限 Ω（8 本が電源の足の絶対最大まで） | 下限 Ω（1 本が保証の欄の電流まで） | 選べる公称 Ω（絶対最大まで。±5 %・±1 %） | 選べる公称 Ω（保証の欄まで。±5 %・±1 %） |\n|---|---|---:|---:|---:|---|---|')
    none = {}
    for side, (k, io, pin, leak) in SIDE.items():
        for rx, il in (*RX.items(), ('下位も ALS244 の受け', RX_ALS)):
            i = il[side] + leak/1000
            top = (SRAM_IL - IC[k]['vol'])/(i + (5.25 - SRAM_IL)/PULL)*1000
            bot, rated = 8*5.25/pin*1000, 5.25/IC[k]['io']*1000
            a, b = fit(bot, top), fit(rated, top)
            none[side, rx] = b
            print(f'| {side}（{k}、保証の欄 {IC[k]["io"]} mA） | {rx} | {top:.0f} | {bot:.0f} | {rated:.0f} | {a[0]}・{a[1]} | {b[0]}・{b[1]} |')
    # 説明に書いた事実を道具でも確かめる: 保証の欄までの条件では、いまの受けのままの下位に合う値が無い
    if none['下位', 'いまの受け'] != ['なし', 'なし']: bad.append('説明と違う: 保証の欄までの条件で、いまの受けの下位に値がある')
    print('\n| 公称 Ω | 桁 | 受け | L の最大 V | 0.6 V までの余り mV | H の最小 V | ぶつかった 1 本 mA | 8 本 mA（電源の足の絶対最大） | 抵抗 1 本 mW | 立上り 500 ns に収まる容量 pF | 判定（絶対最大まで） | 判定（保証の欄まで） |\n|---|---|---|---:|---:|---:|---:|---|---:|---:|---|---|')
    for ohm, tol in ((680, 5), (680, 2), (680, 1), (820, 1), (1000, 5), (1000, 1)):     # ±2 % は網抵抗でよくある誤差
        hi, lo_ = ohm*(1 + tol/100)/1000, ohm*(1 - tol/100)/1000
        for side, (k, io, pin, leak) in SIDE.items():
            for rx, il in RX.items():
                v = low(IC[k]['vol'], hi, il[side] + leak/1000)
                h = IC[k]['voh'] - hi*(.020 + leak/1000)          # 受けの H の入力電流 20 µA と漏れ。引上げは数えない
                one = 5.25/lo_
                ok = v <= SRAM_IL and h >= SRAM_IH and one <= min(io, MEM_IO) and 8*one <= pin and 8*one*5.25 <= MEM_PD
                print(f'| {ohm} ±{tol} % | {side} | {rx} | {v:.3f} | {(SRAM_IL - v)*1000:.0f} | {h:.2f} | {one:.2f} | {8*one:.0f}（{pin}） | {one*5.25:.0f} | {500/(2.2*hi):.0f} | {"○" if ok else "×"} | {"○" if ok and one <= IC[k]["io"] else "×"}（{IC[k]["io"]} mA） |')
                if (ohm, tol) == PICK and rx == 'いまの受け' and not ok: bad.append(f'{ohm} Ω ±{tol} % {side}')
    one = 5.25/(PICK[0]*(1 - PICK[1]/100)/1000)
    print(f'\n相手が SRAM の出力のとき: 1 本 {one:.2f} mA（絶対最大 {MEM_IO} mA。VOL を保証する 2 mA・VOH を保証する 1 mA は超える）、8 本で {8*one:.0f} mA、'
          f'全部が SRAM の中で熱になると置いても {8*one*5.25:.0f} mW（許容損失 {MEM_PD} mW）。')
    print(f'\n外れ {len(bad)} 件（{PICK[0]} Ω ±{PICK[1]} % を「絶対最大まで」の条件で見た数。「保証の欄まで」の条件の判定は上の表の右の列）', bad or '')
    return bool(bad)


if __name__ == '__main__': sys.exit(series() if 'series' in sys.argv else main())
