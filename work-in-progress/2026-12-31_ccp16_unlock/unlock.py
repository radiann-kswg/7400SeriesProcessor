"""AT28C64B. One selected byte lane, idle with SDP active, valid pulse timing."""
BANK = 1 << 13


def command(target):
    base = target & BANK
    return [(base + 0x1555, 0xAA), (base + 0x0AAA, 0x55), (base + 0x1555, 0xA0)]


def classify(trace):
    """Only isolated 3+1 and protected page-load examples, never power faults."""
    if not 4 <= len(trace) <= 67 or len({a // BANK for a, _ in trace}) != 1:
        return "out of scope"
    code = command(trace[0][0])
    if trace[:3] != code:
        if len(trace) == 4 and trace[1:] != code:
            return "no code"
        return "out of scope"
    return "data" if len({a // 64 for a, _ in trace[3:]}) == 1 else "out of scope"


def accepts(target, data, trace):
    """Proposed loader rule, evaluated on effective pin events through window close."""
    return trace == command(target) + [(target, data)]
