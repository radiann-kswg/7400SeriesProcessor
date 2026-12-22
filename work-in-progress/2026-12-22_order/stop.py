"""既存の配線モデルで pc⑦ を全オペランドと命令上位 4 bit に拡張。"""
from itertools import permutations
from pathlib import Path
import runpy

source = Path(__file__).resolve().parents[1] / "2026-12-21_pc_stop_order.py"
model = runpy.run_path(str(source))
orders = list(permutations(model["EDGES"]))
words = sorted(set(model["WORDS"]) | {0xF000 | i for i in range(256)}
               | {i << 12 | 0x55 for i in range(16)})
for hold in (False, True):
    bad = []
    for word in words:
        for order in orders:
            try:
                actual = model["branch_at_stop"](word, order, hold)
            except ValueError as exc:
                raise RuntimeError((hex(word), order, hold)) from exc
            if actual != (0xA5, (1, 0, 0, 0)):
                bad.append((hex(word), order, actual))
    print("hold", hold, "bad", len(bad), "of", len(words)*len(orders), "example", bad[:1], flush=True)
    assert len(words)*len(orders) == 1644
    assert len(bad) == (0 if hold else 819)
