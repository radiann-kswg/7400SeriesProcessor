"""B の読出しで 1 本の誤りと二重化の限界を検査する。"""
from math import log
import unittest
from copy import deepcopy

import turnaround as t


def parity(x):
    return x.bit_count() % 2


def fetch(program, a, address_error=0, data_error=0, tag_error=0):
    address = a ^ address_error
    word = program[address]
    tag = parity((address << 16) | word) ^ tag_error
    received = word ^ data_error
    return received, tag == parity((a << 16) | received)


def bound(pf):
    tau = t.OHM * 1.01 * (pf*1.05 + 20) / 1000
    return tau*log(4.92/.16) + 3*48 + 44 + 9.5 + 20


def buffered():
    # Q55 U16 already feeds U4. Move its latch family to the LS244 byte,
    # add the other family ahead of U4. Functional pin draft only.
    trial = t.devices(t.build("pmem"))
    p = t.devices(t.original("pmem"))
    for ref in ("U15", "U16", "R12", "C19"):
        assert ref not in p
        p[ref] = trial[ref]
    p["U4"]["pins"] = trial["U4"]["pins"]
    assert "U17" not in p
    low = p["U17"] = deepcopy(p["U16"])
    low["ref"] = "U17"
    high = p["U16"]
    high.update(device="SN74ALS573CN", datasheet=t.TI+"sn74als573c.pdf")
    for i, pin in enumerate((2,4,6,8,11,13,15,17)):
        low["pins"][str(2+i)] = p["U3"]["pins"][str(pin)]
        low["pins"][str(19-i)] = p["U3"]["pins"][str(pin)] = "HOLD"+str(i)
    return p


class FetchLink(unittest.TestCase):
    def test_buffered_outputs(self):
        p = buffered()
        old = t.devices(t.original("pmem"))
        for ref, component in old.items():
            self.assertEqual(component.get("device"), p[ref].get("device"))
        for ref in old.keys()-{"U3","U4"}:
            self.assertEqual(old[ref]["pins"],p[ref]["pins"])
        for off, latch, driver in ((0,"U17","U3"),(8,"U16","U4")):
            pins = p[latch]["pins"]
            self.assertEqual([pins[k] for k in ("1","10","11","20")],
                             ["GND","GND","IR_OPEN","VCC"])
            before, after = old[driver]["pins"], p[driver]["pins"]
            for k, value in before.items():
                if not value.startswith("PD"):
                    self.assertEqual(after[k], value)
            for i, pin in enumerate((2,4,6,8,11,13,15,17)):
                self.assertEqual(pins[str(i+2)], f"PD{i+off}")
                self.assertEqual(pins[str(19-i)], f"HOLD{i+off}")
                self.assertEqual(after[str(pin)], pins[str(19-i)])
                self.assertEqual(after[str(20-pin)],f"IR{i+off}")

    def test_single(self):
        for program in ([a*256+255-a for a in range(256)], [0]*256):
            for a in range(256):
                self.assertEqual(fetch(program, a), (program[a], True))
                for k in range(25):
                    mask = 1 << k
                    _, ok = fetch(program, a, (mask>>16)&255, mask&65535, mask>>24)
                    self.assertFalse(ok)

    def test_escapes(self):
        p = list(range(256))
        self.assertEqual(fetch(p, 0, data_error=3), (3, True))
        self.assertEqual(fetch(p, 0, address_error=128, tag_error=1), (128, True))
        p[0] = 3  # corruption upstream of both paths
        self.assertEqual(fetch(p, 0), (3, True))

    def test_timing(self):
        # Affine bounds with fixed R, thresholds and independent worst cases.
        c = t.margins
        def root(f):
            return -f(0)/(f(1)-f(0))
        ctrl = root(lambda p: c(ctrl_pf=p)["ACK"]-1)
        mem = root(lambda p: c(ctrl_pf=ctrl, mem_pf=p)["RSEL"])
        latest = root(lambda p: bound(p)-1000)
        self.assertAlmostEqual(ctrl, 107.80465, places=4)
        self.assertAlmostEqual(mem, 208.93015, places=4)
        self.assertAlmostEqual(latest, 124.53736, places=4)
        self.assertGreater(mem, latest)
        self.assertGreater(bound(t.MEM_PF), 1900)
        self.assertLess(720+44+18+9.5+20, 1000)
        self.assertGreater(c()["RSEL"] + 420 - 1.5*.99*.95*t.MEM_PF*log(3.8/1.4), 0)
