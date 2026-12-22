const guarded=process.argv.includes("guarded")
// Independent time limit on the actual active-low output. No TICK or WATCH edge needed.
export function seriesHarness(code) {
  if (guarded) {
    // Extend the external fault memory from PREARM. No change to the pre-arm test.
    code=code.replace("seen.READY===0)", "seen.READY===0 || seen.STOP===0)")
      .replace("i>8&&v[n]===0","i>=8&&v[n]===0")
      .replace("if (n==='STOP' && s.cut<2) return false","if (n==='STOP') return r[at].WE_n===0 || falls(r,at)>0")
  }
  return code
    .replace("  for (const p of fault.split?",`  if (chips.some(p=>p.ref==='G2')) put('NAND',[fault.openA?'GND':fault.shortA?'VCC':'PULSE',fault.openB?'GND':fault.shortB?'VCC':'OPEN'],'WE_n')
  for (const p of fault.split?`)
    .replace("const INPUTS=[","const INPUTS=['HOT2',")
    .replace("let seen={DRIVE:0}","let hot2=0, age2=0, idle2=0, seen={DRIVE:0}")
    .replace("if (next!==hot || now!==log)",`if (seen.SENSE===1) {age2++;idle2=0} else if (++idle2>=OFF) age2=0
      const limit2=fault.rc2==='low'?0:fault.rc2==='high'?1:fault.rc2==='fast'?Number(seen.SENSE===1):Number(age2>=LIMIT || (hot2 && idle2<OFF))
      if (next!==hot || now!==log || limit2!==hot2)`)
    .replace("hot=next;log=now","hot2=limit2;hot=next;log=now")
    .replace("{HOT:hot,LOG:log}","{HOT:hot,HOT2:hot2,LOG:log}")
}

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
import {observed,checkJournal} from "./pulse_proof.mjs"
import {pathToFileURL} from "node:url"
export async function compareSelect({chips,paired,boot,script,run,falls,longest,PROBES,INPUTS,SCENES,wrong},variant) {
  const pair=variant==="pair"
  const series=variant==="series", tick=series||variant==="tick_live"
  assert(!guarded || series)
  const init=pair||series, prepare=s=>init?boot(s):s
  assert(tick||["pair","claude","feedback","fire"].includes(variant))
  if (pair) chips.splice(0,chips.length,...paired)
  else {
    function add(ref,part,line) {
      chips.push({ref,part,pins:Object.fromEntries(line.split(" ").map((p,i)=>[i+1,p]))})
    }
    if (tick) {
      add("Y1","74x74",`VCC FD_n TICK ${series?"SAFE_B":"LIVE"} OPEN_n NC1 GND DONE_n NC2 VCC OPEN VCC INIT_n VCC`)
      add("Y2","74x132",`${series?"FB":"FIRE"} DONE_n FD_n PWE_n WE_n RD_n GND SELH OPEN_n RD_n SEL_n SELH VCC VCC`)
      Object.assign(chips.find(p=>p.ref==="RX").pins,{12:"OPEN_n",13:"VCC",11:"OPEN"})
      if (series) {
        // Two normally open pull-down switches in series. Keep the old WA_n feedback local.
        chips.find(p=>p.ref==="U2").pins[6]="WA_n"
        chips.find(p=>p.ref==="U7").pins[11]="WA_n"
        chips.find(p=>p.ref==="U6").pins[12]="OPEN"
        add("B1","74x74","KEEP2 NEW_B GRANT VCC PASS2 NC GND NEW_B NC VCC GRANT INIT_n INIT_n VCC")
        chips.find(p=>p.ref==="U1").pins[12]="INIT_n"
        chips.find(p=>p.ref==="U2").pins[12]="DA"
        add("G3","74x11","INIT_n NEXT GND GND GND NC GND NC GND GND GND DA VCC VCC")
        Object.assign(chips.find(p=>p.ref==="X2").pins,{4:"OPEN",5:"PREARM",6:"OPEN_CLK"})
        Object.assign(chips.find(p=>p.ref==="Y1").pins,{11:"OPEN_CLK",12:"INIT_n"})
        add("G1","74x11","STOP INIT_n LOG SAFE2 FIX KEEP2 GND SAFE_B SAFE2 TRIP2_n ON_TIME SAFE2 PWR VCC")
        add("G2","74x132","FIRE PASS2 nFB nFB VCC FB GND TRIP2_n HOT2 VCC SENSE WE_n VCC VCC")
        if (guarded) {
          const wire=(ref,pins)=>Object.assign(chips.find(p=>p.ref===ref).pins,pins)
          wire("G3",{3:"PWE_n",4:"WE_n",5:"PWR",6:"RDW",9:"PWE_n",10:"PWR",11:"VCC",8:"RDC"})
          wire("Y2",{4:"RDW",5:"VCC"})
          wire("X2",{9:"WE_n",10:"SEL_n",8:"WS_n"})
          add("Z1","74x74","VCC WS_n TICK INIT_n CAUGHT_n NC GND NC SEEN CAUGHT_n GND GND INIT_n VCC")
          add("R1","74x74","RDC SEL_n TICK VCC BAD1 NC GND BADR_n NC VCC TICK BAD1 RDC VCC")
          PROBES.push("SEEN","BADR_n","RDW","RDC")
        }
      }
    } else {
      add("Y1","74x74","RESP WE_n TRACK VCC OPEN NC1 GND DONE_n NC2 VCC WE_n VCC INIT_n VCC")
      add("Y2","74x132","OPEN DONE_n OW_n PWE_n WE_n RD_n GND SELH OW_n RD_n SEL_n SELH VCC VCC")
      if (variant!=="claude") chips.find(p=>p.ref==="U7").pins[13]="WE_n"
      if (variant==="fire") chips.find(p=>p.ref==="Y1").pins[3]="FIRE"
    }
  }
  PROBES.push(pair?"CE2":"SEL_n")
  if (series) PROBES.push("SENSE","OPEN","WA_n","PASS2","SAFE_B")
  const s=prepare(script())
  const valid=r=>r.map(v=>{
    const sel=pair?v.CE2:v.SEL_n===1?0:v.SEL_n===0?1:"X"
    const WE_n=sel===0 || v.WE_n===1?1:sel===1 && v.WE_n===0?0:"X"
    // Common nets in this bench. Tests below break one chip's observation separately.
    return {...v,raw:v.WE_n,WE_n,other:WE_n}
  })
  const normal=valid(run(s,{fault:{}}))
  const write=normal.findIndex(v=>!v.WE_n)
  assert(write>8 && falls(normal)===1 && longest(normal)===3)
  // D141: when only LINK opens, the selected write must finish at the next TICK.
  // A check for extra falling edges alone would miss a truncated pulse.
  let active=0
  for (const scene of SCENES.離脱) {
    const r=valid(run(prepare(script(scene)),{fault:{}}))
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
  if (guarded && process.argv[5]==="arm") {
    const {earlyArm}=await import("./early_arm.mjs")
    return earlyArm({simulate:(t,memory)=>valid(run(prepare(t),{fault:{},memory})),script,falls})
  }
  if (series && process.argv[5]==="stack") {
    const {checkStack}=await import("./stack_check.mjs")
    return checkStack({guarded,normal,write,simulate:t=>valid(run(prepare(t),{fault:{}})),script,falls})
  }
  const checks={healthy:observed(normal)}
  const rejected=(key,r)=>{ if (tick) checks[key]=observed(r) }
  if (tick) {
    assert(checks.healthy)
    rejected("other-byte",normal.map(v=>({...v,other:1})))
    rejected("unobserved",normal.map(({other,...v})=>v))
    rejected("missing",normal.map(v=>({...v,WE_n:1,other:1})))
    if (process.argv[5]==="precheck") {
      // I3: an undetected bypass presents exactly the healthy input trace.
      // At the end of the low test PREARM has not yet enabled PWR fault memory.
      const pre=s.findIndex(e=>e.PREARM===1), fire=s.findIndex(e=>e.FIRE===1)
      assert(pre>0 && pre<fire && s[fire+1].TICK===1)
      for (const k of [pre,fire,fire+1,fire+2]) {
        const inject=(down,up)=>valid(run([...s.slice(0,k),down,up,...s.slice(k)],{fault:{}}))
        const hidden=inject({},{})
        assert.equal(falls(hidden),1)
        for (const line of ["A","B"]) {
          const held=inject({[line]:0,LINK:0},{[line]:1,LINK:1})
          const momentary=inject({[line]:0},{[line]:1})
          assert(held.every(v=>v.WE_n===v.other && [0,1].includes(v.WE_n)))
          assert.equal(falls(momentary),Number(k===pre || k>fire+1))
          assert.equal(falls(held),Number(k>fire+1))
          assert.equal(longest(held),Number(k>fire+1))
          rejected(line+"@"+k,held)
        }
        console.log("I3",variant,k,"hidden",falls(hidden),"latched",Number(k>fire+1))
      }
      checkJournal(checks)
      return
    }
  }
  const hits={outside:new Map(),beforeFire:new Map(),early:new Map(),late:new Map(),wide:new Map(),short:new Map(),x:new Map()}
  const fixed={pins:0,packages:0,rc:0,bad:[],missing:0}
  const latent="RX.2=L RX.3=H RX.4=H RX.6=L RX.8=H RX.9=L U1.11=H U1.11=L U1.13=L U1.1=H U1.2=H U1.5=H U1.8=H U4.11=H U4.13=H U4.2=H U4.3=H U4.4=H U4.6=H U4.8=H U5.12=H U5.13=H U6.11=L U6.12=L U7.5=H W3.13=H W3.9=H X1.13=H X1.1=H X1.3=H X1.6=H low".split(" ")
  const extra="U2.6=L U2.5=L U7.9=H U7.6=H U1.all=H W3.all=H RX.all=H U6.all=L U2.all=L".split(" ")
  const targets=new Set([...latent,...extra])
  const cases=Object.values(SCENES).flat()
  if (series && process.argv[5]==="digital") {
    const {digital}=await import(pathToFileURL("emulator/fixture.mjs"))
    const check=digital()
    const parts=[{gate:"And",a:"A",b:"B",y:"AB_MON"},{gate:"And",a:"AB_MON",b:"PF_n",y:"PWR"},
      {gate:"And",a:"PULSE",b:"OPEN",y:"SINK"},{gate:"Not",a:"SINK",y:"WE_n"},
      ...chips.map(p=>({...p,part:p.part==="74x132"?"74x00":p.part}))]
    const rows=[{},...cases.filter((_,i)=>i%9===4)].flatMap(scene=>run(prepare(script(scene)),{fault:{}}))
      .map(({LINK,...pins})=>pins)
    const suite={id:"series",inputs:INPUTS,outputs:PROBES,rows}
    check(suite,parts)
    for (const [ref,pin] of [["G1",1],["B1",2],["G2",9]])
      check(suite,parts.map(p=>p.ref===ref?{...p,pins:{...p.pins,[pin]:"GND"}}:p),true)
    console.log("Digital",rows.length,"3 negative controls")
    return
  }
  const failures=[]
  const audit=process.argv[5]==="latent"
  const sweep=process.argv[5]==="sweep"
  let scanned=0, ordinal=0
  assert.equal(targets.size,41)
  function challenge(key,o) {
    const broken={}
    for (const [kind,group] of Object.entries(SCENES)) {
      for (const scene of group) {
        const r=valid(run(prepare(script(scene)),o))
        const invalid=wrong(r,scene), unknown=r.some(v=>v.WE_n!==1 && v.WE_n!==0)
        if (invalid) broken.invalid=(broken.invalid??0)+1
        if (unknown) broken.unknown=(broken.unknown??0)+1
        if (invalid || unknown) broken[kind]=(broken[kind]??0)+1
      }
    }
    scanned++
    if (Object.keys(broken).length) failures.push([key,broken])
  }
  let runs=0
  function inspect(key,o,kind) {
    if (audit || sweep) {
      if (audit?targets.has(key):ordinal++%4===Number(process.argv[6])) challenge(key,o)
      return
    }
    fixed[kind]++
    const r=valid(run(s,o))
    if (falls(r)>1||longest(r)>4) fixed.bad.push(key)
    if (!falls(r)) { fixed.missing++; rejected(key,r) }
    if (kind!=="pins") return
    const fault={...o.fault,late:true}
    for (let k=init?6:4;k<=s.length;k++) {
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
      if (falls(rows) && longest(rows)<3) { mark("short"); rejected(key+"@"+k,rows) }
      if (tick && !falls(rows)) rejected(key+"@"+k,rows)
      if (rows.some(v=>![0,1].includes(v.WE_n))) mark("x")
    }
  }
  for (const p of chips) for (const pin of [...Object.keys(p.pins),"all"]) {
    if (["VCC","GND","NC","INIT0_n"].includes(p.pins[pin])) continue
    for (const v of [0,1]) inspect(p.ref+"."+pin+"="+"LH"[v],
      {fault:{ref:p.ref,pin,v,all:pin==="all"}},pin==="all"?"packages":"pins")
  }
  for (const mode of ["low","high","fast"]) inspect(mode,{fault:{},mode},"rc")
  if (sweep && series) {
    for (const rc2 of ["low","high","fast"]) inspect("second-"+rc2,{fault:{rc2}},"rc")
    for (const key of ["shortA","shortB","openA","openB"]) inspect(key,{fault:{[key]:true}},"switch")
  }
  if (audit || sweep) {
    if (audit) assert.equal(scanned,41)
    if (!scanned) throw Error("no cases")
    console.log(variant,scanned,cases.length*scanned,JSON.stringify(failures))
    if (series) assert.equal(failures.length,0)
    return
  }
  console.log(variant,fixed,runs)
  for (const [k,m] of Object.entries(hits)) console.log(k,m.size,(k==="short"?[]:[...m]).map(([p,n])=>p+"("+n+")").join(" "))
  if (tick) {
    assert.equal(hits.short.size,series?66:40)
    checkJournal(checks)
  }
  assert.equal(runs,79*fixed.pins)
  assert.deepEqual([fixed.pins,fixed.packages,fixed.rc],guarded?[416,44,3]:series?[368,40,3]:tick?[294,32,3]:pair?[348,36,3]:[variant==="claude"?290:292,32,3])
  assert.deepEqual(fixed.bad,variant==="claude"?["U7.11=H"]:[])
  assert.equal(hits.outside.size,0)
  assert.equal(hits.x.size,0)
  if (pair||tick) assert.equal(hits.early.size+hits.late.size+hits.wide.size,0)
}
