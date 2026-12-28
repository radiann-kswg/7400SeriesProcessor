"""12 V 入口に「止める線が切れても止まる形」の FET（Q6）を入れたとき、8.2 節の表の 12 V 側と予告の時間がどれだけ動くか。

使い方: リポジトリ直下で  python -B work-in-progress/2026-12-22_slot_budget/entry_gate.py
Q6 の値は回路の担当の机上の値（2026-12-24_entry3_dr/README.md 2 章「D1・D2」、main 9a95384。仮の候補 FQP47P06、未採用・審査待ち）。
式は power_recount.py の warning_us と同じで、Q6 の抵抗を降圧器の手前の直列抵抗に足し、Q6 の損失と足した抵抗の電流を入力の電力に足す。
12 V が下がる間はゲートの電圧も下がり、Q6 の抵抗が上がる。その分は SAG_END（回路の担当の 2026-12-28 11:07 の見立て。資料の図 1 の読みで、保証値ではない）で置く。"""
import power_recount as P

RON = {'25 ℃ の最大 26 mΩ': .026, '温度の分を 1.5 倍と読んだ 39 mΩ': .039}   # VGS −10 V のときの保証値と、資料の図 8 の読み（回路の担当）
SAG_END = .061                                              # D2 で大きめに見た、12 V が 7.25 V まで下がった所の Q6 の抵抗 Ω（しきい値 −4 V の個体に、温度の 1.5 倍を重ねた読み。回路の担当の資料は main 0ed16db の 2026-12-24_entry3_dr/README.md 2 章。9.38 V の所の見立ては 48 mΩ で、この式では使わない）
EXTRA_A = .008                                              # R32 4.7 kΩ・R21 2.2 kΩ が VBULK から取る分（回路の担当の値。約 8 mA）


def gate(load_a, ron, ron_end=None):
    """予告の時間 µs、入力の電力 W、Q6 の降下 V（12 V のとき）、Q6 の損失 W（9.38 V のとき）。Q6 の電流は入力の電流で置く（絶縁電源の分も通る側に倒した。大きめ）。
    ron_end を渡すと、降圧器が外れる 7.25 V の所の抵抗をそれで置き、間の損失も大きいほう（7.25 V の電流と ron_end）で置く。"""
    w0 = P.VMAX*load_a/P.EFF + P.PS1_W
    i_hi = w0/9.38                                          # しきい値まで下がったときの電流
    loss = i_hi**2*ron if ron_end is None else (w0/7.25)**2*ron_end
    w = w0 + loss + EXTRA_A*12
    end = 7.25 + (.1 + (ron if ron_end is None else ron_end))*w/7.25
    return 800*max(0, 9.38**2 - end**2)/(2*w), w, w0/12*ron, i_hi**2*ron


def main():
    print('| X mA | 12 V 側 A（12 / 10.8 / 9.38 V）いま | 同、Q6 あり | 予告の時間 µs いま | 同、Q6 あり（26 mΩ / 39 mΩ） | Q6 の降下 mV（12 V、26 / 39 mΩ） | Q6 の損失 W（9.38 V、26 / 39 mΩ） |')
    print('|---:|---|---|---:|---|---|---|')
    for x in P.PROTECT:
        l, r = P.sides(1, x, 4e5); a = l + r
        us0, w0 = P.warning_us(a)
        g = [gate(a, v) for v in RON.values()]
        w = g[1][1]
        print(f'| {x} | {w0/12:.2f} / {w0/10.8:.2f} / {w0/9.38:.2f} | {w/12:.2f} / {w/10.8:.2f} / {w/9.38:.2f} | {us0:.0f} | '
              f'{g[0][0]:.0f} / {g[1][0]:.0f} | {g[0][2]*1000:.0f} / {g[1][2]*1000:.0f} | {g[0][3]:.2f} / {g[1][3]:.2f} |')
    assert abs(gate(a, 0)[0] - 800*(9.38**2 - (7.25 + .1*(w0 + EXTRA_A*12)/7.25)**2)/(2*(w0 + EXTRA_A*12))) < 1e-9
    print('上の表の Q6 の抵抗は VGS −10 V のときの値で、12 V が下がる間にゲートの電圧が下がる分は入っていない。入れた値は次の表。')
    print()
    print(f'| X mA | 予告の時間 µs いま | 同、7.25 V の所の抵抗を {SAG_END*1000:.0f} mΩ と置いた（間の損失もこの値。大きめ） | いまとの比 | 7.25 V の所の Q6 の降下 mV | 同、Q6 の損失 W |')
    print('|---:|---:|---:|---:|---:|---:|')
    for x in P.PROTECT:
        l, r = P.sides(1, x, 4e5); a = l + r
        us0, w0 = P.warning_us(a)
        us, w = gate(a, SAG_END, SAG_END)[:2]
        print(f'| {x} | {us0:.0f} | {us:.0f} | {us/us0*100 - 100:+.0f}% | {w/7.25*SAG_END*1000:.0f} | {(w0/7.25)**2*SAG_END:.2f} |')


if __name__ == '__main__':
    main()
