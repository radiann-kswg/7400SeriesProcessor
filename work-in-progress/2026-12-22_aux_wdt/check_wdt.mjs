// D139〜142 比較案の論理と順序。7400SeriesEmulator のエンジンと Digital で確かめる。
// 使い方: 7400SeriesEmulator の直下で  node <このファイル> [digital]
// 時間の単位は「出来事 1 つ」。実時間・電圧・接点の動きは time_wdt.wl で扱う。
import {spawnSync} from 'node:child_process'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import assert from 'node:assert/strict'
import {availableParallelism} from 'node:os'
import {Worker,isMainThread,parentPort,workerData} from 'node:worker_threads'
const load=f=>import(pathToFileURL(resolve('emulator',f)))
const {sampleCircuit}=await load('engine.mjs')
const py=process.env.PYTHON||(process.platform==='win32'?'py':'python3')
const made=spawnSync(py,['-B',fileURLToPath(new URL('build_wdt.py',import.meta.url))],{encoding:'utf8'})
if (made.status) throw Error(made.stderr)
const cards=JSON.parse(made.stdout)
// 元の回路は、LOG に「記録済みかつ応答あり」をそのまま渡す（Codex の比較と同じ条件）。

const INPUTS=['INIT_n','PWR','STOP','FIX','Z','LOGGED','LINK','GRANT','TICK','PROBE','TRACK','FIRE','LOE_n','PWE_n','PWR_B','TC']
const PROBES=['WE_n','PULSE','TOKEN','USED','FREE']

// 7474 は TI の論理図と同じ NAND 6 個、ほかは 2 入力に展開。fault={ref,pin,v} は足 1 本の固着。
function gates(parts,fault) {
  const out=[]
  let id=0
  const put=(model,ins,y)=>{out.push({ref:'g'+id++,model,in:ins,out:y});return y}
  for (const p of parts) {
    const stuck=pin=>fault?.ref===p.ref && fault.pin===pin
    const get=pin=>stuck(pin)?(fault.v?'VCC':'GND'):p.pins[pin]
    const name=pin=>p.pins[pin]==='NC'?p.ref+'nc'+pin:stuck(pin)?p.ref+'cut'+pin:p.pins[pin]
    const drive=pin=>{ if (stuck(pin) && p.pins[pin]!=='NC') put('AND',[fault.v?'VCC':'GND','VCC'],p.pins[pin]) }
    const and3=(a,b,c,t)=>put('AND',[put('AND',[a,b],t),c],t+'x')
    const nand3=(a,b,c,y)=>put('NAND',[put('AND',[a,b],y+'t'),c],y)
    if (p.part==='74x74') for (const [c,d,k,s,q,n] of [[1,2,3,4,5,6],[13,12,11,10,9,8]].map(r=>r.map(String))) {
      const w=i=>p.ref+'f'+q+i, [clr,D,clk,pre]=[c,d,k,s].map(get)
      // Q と Qn の足の固着は外の線だけに効き、中の帰還は正常のまま
      const Q=w('q'),N=w('n')
      nand3(pre,w(4),w(2),w(1)); nand3(w(1),clr,clk,w(2)); nand3(w(2),clk,w(4),w(3)); nand3(w(3),clr,D,w(4))
      nand3(pre,w(2),N,Q); nand3(Q,w(3),clr,N)
      for (const [pin,x] of [[q,Q],[n,N]]) { put('AND',[x,'VCC'],name(pin)); drive(pin) }
    } else {
      const units=p.part==='74x11'?[[1,2,13,12],[3,4,5,6],[9,10,11,8]]:[[1,2,3],[4,5,6],[9,10,8],[12,13,11]]
      for (const u of units) {
        const y=String(u.at(-1)), ins=u.slice(0,-1).map(i=>get(String(i)))
        if (ins.length===3) put('AND',[put('AND',ins.slice(0,2),p.ref+'t'+y),ins[2]],name(y))
        else put(p.part==='74x32'?'OR':'NAND',ins,name(y))
        drive(y)
      }
    }
  }
  return out
}

