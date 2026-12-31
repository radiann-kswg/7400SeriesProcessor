"""Read-only overlays on the existing control, watchdog and selection models."""
import sys
from itertools import product
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-24_ccp16_selftest"))
import selftest16 as old
from gate import select, window

W = old.W


class GateTest(TestCase):
    def test_instruction_path(self):
        lines = W.ctl16.CLOCK.rsplit(";", 2)
        request = W.ctl16.build(";".join(lines[-2:]), "request")

        class Observe(W.ctl16.Machine):
            def look(self, q):
                v = super().look(q)
                if q == 2 and request(v)["WEQ"]:
                    events.append(v["ma"])
                return v

        for op in ("ST R0,[0x4000]", "ST R0,[0x7FFF]", "PUSH R0", "CALL 2",
                   "EXT 0,[3]; HLT; WORD 2", "LD R0,[0x4000]",
                   "ST R0,[0x3FFF]", "ST R0,[0x8000]"):
            code = W.isa16.asm(op + "; HLT")[0]
            events = []
            a = W.isa16.CPU(code).run(100)
            b = Observe(code).run(100)
            W.ctl16.same(a, b, op)
            writes = len(events)
            self.assertTrue(all(0x4000 <= addr < 0x8000 for addr in events))
            self.assertEqual(writes, int(op.startswith(("ST", "PUSH", "CALL", "EXT"))
                                         and op not in ("ST R0,[0x3FFF]", "ST R0,[0x8000]")), op)

    def test_watch(self):
        for p, mono, timer in W.CORNER:
            writes, fault, _ = W.sim(p, mono, timer, cells=60)
            self.assertTrue(writes and not fault)
            for _, width, moved, simultaneous in writes:
                self.assertAlmostEqual(width, min(2*p, mono), places=4)
                self.assertTrue(W.NEED < width < 10 and not moved and not simultaneous)
            writes, fault, _ = W.sim(p, mono, timer, cells=60, line=(("WEQ", 1),), con=15)
            self.assertTrue(fault and len(writes) == 1 and writes[0][1] < 10)

    def test_reopen(self):
        # Request rises at 5 us, falls at 10, then a 0.5 us high inside the old MONO.
        edges = [(0, 0, 0), (2, 1, 0), (4, 0, 0), (4.1, 1, 0), (4.3, 0, 0)]
        with patch.object(W, "wave", return_value=(edges, 0)):
            for power in ((), ((7, 0),)):
                writes, fault, _ = W.sim(2.5, max(W.TW), min(W.T2), power=power)
                self.assertEqual(([x[1] for x in writes], fault), ([5.0, 0.5], 0))
        # (new write phase, WEQ, MONO, allow new write)
        for allow in (0, 1):
            trace = [(1, 1, 1, 1), (0, 1, 1, 0), (0, 0, 1, 0),
                     (0, 1, 1, allow), (0, 0, 0, 1), (1, 1, 1, allow)]
            self.assertEqual(window(trace), ([1, 1, 0, 0, 0, 0], True))
            self.assertEqual(window(trace[:3] + trace[4:]), ([1, 1, 0, 0, allow], False))
        self.assertEqual(window([(1, 1, 1, 1), (0, 1, 0, 1), (0, 1, 1, 1)]), ([1, 0, 0], False))
        self.assertEqual(window([(0, 1, 1, 1), (1, 1, 1, 1)]), ([0, 0], True))
        self.assertEqual(window([(1, 1, 1, 1), (1, 1, 1, 0), (0, 0, 1, 0)]), ([1, 1, 0], True))

    def test_missing_address_and_pin_checks(self):
        net = list(old.SEL.values())[-1]
        ce, we, _ = old.sel(net, dict(MRD_n=1, WEQ=1, MONO=1, A15=1, A14=1, PROG_n=1))
        self.assertEqual((ce, we), (0, 0))  # A15 not checked at this stage
        self.assertFalse(any(select(3, 1, 0, 0, 0, 0, 0, 0, 1, 0, 1)))
        for region in (0, 1):
            read = (region, 1, 0, 0, 0, 0, 0, 1, 0, 0, 1)
            # Feedback upstream of an open/stuck branch still permits CE at that pin.
            self.assertTrue(select(*read)[region])
            self.assertFalse(any(select(*read, stuck=region)))

    def test_selection(self):
        count = [0, 0, 0, 0]
        for bits in product((0, 1), repeat=10):
            cpu, stopped, released, grant, connected, mode, rd, sw, ew, ok = bits
            for region in range(4):
                actual = select(region, *bits)
                # Independent truth table for active read/write requests.
                expected = [0]*4
                if (rd, sw, ew) == (1, 0, 0) and region <= 1 and cpu and not grant and not stopped and not released:
                    expected[region] = 1
                if (rd, sw, ew) == (0, 1, 0) and region == 1 and cpu and not grant and not stopped and not released:
                    expected[2] = 1
                if not cpu and stopped and released and grant and connected and region == 0:
                    if (rd, sw, ew, mode) == (1, 0, 0, 0):
                        expected[0] = 1
                    if (rd, sw, ew, mode) == (0, 0, 1, 1):
                        expected[3] = 1
                if not ok:
                    expected = [0]*4
                self.assertEqual(actual, expected, (region, bits))
                count = [a+b for a, b in zip(count, actual)]
                for stuck in (0, 1):
                    v = select(region, *bits, stuck=stuck)
                    self.assertFalse(any(v))
        self.assertEqual(count, [5, 4, 4, 1])
        print("4096 inputs (EEPROM read, SRAM read, SRAM write, EEPROM write):", count)


if __name__ == "__main__":
    main()
