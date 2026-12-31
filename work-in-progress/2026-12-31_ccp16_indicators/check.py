"""16-A44/A56: indicators, nibble selects, decoder-to-pin estimates."""
from functools import cache
from math import ceil
from itertools import product
import json
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "2026-12-24_ccp16_drive"))
import drive16 as drive
from drive16 import ctl16 as ctl


def spec(name):
    return json.loads((here.parents[1] / f"hw/elec/{name}.json").read_text(encoding="utf8"))


led = spec("SN74ALS05A")
for count in (2, 3):
    print("lamps", count, "branch and IC mA", count*2.96, led["icc_mA"]["max"]+count*2.96)
    assert 5.25/1.235 < led["output"]["IOL_mA"]
    print("zero Vf branch + IC mA", round(count*5.25/1.235 + led["icc_mA"]["max"], 3))

buffer = spec("SN74ALS244C")
chip = max(buffer["icc_mA"][state]["max"] for state in ("outputs_high", "outputs_low"))
extra = chip + 8*5.25/1.235
dynamic = 16*50e-12*5.25*100000*1000
for base in (1639, 1589):
    ma = base + extra + dynamic
    print("optional X display", ma, "mA", ceil(4750+ma*20/220), "mV")

# Potential use of DOEL_n/DOEH_n on the shared 4-bit product input.
gates = {o: (t, args.split()) for net in (ctl.NET, ctl.CLOCK)
         for o, t, args, _ in ctl.parse(net)}
oe = ctl.build(";".join(row for row in ctl.CLOCK.replace("\n", ";").split(";")
                        if row.strip().startswith(("DOEL_n ", "DOEH_n "))), "digit")
for idle, c2, c3 in product(range(2), repeat=3):
    v = oe(dict(q0=idle, c2=c2, c2_n=1-c2))
    enabled = [i for i, n in enumerate(("DOEL_n", "DOEH_n")) if not v[n]]
    assert enabled == ([] if idle else [c2])
    if enabled:
        assert (0x3210 >> (8*enabled[0]+4*c3)) & 15 == 2*c2+c3
assert drive.chips["SXL"][1]["1B"] == drive.chips["SXH"][1]["1B"] == "U0"

# Start at the local decoder enable, holding instruction and phase count stable.
# As in ctl.times(), ignore pin delays for signals already settled during q0.
@cache
def at(n):
    if n in gates:
        t, inputs = gates[n]
        a = max(at(i) for i in inputs)
        return a + ctl.SLOW[t] if a >= 0 else -1
    if n in ("q0_n", "q12"):
        return 0
    if len(n) == 4 and n.endswith("_n") and n[0] in "UH":
        return 22 if n[0] == "U" else 22+44
    return -1


for name in "SB_n QR_n BLE SELX M MH U0 OVR RRELL RRELH RW DOEL_n DOEH_n".split():
    print(name, at(name))
assert at("OVR") == -1
as157 = spec("SN74AS157")
mux = max(row["max"] for row in as157["delay_ns"]["paths"] if row["from"] == "A or B")
print("S via U0", at("U0")+mux, "GW_n after q2_n", 2*ctl.SLOW["00"])


def sensitized(word, count):
    m = ctl.Machine({})
    m.ir, m.cnt = word, count
    settled = m.signals()

    @cache
    def visit(n):
        if n not in gates:
            return -1 if n[0] in "UH" and settled[n] else at(n)
        typ, inputs = gates[n]
        t = [visit(pin) for pin in inputs]
        # A constant 1 masks OR, a constant 0 masks AND and NAND.
        if any(delay < 0 and settled[pin] == int(typ == "32")
               for pin, delay in zip(inputs, t)):
            return -1
        return max(t)+ctl.SLOW[typ] if max(t) >= 0 else -1

    return tuple(visit(n) for n in "SB_n BLE U0_n U0 M MH SELX RRELL RRELH RW".split())


shf = {sensitized(ctl.isa16.enc(4, fn, 0, d, 0, s), 3)
       for g, fn, _ in ctl.isa16.OPS.values() if g == "SHF"
       for d, s in product(range(8), repeat=2)}
assert len(shf) == 1
assert shf == {(101,147,-1,-1,-1,-1,-1,46,46,236)}
assert sensitized(0xE302, 128) == (87,133,22,33,87,87,-1,46,46,-1)
assert sensitized(0xE302, 129) == (-1,)*7 + (46,46,-1)
print("SHF/MUL controls", shf, sensitized(0xE302, 128), sensitized(0xE302, 129))

# Correct placeholder input current only at the shared S mux data pins.
loads = drive.table(show=False)[0]
pin = next(p for p in as157["inputs"] if "1B" in p["pins"])
for n, index in (("U0", "1B"), ("U0_n", "2B")):
    assert all(drive.chips[ch][1][index] == n for ch in ("SXL", "SXH"))
    _, limit, local, ext, _ = loads[n]
    low = local[0] + ext[0] + 2*(abs(pin["IIL_mA"])-drive.TTL[0])
    high = local[1] + ext[1] + 2*(pin["IIH_uA"]-drive.TTL[1])
    print(n, low, high, limit)
    assert low <= limit[0] and high <= limit[1]
for family in ("SN74ALS257A", "SN74F257"):
    data = spec(family)["inputs"][0]
    print(family, "Q per bit", 2.8-0.8+abs(data["IIL_mA"])+0.02,
          240-80+data["IIH_uA"]+20)
