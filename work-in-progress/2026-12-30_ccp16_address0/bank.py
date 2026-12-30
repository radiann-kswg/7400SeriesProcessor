"""16-A51/A61. Compare requested and observed locations at the READ sample."""
import sys
from check import MARK, N, isa16, permitted, scan, step


def location_ok(req, high, low, selected):
    # Logical active-high mask, bits 0..3 = bank 0 H,L, bank 1 H,L.
    offset = req & 0x1FFF
    return (high == offset) & (low == offset) & (selected == (3 << ((req >> 13) * 2)))


def boot(source, mem, route, observe):
    probes = (True,) * 4  # Prior phase succeeded before the fault.
    state = step("cold", "read_only", True, True)
    state = step(state, "probe", True, all(probes))

    def samples():
        for req in range(N):
            actual = route(req)
            offset = actual & 0x1FFF
            mask = 3 if actual < 8192 else 12
            if observe and not location_ok(req, offset, offset, mask):
                return  # incomplete scan
            yield req, mem[actual]

    state = step(state, "finish", True, scan(probes, samples(), source))
    return permitted(state, True, True, True, True, True)


def test_boot():
    source = [MARK] * N
    mem = source.copy()
    normal = lambda a: a
    assert boot(source, mem, normal, True)
    mem[0] = 0xDF00
    assert not boot(source, mem, normal, False)
    assert isa16.CPU(dict(enumerate(mem))).run().ports == {0: 0x55}
    stuck = lambda a: a | 0x2000
    assert boot(source, mem, stuck, False)  # repeated equal halves
    assert not boot(source, mem, stuck, True)
    source[0x2001] = mem[0x2001] = 0x9801  # distinct banks
    assert not boot(source, mem, stuck, False)
    transient = lambda a: 0x2000 if a == 0 else a
    assert boot(source, mem, transient, False)
    assert not boot(source, mem, transient, True)
    for req, expected in [(0, 3), (8192, 12)]:
        assert [m for m in range(16) if location_ok(req, 0, 0, m)] == [expected]
    reserved = {0xAAA, 0x1555, 0x2AAA, 0x3555}
    assert {a ^ 8192 for a in reserved} == reserved
    neighbors = {a ^ (1 << b) for a in reserved for b in range(13)}
    assert len(neighbors) == 52 and not neighbors & reserved
    print("OK: wrong bank admitted only without feedback, OUT=55h; 32 masks; 52 neighbors")


def sweep(device):
    import torch
    print(torch.__version__, torch.cuda.get_device_name() if device == "cuda" else device)
    for requests in (range(8189, 8195), range(N)):
        req = torch.arange(requests.start, requests.stop, device=device, dtype=torch.int32)[:, None]
        offset = req % 8192
        mask = torch.where(req < 8192, 3, 12)
        wrong = offset ^ (1 << torch.arange(13, device=device, dtype=torch.int32))
        masks = torch.arange(16, device=device, dtype=torch.int32)
        accepted = location_ok(req, offset, offset, masks)
        if len(requests) == 6:
            assert accepted.tolist() == [[location_ok(r, r % 8192, r % 8192, m)
                                          for m in range(16)] for r in requests]
        assert (accepted == (masks == mask)).all().item()
        for high, low in [(wrong, offset), (offset, wrong), (wrong, wrong)]:
            assert not location_ok(req, high, low, mask).any().item()
        print(len(requests) * 39, "offset errors rejected;", accepted.numel(),
              "select cases,", accepted.sum().item(), "accepted")
    if device == "cuda":
        print("peak bytes", torch.cuda.max_memory_allocated())


if __name__ == "__main__":
    test_boot()
    if "--gpu" in sys.argv or "--cpu" in sys.argv:
        sweep("cuda" if "--gpu" in sys.argv else "cpu")
