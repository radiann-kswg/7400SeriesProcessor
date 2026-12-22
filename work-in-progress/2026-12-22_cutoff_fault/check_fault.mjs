// D146 の設計案に、IC の足 1 本・IC 1 個・時間の測定の故障を 1 つずつ入れ、異常と重ねて、書いてはいけない書込みを探す。
// 使い方: 7400SeriesEmulator の直下で  node <このファイル> <2026-12-22_order の場所> [digital]
// 時間の単位は「出来事 1 つ」。TICK の周期は 3、WATCH は 6、RC は LIMIT。実時間・電圧は見ない。
import {spawnSync} from 'node:child_process'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import assert from 'node:assert/strict'
import {availableParallelism} from 'node:os'
import {Worker,isMainThread,parentPort,workerData} from 'node:worker_threads'
const {sampleCircuit}=await import(pathToFileURL(resolve('emulator','engine.mjs')))

let made
if (isMainThread) {
  const py=process.env.PYTHON||(process.platform==='win32'?'py':'python3')
  const r=spawnSync(py,['-B',fileURLToPath(new URL('netlist.py',import.meta.url)),process.argv[2]],{encoding:'utf8'})
  if (r.status) throw Error(r.stderr)
  made=JSON.parse(r.stdout)
} else made=workerData.made
const chips=made.parts, split=made.split
// 監視の段（S1〜S4・LATE）は設計案では CLR が VCC。初期値を決めるため、試験用に INIT0_n で消す
for (const p of [...chips,...split]) for (const [q,c] of [['5','1'],['9','13']]) if (/^W/.test(p.ref) && p.pins[q]!=='RC_OK') p.pins[c]='INIT0_n'

const INPUTS=['INIT0_n','INIT_n','A','B','PF_n','STOP','FIX','Z','LOG','GRANT','TICK','WATCH','PREARM','PROBE','TRACK','FIRE','LOE_n','PWE_n','HOT']
const PROBES=['PWR','READY','WE_n','PULSE','DRIVE','TOKEN','USED','RC_OK','ON_TIME']
const UNITS={'74x11':[[1,2,13,12],[3,4,5,6],[9,10,11,8]],two:[[1,2,3],[4,5,6],[9,10,8],[12,13,11]]}
const units=p=>UNITS[p.part]??UNITS.two
const outs=p=>p.part==='74x74'?['5','6','9','8']:units(p).map(u=>String(u.at(-1)))

// fault={ref,pin,v} は足 1 本、{ref,all:true,v} は IC の出力全部の固着
const cache=new WeakMap()
function gates(fault={}) {
  if (cache.has(fault)) return cache.get(fault)
  const out=[]
  cache.set(fault,out)
  let id=0
  const put=(model,ins,y)=>{out.push({ref:'g'+id++,model,in:ins,out:y});return y}
  put('AND',[put('AND',['A','B'],'mon'),'PF_n'],'PWR')      // 監視の側の U5.12。固着は U4.1 の固着と同じ
  for (const p of fault.split?split:chips) {
    const stuck=pin=>fault.ref===p.ref && (fault.pin===pin || fault.all && outs(p).includes(pin))
    const get=pin=>stuck(pin)?(fault.v?'VCC':'GND'):p.pins[pin]
    const name=pin=>p.pins[pin]==='NC'?p.ref+'nc'+pin:stuck(pin)?p.ref+'cut'+pin:p.pins[pin]
    const drive=pin=>{ if (stuck(pin) && p.pins[pin]!=='NC') put('AND',[fault.v?'VCC':'GND','VCC'],p.pins[pin]) }
    const and3=(a,b,c,t)=>put('AND',[put('AND',[a,b],t),c],t+'x')
    const nand3=(a,b,c,y)=>put('NAND',[put('AND',[a,b],y+'t'),c],y)
    if (p.part==='74x74') for (const [c,d,k,s,q,n] of [[1,2,3,4,5,6],[13,12,11,10,9,8]].map(r=>r.map(String))) {
      const w=i=>p.ref+'f'+q+i, [clr,D,clk,pre]=[c,d,k,s].map(get), Q=w('q'),N=w('n')
      nand3(pre,w(4),w(2),w(1)); nand3(w(1),clr,clk,w(2)); nand3(w(2),clk,w(4),w(3)); nand3(w(3),clr,D,w(4))
      nand3(pre,w(2),N,Q); nand3(Q,w(3),clr,N)
      for (const [pin,x] of [[q,Q],[n,N]]) { put('AND',[x,'VCC'],name(pin)); drive(pin) }
    } else for (const u of units(p)) {
      const y=String(u.at(-1)), ins=u.slice(0,-1).map(i=>get(String(i)))
      if (ins.length===3) put('AND',[put('AND',ins.slice(0,2),p.ref+'t'+y),ins[2]],name(y))
      else put(p.part==='74x32'?'OR':'NAND',ins,name(y))
      drive(y)
    }
  }
  return out
}

