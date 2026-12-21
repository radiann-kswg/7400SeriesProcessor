"""D88。KiCad 10 付属 Python で旧版と試案のコピーを比較する。単位 mm。"""
from itertools import combinations, permutations, product
from math import sqrt
from pathlib import Path
import sys

import pcbnew

sys.path.insert(0, str(Path(__file__).with_name("2026-12-21_pcb_pair")))
from slots import read_board, xy


# 仮の中心ずれ。実部品の公差や接触可能な半径が分かれば差し替えて再試験する。
PLAY = 0.35
TOUCH = 0.45
EPS = 1e-6
CARDS = "alu8 mul ram acc bsel rsel reg8_574".split()


def candidates(card, slot, same):
    """二穴が入り得ると仮定し、異なる端子の接近を排除できない組を返す。"""
    for a, b in combinations(range(1, 5), 2):
        x, y = card[f"H{a}"], card[f"H{b}"]
        for u, v in permutations(range(1, 5), 2):
            m, n = slot[f"H{u}"], slot[f"H{v}"]
            s, t = abs(y-x), abs(n-m)
            if abs(s-t) > 2*PLAY + EPS:
                continue
            rotation = (n-m)/(y-x) * s/t
            chord = sqrt(max(0, (2*PLAY)**2 - (s-t)**2) / (s*t))
            for i, p in card.items():
                if not i.startswith("J1."):
                    continue
                offset = p - (x+y)/2
                center = (m+n)/2 + rotation*offset
                bound = PLAY + TOUCH + chord*abs(offset) + EPS
                for j, q in slot.items():
                    if not j.startswith("J1.") or (same and i == j and (a, b) == (u, v)):
                        continue
                    if abs(q-center) > bound:
                        continue
                    if max(abs(abs(p-r)-abs(q-z)) for r, z in ((x, m), (y, n))) > PLAY+TOUCH+EPS:
                        continue
                    yield (a, b, u, v, i, j)


def load(folder):
    parts = {card: read_board(folder, card)[0] for card in CARDS}
    io = pcbnew.LoadBoard(str(folder / "io/pcb/io.kicad_pcb"))
    j3 = io.FindFootprintByReference("J3")
    origin = xy(j3.FindPadByNumber("1").GetPosition())
    child = parts["reg8_574"]
    for pad in j3.Pads():
        assert abs(child["J1." + pad.GetNumber()] - (xy(pad.GetPosition()) - origin)) < EPS
    for k in range(1, 5):
        post = xy(io.FindFootprintByReference(f"H{k+4}").GetPosition()) - origin
        assert abs(child[f"H{k}"] - post) < EPS
    return parts


def check(old, trial, front):
    # 現行の手前 2 穴を逆向きに合わせると、末尾から 3 番目が母板 1 番に重なる。
    first = {}
    for c, count in zip(CARDS, (40, 24, 28, 22, 36, 40, 20)):
        part = old[c]
        assert len(part) == count + 6
        assert (1, 2, 2, 1, f"J1.{count-2}", "J1.1") in candidates(part, part, True)
        first[c] = part.copy()
        first[c]["H2"] += 3.81 if c == "rsel" else 1.27
        assert part.keys() == trial[c].keys()
        if front:
            dx = {"H1": {"mul": -1.27, "ram": -2.54, "rsel": -2.54}.get(c, 0),
                  "H2": 2.54 if c == "mul" else 1.27}
            # D14。手前の支柱対の中心が端子列の中心より 1 番側にあること。
            t = trial[c]
            assert (t["H1"] + t["H2"]).real < t[f"J1.{count-1}"].real
        else:
            dx = {"H2": 3.81 if c in ("mul", "ram", "rsel") else 1.27}
            if c == "mul":
                dx["H4"] = -1.27
            if c == "acc":
                dx["H3"] = 1.27
        for k, p in part.items():
            assert abs(trial[c][k] - p - dx.get(k, 0)) < EPS, (c, k)
    for src, dst in product(CARDS, repeat=2):
        original = list(candidates(first[src], first[dst], src == dst))
        if original:
            print("H2 only", src, dst, len(original))
        result = list(candidates(trial[src], trial[dst], src == dst))
        assert not result, (src, dst, result[0])
    print("trial: 0 candidates in", len(CARDS)**2, "ordered pairs")


if __name__ == "__main__":
    if sys.argv[3:] not in ([], ["--front"]):
        raise SystemExit("old_dir trial_dir [--front]")
    check(load(Path(sys.argv[1])), load(Path(sys.argv[2])), "--front" in sys.argv[3:])
