"""16-D18. Read-only EEPROM with a common address fault after admission."""
import sys
from pathlib import Path

base = Path(__file__).resolve().parents[1]
for folder in ("2026-12-31_ccp16_word", "2026-12-31_ccp16_loader"):
    sys.path.insert(0, str(base / folder))
from edge import Guarded, ctl16, isa16
from loader import State, tick, pins, MASKS, MARK, N, RESERVED

BANK = N // 2
LAST = N - 1


def original():
    image = dict.fromkeys(range(N), MARK)
    image.update(isa16.asm("MOV R0,#0x55; MOV R1,#0x3FFE; JMP R1; OUT R0,0; HLT")[0])
    image.update(isa16.asm("MOV R1,R1; JMP 6", org=0x3FFA)[0])
    assert all(image[p] == MARK for p in RESERVED | {LAST, LAST - 1, 6})
    assert image[0x3FFB] == 0x9080 and image[0x3FFC] == 6
    return image


def preflight(image):
    s = tick(State(), "read", clean=True)
    for mask in MASKS:
        s = tick(s, "probe", 0, image[0] ^ mask, pins(0), image[0], mismatch=True)
    for i, word in image.items():
        assert s == State("scan", i)
        if i == BANK + 4:
            # Same HLT, wrong pins during comparison. D31 must reject.
            assert image[i] == image[BANK]
            assert tick(s, "compare", i, word, pins(BANK), image[BANK]) == State()
        s = tick(s, "compare", i, word, pins(i), word)
    assert tick(tick(tick(s, "finish"), "buttons"), "buttons", run=True).phase == "start"


def check_pairs(image):
    # When bit k is forced low, only the high member of each pair moves.
    # Equal HLT pairs cannot change data. Visit all pairs with a non-HLT endpoint.
    active = {a for a, w in image.items() if a >= BANK and w != MARK}
    assert active == {0x3FFA, 0x3FFB, 0x3FFC}
    changed = 0
    x_lines = []
    for k in range(13):
        mask = 1 << k
        for high in {a | mask for a in active}:
            low = high ^ mask
            assert low == high & ~mask
            changed += image[high] != image[low]
        if image[LAST - mask] & 0x80:
            x_lines.append(k)
    assert changed == 38 and x_lines == [2]
    print("moved, data changed, X at 3FFF for lines:", 13 * (BANK // 2), changed, x_lines)


def execute(image):
    preflight(image)
    # Effective view for both independent machines. Neither can write EEPROM.
    faulty = {p: image[p & ~4] if p >= BANK else image[p] for p in image}
    assert faulty[LAST - 1] == image[0x3FFA] and faulty[LAST] == 0x9080
    for target in (5, 6):
        data = {N: target}
        a, b = ctl16.pair(image, data, limit=100)
        ctl16.same(a, b, "intact")
        assert (a.why, a.where, a.ports) == ("HLT", LAST - 1, {})
        ctl16.same(a, Guarded(image, data).run(100), "intact with guard")
        a, b = ctl16.pair(faulty, data, limit=100)
        ctl16.same(a, b, "upper bank A2 low")
        assert (a.why, a.where, a.ports) == ("HLT", 6, {0: 0x55} if target == 5 else {})
        c = Guarded(faulty, data).run(100)
        assert (c.why, c.where, c.ports) == ("番地", LAST, {})
        assert c.v["ma"] == N and not c.v["T1_n"] and c.v["x"]
        print("4000h =", target, "A2 low:", a.ports, "guard:", c.why, hex(c.where))
    assert image[LAST] == MARK


if __name__ == "__main__":
    source = original()
    check_pairs(source)
    execute(source)
