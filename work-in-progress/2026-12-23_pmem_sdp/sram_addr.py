"""SRAM の案で、番地の切替（pmem の U1・U2、74x157）の足 1 本が外れたとき、読み直しの比較だけで気づけるか（論理だけの模型。審査前、採用していない）。

    python3 -B sram_addr.py

SRAM の案の番地の経路は配線していない。ここで置いた形は 2026-12-22_order/aux_guard.md「どこをつなぎ替えるか」のもの:
保持した番地（3 回の照合を通ったもの）→ U1・U2 の A 入力（LA の代わり）→ PA → SRAM。書いた後に同じ経路で読み直し、語 16 bit だけを保持した語と比べる。
足の番号と PA の並びは hw/cards/pmem/card.json から取る。時間・遅れ・レベル・SRAM の足そのものの断線は見ていない。
"""
import json
from collections import Counter
from pathlib import Path

ICS = {c["ref"]: c["pins"] for c in json.loads((Path(__file__).resolve().parents[2] / "hw/cards/pmem/card.json").read_text(encoding="utf-8"))["components"] if c["ref"] in ("U1", "U2")}
SETS = ((2, 3, 4), (5, 6, 7), (11, 10, 9), (14, 13, 12))                    # 74x157 の A・B・Y


def pa(addr, pc, cut=None):
    """cut = (IC, 足, 値)。RUN = L（停止中）、G_n は GND。"""
    v = {"RUN": 0, "GND": 0} | {f"LA{i}": addr >> i & 1 for i in range(8)} | {f"PC{i}": pc >> i & 1 for i in range(8)}; out = 0
    for r, pin in ICS.items():
        g = lambda k: cut[2] if cut and cut[:2] == (r, k) else v[pin[str(k)]]
        for a, b, y in SETS: out |= (0 if g(15) else g(b) if g(1) else g(a)) << int(pin[str(y)][2:])
    return out


def main():
    assert all(pa(a, 255 - a) == a for a in range(256))
    cuts = [(r, k, x) for r in ICS for k in (1, 15, *(s[i] for s in SETS for i in (0, 1))) for x in (0, 1)]; res = {}; pins = {}
    for cut in cuts:
        for a in range(256):
            for pc in (0, a, 255 - a, a ^ 1):
                w = pa(a, pc, cut)
                if w == a: continue
                for when in ("外れたまま", "書く間だけ"):
                    for same in (0, 1):                                      # 書く番地に、前から同じ語があるか
                        read = w if when == "外れたまま" else a
                        ok = read == w or same                               # 読み直した番地に、書いた語が入っているか
                        key = when, "前から同じ語" if same else "前は違う語"; res.setdefault(key, Counter())["気づかない" if ok else "読み直しが合わない"] += 1
                        if ok: pins.setdefault(key, set()).add(f"{cut[0]}.{cut[1]}")
    print(f"足 {len(cuts) // 2} 本 × L・H × 番地 256 × PC 4 通りのうち、別の番地へ書くもの\n\n|外れ方|書く番地の前の中身|読み直しが合って気づかない|読み直しが合わず分かる|気づかない足|\n|---|---|---:|---:|---|")
    for k, c in res.items(): print(f"|{k[0]}|{k[1]}|{c['気づかない']}|{c['読み直しが合わない']}|{len(pins.get(k, ()))} 本|")
    print("\n気づかない足:", "、".join(sorted(set().union(*pins.values()), key=lambda s: (s[:2], int(s[3:])))))


if __name__ == "__main__": main()
