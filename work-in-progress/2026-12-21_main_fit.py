"""1 枚・2 枚の母板案の矩形・共有信号を再照合する。採用寸法や配線可能性を決めない。"""
from itertools import combinations
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.gen_card import load_card

# pc は 42 mm 版に余白 2 mm を見込む。座標は端 5 mm と奥の帯 16 mm を除いた左上基準。
SIZE = dict(alu8=(81, 63), mul=(61, 46), ram=(94, 42), acc=(72, 49), bsel=(94, 51),
            rsel=(94, 67), ctrl=(97, 126), pc=(94, 44), clk=(91, 95), pmem=(123, 152),
            D85=(46, 26))
SIX = dict(acc=(0, 0), bsel=(76, 0), alu8=(0, 55), mul=(0, 122), ram=(85, 55), rsel=(85, 101))


COMPACT = dict(SIZE, ctrl=(80, 65), pc=(60, 30), clk=(60, 60), pmem=(118, 65))
SINGLE = dict(alu8=(0, 0), ctrl=(85, 0), pmem=(169, 0), ram=(0, 69), rsel=(0, 115),
              acc=(98, 69), bsel=(174, 69), mul=(98, 124), clk=(163, 124),
              pc=(227, 124), D85=(227, 158))


def outline(parts, sizes, *, split=True):
    if not split and set(parts) != set(SIZE):
        raise ValueError("1 枚案のカードまたは印刷枠が過不足")
    box = {name: (x, y, x+sizes[name][0], y+sizes[name][1]) for name, (x, y) in parts.items()}
    for a, b in combinations(box, 2):
        x, y, r, d = box[a]
        u, v, s, t = box[b]
        if max(u-r, x-s, v-d, y-t) < 4:
            raise ValueError(f"間隔不足 {a} {b}")
    w = max(b[2] for b in box.values()) + 10
    h = max(b[3] for b in box.values()) + 10 + (32 if split else 16)
    if w > 297 or h > 210 or any(min(x, y) < 0 for x, y in parts.values()):
        raise ValueError(f"範囲外 {w} × {h}")
    return w, h


def shared(a, b, *, io_left=True):
    main = load_card("main")
    # ローダと操作部の口は B。電源・帰路と独立 NC は共有信号に数えない。
    groups = (set(a), set(b) | {"loader", "panel"})
    groups[0 if io_left else 1].add("io")
    ports = [main["connector"], *main["extra_connectors"]]
    names = {p["mate"] for p in ports} | {"D85"}
    if groups[0] & groups[1] or groups[0] | groups[1] != names:
        raise ValueError("接続先の重複または不足")
    nets = [set(n for p in ports if p["mate"] in g for n in p["signals"]) for g in groups]
    common = (nets[0] & nets[1]) - {"VCC", "GND", "NC"}
    return sorted(common)


def compare(sizes, a, b):
    common = shared(a, b)
    return outline(a, sizes), outline(b, sizes), common


def report(title, result):
    (w, h), (x, y), wires = result
    print(title, (w, h), (x, y), "横並び下限", (w+x, max(h, y)), "信号", len(wires), wires)


def revision_one():
    # v1 は実際に比較した枠寸法。案 2 の右だけ手前の帯を省く。
    for i, (left, w, x, y) in enumerate([
        ({"ctrl", "D85"}, 290, 231, 194),
        (set(), 191, 297, 210),
        ({"pc"}, 233, 297, 210),
    ], 1):
        a = set(SIX) | left
        b = set(SIZE) - a
        normal = shared(a, b)
        print("v1 案", i, (w, 210), (x, y), "横並び（隙間 10 mm）", (w+10+x, 210),
              "信号", len(normal), "J11 を右に置く場合", len(shared(a, b, io_left=False)), normal)


if __name__ == "__main__":
    print("10 枚の仮面積", sum(w*h for k, (w, h) in SIZE.items() if k != "D85"))
    print("単位 mm。全体寸法は母板間の隙間・ケーブル・外部装置を除く")
    print("1 枚の縮小目標", outline(SINGLE, COMPACT, split=False))
    report("現寸優先", compare(SIZE, dict(SIX, ctrl=(183, 0), D85=(183, 130)),
                           dict(pc=(0, 0), clk=(0, 48), pmem=(98, 0))))
    report("位相信号優先", compare(dict(SIZE, ctrl=(83, 120), clk=(73, 120)), SIX,
                             dict(pmem=(0, 0), ctrl=(127, 0), clk=(214, 0), pc=(127, 124), D85=(225, 124))))
    revision_one()
