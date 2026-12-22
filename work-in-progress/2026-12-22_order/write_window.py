"""D120 用の書込み電圧範囲を独立して絞る試験回路。製造不可。"""
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
import sys

import entry_load

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ROOT / "work-in-progress/2026-12-22_power_entry"


def original():
    return json.loads((ENTRY / "card.json").read_bytes())


def parts(card):
    return {c["ref"]: c for c in card["components"]}


def build():
    card = original()
    card.update(card="write_window", title="書込み電源の範囲判定・比較用")
    card["nets"].update(WLO="J10 下限以上", WHI="分岐電源が上限以下",
                        WRAW="PWR と上下限の論理積", WDELAY="初回の許可を遅らせる",
                        WRITE_PWR="WRAW が H かつ WDELAY が基準以上",
                        WS="J10 分圧", WT="J10 直列抵抗", VS="分岐分圧",
                        VT="分岐直列抵抗", VH="上限の基準")
    j = card["extra_connectors"][1]
    assert j["ref"] == "J24" and j["signals"][-1] == "SENSE_R"
    j["signals"].append("WRITE_PWR")
    j["note"] += "。8 番は試験回路 d50_pulse の PWR へ。3 番と短絡しない"
    gate = parts(card)["U5"]
    assert gate["pins"]["8"] == "NC"
    gate["pins"].update({"8":"WRAW", "9":"PWR", "10":"WLO", "11":"WHI"})
    gate["nc"].pop("8")
    pins = "WLO WHI VBULK VS VH VREF WS VREF WDELAY VREF GND GND NC WRITE_PWR"
    card["components"].append(dict(ref="U6", part="LM339", device="LM339AN",
        role="J10 下限と VCC 上限を別々に監視", supply="VBULK",
        pins={str(i): s for i, s in enumerate(pins.split(), 1)},
        nc={"13":"予備出力"}))
    for i, (a, b, ohm) in enumerate([
        ("SENSE_R","WT",10200), ("WT","WS",49.9), ("WS","GND",10000), ("WS","WLO",4700000),
        ("VCC","VT",10700), ("VT","VS",82.5), ("VS","GND",10000),
        ("VREF","VH",1000), ("VH","WHI",1000000),
        ("VCC","WLO",2200), ("VCC","WHI",2200),
        ("WRAW","WRITE_PWR",2200), ("WRAW","WDELAY",10000)], 30):
        card["components"].append(dict(ref=f"R{i}", kind="R", value=f"{ohm} 0.1%",
            role="書込み窓の監視", pins={"1":a, "2":b}))
    card["components"].append(dict(ref="C14", kind="C", value="100n 25V",
        role="U6 電源", pins={"1":"VBULK", "2":"GND"}))
    card["components"].append(dict(ref="C15", kind="C", value="2.2u 16V",
        role="初回の許可を遅らせる", pins={"1":"WDELAY", "2":"GND"}))
    return card


def enable(card, pwr, lower, upper, settled):
    states = {"PWR":pwr, "WLO":lower, "WHI":upper, "GND":0, "VCC":1}
    p = parts(card)["U5"]["pins"]
    assert p["8"] == "WRAW"
    assert parts(card)["U6"]["pins"]["14"] == "WRITE_PWR"
    return int(settled and all(states[p[i]] for i in ("9","10","11")))


def bounds(card):
    # 既存模型の 0〜50 ℃。比較器入力電流は両方向で包絡。抵抗は直列和も同率。
    p = parts(card)
    bias = (400 + 150/2) * 1e-9  # 平均バイアスに入力間の差の半分を加えた包絡
    def r(i, sign):
        return float(p["R"+str(i)]["value"].split()[0]) * (1 + .001625*sign)
    low, high = [], []
    for a,b,c,d,e,f,g,h,z in product((-1, 1), repeat=9):
        ref, offset = 2.5 + .01075*a, .004*b
        out = 0 if z < 0 else 5.25
        v = ref + offset
        low.append(v + (r(30,c)+r(31,c)) * (v/r(32,d)+(v-out)/r(33,e)+f*bias))
        vh = (ref/r(37,g)+out/r(38,e)+h*bias)/(1/r(37,g)+1/r(38,e)) + offset
        high.append(vh + (r(34,c)+r(35,c)) * (vh/r(36,d)+f*bias))
    return (min(low), max(low)), (min(high), max(high))


