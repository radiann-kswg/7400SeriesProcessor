// Run from 7400SeriesEmulator. B is a comparison, no PCB or real SRAM.
import assert from "node:assert/strict"
import {pathToFileURL} from "node:url"
const {sampleCircuit}=await import(pathToFileURL("emulator/engine.mjs"))
const inputs=["HOLD","ZERO","FORCE"], parts=[]
const gate=(model,...pins)=>{
  const out="g"+parts.length
  parts.push({ref:"p"+parts.length,model,in:pins,out})
  return out
}
const input=n=>(inputs.push(n),n)
const bus=(n,fn)=>Array.from({length:n},(_,i)=>fn(i))
const xor=(a,b)=>gate("XOR",a,b), inv=x=>gate("NOT",x)
const or=(a,b)=>gate("OR",a,b), and=(a,b)=>gate("AND",a,b)
const contact=(x,k)=>{
  const f=input("F"+k)
  return or(and(inv(f),x),and(f,"FORCE"))
}
const pa=bus(8,i=>input("PA"+i))
const addr=pa.map(contact)
// Unique fixture word for each address. Each address bit changes both bytes.
const local=[...addr.map(inv),...addr]
const pd=local.map((x,i)=>contact(x,8+i))
const tag=contact([...addr,...local].reduce(xor),24)
const alarm=xor(tag,[...pa,...pd].reduce(xor))
const saved=pd.map(d=>gate("DFF_EN",d,"HOLD","ZERO","ZERO","ZERO"))
// A failed sample must block execution even after a transient disappears.
const accepted=gate("DFF_EN",inv(alarm),"HOLD","ZERO","ZERO","ZERO")
const different=pd.map((d,i)=>xor(d,saved[i])).reduce(or)
const word=r=>saved.reduce((v,n,i)=>v+(r[n]<<i),0)
const bits=a=>Object.fromEntries(pa.map((n,i)=>[n,(a>>i)&1]))
const ref=a=>(a<<8)|(255-a)
const fault=k=>"F"+k
let miss=0, detected=0, falseAlarm=0, double=0, repeated=0
const counts=[0,0]
for (let a=0;a<256;a++) {
  const events=[{HOLD:0,ZERO:0,FORCE:0,...bits(a),
    ...Object.fromEntries(bus(25,i=>[fault(i),0]))}]
  for (let k=0;k<25;k++) for (const val of [0,1]) {
    events.push({[fault(k)]:1,FORCE:val},{HOLD:1},{HOLD:0},{[fault(k)]:0})
  }
  // A shared forced level affecting complementary lines flips one effective bit.
  events.push({F8:1,F16:1,FORCE:a&1},{F8:0,F16:0})
  const iter=sampleCircuit({inputs,parts,events},[alarm,accepted,different,...saved])
  const next=()=>iter.next().value
  assert.equal(next()[alarm],0)
  for (let k=0;k<25;k++) for (const val of [0,1]) {
    const first=next(), held=next(), steady=next(), restored=next()
    const bad=word(held)!==ref(a)
    assert.equal(first[alarm],held[alarm])
    assert.equal(restored[accepted],1-held[alarm])
    assert(!(bad && restored[accepted]))
    if (bad) {
      counts[Number(k>=8)]++
      miss+=1-held[alarm]
      repeated+=1-steady[different]
      detected+=restored[different]
    } else if (held[alarm]) {
      assert.equal(k,24)
      falseAlarm++
    }
    assert.equal(restored[alarm],0)
    assert.equal(restored[different],Number(bad))
  }
  // F8 and F16 have opposite correct values. For a two-bit negative
  // control, forcing both to the same level only changes one of them.
  assert.equal(next()[alarm],1)
  next()
  const row=[{...events[0], F8:1,F9:1, FORCE:a&1}]
  if ((a&1)===((a>>1)&1)) {
    const [r]=sampleCircuit({inputs,parts,events:row},[alarm,...pd])
    assert.equal(r[alarm],0)
    assert.notEqual(pd.reduce((v,n,i)=>v+(r[n]<<i),0),ref(a))
    double++
  }
}
assert.deepEqual([counts,repeated,detected,miss,falseAlarm,double],[[2048,4096],6144,6144,0,256,128])
console.log({counts,repeated,detected,miss,falseAlarm,double})