function circuit(kind,fault) {
  const parts=gates(cards[kind],fault)
  if (kind==='base') parts.push({ref:'gLog',model:'AND',in:['LOGGED','LINK'],out:'LOG'})
  const used=new Set(parts.flatMap(p=>[...p.in,p.out]))
  return {parts,inputs:['VCC','GND',...INPUTS],used}
}

// TC は PULSE が H の時間から決める。LIMIT は時間切れ、OFF は放電。mode は R16・C10 の故障。
const LIMIT=9,OFF=3
function run(kind,script,fault,mode='ok') {
  const c=circuit(kind,fault), first=Object.fromEntries(INPUTS.map(n=>[n,0]))
  Object.assign(first,{VCC:1,GND:0,PWR:1,STOP:1,FIX:1,Z:1,LINK:1,LOE_n:1,PWE_n:1,PWR_B:1})
  let last={PULSE:0}, high=0, low=0, tc=mode==='high'?1:0
  const rows=[]
  function* entries() {
    let t=0
    for (const event of [first,...script]) {
      yield [t++,{...event,TC:tc}]
      if (last.PULSE===1) {high++;low=0} else {low++;if(low>=OFF) high=0}
      const next=mode==='low'?0:mode==='high'?1:mode==='fast'?last.PULSE:high>=LIMIT||(tc&&low<OFF)?1:0
      if (next!==tc) {tc=next;yield [t++,{TC:tc}]}
    }
  }
  const events={length:script.length+1,entries}
  let i=0
  for (const v of sampleCircuit({inputs:c.inputs,parts:c.parts,events},[...PROBES,...INPUTS])) {last=v;rows.push({...v});i++}
  return rows
}

// 1 取引。各段の後に独立の TICK を 1 周期入れる。cut は段の番号、half は TICK の前・H の間・後。
const STEPS=[{INIT_n:1},{LOGGED:1},{GRANT:1},{GRANT:0},{PROBE:1},{PWE_n:0},{TRACK:1},{FIRE:1},
  {},{},{},{FIRE:0},{TRACK:0},{PROBE:0},{PWE_n:1}]
const WRITE=7 // FIRE の段の TICK で WE_n が L になる
const AGAIN=[{LOGGED:0},{LOGGED:1},{GRANT:1},{GRANT:0},{PROBE:1},{PWE_n:0},{TRACK:1},{FIRE:1},{},{},{}] // INIT なしの再要求
function script({cut=-1,half=0,event=[],stop=false}={}) {
  const out=[], idle=Array.from({length:LIMIT+OFF+4},()=>({}))
  for (const [i,s] of [...STEPS,...AGAIN].entries()) {
    out.push(s)
    const cycle=[[],[{TICK:1}],[{TICK:0}]]
    for (let h=0;h<3;h++) {
      out.push(...cycle[h])
      if (i===cut && h===half) out.push(...event,...(stop?idle:[]))
    }
  }
  return out
}

const falls=(rows,from=0)=>rows.reduce((a,r,i)=>a+(i>from && rows[i-1].WE_n===1 && r.WE_n===0),0)
function longest(rows) {let n=0,m=0;for(const r of rows) m=Math.max(m,n=r.WE_n===0?n+1:0);return m}
const lost=rows=>rows.findIndex(r=>r.LINK===0)
const count={}
const add=(k,n=1)=>count[k]=(count[k]??0)+n

// 場面の一覧。戻る時期は「すぐ」「次の段の途中」「戻らない」。
const back=[[{LINK:0},{LINK:1}],[{LINK:0},{},{LINK:1}],[{LINK:0}]]
const where=Array.from({length:STEPS.length},(_,cut)=>[0,1,2].map(half=>({cut,half}))).flat()
const losses=where.flatMap(w=>back.map(event=>({...w,event})))
const stops=where.map(w=>({...w,stop:true}))
const both=where.flatMap(w=>[[{LINK:0}],[{LINK:0},{LINK:1}]].map(event=>({...w,event,stop:true})))
const power=['PWR','STOP','INIT_n'].flatMap(n=>where.map(w=>({...w,name:n,event:[{[n]:0},{},{[n]:1}]})))

