param([string]$side = "R", [string]$extra = "", [string]$fine = "")
# stage C (run in mech): import the SES in t5w\, GND pour + fix loop, T3 (no extra guide hole: build_main already has H90), T4, drops
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"
Set-Location t5w
$env:CCP_REV = "T2"; $env:CCP_SUF = "_vcc"; $env:CCP_SIDES = $side
& cmd /c "`"$py`" import_ses.py 2>&1" | Select-String -NotMatch 'memory leak'
Remove-Item Env:CCP_SUF
if ($fine) {
    # same, on a 0.1 mm grid (slower, keeps the clearance to nearby pads)
    $env:MZ_G = "0.1"
    & cmd /c "`"$py`" maze.py main_${side}_T2_routed.kicad_pcb main_${side}_T2_routed.kicad_pcb $fine 2>&1" | Select-String -NotMatch 'memory leak|^grid'
    Remove-Item Env:MZ_G
}
if ($extra) {
    # signals the autorouter left open: finish them on the routed board before the pour
    $env:MZ_G = "0.2"
    & cmd /c "`"$py`" maze.py main_${side}_T2_routed.kicad_pcb main_${side}_T2_routed.kicad_pcb $extra 2>&1" | Select-String -NotMatch 'memory leak|^grid'
    Remove-Item Env:MZ_G
}
"=== pourfix " + (Get-Date -Format HH:mm:ss)
& powershell -ExecutionPolicy Bypass -File pourfix.ps1 -side $side
"=== t3 " + (Get-Date -Format HH:mm:ss)
$c = Get-Content t3.ps1 -Raw -Encoding UTF8
[IO.File]::WriteAllText("$pwd\t3n.ps1", $c.Replace(' --hole $hole', ''), (New-Object Text.UTF8Encoding $true))
& powershell -ExecutionPolicy Bypass -File t3n.ps1 -side $side
"=== t4 " + (Get-Date -Format HH:mm:ss)
& powershell -ExecutionPolicy Bypass -File t4.ps1 -side $side
"=== pwr " + (Get-Date -Format HH:mm:ss)
& powershell -ExecutionPolicy Bypass -File pwr.ps1 -side $side -brd "main_${side}_T4.kicad_pcb" -net VCC
& powershell -ExecutionPolicy Bypass -File pwr.ps1 -side $side -brd "main_${side}_T4.kicad_pcb" -net GND
"=== done " + (Get-Date -Format HH:mm:ss)
