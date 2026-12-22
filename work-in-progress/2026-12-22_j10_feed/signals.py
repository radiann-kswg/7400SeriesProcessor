"""母板の 5 V が J10・右・左で離れたとき、どの信号が相手の IC のクランプに電流を流せるかを数える。

    python -B signals.py

3 つの回路を見る: 今の card.json、logic_options.py の候補型番、573 案（../2026-12-22_min_change）。
見るもの: 出し側の H の作り方（CMOS は電源まで上がる、バイポーラは電源より 1 V 以上低い）と、受け側の上側クランプの有無。
見ないもの: ローダ・操作部（card が無い）、クランプに流れる電流の大きさ、配線の容量とインダクタンス。
"""
import collections, sys
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent; WIP = HERE.parent
sys.path.insert(0, str(WIP / "2026-12-22_mix_dc"))
import check_dc as dc
latch = run_path(str(WIP / "2026-12-22_min_change/check_latch.py"))

SIDE = {"pmem": "J10", **dict.fromkeys(("ctrl", "pc", "clk"), "右")}          # ほかは左（io は J11）
RAIL = {"HC", "HCT", "AC", "ACT", "AHC", "AHCT"}                              # 出力 H が電源まで上がる系列。出力側の上側ダイオードも全部にある
CLAMP = {"HC", "HCT", "AC", "ACT"}                                            # 入力に上側クランプがある系列。AHC・AHCT・バイポーラは資料の入力の上限が電源と無関係
SRAM = "AS6C"                                                                # 入出力の上限は VCC + 0.3 V（pmem/DESIGN.md）
side = lambda ref: SIDE.get(ref.split(".")[0], "左")

def kind(dev, e):
    if dev.startswith(SRAM): return "RAM"
    fam = (e or {}).get("fam") or (dc.family(dev) or {}).get("fam")
    return fam if fam is not None else "?"

def table(swap, cards):
    """[(信号, 出し側, 出し側の区分, 受け側, 受け側の区分, 電源まで上がるか, クランプがあるか)]。区分をまたぐ組だけ。"""
    dc.OVERRIDE.clear(); dc.OVERRIDE.update(cards)
    nets, _, _ = dc.build(swap); rows = []
    for n, x in nets.items():
        if n in ("VCC", "GND"): continue
        ends = [(r, p, d, kind(d, e), "in") for r, p, d, e, _ in x["inp"]] + [(r, p, d, kind(d, e), "out") for r, p, d, e, _ in x["out"]]
        src = [(r, d, k in RAIL or k == "RAM" or k == "?") for r, p, d, k, io in ends if io == "out"]
        src += [(f"{n} の引き上げ", "R", True)] * any(o == "VCC" for _, o, _ in x["r"])
        for r, d, rail in src:
            for a, p, d2, k2, io in ends:
                if a == r: continue
                pull = d == "R"
                s = None if pull else side(r)
                if s == side(a): continue
                rows.append((n, r, d, s or "抵抗", a, p, d2, side(a), rail, k2 in CLAMP or k2 in ("RAM", "?") or (io == "out" and k2 in RAIL), io))
    return rows

def summary(title, rows):
    print(f"\n== {title}")
    for a, b in (("J10", "右"), ("右", "J10"), ("J10", "左"), ("左", "J10"), ("右", "左"), ("左", "右")):
        hit = [r for r in rows if (r[3], r[7]) == (a, b)]
        full = [r for r in hit if r[8] and r[9]]; soft = [r for r in hit if not r[8] and r[9]]
        by = collections.defaultdict(set)
        for r in full: by[f"{r[1]} {r[2]} → {r[4]} {r[6]}{' の出力' if r[10] == 'out' else ''}"].add(r[0])
        print(f"  {a} → {b}: 信号 {len({r[0] for r in hit})}、電源まで上がりクランプへ {len({r[0] for r in full})}、バイポーラの H でクランプへ {len({r[0] for r in soft})}")
        for k, v in sorted(by.items()): print(f"      {k}: {len(v)} 本（{'、'.join(sorted(v)[:5])}{'…' if len(v) > 5 else ''}）")

if __name__ == "__main__":
    alt = {k: v for k, v in dc.CANDIDATES.items() if k.split(".")[0] in dc.CARDS}
    new = {n: latch["build"](n) for n in ("clk", "ctrl", "pmem")}
    # 作り替えた card の部品番号に候補の型番を重ねない（位置の中身が違うことがある）
    got = {}
    for title, swap, cards in (("今の card.json", {}, {}), ("候補型番", alt, {}), ("573 案", {}, new)):
        rows = got[title] = table(swap, cards); summary(title, rows)
        unknown = sorted({f"{r[1]} {r[2]}" for r in rows if r[2] != "R" and dc.family(r[2]) is None and not r[2].startswith(SRAM)} | {f"{r[4]} {r[6]}" for r in rows if dc.family(r[6]) is None and not r[6].startswith(SRAM)})
        print("  系列を決められない端（クランプありとして数えた）: " + ("、".join(unknown) or "なし"))
    full = lambda t, a, b: {r[0] for r in got[t] if (r[3], r[7]) == (a, b) and r[8] and r[9]}
    assert not full("今の card.json", "J10", "左") and not full("573 案", "J10", "左")                      # 左だけ無給電でも IR から電源へ流れない
    assert full("候補型番", "J10", "左") == {"IR8", "IR9", "IR10", "IR11"}                                  # 悪い例: io U2 を ACT138 にすると見つかる
    assert {r[0] for r in got["今の card.json"] if (r[3], r[7]) == ("J10", "左")} == {f"IR{i}" for i in range(13)}   # 端子表の J20 と同じ 13 本
    print("\n検査 3 件: 一致")