function judge(kind,fault,mode) {
  const bad={normal:[],loss:[],stop:[],both:[],power:[]}
  const n=run(kind,script(),fault,mode)
  const ok=falls(n)===1 && longest(n)<=4
  if (falls(n)>1 || longest(n)>4) bad.normal.push('normal')
  // 正常な 1 取引の後に許可と使用済みが残るか（読戻しの前提）
  const done=n.findIndex((r,i)=>i>5&&r.PWE_n===1&&n[i-1].PWE_n===0)
  const seen=!ok || n[done].TOKEN!==1 || n[done].USED!==1 || n[done].WE_n!==1
  for (const s of losses) {
    const r=run(kind,script(s),fault,mode), at=lost(r)
    if (falls(r,at-1) || longest(r)>LIMIT+4) bad.loss.push(s)
  }
  for (const s of stops) {
    const r=run(kind,script(s),fault,mode)
    if (falls(r)>1 || longest(r)>LIMIT+4) bad.stop.push(s)
  }
  for (const s of both) {
    const r=run(kind,script(s),fault,mode), at=lost(r)
    if (falls(r,at-1) || longest(r)>LIMIT+4) bad.both.push(s)
  }
  for (const s of power) {
    const r=run(kind,script(s),fault,mode), at=r.findIndex((v,i)=>i>5&&v[s.name]===0&&r[i-1][s.name]===1)
    const after=r.slice(at+1)
    // 復帰だけでは書かない。INIT_n は新しい取引の始まりなので 1 回までは正しい
    // GRANT より前の STOP の途切れは、GRANT の時点の値だけで判定する（元の回路と同じ。README の残り）
    if (s.name==='STOP' && s.cut<2) continue
    if (at>0 && (r[at].WE_n===0 || falls(after)>(s.name==='INIT_n'?1:0) || longest(after)>LIMIT+4)) bad.power.push(s)
  }
  return {bad,seen}
}

// 1 故障なし。元の回路と比較案
const log=isMainThread?console.log:()=>{}
const total={loss:losses.length,stop:stops.length,both:both.length,power:power.length}
for (const kind of ['base','plan']) {
  const {bad,seen}=judge(kind)
  log(kind,'故障なし: 正常時',seen?'NG':'1 回だけ書く','／',Object.entries(total).map(([k,n])=>k+' '+bad[k].length+'/'+n).join('、'))
  if (kind==='base') {
    assert(bad.stop.length && bad.both.length && bad.loss.length,'元の回路で反例が出ない（検査が甘い）')
    log("  元の回路で電源・停止・初期化の後に書く:",JSON.stringify(bad.power.map(s=>s.name+s.cut+"."+s.half)))
    log('  元の回路で離脱後に書く段:',[...new Set(bad.loss.map(s=>s.cut))].join(','),' 止まると L が残る段:',[...new Set(bad.stop.map(s=>s.cut))].join(','))
  } else for (const v of Object.values(bad)) assert.equal(v.length,0,JSON.stringify(v[0]))
}
// 書込み中に補助だけ外れたら、その 1 回は次の TICK まで続く（D141）
for (const event of back) {
  const r=run('plan',script({cut:WRITE,half:1,event})), at=lost(r)
  assert.equal(r[at].WE_n,0)
  const end=r.findIndex((v,i)=>i>at&&v.WE_n===1)
  assert(r[end].TICK===1 && r[end].TOKEN===0 && r.slice(end).every(v=>v.WE_n===1&&v.TOKEN===0))
}

