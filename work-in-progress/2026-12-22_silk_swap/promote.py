"""swap_fab.py で作って確かめた版を hw/cards/<card>/pcb/ に入れ、ORDER.md の版・型番・ZIP・SHA-256 を直す。

py -3 promote.py <swap_fab.py の出力先> <card> "P4（2026-12-22）" "P3 からの変更は…"

基板だけを pcb/ へ、製造 ZIP は同じ名前で hw/.temp/fab/ へ写す（Git には入れない）。
card.json が reviewed で、基板の Value 欄が card.json の型番と全部そろうときだけ動く。
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]


def main(dest, card, rev, note):
    src, dst = Path(dest) / card, ROOT / "hw/cards" / card / "pcb"
    data = json.loads((dst.parent / "card.json").read_text("utf8"))
    if data["status"] != "reviewed":
        raise SystemExit(f"{card}: {data['status']} の基板は入れない")
    text = (src / f"{card}.kicad_pcb").read_text("utf8")
    was = (dst / f"{card}.kicad_pcb").read_text("utf8")
    values = lambda t: {r: v for r, v in re.findall(r'"Reference" "([^"]+)".*?"Value" "([^"]*)"', t, re.S)}
    want = {p["ref"]: p["device"] for p in data["components"] if p.get("device") and p["ref"].startswith("U")}
    bad = {r: (values(text).get(r), d) for r, d in want.items() if values(text).get(r) != d}
    if bad:
        raise SystemExit(f"{card}: 型番が card.json と違う {bad}")
    p, day = re.fullmatch(r"(P\d+)（(\d{4}-\d\d-\d\d)）", rev).groups()
    [zsrc] = src.glob(f"7400sCCP8_{card}_{p}_{day}_gerber.zip")
    zdst = ROOT / "hw/.temp/fab" / zsrc.name
    if zdst.exists():
        raise SystemExit(f"{zdst.name} はすでにある。上書きしない")
    order = dst / "ORDER.md"
    t = order.read_bytes().decode("utf8")

    def sub(pattern, new):
        nonlocal t
        t, n = re.subn(pattern, lambda m: new, t)
        if n != 1:
            raise SystemExit(f"ORDER.md の「{pattern}」が {n} か所")

    old = re.search(r"^- 版: (P\d+)（[^）]+）。", t, re.M)
    sub(r"発注チェックリスト（P\d+）", f"発注チェックリスト（{p}）")
    sub(r"(?m)^- 版: P\d+（[^）]+）。(直前の版からの変更は 2 つ。)?", f"- 版: {rev}。{note}" + (f"{old[1]} での変更は 2 つ。" if "直前の版からの変更は 2 つ。" in t else ""))
    sub(r"`hw/\.temp/fab/7400sCCP8_" + card + r"_P\d+_\d{4}-\d\d-\d\d_gerber\.zip`（([^）]*)）",
        f"`hw/.temp/fab/{zsrc.name}`（Gerber 7 層、Excellon のドリル PTH・NPTH。SHA-256 `{sha256(zsrc.read_bytes()).hexdigest()}`）")
    before = values(was)
    for r, d in want.items():
        if before[r] != d:
            sub(re.escape(f"{r} {before[r]}") + r"(?![A-Z0-9])", f"{r} {d}")
    shutil.copyfile(src / f"{card}.kicad_pcb", dst / f"{card}.kicad_pcb")
    shutil.copyfile(zsrc, zdst)
    order.write_bytes(t.encode("utf8"))
    print(card, old[1], "->", p, zsrc.name)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main(*sys.argv[1:])
