// 7400SeriesEmulator root. Use the reviewed d6370a8 harness without changing its files.
import {readFileSync} from "node:fs"
import {createHash} from "node:crypto"
import {resolve} from "node:path"
import {pathToFileURL,fileURLToPath} from "node:url"
import assert from "node:assert/strict"
const path=resolve(process.argv[2] ?? "../7400SeriesProcessor/work-in-progress/2026-12-22_cutoff_fault/check_fault.mjs")
const readSource=file=>readFileSync(file,"utf8").replaceAll("\r\n","\n")
const src=readSource(path)
assert.equal(createHash("sha256").update(src).digest("hex"),
  "25869ac8d71166f85f2960d8f34828410a385e05eae99df754cd0fda57e2e949")
process.argv[2]=fileURLToPath(new URL(".",import.meta.url))
assert.equal(createHash("sha256").update(readSource(new URL("netlist.py",pathToFileURL(path)))).digest("hex"),
  "6637940f822acfff6c9f2fed516c46d32d0aa21778996658ebc5932d39add5a5")
const body=src.toString().split("function classify(")[0].replaceAll("import.meta.url", JSON.stringify(pathToFileURL(path).href))
const compareMode=process.argv[3]==="compare"
const {seriesHarness,lateHarness,compareSelect}=await import("./select_compare.mjs")
const series=compareMode && process.argv[4]==="series"
const model=series?seriesHarness(body):body
const api=(compareMode?lateHarness(model):model)+"\nexport {chips,split,faults,run,script,judge,longest,falls,SCENES,wrong,INPUTS,PROBES}"
const {chips,split,faults,run,script,judge,longest,falls,SCENES,wrong,INPUTS,PROBES}=
  await import("data:text/javascript;base64,"+Buffer.from(api).toString("base64"))
