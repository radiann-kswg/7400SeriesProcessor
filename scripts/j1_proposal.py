"""python -m scripts.j1_proposal で固定候補の確認表だけを再作成する。"""
import json
from collections import defaultdict

from scripts.gen_card import ROOT, load_card, net_purposes
from scripts.gen_system import SRC, dest

TABLE = ROOT / "docs/design/J1_PINS.md"
CORE = "alu8 mul ram acc bsel rsel ctrl pc clk pmem".split()  # D28 の順を本体 J1〜10 に使う


def allocation():
    pins = {c: load_card(c)["connector"]["signals"] for c in CORE + ["io"]}
    if len(pins["pmem"]) != 74:
        raise ValueError("pmem の予約位置を再確認する")
    pins["pmem"] += ["予約", "GND"]  # 75 は両基板で開放、76 は追加の帰路
    loader = ["VCC", *(f"LA{i}" for i in range(8)), "LOE_n", "PWE_n", "LBUF_n",
              *(f"PD{i}" for i in range(16)), "RUN_SW", "RUN", "予約", "VCC"]
    for name, odd in (("loader", loader), ("panel", ["VCC", "MAN", "STEP_SW", "RESET_SW", "FREQ"])):
        pins[name] = [v for signal in odd for v in (signal, "GND")]
    return pins


def expand(bus):
    if bus == "CSWIN":
        return {"MAN", "STEP_SW", "FREQ"}
    return set(net_purposes({"nets": dict.fromkeys(bus.split(" / "), "")}))


def routes(pins):
    """カード内で完結する接続を除き、信号辞書の送受信者をビット別に照合する。"""
    system = json.loads(SRC.read_text(encoding="utf-8"))
    owners = {b["id"]: b.get("card", b.get("board")) for b in system["blocks"]}
    owners["CSW"] = "panel"  # 本体の操作部を J13 に出す
    locations = defaultdict(dict)
    for j, (card, row) in enumerate(pins.items(), 1):
        for p, name in enumerate(row, 1):
            if name in {"VCC", "GND", "予約"}:
                continue
            if card in locations[name]:
                raise ValueError(f"{card} で {name} が重複")
            locations[name][card] = f"J{j}.{p}"

    result = {}
    for signal in system["signals"]:
        if signal["scope"] != "カード間":
            continue
        bits = expand(signal["name"])
        drivers = {owners[b] for b in signal["from"]}
        targets = []
        for t in signal["to"]:
            block, label = dest(t)
            # 「MAN / STEP_SW」と「IR0..3 番地」の両形式を扱う。
            subset = expand(" / ".join(part.split()[0] for part in label.split(" / "))) if label else bits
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
    rows = ["# マザーボードの端子と結線候補", "",
            "[割当案](J1.md)用。`python -m scripts.j1_proposal` で生成。手編集しない。",
            "※「予約」は各端で独立した未接続。pmem 75・76 は追加案。", "",
            "## 端子番号から探す", "",
            "左端の始番に列の数を足す。例は J7 の始番 33、+5 が 38 番。", "",
            "| 本体 | 相手 | 始番 | +0 | +1 | +2 | +3 | +4 | +5 | +6 | +7 |",
            "|---|---|---:|---|---|---|---|---|---|---|---|"]
    for j, (card, row) in enumerate(pins.items(), 1):
        for i in range(0, len(row), 8):
            group = row[i:i+8]
            cells = [f"J{j}", card, str(i+1)] + group + ["—"] * (8-len(group))
            rows.append("| " + " | ".join(cells) + " |")
    rows += ["", "## 信号名から探す", "",
             f"計 {len(paths)} 信号。J番号.端子番号は本体側。同じ端子の再掲は送受両用を表す。",
             "複数の送り元は同時駆動を意味しない。条件は割当案を参照。", "",
             "| 信号 | 駆動元・接点 | 受け側 |", "|---|---|---|"]
    for name, (sources, sinks) in paths.items():
        rows.append(f"| `{name}` | {'、'.join(sources)} | {'、'.join(sinks)} |")
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    TABLE.write_text(render(allocation()), encoding="utf-8", newline="\n")
