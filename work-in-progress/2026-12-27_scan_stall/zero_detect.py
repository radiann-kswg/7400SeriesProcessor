"""受光の側の短絡を、「消灯のたびに全桁が本当に切れたか」で見つける回路。机上の計算だけ。**取り下げた形（README 9 章）**。README 8 章（7 章の「同時に入っている桁の数」で見る形の置き換え）。
使い方: python -B work-in-progress/2026-12-27_scan_stall/zero_detect.py（数秒、標準ライブラリだけ）

EM1〜8 から 1 MΩ（499 kΩ を 2 本直列）ずつを SN に集める。全桁が切れたときだけ SN が下がり、LM393 の 1 回路目が CT を放電する。
どれか 1 桁でも切れなければ CT が上がり続け、2 回路目が SD_R を GNDS へ落とす。表示の内容（何桁が有効か）に関係しない。
"""
import math
from itertools import product

RA, RB, CS = 998e3, 6.2e3, 1e-9                     # EM ごと（499 kΩ × 2 直列）、SN の下側（12.4 kΩ × 2 並列）、雑音よけ
R1, R2 = 10e3, 1.24e3                               # 「切れた」の基準: V5S から
R3, R4 = 100e3, 100e3                               # 期限の基準: V5S から
RT, CT = 680e3, 33e-9                               # 期限（フィルム ±10 %）
VIO, IB, VOL, ISINK = 9e-3, 400e-9, 0.7, 4e-3       # LM393 の全温度の最大（TI SLCS005AH p.8。VOL は 4 mA のとき）
T3 = (55e-6, 147e-6, 432e-6)                        # 発振の周期（check.py）
HV = (178 * .97, 178 * 1.03)
pm = lambda x, p=.01: (x * (1 - p), x * (1 + p))
good = []


def ok(name, cond): good.append(bool(cond)); print(("  合 " if cond else "  不合格 ") + name)


V5 = (4.75, 5.25)
ref = [v * b / (a + b) + o for v, a, b, o in product(V5, pm(R1), pm(R2), (VIO + IB * R2, -VIO))]                     # SN と比べる電圧
em = [(x - i) * (ra + rb) / rb for x, ra, rb, i in product(ref, pm(RA), pm(RB), (0, IB * RB))]                      # 1 桁だけのとき、基準に当たる EM の電圧
print(f"1. 「切れた」とみなす EM の電圧 {min(em):.0f}〜{max(em):.0f} V（1 桁分の {min(em) / HV[1]:.2f}〜{max(em) / HV[0]:.2f}）。SN は 1 桁で {178 * RB / (RA + RB):.2f} V")
ok("管が短絡して高圧が 134 V に下がっても、1 桁の短絡を「切れていない」と読む", max(em) < 134)

# ---- 2. 期限: 正常な走査（1 枠 8 周期に 1 回、全桁が切れる）で CT が越えないこと、切れないときに落とすまで
top = lambda v, r3, r4: v * r4 / (r3 + r4)
def rise(v0, v, rt, ct, i, t): end = v + i * rt; return end + (v0 - end) * math.exp(-t / rt / ct)
def late(v0, v, rt, ct, i, x): end = v + i * rt; return rt * ct * math.log((end - v0) / (end - x))
C2 = list(product(V5, pm(R3), pm(R4), pm(RT), pm(CT, .1), (0, IB)))
worst = min(top(v, a, b) - VIO - rise(VOL, v, rt, ct, i, 8 * T3[2]) for v, a, b, rt, ct, i in C2)
first = min(late(VOL, v, rt, ct, i, top(v, a, b) - VIO) for v, a, b, rt, ct, i in C2); last = max(late(0, v, rt, ct, i, top(v, a, b) + VIO + IB * 5e4) for v, a, b, rt, ct, i in C2)
print(f"2. 1 枠の最長 {8 * T3[2] * 1e3:.2f} ms、期限 {first * 1e3:.1f}〜{last * 1e3:.1f} ms、正常なときの余り {worst:.2f} V"); ok("正常な走査では、消灯を 1 回見落としても落とさない", first > 16 * T3[2])
draw = max(ct * (top(v, a, b) - VOL) / (ISINK - v / rt) for v, a, b, rt, ct, i in C2); print(f"   CT を戻すのに要る時間 {draw * 1e6:.0f} µs まで（期限の直前から 0.7 V まで、4 mA で）")

