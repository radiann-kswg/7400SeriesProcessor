"""fixture.py の生成図を KiCad XML 出力と照合。acc は接点とカードを組み合わせる。"""
from itertools import product
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from fixture import build, CONFIG, ROOT
sys.path.insert(0,str(ROOT))
from sim.netlist import Card


def compare(name, folder):
    data = build(name)
    expected = {(c["ref"],p):v for c in data["components"] for p,v in c["pins"].items()}
    for j in [data["connector"], *data["extra_connectors"]]:
        expected.update({(j["ref"],str(i)):s for i,s in enumerate(j["signals"],1)})
    actual = {}
    for net in ET.parse(folder/(data["card"]+".xml")).iter("net"):
        label = net.get("name").lstrip("/")
        if label.startswith("unconnected-"):
            assert len(net.findall("node")) == 1
            label = "NC"
        for n in net.findall("node"):
            key = n.get("ref"),n.get("pin")
            assert key not in actual
            actual[key] = label
    assert actual == expected, (name, set(expected.items()) ^ set(actual.items()))
    print(name,len(expected))
    return len(expected)


def acc():
    parts = {x["ref"]:x["pins"] for x in build("acc")["components"]}
    assert parts["S1"] == {"1":"GND","2":"CLR_n","3":"SET_n"}
    for i in range(8):
        assert list(parts[f"R{i+1}"].values()) == ["VCC",f"R{i}"]
        assert list(parts[f"SW{i+1}"].values()) == [f"R{i}","GND"]
    p = parts["U1"]
    def edge(nc, no, old):
        if nc and no:
            raise ValueError("同時接触は禁止")
        v = {"CLR_n":1-nc, "SET_n":1-no, "ACK":old, "QB":1-old}
        for _ in range(3):
            for a,b,y in (("1","2","3"),("4","5","6")):
                v[p[y]] = 1 - (v[p[a]] & v[p[b]])
        assert v["QB"] == 1-v["ACK"]
        return v["ACK"]
    for old,nc,no in product(range(2),repeat=3):
        if nc and no:
            continue
        assert edge(nc,no,old) == (0 if nc else 1 if no else old)
    # 押す側と戻る側の接点が各 0〜7 回再開放。反対側まで跳ね返る故障は対象外。
    for pushes,releases in product(range(8),repeat=2):
        q = [edge(1,0,1)]
        for nc,no in [(0,0)]+[(0,1),(0,0)]*pushes+[(0,1),(0,0)]+[(1,0),(0,0)]*releases+[(1,0)]:
            q.append(edge(nc,no,q[-1]))
        assert q[-1]==0 and sum(a<b for a,b in zip(q,q[1:]))==1
    dut = Card("acc")
    for x in range(256):
        for ack,r in [(0,x),(1,x),(1,x^255),(0,x^255)]:
            out = dut.eval({"ACK":ack,**{f"R{i}":(r>>i)&1 for i in range(8)}})
            if ack or r!=x:
                assert sum(out[f"A{i}"]<<i for i in range(8))==x


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("-O 不可")
    acc()
    print("pins",sum(compare(name,Path(sys.argv[1])) for name in CONFIG))