def simulate(card):
    # 変換器、監視器、負荷は入口案の模型。追加 AND は元の変換器にないので明示。
    m = entry_load.model()
    m.PART = parts(deepcopy(card))
    m.PART["U6"]["pins"]["13"] = "open13"
    gate = m.PART["U5"]["pins"]
    add = "Xwrite " + " ".join(gate[i].lower() for i in ("9","10","11","8","14")) + " AND3"
    add += """
* Unused open collectors: SPICE-only DC paths, not physical connections
Rnc13 open13 0 1G
Rload write_pwr 0 47k
Cout write_pwr 0 50p
Clo wlo 0 50p
Chi whi 0 50p
Bisol vbulk 0 I=3.75/max(V(vbulk),7)
Bdisplay left 0 I=.12*min(1,max(0,V(left))/4)
"""
    measures = m.end("65m", "pwr", "j10", "write_pwr") + [
        ".meas tran raw MAX v(wraw) FROM=0 TO=65m",
        ".meas tran peak MAX v(write_pwr) FROM=0 TO=65m"]
    for target, contact in [(4.99,None), (5.13,None), (5.23,None),
                            (5.13,{"SENSE_R"}), (5.13,{"SENSE_L"}),
                            (5.13,{"VCC"}), (5.13,{"LOOP"})]:
        g = m.run("定常", m.ON+"\n"+add, "66m", measures, contact=contact,
                  wiper=entry_load.entry_wiper(m, target))
        print(target, contact, g)
        if target == 5.13 and not contact:
            assert g["writepwrend"] > 2
        else:
            assert g["peak"] < .8
        if target == 5.23:
            assert g["raw"] > 2
            m.PART["C15"]["value"] = "1.76u 16V"
            fast = m.run("C15 -20%", m.ON+"\n"+add, "66m", measures,
                         wiper=entry_load.entry_wiper(m, target))
            m.PART["C15"]["value"] = "2.2u 16V"
            print("C15 -20%", fast)
            assert fast["raw"] > 2 and fast["peak"] < .8
    g = m.run("投入と遮断", m.OFF+"\n"+add, "110m", [
        ".meas tran je FIND v(j10) WHEN v(write_pwr)=2 RISE=1",
        ".meas tran td WHEN v(write_pwr)=0.8 FALL=1 TD=100m",
        ".meas tran tj WHEN v(j10)=5 FALL=1 TD=100m"])
    print("startup and loss", g)
    assert g["je"] > 5 and g["tj"] > g["td"] > .1


def emit(card, path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_card as gen
    gen.PINSPEC_DIRS.insert(0, ENTRY / "pinspec")
    gen.CARDS = path
    dest = path / card["card"]
    comps, _, warnings = gen.check_card(card)
    print("generator", warnings)
    dest.mkdir(parents=True)
    (dest / "sym-lib-table").write_text(
        '(sym_lib_table (version 7) (lib (name "card")(type "KiCad")'
        '(uri "${KIPRJMOD}/card.generated.kicad_sym")(options "")(descr "test")))\n', encoding="utf8")
    (dest / "write_window.kicad_pro").write_text('{"meta":{"version":3}}\n', encoding="utf8")
    (dest / "card.json").write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf8")
    gen.write_schematic(card["card"], card, comps)


if __name__ == "__main__":
    c = build()
    print("thresholds", bounds(c))
    if len(sys.argv) > 1:
        emit(c, Path(sys.argv[1]).resolve())
    else:
        simulate(c)
