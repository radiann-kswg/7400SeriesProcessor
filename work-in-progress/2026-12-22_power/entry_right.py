"""5 V を作る部品を右の母板の奥（J21 の隣、J10 の近く）に置く案と、左の入口に置く案の比較。mV・mΩ・A。
上限: 軽い負荷・リップルの山で 5250 以下。下限: J10 は谷で 5000 以上、左の母板は谷で 4750 以上。
成り立つ設定電圧の幅 = 上限から決まる設定 - 下限から決まる設定。正なら成立。"""
IL, IR, IIO, ILD = 1.530, 0.910, 0.320, 0.500          # core+io 左・右、J11 の追加（設計スレッド 09:31）、J12・J13 の追加（仮）
WIRE = 21*0.35 + 20                                    # VH＋AWG18 2 本並列 0.35 m の往復＋接点 10 mΩ（1 個、初期の規格の上限）
WIRE_AGED = 21*0.35 + 40                               # 接点が試験後の上限 20 mΩ のとき
R10V, R10G = 5.68, 1.83                                # T5b 右の板銅（J21 から J10、mΩ）
CORE10 = 4.3 + 1.7                                     # T5b 右、core の負荷を全部流したときの J10 の降下 mV
LEFTCU = 10.7 + 4.4                                    # T4 左の板銅の最大（core の負荷）
def d_right(j12): return CORE10 + j12*(R10V + R10G)    # J12・J13 の追加を J10 と同じ幹線に流したとみなす（大きめ）
def window(t, rip, d10, dl):
    hi = (5250 - rip)/(1 + t)
    lo = max((5000 + rip + d10)/(1 - t), (4750 + rip + dl)/(1 - t))
    return hi, lo
for w, wn in ((WIRE, "接点 初期"), (WIRE_AGED, "接点 試験後")):
    dl = (IL + IIO)*w + LEFTCU*(IL + IIO)/IL
    d10 = d_right(ILD)
    d10L = (IR + ILD)*w + d_right(ILD) + (IL + IR + IIO + ILD)*1.0
    print(f"\n### {wn}: 右に置く: J10 まで {d10:.0f} mV、左の最遠まで {dl:.0f} mV ／ 左に置く: J10 まで {d10L:.0f} mV")
    for t in (.012, .016, .025):
        for pp in (30, 55, 75, 105):
            h, l = window(t, pp/2, d10, dl); h2, l2 = window(t, pp/2, d10L, LEFTCU)
            print(f"  ±{t*100:.1f}% リップル {pp:3d} mVpp | 右 {l:.0f}〜{h:.0f} 幅 {h-l:+.0f} | 左 {l2:.0f}〜{h2:.0f} 幅 {h2-l2:+.0f}")
