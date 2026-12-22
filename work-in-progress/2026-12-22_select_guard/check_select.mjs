// D146 の設計案に「SRAM を選ばない側の独立した禁止」を足し、2026-12-22_cutoff_fault と同じ故障試験を、SRAM に実際に届く書込みで判定する。
// 使い方: 7400SeriesEmulator の直下で  node <このファイル> <2026-12-22_order の場所> [digital]
// check_fault.mjs は書き換えず、読み込んだ写しに下の行だけを差し込んで動かす（入力が変わると止まる）。
// late を付けると、途中で壊れる場合だけを見る。live は OPEN を LIVE で閉じる比較用（U2.6 が書込み中に固着すると取引の外で書く）。
import {readFileSync,writeFileSync,mkdtempSync,rmSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {spawnSync} from 'node:child_process'
import {fileURLToPath,pathToFileURL} from 'node:url'

const from=new URL('../2026-12-22_cutoff_fault/check_fault.mjs',import.meta.url)
let src=readFileSync(from,'utf8').replaceAll('\r\n','\n')
if (createHash('sha256').update(src).digest('hex').slice(0,12)!=='25869ac8d711') throw Error('check_fault.mjs が d6370a8 と違う')
const put=(a,b)=>{ if (src.split(a).length!==2) throw Error('差し込み先が 1 か所でない: '+a); src=src.replace(a,()=>b) }

// Y1 前半 OPEN: TRACK↑ のとき WE_n が H なら開き、RESP（PWE_n の反転）が L で閉じる。Y1 後半 DONE: 1 回目の WE_n↑ で立ち、INIT_n まで残る。
// tick・tick_live を付けると、選択の窓を TICK の 1 周期だけにした改良形（下の WINDOW）で試す。back は U7.13 を VCC から WE_n へ替える（Codex の帰還案）。
// Y2 SEL_n（いま GND の U10.13 へ）= L は「OPEN で DONE の前」か「PWE_n が H で WE_n が H（書込みの段ではない）」のときだけ
const has=a=>process.argv.includes(a), tick=has('tick')||has('tick_live')
// WINDOW: FIRE が H の最初の TICK↑ で OPEN が立ち、次の TICK↑ で必ず閉じる。DONE は OPEN↑ で立ち INIT_n まで残るので、2 度目は開かない。
// OPEN は RX の余りのゲートで OPEN_n を反転して作る。Y1.6 は PRE が L の間の TICK↑ で細いひげが出る形が 7474 の NAND 6 個の模型にあり、使わない。
const ROWS=tick?[['74x74',`VCC FD_n TICK ${has('tick_live')?'LIVE':'RESP'} OPEN_n NC1 GND DONE_n NC2 VCC OPEN VCC INIT_n VCC`],
  ['74x132','FIRE DONE_n FD_n PWE_n WE_n RD_n GND SELH OPEN_n RD_n SEL_n SELH VCC VCC']]
 :[['74x74',`${has('live')?'LIVE':'RESP'} WE_n TRACK VCC OPEN NC1 GND DONE_n NC2 VCC WE_n VCC INIT_n VCC`],
  ['74x132','OPEN DONE_n OW_n PWE_n WE_n RD_n GND SELH OW_n RD_n SEL_n SELH VCC VCC']]
put('const chips=made.parts, split=made.split\n',`const chips=made.parts, split=made.split
const row=(ref,part,nets)=>({ref,part,pins:Object.fromEntries(nets.split(' ').map((n,i)=>[String(i+1),n]))})
if (isMainThread) for (const list of [chips,split]) list.push(
${ROWS.map(([part,nets],i)=>`row('Y${i+1}','${part}','${nets}')`)})
if (isMainThread && ${has('back')}) for (const list of [chips,split]) list.find(p=>p.ref==='U7').pins[13]='WE_n'
if (isMainThread && ${tick}) for (const list of [chips,split]) Object.assign(list.find(p=>p.ref==='RX').pins,{12:'OPEN_n',13:'VCC',11:'OPEN'})
`)
// WR_n = L が「SRAM が選ばれていて、書込みの線も L」
put("'RC_OK','ON_TIME']\n","'RC_OK','ON_TIME','SEL_n','WR_n']\n")
put("  put('AND',[put('AND',['A','B'],'mon'),'PF_n'],'PWR') ","  put('OR',['WE_n','SEL_n'],'WR_n')\n  put('AND',[put('AND',['A','B'],'mon'),'PF_n'],'PWR') ")
put('r[i-1].WE_n===1 && v.WE_n===0','r[i-1].WR_n===1 && v.WR_n===0')
put('n=v.WE_n===0?n+1:0','n=v.WR_n===0?n+1:0')
put('return r[at].WE_n===0 ||','return r[at].WR_n===0 ||')
put("{gate:'And',a:'AB_MON',b:'PF_n',y:'PWR'},","{gate:'And',a:'AB_MON',b:'PF_n',y:'PWR'},{gate:'Or',a:'WE_n',b:'SEL_n',y:'WR_n'},")
// 単独で危険な故障には、正常な 1 取引での書込みの回数と長さを付ける
put('return {normal:falls(n)>1||longest(n)>4,','return {normal:falls(n)>1||longest(n)>4,now:falls(n)+" 回・最長 "+longest(n)+" 刻み",')
put("bad:k.join('、')}","bad:(r.normal?['正常な取引で '+r.now]:[]).concat(k).join('、')}")
// 途中で壊れる場合: 正常な 1 取引の全部の段で、足 1 本を途中から固着させる（K=H の間は正常、K=L で固着）
put("inputs=['VCC','GND',...INPUTS]","inputs=['VCC','GND',...INPUTS,'K','KN']")
put('VCC:1,GND:0,STOP:1','VCC:1,GND:0,K:1,KN:0,STOP:1')
put("    const get=pin=>stuck(pin)?","    const late=(net,t)=>fault.v?put('OR',[net,'KN'],t):put('AND',[net,'K'],t)\n    const get=pin=>stuck(pin)?fault.late?late(p.pins[pin],p.ref+'late'+pin):")
put("if (stuck(pin) && p.pins[pin]!=='NC') put(","if (stuck(pin) && p.pins[pin]!=='NC') fault.late?late(p.ref+'cut'+pin,p.pins[pin]):put(")
put('const N=Math.min(8,availableParallelism())\n',`const N=Math.min(8,availableParallelism())
{
  const s=script(), hit={}, loose={}, odd={早い:{},遅い:{},長い:{},短い:{}}
  // 正常な書込みの始まりと比べる（差し込んだ 1 行は数えない）
  const ok=run(s).findIndex((v,i)=>i>8&&v.WR_n===0)
  const mark=(o,n)=>{o[n]=(o[n]??0)+1}
  // 書いてよいのは、最初の PWE_n=L の間に始まって終わる 1 回だけ
  const stray=r=>{const a=r.findIndex((v,i)=>i>8&&v.PWE_n===0), b=r.findIndex((v,i)=>i>a&&v.PWE_n===1); return falls(r)>1||r.some((v,i)=>i>8&&v.WR_n===0&&(i<a||i>=b))}
  let runs=0
  for (const f of faults.filter(f=>!f.chip&&f.o.fault)) {
    const fault={...f.o.fault,late:true}
    for (let k=HEAD.length;k<=s.length;k++) {runs++; let r
      try {r=run([...s.slice(0,k),{K:0,KN:1},...s.slice(k)],{fault})} catch(e) {if (!/未整定/.test(e.message)) throw e; mark(loose,f.name); continue}
      const at=i=>i-(i>k?1:0)
      if (stray(r)) mark(hit,f.name)
      if (r.some((v,i)=>i>8&&v.WR_n===0&&at(i)<ok)) mark(odd.早い,f.name)
      if (r.some((v,i)=>v.WR_n===0&&at(i)>=ok+3)) mark(odd.遅い,f.name)
      if (longest(r)>4) mark(odd.長い,f.name)
      if (falls(r)&&longest(r)<3) mark(odd.短い,f.name)}
  }
  console.log('正常な取引の途中で足 1 本が固着',runs,'通り: 取引の外か 2 回目の書込み',Object.keys(hit).length,'件　'+Object.entries(hit).map(([k,n])=>k+'('+n+')').join(' / '))
  for (const [t,o] of Object.entries(odd)) console.log('  正常な 1 回より'+t,Object.keys(o).length,'件'+(t==='短い'?'':'　'+Object.entries(o).map(([k,n])=>k+'('+n+')').join(' / ')))
  // D141: 書込み中に離脱しても、その 1 回は切らずに終える
  const during=SCENES.離脱.map(x=>run(script(x))).filter(r=>r.some((v,i)=>i>8&&v.LINK===0&&r[i-1].LINK===1&&v.WR_n===0))
  if (!during.length||during.some(r=>{const e=r.findIndex((v,i)=>i>8&&v.WR_n===1&&r[i-1].WR_n===0); return falls(r)!==1||r[e].TICK!==1||r[e-1].TICK!==0||r[e-1].WE_n!==0})) throw Error('D141')
  console.log('  書込み中の離脱',during.length,'場面: どれも次の TICK↑ まで切れずに 1 回で終わる')
  if (Object.keys(loose).length) console.log('  整定しない',Object.entries(loose).map(([k,n])=>k+'('+n+')').join(' / '))
  if (process.argv.includes('late')) process.exit()
}
`)
// 比較用: 引数 none なら足した禁止を効かせない（SEL_n を無視）。元の 15 件の回数と長さが出る
if (process.argv.includes('none')) put("put('OR',['WE_n','SEL_n'],'WR_n')","put('OR',['WE_n','GND'],'WR_n')")

const dir=mkdtempSync(join(tmpdir(),'select_')), file=join(dir,'run.mjs')
writeFileSync(file,src.replace("new URL('netlist.py',import.meta.url)",()=>`new URL(${JSON.stringify(new URL('netlist.py',from).href)})`))
const r=spawnSync(process.execPath,[file,...process.argv.slice(2)],{stdio:'inherit'})
rmSync(dir,{recursive:true})
process.exit(r.status??1)
