"""Boundary of the qualified-event model. No changes to loader.tick."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-31_ccp16_loader"))
from loader import State, tick, pins, first, MARK


def request(s, w):
    s = tick(tick(s, "begin"), "hold", 0, w, read=False)
    assert s == State("mark", w=w)
    s = tick(s, "put", 0, first(w), pins(0), read=False)
    assert s.phase == "wait_mark"
    return s


def report(s, lanes):
    return tick(s, "done", 0, MARK, pins(0), MARK, read=False, lanes=lanes)


if __name__ == "__main__":
    w = 0xDF00
    assert first(w) == first(MARK) == MARK
    s = request(State(), MARK)
    for _ in range(2):
        s = tick(s, "loss")
        assert s == State() and report(s, 3) == State()
        assert tick(s, "read") == State()
        # If external history is asserted incorrectly, even a fresh reset cannot detect it.
        assert tick(s, "read", clean=True).phase == "probe"
        s = request(s, w)
    assert report(s, 3) == State("body", 1, w)
    # If old completion bits survive, OR with this request can fake both lanes.
    # Compare against clearing both records before accepting this request.
    leaks = []
    for old in range(4):
        for new in range(4):
            assert (report(s, new).phase == "body") == (new == 3)
            if new != 3 and report(s, old | new).phase == "body":
                leaks.append((old, new))
    assert leaks == [(1, 2), (2, 1), (3, 0), (3, 1), (3, 2)]
    print("two losses, same mark. False advances (old,new) if stale bits survive:", leaks)
