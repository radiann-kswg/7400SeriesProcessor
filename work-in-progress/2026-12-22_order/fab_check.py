"""P 版の再出力と保存 ZIP の一致検査。引数は新しい一時出力先。入稿版は作らない。"""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
compare = runpy.run_path(str(ROOT / 'work-in-progress/2026-12-21_pcb_p23/compare_silk_zip.py'))['compare']
CLI = Path('C:/Program Files/KiCad/10.0/bin/kicad-cli.exe')


def check(folder, dest):
    name = folder.name
    data = json.loads((folder / 'card.json').read_text('utf8'))
    if data['status'] != 'reviewed':
        raise ValueError(f'{name} 未審査')
    order = (folder / 'pcb/ORDER.md').read_text('utf8')
    rev = re.search(r'\bP\d+\b', order.splitlines()[0])[0]
    [original] = re.findall(r'hw/\.temp/fab/7400sCCP8_'+name+'_'+rev+r'_\d{4}-\d\d-\d\d_gerber\.zip', order)
    original = ROOT / original
    source = dest / name / 'source'
    source.mkdir(parents=True)
    for ext in ('.kicad_pcb', '.kicad_pro', '.kicad_dru'):
        shutil.copyfile(folder / 'pcb' / (name+ext), source / (name+ext))
    board = source / (name+'.kicad_pcb')
    out = source.parent / 'plot'
    out.mkdir()
    def export(kind, *args):
        subprocess.run([CLI,'pcb','export',kind,*args,'-o',str(out)+'/',board],
                       check=True,stdout=subprocess.DEVNULL)
    export('gerbers','--layers','F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts',
           '--subtract-soldermask','--no-x2','--no-netlist')
    export('drill','--format','excellon','--excellon-units','mm','--excellon-zeros-format','decimal',
           '--excellon-oval-format','alternate','--excellon-separate-th','--drill-origin','plot')
    trial = source.parent / f'{name}_{rev}_compare_only.zip'
    with zipfile.ZipFile(trial, 'x', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            z.write(f, f.name)
    diff = compare(name, original, trial)
    if diff:
        raise ValueError((name, diff))
    if board.read_bytes() != (folder / 'pcb' / board.name).read_bytes():
        raise ValueError(f'{name} 検査中に変更あり')
    return name, rev, original.name, sha256(board.read_bytes()).hexdigest(), sha256(original.read_bytes()).hexdigest()


if __name__ == '__main__':
    dest = Path(sys.argv[1]).resolve()
    dest.mkdir(exist_ok=False)
    rows = [check(f.parent.parent, dest) for f in sorted((ROOT/'hw/cards').glob('*/pcb/ORDER.md'))]
    with (dest / 'verified_prototypes.csv').open('x', encoding='utf-8-sig', newline='') as stream:
        csv.writer(stream).writerows([('card','revision','quote_zip','pcb_sha256','zip_sha256'),*rows])
    print('一致',len(rows),'枚',10*len(rows),'ファイル')
