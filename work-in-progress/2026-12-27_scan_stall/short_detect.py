"""陽極を切るフォトカプラ（U1〜U8）の短絡を二次側で見つけ、昇圧の停止（SD_R）に載せる回路と、止めた後に管が消えるまでの時間。机上の計算だけ。README 7 章。
使い方: python -B work-in-progress/2026-12-27_scan_stall/short_detect.py（数秒、標準ライブラリだけ）

EM1〜8（フォトカプラが入ると高圧がそのまま出る点）から 1 MΩ ずつを 1 点 SN に集めると、「同時に入っている桁の数」に比例する電圧になる。
正常なら 1 桁まで。1 個が短絡すると、ほかの桁の番のたびに 2 桁になる。LM393 で比べ、越えたら SD_R を GNDS へ落とす。もう 1 回路が基準も落とし、高圧が下がるまで戻らない。
"""
import math
from itertools import product

RA, RB, C = 1e6, 6.2e3, 2.2e-6                      # EM ごと（±1 %）、SN の下側（±1 %）、ならし（±20 %）
R1, R2 = 10e3, 4.3e3                                # 基準: V5S から R1・R2（±1 %）
VIO, IB, VOL = 9e-3, 400e-9, 0.7                    # LM393 の全温度の最大（TI SLCS005AH p.8。VOL は 4 mA のとき）
T3 = (55e-6, 147e-6, 432e-6)                        # 発振の周期（check.py）
HV, VT = (178 * .97, 178 * 1.03), (135, 145)        # 高圧、管の維持電圧（下書きの値）
CH, RD = 4.7e-6, 446.5e3                            # 高圧の容量と放電の抵抗（boost_stop のモデルの値。実物の容量は未測定）
pm = lambda x, p: (x * (1 - p), x * (1 + p))
good = []


def ok(name, cond): good.append(bool(cond)); print(("  合 " if cond else "  不合格 ") + name)


def digits(vref, hv, ra, rb, o): return ((vref + o) / rb - o / VIO * IB) / ((hv - vref - o) / ra)              # 入力の電流は SN へ出る向き


refs = [v * b / (a + b) for v, a, b in product((4.75, 5.25), pm(R1, .01), pm(R2, .01))]
edge = [digits(r, hv, a, b, o) for r, hv, a, b, o in product(refs, HV, pm(RA, .01), pm(RB, .01), (VIO, -VIO))]
print(f"1. 止める境目 {min(edge):.2f}〜{max(edge):.2f} 桁分（公称 {digits(5 * R2 / (R1 + R2), 178, RA, RB, 0):.2f}）")


def fall(hv, n, dt, vt, r=15e3, ch=CH): return hv - dt / ch * (hv / RD + n * hv / RA + n * max(0., hv - vt) / r)


def run(short, t, hv, ra, rb, c, vref, vlow=None, td=0., secs=.4, vt=135.):
    """落ち着いた後の SN の最大、止めるまで（秒）、止めてから SN が vlow を割るまで（秒。割らなければ None）。1 桁の枠は 8 周期で、頭の 1 周期が消灯。td はフォトカプラの切れる遅れ"""
    v = now = hi = 0.; k = 0; trip = back = None
    while now < secs and (trip is None or vlow is not None and back is None):
        marks = sorted({0., min(td, t), t, 8 * t}); cur, prev = k % 8, (k - 1) % 8; k += 1
        for a, b in zip(marks, marks[1:]):
            on = ({cur} if a >= t else set()) | ({prev} if a < td else set()) | ({short} if short is not None else set())
            n = len(on); g = n / ra + 1 / rb; to = n * hv / ra / g; v = to + (v - to) * math.exp(-(b - a) * g / c)
            if trip is not None: hv = fall(hv, n, b - a, vt)
            if trip is None and v > vref: trip = now + b
            if trip is not None and vlow is not None and back is None and v < vlow: back = now + b - trip
            if now > 12 * rb * c: hi = max(hi, v)
        now += 8 * t
    return hi, trip, back


# ---- 2. 正常な走査で止まらないこと、1 個の短絡で必ず止まること
ends = lambda: product(T3, HV, pm(RA, .01), pm(RB, .01), pm(C, .2))
low, hot = min(refs) - VIO, max(refs) + VIO
norm = max(run(None, *e, 9)[0] for e in ends()); print(f"2. 正常な走査の SN の最大 {norm:.3f} V、基準の最小 {low:.3f} V"); ok("正常な走査では止まらない", norm < low)
for t in T3:
    td = next(x * t / 20 for x in range(400) if max(run(None, t, HV[1], RA * .99, RB * 1.01, c, 9, td=x * t / 20, secs=.3)[0] for c in pm(C, .2)) >= low)
    print(f"   周期 {t * 1e6:.0f} µs: フォトカプラの切れる遅れ {td * 1e6:.0f} µs までは誤って止まらない")
got = [run(3, *e, hot)[1] for e in ends()]; ok(f"1 個の短絡で、端の {len(got)} 組の全部が止まる", all(got))
trip = max(x or 9 for x in got); print(f"   止めるまで {min(x or 9 for x in got) * 1e3:.0f}〜{trip * 1e3:.0f} ms")
keep = min(run(3, *e, hot, VOL + VIO, secs=20, vt=vt)[2] or 20 for e in ends() for vt in VT)
print(f"   止める線を保つ時間の最小 {keep * 1e3:.0f} ms（高圧が下がって SN が {VOL + VIO:.2f} V を割るまで。走査が続いたままと置く）"); ok("C63 の放電（遅い側 67 ms）が終わるまで保つ", keep > .134)


# ---- 3. 昇圧が止まってから、短絡した桁の管が消えるまで（陰極が引かれたままと置いた、長い側）
def dark(n, ch, r, vt, i_off=0.):
    hv, now = HV[1], 0.
    while hv - vt > i_off * r: hv = fall(hv, n, 1e-4, vt, r, ch); now += 1e-4
    return now


print("3. 昇圧が止まってから、短絡した桁の電流がほぼ 0（0.1 mA）・0 になるまで")
for ch in (CH, CH * 1.2, CH * 2):
    x = [dark(1, ch, r, vt, i) for i in (1e-4, 0) for r, vt in product(pm(15e3, .05), (120, 135, 145))]; print(f"   高圧の容量 {ch * 1e6:.1f} µF: {max(x[:6]) * 1e3:.0f} ms・{max(x[6:]) * 1e3:.0f} ms（維持電圧 120〜145 V の悪い側）")
print(f"   陰極が切れて管に流れないとき: 高圧は放電の抵抗だけで下がり、60 V まで {RD * CH * math.log(HV[1] / 60):.1f} 秒（短絡した桁の 1 MΩ があれば {CH / (1 / RD + 1 / RA) * math.log(HV[1] / 60):.1f} 秒）")
print(f"4. SD_R を落とす電流 {5.25 / 9.9e3 * 1e3:.2f} mA（LM393 の保証は 1.5 V で 6 mA。25 ℃）、SD_R は最大 {VOL} V。1 MΩ は {HV[1] / RA / .99 * 1e3:.2f} mA・{HV[1] ** 2 / RA / .99 * 1e3:.0f} mW")
print(f"   見えないもの: ほかの桁が切れている間の短絡（1 桁分 < {min(edge):.2f}）、管の短絡が重なり高圧が 134 V に下がるとき（{(1 + 7 * 14 / 128) * 134 / 178:.2f} 桁分）")
raise SystemExit(not all(good))
