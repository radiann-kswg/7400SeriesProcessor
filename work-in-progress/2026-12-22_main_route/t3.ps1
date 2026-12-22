param([string]$side = "L", [int]$rounds = 4)
# main_<side>_T2_fix -> main_<side>_T3 : guide hole, then second spokes until the DEFAULT rules pass (no .kicad_dru)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"
$kc = "C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
$hole = @{ L = "99.50,13.50"; R = "89.50,14.35" }[$side]
$out = "main_${side}_T3.kicad_pcb"
$json = "drc_${side}_T3.json"
Copy-Item "main_${side}_T2_fix.kicad_pro" "main_${side}_T3.kicad_pro" -Force
Remove-Item "main_${side}_T3.kicad_dru" -ErrorAction SilentlyContinue

function Drc() {
    Remove-Item $json -ErrorAction SilentlyContinue
    & $kc pcb drc --format json --severity-all --refill-zones --save-board -o $json $out 2>&1 | Out-Null
    $script:j = Get-Content $json -Raw -Encoding UTF8 | ConvertFrom-Json
    "  DRC(default rules): violations $($j.violations.Count) unconnected $($j.unconnected_items.Count)  " + (($j.violations | Group-Object type | ForEach-Object { $_.Name + " " + $_.Count }) -join ", ")
}

& cmd /c "`"$py`" t3.py main_${side}_T2_fix.kicad_pcb $out --hole $hole 2>&1" | Select-String -NotMatch 'memory leak'
Drc
for ($k = 1; $k -le $rounds; $k++) {
    if (-not ($j.violations | Where-Object { $_.type -eq 'starved_thermal' })) { break }
    "--- round $k"
    & cmd /c "`"$py`" t3.py $out $out --starved $json 2>&1" | Select-String -NotMatch 'memory leak'
    Drc
}
$j.violations | Where-Object { $_.type -ne 'starved_thermal' } | ForEach-Object { "  " + $_.type + ": " + (($_.items | ForEach-Object { $_.description + " @ " + $_.pos.x + "," + $_.pos.y }) -join " | ") }
$j.violations | Where-Object { $_.type -eq 'starved_thermal' } | ForEach-Object { "  starved: " + (($_.items | ForEach-Object { $_.description }) -join " | ") }
$j.unconnected_items | ForEach-Object { "  U " + (($_.items | ForEach-Object { $_.description + " @ " + $_.pos.x + "," + $_.pos.y }) -join " <-> ") }
