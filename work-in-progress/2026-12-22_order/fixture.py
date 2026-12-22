"""Q52 専用試験アダプタ 7 種の検討図。引数は新しい作業先。"""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import gen_card
import wire_sheet

# 制御パルス、治具から与える静的な入力、観測出力。io は reg8_574 と一緒に使う。
def bus(name, size=8, start=0):
    return [name+str(i) for i in range(start, start+size)]


CONFIG = {
    "acc": ("ACK", bus("R"), bus("A")),
    "mul": (None, bus("A",4)+bus("B",4), bus("P")),
    "ram": ("WR_n", bus("IR",4)+bus("A"), bus("DO")),
    "alu8": (None, bus("A")+bus("B")+bus("IR",4,8)+["M","CN_n"], bus("F")+["COUT_n"]),
    "rsel": (None, bus("F")+bus("P")+["SEL_MUL","IN"], bus("R")+["ZERO_n"]),
    "bsel": (None, bus("IR")+bus("DO")+["IR12"], bus("B")),
    "io": ("OSTB_n", bus("IR",4,8)+bus("A")+["INRD_n"], bus("R")),
}


def build(name):
    pulse, controls, probe = CONFIG[name]
    source = gen_card.load_card(name)
    assert source["status"] == "reviewed"
    socket = source["connector"]["signals"].copy()
    # io J1 の EXTC は後段なし。治具にも観測端子にも出さない。
    nc = {str(i): "後段なし、駆動禁止" for i, s in enumerate(socket, 1) if s.startswith("EXTC")}
    assert set(nc) == ({"49","51","53"} if name=="io" else set())
    for pin in nc:
        socket[int(pin)-1] = "NC"
    assert set(socket)-{"VCC","GND","NC"} == set(controls+probe+([pulse] if pulse else []))
    parts = []
    layout = {"J2": (104, 23), "J3": (192, 68)}
    purposes = {s: "入力、閉で L" for s in controls} | {s: "観測専用" for s in probe}

    def passive(ref, kind, value, nets, pos, role):
        parts.append(dict(ref=ref, kind=kind, value=value, role=role,
                          pins={str(i): sig for i, sig in enumerate(nets, 1)}))
        layout[ref] = pos

    for i, s in enumerate(controls, 1):
        y = 14+5*(i-1)
        passive(f"R{i}", "R", "2.2k 5%", ["VCC",s], (19,y), "入力を H に保持")
        passive(f"SW{i}", "SW", s, [s,"GND"], (58,y), "入力を L にする")
    chips = []
    if pulse:
        # 1 回路 2 接点の非短絡形。NC 側で Q=0、NO 側で Q=1。両開なら保持。
        q, nq = ("ACK","QB") if name=="acc" else ("Q",pulse)
        purposes.update({q:"押下 H",nq:"押下 L","SET_n":"押下接点","CLR_n":"休止接点"})
        pins = ["SET_n",nq,q,"CLR_n",q,nq,"GND","NC","GND","GND","NC","GND","GND","VCC"]
        parts.append(dict(ref="U1",part="74x132",device="CD74HCT132E",role="接点の状態を保持",
                          pins={str(i):s for i,s in enumerate(pins,1)},nc={"8":"未使用","11":"未使用"}))
        chips.append((150,37))
        passive("S1", "SPDT", "BBM", ["GND","CLR_n","SET_n"], (192,30), "非短絡、ばね復帰")
        for i, s in enumerate(["CLR_n","SET_n"]):
            passive(f"R{31+i}", "R", "4.7k 5%", ["VCC",s], (192,12+6*i), "接点開放時 H")
        passive("C1", "C", "0.1u", ["VCC","GND"], (150,58), "U1 直近")
    passive("C2", "CP", "47u 16V", ["VCC","GND"], (60,130), "治具入口")
    key = "bench_"+name
    wire_sheet.LAYOUT[key] = ("A2",(20,130),chips,layout)
    return dict(card=key, title=f"{name} 5V BENCH DRAFT", roles=[], status="draft", nets=purposes,
                connector=dict(ref="J1", signals=["VCC","GND"], note="保護付き 5 V 電源"),
                extra_connectors=[dict(ref="J2",signals=socket,nc=nc,note=name+" J1 と同番"),
                                  dict(ref="J3",signals=probe+["GND"],note="高インピーダンス観測")],
                pass_through=probe, components=parts)


def generate(root):
    if not __debug__ or root == ROOT or ROOT in root.parents:
        raise ValueError("検査を有効にし、リポジトリ外の新しい出力先を指定する")
    root.mkdir(parents=True,exist_ok=False)
    gen_card.MULTIPIN["SPDT"] = ("COM","NC","NO")
    for name in CONFIG:
        data = build(name)
        k = data["card"]
        comps,nets,warnings = gen_card.check_card(data)
        if warnings:
            raise ValueError(k,warnings)
        out = root/k
        out.mkdir()
        (out/"card.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        gen_card.write_schematic(k,data,comps,wiring=out)
        print(k,len(nets),"nets")


if __name__ == "__main__":
    generate(Path(sys.argv[1]).resolve())
