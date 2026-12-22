"""D123・D124。桁負荷と絶縁の机上比較のみ。"""
from itertools import product
import json

import boost


def standard():
    card = json.loads(boost.ISO.read_bytes())
    boost.check_boundary(card)
    p = {c["ref"]:c for c in card["components"]}
    assert p["PS1"]["device"] == "THM 3-1212"
    pins = p["PS1"]["pins"]
    # THM 3 p.6 standard single output（底面図）。オプション品は対象外。
    return {i:pins[k] for i,k in [(1,"1"),(23,"2"),(24,"2"),(12,"4"),(13,"3")]}


def current(led, t, tube, u, ctr=.20):
    low = (4.75-1.4-.5)*1000/(led*(1+t))
    demand = (178*1.03-135)*1000/(tube*(1-u))
    return dict(short=5250/(led*(1-t)), low=low, need=demand, ratio=demand/low,
                margin=low*ctr-demand, nominal=(178-145-2.8)*1000/tube)


def open_bcd():
    card = json.loads(boost.ISO.read_bytes())
    p = {c["ref"]:c for c in card["components"]}
    for b in range(4):
        pin = str(18-2*b)
        assert p["U21"]["pins"][pin] == p[f"U{10+b}"]["pins"]["2"] == f"LKB{b}"
        a, y = [(1,2),(3,4),(5,6),(9,8)][b]
        assert p[f"U{10+b}"]["pins"]["4"] == p["U15"]["pins"][str(a)] == f"BC{b}_n"
        assert set(p[f"R{45+b}"]["pins"].values()) == {"V5S",f"BC{b}_n"}
        assert p["U15"]["pins"][str(y)] == f"BCDS{b}"
    bins = [0]*4
    for _,word,b in product(range(8),range(16),range(4)):
        got = word & ~(1<<b)   # 光入力開放 → 二次側プルアップ → 反転
        bins[0 if got==word else 1 if word<10 else 2 if got<10 else 3] += 1
    return sum(bins),*bins


def parity():
    # 比較用。受信確定後の BCD と独立した奇数パリティだけを使う。
    # 実装には絶縁経路と、二次側で桁を止める手段が別途必要。
    def accept(code):
        return (code & 15) < 10 and code.bit_count()%2 == 1
    normal = opened = changed = 0
    for _, data in product(range(8),range(16)):
        code = data | (1-data.bit_count()%2)<<4
        assert accept(code) == (data < 10)
        normal += 1
        for bit in range(5):
            got = code & ~(1<<bit)
            opened += 1
            if got != code:
                changed += 1
                assert not accept(got)
    # 2 本の同時開放は取り逃す。
    assert accept(0b11001) and accept(0b10000)
    return normal,opened,changed


if __name__ == "__main__":
    print(standard(),open_bcd(),parity())
    for values in [(200,.05,15000,.05),(200,.05,20000,.05),(226,.01,22000,.01)]:
        print(values,current(*values))
