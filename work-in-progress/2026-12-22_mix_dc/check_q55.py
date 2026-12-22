"""Q55（IN の終わりで命令の上位を保持する。clk U7 を交換、ctrl U14・pmem U15・U16 を追加）を入れたときの、直流の負荷と消費電流。

    python -B check_q55.py

Codex の turnaround.py が作る比較用の card（clk・ctrl・pmem）を、正本の代わりに check_dc.py へ読ませる。正本は書き換えない。
見ないもの: 遅延（turnaround.py）、RC の途中の電圧で流れる貫通電流、基板の電圧降下。
"""
import sys
import check_dc as dc
sys.path.insert(0, str(dc.HERE.parent / "2026-12-22_order"))
import turnaround
from logic_options import CANDIDATES

# TTL の H（2.4 V 前後）で受けた CMOS 入力 1 本が余分に流す電流の上限 [mA]。系列の資料の値で、頁の目視は未了
DELTA = {"HCT": 2.9, "ACT": 1.5, "AHCT": 1.5}

def delta(nets):
    """H が 3.5 V に届かない出力（バイポーラ、SRAM）で駆動される HCT・ACT・AHCT の入力を数える。"""
    rows = []
    for n, x in nets.items():
        low = [o for o in x["out"] if o[3] and o[3]["oh"] and min(v for _, v in o[3]["oh"]) < 3.5]
        if not low: continue
        rows += [(n, ref, pin, dev, DELTA[e["fam"]], low[0][0]) for ref, pin, dev, e, _ in x["inp"] if e and e.get("fam") in DELTA]
    return rows

def case(title, swap, cards):
    dc.OVERRIDE = cards
    table, bad, icc = dc.check(title, swap)
    rows = delta(dc.build(swap)[0])
    by = {}
    for n, ref, pin, dev, i, src in rows: by.setdefault((ref, dev), []).append(i)
    d = sum(i for *_, i, _ in rows)
    print(f"  TTL の H で受ける CMOS 入力 {len(rows)} 本、余分の電流は最大 {d:.1f} mA（" + "、".join(f"{r} {v} {len(x)} 本" for (r, v), x in sorted(by.items())) + "）")
    return table, {(r[1], r[2], w) for r in bad for w in r[9]}, icc, d

if __name__ == "__main__":
    SUP = {k: v for k, v in CANDIDATES.items() if k.split(".")[0] in dc.CARDS} | {"ctrl.U13": "SN74LS74AN"}
    trial = {n: turnaround.build(n) for n in ("clk", "ctrl", "pmem")}
    a = case("1 今の card.json", {}, {})
    b = case("2 型番の候補（clk U5 ACT74 と ctrl U13 LS74 の組）", SUP, {})
    c = case("3 候補 ＋ Q55 の保持の回路", SUP, trial)
    print("\nQ55 で変わる所")
    for net, ref in (("RST_n", "clk.U3"), ("T0_n", "clk.U7"), ("T3_n", "clk.U7")):
        print(f"  {net}（{ref}）: L {a[0][net, ref][4]:.3f} → {b[0][net, ref][4]:.3f} → {c[0][net, ref][4]:.3f} mA / {c[0][net, ref][5]:g} mA、H {a[0][net, ref][6]:.3f} → {b[0][net, ref][6]:.3f} → {c[0][net, ref][6]:.3f} mA")
    new = sorted((k, r) for k, r in c[0].items() if k not in b[0])
    for (net, ref), r in new: print(f"  新しい出力 {net} ← {ref} {r[3]}: L {r[4]:.3f}/{r[5]:g} mA、H {r[6]:.3f}/{r[7]:g} mA、受け {'、'.join(r[10]) or 'なし'}")
    gone = sorted(k for k in b[0] if k not in c[0])
    if gone: print("  無くなった出力: " + "、".join(f"{n} ← {r}" for n, r in gone))
    for k in sorted(k for k in c[0] if k in b[0] and abs(c[0][k][4] - b[0][k][4]) + abs(c[0][k][6] - b[0][k][6]) > 5e-4):
        print(f"  負荷が変わる {k[0]} ← {k[1]}: L {b[0][k][4]:.3f} → {c[0][k][4]:.3f} mA、H {b[0][k][6]:.3f} → {c[0][k][6]:.3f} mA")
    fresh = sorted(c[1] - b[1])
    print(f"  新しい要確認 {len(fresh)} 件" + "".join(f"\n    {' '.join(f)}" for f in fresh))
    print(f"  静止電流の最大の和 {a[2]:.0f} → {b[2]:.0f} → {c[2]:.0f} mA、TTL の H で受ける分の上限 {a[3]:.1f} → {b[3]:.1f} → {c[3]:.1f} mA、合わせて {a[2]+a[3]:.0f} → {b[2]+b[3]:.0f} → {c[2]+c[3]:.0f} mA")
    # T0_n の L を受けるシュミット入力の余裕（Codex の turnaround.md の 60 mV と同じ数字になるか）
    r = c[0]["T0_n", "clk.U7"]; vol = max(v for _, v in dc.look(r[3])["ol"])
    print(f"  T0_n の L: {r[3]} の VOL {vol} V（8 mA の条件。実際の負荷は {r[4]:.3f} mA）に対し、U14・U15 の負のしきい値の最小 0.5 V。差 {1e3*(.5-vol):.0f} mV")
    assert not fresh and abs(c[0]["RST_n", "clk.U3"][4] - 3.405) < 5e-4
