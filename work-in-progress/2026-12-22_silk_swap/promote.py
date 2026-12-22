"""swap_fab.py で作って確かめた版を hw/cards/<card>/pcb/ に入れ、ORDER.md の版・型番・ZIP・SHA-256 を直す。

py -3 promote.py <swap_fab.py の出力先> <card> "P4（2026-12-22）" "P3 からの変更は…"

基板だけを pcb/ へ、製造 ZIP は同じ名前で hw/.temp/fab/ へ写す（Git には入れない）。
card.json が reviewed で、基板の Value 欄が card.json の型番と全部そろうときだけ動く。
v1.00 など v の版（D86）は、ORDER.md の A〜C に未確認の項目が残っていると止まる。残ってよいのは、
この版で直す項目（「v1.00 を出すときに」。入れたときに確認済みにする）と、届いてから見る刷り上がりだけ。
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
VER = r"(?:P\d+|v\d+\.\d\d)"
FIXED, LATER = "v1.00 を出すときに", "刷り上がりを現物で"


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
    p, day = re.fullmatch(rf"({VER})（(\d{{4}}-\d\d-\d\d)）", rev).groups()
    [zsrc] = src.glob(f"7400sCCP8_{card}_{p}_{day}_gerber.zip")
    zdst = ROOT / "hw/.temp/fab" / zsrc.name
    if zdst.exists():
        raise SystemExit(f"{zdst.name} はすでにある。上書きしない")
    order = dst / "ORDER.md"
    t = order.read_bytes().decode("utf8")
    if p[0] == "v":
        todo = [x for x in re.findall(r"(?m)^- \[ \] (.*)$", t[t.index("## A."):t.index("## D.")]) if FIXED not in x and LATER not in x]
        if todo:
            raise SystemExit(f"{card}: 発注前に確かめる項目が {len(todo)} 件残っている。{p} は出さない\n  " + "\n  ".join(x[:60] for x in todo))
        t = re.sub(rf"(?m)^- \[ \] ([^\r\n]*{re.escape(FIXED)}[^\r\n]*)", rf"- [x] \1 → {p} で離した", t)
        t = t.replace("PCB の版と日付", "PCB の版。日付は ZIP の名前だけ")

    def sub(pattern, new):
        nonlocal t
        t, n = re.subn(pattern, lambda m: new, t)
        if n != 1:
            raise SystemExit(f"ORDER.md の「{pattern}」が {n} か所")

    old = re.search(rf"^- 版: ({VER})（[^）]+）。", t, re.M)
    sub(rf"発注チェックリスト（{VER}）", f"発注チェックリスト（{p}）")
    sub(rf"(?m)^- 版: {VER}（[^）]+）。(直前の版からの変更は 2 つ。)?", f"- 版: {rev}。{note}" + (f"{old[1]} での変更は 2 つ。" if "直前の版からの変更は 2 つ。" in t else ""))
    sub(r"`hw/\.temp/fab/7400sCCP8_" + card + rf"_{VER}_\d{{4}}-\d\d-\d\d_gerber\.zip`（([^）]*)）",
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
