param([string]$side = "L", [string]$f = "5", [string]$bk = "0", [int]$rounds = 6, [string]$extra = "", [string]$in = "")
# main_<side>_T3 -> main_<side>_T4 : VCC areas around the trunk, new GND stitching, then the DEFAULT rules until clean
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"
$kc = "C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
if (-not $in) { $in = "main_${side}_T3.kicad_pcb" }
$out = "main_${side}_T4.kicad_pcb"
$json = "drc_${side}_T4.json"
Copy-Item "main_${side}_T3.kicad_pro" "main_${side}_T4.kicad_pro" -Force
Remove-Item "main_${side}_T4.kicad_dru" -ErrorAction SilentlyContinue

function Drc() {
    Remove-Item $json -ErrorAction SilentlyContinue
    & $kc pcb drc --format json --severity-all --refill-zones --save-board -o $json $out 2>&1 | Out-Null
    $script:j = Get-Content $json -Raw -Encoding UTF8 | ConvertFrom-Json
    "  DRC(default rules): violations $($j.violations.Count) unconnected $($j.unconnected_items.Count)  " + (($j.violations | Group-Object type | ForEach-Object { $_.Name + " " + $_.Count }) -join ", ")
}
function Py([string]$a) { & cmd /c "`"$py`" $a 2>&1" | Select-String -NotMatch 'memory leak|^grid|^\s*$' | ForEach-Object { "  $_" } }

Py "vcc_zone.py $in $out --f $f --b $bk"
if ($extra) { Py "maze.py $out $out $extra" }
Py "gnd_stitch.py $out $out 8 5"
Drc
for ($k = 1; $k -le $rounds; $k++) {
    $st = @($j.violations | Where-Object { $_.type -eq 'starved_thermal' }).Count
    $un = $j.unconnected_items.Count
    if ($st + $un -eq 0) { break }
    "--- round $k"
    if ($un -gt 0) {
        Py "island_fix.py $out $out"
        Drc
        if ($j.unconnected_items.Count -gt 0) { Py "maze.py $out $out gnd:auto"; Drc }
    }
    if (@($j.violations | Where-Object { $_.type -eq 'starved_thermal' }).Count) { Py "t3.py $out $out --starved $json"; Drc }
}
$j.violations | Where-Object { $_.type -ne 'starved_thermal' } | ForEach-Object { "  " + $_.type + ": " + (($_.items | ForEach-Object { $_.description + " @ " + $_.pos.x + "," + $_.pos.y }) -join " | ") }
$j.violations | Where-Object { $_.type -eq 'starved_thermal' } | ForEach-Object { "  starved: " + (($_.items | ForEach-Object { $_.description }) -join " | ") }
$j.unconnected_items | ForEach-Object { "  U " + (($_.items | ForEach-Object { $_.description + " @ " + $_.pos.x + "," + $_.pos.y }) -join " <-> ") }