const pinFaults=faults.filter(f=>!f.chip)
const packageFaults=faults.filter(f=>f.chip===true)
const normal=script()
function unsafe(f) {
  const r=run(normal,f.o)
  return falls(r)>1 || longest(r)>4
}
const pins=pinFaults.filter(unsafe), packages=packageFaults.filter(unsafe)
assert.deepEqual([pinFaults.length,pins.length,packageFaults.length,packages.length],[253,15,28,3])
console.log("baseline",pins.map(f=>f.name).join(" "),packages.map(f=>f.name))
const defects=[...pins,...packages]
assert.deepEqual(pins.map(f=>f.name),"U2.2=H U2.5=L U2.6=L U2.8=H U2.9=L U2.11=L U2.11=H U2.12=L U2.13=L U6.4=L U6.5=L U6.6=L U7.8=H U7.10=H U7.11=H".split(" "))
// A missing write is safe only if not treated as success. A wrong address or extra
// WE pulse is never acceptable, even if a readback happens to return the same word.
// After A and B stabilize, give one inhibited edge to clear stale feedback.
const boot=s=>[...s.slice(0,2),{GRANT:1,TICK:1},{GRANT:0,TICK:0},...s.slice(2)]
const reference=run(boot(normal))
assert.equal(falls(reference),1)
function compare(options) {
  const r=run(normal,options)
  if (r.length!==reference.length) return true
  return r.some((v,i)=>v.WE_n===0 && reference[i].WE_n!==0) || falls(r)>1
}
// The old U2.6 and U7.11 now share WA_n only. No parallel output drivers.
function build() {
  const parts=structuredClone(split)
  const set=(ref,changes)=>Object.assign(parts.find(p=>p.ref===ref).pins,changes)
  const add=(ref,part,line)=>{
    const v=line.split(" ")
    assert.equal(v.length,14)
    parts.push({ref,part,pins:Object.fromEntries(v.map((p,i)=>[i+1,p]))})
  }
  set("U1",{12:"INIT_n"})
  set("U2",{6:"WA_n",12:"DA"})
  add("INIT","74x11","INIT_n NEXT LOE_n RESP FIRE ACK_B GND NC GND GND GND DA VCC VCC")
  set("U7",{11:"WA_n"})
  add("B2","74x74","LIVE GO_B TICK VCC PULSE_B WB_n GND UNUSED_B USED_B VCC TICK DB SAFE VCC")
  add("B7","74x11","NEXT_B INIT_n ACK_B TRACK TOKEN ACCEPT_B GND GO_B ACCEPT_B UNUSED_B WB_n DB VCC VCC")
  set("X2",{4:"USED_B",5:"PULSE_B",6:"NEXT_B",9:"WA_n",10:"WB_n",8:"WE_n"})
  // Watch the actual command, not U2.5. Otherwise U2.5 low also blinds both timers.
  set("RX",{11:"DRIVE",12:"WE_n",13:"VCC"})
  set("W1",{2:"DRIVE"})
  // Do not allow the final OR to authorize a write on its own.
  // Assume both original SRAM enables active throughout (most permissive).
  add("SEL","74x11","LOE_n PWE_n PULSE PULSE_B LIVE WRITE GND CE2 ANY VCC INIT_n READ WE_n VCC")
  set("U6",{11:"ANY",12:"READ",13:"WRITE"})
  return parts
}
normal.splice(0,normal.length,...boot(normal))
const paired=build()
if (compareMode) {
  await compareSelect({chips,paired,boot,script,run,falls,longest,PROBES,INPUTS,SCENES,wrong},process.argv[4])
  process.exit()
}
chips.splice(0,chips.length,...paired)
PROBES.push("WA_n","WB_n","PULSE_B","USED_B","READ","CE2","WRITE")
function fresh(o={}) {return {...o,fault:{...o.fault}}}  // harness caches by fault identity
const base=judge(fresh())
assert(base.hidden && Object.values(base.bad).every(n=>!n))
console.log("healthy",Object.values(SCENES).flat().length)
const bad=defects.filter(f=>compare(fresh(f.o)))
assert.deepEqual(bad.map(f=>f.name),[])
const effective=r=>r.map(v=>{
  assert(v.CE2===0 || v.WE_n===1 || (v.CE2===1 && v.WE_n===0))
  return {...v,WE_n:v.CE2?v.WE_n:1}
})
const ok=run(normal,fresh())
const omitted=defects.filter(f=>!falls(effective(run(normal,fresh(f.o))))).map(f=>f.name)
console.log("omitted in original defects",omitted.join(" "))
assert.equal(falls(effective(ok)),1)
assert(ok.some(v=>v.READ && v.CE2 && v.WE_n))
const common={fault:{ref:"X2",pin:"8",v:0}}
const combined=run(normal,common)
assert(longest(combined)>4 && effective(combined).every(v=>v.WE_n===1))
const unknown=[],masked=[]
const risk=[],blocked=[],lost=[]
let count=0
for (const p of chips) for (const pin of [...Object.keys(p.pins),"all"]) {
  if (["VCC","GND","NC","INIT0_n"].includes(p.pins[pin])) continue
  for (const v of [0,1]) {
    const name=p.ref+"."+pin+"="+"LH"[v]
    const o={fault:{ref:p.ref,pin,v,all:pin==="all"}}
    const r=run(normal,o)
    count++
    if (r.some(v=>![0,1].includes(v.CE2)||![0,1].includes(v.WE_n))) masked.push(name)
    if (r.some(v=>v.CE2!==0 && v.WE_n!==1 && (v.CE2!==1||v.WE_n!==0))) {
      unknown.push(name)
      continue
    }
    const unsafeWrite=vs=>vs.some(x=>!x.WE_n && (!x.FIRE || !x.PROBE || !x.LOE_n || x.PWE_n))||
      falls(vs)>1 || longest(vs)>4
    if (unsafeWrite(r)) blocked.push(name)
    if (unsafeWrite(effective(r))) risk.push(name)
    if (!falls(effective(r))) lost.push(name)
  }
}
console.log({count,masked,unknown,blocked,risk,omitted:lost.length})
assert.equal(count,384)
assert.deepEqual(masked,["X1.12=H","X1.all=H"])
assert.deepEqual(blocked,["X2.8=L","X2.all=L"])
assert.equal(lost.length,193)
assert.deepEqual(unknown,[])
assert.deepEqual(risk,[])
const scenarios=Object.values(SCENES).flat()
const checks=[...defects.map(f=>fresh(f.o)),common,{fault:{ref:"X2",all:true,v:0}}]
assert.equal(checks.length*scenarios.length,13500)
for (const o of [fresh(),...checks]) {
  for (const scene of scenarios) {
    const r=run(boot(script(scene)),o)
    if(o.fault.ref!=="X2") assert(!wrong(r,scene))
    assert(!wrong(effective(r),scene),JSON.stringify({o,scene}))
  }
}
console.log("fault/scenario combinations",checks.length*scenarios.length)
// Check a real second implementation of the 74x74 in Digital v0.31.
if (process.argv[3]==="digital") {
  const {digital}=await import(pathToFileURL(resolve("emulator/fixture.mjs")))
  const check=digital()
  const parts=[{gate:"And",a:"A",b:"B",y:"AB_MON"},{gate:"And",a:"AB_MON",b:"PF_n",y:"PWR"},
    ...chips.map(p=>({...p,part:p.part==="74x132"?"74x00":p.part}))]
  const rows=[{},...scenarios.filter((_,i)=>i%9===4)].flatMap(s=>run(boot(script(s)),fresh()))
    .map(({LINK,...pins})=>pins)
  const suite={id:"pair",inputs:INPUTS,outputs:PROBES,rows}
  check(suite,parts)
  for(const [ref,pin] of [["X2",10],["SEL",9],["B2",2]]) {
    check(suite,parts.map(p=>p.ref===ref?{...p,pins:{...p.pins,[pin]:"VCC"}}:p),true)
  }
  console.log("Digital",rows.length,"rows, 3 negative controls")
}
