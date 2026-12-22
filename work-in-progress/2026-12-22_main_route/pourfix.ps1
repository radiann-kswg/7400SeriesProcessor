param([string]$side = "L", [string]$extra = "")
# routed board -> GND pour (gnd_pour.py) -> refill DRC -> fixloop.ps1
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"
$kc = "C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
$env:CCP_REV = "T2"
& cmd /c "`"$py`" gnd_pour.py $side 8 2>&1" | Select-String -NotMatch 'memory leak'
Copy-Item "main_${side}_T2.kicad_pro" "main_${side}_T2_pour.kicad_pro" -Force
Copy-Item gnd_spokes.kicad_dru "main_${side}_T2_pour.kicad_dru" -Force
Remove-Item "drc_${side}_T2_pour.json" -ErrorAction SilentlyContinue
& $kc pcb drc --format json --severity-all --refill-zones --save-board -o "drc_${side}_T2_pour.json" "main_${side}_T2_pour.kicad_pcb" 2>&1 | Out-Null
$j = Get-Content "drc_${side}_T2_pour.json" -Raw -Encoding UTF8 | ConvertFrom-Json
"pour DRC: violations $($j.violations.Count) unconnected $($j.unconnected_items.Count)"
if ($extra) { & powershell -ExecutionPolicy Bypass -File fixloop.ps1 -side $side -rounds 4 -from pour -extra $extra } else { & powershell -ExecutionPolicy Bypass -File fixloop.ps1 -side $side -rounds 4 -from pour }

