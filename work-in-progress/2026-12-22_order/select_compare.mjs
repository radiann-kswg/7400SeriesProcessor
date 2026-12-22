// Add a fault at a chosen event, using the same K/KN convention as d014f19.
// Do not change any gate when running the original fixed-fault tests.
export function lateHarness(code) {
  const replace=(a,b)=>{
    if (code.split(a).length!==2) throw Error(a)
    code=code.replace(a,()=>b)
  }
  replace("inputs=['VCC','GND',...INPUTS]","inputs=['VCC','GND',...INPUTS,'K','KN']")
  replace("VCC:1,GND:0,STOP:1","VCC:1,GND:0,K:1,KN:0,STOP:1")
  replace("    const get=pin=>stuck(pin)?",`    const late=(net,t)=>fault.v?put('OR',[net,'KN'],t):put('AND',[net,'K'],t)
    const get=pin=>stuck(pin)?fault.late?late(p.pins[pin],p.ref+'late'+pin):`)
  replace("if (stuck(pin) && p.pins[pin]!=='NC') put(","if (stuck(pin) && p.pins[pin]!=='NC') fault.late?late(p.ref+'cut'+pin,p.pins[pin]):put(")
  return code
}

import assert from "node:assert/strict"
export function compareSelect({chips,paired,boot,script,run,falls,longest,PROBES,SCENES},variant) {
  const pair=variant==="pair"
  assert(["pair","claude","feedback","fire"].includes(variant))
  if (pair) chips.splice(0,chips.length,...paired)
  else {
    function add(ref,part,line) {
      chips.push({ref,part,pins:Object.fromEntries(line.split(" ").map((p,i)=>[i+1,p]))})
    }
    add("Y1","74x74","RESP WE_n TRACK VCC OPEN NC1 GND DONE_n NC2 VCC WE_n VCC INIT_n VCC")
    add("Y2","74x132","OPEN DONE_n OW_n PWE_n WE_n RD_n GND SELH OW_n RD_n SEL_n SELH VCC VCC")
    if (variant!=="claude") chips.find(p=>p.ref==="U7").pins[13]="WE_n"
    if (variant==="fire") chips.find(p=>p.ref==="Y1").pins[3]="FIRE"
  }
  PROBES.push(pair?"CE2":"SEL_n")
  const s=pair?boot(script()):script()
  const valid=r=>r.map(v=>({...v,WE_n:(pair?v.CE2===0:v.SEL_n===1)?1:v.WE_n}))
  const normal=valid(run(s,{fault:{}}))
  const write=normal.findIndex(v=>!v.WE_n)
  assert(write>8 && falls(normal)===1 && longest(normal)===3)
  // D141: when only LINK opens, the selected write must finish at the next TICK.
  // A check for extra falling edges alone would miss a truncated pulse.
  let active=0
  for (const scene of SCENES.離脱) {
    const r=valid(run(pair?boot(script(scene)):script(scene),{fault:{}}))
    const at=r.findIndex(v=>v.LINK===0)
    assert(at>0)
    assert.equal(falls(r,at-1),0)
    if (r[at-1].WE_n!==0) continue
    active++
    const end=r.findIndex((v,i)=>i>=at && v.TICK===1 && r[i-1].TICK===0)
    assert(end>at && r.slice(at,end).every(v=>v.WE_n===0))
    assert(r.slice(end).every(v=>v.WE_n===1))
  }
  console.log("D141",variant,active,"active in",SCENES.離脱.length)
  assert.equal(active,6)
  if (process.argv[5]==="link") return
  const hits={outside:new Map(),beforeFire:new Map(),early:new Map(),late:new Map(),wide:new Map(),short:new Map(),x:new Map()}
  const fixed={pins:0,packages:0,rc:0,bad:[],missing:0}
  let runs=0
  function inspect(key,o,kind) {
    fixed[kind]++
    const r=valid(run(s,o))
    if (falls(r)>1||longest(r)>4) fixed.bad.push(key)
    if (!falls(r)) fixed.missing++
    if (kind!=="pins") return
    const fault={...o.fault,late:true}
    for (let k=pair?6:4;k<=s.length;k++) {
      runs++
      const rows=valid(run([...s.slice(0,k),{K:0,KN:1},...s.slice(k)],{fault}))
      const a=rows.findIndex((v,i)=>i>8&&v.PWE_n===0)
      const b=rows.findIndex((v,i)=>i>a&&v.PWE_n===1)
      const mark=t=>hits[t].set(key,(hits[t].get(key)??0)+1)
      if (falls(rows)>1 || rows.some((v,i)=>i>8&&v.WE_n===0&&(i<a||i>=b))) mark("outside")
      if (rows.some((v,i)=>v.WE_n===0 && i-(i>k?1:0)<write)) mark("early")
      if (rows.some((v,i)=>v.WE_n===0 && !v.FIRE && i-(i>k?1:0)<write)) mark("beforeFire")
      if (rows.some((v,i)=>v.WE_n===0 && i-(i>k?1:0)>=write+3)) mark("late")
      if (longest(rows)>4) mark("wide")
      if (falls(rows) && longest(rows)<3) mark("short")
      if (rows.some(v=>![0,1].includes(v.WE_n))) mark("x")
    }
  }
  for (const p of chips) for (const pin of [...Object.keys(p.pins),"all"]) {
    if (["VCC","GND","NC","INIT0_n"].includes(p.pins[pin])) continue
    for (const v of [0,1]) inspect(p.ref+"."+pin+"="+"LH"[v],
      {fault:{ref:p.ref,pin,v,all:pin==="all"}},pin==="all"?"packages":"pins")
  }
  for (const mode of ["low","high","fast"]) inspect(mode,{fault:{},mode},"rc")
  console.log(variant,fixed,runs)
  for (const [k,m] of Object.entries(hits)) console.log(k,m.size,(k==="short"?[]:[...m]).map(([p,n])=>p+"("+n+")").join(" "))
  assert.equal(runs,79*fixed.pins)
  assert.deepEqual([fixed.pins,fixed.packages,fixed.rc],pair?[348,36,3]:[variant==="claude"?290:292,32,3])
  assert.deepEqual(fixed.bad,variant==="claude"?["U7.11=H"]:[])
  assert.equal(hits.outside.size,0)
  assert.equal(hits.x.size,0)
  if (pair) assert.equal(hits.early.size+hits.late.size+hits.wide.size,0)
}
