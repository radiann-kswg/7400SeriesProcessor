"""D154. Replay pin observations against an already matching word."""
import json
import sys
import unittest
from guard import record, restore
from journal import finish

def replay(confirmed):
    ram = bytearray(record(53, 0xA55A))
    ready = dict(TOKEN=1, USED=1, WE_n=1, LOE_n=1, PWE_n=1, LBUF_n=1, PROBE=0, TRACK=0, FIRE=0)
    done = finish(ram, ram.__setitem__, 53, 0xA55A, retained=True, pins=ready, drained=True,
                  pulse_ok=confirmed)
    return done, restore(ram), bytes(ram)

class SelectedTest(unittest.TestCase):
    def test_missing_evidence(self):
        for proof in (None, False, 1, "X"):
            self.assertEqual(replay(proof), (False, "verify", record(53, 0xA55A)))
        self.assertEqual(replay(True), (True, "clean", record(53, 0xA55A, 0xA5)))

if __name__ == "__main__":
    cases = json.load(sys.stdin)
    assert cases.pop("healthy") is True
    assert replay(True)[0] and cases
    for key, status in cases.items():
        assert replay(status) == (False, "verify", record(53, 0xA55A)), key
    print("D154 retained", len(cases))
