// Capture the first authorized TICK interval and both SRAM pin observations.
// The input is a settled event sequence. Real receiver aperture is not modelled.
export function observed(rows) {
  let started=false, active=false, ended=false, prev=0
  for (const v of rows) {
    if (v.TICK===1 && prev===0) {
      if (active) { active=false; ended=true }
      if (!started && v.FIRE===1) { started=true; active=true }
    }
    prev=v.TICK
    if (v.WE_n!==Number(!active) || v.other!==v.WE_n) return false
    if (active && (v.FIRE!==1 || v.TOKEN!==1 || v.PROBE!==1 || v.LOE_n!==1 || v.PWE_n!==0)) return false
  }
  return ended
}

import {spawnSync} from "node:child_process"
import {fileURLToPath} from "node:url"
export function checkJournal(samples) {
  const python=process.env.PYTHON || "python"
  const r=spawnSync(python,["-B",fileURLToPath(new URL("test_selected.py",import.meta.url))],
    {encoding:"utf8",input:JSON.stringify(samples)})
  if (r.status!==0) throw Error(r.stderr||String(r.error))
  console.log(r.stdout.trim())
}
