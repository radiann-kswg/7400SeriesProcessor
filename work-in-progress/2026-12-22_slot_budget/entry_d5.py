"""12 V 入口の D5（回路の担当の 2026-12-24_entry3_dr 2 章、stop_gate.py の PLANS["D5"]。main 3d4073b。机上・審査前・未採用）で増える分を、entry_gate.py の式に足したときの動き。数え方は entry_d4.py と同じ。

使い方: リポジトリ直下で  python3 -B work-in-progress/2026-12-22_slot_budget/entry_d5.py
D5 = D4 ＋ 比較器 U15（LM393、電源は VBULK）と抵抗 5 本。R141（787 Ω）は左の基板で A の線に直列に入り、正常の A を 0 V 近くから約 1.5 V へ上げる。
  12 V の側: A の線の引上げ（VBULK から 4.7 kΩ）は、相手が「4.7 kΩ と 787 Ω の並列」になるので D4 より小さい。U15 と、しきい値の分圧 R142・R143（78.7 kΩ ＋ 10 kΩ）が増える。
  右の 5 V: しきい値の分圧 R144・R145（2.49 kΩ ＋ 10 kΩ）。
  左の 5 V: D4 と同じ（R141 に流れる分は VBULK の引上げから来て、U14 の出力が左の GND へ引く）。
LM393 は entry_d4.py と同じ 1 個 2.5 mA（30 V の最大。5 V・12 V の行は枠では頁を見ていない置き値）。抵抗は ×1.01/0.99、U14 の出力の L は 0 V と置く（電流が大きい側）。
U15 が異常を見て右の 5 V の監視の入力を L に引く間の電流は入れていない（監視の分圧の値しだい。異常のときだけ）。"""
import entry_gate as E
import entry_d4 as D4

P, K, LM393 = E.P, D4.K, D4.LM393
PAR = 4700*787/(4700 + 787)                                 # A の線の下側: R132（4.7 kΩ）と R141（787 Ω。J21 の接触は 0 と置く）の並列
A_LINE = K*12*(1 - PAR/(4700 + PAR))/4700                   # R128 に流れる分
PARTS12 = {'A の線（4.7 kΩ。正常で約 1.5 V）': A_LINE, 'U11（LM393）': LM393, 'U15（LM393）': LM393, 'R93・R96（100 kΩ × 2）': 2*12/100e3, 'R142・R143（78.7 kΩ ＋ 10 kΩ）': K*12/88700}
V12 = sum(PARTS12.values())
RIGHT5 = K*5.25/12490                                       # R144・R145
LEFT5 = D4.LEFT5


def main():
    print(f'A の線の正常の電圧 {12*PAR/(4700 + PAR):.2f} V（U14 の出力の L を 0 V と置いた値）。R141 に流れる {12*PAR/(4700 + PAR)/787*1e3:.2f} mA は U14 の出力が引く')
    print(f'12 V の側の増分 {V12*1e3:.2f} mA（' + '、'.join(f'{k} {v*1e3:.2f}' for k, v in PARTS12.items()) + f'）。D4 は {D4.V12*1e3:.2f} mA。A の線が離れた間は D4 と同じ {K*12/9400*1e3:.2f} mA')
    print(f'右の 5 V の増分 {RIGHT5*1e3:.2f} mA（R144・R145）。左の 5 V の増分は D4 と同じ {LEFT5*1e3:.2f} mA')
    print('\n| X mA | 12 V 側 A（12 V。Q6 39 mΩ）D2〜D3b → D4 → D5 | 予告の時間 µs（26 mΩ）D2〜D3b → D4 → D5 | 同（39 mΩ） | 同（7.25 V の所を 61 mΩ） |\n|---:|---|---|---|---|')
    for x in P.PROTECT:
        l, r = P.sides(1, x, 4e5); a = l + r; rs = ((.026,), (.039,), (E.SAG_END, E.SAG_END))
        old = [E.gate(a, *q) for q in rs]; keep = E.EXTRA_A
        E.EXTRA_A = keep + D4.V12; d4 = [E.gate(a + D4.LEFT5, *q) for q in rs]
        E.EXTRA_A = keep + V12; d5 = [E.gate(a + LEFT5 + RIGHT5, *q) for q in rs]; E.EXTRA_A = keep
        print(f'| {x} | {old[1][1]/12:.3f} → {d4[1][1]/12:.3f} → {d5[1][1]/12:.3f} | ' + ' | '.join(f'{o[0]:.1f} → {m[0]:.1f} → {n_[0]:.1f}' for o, m, n_ in zip(old, d4, d5)) + ' |')


if __name__ == '__main__':
    main()