// 電源を入れただけ（INIT_n が先に H、FF の初期値は不明、C10 に電荷が残る）で要求を出しても書かない
for (const init of [0,1]) {
  const head=[{PWR:0,INIT_n:init,LINK:0},{TC:1},{LINK:1},{PWR:1},{TC:0}]
  for (const kind of ['base','plan']) {
    const r=run(kind,[...head,...script().filter(e=>!('INIT_n' in e)),{INIT_n:1}])
    const wrote=r.some(v=>v.WE_n===0), unknown=r.slice(5).some(v=>PROBES.some(n=>v[n]==='X'))
    log(kind,'電源投入、INIT_n='+init+': 書込み',wrote?'あり':'なし','、不定',unknown?'あり':'なし')
    if (kind==='plan') assert(!wrote && !unknown)
  }
}

// PRE と CLR が両方 L のまま戻る場合。同時に離れると 7474 の状態は決まらないので、離れる順をすべて試して両方の行き先を見る
// 元に戻す順が INIT_n を最後にしないときは、U1.10 が効いたまま INIT_n が離れるので、もう一度 INIT_n をやり直すまで書かない
if (isMainThread) {
  const perms=a=>a.length<2?[a]:a.flatMap((x,i)=>perms(a.filter((_,k)=>k!==i)).map(r=>[x,...r]))
  const holds=[['LINK','PWR'],['PWR','PWR_B'],['LINK','STOP'],['PWR','INIT_n'],['LINK','INIT_n'],['LINK','PWR','INIT_n']]
  for (const kind of ['base','plan']) {
  let n=0, again=0
  const wrong=[]
  for (const w of where) for (const set of holds) for (const down of perms(set)) for (const up of perms(set)) for (const gap of [0,2]) {
    const r=run(kind,script({...w,event:[...down.map(k=>({[k]:0})),...Array(gap).fill({}),...up.map(k=>({[k]:1}))]}))
    const at=r.findIndex((v,i)=>i>0&&set.every(k=>v[k]===0))
    if (at<0) continue
    const after=falls(r,at-1), init=up.at(-1)==='INIT_n'
    n++; if (after) again++
    if (after>(init?1:0) || longest(r)>LIMIT+4) wrong.push([w.cut,w.half,down.join('>'),up.join('>'),gap,after].join(' '))
  }
  // 時間切れで U2.13 が L の間に応答が戻る
  for (const w of where) for (let k=0;k<LIMIT+OFF+3;k++) {
    const r=run(kind,script({...w,event:[{LINK:0},...Array(k).fill({}),{LINK:1}],stop:true})), at=lost(r)
    n++; if (falls(r,at-1) || longest(r)>LIMIT+4) wrong.push(['時間切れ',w.cut,w.half,k].join(' '))
  }
  console.log(kind,'異常が重なって戻る順',n,'通り: 誤って書く',wrong.length,'、INIT_n を最後に戻して新しい取引になる',again)
  assert.equal(wrong.length>0,kind==='base',wrong[0])
  }
}

// 電源の許可を 2 本で受ける。片方の線か、それを受ける足が H に固着していても、もう片方が L になれば新しく書き始めない。
// 書込み中なら、組 A は直ちに切り、組 B は次の TICK か時間切れまでにその 1 回を終える
if (isMainThread) {
  const drop=n=>where.flatMap(w=>[true,false].flatMap(stop=>[[{[n]:0},{[n]:1}],[{[n]:0},{},{[n]:1}],[{[n]:0}]].map(event=>({...w,stop,event}))))
  for (const [kind,n,fault] of [['base','PWR',{ref:'U4',pin:'1',v:1}],['plan','PWR',{ref:'U8',pin:'2',v:1}],['plan','PWR_B',{ref:'U9',pin:'4',v:1}]]) {
    const all=drop(n), wrong=all.filter(s=>{
      const r=run(kind,script(s),fault), at=r.findIndex((v,i)=>i>0&&v[n]===0)
      return falls(r,at-1) || longest(r)>LIMIT+4
    })
    console.log(kind,'もう片方が H に固着、'+n+' だけが L:',wrong.length+'/'+all.length)
    assert.equal(wrong.length>0,kind==='base',JSON.stringify(wrong[0]))
  }
}

