"""12 V 入口の D3d（回路の担当の 2026-12-24_entry3_dr 2 章。机上・審査前・未採用）で増える分を、entry_gate.py の式に足したときの動き。

使い方: リポジトリ直下で  python3 -B work-in-progress/2026-12-22_slot_budget/entry_d3d.py
左の 5 V: 分圧の上側を左の基板へ移すので、分圧 2 本（953 ＋ 133 ＋ 887 Ω）が左の 5 V から取る。
12 V の側: 比較器 U11・U12（LM393、電源は VBULK）と、R93・R96（100 kΩ）。LM393 の電源電流は 1 個 2.5 mA（資料の最大。12 V での上限は別で、これより小さい側。TI SLCS005AH〈2025-04〉の 8 頁、VCC = 30 V・0〜70 ℃。回路の担当が 2026-12-29 に頁を目視。main 071a010）。"""
import entry_gate as E

P = E.P
LEFT5 = 2*5.25*1.01/(1973*.99)                              # A。5.25 V、抵抗 ±1 % の大きい側
LM393 = .0025                                               # A。1 個の最大（VCC = 30 V の値。12 V での上限は資料に別の行が無いので、この値で置く）


def main():
    print(f'左の 5 V の増分 {LEFT5*1e3:.2f} mA')
    for n, what in ((2, 'U11 と U12 の 2 個'), (3, 'U12 を組 A・B で 2 個に分けた 3 個（設計側の 2026-12-29 10:17 の求め）')):
        v12 = n*LM393 + 2*12/100e3                          # R93・R96（100 kΩ、VBULK から）
        print(f'\nLM393 が {what}。12 V の側の増分 {v12*1e3:.2f} mA')
        print('| X mA | 12 V 側 A（12 V。Q6 39 mΩ）D2〜D3b → D3d | 予告の時間 µs（26 mΩ） | 同（39 mΩ） | 同（7.25 V の所を 61 mΩ） |\n|---:|---|---|---|---|')
        for x in P.PROTECT:
            l, r = P.sides(1, x, 4e5); a = l + r
            old = [E.gate(a, .026), E.gate(a, .039), E.gate(a, E.SAG_END, E.SAG_END)]
            keep = E.EXTRA_A; E.EXTRA_A = keep + v12
            new = [E.gate(a + LEFT5, .026), E.gate(a + LEFT5, .039), E.gate(a + LEFT5, E.SAG_END, E.SAG_END)]; E.EXTRA_A = keep
            print(f'| {x} | {old[1][1]/12:.3f} → {new[1][1]/12:.3f} | ' + ' | '.join(f'{o[0]:.1f} → {n_[0]:.1f}' for o, n_ in zip(old, new)) + ' |')


if __name__ == '__main__':
    main()
