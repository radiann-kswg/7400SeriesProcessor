"""設計検討用。版 A の定義と bridge.csv から 3 枚の回路図を別々に生成。"""
import json
import shutil
import sys
from pathlib import Path

from t2 import FILES, SERVICE, expected, g


def generate(root):
    root.mkdir()
    pins = expected()
    data = g.load_card("main")
    for side, name in FILES.items():
        conns = []
        for (s, ref), nets in pins.items():
            if side == s:
                nc = {str(i): "試作で未接続" for i, v in enumerate(nets, 1) if v == "NC"}
                orig = next((j for j in g.connectors(data) if j["ref"] == ref), None)
                conns.append(orig or dict(ref=ref+"1" if s == "B" else ref, signals=nets, nc=nc, value="D93 trial"))
        board = dict(data, connector=conns[0], extra_connectors=conns[1:], card=name,
                     notes=["D93 案・発注不可"], status="draft D93")
        board["nets"] = {**data["nets"], **dict.fromkeys(SERVICE, "保守用・場所だけ確保")}
        used = {n for c in conns for n in c["signals"]}
        board["nets"] = {n: d for n, d in board["nets"].items() if n in used}
        board["net_groups"] = {}
        comps, _, warnings = g.check_card(board)
        print(name, warnings)
        dest = root / name
        dest.mkdir()
        (dest / "snapshot.json").write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf8")
        shutil.copyfile(g.ROOT / "hw/cards/main/sym-lib-table", dest / "sym-lib-table")
        pro = dest / (name + ".kicad_pro")
        pro.write_text(json.dumps({"meta":{"filename": pro.name, "version":3}}))
        previous = g.CARDS
        try:
            g.CARDS = root
            g.write_schematic(name, board, comps)
        finally:
            g.CARDS = previous


if __name__ == "__main__":
    generate(Path(sys.argv[1]).resolve())
