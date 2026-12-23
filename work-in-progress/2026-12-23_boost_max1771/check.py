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


def start(r, vin=base.MIN12, goal=HV, gate=0., lim=PS1_LIMIT, eff=EFF, load=0., dt=2e-6, end=2.):
    """入力の直列抵抗 r を通した起動。PS1 は電流制限で電圧が下がる電源、昇圧は V × 係数の電流を吸うと置く。
    gate は、入力電圧がこれより低いとスイッチが働かないと置く値。load は 178 V での出力電流（抵抗とみなす）。
    sag は立上りの途中も含めた PS1 の電圧の不足、peak は PS1 に求める電流（制限で切る前、小さな容量の分は除く）の最大。"""
    v12, vi, vo, t, sag, peak = 0., 0., 0., 0., 0., 0.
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
        vo += dt * (eff * vi * draw / max(vo, 5) - vo / 446500 - load * vo / HV) / COUT
        t += dt
        sag, peak = max(sag, cap - v12), max(peak, i + LOGIC * (v12 > 7))
        if vo >= goal:
            return dict(ms=round(t * 1e3), sag=round(sag, 2), mA=round(1e3 * peak), vi=round(vi, 2))
    return dict(ms=None, sag=round(sag, 2), mA=round(1e3 * peak), vi=round(vi, 2), vo=round(vo, 1))


def start_cc(ilim, r=8.2, drop=2.25, on=8.7, off=7.0, load=0., vin=base.MIN12, lim=PS1_LIMIT, eff=EFF, hot=False, gated=True, dt=2e-6, end=3.):
    """案 B。PS1 と昇圧の間に定電流（3 端子の可変レギュレータ＋抵抗 r。効いていない間は drop + 電流 × r だけ下がる）を置く。
    gated は、昇圧の入力が on を超えたら動かし、off を切ったら止める（SHDN）。hot は、電源が立ったあとに未充電の枝をつなぐ場合。
    返すのは、178 V に届く時刻、PS1 の電流の最大、PS1 の電圧の不足、定電流の素子の損失の最大（10 ms の平均）、止めた回数、終わりの入力電圧。"""
    v12, vi, vo, t, sag, peak, run, stops, heat, acc, n = vin if hot else 0., 0., 0., -.001 if hot else 0., 0., 0., not gated, 0, 0., 0., 0
    c12, k, reach = 10.33e-6, TON / (2 * L) * TON / (TON + TOFF), None
    while t < end:
        cap = vin if hot else vin * min(1, t / .03)
        i = 0. if t < 0 else min(ilim, max(0., (v12 - drop - vi) / r))
        want = LOGIC * (v12 > 7) + i + c12 * (cap - v12) / dt
        v12 += dt / c12 * (min(lim, max(0, want)) - LOGIC * (v12 > 7) - i)
        if gated and run != (vi >= on if not run else vi > off):
            run = not run; stops += not run
        hold = vo >= HV                                  # 設定に届いたら、要る分だけ吸う
        draw = 0. if not run or vi < 3 else min(k * vi, (vo * vo / 446500 + load * vo * vo / HV) / eff / vi) if hold else k * vi
        vi += dt / CIN * (i - draw)
        if vo < v12:
            vo = v12
        vo += dt * (eff * vi * draw / max(vo, 5) - vo / 446500 - load * vo / HV) / COUT
        t += dt
        sag, peak = max(sag, cap - v12), max(peak, i + LOGIC * (v12 > 7))
        acc += (v12 - vi) * i * dt; n += 1
        if n == 5000:
            heat, acc, n = max(heat, acc / .01), 0., 0
        if reach is None and vo >= HV:
            reach = t
    return dict(ms=None if reach is None else round(reach * 1e3), mA=round(1e3 * peak), sag=round(sag, 2), W=round(heat, 2), stops=stops, vi=round(vi, 2), vo=round(vo, 1))


def steady(r, w, v=base.MIN12):
    """直列抵抗のあとの電圧。w は昇圧の入力電力。"""
    d = v * v - 4 * r * w
    vi = (v + d ** .5) / 2 if d >= 0 else None
    return None if vi is None else dict(vi=round(vi, 2), mA=round(1e3 * w / vi, 1), loss=round((w / vi) ** 2 * r, 2))


