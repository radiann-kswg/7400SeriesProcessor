"""io P3 の IC（U1 SN74F138N・U2 SN74ALS138AN・U3 SN74ALS244CN、J3 の SN74ABT574A）の時間の見直し。python -B io_time.py
Q55（turnaround.py）と、IR を開く時刻の回路（check_open.py）の式と条件を使い、io の側だけ今の型番の値に替える。単位 ns。
2 通り: 今の版 A（clk U7 が LS139A、遅らせる回路なし）と、案（clk U7 AHCT139、ctrl U14・R5・C15、pmem の 221 と 573）。案は条件つき採用で、パルス幅の実測の前。"""
import sys
from math import log
from pathlib import Path
WIP = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
for d in ("2026-12-22_order", "2026-12-22_min_change", "2026-12-23_ir_open"): sys.path.insert(0, str(WIP/d))
import check_open as o
q55, PHASE, SKEW = o.q55, 2500, 20
# (最短, 最長)。TI の SN74・全温度の欄: SDFS051B p.5、SDAS055E p.4、SDAS142C p.4、SCBS191F p.5。U6・U9・U10 は ctrl の DESIGN 6 章
F138_OFF, F138_ON = (2.7, 8), (2.2, 7.5)            # G2A → Y↑／Y↓
A138_UP, A138_DN = (3, 17), (4, 17)
S244 = {"SN74ALS244CN": dict(off=(1, 13), on=(3, 20), data=(2, 10)), "SN74ALS244AN": dict(off=(2, 13), on=(7, 20), data=(3, 10))}
CLK_W, SU, HO = 3.3, 2, 2                            # 574 の CLK の幅、D の前後（設計書の試作下限。採用品の欄は 1.5 と 1.8）
U6, ACK, OR = (3, 11), (1, 5.8), ((3, 14), (3, 12))  # ALS00 の INRD_n、ACK・ZCK の OR、ALS32 の OSTB_n↑／↓
FREE_A = 276.7                                       # 今の版で CK4↑ から RSEL が R を放すまで（pmem の DESIGN 5 章）
LS139, AHCT139 = (0, 38), (1, 10.5)                  # LS139A に最短の規定は無いので 0。38 は 25 ℃・15 pF の値で、全温度の保証ではない

def table(u3, plan):
    b, d = S244[u3], AHCT139 if plan else LS139; skew = d[1] - d[0]; m = q55.margins(skew=SKEW)
    # q55 の ACK は ALS244AN の最短 2 を使っているので、型番の差だけ直す。案の無い版 A は RC の遅れが 0
    hold = m["ACK"] + b["off"][0] - 2 if plan else U6[0] + F138_OFF[0] + b["off"][0] - ACK[1] - skew - SKEW
    tau = q55.OHM*1.01*(q55.CTRL_PF*1.05 + 20)/1000
    late_on = (tau*log((5.26 - .34)/(.5 - .34)) + 2*40 if plan else 0) + 8 + F138_ON[1] + b["on"][1]       # T1 の初めから R に値が出るまで
    lo, hi = o.width()
    r = {"IN の終わり: ACK・ZCK の後に R が残る": hold,
         "IN の終わり: U3 が放してから RSEL が駆動する": (lo - o.window()[0]) if plan else None,
         "IN の始まり: RSEL が放してから U3 が駆動する": PHASE - (o.d157.PCK + o.TRIG + hi + o.SET + max(o.LE_Q.values()) + o.d157.DIFF + o.d157.SKEW + o.d157.FREE) if plan else PHASE - FREE_A - skew - SKEW,
         "IN: R がそろってから ZCK まで（要る 35 を引く）": 3*PHASE - skew - late_on - SKEW - 35,
         "OUT: OSTB8_n の L の幅（要る 3.3 を引く）": PHASE - skew - (OR[1][1] - OR[0][0]) - (A138_DN[1] - A138_UP[0]) - SKEW - CLK_W,
         "OUT: CLK↑ の後に A が残る（要る 2 を引く）": PHASE - skew - (OR[0][1] + A138_UP[1]) - SKEW - HO,
         "OUT: A がそろってから CLK↑ まで（要る 2 を引く）": 3*PHASE - skew - 20 - SKEW - SU,           # A は前の命令の ACK↑ で決まる。acc の遅れを 20 と置く
         "OUT: FN がそろってから OSTB_n↓ まで（要る 45 を引く）": 2*PHASE - skew - (o.d157.PCK + o.TRIG + hi + o.SET + max(o.LE_Q.values()) + SKEW if plan else o.d157.PCK + 1000 + SKEW) - 45}      # 1,000 は PCK→IR の枠。配線の差は別に引く
    return r

if __name__ == "__main__":
    for plan in (False, True):
        for u3 in S244:
            print(f"== {'案' if plan else '今の版 A'}、io U3 {u3}")
            for k, v in table(u3, plan).items(): print(f"  {k}: " + ("保証できない（遅らせる回路が無い）" if v is None else f"{v:.1f}{'  ← 足りない' if v < 0 else ''}"))
    now, plan = table("SN74ALS244CN", False), table("SN74ALS244CN", True)
    bad = lambda t: [k for k, v in t.items() if v is None or v < 0]
    assert len(bad(now)) == 2 and all("IN の終わり" in k for k in bad(now)) and not bad(plan)
    # 経路ごとに逆向きへ 20 ns ずつ（相対で 40 ns）ずれると、案でも残らない
    assert 31 < plan["IN の終わり: ACK・ZCK の後に R が残る"] + SKEW < 32
    # 悪い例: ctrl の C15 を外すと R が残らない
    assert q55.margins(ctrl_pf=0)["ACK"] - 1 < 0
    print("足りないのは、今の版 A の IN の終わりだけ。案では全部残る。io の型番と基板には依らない")
