"""EEPROM pin fault at CPU fetch. Times are event order only."""
from itertools import product
from gate import select


def read(bank, pin, onset, monitor):
    admitted = select(0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 1,
                      stuck=0 if onset == 0 and monitor != "source" else None)[0]
    overlap = []
    for step in range(3):  # CE asserted, fault before feedback, feedback settled
        low = [i == pin and step >= onset for i in range(4)]
        if monitor == "pins" and step == 2 and any(low):
            admitted = False
        ce = [admitted and i // 2 == bank for i in range(4)]
        overlap.append(int(any(c and w for c, w in zip(ce, low))))
    return tuple(overlap)


if __name__ == "__main__":
    for mode, counts in (("source", [(4, 4, 4), (0, 4, 4)]),
                         ("before", [(0, 0, 0), (0, 4, 4)]),
                         ("pins", [(0, 0, 0), (0, 4, 0)])):
        for onset in (0, 1):
            rows = [read(bank, pin, onset, mode)
                    for bank, pin in product(range(2), range(4))]
            totals = tuple(map(sum, zip(*rows)))
            print(mode, onset, totals)
            assert totals == counts[onset]
