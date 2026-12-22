// 573 で IR を 16 bit とも保つ比較案（審査前）を、CPU 全体のプログラム実行で確かめる。採用済みの構成ではない。
//   7400SeriesEmulator の直下で　node <この場所>/cpu_stop.mjs
// 命令の実行部は Emulator の sccp8（一部は命令モデル）、pc・pmem U3/U4・OUT は card.json の結線。プログラムの読出しと番地の切替は論理の代用。
// 信号の到着の順はゲートを足して作る。段数は順番だけを表し、実際の遅延ではない。
import {readFileSync} from 'node:fs'
import {spawnSync} from 'node:child_process'
import {join,resolve,dirname} from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'

const HERE=dirname(fileURLToPath(import.meta.url)), emulator=f=>import(pathToFileURL(resolve('emulator',f)))
const {digital}=await emulator('fixture.mjs'), {build}=await emulator('sccp8.mjs'), {logic,bench,bus}=await emulator('logic.mjs')
const python=spawnSync(process.env.PYTHON||(process.platform==='win32'?'py':'python3'),['-B','-X','utf8',join(HERE,'cpu_stop.py')],{encoding:'utf8',maxBuffer:2**26})
if(python.status) throw Error(python.stderr)
const {port,runs,latch,pc}=JSON.parse(python.stdout)
const NAMES='PC A C Z AV Q RUN HLT WRn OSTBn INRDn LOEn PWEn'.split(' ')
const OTHER=[0xF0A5,0xF855,0x0000,0xC30E,0xD200,0xE20F,0xFFFF,0xF45A]   // 停止中にローダの番地が指す語

// order: PCK と IR_OPEN が元の信号の後に何段遅れるか。hold=false は今の 74x244（いつも素通し）と同じ動き
function circuit({rom,states,name},{pck,open,hold=true}) {
  const IR=bus('IR',16), base=build({name,rom,states,input:port},structuredClone(pc),IR), parts=[...base.parts]
  const m=logic(), own=n=>/^net/.test(n)?'m'+n:n
  const words=Object.assign([],rom); OTHER.forEach((w,i)=>{words[0xF0+i]=w})
  const pd=m.rom(m.mux('running',bus('pc',8),bus('LA',8)),Array.from(words,w=>w??0),16), t0=m.and(m.inv('q1'),m.inv('q2'))
  parts.push(...m.parts.map(p=>({...p,a:own(p.a),b:p.b&&own(p.b),y:own(p.y)})))
  const chain=(n,k,y)=>{for(let i=0;i<k;i++) {const o=i===k-1?y:y+'d'+i; parts.push({gate:'Or',a:n,b:n,y:o}); n=o}}
  chain(own(t0),open,'IR_OPEN')
  for(const x of latch) parts.push({ref:'PM'+x.ref,part:x.part,pins:Object.fromEntries(Object.entries(x.pins).map(([k,n])=>[k,
    n==='IR_OPEN'&&!hold?'VCC':/^PD/.test(n)?own(pd[+n.slice(2)]):n]))})
  // pc カードのクロックだけを遅らせる
  const raw=parts.find(p=>p.ref==='U3').pins[9]; chain(raw,pck,'PCKLATE')
  for(const p of parts) if(/^U/.test(p.ref??'')) for(const k in p.pins) if(p.pins[k]===raw) p.pins[k]='PCKLATE'
  const fields={IR}
  for(const n of NAMES.concat(bus('RAM',16).map(v=>v+'_'),bus('OUT',16).map(v=>v+'_')))
    fields[n]=Array.from({length:8},(_,i)=>base.suite.taps[n+i]).filter(Boolean)
  return {parts,fields,words}
}

function trace(id,{rom,states,resets},{fields,words}) {
  const {suite,sample}=bench(id,{IN:8,SW:1,WRITE:1,WI:1,LA:8},fields)
  let s=states[0], phase=0, run=0, ir=0, n=0
  const word=()=>words[run?s.pc:la]??0
  let la=0xF0
  function tick(SW,next,RST=0,WRITE=0) {
    const IN=phase===3?port:port^0xFF                                      // T3 の終わりの縁の値だけを取り込む
    const row=clk=>{
      if(!phase) ir=word()
      const op=ir>>12, e={PC:s.pc,A:s.a,C:s.c,Z:s.z,AV:s.valid,Q:[0,1,3,2][phase],RUN:run,HLT:+(ir>=0xF800),IR:ir,
        WRn:+!(phase===2&&op===12),OSTBn:+!(phase===2&&op===13),INRDn:+!(phase>0&&op===14),LOEn:+!!(run||!WRITE),PWEn:+!!(run||!WRITE)}
      for(let i=0;i<16;i++) {e['RAM'+i+'_']=s.ram[i]??0; e['OUT'+i+'_']=s.out[i]}
      sample(clk,RST,{IN,SW,WRITE,WI:1,LA:la},e)
    }
    if(RST) s={...s,pc:0}                                                 // pc の 161 は縁を待たずに 0 になる
    row(0)
    s=next
    if(RST) run=phase=0
    else if(!run) run=SW
    else {phase=(phase+1)%4; if(!phase) run=SW}
    row(1)
  }
  const other=()=>{la=0xF0+n++%OTHER.length}
  const whole=(a,b,stop,upto=4)=>{                                        // 1 命令。RUN/STOP は途中で動かしても T3 の値だけが効く
    tick(0,a)
    if(upto>1) tick(1,a)
    if(upto>2) tick(0,{...a,ram:b.ram,out:b.out})
    if(upto>3) tick(+!stop,b)
  }
  const start=(a,k=1)=>{for(let i=0;i<k;i++) {other(); tick(0,a,0,1)} tick(1,a)}
  tick(0,{...s,pc:0},1); start(s)
  states.slice(1).forEach((b,i)=>{whole(states[i],b,true); start(b,2)})      // すべての命令の後で止め、2 つの語を見てから再開
  const last=states.at(-1), zero=x=>({...x,pc:0,c:0,z:0,valid:0})
  for(const stop of [0,1]) whole(last,last,stop)                            // HLT は PC を保ち、CK4 は止まらない
  for(const r of resets) {
    tick(0,r.path[0],1); start(s)                                          // 先頭へ戻して、命令 at の直前まで続けて実行
    for(let i=0;i<r.at;i++) whole(r.path[i],r.path[i+1],false)
    whole(r.path[r.at],r.path[r.at+1],false,r.phase)
    tick(r.at%2,r.states[0],1); start(s,2)
    r.states.slice(1).forEach((b,i)=>whole(r.states[i],b,i===r.states.length-2))
  }
  return suite
}

const run=digital(), pick=process.argv[2]?.split(',')
const orders=[{pck:1,open:4},{pck:4,open:1},{pck:3,open:3}]
for(const order of orders) for(const r of runs) {
  const c=circuit(r,order), id='stop_'+r.name+'_p'+order.pck+'o'+order.open
  if(pick&&!pick.includes(id)) continue
  const suite=trace(id,r,c), t=Date.now()
  run(suite,c.parts)
  console.log(id,suite.rows.length,'行一致',((Date.now()-t)/1000).toFixed(1)+' s')
}
if(!pick||pick.includes('negative')) {
  const c=circuit(runs[0],{pck:1,open:4,hold:false}), suite=trace('stop_negative',runs[0],c)
  run(suite,c.parts,true)
  console.log('IR を保たない配線（LE を H に固定）の不一致を検出')
}
