"""比較専用。T0 の中で外部読出しを終えてから IR の上位を更新する。"""
import json
from math import log
from pathlib import Path
import sys

from logic_options import WIP, groups

CTRL_PF, MEM_PF = 150, 300
OHM = 1500
TI = "https://www.ti.com/lit/ds/symlink/"


def original(name):
    return json.loads((WIP.parent / "hw" / "cards" / name / "card.json").read_bytes())


def devices(c):
    return {x["ref"]: x for x in c["components"]}


def build(name):
    c = original(name)
    c.update(card=name+"_trial", status="draft", title=name+" IN turnaround trial")
    c["notes"] = ["IN handoff trial only. No manufacturing release."]
    parts = devices(c)
    for rows in groups(supply=True).values():
        for location, _, mpn, *_ in rows:
            unit, ref = location.split(".")
            if unit == name and parts[ref]["device"] != mpn:
                parts[ref].update(device=mpn, datasheet=TI+mpn[:-1].lower()+".pdf")
    if name == "clk":
        parts["U7"].update(device="SN74AHCT139N", datasheet=TI+"sn74ahct139.pdf")
        return c
    assert name in ("ctrl","pmem")
    def add(ref, part, mpn, nets):
        pins = dict(enumerate(nets,1))
        c["components"].append(dict(ref=ref, part=part, device=mpn, role="IN handoff trial",
            datasheet=TI+mpn[:-1].lower()+".pdf", pins={str(i):v for i,v in pins.items()},
            nc={str(i):"unused" for i,v in pins.items() if v=="NC"}))
    def passive(ref, value, a, b):
        c["components"].append(dict(ref=ref, kind=ref[0], value=value,
            role="IN handoff trial", pins={"1":a,"2":b}))
    c["nets"].update(TURN_RC="delay input", T0_POS="T0 active high")
    if name == "ctrl":
        c["nets"]["READ_PHASE"] = "delayed T0_n for INRD_n only"
        assert parts["U6"]["pins"]["10"] == "T0_n"
        parts["U6"]["pins"]["10"] = "READ_PHASE"
        add("U14","74x14","SN74HCT14N",
            "T0_n T0_POS TURN_RC READ_PHASE GND NC GND NC GND NC GND NC GND VCC".split())
        passive("R5",f"{OHM} 1%","T0_POS","TURN_RC")
        passive("C15",f"{CTRL_PF}p 5%","TURN_RC","GND")
        passive("C16","100n","VCC","GND")
    else:
        c["nets"].update(T0_BUF="T0_n buffered", IR_OPEN="high while latch is transparent")
        add("U15","74x14","CD74HCT14E",
            "T0_n T0_POS T0_POS T0_BUF TURN_RC IR_OPEN GND NC GND NC GND NC GND VCC".split())
        passive("R12",f"{OHM} 1%","T0_BUF","TURN_RC")
        passive("C19",f"{MEM_PF}p 5%","TURN_RC","GND")
        passive("C20","100n","VCC","GND")
        passive("C21","100n","VCC","GND")
        signals = [f"HOLD{i}" for i in range(8,16)]
        data = [f"PD{i}" for i in range(8,16)]
        for i, wire in enumerate(signals):
            pin = next(k for k,v in parts["U4"]["pins"].items() if v == data[i])
            assert parts["U4"]["pins"][pin] == data[i]
            parts["U4"]["pins"][pin] = wire
            c["nets"][wire] = "latched "+data[i]
        add("U16","74x573","SN74HCT573N",["GND",*data,"GND","IR_OPEN",*signals[::-1],"VCC"])
    assert len(devices(c)) == len(c["components"])
    return c


def trace(old, new, **conditions):
    # 最遅の解放と最早の再駆動を比較する。時刻は各切替内での相対値。
    # 全ポートに同じ応答の機器を仮定。区間が重なれば潜在競合として扱う。
    m = margins(**conditions)
    before, after = old >> 4 == 14, new >> 4 == 14
    state = [old, before, not before]
    yield tuple(state)
    edges = [(0,1,False), (m["RSEL"],0,new), (m["RSEL"],2,not after)]
    for _, index, value in sorted(edges):
        state[index] = value
        if index:
            yield tuple(state)
    if after and not before and m["enter"] <= 0:
        yield new, True, True
    yield new, after, not after


def margins(ctrl_pf=CTRL_PF, mem_pf=MEM_PF, phase=2500, skew=20, pd_ready=180):
    # ns。Vt、初期値、到達値は端点の包絡を仮定。ゲートの最小遅延には頼らない。
    def tau(c, high):
        return OHM * (1.01*(c*1.05+20) if high else .99*c*.95) / 1000
    rise_min = log((5.26-.36)/(5.26-1.2))
    rise_max = log(3.80/(3.80-2.1))
    fall_min = log(3.80/1.4)
    fall_max = log((5.26-.34)/(.5-.34))
    rd_min = tau(ctrl_pf,False)*rise_min
    rd_max = tau(ctrl_pf,True)*rise_max + 2*40
    open_min = tau(mem_pf,False)*fall_min
    open_max = tau(mem_pf,True)*fall_max + 3*48
    phase_diff = 10.5 - 1   # AHCT139
    # PD が遅いときは LE 開放後の D→Q。U1 154、U5 AS00、RSEL 257 の遅い側。
    ir_slack = phase - phase_diff - max(open_max, pd_ready) - 44 - 8.7 - skew
    return {
        "ACK":rd_min + 3 + 2.7 + 2 - 5.8 - phase_diff - skew,
        "RSEL":open_min - (rd_max + 11 + 8 + 13) - skew,
        "fetch":ir_slack - 45,
        "enter":ir_slack - 44 - 4.5 - 15,
        "setup":phase - phase_diff - pd_ready - 13 - skew,
        "ctrl reset":3*phase - phase_diff - 40 - tau(ctrl_pf,True)*log(5.26/.02) - skew,
        "mem reset":3*phase - phase_diff - 2*48 - tau(mem_pf,True)*log(3.84/.04) - skew,
        "LE width":phase - phase_diff - open_max - 25 - skew,
        "close":3*phase - phase_diff - (tau(mem_pf,True)*rise_max + 3*48) - 5 - skew,
        "read start":phase - (tau(ctrl_pf,True)*fall_max + 2*40) - 8 - 27.5 - skew,
    }


def emit(path):
    sys.path.insert(0,str(WIP.parent/"scripts"))
    import gen_card as gen
    gen.CARDS = path
    for name in ("clk","ctrl","pmem"):
        c = build(name)
        comps, _, warnings = gen.check_card(c)
        print(name, warnings[:3])
        dest = path/c["card"]
        dest.mkdir(parents=True)
        (dest/"card.json").write_text(json.dumps(c,ensure_ascii=False,indent=1),encoding="utf8")
        (dest/"sym-lib-table").write_text(
            '(sym_lib_table (version 7) (lib (name "card")(type "KiCad")'
            '(uri "${KIPRJMOD}/card.generated.kicad_sym")(options "")(descr "trial")))\n',
            encoding="utf8")
        (dest/(c["card"]+".kicad_pro")).write_text('{"meta":{"version":3}}\n',encoding="utf8")
        gen.write_schematic(c["card"],c,comps)


if __name__ == "__main__":
    print(margins())
    if len(sys.argv) == 2:
        emit(Path(sys.argv[1]).resolve())
