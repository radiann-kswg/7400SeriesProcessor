"""16-18 B. States at restart boundaries, not electrical hold-up behaviour."""
import sys
from pathlib import Path
from itertools import product

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-30_ccp16_address0"))
from record import explore

# (Can BUSY be weak? Does an independent block survive interruption?)
expected = {(False, False): False, (False, True): False,
            (True, False): True, (True, True): False}


def successors(state, weak, retain):
    tag, dirty, locked = state
    # A weak BUSY may later read DONE without another write.
    if tag == "weak":
        yield ("done", dirty, locked)
    tags = ("done", "busy", "weak") if weak else ("done", "busy")
    if tag == "done":
        # A fresh update must close the independent block first.
        for interrupted in tags:
            yield (interrupted, dirty, retain)
        tag = "busy"  # uninterrupted arming
    # A BUSY read after restart skips re-arming. Cut while loading.
    yield (tag, True, retain)
    # Only complete, verified reloads reach clearing. A cut can tear the tag.
    for interrupted in tags:
        yield (interrupted, False, retain)
    yield ("done", False, False)


def reach(weak, retain):
    seen = set()
    todo = [("done", False, False)]
    while todo:
        s = todo.pop()
        if s not in seen:
            seen.add(s)
            todo.extend(successors(s, weak, retain))
    return seen


if __name__ == "__main__":
    for weak, retain in product([False, True], repeat=2):
        states = reach(weak, retain)
        hazard = ("done", True, False) in states
        assert hazard == expected[weak, retain]
        assert {(tag, dirty) for tag, dirty, _ in states} == explore(weak=weak)
        print("weak, retain, states, false clearance:", weak, retain, len(states), hazard)
    # Losing the block on the second cut defeats even initial retention.
    s = ("done", False, False)
    for target, keep in [(("weak", False, True), True), (("weak", True, False), False),
                         (("done", True, False), False)]:
        assert target in set(successors(s, True, keep))
        s = target
    # A separate controller can present another board's valid tag and open block.
    tags = reach(True, True)
    stale = {(a, b) for a in tags for b in tags if a[1] and b[0] == "done" and not b[2]}
    assert stale and all(a != b for a, b in stale)
    print("mismatched board / record unsafe pairs:", len(stale))