# ---- 3. 消灯の長さに対して許される、フォトカプラの切れる遅れ。EM は切れた後、浮いた容量を 1 MΩ だけで放電する
print("3. フォトカプラの切れる遅れの上限（µs。負は成り立たない）\n|周期|浮いた容量|消灯 1 周期|2 周期|3 周期|\n|---:|---:|---:|---:|---:|")
for t, cs in product(T3, (20e-12, 50e-12)):
    down = max(pm(RA)[1] * cs * math.log(HV[1] / min(em)), 0) + 3 * RB * 1.01 * CS * 1.1 + 2e-6 + draw                # EM が下がる・SN のならし・LM393 の応答・CT を戻す
    print(f"|{t * 1e6:.0f} µs|{cs * 1e12:.0f} pF|" + "|".join(f"{(n * t - down) * 1e6:.0f}" for n in (1, 2, 3)) + "|")

# ---- 4. 表示の内容・短絡した桁・走査の止まり方の全部（論理。遅れは 3. に任せる）
def seen(mask, short, stop=None):
    """256 通りの表示と短絡（None か 0〜7）で、1 周のうち全桁が切れる時があるか。stop は走査が止まった場所（桁、消灯か）"""
    slots = [(d, b) for d in range(8) for b in (1, 0)] if stop is None else [stop]
    return any(not ((0 if b else mask >> d & 1) or short is not None) for d, b in slots)
ok("全 256 表示: 正常なら落とさず、1 個の短絡（8 通り）は全部落とす", all(seen(m, None) and not any(seen(m, s) for s in range(8)) for m in range(256)))
ok("走査が、点いている桁で止まると落とし、消灯か消えている桁で止まると落とさない", all(seen(m, None, (d, b)) == bool(b or not m >> d & 1) for m in range(256) for d in range(8) for b in (0, 1)))
ok("桁の線 1 本が入ったまま（表示に関係なく）なら落とす", not any(seen(m, d) for m in range(256) for d in range(8)))

# ---- 5. 入力の故障と、止めた後
sn = lambda n, r: HV[1] * n / r / (n / r + 1 / (RB * 1.01))
one = HV[1] * (1 / (499e3 * .99) + 7 / (RA * .99)) / (1 / (499e3 * .99) + 7 / (RA * .99) + 1 / (RB * 1.01))
print(f"5. SN の最大: 1 桁 {sn(1, RA * .99):.2f} V、499 kΩ が 1 本短絡した 1 桁 {sn(1, 499e3 * .99):.2f} V、同じ故障で 8 桁が全部入る {one:.1f} V（LM393 の入力の絶対最大 36 V）、12.4 kΩ が 1 本開放した 1 桁 {HV[1] / (1 + RA * .99 / 12.524e3):.2f} V")
ok("499 kΩ が 1 本短絡しても、SN は 36 V に届かない（V5S へ逃がすダイオードは要らない）", one < 36)
print(f"   止めた後、高圧が {max(em):.0f} V（悪い側）まで下がると SN が戻り、SD_R を離す。C63 は遅い側 67 ms で抜ける")
tau = 4.7e-6 / (1 / 446.5e3 + 1 / RA); print(f"   管が消えてから（120 V）{max(em):.0f} V まで {tau * math.log(120 / max(em)) * 1e3:.0f} ms（4.7 µF、短絡した桁の 1 MΩ 込み）"); ok("C63 が抜けるまで離さない", tau * math.log(120 / max(em)) > .134)
raise SystemExit(not all(good))
