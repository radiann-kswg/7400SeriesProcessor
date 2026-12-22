// D141, D153, D154. Separate the command on the fixed board from the SRAM pins.
// Settled events only. A commanded window is an independent reference, not SEEN.
import assert from "node:assert/strict"
import {pathToFileURL} from "node:url"
import {observed,checkJournal} from "./pulse_proof.mjs"
const {sampleCircuit}=await import(pathToFileURL("emulator/engine.mjs"))
const inputs=["ONE","ZERO","ARM","APERTURE","WINDOW","READ","W8","W9","C8","C9"]
const parts=[]
function gate(model,...pins) {
  const out="y"+parts.length
  parts.push({ref:"p"+parts.length,model,in:pins,out})
  return out
}
const not=x=>gate("NOT",x)
const or=(x,y)=>gate("OR",x,y)
function byte(w,c) {
  const low=or(w,c)
  const wrong=gate("XOR","WINDOW",not(low))
  const lostRead=gate("AND","READ",or(not(w),c))
  return or(wrong,lostRead)
}
const bad=or(byte("W8","C8"),byte("W9","C9"))
// Async loss of proof. ARM is a one-time edge before the first monitored event.
// This is a verification model, not a circuit accepting combinational glitches.
const valid=gate("DFF_EN","ONE","ARM","ZERO","ZERO",gate("AND",bad,"APERTURE"))
const idle={W8:1,W9:1,C8:1,C9:1,READ:0,WINDOW:0}
function proof(trace,raw=false,history=null) {
  const events=[{...idle,ONE:1,ZERO:0,ARM:0,APERTURE:0},{ARM:1},{ARM:0,APERTURE:Number(raw)}]
  for (const v of trace) {
    events.push(v)
    if (!raw) events.push({APERTURE:1},{APERTURE:0})
  }
  events.push(idle)
  const r=[...sampleCircuit({inputs,parts,events},[bad,valid])]
  assert.equal(r[2][valid],1)
  assert.equal(r.at(-1)[bad],0)
  if (history) trace.forEach((_,i)=>history.push(r[4+i*3][valid]))
  return r.at(-1)[valid]===1
}

// A local series switch can only inhibit, never drive. Evaluate the command
// after a stored mismatch, allowing one more event in the slow path.
function restarts(trace,history,lag) {
  return [8,9].some(chip=>{
    const writes=trace.map((p,i)=>!p["W"+chip] && !p["C"+chip] && (i<=lag || history[i-1-lag]===1))
    return writes[0] && !writes[1] && writes[2]
  })
}

export function checkStack({guarded,normal,write,simulate,script,falls}) {
  const drop=["A","B","PF_n"].map(line=>{
    const r=simulate([...script().slice(0,10),{LOE_n:1},{[line]:0}])
    const before=r.findLast(v=>v[line]===1)
    assert.deepEqual([before.SEL_n,before.PWE_n,before.LOE_n,before.raw],[0,1,1,1])
    assert.equal(r.at(-1).PWR,0)
    return r.at(-1).SEL_n
  })
  assert.deepEqual(drop,Array(3).fill(Number(guarded)))
  let starts=0, oldCount=0
  for (const cut of [0,1]) for (const half of [0,1,2]) {
    const r=simulate(script({cut,half,event:[{STOP:0},{},{STOP:1}]}))
    const at=r.findIndex(v=>v.STOP===0)
    assert.equal(at,8+3*cut+half)
    if (at>8) oldCount+=falls(r,at)
    starts+=falls(r)
  }
  console.log("G3",guarded,"SEL_n",drop,"STOP before GRANT",starts,"old filter",oldCount)
  assert.equal(oldCount,guarded?0:5)
  assert.equal(starts,guarded?0:6)
  if (!guarded) return
  const command=normal.slice(write,write+3)
  assert(command.every(v=>v.raw===0 && v.SEL_n===0))
  assert.equal(normal[write+3].TICK,1)
  assert.equal(normal.at(-1).SEEN,1)
  const good=command.map(v=>({...idle,WINDOW:1,W8:v.raw,W9:v.raw,C8:v.SEL_n,C9:v.SEL_n}))
  const checks={healthy:proof(good) && observed(normal)}
  let board=0, last=0, missing=0, repeat=0, split=0, fast=0, slow=0
  // Opens on a shared line or a single branch. Receiver-side high bias, ideal isolation.
  for (const wires of [["W8","W9"],["C8","C9"],["W8"],["W9"],["C8"],["C9"]])
    for (let a=0;a<3;a++) for (let b=a+1;b<=3;b++) {
      const trace=structuredClone(good)
      for (let i=a;i<b;i++) for (const n of wires) trace[i][n]=1
      const pins=normal.map((v,i)=>{
        const p=trace[i-write]
        return p?{...v,WE_n:p.W8|p.C8,other:p.W9|p.C9}:v
      })
      assert(!observed(pins))
      board+=pins.at(-1).SEEN
      last+=Number(!pins[write+2].WE_n && !pins[write+2].other)
      const words=pins.slice(write,write+3)
      missing+=Number(words.every(v=>v.WE_n && v.other))
      repeat+=Number(falls(pins)>1 || falls(pins.map(v=>({WE_n:v.other})))>1)
      split+=Number(words.some(v=>v.WE_n!==v.other))
      const history=[]
      checks[wires+"@"+a+"-"+b]=proof(trace,false,history)
      fast+=Number(restarts(trace,history,0))
      slow+=Number(restarts(trace,history,1))
    }
  console.log("opens", {board,last,missing,repeat,split})
  assert.deepEqual([board,last,missing,repeat,split],[36,18,2,6,24])
  assert.deepEqual([fast,slow],[0,6])
  console.log("restart with local inhibit, immediate / one event late",fast,slow)
  // One stable read event with no TICK. Drops are local to the pin after the tap.
  const read={...idle,C8:0,C9:0,READ:1}
  assert(proof([read]))
  // Even a healthy transition can clear proof without an observation aperture.
  assert(!proof([read],true))
  for (const key of ["W8","W9","C8","C9"]) {
    const fault={...read,[key]:1-read[key]}
    checks["read-"+key]=proof([read,fault,read])
    // A return shorted to the command hides the event, even from a continuous checker.
    assert(proof([read,{...fault,[key]:read[key]},read]))
  }
  // A real propagation delay also looks like an open. Blanking that event hides the fault.
  const lag=[{...good[0],W9:1},...good.slice(1)]
  assert(!proof(lag))
  assert(proof(lag.slice(1)))
  checkJournal(checks)
}