def window(rated, w, tol=.05):
    """直列抵抗だけで守れる範囲。下は未充電の枝が急につながっても定格を超えない値、上は定電力の負荷に解がある値。"""
    lo, hi = base.MAX12 / (rated - LOGIC), base.MIN12 ** 2 / (4 * w)
    return dict(low=round(lo, 2), high=round(hi, 2), nominal=(round(lo / (1 - tol), 1), round(hi / (1 + tol), 1)), ok=lo / (1 - tol) <= hi / (1 + tol))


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
    print("--- 直列抵抗だけで守れるか（反例: 電源が立ったあとに未充電の枝がつながる）")
    print("22 Ω のとき mA", round(1e3 * (base.MAX12 / 22 + LOGIC)))
    watts = [m["mA"] / 1e3 * base.MIN12 for m in base.models()]
    for name, rated in (("THM 3-1212", .25), ("THM 6-1212", .5)):
        print(name, [window(rated, w) for w in watts])
    print("窓が開く最小の定格 mA（抵抗 ±5%）", [round(1e3 * (LOGIC + base.MAX12 * 1.05 / .95 * 4 * w / base.MIN12 ** 2)) for w in watts])
    lo, hi = 33 * .95, 33 * 1.05
    print("33 Ω ±5%: 急な接続 mA", round(1e3 * (base.MAX12 / lo + LOGIC)), "定常", [steady(hi, w) for w in watts],
          "負荷側の短絡で抵抗の損失 W", round(base.MAX12 ** 2 / lo, 1))
    for m, name in zip(base.models(), ("15 kΩ", "22 kΩ")):
        out = (m["mA"] / 1e3 * base.MIN12) * EFF / HV - HV / 446500 / HV
        for l in (0., out):
            print(name, "33 Ω +5% の起動、負荷 mA", round(1e3 * l, 2), start(hi, lim=.75, load=l), start(hi, lim=.75, load=l, gate=5))
    print("--- 案 B: THM 3-1212 のまま、定電流（1.25 V ±4% ÷ 抵抗）を挟み、入力が 8.7 V を超えたら動かし 7.0 V を切ったら止める")
    for r in (8.2, 7.5):
        cc = (1.2 / r / 1.01, 1.3 / r / .99)
        print(r, "Ω ±1%: 定電流 mA", [round(1e3 * x) for x in cc], "PS1 の電流の最大 mA", round(1e3 * (cc[1] + LOGIC)), "（定格 250）")
        for m, name in zip(base.models(), ("15 kΩ", "22 kΩ")):
            for eff in (EFF, .6):
                w = m["mA"] / 1e3 * base.MIN12 * EFF / eff
                b_ = base.MIN12 - 2.25
                vi = (b_ + (b_ * b_ - 4 * r * w) ** .5) / 2
                out = w * eff / HV - HV / 446500 / HV
                print(" ", name, "効率", eff, "定常: 入力 V", round(vi, 2), "mA", round(1e3 * w / vi), "定電流までの余り %", round(100 * (cc[0] * vi / w - 1)),
                      "起動（負荷あり）", start_cc(cc[0], r, load=out, eff=eff), "止める回路なし", start_cc(cc[0], r, load=out, eff=eff, gated=False))
        print("  無負荷の起動", start_cc(cc[0], r), start_cc(cc[1], r), "急な接続", start_cc(cc[1], r, hot=True))
    print("案 A の 33 Ω +5% で定常の解がある効率の下限（15 kΩ / 22 kΩ）", [round(EFF * w / (base.MIN12 ** 2 / (4 * hi)), 2) for w in watts])
    for m, name in zip(base.models(), ("15 kΩ", "22 kΩ")):
        out = (m["mA"] / 1e3 * base.MIN12) * EFF / HV - HV / 446500 / HV
        print("案 A", name, "33 Ω +5%、効率 0.6、負荷ありの起動", start(hi, lim=.75, load=out, eff=.6))
    for r in (8.2, 7.5):                                 # 定電流の素子だけの損失（抵抗の 1.3 V の分は除く）。電源は高い側、定電流は大きい側
        ihi = 1.3 / r / .99
        w = [(base.MAX12 - v - 1.3) * ihi for v in (3., 0.)]
        print("案 B", r, "Ω: 定電流の素子の損失 W（止める回路が働かず入力が 3 V に張り付く / 負荷側の短絡）", [round(x, 2) for x in w],
              "温度上昇 K（TO-220 の 23.5〜37.9 K/W）", [[round(x * k) for k in (23.5, 37.9)] for x in w])
    lo, hi = 30 * .99, 30 * 1.01                         # 案 A の抵抗を窓（27.84〜37.27 Ω）の下側へ寄せた場合
    print("案 A を 30 Ω ±1% にした場合: 急な接続 mA", round(1e3 * (base.MAX12 / lo + LOGIC)), "定常", [steady(hi, w) for w in watts],
          "効率の下限", [round(EFF * w / (base.MIN12 ** 2 / (4 * hi)), 2) for w in watts], "負荷側の短絡で抵抗の損失 W", round(base.MAX12 ** 2 / lo, 1))
    for m, name in zip(base.models(), ("15 kΩ", "22 kΩ")):
        out = (m["mA"] / 1e3 * base.MIN12) * EFF / HV - HV / 446500 / HV
        print("案 A", name, "30 Ω +1% の起動: 無負荷", start(hi, lim=.75), "負荷あり", start(hi, lim=.75, load=out), "同、効率 0.65", start(hi, lim=.75, load=out, eff=.65))
