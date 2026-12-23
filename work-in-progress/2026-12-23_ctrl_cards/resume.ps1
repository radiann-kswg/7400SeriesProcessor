# 途中まで引いた SES を取り込み、線幅の設定を戻してから、続きを引くための DSN（<カード>_more.dsn）を出す。製造に使わない。
#   powershell -File resume.ps1 -dir <作業フォルダ\カード> -card <カード>      （リポジトリの直下で）
param([string]$dir, [string]$card)
[Console]::OutputEncoding = [Text.Encoding]::UTF8; $env:PYTHONIOENCODING = 'utf-8'
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"; $b = "$dir\$card"
& cmd /c "`"$py`" hw\.temp\pcb-proto\finish_board.py $b.kicad_pcb $b.ses ${b}_routed.kicad_pcb 2>&1" | Select-String -NotMatch 'swig|^\s*$'
& $py work-in-progress\2026-12-21_pcb_p0\fix_pro.py "${b}_routed.kicad_pro"
& $py -c "import sys,pcbnew; print(pcbnew.ExportSpecctraDSN(pcbnew.LoadBoard(sys.argv[1]), sys.argv[2]))" "${b}_routed.kicad_pcb" "${b}_more.dsn"
(Select-String -Path "${b}_more.dsn" -Pattern '\(class').Count
