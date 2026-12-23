// A test epoch starts before the final return-path check, not at PREARM.
// Fresh clock and test result are external. The alarm path needs no clock.
import assert from "node:assert/strict"
import {pathToFileURL} from "node:url"
import {observed,checkJournal} from "./pulse_proof.mjs"
const {sampleCircuit}=await import(pathToFileURL("emulator/engine.mjs"))
const lines=["A","B","PF_n","STOP","LOCK","RETURN_OK"]
const inputs=["ONE","ZERO","BEGIN","CHECK","PASS",...lines]
const parts=[]
function gate(model,...pins) {
  const out="g"+parts.length
  parts.push({ref:"p"+parts.length,model,in:pins,out})
  return out
}
const ok=lines.reduce((a,b)=>gate("AND",a,b))
const failed=gate("AND","CHECK",gate("NOT","PASS"))
const lost=gate("OR",gate("NOT",ok),failed)
const ff=(d,k,clr)=>gate("DFF_EN",d,k,"ZERO","ZERO",clr)
const epoch=ff("ONE","BEGIN",lost)
const tested=ff("PASS","CHECK",gate("OR","BEGIN",gate("NOT",epoch)))
const enable=gate("AND",epoch,tested)
const idle={ONE:1,ZERO:0,BEGIN:0,CHECK:0,PASS:0,...Object.fromEntries(lines.map(k=>[k,1]))}
const begin=[{BEGIN:1},{BEGIN:0}]
const check=[{PASS:1},{CHECK:1},{CHECK:0},{PASS:0}]
const start=[{...idle,A:0},{A:1},...begin]
const state=events=>[...sampleCircuit({inputs,parts,events},[enable,epoch,tested])].at(-1)[enable]
const trial=[...start,...check]
export function earlyArm({simulate,script,falls}) {
  assert.equal(state(trial),1)
  assert.equal(state(start),0)
  assert.equal(state([...start,{CHECK:1}]),0)
  assert.equal(state([...trial,...begin]),0)
  assert.equal(state([...start,{CHECK:1},{CHECK:0},...check]),0)
  assert.equal(state([...trial,{BEGIN:1,CHECK:1,PASS:1},{CHECK:0,BEGIN:0,PASS:0}]),0)
  const s=script(), first=s.findIndex(e=>e.PREARM), fire=s.findIndex(e=>e.FIRE)
  assert(first===2 && fire>first && s[fire+1].TICK===1)
  const evidence={healthy:observed(simulate(s))}
  let legacy=0, errors=0, after=0
  for (const line of lines) {
    const pulse=[{[line]:0},{[line]:1}]
    // Repeat the final result without a fresh diagnostic epoch.
    for (let i=start.length;i<=trial.length;i++) {
      const loss=[...trial.slice(0,i),...pulse,...trial.slice(i)]
      assert.equal(state([...loss,...check]),0)
      assert.equal(state([...loss,...begin]),0)
      assert.equal(state([...loss,...begin,...check]),1)
    }
    const local=["LOCK","RETURN_OK"].includes(line)
    const permit=state([...trial,...pulse])
    assert.equal(permit,0)
    for (const k of [first,fire,fire+1,fire+2]) {
      // Fold only the local latch output into the trial's LOG enable (LINK).
      // Live power and STOP also retain their immediate asynchronous cut.
      const inject=hold=>simulate([...s.slice(0,k),
        {...(local?{}:pulse[0]),LINK:hold?permit:1},
        {...(local?{}:pulse[1])},...s.slice(k)],false)
      if (k===first) legacy+=falls(inject(false))
      const r=inject(true)
      if (k<=fire+1) errors+=falls(r)
      else after+=falls(r)
      assert.equal(observed(r),false)
      evidence[line+"@"+k]=observed(r)
      if (k>fire+1 && local) {
        // TOKEN must be invalidated even though the physical pulse finishes.
        const opened=r.findIndex(v=>v.LINK===0)
        const end=r.findIndex((v,i)=>i>opened && v.TICK===1 && !r[i-1].TICK)
        assert(opened>0 && end>opened && r[opened].TOKEN===0)
        assert(r.slice(opened-1,end).every(v=>v.WE_n===0 && v.other===0))
        assert(r.slice(end).every(v=>v.WE_n===1 && v.other===1))
        assert.equal(falls(r),1)
      }
    }
  }
  assert.deepEqual([legacy,errors,after],[6,0,6])
  // A hidden fault presents the same inputs. A spurious new BEGIN followed by
  // an equally spurious PASS can also re-arm. Neither case is covered here.
  assert.equal(state([...trial,{},{}]),1)
  assert.equal(state([...trial,{A:0},{A:1},...begin,...check]),1)
  checkJournal(evidence)
  console.log("early arm",parts.length,"parts, pre-arm no latch / before start / already started",legacy,errors,after)
}
