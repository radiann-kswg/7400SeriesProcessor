// Local check before PREARM. Only the settled permission is sampled.
// The independent pulse cutoff is still required after ANY proof of life.
import assert from "node:assert/strict"
import {pathToFileURL} from "node:url"
const {sampleCircuit}=await import(pathToFileURL("emulator/engine.mjs"))
const parts=[], inputs=["ZERO","ONE","START","WATCH","VALID","LATE","PERMIT"]
const gate=(model,...pins)=>{
  const out="g"+parts.length
  parts.push({ref:"p"+parts.length,model,in:pins,out})
  return out
}
const and=(a,b)=>gate("AND",a,b)
const lost=gate("OR",gate("NOT","VALID"),"LATE")
const clear=gate("OR","START",lost)
const seen=d=>gate("DFF_EN",d,"WATCH","ZERO","ZERO",clear)
const first=seen("ONE"), second=seen(first)
const old=and("VALID","PERMIT")
const enable=and(and(old,second),gate("NOT",clear))
const run=(events,w=0)=>{
  const init={ZERO:0,ONE:1,START:1,WATCH:w,VALID:1,LATE:0,PERMIT:0}
  const trace=[init,{START:0},...events,{PERMIT:1}]
  const last=[...sampleCircuit({inputs,parts,events:trace},[old,first,enable])].at(-1)
  return [last[old],last[first],last[enable]]
}
const tick=[{WATCH:1},{WATCH:0}]
const two=[...tick,...tick]
for (const w of [0,1]) assert.deepEqual(run([{},{}],w),[1,0,0])
assert.deepEqual(run(tick),[1,1,0])
assert.deepEqual(run(two),[1,1,1])
for (const reset of [[{START:1},{START:0}],[{VALID:0},{VALID:1}],[{LATE:1},{LATE:0}]]) {
  assert.deepEqual(run([...two,...reset]),[1,0,0])
  assert.deepEqual(run([...two,...reset,...tick]),[1,1,0])
}
assert.deepEqual(run([...two,{LATE:1}]),[1,0,0])
// Lost START, or a stopped clock after the second edge without a timeout.
assert.deepEqual(run([...two,{},{}]),[1,1,1])
console.log("WATCH preflight: 2 stuck levels and single edge rejected, 3 resets checked; stale proof still possible")
