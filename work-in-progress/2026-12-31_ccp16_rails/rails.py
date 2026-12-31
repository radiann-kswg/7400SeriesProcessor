"""16-A13/14/48. Reproduce the comparison in mA, mV, us, uF and ns."""
import json
import sys
from itertools import product
from math import ceil
from pathlib import Path

folder = Path(__file__).resolve().parent
root = folder.parents[1]
sys.path.insert(0, str(folder.parent / "2026-12-23_ccp16_requirements"))
import req16

spec = (root / "docs/design/REQUIREMENTS16.md").read_text(encoding="utf8")
lines = spec.split("| 板 | 今の値 | 8 の仮の枠で数えた値 |")[1].splitlines()
base = [tuple(int(v.strip().replace(",", "")) for v in line.split("|")[2:4])
        for line in lines[2:8]]
assert tuple(map(sum, zip(*base))) == (5326, 5846)
for i, last in enumerate(("mul", "ram")):
    for col in (0, 1):
        cards = sum(req16.s8.AMPS[c][col] for c in ("alu8", "acc", "bsel", "rsel", last))
        assert cards + 4*50 == base[i][col]  # LS670 already counted


def current(part):
    return json.loads((root / f"hw/elec/{part}.json").read_text(encoding="utf8"))["icc_mA"]["max"]


def budget(col, mux, timer):
    boards = [row[col]*10 for row in base]  # 0.1 mA
    for i in (0, 1):
        boards[i] += 10*(53+27+2*28+current(mux))
    boards[4] += 10*(14+8+timer)+33
    return boards


totals = []
for col, mux, timer in product((0, 1), ("SN74ALS257A", "SN74F257"), (11, 27)):
    values = budget(col, mux, timer)
    totals.append(sum(values))
    print(col, mux, timer, [n/10 for n in values], "total", sum(values)/10)
assert totals == [56623,56783,56803,56963,61823,61983,62003,62163]
for n in (totals[5], totals[7]):
    watts = 5*n/10000 + 5*1.45 + 3.75
    print("provisional W and input A", watts, watts/12, watts/9.38)

# Require V at the load, rounding UP to the next mV; ESR in milliohms.
def minimum_mv(ma, uf, esr=0, delay=0):
    return 4750 + ceil(ma*(20+delay)/uf + ma*esr/1000)


for mux in ("SN74ALS257A", "SN74F257"):
    for board, n in enumerate(budget(1, mux, 27)[:2]):
        ma = n//10
        print(mux, ma, "mV", minimum_mv(ma, 220), minimum_mv(ma, 176, 30, 2))
        assert 4640 < 4750 < minimum_mv(ma, 220) < 5000
        assert (minimum_mv(ma, 176, 30, 2) > 5000) == (board == 0)

# LS-only direct WEQ fanout check at the LOW input-current test point.
sink_ua = 2*400 + 2*800 + 800
assert sink_ua == 3200 and 400/10 == 40  # 0.4 V / 10 kohm
assert 300 + 2*20 + 2*20 + 40 > 400

# Alternative only for the input budget. One extra pin if both NAND inputs tied.
for pins in (5, 6):
    for ohms in (9500, 10500):
        assert pins*ohms/1000 <= 63  # mV if each input sources 1 uA
        assert 3e6/ohms + pins < 400  # uA, comparison at 3 V

# Non-overlapping additions: one expansion reservation and extra lamps only.
for ma in (1639, 1589):
    print("with 16 extra lamps", ma+16*2.96, "plus card", round(ma+16*2.96+624, 2))
    assert (ma+16*2.96+624) > 2000

# q1 to q2 end. Set aside LS670 D setup; keep the two ALUs serial.
ck, _, reg, sel, _, alu, out, _ = [row[3] for row in req16.s8.DELAY]
available = 5000*(1-req16.WIRE)
common = ck + sel + out + 10
old = common + reg + sel + 2*alu
bounded = common + reg + 20 + 2*alu
paths = (old, bounded, old-alu, common+2*alu, common+alu)
assert [available-x for x in paths] == [-10, 170, 990, 1190, 2190]
assert [available-bounded-d for d in (169,170,171)] == [1,0,-1]


def fits(w_start, w_end, addr_ready, addr_change, data_ready, data_change):
    return (w_end-w_start >= 25 and w_start-addr_ready >= 15 and
            addr_change-w_end >= 5 and w_end-data_ready >= 10 and data_change-w_end >= 15)


edges = [2500, 5000, 2485, 5005, 4990, 5015]
assert fits(*edges)
for i, delta in enumerate((1, -1, 1, -1), 2):
    shifted = edges.copy()
    shifted[i] += delta
    assert not fits(*shifted)
for width in (24, 25, 26):
    assert fits(2500, 2500+width, 200, 7500, 2500, 6250) == (width >= 25)
print("conditional reserves", [available-x for x in paths])
