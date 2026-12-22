"""D36 の比較用。位置ごとに入力元と候補を表示。正式 BOM や発注数量には使わない。"""
import csv
from collections import Counter, defaultdict
import json
import re
import sys

from hex_mux import WIP, source, variant

# 位置ごとの配線に対する条件。TTL は TTL レベルでの受けが必要な入力を含む。
CANDIDATES = {
    "bsel.U2": "MC74F157AN", "bsel.U3": "SN74AHCT244N",
    "io.U2": "CD74ACT138E", "io.U3": "SN74ALS244AN", "hex_mux.U8": "SN74HCT138N",
    "clk.U5": "SN74ACT74N", "ctrl.U12": "SN74ALS05N", "ctrl.U13": "CD74HCT74E",
    "pmem.U4": "CD74ACT244E", "pmem.U6": "SN74HCT240N", "pmem.U7": "SN74AHCT240N",
    "reg8_574.U1": "SN74ABT574AN",
    "nixie_scan.U9": "SN74ACT11N", "nixie_scan.U15": "TC74HC74AP",
    "nixie_iso.U15": "SN74AHCT14N", "nixie_iso.U20": "SN74ACT240N",
    "nixie_iso.U21": "CD74ACT240E",
}
SOURCES = {
    "clk.U3": "RC・OC＋プルアップ", "clk.U5": "TTL D・CMOS CK",
    "clk.U7": "CMOS Q・TTL EN", "clk.U8": "CMOS Q・TTL 分周・スイッチ",
    "ctrl.U7": "CMOS HCT154", "ctrl.U13": "TTL ACK・D固定",
    "pc.U1": "CMOS ACT573", "pc.U2": "CMOS 桁上げ・IRはTTL条件",
    "ram.U3": "OC＋プルアップ", "io.U3": "接点・TTL 許可",
    "pmem.U1": "CMOS PC・TTL RUN・LA未確定", "pmem.U2": "TTL PC/RUN・LA未確定",
    "pmem.U5": "CMOS HCT/ACT157", "pmem.U7": "変更後はCMOS ACT244",
    "pmem.U11": "RC・TTL条件", "pmem.U13": "CMOS HCT11/132",
    "power_entry.U5": "比較器OC＋プルアップ・立上り要確認",
    "nixie_scan.U8": "CMOS HC14", "nixie_scan.U9": "CMOS HC393",
    "nixie_scan.U12": "RC", "nixie_scan.U15": "CMOS ACT11/HC14",
    "nixie_iso.U15": "光結合出力＋プルアップ", "nixie_iso.U20": "TTL・許可は光結合",
    "nixie_iso.U21": "TTL・DP分圧と光結合要確認",
    "hex_mux.U1": "CMOS HCT273/HC138", "hex_mux.U2": "CMOS HC574/HC138",
    "hex_mux.U3": "CMOS AHCT574/HC138", "hex_mux.U4": "CMOS 240・開放時要確認",
    "hex_mux.U5": "ダイオード・プルアップ電位要確認",
    "hex_mux.U7": "CMOS HC14・帰還経路要確認",
    "hex_mux.U8": "TTL RUN・CMOS S/OSC/BLANK", "hex_mux.U9": "RC・SHOWはCMOS必須",
    "hex_mux.U10": "LA未確定・CMOS SHOW_B", "hex_mux.U11": "CMOS AHCT/HCT157",
    "hex_mux.U12": "CMOS HCT257", "hex_mux.U15": "CMOS SHOW_B・INIT_n未確定",
    **{f"hex_mux.U{i}": "TTL PD・LD/WR未確定" for i in (13, 14, 16, 17)},
}


def interface(name):
    m = re.search(r"74(A?HCT|ACT|A?HC|AC)", name)
    if not m:
        return "TTL系"
    return m[1] + ("（TTL入力）" if m[1].endswith("T") else "（CMOS入力）")


def card_paths(power="power_entry"):
    yield from sorted((WIP.parent / "hw/cards").glob("*/card.json"))
    for name in ("panel/cards/op_panel", "panel/cards/nixie_scan", power, "nixie_iso"):
        yield WIP / ("2026-12-22_" + name) / "card.json"


def groups(*, supply=False):
    choices = CANDIDATES.copy()
    if supply:
        # U13 は clk.U5 の ACT 化と一組。U11 は光入力を直接駆動しない構成に限る。
        choices.update({"ctrl.U13": "SN74LS74AN", "nixie_scan.U11": "CD74HCT240E"})
    original = {c["ref"]: c for c in source()["components"]}
    boards = [json.loads(p.read_bytes()) for p in card_paths()] + [variant()]
    result = defaultdict(list)
    seen = set()
    for board in boards:
        for c in board["components"]:
            logic = c.get("part", "").removesuffix("-ISO")
            if not logic.startswith("74x"):
                continue
            key = board["card"] + "." + c["ref"]
            assert key not in seen
            seen.add(key)
            old = original.get(c["ref"], {}) if board["card"] == "hex_mux" else c
            before = old.get("device", "追加")
            after = choices.get(key, c["device"])
            drive = SOURCES.get(key, "TTLを含む")
            kind = interface(after)
            if "CMOS入力" in kind:
                assert key in SOURCES, key
            state = "比較" if before != after else "維持案"
            if after in ("74F151", "74F175", "74HC541AP"):
                state = "完全型番の確認待ち"
            result[logic].append((key, before, after, drive, kind, state))
    assert choices.keys() <= seen
    return {k: v for k, v in result.items() if len(v) >= 2}


def export(filename, *, supply=False):
    data = groups(supply=supply)
    with open(filename, "x", encoding="utf-8-sig", newline="") as stream:
        out = csv.writer(stream)
        out.writerow(["番号", "位置", "現行/元案", "候補", "入力元", "受け側", "未承認", "候補重複数"])
        for logic, rows in sorted(data.items(), key=lambda x: int(x[0][3:])):
            counts = Counter(r[2] for r in rows)
            for row in rows:
                out.writerow([logic, *row, counts[row[2]] - 1])
            print(logic, len(rows), [n for n in counts if counts[n] > 1])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("filename")
    parser.add_argument("--supply", action="store_true", help="入手性を考慮した比較案を出す")
    args = parser.parse_args()
    export(args.filename, supply=args.supply)
