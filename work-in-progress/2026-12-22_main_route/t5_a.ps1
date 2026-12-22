param([string]$rev = "T5b")
# stage A: build the placement, copy it into t5w\ under the T2 names the routing tools expect, VCC trunks, DSN
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"
$env:CCP_REV = $rev
& cmd /c "`"$py`" build_main.py 2>&1" | Select-String -NotMatch 'memory leak|^\s*$' | Select-Object -Last 6
New-Item -ItemType Directory -Force t5w | Out-Null
Copy-Item *.py, *.ps1, *.csv, gnd_spokes.kicad_dru, main_L_T0_routed.kicad_pro t5w\ -Force
foreach ($s in "L", "R") { Copy-Item "main_${s}_${rev}.kicad_pcb" "t5w\main_${s}_T2.kicad_pcb" -Force }
Set-Location t5w
$env:CCP_REV = "T2"
& cmd /c "`"$py`" make_pro.py T2 2.0 2>&1" | Select-String -NotMatch 'memory leak'
$jobs = foreach ($s in "L", "R") { Start-Process -FilePath $py -ArgumentList "vcc_trunk.py $s 2.0 0.5" -NoNewWindow -PassThru -RedirectStandardOutput "trunk_$s.log" -RedirectStandardError "trunk_$s.err" }
$jobs | Wait-Process
foreach ($s in "L", "R") { Get-Content "trunk_$s.log" -Encoding UTF8 | Select-Object -Last 4 }
$env:CCP_SUF = "_vcc"
& cmd /c "`"$py`" export_dsn.py 2>&1" | Select-String -NotMatch 'memory leak'
Get-ChildItem *.dsn | ForEach-Object { "$($_.Length) $($_.Name)" }
Get-Date -Format HH:mm:ss