const LIMIT=9, OFF=3, LONG=44, IDLE=60
// mode: RC の故障。low=働かない、high=いつも時間切れ、fast=すぐ時間切れ。memory=false は異常の記憶（設計案では回路の外の変数 armed）が無い場合。
// armed は、応答・PWR・READY のどれかが一度でも落ちると L になり、LOG を L に保つ
const NONE={}
function run(script,{fault=NONE,mode='ok',memory=true}={}) {
  const parts=gates(fault), last={}
  const first={...Object.fromEntries(INPUTS.map(n=>[n,0])),VCC:1,GND:0,STOP:1,FIX:1,Z:1,LOE_n:1,PWE_n:1}
  const s={logged:0,LINK:1,armed:1,frozen:false}
  let seen={DRIVE:0}, high=0, low=0, hot=mode==='high'?1:0, w=0, watch=0, log=0
  const rows=[], meta=[]
  function* entries() {
    let t=0
    for (const raw of [first,...script]) {
      const e={...raw}
      if ('LOGGED' in e) {s.logged=e.LOGGED; delete e.LOGGED}
      if ('LINK' in e) {s.LINK=e.LINK; if (!e.LINK && memory) s.armed=0; delete e.LINK}
      if ('FREEZE' in e) {s.frozen=e.FREEZE; delete e.FREEZE}
      if (!s.frozen && ++w%3===0) watch^=1
      log=s.logged&s.LINK&s.armed
      meta.push({LINK:s.LINK}); yield [t++,{...e,WATCH:watch,LOG:log,HOT:hot}]
      if (seen.DRIVE===1) {high++;low=0} else {low++;if(low>=OFF) high=0}
      const next=mode==='low'?0:mode==='high'?1:mode==='fast'?seen.DRIVE:high>=LIMIT||(hot&&low<OFF)?1:0
      if (raw.PREARM) s.live=true
      if (memory && s.live && (seen.PWR===0 || seen.READY===0)) s.armed=0
      const now=s.logged&s.LINK&s.armed
      if (next!==hot || now!==log) {hot=next;log=now;meta.push({LINK:s.LINK});yield [t++,{HOT:hot,LOG:log}]}
    }
  }
  const inputs=['VCC','GND',...INPUTS]
  for (const v of sampleCircuit({inputs,parts,events:{length:script.length+1,entries}},[...PROBES,...INPUTS])) {seen=v;rows.push({...v,...meta[rows.length]})}
  return rows
}

// 1 取引。電源が良くない状態から始めて監視を消し、一度だけ PREARM を打つ。各段の後に TICK を 1 周期。cut は段、half は TICK の前・H の間・後
const HEAD=[{INIT0_n:1},{A:1,B:1,PF_n:1},{PREARM:1},{PREARM:0}]
const STEPS=[{INIT_n:1},{LOGGED:1},{GRANT:1},{GRANT:0},{PROBE:1},{PWE_n:0},{TRACK:1},{FIRE:1},{},{},{},{FIRE:0},{TRACK:0},{PROBE:0},{PWE_n:1}]
const AGAIN=[{LOGGED:0},{LOGGED:1},{GRANT:1},{GRANT:0},{PROBE:1},{PWE_n:0},{TRACK:1},{FIRE:1},{},{},{}]
const idle=n=>Array.from({length:n},()=>({}))
function script({cut=-1,half=0,event=[],stop}={}) {
  const out=[...HEAD]
  for (const [i,s] of [...STEPS,...AGAIN].entries()) {
    out.push(s)
    for (const [h,c] of [[],[{TICK:1}],[{TICK:0}]].entries()) {
      out.push(...c)
      // stop: 'tick' は TICK だけ、'both' は WATCH も止まる
      if (i===cut && h===half) out.push(...(stop==='both'?[{FREEZE:true}]:[]),...event,...(stop?idle(IDLE):[]),...(stop==='both'?[{FREEZE:false}]:[]))
    }
  }
  return out
}
const falls=(r,from=0)=>r.reduce((a,v,i)=>a+(i>from && r[i-1].WE_n===1 && v.WE_n===0),0)
function longest(r) {let n=0,m=0;for(const v of r) m=Math.max(m,n=v.WE_n===0?n+1:0);return m}

