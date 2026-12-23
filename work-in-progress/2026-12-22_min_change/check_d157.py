"""D157（母板ごとの枠）を当てたときの、T0_n・IR の出力・PCK→IR・IN の始まり。計算だけで、採否は未決。

    python -B check_d157.py
"""
from math import log

import check_latch as c

# docs/design の枠（235f8eb、所有者が部分採用）。L は mA、H は µA、時間は ns
T0_FRAME, T0_REAL = 410, 3                    # T0_n の入力の合計 µA: 枠（ctrl 0.4 mA + pmem 0.01 mA）と、比較図の CMOS 3 入力
IR_OUT = (24, 3000)                           # IR の出力保証
DRIVE = {"SN74HCT573N": (6, 6000), "SN74ALS573CN": (24, 2600)}   # SCLS176G p.5、SDAS048D p.3
PCK, FETCH, FREE, T0 = 200, 1000, 500, 2500   # CK4→PCK、PCK→IR、INRD と RSEL の配分、1 位相
DIFF, SKEW, BUF = 9.5, 20, 18                 # AHCT139 の出力どうしの差、配線と到着の差、LS244 の D→Y


def vt_margin(ua):
    """HCT14 の VT− の最小 500 mV までの差。資料が保証する欄は 50 µA（0.1 V）と 8 mA（0.44 V）だけ。"""
    assert ua <= 8000
    return 500 - (100 if ua <= 50 else 440)


def fetch(pf, le, extra=0):
    """T0_n↓ から IR の確定まで。直接 573 なら extra 0、後ろに 244 を残すなら BUF。"""
    hi = c.q55.OHM * 1.01 * (pf * 1.05 + 20) / 1000
    return hi * log((5.26 - .34) / (.5 - .34)) + 3 * 48 + le + extra + DIFF + SKEW


def largest(le, extra=0):
    f0, f1 = fetch(0, le, extra), fetch(1, le, extra)
    return (FETCH - f0) / (f1 - f0)


if __name__ == "__main__":
    print("T0_n: 実負荷", T0_REAL, "µA で", vt_margin(T0_REAL), "mV、枠いっぱい", T0_FRAME, "µA で", vt_margin(T0_FRAME), "mV")
    for part, (low, high) in DRIVE.items():
        print(part, "L", low, "/", IR_OUT[0], "mA", low >= IR_OUT[0], " H", high, "/", IR_OUT[1], "µA", high >= IR_OUT[1])
    pf = c.q55.MEM_PF
    for name, le, extra in (("下位 573 直結", 44, 0), ("上位 573 直結", 20, 0), ("下位 573 のあとに 244", 44, BUF)):
        t = fetch(pf, le, extra)
        print(f"{name}: C19 {pf} pF で PCK→IR {t:.0f} ns（枠 {FETCH}）、IN の始まりに R が空くまで {PCK + t + FREE:.0f} ns（T0 は {T0}）、"
              f"枠に収まる C19 は {largest(le, extra):.1f} pF まで")
    need = next(p / 10 for p in range(10000) if c.q55.margins(ctrl_pf=107.81, mem_pf=p / 10)["RSEL"] >= 0)
    print("IN の終わりに要る C19 は", need, "pF 以上（ACK の保持を C15 107.81 pF まで詰めたとき）")
    late = 720 + 44 + BUF + DIFF + SKEW
    print("開く時刻が 420〜720 ns に入る場合（244 を残す案）: PCK→IR", late, "、残り", FETCH - late, "、IN の始まり", PCK + late + FREE)
    assert vt_margin(T0_REAL) == 400 and vt_margin(T0_FRAME) == 60
    assert not any(l >= IR_OUT[0] and h >= IR_OUT[1] for l, h in DRIVE.values())
    assert largest(44) < need and fetch(pf, 44) > FETCH and PCK + fetch(pf, 20) + FREE > T0
    assert PCK + late + FREE < T0
