"""python -m scripts.j1_proposal で版 A の正本から端子表を作り直す。"""
import json
from collections import defaultdict

from scripts.gen_card import ROOT, connectors, expand_bus, load_card
from scripts.gen_system import SRC, dest

TABLE = ROOT / "docs/design/J1_PINS.md"


def allocation():
    jacks = connectors(load_card("main"))
    if [j["ref"] for j in jacks] != [f"J{i}" for i in range(1, 14)] or len({j["mate"] for j in jacks}) != 13:
        raise ValueError("版 A の本体は J1〜13 の順で別の相手に接続する")
    return {j["mate"]: j["signals"] for j in jacks}


def routes(pins):
    """カード内で完結する接続を除き、信号辞書の送受信者をビット別に照合する。"""
    system = json.loads(SRC.read_text(encoding="utf-8"))
    owners = {b["id"]: b.get("card", b.get("board")) for b in system["blocks"]}
    owners["CSW"] = "panel"  # 本体の操作部を J13 に出す
    locations = defaultdict(dict)
    for j, (card, row) in enumerate(pins.items(), 1):
        for p, name in enumerate(row, 1):
            if name in {"VCC", "GND", "NC"}:
                continue
            if card in locations[name]:
                raise ValueError(f"{card} で {name} が重複")
            locations[name][card] = f"J{j}.{p}"

    result = {}
    for signal in system["signals"]:
        if signal["scope"] != "カード間":
            continue
        bits = expand_bus(signal["name"])
        drivers = {owners[b] for b in signal["from"]}
        targets = []
        for t in signal["to"]:
            block, label = dest(t)
            # 「MAN / STEP_SW」と「IR0..3 番地」の両形式を扱う。
            subset = expand_bus(" / ".join(part.split()[0] for part in label.split(" / "))) if label else bits
            if not subset <= bits:
                raise ValueError(f"{block} の端子範囲が不明 {label}")
            targets.append((owners[block], subset))
        for bit in bits:
            sinks = {card for card, subset in targets if bit in subset}
            if len(drivers | sinks) < 2:
                continue
            # ACK → A VALID 等のカード内分岐は母板を通らない。
            # R と PD は別のカードからも駆動されるので受け側も記載する。
            if len(drivers) == 1:
                sinks -= drivers
            loc = locations.get(bit, {})
            if set(loc) != drivers | sinks:
                raise ValueError(f"{bit} 端子の過不足 {sorted(set(loc) ^ (drivers | sinks))}")
            result[bit] = ([loc[c] for c in loc if c in drivers], [loc[c] for c in loc if c in sinks])
    if set(locations) != set(result):
        raise ValueError(f"信号辞書との相違 {sorted(set(locations) ^ set(result))}")
    return {name: result[name] for name in locations}


def render(pins):
    paths = routes(pins)
    rows = ["# マザーボードの端子と結線　版 A", "",
            "[割当と検査条件](J1.md)。`python -m scripts.j1_proposal` で生成。手編集しない。",
            "NC は各端で独立した未接続。J11・J12 の偶数 28〜44 は GND 直結。", "",
            "## 端子番号から探す", "",
            "左端の始番に列の数を足す。例は J7 の始番 33、+5 が 38 番。", "",
            "| 本体 | 相手 | 始番 | +0 | +1 | +2 | +3 | +4 | +5 | +6 | +7 |",
            "|---|---|---:|---|---|---|---|---|---|---|---|"]
    for j, (card, row) in enumerate(pins.items(), 1):
        for i in range(0, len(row), 8):
            group = row[i:i+8]
            cells = [f"J{j}", card, str(i+1)] + group + ["—"] * (8-len(group))
            rows.append("| " + " | ".join(cells) + " |")
    rows += ["", "## J11・J12 の予約用途", "",
             "版 A では全て GND。番号が 1 小さい奇数信号を観測するときの帰路とする。候補を駆動しない。", "",
             "| 偶数 | J11 帰路 | J11 改版時の候補と条件 | J12 帰路 | J12 改版時の候補と条件 |",
             "|---:|---|---|---|---|"]
    expansion, loader = connectors(load_card("main"))[10:12]
    for p in range(28, 45, 2):
        rows.append(f"| {p} | {pins['io'][p-2]} | {expansion['reserve'][str(p)]} | "
                    f"{pins['loader'][p-2]} | {loader['reserve'][str(p)]} |")
    rows += ["", "## 信号名から探す", "",
             f"計 {len(paths)} 信号。J番号.端子番号は本体側。同じ端子の再掲は送受両用を表す。",
             "複数の送り元は同時駆動を意味しない。駆動条件は割当の本文を参照。", "",
             "| 信号 | 駆動元・接点 | 受け側 |", "|---|---|---|"]
    for name, (sources, sinks) in paths.items():
        rows.append(f"| `{name}` | {'、'.join(sources)} | {'、'.join(sinks)} |")
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    TABLE.write_text(render(allocation()), encoding="utf-8", newline="\n")
