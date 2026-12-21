"""SES を取り込み、浮いた配線を消して保存し、次の配線用の DSN を出す。
python.exe finish_board.py <in.kicad_pcb> <in.ses> <out.kicad_pcb>"""
import sys, os
import pcbnew

src, ses, out = sys.argv[1:4]
board = pcbnew.LoadBoard(src)
# ImportSpecctraSES は既存の配線を置き換える
ok = pcbnew.ImportSpecctraSES(board, ses)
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
