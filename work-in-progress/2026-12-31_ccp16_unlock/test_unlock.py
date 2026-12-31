"""16-A61, protocol-level tests. No real EEPROM access."""
import sys
from pathlib import Path
from unittest import TestCase, main

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-31_ccp16_loader"))
from loader import MARK, MASKS, N, RESERVED, State, first, second, pins, tick
from unlock import command, classify, accepts


class TestUnlock(TestCase):
    def test_command_only_fault(self):
        self.assertEqual(RESERVED, {0x0AAA, 0x1555, 0x2AAA, 0x3555})
        reached = set()
        count = 0
        for target in (1, 0x2001):
            expected = command(target) + [(target, 0x55)]
            self.assertTrue(accepts(target, 0x55, expected))
            for stage in range(3):
                for bit in range(13):
                    trace = expected.copy()
                    addr, value = trace[stage]
                    wrong = addr ^ (1 << bit)
                    reached.add(wrong)
                    trace[stage] = (wrong, value)
                    self.assertEqual(classify(trace), "no code")
                    self.assertFalse(accepts(target, 0x55, trace))
                    count += 1
        self.assertEqual((count, len(reached), reached & RESERVED), (78, 52, set()))
        self.assertEqual({r ^ 0x2000 for r in RESERVED}, RESERVED)

    def test_data_window(self):
        same_page = 0
        for r in RESERVED:
            for bit in range(13):
                p = r ^ (1 << bit)
                same_page += p // 64 == r // 64
                target = p | 63
                self.assertNotIn(target, RESERVED | {p})
                pulse = (p, 0xAA if r & 1 else 0x55)
                seq = command(target) + [(target, 0), pulse]
                self.assertEqual(classify(seq), "data")
                self.assertFalse(accepts(target, 0, seq))
                self.assertEqual(classify(command(p) + [(r, 0), pulse]),
                                 "data" if bit < 6 else "out of scope")
        self.assertEqual(same_page, 24)
        self.assertEqual(classify(command(1) * 2), "out of scope")

    def test_missing_duplicate_swapped_and_other_bank(self):
        seq = command(1) + [(1, 0x55)]
        for i in range(4):
            self.assertFalse(accepts(1, 0x55, seq[:i] + seq[i + 1:]))
            self.assertFalse(accepts(1, 0x55, seq[:i] + [seq[i]] + seq[i:]))
            wrong = seq.copy()
            a, d = wrong[i]
            wrong[i] = (a ^ 8192, d)
            self.assertFalse(accepts(1, 0x55, wrong))
            wrong[i] = (a, d ^ 1)
            self.assertFalse(accepts(1, 0x55, wrong))
        for i in range(3):
            wrong = seq.copy()
            wrong[i:i+2] = reversed(wrong[i:i+2])
            self.assertFalse(accepts(1, 0x55, wrong))

    def test_skip_does_not_repair(self):
        # Only the data pulse of the complement write sees A0 high.
        p, r, data = 0x1554, 0x1555, 0x1234
        old = data ^ 0xFFFF
        mem = [MARK] * N
        mem[p] = old
        s = tick(State("body", p), "word", p, data, read=False)
        for addr, value in [(r, old), (p, data)]:
            s = tick(s, "put", p, value, pins(p), read=False)
            trace = command(p) + [(addr, value >> 8)]
            self.assertEqual(classify(trace), "data")
            self.assertEqual(accepts(p, value >> 8, trace), addr == p)
            mem[addr] = value
            s = tick(s, "done", p, value, pins(p), mem[p], lanes=3, read=False)
        self.assertEqual(s, State("body", r))
        self.assertEqual(tick(s, "skip", r, MARK, read=False).index, r + 1)
        self.assertEqual((mem[p], mem[r]), (data, 0xEDCB))
        source = [MARK] * N
        source[p] = data
        self.assertEqual(self.scan(State("written"), mem, source), r)
        self.assertEqual(self.scan(self.reload(mem, source), mem, source), r)
        mem[r] = MARK  # Control only, not a repair procedure.
        self.assertIsNone(self.scan(State("written"), mem, source))

    def reload(self, mem, source):
        def write(s, i, value):
            pending = tick(s, "put", i, value, pins(i), read=False)
            self.assertTrue(pending.phase.startswith("wait_"))
            mem[i] = value
            return tick(pending, "done", i, value, pins(i), mem[i], lanes=3, read=False)

        s = tick(tick(State(), "begin"), "hold", 0, source[0], read=False)
        s = write(s, 0, first(source[0]))
        for i in range(1, N):
            if i in RESERVED:
                s = tick(s, "skip", i, source[i], read=False)
            else:
                s = tick(s, "word", i, source[i], read=False)
                s = write(write(s, i, source[i] ^ 0xFFFF), i, source[i])
        s = write(write(s, 0, second(source[0])), 0, source[0])
        self.assertEqual(s.phase, "written")
        return s

    def scan(self, s, mem, source):
        s = tick(s, "read")
        for mask in MASKS:
            s = tick(s, "probe", 0, source[0] ^ mask, pins(0), mem[0], mismatch=True)
        for i in range(N):
            s = tick(s, "compare", i, source[i], pins(i), mem[i])
            if s.phase == "blocked":
                self.assertEqual(tick(s, "buttons", run=True), State())
                return i
        self.assertEqual(tick(s, "finish").phase, "release")


if __name__ == "__main__":
    main()
