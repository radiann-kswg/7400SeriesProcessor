"""16-A62. Test only the loader protocol, not EEPROM electrical behaviour."""
import sys
from pathlib import Path
from itertools import product

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-23_ccp16_requirements"))
import isa16

MARK = 0x9F00
N = 0x4000


def step(state, event, evidence=False, equal=False):
    """Events represent completed operations. Counted streams are checked below."""
    if event == "loss":
        return "cold"
    if event == "begin":
        return "mark"
    if not evidence or not equal:
        return "locked"
    return {
        ("mark", "mark"): "body",
        ("body", "body"): "second",
        ("second", "second"): "final",
        ("final", "final"): "read",
        ("cold", "read_only"): "read",
        ("read", "probe"): "scan",
        ("scan", "finish"): "ready",
    }.get((state, event), "locked")


def test_load():
    # Same readback with one missing write is not completion (16-D16 / D154).
    for high, low, addr, value in product((False, True), repeat=4):
        s = step("locked", "begin")
        s = step(s, "mark", high and low and addr, value)
        assert (s == "body") == (high and low and addr and value)
    assert step("locked", "body", True, True) == "locked"
    assert step("body", "finish", True, True) == "locked"


def permitted(state, connected=True, read=True, idle=True, healthy=True, request=True):
    return state == "ready" and connected and read and idle and healthy and request


def scan(probes, pairs, source):
    """A51. True means the deliberately wrong probe was rejected."""
    if tuple(probes) != (True,) * 4 or len(source) != N:
        return False
    count = 0
    for addr, word in pairs:
        if count == N or addr != count or word != source[count]:
            return False
        count += 1
    return count == N


def test_boot():
    path = "begin mark body second final probe finish".split()
    previous = "cold"
    assert step(previous, "read_only", True, True) == "read"
    assert step("scan", "finish") == "locked"
    for event in path:
        assert not permitted(previous)
        for fault in ("loss", "disconnect", "abort", "fault"):
            blocked = step(previous, fault)
            assert not permitted(blocked)
            assert not permitted(step(blocked, "finish", True, True))
            assert not permitted(step(step(blocked, "loss"), "finish", True, True))
        if event != "begin":
            for evidence, equal in [(False, True), (True, False)]:
                assert step(previous, event, evidence, equal) == "locked"
        previous = step(previous, event, True, True)
    assert permitted(previous)
    for bad in ("begin", "loss", "disconnect", "fault"):
        assert not permitted(step(previous, bad))
    for inputs in product((False, True), repeat=5):
        assert permitted(previous, *inputs) == all(inputs)
    for i in range(len(path)):
        state = "cold"
        for op in path[:i] + ["loss"] + path[i:]:
            state = step(state, op, True, True)
        assert permitted(state) == (i == 0)
    def verified(probes, pairs):
        state = step("read", "probe", True, tuple(probes) == (True,) * 4)
        return permitted(step(state, "finish", True, scan(probes, pairs, range(N))))

    assert verified((True,) * 4, enumerate(range(N)))
    for n in (0, 1, N - 1, N + 1):
        assert not verified((True,) * 4, enumerate(range(n)))
    for i in range(4):
        assert not verified([j != i for j in range(4)], enumerate(range(N)))
    for i in (0, 0x0AAA, 0x1FFF, 0x2000, 0x3555, N - 1):
        bad = list(enumerate(range(N)))
        for wrong in ((i, i ^ 1), (i ^ 1, i)):
            bad[i] = wrong
            assert not verified((True,) * 4, bad)


def first(word):
    return 0x9800 | (word & 0x7FF)


def second(word):
    return 0x9800 | (~word & 0x7FF)


def test_words():
    code, _ = isa16.asm("OUT R0,0\nHLT")
    assert code == {0: 0xDF00, 1: MARK}
    assert isa16.CPU(code).run().ports == {0: 0x55}
    assert not isa16.CPU({0: MARK}).run().ports
    # Fixed initial HLT fails the two-bit margin when followed by 9B03.
    assert (MARK ^ 0x9B03) >> 8 == 4
    for word in range(65536):
        temp = second(word)
        assert 0x9800 <= first(word) <= 0x9FFF
        assert 0x9800 <= temp <= 0x9FFF
        for other in (word, first(word)):
            assert ((temp ^ other) & 255).bit_count() == 8
            assert ((temp ^ other) >> 8).bit_count() >= 3


if __name__ == "__main__":
    test_load()
    test_boot()
    test_words()
    print("OK: load / boot / A51 / OUT / 65536 words")
    if "--gpu" in sys.argv:
        import torch
        print(torch.__version__, torch.cuda.get_device_name())
        for n in (256, 65536):
            w = torch.arange(n, device="cuda", dtype=torch.int32)
            t = second(w)
            assert t[:256].tolist() == [second(v) for v in range(256)]
            assert ((t >> 11) == 19).all().item()
            # Any one bit of readback reversed after either byte failed to update.
            masks = 1 << torch.arange(16, device="cuda", dtype=torch.int32)
            for before, after in ((first(w), t), (t, w)):
                for lane in (0xFF, 0xFF00):
                    diff = (before ^ after) & lane
                    assert (diff != 0).all().item()
                    assert (diff[:, None] != masks).all().item()
            print(n * 64, "single-bit read errors with one missing lane, undetected: 0")
        print("peak bytes", torch.cuda.max_memory_allocated())
