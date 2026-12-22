"""併用候補の IN 終了・STOP で必要な時間差を求める。単位 ns。"""
from itertools import product
import json
from pathlib import Path

import logic_options

HW = Path(__file__).resolve().parents[2] / "hw"


def delay(mpn):
    return json.loads((HW / "elec" / (mpn + ".json")).read_bytes())["delay_ns"]


def check():
    planned = {pos: part for rows in logic_options.groups().values() for pos, _, part, *_ in rows}
    for pos, mpn in {"clk.U5":"SN74ACT74N", "clk.U7":"SN74LS139AN", "ctrl.U6":"SN74ALS00AN",
                     "io.U1":"SN74F138N", "io.U3":"SN74ALS244AN"}.items():
        assert planned[pos] == mpn
    for card, ref, pins in [
        ("clk","U7",{3:"Q2", 4:"T0_n", 6:"T3_n"}),
        ("ctrl","U6",{8:"INRD_n", 9:"IN", 10:"T0_n"}),
        ("ctrl","U9",{1:"T3_n", 3:"ACK", 8:"ZCK", 9:"T3_n", 11:"PCK", 12:"T3_n"}),
        ("io","U1",{4:"INRD_n", 15:"IEN8_n"}), ("io","U3",{1:"IEN8_n",19:"IEN8_n"})]:
        source = json.loads((HW / "cards" / card / "card.json").read_bytes())
        part = next(c for c in source["components"] if c["ref"] == ref)
        assert all(part["pins"][str(i)] == net for i, net in pins.items())
        if ref == "U9":
            assert part["device"] == "SN74AS32N"

    # T0_n と T3_n が両方 L になる途中だけ、読出しを維持する。
    for t0n, t3n, inp in product((0, 1), repeat=3):
        first = 1 - t0n
        phase = 1 - first * t3n
        assert (1 - inp * phase) == (0 if inp and not (t0n or t3n) else 1 - inp * t0n)

    dec = delay("SN74LS139A")["select_max"]
    ack = delay("SN74AS32")["paths"][0]["max"]
    gate = delay("SN74ALS00A")["paths"][0]
    y = delay("SN74F138")["paths"][2]
    assert y["from"] == "G2A/G2B" and y["to"] == "Y↑"
    early = gate["min"] + y["min"] + 2  # ALS244AN
    late = gate["max"] + y["max"] + 13
    old, guarded, release = [], [], []
    # T3_n↑ と T0_n↓ は共通の Q2↓ が起点。追加 NAND は 1〜9 ns/段。
    for t0, t3, d1, d2 in product((0, dec), (0, dec), (1, 9), (1, 9)):
        phase_end = max(t0 + d1, t3) + d2
        old.append(t0 + early - (t3 + ack))
        guarded.append(phase_end + early - (t3 + ack))
        release.append(phase_end + late)
    assert min(old) < 0 < min(guarded)
    # IN 自身が落ちると U6.9 が先に効く。T3 に対して 3 ns 早い場合。
    assert early - 3 - ack < 0 and 2.2 < late
    print("IN hold old / guarded / R release latest / IN fall after Q2 for RSEL",
          min(old), min(guarded), max(release), max(release) - 2.2)
    stop_hold = 11.5 + dec + ack + 11.4  # ACT74 Q2↓、PCK、pc ⑦
    run = delay("SN74F109")["clk_q_fall"][0]
    print("STOP CK4 high needed / earliest RUN fall", stop_hold, run)
    assert run < stop_hold


if __name__ == "__main__":
    check()
