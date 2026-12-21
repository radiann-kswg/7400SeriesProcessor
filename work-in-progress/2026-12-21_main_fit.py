"""2 枚の母板案の矩形・共有信号を再照合する。採用寸法や配線可能性を決めない。"""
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


def outline(parts, sizes):
    box = {name: (x, y, x+sizes[name][0], y+sizes[name][1]) for name, (x, y) in parts.items()}
    for a, b in combinations(box, 2):
        x, y, r, d = box[a]
        u, v, s, t = box[b]
        if max(u-r, x-s, v-d, y-t) < 4:
            raise ValueError(f"間隔不足 {a} {b}")
    w = max(b[2] for b in box.values()) + 10
    h = max(b[3] for b in box.values()) + 10 + 2*16
    if w > 297 or h > 210 or any(min(x, y) < 0 for x, y in parts.values()):
        raise ValueError(f"範囲外 {w} × {h}")
    return w, h


def compare(sizes, a, b):
    main = load_card("main")
    # io 口は A、ローダと操作部の口は B。電源・帰路と独立 NC は共有信号に数えない。
    groups = (set(a) | {"io"}, set(b) | {"loader", "panel"})
    ports = [main["connector"], *main["extra_connectors"]]
    names = {p["mate"] for p in ports} | {"D85"}
    if groups[0] & groups[1] or groups[0] | groups[1] != names:
        raise ValueError("接続先の重複または不足")
    nets = [set(n for p in ports if p["mate"] in g for n in p["signals"]) for g in groups]
    common = (nets[0] & nets[1]) - {"VCC", "GND", "NC"}
    return outline(a, sizes), outline(b, sizes), sorted(common)


if __name__ == "__main__":
    print("10 枚の仮面積", sum(w*h for k, (w, h) in SIZE.items() if k != "D85"))
    print("現寸優先", compare(SIZE, dict(SIX, ctrl=(183, 0), D85=(183, 130)),
                           dict(pc=(0, 0), clk=(0, 48), pmem=(98, 0))))
    print("位相信号優先", compare(dict(SIZE, ctrl=(83, 120), clk=(73, 120)), SIX,
                             dict(pmem=(0, 0), ctrl=(127, 0), clk=(214, 0), pc=(127, 124), D85=(225, 124))))
