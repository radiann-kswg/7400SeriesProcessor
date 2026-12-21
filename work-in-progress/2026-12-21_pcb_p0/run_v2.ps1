[Console]::OutputEncoding=[Text.Encoding]::UTF8
# v2: build (silk + keepout) -> import SES -> zones -> DRC -> parity -> edge gap -> seat check -> render
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"
$cli = "C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
Set-Location $PSScriptRoot
$cards = if ($args.Count) { $args } else { @("alu8","ram","acc","rsel","mul","bsel") }
foreach ($c in $cards) {
  $d = "v2\$c"
  if ($c -eq "io") { & $py build_io.py v2 2>&1 | Where-Object {$_ -notmatch "swig|netclass|^  "} } else { & $py build_board.py $c v2 2>&1 | Where-Object {$_ -notmatch "swig|netclass"} }
  & $py finish_board.py "$d\$c.kicad_pcb" "$d\$c.ses" "$d\${c}_routed.kicad_pcb" 2>&1 | Where-Object {$_ -notmatch "swig"}
  & $py final_board.py "$d\${c}_routed.kicad_pcb" "$d\${c}_final.kicad_pcb" 2>&1 | Where-Object {$_ -notmatch "swig"}
  & $cli pcb drc --severity-all --format json -o "$d\drc.json" "$d\${c}_final.kicad_pcb" | Out-Null
  & $py -c "import json,collections;d=json.load(open(r'$d\drc.json',encoding='utf-8'));print('$c DRC', len(d['violations']), 'unconnected', len(d['unconnected_items']), dict(collections.Counter(v['type'] for v in d['violations'])))"
  & $py parity.py "$d\${c}_now.xml" "$d\${c}_final.kicad_pcb" 2>&1 | Where-Object {$_ -notmatch "swig"}
  & $py edge_gap.py "$d\${c}_final.kicad_pcb" 2>&1 | Where-Object {$_ -notmatch "swig"}
  & $py seat_check.py "$d\${c}_final.kicad_pcb" 2>&1 | Where-Object {$_ -notmatch "swig"}
  & $cli pcb render --side top --width 1800 --height 1200 --quality basic -o "$d\${c}_top.png" "$d\${c}_final.kicad_pcb" | Out-Null
}

