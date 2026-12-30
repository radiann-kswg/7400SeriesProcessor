"""16-18. Explore restart states, not a device timing model."""
from check import MARK


def explore(rewrite=False, weak=False):
    # A completed write of BUSY is stable. A torn one may later read DONE.
    seen = set()
    todo = [("done", False)]
    while todo:
        tag, mixed = todo.pop()
        if (tag, mixed) in seen:
            continue
        seen.add((tag, mixed))
        if tag == "weak":
            todo.append(("done", mixed))
        if tag == "done" or rewrite:
            # Power cut during arming. No program write yet.
            todo.extend([(t, mixed) for t in (["busy", "done", "weak"] if weak
                                              else ["busy", "done"])])
            tag = "busy"
        # Interrupted body or failed check. Re-enter from address zero.
        todo.append((tag, True))
        # Only a complete reload with trusted verification may clear the tag.
        todo.extend([(t, False) for t in (["busy", "done", "weak"] if weak
                                         else ["busy", "done"])])
    return seen


if __name__ == "__main__":
    for rewrite, weak in [(False, False), (True, False), (False, True)]:
        states = explore(rewrite, weak)
        unsafe = ("done", True) in states
        print("rewrite, weak, states, unsafe:", rewrite, weak, len(states), unsafe)
        assert unsafe == (rewrite or weak)
    done, busy = 0xA55A, 0x5AA5
    assert (done ^ busy).bit_count() == 16
    assert all((busy ^ mask) != done for mask in [0xFF, 0xFF00, 0xFFFF ^ 1])
    for w in range(65536):
        temp = 0x9801 | (~w & 0x03FE)
        assert temp >> 11 == 19
        assert (temp ^ MARK) & 0xFF and (temp ^ MARK) >> 8
        assert ((temp ^ w) >> 8).bit_count() >= 2 and ((temp ^ w) & 255).bit_count() >= 7
    assert ((0x9801 ^ MARK) >> 8).bit_count() == 3
    assert ((0x9B01 ^ MARK) >> 8).bit_count() == 1
    print("OK: 16 bits; late W 65536 cases, first transition may differ by one bit")
