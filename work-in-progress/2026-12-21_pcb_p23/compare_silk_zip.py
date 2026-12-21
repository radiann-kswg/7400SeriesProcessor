"""版の行を変える前後の 2 層基板 ZIP を独立に比較する。KiCad 10 の当日の出力専用。

python compare_silk_zip.py mul <前のZIP> <次のZIP>
終了 0 は表シルクだけに差があることを示す。文字の内容・版・離隔は別に照合する。
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile


def normalized(name, raw):
    data = raw.decode("utf-8").replace("\r\n", "\n")
    if name.endswith(".gbrjob"):
        job = json.loads(data)
        job["Header"].pop("CreationDate", None)
        return job
    return re.sub(r"(TF\.CreationDate,|date )\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:[+-]\d\d:\d\d|Z)?",
                  r"\1DATE", data)


def geometry(data):
    """この出力の絞り番号と、同じ極性で描く独立したパッド・直線の出力順を吸収する。"""
    if "%FSLAX46Y46*%" not in data or "%MOMM*%" not in data:
        raise ValueError("座標書式または単位を確認")
    commands, plots, tools = [], [], {}
    tool = start = None
    region = linear = False
    for line in data.splitlines():
        define = re.fullmatch(r"%ADD(\d+)(.+)\*%", line)
        select = re.fullmatch(r"D(\d+)\*", line)
        point = re.fullmatch(r"(X-?\d+Y-?\d+)D0([123])\*", line)
        if define:
            number, shape = define.groups()
            if number in tools:
                raise ValueError("絞りの再定義")
            tools[number] = shape
        elif select:
            tool = tools[select[1]]
        elif point and not region:
            pos, op = point.groups()
            if not tool or (op == '1' and (not linear or start is None)):
                raise ValueError("絞りか直線の始点を確認")
            if op == '1':
                plots.append((tool, start, pos))
            if op == '3':
                plots.append((tool, pos))
            start = pos
        else:
            if plots:
                commands.append(sorted(plots))
                plots = []
            if line in ('G36*', 'G37*'):
                region = line == 'G36*'
            if line in ('G01*', 'G02*', 'G03*'):
                linear = line == 'G01*'
            if not region and line.endswith(('D01*', 'D02*', 'D03*')):
                raise ValueError("対象外の描画命令")
            commands.append(line)
            start = None
    if region or plots or commands[-1] != "M02*":
        raise ValueError("Gerber 終端を確認")
    return sorted(tools.values()), commands


def compare(card, previous, candidate):
    names = {card + "-" + tail for tail in (
        "B_Cu.gbl", "F_Cu.gtl", "B_Mask.gbs", "F_Mask.gts", "B_Silkscreen.gbo",
        "F_Silkscreen.gto", "Edge_Cuts.gm1", "PTH.drl", "NPTH.drl", "job.gbrjob")}
    changed = []
    with zipfile.ZipFile(previous) as a, zipfile.ZipFile(candidate) as b:
        for archive in (a, b):
            if sorted(archive.namelist()) != sorted(names):
                raise ValueError(f"{archive.filename} の層、欠落、重複、格納場所を確認")
        for name in sorted(names):
            x = normalized(name, a.read(name))
            y = normalized(name, b.read(name))
            if x == y:
                continue
            if name.endswith((".gtl", ".gbl", ".gts", ".gbs", ".gbo")) and geometry(x) == geometry(y):
                continue
            changed.append(name)
    return changed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("card")
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    for path in (args.previous, args.candidate):
        print(path.name, hashlib.sha256(path.read_bytes()).hexdigest())
    diff = compare(args.card, args.previous, args.candidate)
    print("差分", diff)
    if diff != [args.card + "-F_Silkscreen.gto"]:
        raise SystemExit("表シルクだけの変更と確認できない。元の出力と比較すること")
    print("表シルクの版表示・内容・離隔、DRC と発注条件は別途確認")
