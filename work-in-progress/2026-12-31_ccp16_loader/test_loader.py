"""Run from the repository with python -B work-in-progress/.../test_loader.py."""
from itertools import product
from loader import State, tick, pins, MASKS, N, RESERVED, first, second
from check import MARK, isa16, scan


def witness():
    # The first hex digit only is misreceived in the comparison pass.
    original = [MARK] * N
    image = [MARK ^ 0x4000] + original[1:]
    received = [original[0] | 0x4000] + original[1:]
    mismatch = [original[0] ^ mask != image[0] for mask in MASKS]
    assert scan(mismatch, enumerate(image), received)
    assert isa16.CPU({0: image[0], 1: MARK}).run().ports == {0: 0x55}
    s = State("probe")
    assert tick(s, "probe", 0, MARK ^ MASKS[0], pins(0), image[0], mismatch=True) == State()
    assert tick(s, "probe", 0, MARK ^ MASKS[0], pins(0), MARK, mismatch=False) == State()
    passed = 0
    for order in product(MASKS, repeat=4):
        s = State("probe")
        for m in order:
            s = tick(s, "probe", 0, MARK ^ m, pins(0), MARK, mismatch=True)
        passed += s.phase == "scan"
    assert passed == 1
    # Negative control: a matching error after the probes still escapes.
    s = State("probe")
    for m in MASKS:
        s = tick(s, "probe", 0, MARK ^ m, pins(0), MARK, mismatch=True)
    for i in range(N):
        wrong = image[0] if i == 1 else MARK
        s = tick(s, "compare", i, wrong, pins(i), wrong)
    assert tick(s, "finish").phase == "release"
    print("OUT before halt, exact probe orders accepted:", passed, "/ 256")


def exercise(load):
    mem = [MARK] * N
    states = {}
    s = State()
    total = 0
    def go(*args, **kw):
        nonlocal s
        states.setdefault(s.phase, s)
        s = tick(s, *args, **kw)
        assert s.phase != "blocked", args

    def put(i, value):
        nonlocal total
        assert tick(s, "put", i, value, pins(i ^ 1), read=False) == State()
        assert tick(s, "put", i, value, pins(i), read=True) == State()
        go("put", i, value, pins(i), read=False)
        assert tick(s, "done", i, value, pins(i), value, lanes=1, read=False) == State()
        assert tick(s, "done", i, value, pins(i), value, lanes=2, read=False) == State()
        assert tick(s, "done", i, value, pins(i ^ 8192), value, read=False, lanes=3) == State()
        assert tick(s, "done", i, value, pins(i), value ^ 1, read=False, lanes=3) == State()
        mem[i] = value
        go("done", i, value, pins(i), mem[i], read=False, lanes=3)
        total += 1

    assert tick(s, "read") == State()
    assert tick(s, "read", clean=True, stopped=False) == State()
    if load:
        go("begin")
        assert tick(s, "hold", 0, MARK, stopped=False, read=False) == State()
        go("hold", 0, MARK, read=False)
        put(0, first(MARK))
        for i in range(1, N):
            if i in RESERVED:
                assert tick(s, "word", i, MARK, read=False) == State()
                go("skip", i, MARK, read=False)
                continue
            assert tick(s, "word", 0, MARK, read=False) == State()
            assert tick(s, "word", i + 1, MARK, read=False) == State()
            assert tick(s, "word", i - 1, MARK, read=False) == State()
            assert tick(s, "finish") == State()
            go("word", i, i, read=False)
            put(i, i ^ 65535)
            put(i, i)
        put(0, second(MARK))
        assert tick(s, "put", 0, MARK ^ 1, pins(0), read=False) == State()
        put(0, MARK)
        assert total == (N - 5) * 2 + 3
    go("read", clean=not load)
    for m in MASKS:
        assert tick(s, "compare", 0, MARK, pins(0), MARK) == State()
        go("probe", 0, MARK ^ m, pins(0), MARK, mismatch=True)
    for i, word in enumerate(mem):
        assert tick(s, "finish") == State()
        for j in (i + 1, i - 1):
            assert tick(s, "compare", j, word, pins(i), word) == State()
        assert tick(s, "compare", i, word, pins(i ^ 8192), word) == State()
        assert tick(s, "compare", i, word, pins(i), word ^ 1) == State()
        assert tick(s, "compare", i, word, pins(i), word, mismatch=True) == State()
        go("compare", i, word, pins(i), word)
    assert tick(s, "compare", 0, MARK, pins(0), MARK) == State()
    go("finish")
    go("buttons", run=True)
    assert s.phase == "release"
    go("buttons")
    assert s.phase == "armed"
    assert tick(s, "buttons", step=True).phase == "start"
    assert tick(s, "buttons", run=True, step=True) == State()
    go("buttons", run=True)
    assert s.phase == "start"
    states[s.phase] = s
    for old in states.values():
        for event in ("loss", "disconnect", "fault", "reset", "begin"):
            blocked = tick(old, event, run=True)
            assert blocked.phase in ("blocked", "stop")
            assert tick(blocked, "buttons", run=True) == State()
            assert tick(tick(blocked, "loss"), "finish") == State()
        assert tick(old, "buttons", run=True, healthy=False) == State()
    print("writes", total, "reads", len(mem), "phases", len(states), sorted(states))
    return states


if __name__ == "__main__":
    witness()
    states = exercise(True)
    exercise(False)
    for case in product((False, True), repeat=6):
        high, low, location, equal, write, pending = case
        before = states["wait_mark" if pending else "mark"]
        value = first(before.w)
        after = tick(before, "done", 0, value, pins(0 if location else 1),
                     value if equal else value ^ 1, lanes=2*high + low, read=not write)
        assert (after.phase == "body") == all(case)
    print("mark completion 1 / 64")
    allowed, unsafe = [], []
    for n, bits in enumerate(product((False, True), repeat=10)):
        armed, connected, read, idle, healthy, stopped, reset, begin, run, step = bits
        before = states["armed" if armed else "release"]
        event = "reset" if reset else "begin" if begin else "buttons"
        after = tick(before, event, connected=connected, read=read, idle=idle,
                     healthy=healthy, stopped=stopped, run=run, step=step)
        expected = bits[:8] == (True,) * 6 + (False, False) and run != step
        assert (after.phase == "start") == expected
        if after.phase == "start":
            allowed.append(n)
        if not expected and all(bits[:6]) and not reset and run != step:
            unsafe.append(n)
    assert allowed == [1009, 1010] and unsafe == [1013, 1014]
    print("ignoring begin adds", unsafe)
    print("admissions", allowed, "of 1024")
