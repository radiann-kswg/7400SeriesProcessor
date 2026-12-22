"""D156. Run from design/aux-check. Compare proposed limits with the existing DC model."""
from hashlib import sha256
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[2]
assert Path.cwd().resolve() == ROOT
source = ROOT.parent / "7400SeriesProcessor/work-in-progress/2026-12-22_slot_budget/slot_budget.py"
assert sha256(source.read_text("utf-8").encode()).hexdigest() == (
    "cb1cc0bab3444f966042c0ab1534cbacce12cec27451e11146d38068e497f0c7")
s = runpy.run_path(str(source))
assert s["ROOT"] == ROOT
dc = runpy.run_path(str(ROOT / "work-in-progress/2026-12-22_mix_dc/check_dc.py"))
load, drive, missing = s["loads"]()
assert not missing
lim = s["limit"]
nets = [f"R{i}" for i in range(8)]
assert sorted(k for k, v in drive.items() if len(v) > 1) == nets
owner, low, high = s["DRIVE"]["R"]
assert (owner, low, high) == ("rsel", 8, 400)


def fits(outputs, required):
    return all(card in outputs and outputs[card][1] >= low and outputs[card][2] >= high
               for card in required)


rows, bad, unknown = dc["check"]("", {}, quiet=True)
assert not bad
print("no DC model", unknown)
for net in nets:
    assert fits(drive[net], ["rsel", "io"])
    for broken in ({}, {"io": ("weak", 7, 400)}, {"io": ("weak", 8, 399)}):
        outputs = {owner: drive[net][owner], **broken}
        assert fits(outputs, [owner]) and not fits(outputs, ["rsel", "io"])
    out = [row for row in rows if row[1] == net]
    assert {row[2].split(".")[0] for row in out} == {"io", "rsel"}
    for _, _, ref, _, il, _, ih, *_ in out:
        assert abs(il - sum(x[0] for x in load[net].values()) - .020) < 1e-6
        assert abs(ih * 1000 - sum(x[1] for x in load[net].values()) - 20) < 1e-6
        inactive = "io" if ref.startswith("rsel.") else "rsel"
        ls, hs = lim(net, inactive)
        l, h = load[net].get(inactive, (0, 0))
        assert l + .020 <= ls and h + 20 <= hs
print("R0..7", len(nets)*2, "drivers,", len(nets)*3, "negative controls")


def reset(swap):
    connections = dc["build"](swap)[0]["RST_n"]
    assert not connections["r"] and not connections["led"]
    total = {c: [0, 0] for c in ("clk", "ctrl", "pmem", "pc")}
    for ref, pin, _, spec, _ in connections["inp"]:
        il, ih = spec["iin"](pin)
        v = total[ref.split(".")[0]]
        v[0] += round(1000*il)
        v[1] += ih
    print(swap, total)
    return [sum(v[i] for v in total.values()) for i in (0, 1)]


ls = {"ctrl.U13": "SN74LS74AN"}
assert reset({}) == [3803, 223]
assert reset(ls) == [4203, 223]
assert reset({**ls, "clk.U5": "SN74ACT74N"}) == [3405, 145]
assert 1800 < 1802 <= 1900 and 1900+1600+10+10 <= 4000
assert sum(b for a, b in s["AMPS"].values()) == 2760
for col, expected in [(2, 660.2), (3, 3800)]:
    paths = [sum(row[col] for row in s["DELAY"] if row[1] != skip) for skip in ("alu8","mul")]
    assert abs(max(paths) - expected) < 1e-6
    print("paths", paths)
