"""D119・123・124。一次側の 240 を走査基板へ移す配線比較。高圧通電不可。"""
from collections import Counter
from itertools import product
import json
from pathlib import Path

import boost

ROOT = Path(__file__).resolve().parents[2]


def connectors(c):
    return {j["ref"]: j.get("signals") for j in [c["connector"], *c["extra_connectors"]]}


def endpoints(parts):
    return Counter((c["ref"], i, net) for c in parts for i, net in c["pins"].items() if net != "NC")


def check():
    iso = json.loads(boost.ISO.read_bytes())
    scan = json.loads((boost.ISO.parent.parent / "2026-12-22_panel/cards/nixie_scan/card.json").read_bytes())
    cathode = json.loads((ROOT / "hw/cards/nixie_141/card.json").read_bytes())
    boost.check_boundary(iso)
    a, b, k = map(connectors, (scan, iso, cathode))
    assert a["J3"] == b["J5"] and a["J4"] == b["J1"]
    rename = {"VCC":"V5S", "GND":"GNDS", **{f"BCD{i}":f"BCDS{i}" for i in range(4)}}
    assert b["J3"] == [rename[n] for n in k["J1"]] and b["J2"] == k["J2"]

    # 異なる領域間の同極数の誤配線を抽出。物理的に嵌合できるかは未判定。
    secondary = ["J2","J3","J4","J6"]
    same = [(p,s) for p,s in product(("J1","J5","J7"), secondary) if len(b[p]) == len(b[s])]
    assert same == [("J1","J2"),("J5","J3"),("J7","J6")]
    # 陰極カードの全ネットを同じ危険側にまとめ、誤結線を 1 本ずつ注入。
    cathode_group = dict(ref="CATHODE", pins=dict(enumerate(b["J2"]+b["J3"])))
    joined = dict(iso, components=iso["components"]+[cathode_group])
    boost.check_boundary(joined)
    faults = 0
    for p,s in same:
        for dest in (b[s], b[s][::-1]):
            for x,y in zip(b[p], dest):
                short = dict(ref="FAULT", pins={1:x, 2:y})
                try:
                    boost.check_boundary(dict(joined, components=joined["components"]+[short]))
                except AssertionError:
                    faults += 1
                else:
                    raise AssertionError((p,s,x,y))
    assert faults == 36
    assert (b["J7"][1],b["J6"][1]) == ("GND","GNDS")
    print("check connector codes", same)

    # 既存の 13 光入力を保持。VCC は直列抵抗の上流だけ、SEC_OK_n は走査側で引き上げる。
    move = {"U20","U21","C20","C21","C22", *(f"R{i}" for i in range(31,41))}
    left = scan["components"] + [c for c in iso["components"] if c["ref"] in move]
    right = [c for c in iso["components"] if c["ref"] not in move]
    assert len(left) == len(scan["components"]) + len(move)
    assert len({c["ref"] for c in left}) == len(left)
    assert endpoints(left)+endpoints(right) == endpoints(scan["components"])+endpoints(iso["components"])
    link = [*(f"LK{i}" for i in range(1,10)), *(f"LKB{i}" for i in range(4)),
            "VCC","GND","SEC_OK_n"]
    nets = lambda parts: {n for r,i,n in endpoints(parts)}
    assert nets(left) & nets(right) == set(link)
    assert all(len(b[s]) != len(link) for s in secondary)
    assert {c["ref"] for c in right if "VCC" in c["pins"].values()} == {
        *(f"R{i}" for i in range(21,30)), *(f"R{i}" for i in range(41,45))}
    assert not (set(a["J4"][:-1]) | set(a["J3"][:4])) & nets(right)
    for c in left:
        if c["ref"] in {"U20","U21"}:
            assert [c["pins"][i] for i in ("1","19","20")] == ["SEC_OK_n","SEC_OK_n","VCC"]
    print("logical link only", link, "component pins", (endpoints(left)+endpoints(right)).total())

    p = {c["ref"]: c for c in iso["components"]}
    for i in range(8):
        assert p[f"R{11+i}"]["value"] == "15k" and p[f"R{21+i}"]["value"] == "200"
    tube = (178*1.03 - 135)/(15000*.95)
    drive = (4.75-1.4-.5)/(200*1.05)*.2
    r_min = (5.25-1)/(.024*.95)
    r_max = (4.75-1.4-.5)*.2/(tube*1.05)
    assert drive < tube and r_min > r_max
    print("mA and ohm", drive*1000, tube*1000, r_min, r_max)


if __name__ == "__main__":
    check()
