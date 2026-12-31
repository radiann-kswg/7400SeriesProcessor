"""Check the saved ngspice run by integrating capacitor and trace currents.
Time in us, voltage in V, currents in A, resistance in ohms, L in uH, C in uF.
"""
from pathlib import Path
import csv

here = Path(__file__).resolve().parent


def params(fields):
    return dict((k, float(v)) for k, v in (s.split("=") for s in fields))


def transient(cb, rb, cl, rl, l, tr, amps, bleed, le, step_ns):
    rb, rl, l, le = (v/1000 for v in (rb, rl, l, le))
    bank = tip = 4.92
    current = 0.
    vmin, when = 10., None
    dt = step_ns/1000

    for t in range(0, 25000, step_ns):
        # Approximating the 1 ns release ramp by a step at 5 us.
        back = bleed if t < 5000 else 0.
        rate = amps*1000/tr if t < tr else 0.
        load = amps*min(t/tr, 1.)
        # Cable current = load + current into the local capacitor.
        head = bank - rb*back - (rb+.015)*current
        slope = (head-tip-rl*(current-load)+le*rate)/(l+le)
        voltage = head-l*slope
        if voltage < vmin:
            vmin, when = voltage, t
        mid_i = current+dt*slope/2
        mid_v = bank-dt*(current+back)/(2*cb)
        mid_c = tip+dt*(current-load)/(2*cl)
        mid_load = load+dt*rate/2
        current += dt*(mid_v-rb*back-(rb+.015)*mid_i-mid_c-rl*(mid_i-mid_load)+le*rate)/(l+le)
        bank -= dt*(mid_i+back)/cb
        tip += dt*(mid_i-mid_load)/cl
        # Left limit of ramp end. The inductor voltage jumps when dI/dt changes.
        if t+step_ns == tr:
            head = bank - rb*back - (rb+.015)*current
            before = head-l*(head-tip-rl*(current-amps)+le*rate)/(l+le)
            if before < vmin:
                vmin, when = before, t+step_ns
    head = bank-(rb+.015)*current
    end = head-l*(head-tip-rl*(current-amps))/(l+le)
    return (end, 25000, end) if end < vmin else (vmin, when, end)


def check():
    lines = (here/"hold.cir").read_text().splitlines()
    base = params(next(x for x in lines if x.startswith(".subckt")).split()[4:])
    cases = {p[1]: base | params(p[3:]) for p in map(str.split, lines) if p[0].startswith("X")}
    with (here/"ngspice.csv").open() as f:
        reference = {row["node"]: (float(row["min_v"]), float(row["end_v"]))
                     for row in csv.DictReader(f)}
    assert cases.keys() == reference.keys()
    for name, case in cases.items():
        bottom, t, end = transient(**case, step_ns=1)
        low, last = reference[name]
        print(f"{name:8} minimum {bottom:.6f} at {t:5} ns, final {end:.6f}")
        assert abs(bottom-low) < .00025 and abs(end-last) < .00025, name
        assert (bottom >= 4.75) == (low >= 4.75), name


if __name__ == "__main__":
    check()
