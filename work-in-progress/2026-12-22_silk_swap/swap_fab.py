"""swap_label.py で直した写しを作り、Gerber・ドリル・DRC・元の ZIP との差を出す。hw/cards は読むだけ。

py -3 swap_fab.py <出力先（新しいフォルダ）> <条件.json>

条件.json: {"bsel": {"rev": ["P3 2026-12-21", "P4 2026-12-22"], "ic": {"U2": "MC74F157AN"}, "shift": {"U2": [0.65, 0]},
                      "label": {"B7,B6,B5,B4,B3,B2,B1,B0": [0, 0.45]}, "mark": {"C2": [0.35, 0]}, "hole": 3.4, "j1": 1.2}, ...}
"hole" は支柱の穴（めっき無し、今は 3.2 mm）の新しい径。位置と銅の禁止範囲は変えない。{"H5": 3.6, "*": 3.4} のように穴ごとにも書ける。
"j1" は J1 の穴（めっき、今は 1.0 mm）の新しい径。ランドの径 1.7 mm と位置は変えない。
"j1land" は J1 のランド（今は 1.7 mm）の新しい径。GND 面との間隔を保つため、面を塗り直す（"refill": true だけなら塗り直しだけ）。
"tracks" は、配線の位置を写す元の基板（ROOT からのパス。order_check/nudge_j1.py の出力）。uuid・net・幅・層が全部同じ配線とビアの、座標だけを写す。
カードごとに <出力先>/<card>/ へ基板・ZIP・表シルクの SVG・上面の PNG を置き、結果を <出力先>/result.csv にまとめる。
正式な版は、これを hw/cards/<card>/pcb/ に写して ORDER.md を直し、目視してからにする。
"""
from collections import Counter
import csv
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
WIP = ROOT / "work-in-progress"
KICAD = Path("C:/Program Files/KiCad/10.0/bin")
KICAD_VERSION = "10.0.9, release build"
compare = runpy.run_path(str(WIP / "2026-12-21_pcb_p23/compare_silk_zip.py"))["compare"]


