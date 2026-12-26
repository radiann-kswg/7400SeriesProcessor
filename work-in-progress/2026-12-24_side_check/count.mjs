// 起動の点検の「順と失敗の記憶」を、ゲートと FF の配線で確かめる（机上。審査待ち・未採用）。README 7 章。
//   cd <7400SeriesEmulator>; node <このファイル>        SHOW=1 で、点検の回路の線 1 本の固着を並べる
// 段 S0〜S6 は 74x4017（ここでは 1 本ずつの FF で書く）。合格した読みの「終わり」で 1 つ進む。FAIL と S は電源投入（por）だけで消え、USED は試験の間のリセットで消える。
import assert from 'node:assert/strict'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
const {simulate}=await import(pathToFileURL(resolve('emulator/engine.mjs')))
const INPUTS=['por','init','fire','tick','read','pulse','drive','zero','one']
function build({once=true,watch=true}={}) {
  const parts=[],g=(model,out,...i)=>{parts.push({model,out,in:i,ref:'U'+parts.length});return out}
  const or=(out,...i)=>i.reduce((a,b,k)=>g('OR',k===i.length-1?out:out+'t'+k,a,b))
  g('NOT','initL','init'); g('AND','w1','fire','tick'); g('AND','w2','init','read'); g('AND','rd','w1','w2'); g('NOT','rdL','rd')   // 門（4 入力 AND）
  g('XOR','x1','pulse','s1'); g('XOR','x2','drive','s1'); g('OR','bad','x1','x2')                                               // 段 1 だけ H、ほかは L が正しい
  or('no','bad',once?'used':'zero','fail'); g('NOT','ok','no')                                                                 // 3 入力 NOR
  const ff=(q,d,ck,clr)=>g('DFF_EN',q,d,ck,'zero','zero',clr)
  g('AND','ft','fire','tick'); g('NAND','lost','ft','init'); g('OR','busy','read','s2')                                         // 門の信号の途切れ（74x10 の 1 回路）。読みの間と、試験 2 の H と L の間を見る
  g('AND','abort','lost',watch?'busy':'zero'); ff('gone','one','abort','por'); g('OR','fail','miss','gone')                     // 途切れたら FAIL を立てる（実物は FAIL の FF のプリセット。模型に無いので 1 本足して書く）
  g('OR','failD','fail','bad'); ff('miss','failD','rd','por')
  g('NOT','s1L','s1'); g('OR','usedD','used','s1L'); g('OR','usedC','por','initL'); ff('used','usedD','rd','usedC')
  ff('passed','ok','rd','por')
  g('AND','step','passed','rdL')                                                                                               // 74x4017 の CP0 = passed、CP1 = rd
  for (let i=1;i<7;i++) ff('s'+i,'s'+(i-1),'step','por')
  or('some','s1','s2','s3','s4','s5','s6'); g('NOT','s0','some')
  g('NOT','failL','fail'); g('NOT','readL','read'); g('AND','done','s6','failL'); g('AND','permit','done',watch?'readL':'one')
  return parts
}
const idle={fire:1,tick:1,init:1,read:0}, rd=(p,d,x={})=>[{pulse:p,drive:d,...x},{read:1},{read:0},{fire:1,tick:1}]
const DO={L:rd(0,0),H:rd(1,1),half:rd(0,1),half2:rd(1,0),noFire:rd(0,0,{fire:0}),noTick:rd(0,0,{tick:0}),noFireH:rd(1,1,{fire:0}),noTickH:rd(1,1,{tick:0}),
  reset:[{init:0},{init:1}],inReset:[{init:0},...rd(0,0),{init:1}],cut:[{pulse:0,drive:0},{read:1},{init:0},{read:0},{init:1}],
  cutH:[{pulse:1,drive:1},{read:1},{init:0},{read:0},{init:1}],dropFire:[{pulse:0,drive:0},{read:1},{fire:0},{fire:1},{read:0}],dropTick:[{pulse:0,drive:0},{read:1},{tick:0},{tick:1},{read:0}],
  tickRuns:[{tick:0},{tick:1}],fireGone:[{fire:0},{fire:1}]}
