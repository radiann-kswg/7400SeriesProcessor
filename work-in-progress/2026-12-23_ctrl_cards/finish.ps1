# SES を取り込み、GND 面を張り、DRC・端子・基板端・支柱の座を調べる。製造に使わない。
#   powershell -File finish.ps1 -dir <作業フォルダ\カード> -card <カード>      （リポジトリの直下で）
param([string]$dir, [string]$card)
[Console]::OutputEncoding = [Text.Encoding]::UTF8; $env:PYTHONIOENCODING = 'utf-8'
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"; $cli = "C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
$t = "hw\.temp\pcb-proto"; $b = "$dir\$card"
function Py { & cmd /c "`"$py`" $($args -join ' ') 2>&1" | Select-String -NotMatch 'swig|netclass|^\s*$' }
Py $t\finish_board.py "$b.kicad_pcb" "$b.ses" "${b}_routed.kicad_pcb"
Py $t\final_board.py "${b}_routed.kicad_pcb" "${b}_final.kicad_pcb"
& $cli pcb drc --severity-all --format json -o "$dir\drc.json" "${b}_final.kicad_pcb" | Out-Null
$d = Get-Content "$dir\drc.json" -Raw -Encoding UTF8 | ConvertFrom-Json
"DRC $($d.violations.Count) unconnected $($d.unconnected_items.Count)"
$d.violations | Group-Object type | ForEach-Object { "  $($_.Name) $($_.Count)" }
$d.unconnected_items | ForEach-Object { "  " + (($_.items | ForEach-Object { $_.description }) -join ' <-> ') }
Py $t\parity.py "$b.xml" "${b}_final.kicad_pcb"
Py $t\edge_gap.py "${b}_final.kicad_pcb"
Py $t\seat_check.py "${b}_final.kicad_pcb"
& $cli pcb render --side top --width 1800 --height 1240 --quality basic -o "$dir\top.png" "${b}_final.kicad_pcb" | Out-Null
(Get-FileHash "${b}_final.kicad_pcb").Hash.ToLower().Substring(0, 12)
