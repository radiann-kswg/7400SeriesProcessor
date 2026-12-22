import unittest
from itertools import product

import turnaround as bus


class Turnaround(unittest.TestCase):
    def test_no_shared_driver(self):
        for old, new in product(range(256), repeat=2):
            prior, current = old >> 4 == 14, new >> 4 == 14
            trace = list(bus.trace(old, new))
            self.assertEqual(trace[0], (old, prior, not prior))
            self.assertEqual(trace[1], (old, False, not prior))
            self.assertEqual(trace[2], (new, False, not current))
            self.assertEqual(trace[3], (new, current, not current))
            self.assertFalse(any(io and local for _, io, local in trace))
        self.assertTrue(any(io and local for _,io,local in bus.trace(0xe8,0x00,mem_pf=0)))
        self.assertTrue(any(io and local for _,io,local in bus.trace(0x00,0xe8,phase=800)))

    def test_margin_and_counterexamples(self):
        m = bus.margins()
        self.assertTrue(all(value > 0 for value in m.values()), m)
        self.assertLess(bus.margins(ctrl_pf=0)["ACK"], 0)
        self.assertLess(bus.margins(mem_pf=0)["RSEL"], 0)
        self.assertLess(bus.margins(phase=800)["fetch"], 0)
        self.assertLess(bus.margins(skew=100)["ACK"], 0)
        self.assertLess(bus.margins(pd_ready=2400)["fetch"], 0)

    def test_pins(self):
        for name in ("clk", "ctrl", "pmem"):
            c = bus.build(name)
            self.assertEqual(c["connector"], bus.original(name)["connector"])
            self.assertEqual(c["status"], "draft")
        mem = bus.devices(bus.build("pmem"))
        for i in range(8):
            self.assertEqual(mem["U16"]["pins"][str(i+2)], f"PD{i+8}")
            pin = (2,4,6,8,11,13,15,17)[i]
            self.assertEqual(mem["U16"]["pins"][str(19-i)], mem["U4"]["pins"][str(pin)])
        self.assertEqual(mem["U12"]["pins"]["2"], "T0_n")
        self.assertEqual(bus.devices(bus.build("ctrl"))["U6"]["pins"]["10"], "READ_PHASE")
