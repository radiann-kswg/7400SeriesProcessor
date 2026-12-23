// Run in 7400SeriesEmulator. Inputs are settled logic levels, not analogue waveforms.
import {fileURLToPath,pathToFileURL} from "node:url"
import {execFileSync} from "node:child_process"
const {digital}=await import(pathToFileURL("emulator/fixture.mjs"))
const check=digital()
const links=JSON.parse(execFileSync(process.env.PYTHON||"python",
  ["-B",fileURLToPath(new URL("cutoff.py",import.meta.url)),"--pins"],{encoding:"utf8"}))

export function board(fault) {
  // 7400 is only the binary NAND truth table of 74132. The model has no hysteresis.
  const parts=(links[fault]??links.none).map(p=>({...p,part:"74x00"}))
  function chip(ref,part,s) {
    const pins=s.split(" ")
    if(pins.length!==14) throw Error(ref)
    parts.push({ref,part,pins:Object.fromEntries(pins.map((v,i)=>[i+1,v]))})
  }
  // U5 pin 12 forced high externally by OR. Other power-window inputs folded into VALID.
  chip("MON","74x11","PF_n A RAW VCC VCC NC GND NC GND GND GND RAW B VCC")
  parts.push({gate:"Or",a:"RAW",b:"STUCK",y:"PWR"})
  chip("CTRL","74x11","PWR VALID SAFE ON_TIME RC_OK LIVE GND GO TOKEN UNUSED WE_n SAFE VCC VCC")
  // Accepted single grant after initial journal verification. No re-arm clock on recovery.
  chip("ARM","74x74",`LIVE VCC GRANT VCC TOKEN NC GND NC ${fault==="retry"?"NC":"RC_OK"} VCC PREARM VCC READY VCC`)
  if(fault==="retry") parts.push({gate:"And",a:"VCC",b:"READY",y:"RC_OK"})
  parts.push({gate:"Or",a:"PULSE",b:"USED",y:"NEXT"})
  chip("WRITE","74x74","LIVE GO TICK VCC PULSE WE_n GND UNUSED USED VCC TICK NEXT SAFE VCC")
  return parts
}

const rows=[]
for (let bits=0;bits<8;bits++) for (const STUCK of [0,1]) for(const stopped of [0,1])
for(const phase of ["before","active","end","hot"]) {
  const s={STUCK,A:1,B:1,PF_n:1,VALID:0,ON_TIME:1,GRANT:0,TICK:0,HOT:1,PREARM:0}
  const sample=(change,we,ok)=>{Object.assign(s,change); rows.push({...s,WE_n:we,RC_OK:ok})}
  sample({},1,0); sample({VALID:1,HOT:0},1,0)
  sample({PREARM:1},1,1); sample({PREARM:0},1,1)
  sample({GRANT:1},1,1); sample({GRANT:0},1,1)
  const trip={A:bits>>2,B:(bits>>1)&1,PF_n:bits&1,HOT:+(phase==="hot")}
  const ok=+(bits===7 && phase!=="hot")
  if (phase==="before") sample(trip,1,ok)
  const active=+(phase!=="before"||ok)
  sample({TICK:1},1-active,active)
  sample({TICK:phase==="end"?0:stopped},1-active,active)
  if (phase==="end") sample({...trip,TICK:1},1,ok)
  else sample(trip,1-(active&&ok),ok)
  if (!ok) {
    sample({A:1,B:1,PF_n:1,HOT:0},1,0)
    sample({TICK:0,GRANT:1},1,0); sample({TICK:1},1,0)
  } else {
    sample({TICK:0},+(phase==="end"),1)
    sample({TICK:1},1,1); sample({TICK:0},1,1); sample({TICK:1},1,1)
  }
}
const inputs="STUCK A B PF_n VALID ON_TIME GRANT TICK HOT PREARM".split(" ")
const suite={id:"cutoff",inputs,outputs:["WE_n","RC_OK"],rows}
check(suite,board("none"))
for (const bad of ["omit_pf","bypass","retry"]) check(suite,board(bad),true)
console.log(rows.length,"rows PASS, three negative controls detected")


// U8.12/6 are NORs of three active-high fault indications per bank.
// Exercise all seven upstream signals with U5.12 stuck high.
const upstream=board("none"), faults=[]
const pins=["AL_n","AV_n","AR_n","BL_n","BV_n","BR_n","PF_n"]
for(const [i,y] of ["A","B"].entries()) {
  const [a,b,c]=pins.slice(3*i)
  upstream.push({gate:"Or",a,b,y:y+"1"},{gate:"Or",a:y+"1",b:c,y:y+"2"},
    {gate:"Not",a:y+"2",y})
}
for(let mask=0;mask<128;mask++) {
  const s={VALID:0,ON_TIME:1,STUCK:1,PREARM:0,GRANT:0,TICK:0,HOT:1}
  const set=bits=>pins.forEach((key,i)=>{s[key]=((bits>>i)&1)^+(key==="PF_n")})
  const row=(change,we,ok)=>{Object.assign(s,change); faults.push({...s,WE_n:we,RC_OK:ok})}
  set(0); row({},1,0); row({VALID:1,HOT:0},1,0); row({PREARM:1},1,1)
  row({PREARM:0,GRANT:1},1,1); row({GRANT:0,TICK:1},0,1)
  set(mask); row({},+(mask!==0),+(mask===0))
  set(0); row({TICK:0},+(mask!==0),+(mask===0)); row({TICK:1},1,+(mask===0))
}
check({id:"monitor",inputs:inputs.slice(0,1).concat(pins,inputs.slice(4)),outputs:suite.outputs,rows:faults},upstream)
console.log(faults.length,"rows PASS, all seven monitor inputs")
