"""12 V 入口の D4（回路の担当の 2026-12-24_entry3_dr 2 章、stop_gate.py の PLANS["D4"]。机上・審査前・未採用）で増える分を、entry_gate.py の式に足したときの動き。数え方は entry_d3d.py と同じ。

使い方: リポジトリ直下で  python3 -B work-in-progress/2026-12-22_slot_budget/entry_d4.py
左の 5 V: 判定を左の基板へ移すので、分圧 2 組（2.98 kΩ ＋ 1 kΩ）、基準 2 個（LM4041 の 1.225 V を 2.2 kΩ で）、B の線の引上げ（1.5 kΩ。右の基板の 3.9 kΩ へ流れる）、比較器 U14（LM393）が左の 5 V から取る。
12 V の側: A の線の引上げ（VBULK から 4.7 kΩ。正常の間は U14 の出力が L に引く）、比較器 U11（LM393、電源は VBULK）、R93・R96（100 kΩ）。D3d の U12 は無い。
LM393 の電源電流は 1 個 2.5 mA（資料の最大。TI SLCS005AH〈2025-04〉の 8 頁、VCC = 30 V・0〜70 ℃。回路の担当が 2026-12-29 に頁を目視。main 071a010）。5 V・12 V での上限は、枠では頁を見ていないので、この値で置く（大きい側）。
抵抗の分は entry_d3d.py と同じ余裕（5.25 V、×1.01/0.99）。D3b の分圧（19.73 kΩ × 2、約 0.5 mA）は引いていない（大きい側）。"""
import entry_gate as E

P = E.P
K = 1.01/.99                                                # entry_d3d.py と同じ余裕
LM393 = .0025                                               # A。1 個の最大（VCC = 30 V の値）
PARTS5 = {'分圧 2 組（2.98 kΩ ＋ 1 kΩ）': K*2*5.25/3980, '基準 2 個（1.225 V、2.2 kΩ）': K*2*(5.25 - 1.225)/2200, 'B の線（1.5 kΩ ＋ 3.9 kΩ。正常で H）': K*5.25/5400, 'U14（LM393）': LM393}
LEFT5 = sum(PARTS5.values())
PARTS12 = {'A の線（4.7 kΩ。正常で L）': K*12/4700, 'U11（LM393）': LM393, 'R93・R96（100 kΩ × 2）': 2*12/100e3}
V12 = sum(PARTS12.values())


def main():
    print(f'左の 5 V の増分 {LEFT5*1e3:.2f} mA（' + '、'.join(f'{k} {v*1e3:.2f}' for k, v in PARTS5.items()) + '）')
    print(f'  B の線が異常（L）の間は、引上げが {K*5.25/1500*1e3:.2f} mA になり、計 {(LEFT5 - PARTS5["B の線（1.5 kΩ ＋ 3.9 kΩ。正常で H）"] + K*5.25/1500)*1e3:.2f} mA')
    print(f'12 V の側の増分 {V12*1e3:.2f} mA（' + '、'.join(f'{k} {v*1e3:.2f}' for k, v in PARTS12.items()) + f'）。A の線が離れた間は 4.7 kΩ 2 本の直列で {K*12/9400*1e3:.2f} mA')
    print('\n| X mA | 12 V 側 A（12 V。Q6 39 mΩ）D2〜D3b → D4 | 予告の時間 µs（26 mΩ） | 同（39 mΩ） | 同（7.25 V の所を 61 mΩ） |\n|---:|---|---|---|---|')
    for x in P.PROTECT:
        l, r = P.sides(1, x, 4e5); a = l + r
        old = [E.gate(a, .026), E.gate(a, .039), E.gate(a, E.SAG_END, E.SAG_END)]
        keep = E.EXTRA_A; E.EXTRA_A = keep + V12
        new = [E.gate(a + LEFT5, .026), E.gate(a + LEFT5, .039), E.gate(a + LEFT5, E.SAG_END, E.SAG_END)]; E.EXTRA_A = keep
        print(f'| {x} | {old[1][1]/12:.3f} → {new[1][1]/12:.3f} | ' + ' | '.join(f'{o[0]:.1f} → {n_[0]:.1f}' for o, n_ in zip(old, new)) + ' |')


if __name__ == '__main__':
    main()
