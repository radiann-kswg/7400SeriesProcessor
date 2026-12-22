param([string]$side = "L", [string]$brd = "main_L_T3.kicad_pcb", [string]$net = "VCC", [string]$g = "0.2")
# entrance -> slot DC resistance and combined-load drop of one board (cu_dump.py + cu_solve.py)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"
$ent = @{ "L/VCC" = "J22.1"; "L/GND" = "J22.2"; "R/VCC" = "J21.1,J21.3"; "R/GND" = "J21.2,J21.4" }["$side/$net"]
if ($side -eq "L" -and $env:CCP_L_SRC -eq "J21") { $ent = @{ VCC = "J21.1,J21.3"; GND = "J21.2,J21.4" }[$net] }
# worst-case static currents of the card DESIGN.md files
if ($side -eq "L") { $loads = "J1=0.555", "J2=0.280", "J3=0.229", "J4=0.086", "J5=0.110", "J6=0.124", "J11=0.146" }
else { $loads = "J7=0.202", "J8=0.067", "J9=0.236", "J10=0.405" }
$npz = [IO.Path]::GetFileNameWithoutExtension($brd) + "_$net.npz"
cmd /c "`"$py`" cu_dump.py $brd $net $g $npz 2>&1" | Select-String -Pattern 'copper cells'
py -3.14 cu_solve.py $npz $ent @loads 2>&1 | ForEach-Object { "$_" }
