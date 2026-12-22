"""D120。第2案の調整基準と運転中の基準を分けて比較。単位は V、Ω、A。"""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json

import entry_load

SRC = Path(__file__).resolve().parents[1]/"2026-12-22_power_entry2"
TRIAL = dict(setting=5.141, bottom=11800)


def trim(r4):
    # 第2案の式と初期±2%。RV1 有効上端 8k、接触 3 Ω は仮置き。
    def value(side, tap):
        return (.591 + 1182/(274*(1+.001*side)) + 1182/(r4*(1+.01*side)+tap))*(1-.02*side)
    return value(-1,8000), value(1,3), value(-1,0)


def budget(setting, bottom, ripple=.055, ground=.002):
    card = json.loads((SRC/"card.json").read_bytes())
    part = {c["ref"]: c for c in card["components"]}
    assert [part["R"+str(i)]["value"].split()[0] for i in range(12,15)] == ["100","10.2k","150k"]
    assert part["U2"]["pins"]["8"] == "REF5" and part["U2"]["pins"]["9"] == "VRI"
    assert card["extra_connectors"][1]["signals"][7] == "REF5"
    # REF5 相対調整。初期偏差は共通、環境等による変化は調整時・運転時で逆符号も許す。
    delta = 5 * (5*25 + 10 + 60 + 20*3.2)*1e-6
    swing = ripple/2
    results = []
    for sign in (-1,1):
        ref = 5 + sign*.0025
        aim = setting + sign*.0025
        low = (aim-delta-.002)*.986
        high = (aim+delta+.002)*1.014
        def trip(v, fbv, factor):
            top = 100*(1+factor*.0125)
            base = bottom*(1-factor*.0125)
            fb = 150000*(1-factor*.0125)
            return v + top*(v/base + (v-fbv)/fb - (.475e-6 if factor < 0 else 0))
        fall = trip(ref-delta-.004,5.25,-1)
        rise = trip(ref+delta+.004,0,1)
        results.append(dict(peak=5.25-high-swing, write=fall-swing-ground-5,
                            start=low-.010-rise, left=low-.120-swing-4.882-ground))
    return {k:min(r[k] for r in results) for k in results[0]}


def simulate():
    spec = spec_from_file_location("entry2", SRC/"check_power.py")
    e = module_from_spec(spec)
    try:
        spec.loader.exec_module(e)
    except SystemExit as end:
        if end.code != 0:
            raise
    for setting, bottom, r4 in [(5.147,10200,3600),(5.141,11800,3300)]:
        e.PART["R4"]["value"] = str(r4)+" 1%"
        e.PART["R13"]["value"] = str(bottom)+" 1%"
        load = "\nBiso vbulk 0 I=3.75/max(V(vbulk),7)\nBled left 0 I=.12*min(1,max(0,V(left))/4)\n"
        def run(target):
            return e.run("J10",e.ON + load,"40m",
                         e.end("39m","j10","left","pwr","ref5"), wiper=entry_load.entry_wiper(e,target))
        normal, low = run(setting), run(4.99)
        original = e.MODEL
        e.MODEL = original.replace("Bv o 0 V=min(5,", "Bv o 0 V=min(4.9,")
        fault = run(4.99)
        e.MODEL = original
        print("trial",setting, bottom,trim(r4),normal, low, fault)
        assert normal["pwrend"] > 2 and normal["j10end"] >= 5 and normal["leftend"] >= 4.75
        assert low["pwrend"] < .8 and low["j10end"] < 5
        assert fault["pwrend"] > 2 and fault["j10end"] < 5


if __name__ == "__main__":
    for s, b in [(5.147,10200),tuple(TRIAL.values())]:
        print(s,b,budget(s,b))
    simulate()
