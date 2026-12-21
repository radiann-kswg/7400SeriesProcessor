"""SES を取り込み、浮いた配線を消して保存し、次の配線用の DSN を出す。
python.exe finish_board.py <in.kicad_pcb> <in.ses> <out.kicad_pcb>"""
import sys, os
import pcbnew

src, ses, out = sys.argv[1:4]
board = pcbnew.LoadBoard(src)
# ImportSpecctraSES は既存の配線を置き換える
before = {f.GetReference(): (f.GetPosition().x, f.GetPosition().y, f.GetOrientationDegrees()) for f in board.GetFootprints()}
ok = pcbnew.ImportSpecctraSES(board, ses)
# SES は配線したときの部品の位置も持っていて、取り込むと部品がその位置へ戻る。
# 配置を変えたあとに古い SES を使い回すと、部品だけが黙って動く（禁止範囲などの図形は動かない）ので止める
moved = [r for r, v in before.items() for f in board.GetFootprints() if f.GetReference() == r
         and (abs(f.GetPosition().x - v[0]) > 1000 or abs(f.GetPosition().y - v[1]) > 1000 or abs(f.GetOrientationDegrees() - v[2]) > 0.01)]
if moved:
    raise SystemExit(f"SES の取り込みで部品が動いた（配置を変えたら配線し直す）: {' '.join(sorted(moved))}")
board.BuildConnectivity()
conn = board.GetConnectivity()
removed = 0
for _ in range(5):
    dangling = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and conn.TestTrackEndpointDangling(t, False)]
    if not dangling:
        break
    for t in dangling:
        board.Delete(t); removed += 1
    board.BuildConnectivity(); conn = board.GetConnectivity()
pcbnew.SaveBoard(out, board)
pcbnew.ExportSpecctraDSN(board, out.replace(".kicad_pcb", ".dsn"))
print(os.path.basename(out), "ses", ok, "tracks", len(board.GetTracks()), "removed", removed, "unrouted", conn.GetUnconnectedCount(True))
