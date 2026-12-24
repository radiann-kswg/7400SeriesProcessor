"""記憶を AT28C64B にする案で、PD の H・L の余りと直列抵抗の範囲を数え直す（机上。審査前）。

    python3 -B eeprom_pd.py        一瞬で終わる

記憶の値は Microchip DS20006432B（2023-08、4.1・4.3 節。2026-12-25 に HTML 版の画面で確認）。ローダの側は ../2026-12-23_loader/check_lbuf.py の式と値。
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "2026-12-23_loader"))
from check_lbuf import IC, PULL, RX, SIDE, low

VIL, VIH, VOL, VOH = .8, 2., (.45, 1.6), (2., .1)          # V と、その値を保証する mA
LEAK = {"下位": .020, "上位": .010}                          # 5 章の数え直しの漏れ mA
IIH = .020                                                  # SN74LS244N・SN74ALS244CN の H の入力電流 mA
RUP = 47*1.05                                               # 引上げの大きい側 kΩ

print("ローダが L を出すとき（いまの受け。記憶と受けの L の上限はどちらも 0.8 V）\n\n|桁|上限 Ω|1 kΩ ±5 % の L と余り|620 Ω ＋ 620 Ω ±5 % の L と余り|1 本が保証の欄に収まる下限 Ω|\n|---|---:|---|---|---:|")
for s, (k, *_ ) in SIDE.items():
    i, v = RX["いまの受け"][s] + LEAK[s], IC[k]["vol"]
    top = (VIL - v)/(i + (5.25 - VIL)/PULL)*1000
    cell = [f"{low(v, r, i):.3f} V・{(VIL - low(v, r, i))*1000:.0f} mV" for r in (1.05, 1.24*1.05)]
    print(f"|{s}（{k}）|{top:.0f}|{cell[0]}|{cell[1]}|{5.25/IC[k]['io']*1000:.0f}|")
    assert 1240*1.05 < top and 950 > 5.25/IC[k]["io"]*1000

print("\n記憶が H を出すとき\n\n|桁|受けと漏れ µA（保証の欄 100 µA）|保証だけの H と余り|落ち着いた後の H と余り（引上げ 47 kΩ +5 %・4.75 V）|\n|---|---:|---|---|")
for s in SIDE:
    i = IIH + LEAK[s]; h = 4.75 - RUP*i
    assert i < VOH[1] and h > 2.4
    print(f"|{s}|{i*1000:.0f}|{VOH[0]:.1f} V・{(VOH[0] - VIH)*1000:.0f} mV|{h:.2f} V・{h - VIH:.2f} V|")

i = max(RX["いまの受け"].values()) + max(LEAK.values()) + 5.25/PULL
print(f"\n記憶が L を出すとき: 流れ込む電流 {i:.3f} mA（保証の欄 {VOL[1]} mA）、L {VOL[0]} V、余り {VIL - VOL[0]:.2f} V"); assert i < VOL[1]
print(f"ぶつかった記憶の足を 1.6 mA に抑える抵抗: {5.25/VOL[1]*1000:.0f} Ω 以上（上の上限を超える）")
p = 4.7*.95; print(f"引上げを 4.7 kΩ にした場合の直列抵抗の上限（下位）: {(VIL - .33)/(RX['いまの受け']['下位'] + LEAK['下位'] + (5.25 - VIL)/p)*1000:.0f} Ω")
