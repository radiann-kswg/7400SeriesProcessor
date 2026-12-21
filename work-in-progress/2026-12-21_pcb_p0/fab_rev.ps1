[Console]::OutputEncoding=[Text.Encoding]::UTF8
# 完成版 v2\<card>\ を hw/cards/<card>/pcb/ へ写し、そこから DRC・照合・Gerber・ドリル・画像を出す。
# 使い方: powershell -ExecutionPolicy Bypass -File fab_rev.ps1 <版> <card> ...   例: fab_rev.ps1 P1 io
$cli = "C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
$py = "C:\Program Files\KiCad\10.0\bin\python.exe"
$hw = Resolve-Path "$PSScriptRoot\..\.."
$fab = "$hw\.temp\fab"
$rev = $args[0]
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force $fab | Out-Null
foreach ($c in $args[1..($args.Count-1)]) {
  $src = "v2\$c"
  $dst = "$hw\cards\$c\pcb"
  New-Item -ItemType Directory -Force $dst | Out-Null
  Copy-Item "$src\${c}_final.kicad_pcb" "$dst\$c.kicad_pcb" -Force
  Copy-Item "$src\${c}_final.kicad_pro" "$dst\$c.kicad_pro" -Force
  Copy-Item "card.kicad_dru" "$dst\$c.kicad_dru" -Force
  & $py fix_pro.py "$dst\$c.kicad_pro"
  $pcb = "$dst\$c.kicad_pcb"
  & $cli pcb drc --severity-all --format json -o "$src\drc_pub.json" $pcb | Out-Null
  & $py -c "import json;d=json.load(open(r'$src\drc_pub.json',encoding='utf-8'));print('$c DRC', len(d['violations']), 'unconnected', len(d['unconnected_items']))"
  & $py parity.py "$src\${c}_now.xml" $pcb 2>&1 | Where-Object {$_ -notmatch "swig"}
  & $py edge_gap.py $pcb 2>&1 | Where-Object {$_ -notmatch "swig"}
  & $py seat_check.py $pcb 2>&1 | Where-Object {$_ -notmatch "swig"}
  $out = "$fab\${c}_${rev}_2026-12-21"
  if (Test-Path $out) { Remove-Item -Recurse -Force $out }
  New-Item -ItemType Directory -Force $out | Out-Null
  & $cli pcb export gerbers --layers "F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts" --subtract-soldermask --no-x2 --no-netlist -o "$out" $pcb | Out-Null
  & $cli pcb export drill --format excellon --excellon-units mm --excellon-zeros-format decimal --excellon-oval-format alternate --excellon-separate-th --drill-origin plot --generate-map --map-format gerberx2 -o "$out" $pcb | Out-Null
  $zip = "$fab\7400sCCP8_${c}_${rev}_2026-12-21_gerber.zip"
  if (Test-Path $zip) { Remove-Item $zip }
  Compress-Archive -Path (Get-ChildItem $out -File | Where-Object { $_.Name -notmatch "drl_map" }).FullName -DestinationPath $zip
  & $cli pcb render --side top --width 1800 --height 1200 --quality basic -o "$fab\${c}_${rev}_top.png" $pcb | Out-Null
  & $cli pcb render --side bottom --width 1800 --height 1200 --quality basic -o "$fab\${c}_${rev}_bottom.png" $pcb | Out-Null
  & $cli pcb export svg --layers "F.Silkscreen,Edge.Cuts" --mode-single --fit-page-to-board --exclude-drawing-sheet --black-and-white -o "$fab\${c}_${rev}_silk.svg" $pcb | Out-Null
}
Get-ChildItem $fab -File | Where-Object { $_.Name -match "_${rev}_" } | ForEach-Object { "{0} {1}" -f $_.Name, $_.Length }