const where=STEPS.flatMap((_,cut)=>[0,1,2].map(half=>({cut,half})))
const SCENES={
  離脱:where.flatMap(w=>[[{LINK:0},{LINK:1}],[{LINK:0}]].map(event=>({...w,event,down:['LINK']}))),
  TICKの停止:where.map(w=>({...w,stop:'tick'})),
  両方の停止:where.map(w=>({...w,stop:'both'})),
  離脱と停止:where.map(w=>({...w,event:[{LINK:0},{LINK:1}],stop:'both',down:['LINK']})),
  電源:['A','B','PF_n'].flatMap(n=>where.flatMap(w=>[[{[n]:0},{},{[n]:1}],[{[n]:0}]].map(event=>({...w,event,down:[n]})))),
  電源と停止:where.flatMap(w=>['A','PF_n'].map(n=>({...w,event:[{[n]:0}],stop:'both',down:[n]}))),
  停止信号と初期化:['STOP','INIT_n'].flatMap(n=>where.map(w=>({...w,event:[{[n]:0},{},{[n]:1}],down:[n]}))),
}
function wrong(r,s) {
  if (longest(r)>LONG) return true
  if (!s.down) return falls(r)>1
  const n=s.down[0], at=r.findIndex((v,i)=>i>8&&v[n]===0&&r[i-1][n]===1)
  if (at<0) return false
  if (n==='LINK') return falls(r,at-1)>0
  // GRANT より前の STOP の途切れは元の回路と同じく記憶しない。INIT_n は新しい取引の始まりなので 1 回までは正しい
  if (n==='STOP' && s.cut<2) return false
  return r[at].WE_n===0 || falls(r,at)>(n==='INIT_n'?1:0)
}
function judge(o={}) {
  const n=run(script(),o), once=falls(n)===1 && longest(n)<=4
  const done=n.findIndex((r,i)=>i>8&&r.PWE_n===1&&n[i-1].PWE_n===0)
  const d=n[done], hidden=once && d.TOKEN===1 && d.USED===1 && d.WE_n===1 && d.RC_OK===1 && d.ON_TIME===1
  const bad=Object.fromEntries(Object.entries(SCENES).map(([k,v])=>[k,v.filter(s=>wrong(run(script(s),o),s)).length]))
  return {normal:falls(n)>1||longest(n)>4,hidden,bad}
}

const faults=[]
for (const p of chips) {
  for (const [pin,net] of Object.entries(p.pins)) if (!['VCC','GND','NC','INIT0_n'].includes(net)) for (const v of [0,1]) faults.push({name:p.ref+'.'+pin+'='+'LH'[v],o:{fault:{ref:p.ref,pin,v}}})
  for (const v of [0,1]) faults.push({name:p.ref+' の出力が全部 '+'LH'[v],chip:true,o:{fault:{ref:p.ref,all:true,v}}})
}
for (const p of split) for (const v of [0,1]) faults.push({name:p.ref+' の出力が全部 '+'LH'[v],chip:'split',o:{fault:{ref:p.ref,all:true,v,split:true}}})
for (const [mode,t] of [['low','RC が働かない'],['high','RC がいつも時間切れ'],['fast','RC がすぐ時間切れ']]) faults.push({name:t,o:{mode}})
function classify(f) {
  let r
  try {r=judge(f.o)} catch(e) {if (!/未整定/.test(e.message)) throw e; return {...f,kind:'整定しない',bad:''}}
  const k=Object.entries(r.bad).filter(([,n])=>n).map(([k,n])=>k+' '+n)
  return {...f,kind:r.normal?'単独で危険':!k.length?'危険なし':r.hidden?'気づけず、次の異常で危険':'正常動作で気づける',bad:k.join('、')}
}
if (!isMainThread) {
  parentPort.postMessage(faults.filter((_,k)=>k%workerData.N===workerData.i).map(classify))
  process.exit()
}

