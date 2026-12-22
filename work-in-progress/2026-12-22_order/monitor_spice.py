"""Independent combined tests on the dual_monitor d6370a8 netlist, ngspice 42."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from runpy import run_path
import sys


def verify(rows):
    # All B comparator outputs held low. Times are relative to loss of input headroom.
    for (amp, rv, cap), (shared, split) in rows.items():
        assert shared["pb"] > 4 and split["pb"] > 4, (amp, rv, cap)
        assert split["lead"] > 0 and split["safe"] > 10.018e-6, split
        assert shared["safe"] > 10.018e-6 and shared["lead"] < 0, shared
        assert split["gap"] > shared["gap"], shared
    assert rows[.42, 10000, 470][0]["gap"] < 0
    assert rows[.42, 10100, 470][0]["gap"] > .83e-6
    assert rows[.8, 10000, 560][0]["gap"] < 0 < rows[.8, 10100, 560][0]["gap"]
    assert all(r["uv"] < 0 for pair in rows.values() for r in pair)


def run():
    base = Path(__file__).resolve().parent
    other = base.parents[2] / "7400SeriesProcessor" / "work-in-progress"
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else other / "2026-12-22_dual_monitor"
    m = run_path(str(src / "check_r160.py"))
    d, setr = m["D"], m["setr"]
    assert d["gate"]["U8"]["5"] == d["gate"]["U5"]["5"] == "pf_n"
    # Duplicate PF divider, feedback, pull-up and input C. Keep U2.13 TMO.
    pf = """Rfa vbulk pa 29400
Rfb pa 0 10200
Cfa pa 0 2.2n
Rfc vref pfa 1k
Rfd faila pfa 130k
Rfe vcc faila 4.7k
Xfa pa pfa faila vbulk CMP"""
    def deck(amp, rv, cap, rising, setup, meas):
        parts = dict(m["GOOD"], cj=cap, ej=35 if cap == 560 else 50)
        net = m["N"](setup, "48m", meas, step="1u", ij=amp, **parts)
        # Same equivalent threshold approximation as check_r160.cut for low corners.
        net = m["mod"](m["centre"](160, 3 if rising else 0))(net)
        for r in ("R45", "R65"):
            net = setr(r, rv if rising else rv + d["LOW"] - 10000)(net)
        return net

    def separate(net):
        old = "XU80 ar_n av_n al_n pf_n pwr_a"
        assert net.count(old) == 1
        return d["add"](pf)(net.replace(old, old.replace("pf_n", "faila")))

    def test(args, ref_short=False):
        amp, rv, cap = args
        net = deck(amp, rv, cap, False, m["BACK"], [
            ".meas tran pb FIND V(pwr) AT=39.9m",
            ".meas tran j FIND V(j10) WHEN V(pwr)=2.5 FALL=1 TD=40m",
            ".meas tran lead TRIG V(pwr) VAL=2.5 TD=40m FALL=1 TARG V(xu1.head) VAL=0 TD=40m FALL=1",
            ".meas tran safe TRIG V(xu1.head) VAL=0 TD=40m FALL=1 TARG V(j10) VAL=5.01 TD=40m FALL=1",
            ".meas tran uv TRIG V(xu1.run) VAL=.5 TD=40m FALL=1 TARG V(j10) VAL=5.01 TD=40m FALL=1",
            ".meas tran gap TRIG V(pwr) VAL=2.5 TD=40m FALL=1 TARG V(j10) VAL=5 TD=40m FALL=1"])
        # Input headroom can disappear before the regulator's run flag falls.
        assert net.count("Bout gnd out I=") == 1
        net = net.replace("Bout gnd out I=", "Bhead head 0 V=V(vin)-.3-V(c)\nBout gnd out I=")
        if ref_short:
            net = d["add"]("RsU10 vrefb 0 0.1")(net)
        else:
            for i in range(4):
                net = d["low"]("U7", i)(net)
        split = separate(net)
        return m["sim"](net), m["sim"](split)

    def start(amp):
        # Startup and step at the HIGH threshold. Record actual first and last permission.
        setup = m["E"]["ON"] + f"\nIst j10 0 PWL(0 0 40m 0 40.001m {.8-amp})"
        net = deck(amp, 10100, 560, True, setup, [
            ".meas tran tr WHEN V(pwr)=2.5 RISE=1",
            ".meas tran jr FIND V(j10) WHEN V(pwr)=2.5 RISE=1",
            ".meas tran pb FIND V(pwr) AT=39.9m",
            ".meas tran j0 FIND V(j10) AT=39.9m",
            ".meas tran lo MIN V(j10) FROM=40m TO=48m",
            ".meas tran p MIN V(pwr) FROM=40m TO=48m",
            ".meas tran pe FIND V(pwr) AT=47.9m"])
        return m["sim"](separate(net))

    def stop(args):
        # Only the converter stops. Keep the 12 V input and both references alive.
        amp, rv = args
        setup = m["E"]["ON"] + d["hold"]["STOP"] + f"\nIst j10 0 PWL(0 0 40m 0 40.001m {.8-amp})"
        net = deck(amp, rv, 560, False, setup, [
            ".meas tran pb FIND V(pwr) AT=39.9m",
            ".meas tran p5 FIND V(pwr) AT=40.005m",
            ".meas tran v0 FIND V(j10) AT=39.99m",
            ".meas tran lo MIN V(j10) FROM=40m TO=40.01005m",
            ".meas tran lag TRIG V(xu1.run) VAL=.5 TD=40m FALL=1 TARG V(pwr) VAL=2.5 TD=40m FALL=1"])
        net = net.replace(".tran 1u 48m 0 1u", ".tran .2u 40.2m 0 .2u")
        assert ".tran .2u 40.2m" in net
        return m["sim"](separate(net))

    with ThreadPoolExecutor(4) as pool:
        keys = [(i, r, c) for i in (.05, .42, .8) for r in (10000, 10100) for c in (470, 560)]
        for amp, result in zip((.05, .42, .8), pool.map(start, (.05, .42, .8))):
            print("start", amp, result, flush=True)
            assert result["pb"] > 4 and result["pe"] > 4
            assert result["jr"] >= 5.0943 and .006 < result["tr"] < .007
            if amp == .05:
                assert result["p"] < .5
        points = [(i, r) for i in (0, .42, .8) for r in (10000, 10100)]
        for point, result in zip(points, pool.map(stop, points)):
            print("stop", point, result, flush=True)
            assert result["pb"] > 4 and result["lo"] > 5.01
            assert result["p5"] > 4 and result["lag"] > 5e-6  # Required negative control.
        rows = dict(zip(keys, pool.map(test, keys)))
        ref = test((.8, 10100, 560), ref_short=True)
        print("U10 short", ref)
        assert ref[0]["lead"] < 0 < ref[1]["lead"]
        assert ref[0]["pb"] > 4 and ref[1]["pb"] > 4
    for key, pair in rows.items():
        print(key, [[round(r[k]*1e6, 3) for k in ("lead", "safe", "gap", "uv")] for r in pair])
    verify(rows)


if __name__ == "__main__":
    run()
