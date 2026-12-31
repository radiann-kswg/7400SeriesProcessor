"""Adversarial port traces. Tags denote transaction identity, not proposed pins."""
from itertools import permutations


def replies(events, tagged=True):
    state, owner, byte = "drain", None, None
    accepted = []
    for event in events.split():
        op, tag = event[0], event[1:]
        if op == "R":  # request captured even during WE
            state, owner, byte = "reset", None, None
        elif state == "reset":
            if op == "C":  # WE closed, hold over, RESET completed
                state = "drain"
        elif op == "T":
            state = "stop"
        elif state == "drain" and op == "I":
            state = "idle"
        elif state == "idle" and op == "S":
            state, owner = "busy", tag
        elif not tagged or tag == owner:
            if state == "busy" and op == "H":
                state, byte = "high", tag
            elif state == "high" and op == "L":
                state, low = "ready", tag
            elif state == "ready" and op == "A":
                accepted.append((owner, byte, low, tag))
                state, owner, byte = "drain", None, None
    return accepted


if __name__ == "__main__":
    for order in permutations(("H1", "L1", "A1")):
        got = replies("I S1 " + " ".join(order))
        assert len(got) == int(order == ("H1", "L1", "A1"))
    assert not replies("I S1 H1 R release L1 A1 I S2 H2 L2 A2")
    assert not replies("I S1 H1 R C S2 H2 L2 A2")
    assert not replies("I S1 H1 T L1 A1")
    assert not replies("I S1 H1 L1 A2")
    assert not replies("I S1 H1 L2 A1")
    assert replies("I S1 H1 L1 A1 A1") == [("1",)*4]
    late = "I S1 R release C I S2 H1 L1 A2"
    assert replies(late, False) == [("2", "1", "1", "2")]
    assert not replies(late)
    assert replies(late + " H2 L2 A2") == [("2",)*4]
    print("15 reply traces OK")
