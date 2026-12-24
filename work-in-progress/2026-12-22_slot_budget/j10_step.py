"""動作中に J10 の電流が一度にどれだけ増えるかの見積もりと、入口の第 3 案での J10 の谷（ngspice 42）。計算だけで、実測ではない。審査待ち。
使い方: リポジトリ直下で  python -B work-in-progress/2026-12-22_slot_budget/j10_step.py   （谷の表まで 4 コアで数分。`table` を付けると電流の表だけ）
電流は hw/elec の表の最大値どうしの差で、個体の差の保証ではない（天井は、J10 の電流の全部が 0 から立ち上がる行）。
谷は 2026-12-24_entry3_dr/hold_step.py の 5 章と同じ波形・同じ悪い側の部品で、段差の大きさと始めの電流だけを替える。"""
import importlib.util, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
R = load('power_recount', HERE/'power_recount.py')
def icc(part, key):
    v = json.loads((R.ROOT/f'hw/elec/{part}.json').read_text('utf-8'))['icc_mA'][key]
    return v['max'] if isinstance(v, dict) else v

LED = (5.25 - 1.6)/1.235                                 # 黄 LED 1 灯 mA（hw/cards/pmem/DESIGN.md の上限。VF 1.6 V、1.3 kΩ −5 %）
TTL = 9*2.9 + (8*.37 + 1.33)*2.8                         # U1・U2 の入力が 0 V から TTL の H へ変わる増分の上限 mA（同 5.5 節）
IR_IC = (icc('SN74LS244', 'high_max') - icc('SN74LS244', 'low_max') + icc('SN74ALS244C', 'outputs_high') - icc('SN74ALS244C', 'outputs_low')   # U3・U4: IR が 0 → 1 で出力 L → H
         + icc('SN74LS240', 'outputs_low') - icc('SN74LS240', 'outputs_high') + icc('SN74ALS240A', 'outputs_low') - icc('SN74ALS240A', 'outputs_high'))   # U6・U7（反転）: 出力 H → L
SRAM = icc('AS6C6264', 'max') - icc('AS6C6264', 'standby_C')
PROT = R.ALLOC['保護の最終段・保持・照合']
FULL = 1e3*R.nodes('alloc')['j10']                       # J10 の電流の全部（仮の枠＋仮の割り当て）
RUN = 24*LED + TTL + IR_IC
STEPS = (('実行中: 番地 8 本と命令 16 本が同時に全部 0 → 1（LED 24 灯・TTL の入力・244/240）', RUN),
         ('書込みの始まり、いまの配線（選択は出たまま）: 上と、復旧記録の SRAM 1 個（待機 → 動作）が同時', RUN + SRAM),
         ('同、選択を書込みのときに出す比較の形（SEL_n を U10.13 へ）: 上と、プログラムの SRAM 2 個（待機 → 動作）が同時', RUN + 3*SRAM),
         ('同、保護の最終段の仮の割り当て 100 mA も 0 から同時', RUN + 3*SRAM + PROT),
         ('天井: J10 の電流の全部が 0 から（仮の枠＋仮の割り当て）', FULL),
         ('設計側の比較の条件（D151）', 800.))


def main(table):
    print(f'LED 1 灯 {LED:.2f} mA、TTL の入力 {TTL:.1f} mA、244/240 の差 {IR_IC:+.0f} mA、SRAM 1 個 {SRAM:.1f} mA、J10 の全部 {FULL:.0f} mA\n')
    if table:
        for n, d in STEPS: print(f'- {n}: {d:.0f} mA')
        return
    S = load('hold_step', HERE.parent/'2026-12-24_entry3_dr'/'hold_step.py'); C = S.C
    def dip(c, esr, d):
        i0 = max(0, FULL - d)/1e3                        # 段差の後が J10 の全部になるように、始めの電流を置く
        t = C.net(C.ON, '50m', ['.meas tran v0 FIND V(j10) AT=39.9m', '.meas tran lo MIN V(j10) FROM=40m TO=45m', '.meas tran pm MIN V(pwr) FROM=40m TO=45m'], step='1u', **C.BAD)
        t = S.swap1(t, r'^Bj10 j10 0 I=[\d.]+\*', f'Vstep step 0 PWL(0 0 40m 0 40.00001m {d/1e3})\nBj10 j10 0 I=({i0}+V(step))*')
        g = C.sim(S.patch(t, c, esr)); return 1e3*(g['v0'] - g['lo']), g['v0'], g['pm'] > 2.5
    pick = (S.NOW, (1000, 5), (2200, 2))
    res = S.pmap(dip, [dict(c=c, esr=e, d=d) for _, d in STEPS for c, e in pick])
    print('| 段差 | mA | ' + ' | '.join(f'{c} µF・{e} mΩ の谷 mV' for c, e in pick) + ' |\n|---|---:|' + '---:|'*len(pick))
    for i, (n, d) in enumerate(STEPS):
        print(f'| {n} | {d:.0f} | ' + ' | '.join(f'{x:.0f}' + ('' if ok else '（許可が切れる）') for x, _, ok in res[i*len(pick):(i + 1)*len(pick)]) + ' |')
    print(f'\n段差の直前の J10 は {min(v for _, v, _ in res):.3f}〜{max(v for _, v, _ in res):.3f} V。')
    assert abs(res[-3][0] - 106) < 1, '352 µF・25 mΩ・0 → 0.80 A が hold_step.md の 106 mV と合わない'


if __name__ == '__main__': main(sys.argv[1:] == ['table'])
