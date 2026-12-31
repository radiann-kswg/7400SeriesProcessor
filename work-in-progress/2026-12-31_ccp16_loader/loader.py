"""16-D27 proposal. One event per qualified operation, not a clock waveform."""
import sys
from dataclasses import dataclass, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "2026-12-30_ccp16_address0"))
from check import first, second, N, MARK
from bank import location_ok

MASKS = (0x1111, 0x2222, 0x4444, 0x8888)
RESERVED = {0x0AAA, 0x1555, 0x2AAA, 0x3555}


def pins(i):
    return i % 8192, i % 8192, (3 if i < 8192 else 12)


@dataclass(frozen=True)
class State:
    phase: str = "blocked"
    index: int = 0
    w: int = 0
    data: int = 0


def tick(s, event, addr=None, word=None, observed=None, sample=None, *,
         connected=True, healthy=True, stopped=True, read=True, idle=True,
         clean=False, lanes=0, mismatch=False, run=False, step=False):
    """'put' requests a write, 'done' reports fresh evidence and readback.
    'clean' is external proof of no interruption, never inferred from memory.
    'read' is the local switch. Write events require WRITE mode.
    """
    if not connected or not healthy or event in ("loss", "disconnect", "fault", "reset"):
        return State()
    if event == "begin":
        return State("stop")
    if not stopped or not idle:
        return State()
    p, i = s.phase, s.index
    if event == "read" and read and (p == "written" or (p == "blocked" and clean)):
        return State("probe")
    if read and event in ("hold", "word", "skip", "put", "done"):
        return State()
    if p == "stop" and event == "hold" and addr == 0 and word in range(65536):
        return State("mark", w=word)
    if p == "body" and addr == i and 0 < i < N:
        if i in RESERVED:
            if event == "skip" and word == MARK:
                return advance(s)
        elif event == "word" and word in range(65536):
            return replace(s, phase="erase", data=word)
        return State()
    if event in ("put", "done"):
        if not observed or addr != i or not location_ok(i, *observed):
            return State()
        stage = p.removeprefix("wait_")
        expected = {"mark": first(s.w), "erase": s.data ^ 65535, "write": s.data,
                    "second": second(s.w), "final": s.w}.get(stage)
        if expected is None or word != expected:
            return State()
        if event == "put" and stage == p:
            return replace(s, phase="wait_" + stage)
        if event != "done" or stage == p or lanes != 3 or sample != expected:
            return State()
        if stage == "write":
            return advance(s)
        if stage == "mark":
            return State("body", 1, s.w)
        return replace(s, phase={"erase": "write", "second": "final", "final": "written"}[stage])
    if not read:
        return State()
    if p in ("probe", "scan"):
        target = 0 if p == "probe" else i
        if not observed or addr != target or not location_ok(target, *observed):
            return State()
        if word not in range(65536) or sample not in range(65536):
            return State()
        if p == "probe" and event == "probe" and mismatch and word ^ sample == MASKS[i]:
            return State("scan") if i == 3 else State("probe", i + 1)
        if p == "scan" and event == "compare" and not mismatch and word == sample:
            if i in RESERVED and word != MARK:
                return State()
            return State("end") if i == N - 1 else State("scan", i + 1)
    if p == "end" and event == "finish":
        return State("release")
    if p in ("release", "armed") and event == "buttons":
        if not run and not step:
            return State("armed")
        if p == "release":
            return s
        if run != step:
            return State("start")
    return State()


def advance(s):
    if s.index == N - 1:
        return State("second", w=s.w)
    return State("body", s.index + 1, s.w)