const size=k=>SCENES[k].length
const base=judge()
console.log('入力:',Object.entries(made.files).map(a=>a.join(' ')).join('、'))
console.log('故障なし:',base.hidden?'正常時は 1 回だけ書く':'NG','／',Object.keys(SCENES).map(k=>k+' '+base.bad[k]+'/'+size(k)).join('、'))
const nomem=judge({memory:false})
console.log('異常の記憶（回路の外の armed）が無いとき:',Object.keys(SCENES).map(k=>k+' '+nomem.bad[k]+'/'+size(k)).join('、'))
// 片方の道が効かないまま、もう片方だけで電源の異常を止められるか
for (const [t,ref,pin] of [['監視の出力 PWR が H 固着','U4','1'],['追加の線 ALT が H 固着','RX','5']]) {
  const [n,m]=[true,false].map(memory=>['電源','電源と停止'].map(k=>SCENES[k].filter(s=>wrong(run(script(s),{memory,fault:{ref,pin,v:1}}),s)).length))
  console.log(t+': 電源',n[0]+'/'+size('電源')+'、電源と停止',n[1]+'/'+size('電源と停止'),'（記憶が無ければ',m.join('、')+'）')
  assert(n.every(x=>!x))
}
const N=Math.min(8,availableParallelism())
const all=(await Promise.all(Array.from({length:N},(_,i)=>new Promise((ok,ng)=>{
  const w=new Worker(new URL(import.meta.url),{workerData:{i,N,made}}); w.on('message',ok); w.on('error',ng)
})))).flat()
assert.equal(all.length,faults.length)
for (const [t,list] of [['足 1 本と時間の測定',all.filter(f=>!f.chip)],['IC 1 個',all.filter(f=>f.chip===true)],['IC 1 個（RC_OK と LATE を別の IC にした場合）',all.filter(f=>f.chip==='split')]]) {
  console.log(t+'の故障',list.length,'件')
  for (const k of ['単独で危険','気づけず、次の異常で危険','正常動作で気づける','整定しない','危険なし']) {
    const r=list.filter(f=>f.kind===k)
    console.log('  '+k+': '+r.length+(k==='危険なし'?'':'　'+r.map(f=>f.name+(f.bad?'('+f.bad+')':'')).join(' / ')))
  }
}
assert(base.hidden && Object.values(base.bad).every(n=>!n),'故障なしで誤りがある')

// Digital の 7474・7411・7400・7432 の DIL で同じ列を照合（74132 が無いので 7400 で代用）
if (process.argv[3]==='digital') {
  const {digital}=await import(pathToFileURL(resolve('emulator','fixture.mjs')))
  const check=digital(), names={'74x132':'74x00'}, outputs=PROBES
  const parts=[{gate:'And',a:'A',b:'B',y:'AB_MON'},{gate:'And',a:'AB_MON',b:'PF_n',y:'PWR'},...chips.map(p=>({...p,part:names[p.part]??p.part}))]
  const pick=[{},...Object.values(SCENES).flatMap(v=>v.filter((_,i)=>i%9===4))]
  const rows=pick.flatMap(s=>run(script(s))).map(v=>Object.fromEntries([...INPUTS,...outputs].map(n=>[n,v[n]])))
  const suite={id:'cutoff_fault',inputs:INPUTS,outputs,rows}
  check(suite,parts)
  for (const [ref,pin,net] of [['U2','1','SAFE'],['RX','5','VCC'],['W3','13','VCC']]) check(suite,parts.map(p=>p.ref===ref?{...p,pins:{...p.pins,[pin]:net}}:p),true)
  console.log('Digital',rows.length,'行一致、誤配線 3 種を検出')
}