def run(*args, quiet=True):
    p = subprocess.run([str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if p.returncode:
        raise SystemExit(f"{Path(args[1]).name}: {p.stdout}{p.stderr}")
    text = "\n".join(l for l in p.stdout.splitlines() if "swig" not in l)
    if not quiet:
        print(text)
    return text


def shapes(path, card):
    """表シルクの Gerber を、塗りつぶし 1 個・線 1 本ごとの多重集合にする（出力順の違いを吸収する）。"""
    with zipfile.ZipFile(path) as z:
        lines = z.read(f"{card}-F_Silkscreen.gto").decode("utf8").splitlines()
    tools, out, region, tool, start, mode = {}, Counter(), None, None, None, "G01*"
    for l in lines:
        d = re.fullmatch(r"%ADD(\d+)(.+)\*%", l)
        p = re.fullmatch(r"X(-?\d+)Y(-?\d+)(I-?\d+J-?\d+)?D0([123])\*", l)
        if d:
            tools[d[1]] = d[2]
        elif l == "G36*":
            region = []
        elif l == "G37*":
            pts = region[:-1] if region[0] == region[-1] else region
            k = pts.index(min(pts))
            out[("塗り", tuple(pts[k:] + pts[:k]))] += 1
            region = None
        elif re.fullmatch(r"D\d+\*", l):
            tool = tools[l[1:-1]]
        elif p:
            pos = (int(p[1]), int(p[2]))
            if region is not None:
                region.append(pos)
            elif p[4] == "1" and p[3]:
                out[(tool + mode + p[3], (start, pos))] += 1
            elif p[4] == "1":
                out[(tool, tuple(sorted((start, pos))))] += 1
            elif p[4] == "3":
                out[(tool, (pos,))] += 1
            start = pos
        elif l in ("G01*", "G02*", "G03*"):
            mode = l
        elif re.match(r"X|Y", l):
            raise SystemExit(f"{path.name}: 対象外の命令 {l}")
    return out


def cancel(gone, came, tol=5):
    """座標の丸めで tol nm 以内しか違わない図形を、変わっていないものとして両方から除く。"""
    for a in list(gone):
        for b in list(came):
            if a[0] == b[0] and len(a[1]) == len(b[1]) and any(
                    all(abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol for p, q in zip(a[1], b[1][k:] + b[1][:k]))
                    for k in range(len(b[1]))):
                n = min(gone[a], came[b])
                gone[a] -= n
                came[b] -= n
                break
    return +gone, +came


def boxes(items):
    """図形の集まりを、近いもの（2 mm 以内）どうしでまとめた枠（mm、KiCad の座標）にする。"""
    rs = []
    for (_, pts), n in items.items():
        xs, ys = [p[0] / 1e6 for p in pts], [-p[1] / 1e6 for p in pts]
        r = [min(xs), min(ys), max(xs), max(ys)]
        while True:
            hit = next((q for q in rs if r[0] < q[2] + 2 and q[0] < r[2] + 2 and r[1] < q[3] + .3 and q[1] < r[3] + .3), None)
            if hit is None:
                break
            rs.remove(hit)
            r = [min(r[0], hit[0]), min(r[1], hit[1]), max(r[2], hit[2]), max(r[3], hit[3])]
        rs.append(r)
    return ["({:.1f},{:.1f})-({:.1f},{:.1f})".format(*r) for r in sorted(rs)]


def widen(board, dia):
    """MountingHole_3.2mm_M3 の穴の径だけを変え、部品の名前も合わせる。dia は 1 つの径か、部品番号ごとの径（"*" はほか全部）。変えた個数を返す。"""
    pick = dia if isinstance(dia, dict) else {"*": dia}
    text = board.read_text("utf8")
    head, *rest = re.split(r'(?=\n\t\(footprint ")', text)
    n = 0
    for i, b in enumerate(rest):
        if b.startswith('\n\t(footprint "MountingHole_3.2mm_M3"'):
            dia = pick.get(re.search(r'"Reference" "([^"]+)"', b)[1], pick["*"])
            b, k = re.subn(r"\(size 3\.2 3\.2\)(\s*)\(drill 3\.2\)", rf"(size {dia} {dia})\1(drill {dia})", b)
            assert k == 1, k
            rest[i] = b.replace("MountingHole_3.2mm_M3", f"MountingHole_{dia}mm_M3", 1).replace("Mounting Hole 3.2mm", f"Mounting Hole {dia}mm", 1)
            n += 1
    assert n and "MountingHole_3.2mm_M3" not in "".join(rest)
    board.write_text(head + "".join(rest), "utf8", newline="\n")
    return n


def widen_j1(board, dia):
    """J1 の穴の径だけを変え、部品の名前に径を足す（標準の外形と違うので、ライブラリ名を外す）。変えた個数を返す。"""
    text = board.read_text("utf8")
    head, *rest = re.split(r'(?=\n\t\(footprint ")', text)
    [i] = [i for i, b in enumerate(rest) if '(property "Reference" "J1"' in b]
    b, n = re.subn(r"\(drill 1\)", f"(drill {dia})", rest[i])
    assert n and n == len(re.findall(r'\n\t\t\(pad "', b)), n
    rest[i] = re.sub(r'^\n\t\(footprint "(?:[^":]+:)?([^"]+)"', rf'\n\t(footprint "\1_D{dia}mm"', b)
    board.write_text(head + "".join(rest), "utf8", newline="\n")
    return n


def land_j1(board, dia):
    """J1 のランドの径を変える。1 番の四角は、角が隣の配線に近づくので丸める（半径は幅の 1/4）。変えた個数を返す。"""
    text = board.read_text("utf8")
    head, *rest = re.split(r'(?=\n\t\(footprint ")', text)
    [i] = [i for i, b in enumerate(rest) if '(property "Reference" "J1"' in b]
    b, n = re.subn(r"\(size 1\.7 1\.7\)", f"(size {dia} {dia})", rest[i])
    assert n and n == len(re.findall(r'\n\t\t\(pad "', b)), n
    b, k = re.subn(r'(\(pad "1" thru_hole )rect(\s.*?\(layers [^)]*\))', r"\1roundrect\2\n\t\t\t(roundrect_rratio 0.25)", b, count=1, flags=re.S)
    assert k == 1 or '(pad "1" thru_hole roundrect' in b      # io の J1 は、はじめから角が丸い
    rest[i] = b
    board.write_text(head + "".join(rest), "utf8", newline="\n")
    return n


def move_tracks(board, ref):
    """ずらした基板 ref から、配線とビアの位置だけを写す。線の顔ぶれ・net・幅・層が 1 本でも違えば止まる。動いた本数を返す。"""
    pat = re.compile(r'\n\t\((?:segment|via|arc)\n.*?\n\t\)', re.S)
    ends = r"\((?:start|end|at) [^)]*\)"
    uid = lambda b: re.search(r'\(uuid "([^"]+)"', b)[1]
    new = {uid(b): b for b in pat.findall(ref.read_text("utf8"))}
    text = board.read_text("utf8")
    old = {uid(b): b for b in pat.findall(text)}
    assert old.keys() == new.keys(), "線の顔ぶれが違う"
    assert all(re.sub(ends, "", old[k]) == re.sub(ends, "", new[k]) for k in old), "座標のほかが違う"
    board.write_text(pat.sub(lambda m: new[uid(m[0])], text), "utf8", newline="\n")
    return sum(old[k] != new[k] for k in old)


def one(card, job, dest):
    src = ROOT / "hw/cards" / card / "pcb"
    out = dest / card
    out.mkdir(parents=True)
    for ext in ("kicad_pro", "kicad_dru"):
        shutil.copyfile(src / f"{card}.{ext}", out / f"{card}.{ext}")
    board = out / f"{card}.kicad_pcb"
    args = [KICAD / "python.exe", Path(__file__).with_name("swap_label.py"), src / f"{card}.kicad_pcb", board]
    for ref, name in job.get("ic", {}).items():
        args += ["--ic", f"{ref}={name}"]
    for ref, (dx, dy) in job.get("shift", {}).items():
        args += ["--shift", f"{ref}={dx},{dy}"]
    for kind in ("label", "mark"):
        for names, (dx, dy) in job.get(kind, {}).items():
            args += [f"--{kind}", f"{names}={dx},{dy}"]
    if job.get("rev"):
        args += ["--rev", *job["rev"]]
    run(*args, quiet=False)
    if job.get("hole"):
        print(card, "支柱の穴", widen(board, job["hole"]), "個を", job["hole"], "mm に")
    if job.get("j1"):
        print(card, "J1 の穴", widen_j1(board, job["j1"]), "個を", job["j1"], "mm に")
    if job.get("j1land"):
        print(card, "J1 のランド", land_j1(board, job["j1land"]), "個を", job["j1land"], "mm に")
    if job.get("tracks"):
        print(card, "配線", move_tracks(board, ROOT / job["tracks"]), "本の位置を写した")
    if job.get("j1land") or job.get("refill"):
        # 規則ファイルの「間隔 0.15 mm 以上」が、面の設定の 0.30 mm より優先されて面が近づくので、塗るときだけ外す
        dru = out / f"{card}.kicad_dru"
        dru.rename(out / "dru.off")
        run(KICAD / "kicad-cli.exe", "pcb", "drc", "--refill-zones", "--save-board", "--format", "json", "-o", out / "fill.json", board)
        (out / "dru.off").rename(dru)
    drc = out / "drc.json"
    run(KICAD / "kicad-cli.exe", "pcb", "drc", "--severity-all", "--format", "json", "-o", drc, board)
    d = json.loads(drc.read_text("utf8"))
    plot = out / "plot"
    plot.mkdir()
    run(KICAD / "kicad-cli.exe", "pcb", "export", "gerbers", "--layers",
        "F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts", "--subtract-soldermask", "--no-x2", "--no-netlist",
        "-o", f"{plot}/", board)
    run(KICAD / "kicad-cli.exe", "pcb", "export", "drill", "--format", "excellon", "--excellon-units", "mm",
        "--excellon-zeros-format", "decimal", "--excellon-oval-format", "alternate", "--excellon-separate-th",
        "--drill-origin", "plot", "-o", f"{plot}/", board)
    rev = job["rev"][1].split()[0] if job.get("rev") else "same"
    zpath = out / f"7400sCCP8_{card}_{rev}_{date.today()}_gerber.zip"     # 採用したら同じ名前で hw/.temp/fab/ へ写す
    with zipfile.ZipFile(zpath, "x", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(plot.iterdir()):
            z.write(f, f.name)
    order = (src / "ORDER.md").read_text("utf8")
    [old] = re.findall(r"hw/\.temp/fab/7400sCCP8_" + card + r"_P\d+_\d{4}-\d\d-\d\d_gerber\.zip", order)
    diff = compare(card, ROOT / old, zpath)
    run(KICAD / "kicad-cli.exe", "pcb", "export", "svg", "--layers", "F.Silkscreen,Edge.Cuts", "--mode-single",
        "--fit-page-to-board", "--exclude-drawing-sheet", "--black-and-white", "-o", out / f"{card}_silk.svg", board)
    run(KICAD / "kicad-cli.exe", "pcb", "render", "--side", "top", "--width", "1800", "--height", "1200",
        "--quality", "basic", "-o", out / f"{card}_top.png", board)
    old_s, new_s = shapes(ROOT / old, card), shapes(zpath, card)
    gone, came = cancel(old_s - new_s, new_s - old_s)
    print(f"{card} 表シルク 消えた図形 {sum(gone.values())} 増えた図形 {sum(came.values())} 変わった範囲 {' '.join(boxes(gone + came)) or 'なし'}")
    if not gone and not came:
        diff = [n for n in diff if not n.endswith(".gto")]      # 図形の出力順だけの違い
    row = [card, rev, len(d["violations"]), len(d["unconnected_items"]), " ".join(diff) or "なし",
           sha256(board.read_bytes()).hexdigest(), sha256(zpath.read_bytes()).hexdigest()]
    print(card, "DRC", row[2], "未配線", row[3], "元の ZIP との差", row[4])
    return row


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    about = run(KICAD / "kicad-cli.exe", "version", "--format", "about").splitlines()
    if f"Version: {KICAD_VERSION}" not in about:
        raise SystemExit(f"KiCad が {next((l for l in about if l.startswith('Version:')), '不明な版')}。発注データは {KICAD_VERSION} で出す（所有者 2026-12-26）")
    dest = Path(sys.argv[1]).resolve()
    jobs = json.loads(Path(sys.argv[2]).read_text("utf8"))
    dest.mkdir(exist_ok=False)
    rows = [one(c, j, dest) for c, j in jobs.items()]
    with (dest / "result.csv").open("x", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([("card", "版", "DRC", "未配線", "元の ZIP との差", "pcb_sha256", "zip_sha256"), *rows])