// 期待する動き（配線とは別に書いた仕様）
const NEW=['noTickH','cutH','dropFire','dropTick','tickRuns','fireGone']          // 見張りと一緒に足した入力。見張りの無い形は、前の版と同じ入力で比べる
const DOOR=['noFire','noTick','noFireH','noTickH','inReset','cut','cutH','dropFire','dropTick'], GAP=['reset','tickRuns','fireGone']
const ref=(s,e,once,watch=true)=>{
  let {n,used,fail}=s; const v={L:0,H:1,half:2,half2:2,cut:0,cutH:1,dropFire:0,dropTick:0}[e]
  const gap=watch&&(DOOR.includes(e)||n===2&&GAP.includes(e))             // 読みの間と、試験 2 の H と L の間に、門の信号が L になったら失敗
  if (v!==undefined) {
    const want=n===1?1:0, bad=v!==want
    const pass=!bad&&!fail&&!(once&&used)
    if (n!==1) used=1
    if (bad) fail=1
    if (pass&&n<7) n=Math.min(n+1,7)
  }
  if (['reset','inReset','cut','cutH'].includes(e)) used=0
  if (gap) fail=1
  return {n,used,fail}
}
function run(parts,path,stuck) {
  const p=stuck?parts.map(x=>({...x,in:x.in.map(n=>n===stuck[0]?(stuck[1]?'one':'zero'):n)})):parts
  const events=[{por:1,zero:0,one:1,pulse:0,drive:0,...idle},{por:0},...path.flatMap(e=>DO[e])]
  const r=simulate({inputs:INPUTS,parts:p,events}); assert.equal(r.status,'settled'); return r.frames
}
const key=o=>[o.n,o.used,o.fail].join()
function explore(once,watch=true) {
  const parts=build({once,watch}),seen=new Map([[key({n:0,used:0,fail:0}),[{n:0,used:0,fail:0},[]]]]),todo=[...seen.values()]; let trials=0
  while (todo.length) {
    const [s,path]=todo.shift()
    if (s.n===7) continue                                            // 終わりの後にさらに合格の読み: 段は S6 の先へ出る。下で別に見る
    for (const e of Object.keys(DO)) {
      if (!watch&&NEW.includes(e)) continue
      const want=ref(s,e,once,watch),f=run(parts,[...path,e]),v=f.at(-1).values; trials++
      const n=[0,1,2,3,4,5,6].find(i=>v['s'+i]===1)
      if (want.n<7) { assert.deepEqual([n,v.used,v.fail],[want.n,want.used,want.fail],path.concat(e).join()); assert.equal(v.permit,+(want.n===6&&!want.fail)) }
      const flick=f.slice(-DO[e].length).some(x=>x.changes.some(c=>c.net==='permit'&&c.after===1))
      if (flick) assert.ok((s.n===5&&want.n===6||s.n===6)&&!want.fail,'途中で許可が出る '+path.concat(e))
      if (!seen.has(key(want))) { seen.set(key(want),[want,[...path,e]]); todo.push(seen.get(key(want))) }
    }
  }
  return {states:seen.size,trials}
}
const good=['L','reset','H','L','reset','L','reset','L','reset','L']
for (const once of [true,false]) console.log(once?'1 試験 1 回だけ受ける形':'受ける回数を限らない形',explore(once,false))
console.log('途切れの見張りつき',explore(true))
const parts=build(),last=(p,path,st)=>run(p,path,st).at(-1).values.permit
assert.equal(last(parts,good),1)
const twice=['L','reset','H','L','L','L','L']                       // 試験 2 の L を 4 回続けて読む（試験 3〜5 をしていない）
console.log('試験 2 で L を 4 回続けて読む: 1 回だけの形の許可',last(parts,twice),'、限らない形',last(build({once:false}),twice))
assert.equal(last(parts,twice),0); assert.equal(last(build({once:false}),twice),1)
// 設計側（Codex）の 2026-12-27 の反例: 最後の読みの途中の初期化、H と L の間の初期化、TICK が止まっていない H と L。見張りの無い形では許可が出る
const old=build({watch:false}),cx={'最後の読みの途中で初期化':good.with(9,'cut'),'H と L の間で初期化':good.toSpliced(3,0,'reset'),'H と L の間で TICK が動く':good.toSpliced(3,0,'tickRuns')}
for (const [k,p] of Object.entries(cx)) { const a=run(old,p).some(f=>f.values.permit===1),b=run(parts,p).some(f=>f.values.permit===1); console.log(k,'許可: 見張りなし',a,'、あり',b); assert.deepEqual([a,b],[true,false]) }
// 点検の回路自身の線 1 本の固着: 悪い回路（読みの 1 つが違う・抜ける・電源投入の直後）で許可が出るもの
const paths=[[],...good.flatMap((e,i)=>e==='reset'?[]:[good.with(i,e==='H'?'L':'H'),good.with(i,'half'),good.with(i,'half2'),good.toSpliced(i,1)]),twice,
  ...Object.values(cx),...good.flatMap((e,i)=>e==='reset'?[]:['noFire','noTick'].map(c=>good.with(i,c+(i===2?'H':''))))]
const nets=[...new Set(parts.map(p=>p.out))],leak=[],block=[]
for (const n of nets) for (const x of [0,1]) {
  const ps=parts.concat(); if (paths.some(p=>last(ps,p,[n,x])===1)||n==='permit'&&x) leak.push(n+'='+'LH'[x]); if (last(ps,good,[n,x])!==1||n==='permit'&&!x) block.push(n+'='+'LH'[x])
}
console.log(`点検の回路の線 ${nets.length} 本の固着 ${nets.length*2} 通り: 悪いのに許可が出る ${leak.length}、正常でも許可が出ない ${block.length}、許可は正常で、悪いときに漏れる ${leak.filter(x=>!block.includes(x)).length}`)
if (process.env.SHOW) console.log('許可は正常で、悪いときに漏れる: '+leak.filter(x=>!block.includes(x)).join(' '))
