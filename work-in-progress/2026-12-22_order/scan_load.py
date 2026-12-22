"""Q53/Q54。低圧の試験負荷のみ出力する。高圧の試作図は発行しない。"""
import copy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
PANEL = Path(__file__).resolve().parent.parent / "2026-12-22_panel/cards"
sys.path.insert(0, str(ROOT / "scripts"))
import gen_card
import wire_sheet


def read(name):
    base = ROOT/"hw/cards" if name=="nixie_141" else PANEL
    return json.loads((base/name/"card.json").read_text(encoding="utf-8"))


def connectors(c):
    return {j["ref"]:j.get("signals") for j in gen_card.connectors(c)}


def pins(c):
    return {x["ref"]:x["pins"] for x in c["components"]}


def check():
    scan, tube, digit = map(read, ("nixie_scan","nixie_anode","nixie_141"))
    s, a, k = map(connectors, (scan,tube,digit))
    assert s["J4"]==a["J1"]==[f"AN{i}" for i in range(1,9)]+["DP_LED","GND"]
    assert s["J3"]==k["J1"]==["BCD0","BCD1","BCD2","BCD3","GND","VCC"]
    assert a["J2"]==k["J2"] and a["J4"]==["HV","NC","GND"]
    p = pins(tube)
    assert a["J1"][9]==a["J4"][2]==p["U9"]["2"]==p["U9"]["3"]==p["R2"]["2"]=="GND"
    print("BLOCK: anode J1.10 = J4.3 = U9.2 = U9.3 = R2.2, scan J3 passes 6 lines to 141")

    # 絶縁素子と独立二次電源が理想的な場合に必要なネットの分割。機能ピンの境界だけを調べる。
    trial = copy.deepcopy(tube)
    connectors(trial)["J4"][2] = "ISO_RET"
    for ref, pin in (("U9","3"),("R2","2")):
        pins(trial)[ref][pin] = "ISO_RET"
    lo, hi = set(a["J1"]), set(a["J2"]) | {"HV","ISO_RET"}
    for i in range(1,10):
        op = pins(trial)[f"U{i}"]
        lo.update([op["1"],op["2"]])
        hi.update([op["3"],op["4"]])
    for ref, ends in pins(trial).items():
        if ref.startswith("R"):
            hi.update(ends.values())
    for ref, signals in connectors(trial).items():
        if ref!="J1":
            hi.update(set(signals)-{"NC"})
    # BCD 4 本は絶縁境界、VCC は二次側 5 V、GND は二次側戻りに限定。
    logic = lo | set(s["J3"])
    isolated = ["ISO_"+n for n in k["J1"][:4]] + ["ISO_RET","ISO_5V"]
    assert not logic & (hi | set(isolated))
    for i, direct in enumerate(s["J3"]):
        bypass = isolated.copy()
        bypass[i] = direct
        assert logic & (hi | set(bypass)) == {direct}
    print("proposed partition only: disjoint names; 6/6 direct bypasses detected; physical isolation untested")
    for i, sig in enumerate(s["J4"][:-1]):
        r = next(x for x in scan["components"] if x["ref"]==("R3" if i==8 else f"R{11+i}"))
        assert r["pins"] == {"1":"DP_SEL" if i==8 else f"DIG{i}","2":sig}
        assert r["value"] == ("1k" if i==8 else "120")
        series = 1000 if i==8 else 120
        worst = 5250/(0.95*(4700+series))
        assert worst < (2.6 if i==8 else 3)
    return s["J4"]


def mock(dest, signals):
    if dest==ROOT or ROOT in dest.parents:
        raise ValueError("リポジトリ外に出力する")
    data = dict(card="scan_load", title="5 V ONLY - RESISTIVE LOAD", roles=[], status="draft",
                nets={n:"走査出力の抵抗負荷" for n in signals[:-1]},
                connector=dict(ref="J1",signals=signals,note="低圧 scan J4 専用、HV 接続禁止"),
                components=[dict(ref=f"R{i}",kind="R",value="4.7k 5%",role="試験用負荷",
                                 pins={"1":n,"2":"GND"}) for i,n in enumerate(signals[:-1],1)])
    wire_sheet.LAYOUT["scan_load"] = ("A4",(21,19),[],{f"R{i}":(72,5+i*5) for i in range(1,10)})
    comps,nets,warnings=gen_card.check_card(data)
    if warnings:
        raise ValueError(warnings)
    dest.mkdir(parents=True,exist_ok=False)
    (dest/"card.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    gen_card.write_schematic("scan_load",data,comps,wiring=dest)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("-O 不可")
    signals = check()
    if len(sys.argv)>1:
        mock(Path(sys.argv[1]).resolve(),signals)
