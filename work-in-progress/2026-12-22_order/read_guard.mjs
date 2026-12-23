// 7400SeriesEmulator. Read interlock and 00..FF recovery. No SRAM write on this bench.
import assert from "node:assert/strict"
import {pathToFileURL} from "node:url"
const {sampleCircuit}=await import(pathToFileURL("emulator/engine.mjs"))
const parts=[], inputs=["ZERO","ONE","BAD","SCAN","STEP","RELEASE","CLEAR","READ","CE8","CE9",
  "WA","WB","SA","SB","SHORT8","SHORT9","ORIGINAL","OTHER_OK"]
const gate=(model,...ins)=>{
  const out="g"+parts.length
  parts.push({model,in:ins,out,ref:"p"+parts.length})
  return out
}
const not=x=>gate("NOT",x), both=(a,b)=>gate("AND",a,b), all=(...x)=>x.reduce(both)
const or=(a,b)=>gate("OR",a,b), add=(a,b)=>gate("XOR",a,b)
const ff=(out,d,clock,disable,clear)=>parts.push({ref:"p"+parts.length,model:"DFF_EN",
  in:[d,clock,disable,"ZERO",clear],out})
const bus=(n,k)=>Array.from({length:k},(_,i)=>n+i)
const q=bus("Q",9), a=bus("PA",8), d=bus("PD",16), ref=bus("REF",16)
inputs.push(...a,...d,...ref)
const same=(x,y)=>all(...x.map((n,i)=>not(add(n,y[i]))))
const match=all(same(a,q),same(d,ref),"ORIGINAL")
// SA/SB: switch short. SHORT8/9: short downstream at one physical SRAM pin.
const sink=both(or("WA","SA"),or("WB","SB"))
const we8=not(or(sink,"SHORT8")), we9=not(or(sink,"SHORT9"))
const readBad=both("READ",not(all("CE8","CE9",we8,we9)))
const alarm=or("BAD",readBad)
const reset=or(alarm,"CLEAR")
const block=or(not("SCAN"),q[8])
let carry="ONE"
for (const bit of q) {
  ff(bit,add(bit,carry),"STEP",block,reset)
  carry=both(bit,carry)
}
ff("FAIL",or("FAIL",not(all(match,"READ",not(q[8])))),"STEP",not("SCAN"),reset)
// Use a fresh release edge after the scan. Separate STOP and ordinary RUN prerequisites.
ff("USED","ONE","RELEASE","ZERO",reset)
const qualified=all(q[8],not("FAIL"),not("USED"),not("SCAN"),"OTHER_OK",not(reset),"READ","ORIGINAL")
ff("OK",qualified,"RELEASE","ZERO",or(reset,"SCAN"))
const allow=all("OK",not(alarm),"OTHER_OK",not("SCAN"),not("CLEAR"))
const sample=events=>[...sampleCircuit({inputs,parts,events},[allow,match,we8,we9,"FAIL",q[8]])]
const word=(names,n)=>Object.fromEntries(names.map((b,i)=>[b,(n>>i)&1]))
const initial={...Object.fromEntries(inputs.map(k=>[k,0])),ONE:1,READ:1,CE8:1,CE9:1,
  ORIGINAL:1,OTHER_OK:1,CLEAR:1}
const sweep=[initial,{CLEAR:0}]
for (let i=0;i<256;i++) for(let j=0;j<16;j++)
  sweep.push({...word(ref,i*251),...word(d,(i*251)^(1<<j))})
assert(sample(sweep).slice(2).every(v=>v[match]===0))
function scan(fault={},where=255) {
  const events=[{SCAN:1}]
  for (let i=0;i<256;i++) events.push({...word(a,i),...word(d,i*251),...word(ref,i*251),
    ORIGINAL:1,READ:1,...(i===where?fault:{})},{STEP:1},{STEP:0})
  events.push({SCAN:0,READ:1,ORIGINAL:1})
  return events
}
const release=[{RELEASE:1},{RELEASE:0}]
const good=[initial,{CLEAR:0},...scan(),...release]
const test=(s,expected)=>assert.equal(sample(s).at(-1)[allow],expected)
test(good,1)
test([...good,{SCAN:1},{SCAN:0}],0)
test([...good,{STEP:1,SCAN:1},{SCAN:0,STEP:0},...release],0)
// D63 counterexample: a repeated error in both the reference and RAM is indistinguishable.
test([initial,{CLEAR:0},...scan({...word(d,1234),...word(ref,1234)},0),...release],1)
for (const pin of ["WA","WB","SA","SB"]) {
  const v=sample([...good,{[pin]:1}]).at(-1)
  assert(v[we8] && v[we9] && v[allow])
}
for (const fault of [{SHORT8:1},{SHORT9:1},{WA:1,WB:1},{CE8:0},{CE9:0},{BAD:1}]) {
  const down=[...good,fault]
  test(down,0)
  test([...good,{...fault,RELEASE:1}],0)
  const restored=[...down,Object.fromEntries(Object.keys(fault).map(k=>[k,initial[k]]))]
  test([...restored,...release],0)
  test([...restored,...scan().slice(0,-4),{SCAN:0},...release],0)
  test([...restored,...scan(),...release],1)
}
for (const p of [0,1,127,255]) for (const fault of [
  word(d,(p*251)^0x8000),word(a,p^1),{READ:0},{ORIGINAL:0}])
  test([initial,{CLEAR:0},...scan(fault,p),...release],0)
test([initial,{CLEAR:0,RELEASE:1},...scan()],0)
test([initial,{CLEAR:0},...scan(),{BAD:1,RELEASE:1}],0)
test([initial,{CLEAR:0},...scan().slice(0,142),{CLEAR:1},{CLEAR:0},...scan().slice(142),...release],0)
console.log("D153",parts.length,"gates/FF, 4096 bit changes, 4 single driver faults, 6 shutdown/recovery cases")
