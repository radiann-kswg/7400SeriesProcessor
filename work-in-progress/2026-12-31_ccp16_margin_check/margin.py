"""16-20. Comparison only. Run with assertions enabled."""
from pathlib import Path

budget = (Path(__file__).resolve().parents[2] / "docs/design/REQUIREMENTS16.md").read_text("utf8")
lines = budget.split("| 板 | 今の値 | 8 の仮の枠で数えた値 |")[1].splitlines()
loads = [tuple(int(x.strip().replace(",", "")) for x in line.split("|")[2:4])
         for line in lines[2:8]]
assert tuple(map(sum, zip(*loads))) == (5326, 5846)
card = 380 + 2*95 + 2*27
for a, b in loads[:5]:
    print(a, b, [(a+x, 1500-a-x, b+x, 1500-b-x) for x in (380, card)])
assert [1500-b-card for a, b in loads[:5]] == [-604, -554, -62, 258, 376]
for khz in (400, 200):
    t = 1_000_000 // khz
    print(khz, "ns", t//2-70, t//2-50, t//4-10, t//4-20, 3*t//4-50, t//4-35,
          t//2-95, [(n*t/1000, (n+3)//4) for n in (7, 16)])


def poll(events, installed=True, software=True):
    """Abstract port accesses. START is a single committed OUT, never a held level."""
    if not installed:
        return ("soft" if software else "stop"), 0, 0
    state = "drain"
    launches = results = 0
    for e in events:
        if e == "reset":
            state = "drain"
        elif state == "drain" and e == "idle":
            state = "idle"  # previous operation flushed and result invalid
        elif state == "idle" and e == "start":
            launches += 1
            state = "busy"
        elif state == "busy" and e == "both":
            state = "ready"
        elif state == "ready" and e == "read":
            results += 1
            state = "ack"
        elif state == "ack" and e == "ack":
            state = "drain"
        elif state != "idle" and e == "timeout":
            state = "stop"
    return state, launches, results


def check():
    start = ["idle", "start"]
    finish = ["both", "read", "ack"]
    assert poll(start, False) == ("soft", 0, 0)
    assert poll(start, False, False) == ("stop", 0, 0)
    assert poll(["timeout"]+start) == ("stop", 0, 0)
    assert poll(start+["timeout"]+finish) == ("stop", 1, 0)
    assert poll(start+["done", "read"]) == ("busy", 1, 0)
    assert poll(start+["reset"]+finish+["start"]) == ("drain", 1, 0)
    assert poll(start+finish+["both", "start"]+finish) == ("drain", 1, 1)
    assert poll(start+finish+start+finish) == ("drain", 2, 2)
    assert poll(start+["start", "done", "both", "start", "read", "read"]) == ("ack", 1, 1)
    assert poll(start+["stop-switch", "both", "resume", "read", "ack"]) == ("drain", 1, 1)
    cycle = start+finish
    for i in range(len(cycle)+1):
        hold = ["stop-switch", "step", "held-out", "resume"]
        assert poll(cycle[:i]+hold+cycle[i:]) == ("drain", 1, 1)
    print("16 port traces OK")


if __name__ == "__main__":
    check()
