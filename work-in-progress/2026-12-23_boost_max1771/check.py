"""MAX1771 の汎用昇圧モジュールを nixie_iso につないだときの机上計算。高圧の通電・製造は保留。"""
import sys
from math import log
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1] / p) for p in ("2026-12-22_order", "2026-12-22_nixie_iso")]
import nch6300 as base

# 基板の刻印と表示: R1 = R050、コイル 101、入力 220 µF 16 V、出力 4.7 µF 400 V、R2 = 155
RS, L, CIN, COUT, R2 = .050, 100e-6, 220e-6, 4.7e-6, 1.5e6
VREF, TON, TOFF = 1.5, 16e-6, 2.3e-6            # MAX1771 の資料の本文
HV, EFF = 178, .75                               # 設定と、base と同じ効率の仮定
PS1_W, PS1_LIMIT, PS1_C = 3, .375, 130e-6        # THM 3-1212: 3 W、制限 150%（代表値）、容量の上限
LOGIC = base.models()[0]["logic_A"]


def source(vin, vcs=.100, l=L, hv=HV, eff=EFF):
    """1 回ずつ電流を 0 に戻す動き（コイルの抵抗と飽和は入れない）で、出せる電流の上限。"""
    ton = min(TON, l * vcs / RS / vin)
    ip = vin * ton / l
    fall = l * ip / (hv - vin)
    energy = l * ip * ip / 2 + vin * ip * fall / 2
    return dict(ip=ip, ton=ton * 1e6, mJ=energy * 1e3, mA=1e3 * eff * energy / (ton + max(TOFF, fall)) / hv)


def start(r, vin=base.MIN12, goal=HV, gate=0., lim=PS1_LIMIT, eff=EFF, dt=2e-6, end=2.):
    """入力の直列抵抗 r を通した起動。PS1 は電流制限で電圧が下がる電源、昇圧は V × 係数の電流を吸うと置く。
    gate は、入力電圧がこれより低いとスイッチが働かないと置く値。"""
    v12, vi, vo, t, low = 0., 0., 0., 0., 99.
    c12 = 10.33e-6
    k = TON / (2 * L) * TON / (TON + TOFF)
    while t < end:
        cap = vin * min(1, t / .03)              # 立上り 30 ms（代表値）
        i = (v12 - vi) / r
        want = LOGIC * (v12 > 7) + i + c12 * (cap - v12) / dt
        v12 += dt / c12 * (min(lim, max(0, want)) - LOGIC * (v12 > 7) - i)
        draw = k * vi * (vi > max(3, gate))
        vi += dt / CIN * (i - draw)
        if vo < v12:
            vo = v12
        vo += dt * (eff * vi * draw / max(vo, 5) - vo / 446500) / COUT
        t += dt
        if t > .06:
            low = min(low, v12)
        if vo >= goal:
            return dict(ms=round(t * 1e3), v12_min=round(low, 2), vi=round(vi, 2))
    return dict(ms=None, v12=round(v12, 2), vi=round(vi, 2), vo=round(vo, 1))


def steady(r, w, v=base.MIN12):
    """直列抵抗のあとの電圧。w は昇圧の入力電力。"""
    d = v * v - 4 * r * w
    vi = (v + d ** .5) / 2 if d >= 0 else None
    return None if vi is None else dict(vi=round(vi, 2), mA=round(1e3 * w / vi, 1), loss=round((w / vi) ** 2 * r, 2))


if __name__ == "__main__":
    print("モジュールの上限", {n: {k: round(v, 2) for k, v in source(*a).items()} for n, a in {
        "12 V・100 mV": (12,), "11.77 V・85 mV（仮）": (base.MIN12, .085), "同、コイル -30%": (base.MIN12, .085, 70e-6),
        "同、コイル +20%": (base.MIN12, .085, 120e-6)}.items()})
    for m, name in zip(base.models(), ("15 kΩ", "22 kΩ")):
        i = m["mA"] / 1e3 * base.MIN12
        print(name, "昇圧の出力 mA", round(1e3 * i * EFF / base.HIGH, 2), "入力 W", round(i, 3))
        for r in (0, 10, 22, 33):
            print("  直列", r, "Ω", steady(r, i))
    left = PS1_W - base.MAX12 * LOGIC
    print("PS1 の 3 W から昇圧に回せる", round(left, 2), "W → 178 V で", round(1e3 * left * EFF / HV, 1), "mA")
    print("8 桁を同時に 3.5 mA で点ける場合", 8 * 3.5, "mA")
    print("PS1 の出力の容量", round((CIN + 10.33e-6) * 1e6), "µF（公称）/ 上限 130。+20% で", round(1.2 * (CIN + 10.33e-6) * 1e6))
    tail = 2 * 470000 * 1.05 * COUT * 1.2
    print("放電 60 V まで 秒", {round(v): round(tail * log(v / 60), 1) for v in (base.HIGH, base.CLAMP_HOT)})
    print("R3 + 可変 10〜15 kΩ と読んだときの設定範囲", [round(VREF * (1 + R2 / r), 1) for r in (15e3, 10e3)])
    e = source(12)["mJ"] / 1e3
    print("軽い負荷の動作周波数 kHz", [round(m["mA"] / 1e3 * base.MIN12 / e / 1e3, 1) for m in base.models()],
          "容量だけの波打ち V", round(e * EFF / COUT / HV, 2))
    for r in (.5, 10, 22, 33):
        print("起動", r, "Ω", start(r), "スイッチが 5 V から", start(r, gate=5))
