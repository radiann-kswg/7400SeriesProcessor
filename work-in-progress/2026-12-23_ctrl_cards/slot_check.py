"""カードの支柱の穴が、母板のスロットの穴と重なるかを確かめる。python3 slot_check.py <母板.kicad_pcb> <スロットの J> <カード.kicad_pcb>
どちらも J1 の 1 番を原点にして比べる。0.01 mm より違えば終了コード 1。"""
import re, sys


def holes(path, conn, pre):
    d = {}
    for b in re.findall(r"\n\t\(footprint .*?\n\t\)", open(path, encoding="utf-8").read(), re.S):
        d[re.search(r'"Reference" "([^"]+)"', b)[1]] = [float(v) for v in re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)", b).groups()]
    x, y = d[conn]
    return [(d[f"{pre}H{i}"][0] - x, d[f"{pre}H{i}"][1] - y) for i in range(1, 5)]


main, slot, card = sys.argv[1:4]
diff = max(abs(a - b) for p, q in zip(holes(main, slot, slot), holes(card, "J1", "")) for a, b in zip(p, q))
print(f"{slot}: 支柱 4 本の位置の差 最大 {diff:.3f} mm")
sys.exit(diff > 0.01)