// 2 部品 1 個の故障。元の回路にもある足は、元の回路の結果と並べる
const faults=[]
for (const kind of ['base','plan']) {
  for (const p of cards[kind]) for (const [pin,net] of Object.entries(p.pins)) {
    if (['VCC','GND','NC'].includes(net)) continue
    for (const v of [0,1]) faults.push({kind,name:p.ref+'.'+pin+'='+v,fault:{ref:p.ref,pin,v}})
  }
  if (kind==='plan') for (const mode of ['low','high','fast']) faults.push({kind,name:'時間の測定='+mode,mode})
}
function classify(f) {
  let r
  try { r=judge(f.kind,f.fault,f.mode) } catch(e) { if (!/未整定/.test(e.message)) throw e; return [f.kind,'unsettled',f.name] }
  const kinds=['loss','stop','both','power'].filter(k=>r.bad[k].length)
  return [f.kind,r.bad.normal.length?'single':!kinds.length?'safe':r.seen?'noticed':'hidden',f.name,kinds.join('+')]
}
if (!isMainThread) {
  parentPort.postMessage(faults.filter((_,k)=>k%workerData.N===workerData.i).map(classify))
  process.exit()
}
const N=Math.min(8,availableParallelism())
const parts=await Promise.all(Array.from({length:N},(_,i)=>new Promise((ok,ng)=>{
  const w=new Worker(new URL(import.meta.url),{workerData:{i,N}})
  w.on('message',ok); w.on('error',ng)
})))
const all=parts.flat(), pickOf=(kind,c)=>all.filter(r=>r[0]===kind&&r[1]===c)
const words={single:'故障だけで書込みが 2 回以上か長すぎる',hidden:'正常動作で気づけず、次の異常で危険',noticed:'正常動作で気づける',unsettled:'整定しない',safe:'危険なし'}
assert.equal(all.length,faults.length)
for (const kind of ['base','plan']) {
  console.log(kind,'部品 1 個の故障',all.filter(r=>r[0]===kind).length,'件')
  for (const [c,w] of Object.entries(words)) {
    const r=pickOf(kind,c)
    console.log('  '+w+': '+r.length+(c==='safe'?'':'　'+r.map(v=>v[2]+(v[3]&&c!=='single'?'('+v[3]+')':'')).join(' ')))
  }
}
// 足した部分（U8・U9・時間の測定）は、壊れただけでは危険にならない。元の回路の「故障だけで危険」も増えない
const names=(k,c)=>pickOf(k,c).map(r=>r[2])
assert(!names('plan','single').some(n=>/^(U8|U9|時間)/.test(n)))
const worse=names('plan','single').filter(n=>!names('base','single').includes(n))
console.log('比較案だけで「故障だけで危険」になる足:',worse.join(' ')||'なし')

// 3 Digital の 7474・7411・7400・7432 の DIL で同じ列を照合
if (process.argv[2]==='digital') {
  const {digital}=await load('fixture.mjs')
  const check=digital(), rename={'74x132':'74x00'}
  const parts=cards.plan.map(p=>({...p,part:rename[p.part]??p.part}))
  const rows=[]
  const pick=[{},...losses.filter((_,i)=>i%4===0),...stops.filter((_,i)=>i%3===0),...power.filter((_,i)=>i%6===0)]
  // 列の先頭は INIT_n=L。前の取引の状態を消してから始まる
  for (const s of pick) for (const v of run('plan',script(s)))
    rows.push(Object.fromEntries([...INPUTS,...PROBES].map(n=>[n,v[n]])))
  const suite={id:'aux_wdt',inputs:INPUTS,outputs:PROBES,rows}
  check(suite,parts)
  const broken=parts.map(p=>p.ref==='U2'?{...p,pins:{...p.pins,10:'VCC'}}:p)
  check(suite,broken.map(p=>p.ref==='U4'?{...p,pins:{...p.pins,1:'PWR'}}:p),true)
  console.log('Digital',rows.length,'行一致、接続を元に戻した負例を検出')
}
