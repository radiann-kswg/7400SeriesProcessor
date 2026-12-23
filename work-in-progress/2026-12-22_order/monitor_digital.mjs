// Run after the historical 7896840 tests. The d6370a8 comparator outputs are LOW when good.
import {board} from "./cutoff_digital.mjs"
import {pathToFileURL} from "node:url"
const {digital}=await import(pathToFileURL("emulator/fixture.mjs"))
const check=digital()
const signals=["AR","AV","AL","PA","BR","BV","BL","PB"]
function circuit(fault) {
  const parts=board("none").filter(p=>p.ref!=="MON" && p.ref!=="TX" && p.y!=="PWR")
  // Keep the first Schmitt inverter for HOT. Replace two NANDs with a 3-input AND.
  parts.find(p=>p.ref==="RX").pins=Object.fromEntries(
    "VCC HOT TRIP_n GND GND NC GND NC GND GND NC GND GND VCC".split(" ").map((v,i)=>[i+1,v]))
  const a=fault==="forgetA"?"VCC":"PWR", b=fault==="ignoreB"?"VCC":"PERMIT_B"
  const src=fault==="noStop"?"VCC":"SOURCE_OK"
  const pins=[a,b,"ALT",src,"VCC","PERMIT_B","GND","NC","GND","GND","GND","READY","TRIP_n","VCC"]
  parts.push({ref:"CLEAR",part:"74x11",pins:Object.fromEntries(pins.map((v,i)=>[i+1,v]))})
  if (fault==="retry") parts.find(p=>p.ref==="CTRL").pins[5]="READY"
  // U8.1 and U5.1 are independent 4-input NORs. HA/HB model forced-high outputs.
  for (const [key,y] of [["A","PWR"],["B","ALT"]]) {
    const pf=fault==="shared"?"PB":"P"+key
    parts.push({gate:"Or",a:key+"R",b:key+"V",y:key+"1"},
      {gate:"Or",a:key+"L",b:pf,y:key+"2"},
      {gate:"Or",a:key+"1",b:key+"2",y:key+"3"},
      {gate:"Not",a:key+"3",y:key+"4"},
      {gate:"Or",a:key+"4",b:"H"+key,y})
  }
  return parts
}

const rows=[]
for (let mask=0;mask<16;mask++)
for (const fault of ["normal","U2lo","U7lo","PF_Alo","PF_Blo","U8hi","U5hi"])
for (const phase of ["before","during","end","hot"]) {
  const s={SOURCE_OK:1,VALID:0,ON_TIME:1,GRANT:0,TICK:0,HOT:1,PREARM:0,
    HA:+(fault==="U8hi"),HB:+(fault==="U5hi")}
  function drive(bits) {
    signals.forEach((pin,i)=>{
      const stuck=(fault==="U2lo"&&i<3)||(fault==="U7lo"&&i>=4)||
        (fault==="PF_Alo"&&i===3)||(fault==="PF_Blo"&&i===7)
      s[pin]=stuck?0:(bits>>(i%4))&1
    })
  }
  function row(change,we,ok) {
    Object.assign(s,change)
    rows.push({...s,WE_n:we,RC_OK:ok})
  }
  drive(0)
  row({},1,0); row({HOT:0,VALID:1},1,0)
  row({PREARM:1},1,1); row({PREARM:0,GRANT:1},1,1); row({GRANT:0},1,1)
  const ok=+(mask===0 && phase!=="hot")
  if (phase==="before") {drive(mask); row({},1,ok)}
  const active=+(phase!=="before"||ok)
  row({TICK:1},1-active,active)
  if (phase==="end") row({TICK:0},0,1)
  drive(mask)
  row({TICK:1,HOT:+(phase==="hot")},+(phase==="end"||!ok),ok)
  // Permit raw inputs to recover while both clocks are stopped. Try another grant.
  drive(0)
  row({HOT:0,TICK:0},+(phase==="end"||!ok),ok)
  row({TICK:1},1,ok)
  if (!ok) {
    row({GRANT:1,TICK:0},1,0); row({GRANT:0,TICK:1},1,0)
  }
}
const suite={id:"split",inputs:[...signals,"SOURCE_OK","HA","HB","VALID","ON_TIME","GRANT","TICK","HOT","PREARM"],
  outputs:["WE_n","RC_OK"],rows}
check(suite,circuit("none"))
for (const fault of ["shared","forgetA","ignoreB","retry"]) check(suite,circuit(fault),true)
console.log(rows.length,"rows PASS, shared PF, unilateral clear and automatic re-arm detected")

// These lag values are observations from monitor_spice.py, NOT Digital delays.
// Five us after converter stop its output capacitors still keep both permits high.
const stop=[]
for (const lag of [22.53526,16.73525,12.42877]) for (const warned of [0,1]) {
  const s={...Object.fromEntries(signals.map(n=>[n,0])),HA:0,HB:0,VALID:0,
    ON_TIME:1,GRANT:0,TICK:0,HOT:1,PREARM:0,SOURCE_OK:1}
  function row(change,we,ok) {
    Object.assign(s,change)
    stop.push({...s,WE_n:we,RC_OK:ok})
  }
  // Hold permissions low at power up, including a premature PREARM edge.
  row({AR:1,BR:1},1,0); row({HOT:0,PREARM:1},1,0)
  row({AR:0,BR:0,PREARM:0,VALID:1},1,0)
  row({PREARM:1},1,1); row({PREARM:0,GRANT:1},1,1)
  row({GRANT:0,SOURCE_OK:1-warned},1,1-warned)
  if (!(lag>5)) throw Error("refresh event order")
  row({TICK:1},warned,1-warned)  // H is mandatory. The unwarned L is a counterexample.
  row({AV:1,BV:1},1,0)
  row({AV:0,BV:0,SOURCE_OK:1,TICK:0,GRANT:1},1,0)
  row({GRANT:0,TICK:1},1,0)
}
const stopped={...suite,id:"source",rows:stop}
check(stopped,circuit("none"))
check(stopped,circuit("noStop"),true)
console.log(stop.length,"rows, reproduced three unwanted starts without prior stop signal")
