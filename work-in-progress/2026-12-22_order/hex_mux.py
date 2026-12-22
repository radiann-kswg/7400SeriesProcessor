"""D115 比較用。hex_view2 の J1/J2 と表示側を保ち、HD の駆動元を各 1 出力にする。"""
import json
from pathlib import Path
import sys

WIP = Path(__file__).resolve().parent.parent
SRC = WIP / "2026-12-22_hex_view2/card.json"
# データまたは選択から出力までの最大値、後段 574 のセットアップ、保持（ns）
MUX = [
    ("U13", "74x157", "SN74AHCT157N", 12, 25, 5),
    ("U14", "74x157", "CD74HCT157E", 36, 25, 5),
    ("U16", "74x257", "SN74HCT257N", 38, 3.5, 1.5),
    ("U17", "74x257", "CD74HCT257E", 48, 3.5, 1.5),
]
CLOCK_MAX = 2 * 31  # U9 TC74HC14AP の 2 段。最小は未規定なので 0 と置く。


def setup():
    return max(25, max(delay + su for _, _, _, delay, su, _ in MUX))


def hold():
    return CLOCK_MAX + max(m[-1] for m in MUX)


def width():
    return CLOCK_MAX + 25  # U10 SN74HCT273N が要求する H/L 各 25 ns


def source():
    return json.loads(SRC.read_text(encoding="utf8"))


def variant():
    c = source()
    c["card"], c["title"] = "hex_mux", "16 進表示　入力選択後に保持（比較用・製造不可）"
    c["notes"].append("端子割付の比較用。型番とタイミングは審査中。")
    for key in ("WRSEL", "RDSEL"):
        del c["nets"][key]
    c["nets"]["MX0..15"] = "WR=L なら PD、H なら LD。SHOW_B で取り込む"
    parts = c["components"]
    by = {x["ref"]: x for x in parts}
    parts.remove(by["U13"])
    parts.remove(by["U14"])
    for ref, device in {"U2":"TC74HC240AP", "U3":"SN74AC240N", "U9":"TC74HC14AP",
                        "U10":"SN74HCT273N", "U11":"SN74HC574N", "U12":"SN74AHCT574N",
                        "U15":"SN74AHCT74N"}.items():
        by[ref]["device"] = device
    u = by["U15"]
    u["role"] = "最初の表示まで消灯。第 1 FF は固定"
    u["pins"].update({"1":"VCC", "2":"GND", "3":"GND", "5":"NC", "6":"NC"})
    u["nc"].update({"5":"未使用", "6":"未使用"})
    for i, ref in enumerate(("U11", "U12")):
        by[ref]["role"] = ("下位", "上位")[i] + " 8 ビットの保持"
        p = by[ref]["pins"]
        p["1"] = "GND"
        for j in range(8):
            p[str(2+j)] = f"MX{i*8+j}"
    for g, (ref, part, device, *_) in enumerate(MUX):
        pins = {"1":"WR", "8":"GND", "15":"GND", "16":"VCC"}
        for j, first in enumerate((2, 5, 11, 14)):
            step = 1 if first < 8 else -1
            for k, bus in enumerate(("PD", "LD", "MX")):
                pins[str(first + k*step)] = bus + str(g*4+j)
        parts.append(dict(ref=ref, part=part, device=device, role="表示語を選択", pins=pins))
    for i in (16, 17):
        parts.append(dict(ref=f"C{i+2}", kind="C", value="0.1u", role=f"U{i} の電源",
                          pins={"1":"VCC", "2":"GND"}))
    return c


def emit(out):
    sys.path.insert(0, str(WIP.parent / "scripts"))
    import gen_card as gen
    gen.PINSPEC_DIRS.append(WIP / "2026-12-22_panel/pinspec")
    c = variant()
    comps, nets, warnings = gen.check_card(c)
    print(len(comps), len(nets), len(warnings), warnings[:2])
    gen.CARDS = out
    dest = out / c["card"]
    dest.mkdir(parents=True)
    (dest / "card.json").write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf8")
    print(gen.write_schematic(c["card"], c, comps))


if __name__ == "__main__":
    print("SHOW setup, hold, high/low (ns):", setup(), hold(), width())
    if len(sys.argv) == 2:
        emit(Path(sys.argv[1]).resolve())
