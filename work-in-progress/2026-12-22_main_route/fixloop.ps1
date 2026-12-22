param([string]$side = "R", [int]$rounds = 4, [string]$from = "pour", [string]$extra = "")
# pour (or fix) board -> fix board:
#   prune redundant VCC (gnd_patch.py), then repeat: split GND tracks inside untied fill islands
#   (island_fix.py), refill + DRC, and route cut-off GND clusters to the plane (maze.py gnd:auto)
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"
$kc = "C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
$in = "main_${side}_T2_${from}.kicad_pcb"
$out = "main_${side}_T2_fix.kicad_pcb"
if ($from -ne "fix") {
    Copy-Item "main_${side}_T2_pour.kicad_pro" "main_${side}_T2_fix.kicad_pro" -Force
    Copy-Item gnd_spokes.kicad_dru "main_${side}_T2_fix.kicad_dru" -Force
}

function Drc() {
    Remove-Item "drc_${side}_T2_fix.json" -ErrorAction SilentlyContinue
    & $kc pcb drc --format json --severity-all --refill-zones --save-board -o "drc_${side}_T2_fix.json" $out 2>&1 | Out-Null
    $j = Get-Content "drc_${side}_T2_fix.json" -Raw -Encoding UTF8 | ConvertFrom-Json
    "  DRC: violations $($j.violations.Count) unconnected $($j.unconnected_items.Count)  " + (($j.violations | Group-Object type | ForEach-Object { $_.Name + " " + $_.Count }) -join ", ")
    foreach ($u in $j.unconnected_items) { "    U " + (($u.items | ForEach-Object { $_.description + " @ " + $_.pos.x + "," + $_.pos.y }) -join " <-> ") }
    return $j.unconnected_items.Count
}

& cmd /c "`"$py`" gnd_patch.py $in $out 2>&1" | Select-String -Pattern '^prune|^pruned'
if ($extra) { & cmd /c "`"$py`" maze.py $out $out $extra 2>&1" | Select-String -NotMatch 'memory leak|^grid' }
for ($k = 1; $k -le $rounds; $k++) {
    "--- round $k"
    & cmd /c "`"$py`" island_fix.py $out $out 2>&1" | Select-String -NotMatch 'memory leak'
    $u = (Drc)
    $u
    if ($u[0] -match 'unconnected 0') { break }
    & cmd /c "`"$py`" maze.py $out $out gnd:auto 2>&1" | Select-String -NotMatch 'memory leak|^grid'
    $u = (Drc)
    $u
    if ($u[0] -match 'unconnected 0') {
        & cmd /c "`"$py`" island_fix.py $out $out 2>&1" | Select-String -NotMatch 'memory leak'
        Drc
        break
    }
}

