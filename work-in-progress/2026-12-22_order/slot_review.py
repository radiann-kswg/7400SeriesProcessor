"""D156 / D157. Run from design/aux-check. Check approved limits against the existing DC model."""
import csv
from hashlib import sha256
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[2]
assert Path.cwd().resolve() == ROOT
source = ROOT.parent / "7400SeriesProcessor/work-in-progress/2026-12-22_slot_budget/slot_budget.py"
assert sha256(source.read_text("utf-8").encode()).hexdigest() == (
    "2cc2b8dff5a6b320d21b5ed3765034ab53eaa17be8e85abd6d8e14bfecad2fe0")
s = runpy.run_path(str(source))
assert s["ROOT"] == ROOT
table = (ROOT / "docs/design/SLOT.md").read_text("utf-8").splitlines()
for net, slots in s["LIMIT"].items():
    base = s["split"](net.split("-")[0])[0]
    first, lo, hi = s["DRIVE"][base]
    drivers = "・".join([first, *s["ALSO"].get(base, [])])
    cells = "、".join(f"{c} {l:g} / {h}" for c, (l, h) in slots.items())
    assert f"| {net} | {drivers} | {lo} / {hi or 'プルアップ'} | {cells} |" in table, net
for name, cards, _, delay, _ in s["DELAY"]:
    assert f"| {name} | {cards} | {delay} |" in table
assert s["IN_RELEASE"][1] == 500
with (ROOT/"work-in-progress/2026-12-22_main_route/mech_j1_holes.csv").open(encoding="utf-8-sig") as f:
    plan = {r["card"]: r for r in csv.DictReader(f) if r["plan"] == "plan2kai"}
for c in s["CARDS"][:10]:
    row = plan[c]
    w, h = [float(row[k+"2"])-float(row[k+"1"]) for k in ("card_x", "card_y")]
    assert f"| {c} | {w:g} × {h:g} |" in table, c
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
        # The older DC comparison uses 20 µA for all high-Z outputs.
        assert abs(il - sum(x[0] for x in load[net].values()) - .020) < 1e-6
        assert abs(ih * 1000 - sum(x[1] for x in load[net].values()) - 20) < 1e-6
        inactive = "io" if ref.startswith("rsel.") else "rsel"
        ls, hs = lim(net, inactive)
        l, h = load[net].get(inactive, (0, 0))
        leakage = s["leak"](drive[net][inactive][0])
        assert leakage == (50 if inactive == "rsel" and int(net[1:]) >= 4 else 20)
        assert l + leakage/1000 <= ls and h + leakage <= hs
        case = dict(s["cases"](net, load, drive, owner, s["ALSO"]["R"]))
        active = ref.split(".")[0]
        assert case[active][inactive] == (l + leakage/1000, h + leakage)
        assert hs == (100 if inactive == "rsel" else 40)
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
