"""ローダの LBUF（74x245 ×2）を TTL 入力の CMOS にしたときの、レベル・受け渡しの時間・電源電流。計算だけで、実測ではない。
使い方: リポジトリ直下で  python -B work-in-progress/2026-12-23_loader/check_lbuf.py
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


def supply(lo, hi, ld):
    """LBUF 2 個の mA。読出し・実行中（解放）と書込み中（許可）。LD 側は 273 が LS のとき、PD 側は解放中に TTL の電圧とみなす。"""
    out = []
    for on in (0, 1):
        n = 8*(ld == 'LS273') + 8*(not on)
        out.append(sum(IC[k]['icc'][0 if on else 1] + n*IC[k]['d'][0 if on else 1] for k in (lo, hi)))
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
    print('| LBUF（下位・上位） | LD の 273 | LBUF 読出し中 | LBUF 書込み中 | 273 | 全体（多い方） | 仮の値 500 の残り |\n|---|---|---:|---:|---:|---:|---:|')
    for lo, hi in (('SN74LS245N',)*2, ('SN74HCT245N',)*2, ('SN74HCT245N', 'SN74AHCT245N'), ('SN74HCT245N', 'SN74ABT245BN')):
        for ld in ('LS273', 'HCT273'):
            r, w = supply(lo, hi, ld)
            f = 2*ls['273'][1] if ld == 'LS273' else 2*.08 + 8*2.9    # HCT273 の入力のうち TTL の電圧が来るのは KD 4 本と CLK・CLR 各 2 本
            t = rest + max(r, w) + f + P['HEX_VIEW'] + led + 5.25/.2565
            print(f'| {lo}・{hi} | {ld} | {r:.1f} | {w:.1f} | {f:.1f} | {t:.0f} | {500 - t:.0f} |')
            if 'LS245' not in lo: need(t < 500, f'{lo}・{hi} {ld}')
    print(f'\n外れ {len(bad)} 件', bad or '')
    return bool(bad)


if __name__ == '__main__': sys.exit(main())
