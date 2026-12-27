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
const has=a=>process.argv.includes(a)
const put=(a,b)=>{ if (src.split(a).length!==2) throw Error('差し込み先が 1 か所でない: '+a); src=src.replace(a,()=>b) }

// Y1 前半 OPEN: TRACK↑ のとき WE_n が H なら開き、RESP（PWE_n の反転）が L で閉じる。Y1 後半 DONE: 1 回目の WE_n↑ で立ち、INIT_n まで残る。
// tick・tick_live を付けると、選択の窓を TICK の 1 周期だけにした改良形（下の WINDOW）で試す。back は U7.13 を VCC から WE_n へ替える（Codex の帰還案）。
// Y2 SEL_n（いま GND の U10.13 へ）= L は「OPEN で DONE の前」か「PWE_n が H で WE_n が H（書込みの段ではない）」のときだけ
const tick=has('tick')||has('tick_live')||has('series')
// series: Codex の直列スイッチ案（設計側 fac6aea の select_guard.md 2 節）。端子の表から結線し直し、こちらの試験をそのまま通す
const series=has('series')
// join: wait の期限のシュミット入力のゲートを、試験の入力ではなく IC のゲートとして載せる（DA.8 = A の経路、DB.8 = B の経路。74x132 を経路ごとに 1 個）。
//   sep と一緒に使うと、OPEN の反転は A の期限の IC の空き（DA.11）に入る（設計側の分離案と同じ同居）。sepb は B の期限の IC の空き（DB.11）に入れる比較用。
//   試験の入力は RC の節（RCA・RCB。期限が切れたら H）になり、EXP_n は DA.8・DB.8 の出力になる。故障が無ければ join なしと同じ値になる
const home=has('join')&&has('wait')&&has('slot')&&series, sepb=has('sepb')&&home, sep=(has('sep')||sepb)&&tick
// waitx・waiti（wait sep join と一緒に使う）: 許可の前の停止でも失効する形（枠の担当の下書き ../2026-12-24_rx_recheck/ 6 節の独立の照合用。採用していない）。
//   結線は同じ節の表のとおり。INIT_n からの期限を足し、切れたら LATE（W3.4）を立てて異常を残す。WAITA = INIT_n AND SEEN_n（書けたら放電）
//   waitx: 許可からの期限（24 行）はそのままで、A は PREA → LOST_n、B は PREB → B1.10。A の側は全部 DB、B の側は全部 DA ／ waiti: 期限 2 つとも INIT_n から（36 行）
const preX=home&&sep&&!sepb&&has('waitx'), preI=home&&sep&&!sepb&&!preX&&has('waiti')
if ((has('waitx')||has('waiti'))&&!preX&&!preI) throw Error('waitx・waiti は series slot wait sep join と一緒に使う')
// 期限の RC: [入力の名前, 充電する線, 行の数]
const TIMERS=[['RCA',preI?'WAITA':'TOKEN'],['RCB',preI?'INIT_n':'PASS2'],...(preX?[['PREA','WAITA'],['PREB','INIT_n']]:[])]
// WINDOW: FIRE が H の最初の TICK↑ で OPEN が立ち、次の TICK↑ で必ず閉じる。DONE は OPEN↑ で立ち INIT_n まで残るので、2 度目は開かない。
// OPEN は RX の余りのゲートで OPEN_n を反転して作る。Y1.6 は PRE が L の間の TICK↑ で細いひげが出る形が 7474 の NAND 6 個の模型にあり、使わない。
const ROWS=tick?[['74x74',`VCC FD_n TICK ${series?'SAFE_B':has('tick_live')?'LIVE':'RESP'} OPEN_n NC1 GND DONE_n NC2 VCC ${series?'OPEN_CLK INIT_n':'OPEN VCC'} INIT_n VCC`],
  ['74x132',`${series?'FB':has('gate')?'FIREW':'FIRE'} DONE_n FD_n ${has('gate')?'RDW VCC':'PWE_n WE_n'} RD_n GND SELH OPEN_n RD_n SEL_n SELH VCC VCC`]]
 :[['74x74',`${has('live')?'LIVE':'RESP'} WE_n TRACK VCC OPEN NC1 GND DONE_n NC2 VCC WE_n VCC INIT_n VCC`],
  ['74x132','OPEN DONE_n OW_n PWE_n WE_n RD_n GND SELH OW_n RD_n SEL_n SELH VCC VCC']]
put('const chips=made.parts, split=made.split\n',`const chips=made.parts, split=made.split
const row=(ref,part,nets)=>({ref,part,pins:Object.fromEntries(nets.split(' ').map((n,i)=>[String(i+1),n]))})
if (isMainThread) for (const list of [chips,split]) list.push(
${ROWS.map(([part,nets],i)=>`row('Y${i+1}','${part}','${nets}')`)})
if (isMainThread && ${has('back')}) for (const list of [chips,split]) list.find(p=>p.ref==='U7').pins[13]='WE_n'
if (isMainThread && ${tick}) for (const list of [chips,split]) Object.assign(list.find(p=>p.ref==='RX').pins,{12:'OPEN_n',13:'VCC',11:'OPEN'})
// sep: OPEN の反転を RX から別の IC（DA。74x132 の 1 回路だけ使う）へ移す比較用（2026-12-24。採用していない）。
//   RX には HOT の遮断（TRIP_n・CUT・READY）と OPEN の反転が同居していて、RX の出力が全部 H に固着すると両方が一緒に効かなくなる（設計側の 12/24 04:00 の反例。下の latent）
if (isMainThread && ${sep}) for (const list of [chips,split]) Object.assign(list.find(p=>p.ref==='RX').pins,{12:'GND',13:'GND',11:'NC'})
if (isMainThread && ${home||sep}) for (const list of [chips,split]) list.push(row('DA','74x132','VCC VCC NC VCC VCC NC GND ${home?'EXPA_n RCA VCC':'NC VCC VCC'} ${sep&&!sepb?'OPEN OPEN_n VCC':'NC VCC VCC'} VCC'))
if (isMainThread && ${home}) for (const list of [chips,split]) list.push(row('DB','74x132','VCC VCC NC VCC VCC NC GND EXPB_n RCB VCC ${sepb?'OPEN OPEN_n VCC':'NC VCC VCC'} VCC'))
if (isMainThread && ${series}) for (const list of [chips,split]) {
  const pin=(ref,o)=>Object.assign(list.find(p=>p.ref===ref).pins,o)
  pin('U1',{12:'INIT_n'}); pin('U2',{6:'WA_n',12:'DA'}); pin('U6',{12:'OPEN'}); pin('U7',{11:'WA_n'}); pin('X2',{4:'OPEN',5:'PREARM',6:'OPEN_CLK'})
  list.push(row('B1','74x74','KEEP2 NEW_B GRANT VCC PASS2 NC GND NEW_B NC VCC GRANT INIT_n INIT_n VCC'),
    row('G1','74x11','STOP INIT_n LOG SAFE2 FIX KEEP2 GND SAFE_B SAFE2 TRIP2_n ON_TIME SAFE2 PWR VCC'),
    row('G2','74x132','FIRE PASS2 nFB nFB VCC FB GND TRIP2_n HOT2 VCC SENSE WE_n VCC VCC'),
    row('G3','74x11','INIT_n NEXT GND GND GND NC GND NC GND GND GND DA VCC VCC'))
}
// pwewin: 2 本目の経路（FB = FIRE と PASS2）に「PWE_n が L」を足す。X2 の余りの OR 1 つで nFBW = OR(nFB, PWE_n) を作り、G2.4 へ入れる（IC は増えない）
if (isMainThread && ${has('pwewin')&&series}) for (const list of [chips,split]) {Object.assign(list.find(p=>p.ref==='X2').pins,{12:'nFB',13:'PWE_n',11:'nFBW'}); list.find(p=>p.ref==='G2').pins[4]='nFBW'}
// slot: 時刻の照合の比較用の形（2026-12-24。採用していない）。A・B の経路それぞれに 74x74 を 2 個ずつ足す（合わせて 4 個、ゲートは足さない）。
//   SLOT: TRACK を初めて取り込んだ TICK↑ から次の TICK↑ までの 1 周期だけ H。T2 が立つと消されたままになる（INIT_n まで 1 回だけ）
//   PAST: SLOT を 1 周期遅らせたもの。T2 を非同期に立てる（枠が過ぎた） ／ FSEEN: FIRE を TICK↑ で取り込んだもの。立上りで T2 を立てる（FIRE を見た）
//   A は U7.13（VCC だった ACK の余りの入力）へ SLOTA。B は pwewin の OR の PWE_n の代わりに SLOTB_n（nFBW = OR(nFB, SLOTB_n)）
//   書けるのは「TRACK を初めて見た次の TICK↑ で、FIRE をそこで初めて見る」ときだけ。TRACK か FIRE のどちらかが 1 周期ずれると書かない
//   wait（slot と一緒に使う）: 開始待ちの期限の比較用。許可（A は TOKEN、B は PASS2）が H のまま WAIT 行（既定 24）続いたら、経路ごとの線 EXP_n が L になり、PAST のプリセットから T2 を立てて SLOT を消す。
//   時計に頼らない RC とシュミットの反転を経路ごとに 1 組ずつ置く想定で、模型では書込みの幅の RC と同じく行の数で数える（下の wait の差し込み）
if (isMainThread && ${has('slot')&&series}) for (const list of [chips,split]) {
  for (const s of ['A','B']) list.push(
    row('S'+s+'1','74x74','T2'+s+'_n TRACK TICK VCC SLOT'+s+' '+(s==='A'?'NC':'SLOTB_n')+' GND PAST'+s+'_n NC '+(${has('wait')}?'EXP'+s+'_n':'VCC')+' TICK SLOT'+s+' INIT_n VCC'),
    row('S'+s+'2','74x74','INIT_n FIRE TICK VCC FSEEN'+s+' NC GND T2'+s+'_n NC PAST'+s+'_n FSEEN'+s+' VCC INIT_n VCC'))
  list.find(p=>p.ref==='U7').pins[13]='SLOTA'
  Object.assign(list.find(p=>p.ref==='X2').pins,{12:'nFB',13:'SLOTB_n',11:'nFBW'}); list.find(p=>p.ref==='G2').pins[4]='nFBW'
}
if (isMainThread && ${preX||preI}) for (const list of [chips,split]) {
  const pin=(ref,o)=>{const q=list.find(p=>p.ref===ref).pins; for (const [k,v] of Object.entries(o)) q[k]=v}
  pin('W3',{4:'LOST_n'})
  if (${preX}) {
    pin('DA',{4:'PREB',5:'PREB',6:'PREB_n',8:'EXPB_n',9:'RCB',10:'RCB'}); pin('B1',{10:'PREB_n'})
    pin('DB',{1:'INIT_n',2:'SEEN_n',3:'WAITA_n',4:'WAITA_n',5:'WAITA_n',6:'WAITA',8:'EXPA_n',9:'RCA',10:'RCA',11:'LOST_n',12:'PREA',13:'WA_n'})
  } else {pin('DA',{1:'INIT_n',2:'SEEN_n',3:'WAITA_n',4:'WAITA_n',5:'WAITA_n',6:'WAITA'}); pin('DB',{1:'RCA',2:'WA_n',3:'LOST_n'})}
}
// 証人（seen）: TICK↑ の直前に SRAM へ届く書込みが L だったことを Z1 前半で取り、後半で INIT_n まで覚える。X2 の余りの OR を 1 つ使う。完了の条件にだけ使う
if (isMainThread && ${has('seen')}) for (const list of [chips,split]) {
  Object.assign(list.find(p=>p.ref==='X2').pins,${series?"{9:'WE_n',10:'SEL_n',8:'WS_n'}":"{4:'WE_n',5:'SEL_n',6:'WS_n'}"})
  list.push(row('Z1','74x74','VCC WS_n TICK INIT_n CAUGHT_n NC GND ${preX||preI?'SEEN_n':'NC'} SEEN CAUGHT_n GND GND INIT_n VCC'))
  // gate: 窓を開く条件に、LIVE や SAFE を通らない LOG と STOP の線を直に足す（D141 の 1 回は切らない）。PWR が落ちたら読出しの選択も外す
  // series では G3 の余りのゲート 2 つで、電源の予告による読出しの選択解除だけを足す（IC は増えない）
  if (${has('gate')&&series}) Object.assign(list.find(p=>p.ref==='G3').pins,{3:'PWE_n',4:'WE_n',5:'PWR',6:'RDW',9:'PWE_n',10:'PWR',11:'VCC',8:'RDC'})
  if (${has('gate')&&!series}) list.push(row('V1','74x11','FIRE LOG PWE_n WE_n PWR RDW GND RDC PWE_n PWR VCC FIREW STOP VCC'))
  // 読出しの見張り: PWE_n が H なのに選択が外れたままの TICK↑ が 2 回続いたら BADR_n=L。書込みの段では消える。異常の記憶 armed と停止へ渡す
  list.push(row('R1','74x74','${has('gate')?'RDC':'PWE_n'} SEL_n TICK VCC BAD1 NC GND BADR_n NC VCC TICK BAD1 ${has('gate')?'RDC':'PWE_n'} VCC'))
}
// addr（slot と一緒に使う）: 書く瞬間の番地の番（../2026-12-23_pmem_sdp/README.md 2 章の終わり。採用していない）のうち、覚えるゲート AG だけを足す。
//   番地は一致しているものとし、比べる IC の出力 EQ_n は GND で置く（番地の側の故障は addr_guard.py で見る。EQ_n が H のままの故障は AG.1=H）
if (isMainThread && ${has('addr')}) for (const list of [chips,split]) {
  const y=list.find(p=>p.ref==='Y2').pins; if (y[13]!=='VCC') throw Error('Y2.13 が VCC でない'); y[13]='OKA'
  list.push(row('AG','74x132','GND RESP MIS_n MIS_n OKA BADA GND OKA BADA INIT_n NC GND GND VCC'))
  // again（addr と一緒に使う）: 書込みの終わり（WS_n の立上り）が 2 回来たら異常とする 74x74 を足し、Y2.13 をその出力 OK2 へ移す。番のラッチ OKA はプリセットへ入れる。
  // KD は「INIT_n か TWICE_T が H なら消さない」の OR（抵抗 1 本とダイオード 1 本で作る想定。TWICE_T は起動の点検が 2 回目を作るときだけ H、ふだん L）（../2026-12-23_pmem_sdp/README.md 2 章の終わり「割れたら印を出す形」。採用していない）
  if (${has('again')}) {y[13]='OK2'; list.push(row('AF','74x74','CLR1_n VCC WS_n VCC ENDED NC GND OK2 NC OKA WS_n ENDED INIT_n VCC'),row('KD','74x32','INIT_n GND CLR1_n GND GND NC GND NC GND GND NC GND GND VCC'))}
}
`)
// stopmem: 異常の記憶 armed に STOP の途切れも覚えさせ、許可（GRANT）より前の途切れも誤りに数える
if (has('stopmem')) {
  put("(seen.PWR===0 || seen.READY===0)","(seen.PWR===0 || seen.READY===0 || seen.STOP===0)")
  put("  if (n==='STOP' && s.cut<2) return false\n","  if (n==='STOP') return falls(r,at)>0||r[at].WE_n===0\n")
}
// 異常の始まりを、最初の段の行（改良形 6、直列案 8）から探す。元の i>8 では、最初の段の途切れを見落とす
put("i>8&&v[n]===0&&r[i-1][n]===1","i>5&&v[n]===0&&r[i-1][n]===1")
// wire:REF.PIN=線 で 1 本だけ繋ぎ替える（検査が誤りを見つけられるかを見る対照）
for (const a of process.argv.filter(a=>a.startsWith('wire:'))) {
  const [,ref,pin,net]=a.match(/^wire:(\w+)\.(\d+)=(\w+)$/)
  put("// 1 取引。電源が良くない","if (isMainThread) for (const list of [chips,split]) list.find(p=>p.ref==='"+ref+"').pins["+pin+"]='"+net+"'\n// 1 取引。電源が良くない")
}
// WR_n = L が「SRAM が選ばれていて、書込みの線も L」
put("'RC_OK','ON_TIME']\n","'RC_OK','ON_TIME','SEL_n','WR_n'"+(has('seen')?",'SEEN','BADR_n'":'')+(series?",'SENSE'":'')+"]\n")
put("  put('AND',[put('AND',['A','B'],'mon'),'PF_n'],'PWR') ","  put('OR',['WE_n','SEL_n'],'WR_n')\n  put('AND',[put('AND',['A','B'],'mon'),'PF_n'],'PWR') ")
put('r[i-1].WE_n===1 && v.WE_n===0','r[i-1].WR_n===1 && v.WR_n===0')
put('n=v.WE_n===0?n+1:0','n=v.WR_n===0?n+1:0')
put('return r[at].WE_n===0 ||','return r[at].WR_n===0 ||')
put("{gate:'And',a:'AB_MON',b:'PF_n',y:'PWR'},","{gate:'And',a:'AB_MON',b:'PF_n',y:'PWR'},{gate:'Or',a:'WE_n',b:'SEL_n',y:'WR_n'},")
// BADR_n は最初の TICK↑ 2 回まで値が決まらないので、Digital との照合から外す
put('outputs=PROBES\n',"outputs=PROBES.filter(n=>n!=='BADR_n')\n")
if (series) {
  // 2 個の常開スイッチの直列。両方オンのときだけ WE_n を L に引く。sw は片方の開放・短絡
  put("  for (const p of fault.split?split:chips) {","  put('NAND',[fault.sw==='openA'?'GND':fault.sw==='shortA'?'VCC':rd('S','PULSE','p'),fault.sw==='openB'?'GND':fault.sw==='shortB'?'VCC':rd('S','OPEN','o')],'WE_n')\n  for (const p of fault.split?split:chips) {")
  // 2 本目の RC。WE_n そのもの（SENSE）を測る。rc2 はその故障
  put("const INPUTS=[","const INPUTS=['HOT2',")
  put("let seen={DRIVE:0},","let hot2=0,on2=0,off2=OFF, seen={DRIVE:0},")
  put("      if (raw.PREARM) s.live=true","      if (seen.SENSE===1) {on2++;off2=0} else if (++off2>=OFF) on2=0\n      const n2=fault.rc2==='low'?0:fault.rc2==='high'?1:fault.rc2==='fast'?+(seen.SENSE===1):+(on2>=LIMIT||(hot2===1&&off2<OFF))\n      if (raw.PREARM) s.live=true")
  put("if (next!==hot || now!==log) {hot=next;log=now;","if (next!==hot || now!==log || n2!==hot2) {hot=next;log=now;hot2=n2;")
  put("{HOT:hot,LOG:log}]","{HOT:hot,HOT2:hot2,LOG:log}]")
  // 監視を入れる前に、使い切りの記憶を 1 回の GRANT と TICK で整える（同 2 節）
  put("{A:1,B:1,PF_n:1},{PREARM:1}","{A:1,B:1,PF_n:1},{GRANT:1,TICK:1},{GRANT:0,TICK:0},{PREARM:1}")
  put("function classify(f) {","for (const v of ['low','high','fast']) faults.push({name:'2 本目の RC '+v,o:{fault:{rc2:v}}})\nfor (const v of ['shortA','shortB','openA','openB']) faults.push({name:'スイッチ '+v,o:{fault:{sw:v}}})\nfunction classify(f) {")
  put("const parts=[{gate:'And',a:'A',b:'B',y:'AB_MON'}","const parts=[{gate:'And',a:'PULSE',b:'OPEN',y:'SINK'},{gate:'Not',a:'SINK',y:'WE_n'},{gate:'And',a:'A',b:'B',y:'AB_MON'}")
}
// 単独で危険な故障には、正常な 1 取引での書込みの回数と長さを付ける
put('return {normal:falls(n)>1||longest(n)>4,','return {normal:falls(n)>1||longest(n)>4,now:falls(n)+" 回・最長 "+longest(n)+" 刻み",')
put("bad:k.join('、')}","bad:(r.normal?['正常な取引で '+r.now]:[]).concat(k).join('、')}")
// 途中で壊れる場合: 正常な 1 取引の全部の段で、足 1 本を途中から固着させる（K=H の間は正常、K=L で固着）
put("inputs=['VCC','GND',...INPUTS]","inputs=['VCC','GND',...INPUTS,'K','KN']")
put('VCC:1,GND:0,STOP:1','VCC:1,GND:0,K:1,KN:0,STOP:1')
// wait: 開始待ちの期限（比較用）。許可が H の行を経路ごとに数え、WAIT 行で EXP_n を L にする。許可が L に戻ればすぐ数え直す
if (has('wait') && has('slot') && series) {
  const WAIT=+(process.argv.find(a=>/^wait=/.test(a))??(preI?'wait=36':'wait=24')).slice(5), PRE=+(process.argv.find(a=>/^pre=/.test(a))??'pre=36').slice(4)
  // join では入力の名前と向きが変わる（RC の節。期限が切れたら H）
  const [NA,NB,INV]=home?['RCA','RCB','1-']:['EXPA_n','EXPB_n','']
  put("const INPUTS=['HOT2',","const INPUTS=['HOT2','"+NA+"','"+NB+"',"+(preX?"'PREA','PREB',":''))
  put("'RC_OK','ON_TIME','SEL_n','WR_n'","'RC_OK','ON_TIME','PASS2',"+(preX||preI?"'WAITA',":'')+"'SEL_n','WR_n'")
  put("VCC:1,GND:0,K:1,KN:0,STOP:1","VCC:1,GND:0,K:1,KN:0,"+NA+":"+(home?0:1)+","+NB+":"+(home?0:1)+(preX?',PREA:0,PREB:0':'')+",STOP:1")
  // ea・eb は回路に入っている値、pa・pb は数えた結果。
  // 時間切れ（H→L）は次の行の入力と一緒に入れる（行を足さない。足すと WR_n が L の行の数が変わり、「短い」「長い」の判定がずれる）。
  // 戻り（L→H）は、書込みの幅の RC と同じく 1 行足して入れる（時計の縁と重ねない）。waitedge を付けると戻りも次の行の入力と一緒に入れる:
  // 戻りと TICK↑ が重なると、PAST のプリセットの解除と取り込みが重なり、PAST の時計の足に途中固着の試験の切替えが入った模型では値が決まらない（整定しない）
  put("let hot2=0,on2=0,off2=OFF, seen={DRIVE:0},","let hot2=0,on2=0,off2=OFF, wa=0,wb=0,ea=1,eb=1,pa=1,pb=1, wx=0,wy=0,ex=1,ey=1,px=1,py=1, seen={DRIVE:0},")
  put("      if (raw.PREARM) s.live=true","      wa=seen."+(preI?'WAITA':'TOKEN')+"===1?wa+1:0; wb=seen."+(preI?'INIT_n':'PASS2')+"===1?wb+1:0; pa=+(wa<"+WAIT+"); pb=+(wb<"+WAIT+")"+(preX?"; wx=seen.WAITA===1?wx+1:0; wy=seen.INIT_n===1?wy+1:0; px=+(wx<"+PRE+"); py=+(wy<"+PRE+")":'')+"\n      if (raw.PREARM) s.live=true")
  put("yield [t++,{...e,WATCH:watch,LOG:log,HOT:hot}]","yield [t++,{...e,WATCH:watch,LOG:log,HOT:hot,"+NA+":"+INV+"(ea=pa),"+NB+":"+INV+"(eb=pb)"+(preX?",PREA:1-(ex=px),PREB:1-(ey=py)":'')+"}]")
  if (!has('waitedge')) {
    put("if (next!==hot || now!==log || n2!==hot2) {hot=next;log=now;hot2=n2;","if (next!==hot || now!==log || n2!==hot2 || pa>ea || pb>eb || px>ex || py>ey) {hot=next;log=now;hot2=n2;ea=Math.max(ea,pa);eb=Math.max(eb,pb);ex=Math.max(ex,px);ey=Math.max(ey,py);")
    put("{HOT:hot,HOT2:hot2,LOG:log}]","{HOT:hot,HOT2:hot2,LOG:log,"+NA+":"+INV+"ea,"+NB+":"+INV+"eb"+(preX?",PREA:1-ex,PREB:1-ey":'')+"}]")
  }
}
// 2 つ目の故障 also（hidden で使う）。固着の値は足ごとに引く
put("    const stuck=pin=>fault.ref===p.ref && (fault.pin===pin || fault.all && outs(p).includes(pin))","    const hits=pin=>[fault,fault.also].find(f=>f&&f.ref===p.ref&&(f.pin===pin||f.all&&outs(p).includes(pin))), stuck=pin=>!!hits(pin)")
put("const get=pin=>stuck(pin)?(fault.v?'VCC':'GND')","const get=pin=>stuck(pin)?(hits(pin).v?'VCC':'GND')")
put("put('AND',[fault.v?'VCC':'GND','VCC'],p.pins[pin])","put('AND',[hits(pin).v?'VCC':'GND','VCC'],p.pins[pin])")
put("    const get=pin=>stuck(pin)?","    const late=(net,t)=>fault.v?put('OR',[net,'KN'],t):put('AND',[net,'K'],t)\n    const get=pin=>stuck(pin)?fault.late?late(p.pins[pin],p.ref+'late'+pin):")
// cross: 基板をまたぐ線の途切れ。fault.open={side:{IC:基板}, from:{線:出す側}, v:{線:途切れた側で読む値}}。出す側と違う基板の IC だけが、K=L の間その値を読む
put("  put('AND',[put('AND',['A','B'],'mon'),'PF_n'],'PWR') ","  const rd=(ref,net,t)=>{const o=fault.open; return o&&net in o.v&&(o.side[ref+'.'+unit(ref,t)]??o.side[ref])!==o.from[net]?put(o.v[net]?'OR':'AND',[net,o.v[net]?'KN':'K'],ref+'open'+t):net}\n  put('AND',[put('AND',['A','B'],'mon'),'PF_n'],'PWR') ")
put("const get=pin=>stuck(pin)?fault.late","const get=pin=>fault.open?rd(p.ref,p.pins[pin],pin):stuck(pin)?fault.late")
put("  put('OR',['WE_n','SEL_n'],'WR_n')\n","")
put("  for (const p of fault.split?split:chips) {","  put('OR',[rd('SRAM','WE_n','w'),rd('SRAM','SEL_n','s')],'WR_n')\n  for (const p of fault.split?split:chips) {")
put("if (stuck(pin) && p.pins[pin]!=='NC') put(","if (stuck(pin) && p.pins[pin]!=='NC') fault.late?late(p.ref+'cut'+pin,p.pins[pin]):put(")
put('// fault={ref,pin,v} は足 1 本',`const unit=(ref,pin)=>{const p=chips.find(p=>p.ref===ref); return !p?0:p.part==='74x74'?+(+pin>7):units(p).findIndex(u=>u.includes(+pin))}
// fault={ref,pin,v} は足 1 本`)
put('const N=Math.min(8,availableParallelism())\n',`const N=Math.min(8,availableParallelism())
{
  const s=script(), hit={}, loose={}, odd={早い:{},遅い:{},長い:{},短い:{}}
  // 正常な書込みの始まりと比べる（差し込んだ 1 行は数えない）
  const ok=run(s).findIndex((v,i)=>i>8&&v.WR_n===0)
  const mark=(o,n)=>{o[n]=(o[n]??0)+1}
  // 書いてよいのは、最初の PWE_n=L の間に始まって終わる 1 回だけ
  const stray=r=>{const a=r.findIndex((v,i)=>i>8&&v.PWE_n===0), b=r.findIndex((v,i)=>i>a&&v.PWE_n===1); return falls(r)>1||r.some((v,i)=>i>8&&v.WR_n===0&&(i<a||i>=b))}
  // parts: 試験に使った IC の表を JSON で出して終わる（空きのゲートと FF を数えるため）
  if (process.argv.includes('parts')) {console.log(JSON.stringify(chips)); process.exit()}
  // refire: 手順の線（FIRE・TRACK・GRANT・PROBE）が、2 語ぶんの取引のどこかで w 段だけ逆の値になって戻る（再入力・再送）。
  // 段は台本の 1 行（TICK の 1 周期は 3 段）。refs=U2,U1,sw の形で IC を挙げると、その IC の足 1 本の固着・出力が全部固着（最初から）と重ねる。sw は直列のスイッチの開放と短絡、all は試験にある故障の全部（約 20 分）
  if (process.argv.includes('refire')) {
    const arg=(k,d)=>(process.argv.find(a=>a.startsWith(k+'='))??k+'='+d).slice(k.length+1).split(',').filter(Boolean)
    const lines=arg('lines','FIRE,TRACK,GRANT,PROBE'), refs=arg('refs',''), W=[1,2,3,6]
    const bad=['2 回書く','PWE_n=H の間に書く','短い','長い'], note=['早い','遅い','次の語で 1 回']
    // note の 3 つは、書くのは 1 回・幅も正常だが、始まりか終わりの TICK↑ の番号が正常な 1 回と違う。D152 では不合格（早い書込み、正常な終わりを越える書込み）。
    // 2026-12-24 まで「遅い」を正常に数え、note を危険に数えていなかった（設計側の 12/23 21:59 の指摘）。危険の数え方は変えず、時刻のずれを別に数える
    // WR_n が L の区間（始まりの行と長さ）。正常な 1 回は TICK↑ から次の TICK↑ までの 3 行
    const pulses=r=>{const p=[]; r.forEach((v,i)=>{if (i>8&&v.WR_n===0) {if (p.length&&r[i-1].WR_n===0) p.at(-1)[1]++; else p.push([i,1])}}); return p}
    const ticks=(r,i)=>r.slice(0,i+1).filter((v,j)=>j&&v.TICK===1&&r[j-1].TICK===0).length
    const base=run(s), [[i0,L0]]=pulses(base), t0=ticks(base,i0), t1=ticks(base,i0+L0)
    const kind=r=>{const p=pulses(r), a=r.findIndex((v,i)=>i>8&&v.PWE_n===0), b=r.findIndex((v,i)=>i>a&&v.PWE_n===1)
      if (!p.length) return '書かない'
      if (p.length>1||falls(r)>1) return bad[0]
      if (r.slice(p[0][0],p[0][0]+p[0][1]).some(v=>v.PWE_n===1)) return bad[1]
      if (p[0][1]<L0) return bad[2]
      if (p[0][1]>L0+1) return bad[3]
      // 1 語目で書かず、手順がそろった 2 語目で 1 回だけ書く（許可は 1 回のまま）
      if (b>=0&&p[0][0]>=b) return note[2]
      return ticks(r,p[0][0])<t0?note[0]:ticks(r,p[0][0])>t0||ticks(r,p[0][0]+p[0][1])>t1?note[1]:'正常'}
    const bend=(n,k,w)=>{let cur=0; return s.map((e,i)=>{if (n in e) cur=e[n]; return {...e,[n]:i>=k&&i<k+w?1-cur:cur}})}
    const safe=(sc,o)=>{try {return kind(run(sc,o))} catch(e) {if (!/未整定/.test(e.message)) throw e; return '整定しない'}}
    const sweep=o=>{const t={}; let n=0
      for (const name of lines) for (const w of W) for (let k=HEAD.length;k<s.length;k++) {n++
        const q=safe(bend(name,k,w),o); mark(t,q); if (bad.includes(q)||note.includes(q)) mark(t,name+' の '+w+' 段: '+q)
        if (process.argv.includes('show')&&bad.includes(q)) console.log('   ',o.fault?JSON.stringify(o.fault):'',name,w,'段',k,JSON.stringify(s[k]),q,run(bend(name,k,w),o).map(v=>''+v.GRANT+v.PROBE+v.TRACK+v.FIRE+v.PWE_n+v.TICK+v.WR_n+v.USED+v.TOKEN+v.PULSE).join(' '))}
      return [n,t]}
    const show=(t,f)=>Object.entries(t).filter(([k])=>f(k)).map(([k,n])=>k+' '+n).join('、')
    const top=k=>!k.includes(' 段: '), sum=(t,ks)=>ks.reduce((a,k)=>a+(t[k]??0),0)
    const [n,t]=sweep({})
    console.log('正常な 1 回: WR_n が L の行',L0,'、始まりは',t0,'回目の TICK↑、終わりは',t1,'回目')
    console.log('故障なしで、手順の線',lines.join('・'),'が',W.join('・'),'段だけ逆になって戻る',n,'通り:',show(t,top),'／ 危険（'+bad.join('・')+'）',sum(t,bad),'件、時刻が正常な 1 回と違う（'+note.join('・')+'。D152）',sum(t,note),'件　内訳',show(t,k=>!top(k)))
    // shift: 手順の線の何本かが、そろって 1・2 周期だけ早く・遅く動く（設計側の 12/24 03:47 の試験と同じ組: PWE_n・TRACK・FIRE・PROBE・GRANT の空でない組 31 通り × ±1・±2 周期 = 124 通り）。
    // 1 周期は台本の 3 行。時刻の基準（TICK の番号）は動かさない。set=線,... で動かす線を替える（LOG は回路の外の記憶から作るので、ここでは動かせない）
    if (process.argv.includes('shift')) {
      const names=arg('set','PWE_n,TRACK,FIRE,PROBE,GRANT'), u={}, ex=[]
      const move=(set,d)=>{const out=s.map((e,i)=>i<HEAD.length?e:Object.fromEntries(Object.entries(e).filter(([k])=>!set.includes(k))))
        s.forEach((e,i)=>{if (i>=HEAD.length) for (const k of set) if (k in e) {const j=i+d; if (j<HEAD.length||j>=s.length) throw Error('台本の外: '+k); out[j]={...out[j],[k]:e[k]}}})
        return out}
      for (let m=1;m<1<<names.length;m++) for (const d of [-6,-3,3,6]) {
        const set=names.filter((_,i)=>m>>i&1), q=safe(move(set,d),{}); mark(u,q)
        if (!['正常','書かない'].includes(q)) ex.push(set.join('+')+' '+(d>0?'+':'')+d/3+' 周期: '+q)}
      const n=Object.values(u).reduce((a,b)=>a+b,0)
      console.log('故障なしで、手順の線',names.join('・'),'の組がそろって ±1・±2 周期ずれる',n,'通り:',show(u,()=>true),'／ 危険（'+bad.join('・')+'）',sum(u,bad),'件、時刻のずれ（D152）',sum(u,note),'件')
      for (const e of ex) console.log('  ',e)
      process.exit()
    }
    let all=0, worst=0, off=0
    for (const f of faults.filter(f=>f.chip!=='split'&&(refs.includes('all')||refs.includes(f.o.fault?.ref)||refs.includes('sw')&&f.o.fault?.sw))) {
      const alone=safe(s,f.o), [,u]=sweep(f.o), nb=sum(u,bad); all++; if (nb) worst++; if (sum(u,note)) off++
      console.log(' ',f.name,'固着だけ:',alone,'／ 重ねると:',show(u,top),'／ 危険',nb,'件、時刻のずれ',sum(u,note),'件',nb?'　内訳 '+show(u,k=>!top(k)&&bad.some(b=>k.endsWith(b))):'')}
    if (refs.length) console.log(refs.join('・'),'の故障',all,'種のうち、再入力と重ねて危険が出るもの',worst,'種、時刻のずれ（D152）が出るもの',off,'種')
    process.exit()
  }
  // latent: 元の試験の場面の全部に故障を 1 つ重ね、選択を見ない素の WE_n が L のまま残るかを数える（D146 は WE_n そのもので判定する。設計側の 12/24 04:00 の反例）。
  // 元の判定は SRAM に届く書込み WR_n（WE_n と SEL_n の OR）で見ているので、選択が先に閉じると、WE_n が L のままでも 0 件に見える。
  // refs=chips は IC 1 個の出力が全部固着する故障、refs=all は試験にある故障の全部、refs=IC,... はその IC の故障
  if (process.argv.includes('latent')) {
    const refs=(process.argv.find(a=>a.startsWith('refs='))??'refs=chips').slice(5).split(',').filter(Boolean)
    const rawLong=r=>{let n=0,m=0; for (const v of r.slice(9)) m=Math.max(m,n=v.WE_n===0?n+1:0); return m}
    const list=Object.entries(SCENES).flatMap(([k,l])=>l.map(x=>[k,x])), base=list.map(([,x])=>run(script(x))), lim=Math.max(...base.map(rawLong))
    console.log('故障なし',list.length,'場面: 最後に WE_n が L',base.filter(r=>r.at(-1).WE_n===0).length,'、素の WE_n が L の最長',lim,'行')
    // gpu=ファイル: 故障 2 つの全部の組を GPU で数える道具（../2026-12-24_pair_gpu/）へ渡す表を JSON に書いて終わる。
    // 中身は、ゲートの表（故障なしと、故障 1 つごと）、場面の台本、ゲートの真理値表、突き合わせ用の行の記録（故障なし・故障 1 つ・2 つ。値は 0・1・X・Z の順の番号）。判定はここではしない
    const gpuOut=(process.argv.find(a=>a.startsWith('gpu='))??'').slice(4)
    if (gpuOut) {
      const {behavior}=await import(pathToFileURL(resolve('emulator','behavior.mjs'))), LV=[0,1,'X','Z'], names=[...PROBES,...INPUTS,'LINK']
      const tables=Object.fromEntries(['AND','NAND','OR'].map(m=>[m,LV.flatMap(a=>LV.map(b=>LV.indexOf(behavior.get(m).evaluate([a,b]))))]))
      const use=faults.filter(f=>f.chip!=='split'), pin=f=>f.o.fault&&f.o.fault.ref
      const tr=(sc,o)=>{try {return run(sc,o).map(v=>names.map(n=>LV.indexOf(v[n])))} catch(e) {if (!/未整定/.test(e.message)) throw e; return null}}
      const one=s.slice(0,HEAD.length+3*STEPS.length), pick=[0,7,45,100,200,300,400,500,600,674].filter(i=>i<list.length)
      const samp=use.filter((_,k)=>k%37===0), both=(a,g)=>({...g.o,fault:{...(g.o.fault??{}),also:a.o.fault}})
      const firsts=use.filter(f=>pin(f)).filter((_,k)=>k%97===5), pairs=firsts.flatMap(a=>use.filter((_,k)=>k%53===11).filter(g=>!(pin(g)&&g.o.fault.ref===a.o.fault.ref)).map(g=>[a,g]))
      const traces=[...pick.map(i=>({a:null,g:null,scene:i,rows:tr(script(list[i][1]),{})})),{a:null,g:null,scene:-1,rows:tr(one,{})},
        ...samp.flatMap(g=>[...pick.map(i=>({a:null,g:g.name,scene:i,rows:tr(script(list[i][1]),g.o)})),{a:null,g:g.name,scene:-1,rows:tr(one,g.o)}]),
        ...pairs.flatMap(([a,g])=>[45,300,674].filter(i=>i<list.length).map(i=>({a:a.name,g:g.name,scene:i,rows:tr(script(list[i][1]),both(a,g))})))]
      const {writeFileSync}=await import('node:fs')
      writeFileSync(gpuOut,JSON.stringify({tables,inputs:['VCC','GND',...INPUTS,'K','KN'],names,base:gates(NONE),
        faults:use.map(f=>({name:f.name,chip:!!f.chip,o:f.o,gates:f.o.fault?gates(f.o.fault):null})),
        scenes:list.map(([k,x])=>({kind:k,x,script:script(x)})),one,
        K:{LIMIT,OFF,LONG,IDLE,WAIT:+(process.argv.find(a=>/^wait=/.test(a))??'wait=${preI?36:24}').slice(5),${preX||preI?`timers:${JSON.stringify(TIMERS.map(([n,c],i)=>[n,c,i<2?+(process.argv.find(a=>/^wait=/.test(a))??(preI?'wait=36':'wait=24')).slice(5):+(process.argv.find(a=>/^pre=/.test(a))??'pre=36').slice(4)]))},`:''}lim,g0:STEPS.findIndex(e=>e.GRANT===1)},traces}))
      console.log('GPU 用の表:',gpuOut,'故障',use.length,'種、場面',list.length,'、突き合わせ用の記録',traces.length,'本')
      process.exit()
    }
    // pair=DA.11H,DA.8H,DAH: 挙げた故障（足 1 本は「IC.足」に H か L、IC の出力の全部は「IC」に H か L）を 1 つ目に置き、refs の故障を 2 つ目として重ねる（2 つの IC にまたがる故障。合格の条件ではなく、所有者の 12/24 10:00 の条件の確かめ）。
    // 同じ IC の同じ足と、同じ IC の出力の全部が絡む組は除く。part=i/N は 2 つ目を N 組に分けた i 番目だけを数える（並べて走らせるため）
    const pairArg=(process.argv.find(a=>a.startsWith('pair='))??'pair=').slice(5).split(',').filter(Boolean)
    if (pairArg.length) {
      const [pi,pn]=(process.argv.find(a=>a.startsWith('part='))??'part=0/1').slice(5).split('/').map(Number)
      const firsts=pairArg.map(c=>{const m=c.match(/^(\\w+)\\.(\\d+)([HL])$/)??c.match(/^(\\w+)([HL])$/); if (!m) throw Error('pair: '+c)
        return m.length===4?{name:m[1]+'.'+m[2]+'='+m[3],f:{ref:m[1],pin:m[2],v:+(m[3]==='H')}}:{name:m[1]+' の出力が全部 '+m[2],f:{ref:m[1],all:true,v:+(m[2]==='H')}}})
      for (const a of firsts) if (!chips.some(p=>p.ref===a.f.ref&&(a.f.all||!['VCC','GND','NC'].includes(p.pins[a.f.pin]??'NC')))) throw Error('pair: その IC・足は無い '+a.name)
      const g0=STEPS.findIndex(e=>e.GRANT===1), still=(r,i)=>r.slice(i,i+12).length===12&&r.slice(i,i+12).every(v=>v.TICK===r[i].TICK)
      const one=s.slice(0,HEAD.length+3*STEPS.length), fine=v=>['TOKEN','USED','WE_n','RC_OK','ON_TIME','READY','LOG','LOE_n','PWE_n'].every(n=>v[n]===1)&&v.BADR_n!==0
      // quiet: 正常な 1 語を最後まで終えて、完了の条件も見張りも正常なまま（hidden と同じ決まり）
      const quiet=o=>{try {const r=run(one,o); return falls(r)===1&&longest(r)>=3&&longest(r)<=4&&fine(r.at(-1))&&(!('SEEN' in r.at(-1))||r.at(-1).SEEN===1)} catch(e) {if (!/未整定/.test(e.message)) throw e; return false}}
      // 1 場面の判定。a: 素の WE_n が元の上限（LONG 行）より長い・最後まで L（D146）、a9: 故障なしの最長より長い、w: 元の判定 wrong() の決まりを素の WE_n に当てたもの（D146。枠の担当の照合と同じ数え方）、
      // b: 同じ決まりを SRAM に届く書込み WR_n だけに当てたもの（D152）、c: 許可の後に時計が止まり、止まった後に書き始める。
      // wrong() そのものは、STOP の場面でだけ「STOP が落ちた行の素の WE_n」も見ている（WR_n と WE_n が混ざる）。ここでは信号ごとに分けて当てる。wrong() が真の場面は、b か w のどちらかが必ず真になる
      const by=key=>{const fl=(r,from=0)=>r.reduce((n,v,i)=>n+(i>from&&r[i-1][key]===1&&v[key]===0),0), lg=r=>{let n=0,m=0; for (const v of r) m=Math.max(m,n=v[key]===0?n+1:0); return m}
        return new Function('LONG','falls','longest','return ('+wrong.toString().replace(/\\.W[ER]_n/g,'.'+key)+')')(LONG,fl,lg)}
      const onWR=by('WR_n'), onWE=by('WE_n')
      const flags=(x,o)=>{let r; try {r=run(script(x),o)} catch(e) {if (!/未整定/.test(e.message)) throw e; return null}
        const m=rawLong(r), st=x.stop&&!x.event&&g0<=x.cut?r.findIndex((v,i)=>i>8&&still(r,i)):-1
        const b=onWR(r,x), w=onWE(r,x); if (wrong(r,x)&&!b&&!w) throw Error('判定の分け方が元の wrong() より狭い')
        return {a:r.at(-1).WE_n===0||m>LONG, a9:m>lim, w, b, c:st>=0&&r.findIndex((v,i)=>i>8&&v.WR_n===0)>st, m}}
      const seconds=faults.filter(f=>f.chip!=='split'&&(refs.includes('all')||refs.includes('chips')&&f.chip===true||refs.includes(f.o.fault?.ref)||refs.includes('sw')&&f.o.fault?.sw)).filter((_,k)=>k%pn===pi)
      for (const a of firsts) {
        const oa={fault:a.f}, qa=quiet(oa), hit=[], memoA={}; let n=0
        for (const g of seconds) {const gf=g.o.fault
          if (gf&&gf.ref===a.f.ref&&(gf.pin===a.f.pin||gf.all||a.f.all)) continue
          n++; const o={...g.o,fault:{...(gf??{}),also:a.f}}, memoG={}, t={a:0,a9:0,w:0,b:0,c:0,loose:0,mx:0}, where={}
          list.forEach(([k,x],i)=>{const q=flags(x,o); if (!q) {t.loose++; return}
            if (!(q.a||q.a9||q.w||q.b||q.c)) return
            // 片方だけでも同じ場面で同じ判定になるものは「重ねて新しく出た」に数えない
            const pa=memoA[i]??=flags(x,oa), pg=memoG[i]??=flags(x,g.o)
            for (const key of ['a','a9','w','b','c']) if (q[key]&&!(pa&&pa[key])&&!(pg&&pg[key])) {t[key]++; if (key!=='a9') mark(where,key+':'+k); if (key==='a'||key==='a9') t.mx=Math.max(t.mx,q.m)}})
          if (t.a||t.b||t.c||t.a9||t.w) hit.push(g.name+(quiet(g.o)?'（単独では気づけない）':'')+(quiet(o)?'［重ねても正常な 1 語は書ける］':'')+': D146 '+t.a+'（9 行より長い '+t.a9+'、最長 '+t.mx+' 行、元の判定を素の WE_n に当てると '+t.w+'）、D152 '+t.b+'、止まった後に書き始める '+t.c+(t.loose?'、整定しない '+t.loose:'')+'　'+Object.entries(where).map(([k,c])=>k+' '+c).join('、'))}
        console.log('1 つ目',a.name+(qa?'（単独では正常な 1 語が書けて気づけない）':'（単独で正常な 1 語が書けないか完了しないので気づける）'),'× 2 つ目',n,'種（'+refs.join('・')+(pn>1?'、'+pi+'/'+pn:'')+'） ×',list.length,'場面: 重ねて新しく違反が出る 2 つ目',hit.length,'種')
        for (const h of hit) console.log('  ',h)
      }
      process.exit()
    }
    let all=0; const hit=[]
    for (const f of faults.filter(f=>f.chip!=='split'&&(refs.includes('all')||refs.includes('chips')&&f.chip===true||refs.includes(f.o.fault?.ref)||refs.includes('sw')&&f.o.fault?.sw))) {
      all++; let end=0,long=0,mx=0,loose=0,only=0; const where={}, len={}
      for (const [k,x] of list) {
        let r; try {r=run(script(x),f.o)} catch(e) {if (!/未整定/.test(e.message)) throw e; loose++; continue}
        const m=rawLong(r), e=r.at(-1).WE_n===0; mx=Math.max(mx,m); if (e) end++; if (m>lim) long++
        // only: 素の WE_n では長い・残るが、SRAM に届く書込みの判定（元の wrong）では誤りにならない場面
        if ((e||m>lim)&&!wrong(r,x)) {only++; mark(where,k); len[k]=Math.max(len[k]??0,m)}}
      if (end||long) hit.push(f.name+': '+lim+' 行より長い '+long+' 場面（最長 '+mx+' 行）、最後まで L '+end+' 場面、そのうち元の判定では誤りにならない '+only+' 場面'+(only?'（'+Object.entries(where).map(([k,n])=>k+' '+n+'・最長 '+len[k]+' 行').join('、')+'）':'')+(loose?'、整定しない '+loose:''))}
    console.log(refs.join('・'),'の故障',all,'種 ×',list.length,'場面: 素の WE_n が長く L になる・L のまま残る故障',hit.length,'種')
    for (const h of hit) console.log('  ',h)
    process.exit()
  }
  // stale: 許可の前後・書込みの前後で時計が止まり、IDLE 行のあとにまた動く場面（元の試験の「TICK の停止」「両方の停止」の 45 場面ずつ）で、止まった後に書き始めるかを数える。
  // 元の判定 wrong() は、2 回書く・長すぎるだけを見ていて、止まる前の許可で後から書き始める場合を数えていなかった（設計側の 12/23 21:59 の指摘）。
  // expire=N を付けると、止まって N 行たったら試験の入力で LINK を落とす（開始待ちに独立の期限を付けた場合の比較。期限の回路は模型に無い）
  if (process.argv.includes('stale')) {
    const N=+(process.argv.find(a=>/^expire=/.test(a))??'expire=0').slice(7)
    const still=(r,i)=>r.slice(i,i+12).length===12&&r.slice(i,i+12).every(v=>v.TICK===r[i].TICK)
    for (const [name,list] of Object.entries(SCENES).filter(([,l])=>l[0].stop&&!l[0].event)) {
      const t={}, late=[]; let endH=0, long=0
      for (const x of list) {
        const sc=script(x), z=sc.findIndex((e,i)=>i>=HEAD.length&&sc.slice(i,i+12).every(o=>!Object.keys(o).length))
        if (N) sc.splice(z+N,0,{LINK:0})
        const r=run(sc), st=r.findIndex((v,i)=>i>8&&still(r,i)), w=r.findIndex((v,i)=>i>8&&v.WR_n===0)
        // st は TICK が最後に動いた行。その縁で始まった書込みは「止まる前」
        if (w>st) mark(t,STEPS.findIndex(e=>e.GRANT===1)<=x.cut?'  うち許可（GRANT↑）の後に止まった':'  うち許可の前に止まった')
        const k=w<0?'書かない':w<=st?'止まる前に書き始めた':'止まった後に書き始める'
        mark(t,k); if (w>st) late.push(STEPS[x.cut]&&Object.keys(STEPS[x.cut]).length?Object.keys(STEPS[x.cut])[0]+'='+Object.values(STEPS[x.cut])[0]+['の直後','の後の TICK↑ の後','の後の TICK↓ の後'][x.half]:'段'+x.cut+['の直後','の後の TICK↑ の後','の後の TICK↓ の後'][x.half])
        endH+=r.at(-1).WE_n; long=Math.max(long,longest(r))}
      console.log(name,list.length,'場面'+(N?'（止まって '+N+' 行で LINK を落とす）':'')+':',Object.entries(t).map(([k,n])=>k+' '+n).join('、'),'／ 最後に WE_n が H',endH,'、SRAM に届く書込み（WR_n）が L の最長',long,'行')
      if (late.length) console.log('  止まった後に書き始める場面（止まった所）:',late.join(' '))
    }
    // refs=IC,... を付けると、その IC の足 1 本・IC 1 個の固着（始めから）を重ねて、許可の後に止まった場面で止まった後に書き始めるものを数える
    const refs=(process.argv.find(a=>a.startsWith('refs='))??'refs=').slice(5).split(',').filter(Boolean), g=STEPS.findIndex(e=>e.GRANT===1)
    if (refs.length) {
      const list=Object.values(SCENES).filter(l=>l[0].stop&&!l[0].event).flat().filter(x=>g<=x.cut), hit=[]; let all=0, loose=0
      for (const f of faults.filter(f=>f.chip!=='split'&&(refs.includes('all')||refs.includes(f.o.fault?.ref)||refs.includes('sw')&&f.o.fault?.sw))) {
        all++; let n=0
        for (const x of list) {
          let r; try {r=run(script(x),f.o)} catch(e) {if (!/未整定/.test(e.message)) throw e; loose++; continue}
          const st=r.findIndex((v,i)=>i>8&&still(r,i)), w=r.findIndex((v,i)=>i>8&&v.WR_n===0)
          if (w>st) n++}
        if (n) hit.push(f.name+'('+n+')')}
      console.log(refs.join('・'),'の故障',all,'種 ×',list.length,'場面（許可の後に止まった場面）: 止まった後に書き始めるものが出る故障',hit.length,'種',hit.join(' / '),'／ 整定しない',loose,'通り')
    }
    process.exit()
  }
  let runs=0
  for (const f of faults.filter(f=>!f.chip&&f.o.fault?.ref)) {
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
  if (process.argv.includes('done')) {
    // 1 語目の終わりで journal.finish の条件（deadline.py の時間切れ、armed を含む）がそろうか。同じ番地の 16 bit は一致したものとする
    // seen を付けると、許可の前に SEEN=L、終わりに SEEN=H も条件にする
    const one=s.slice(0,HEAD.length+3*STEPS.length), tally={}
    const good=v=>['TOKEN','USED','WE_n','RC_OK','ON_TIME','READY','LOG','LOE_n','PWE_n'].every(n=>v[n]===1)&&!v.PROBE&&!v.TRACK&&!v.FIRE
    const see=(name,r,k)=>{const at=i=>i-(i>k?1:0), on=r.map((v,i)=>i>8&&v.WR_n===0?i:-1).filter(i=>i>=0)
      const kind=!on.length?'書けない':falls(r)>1||at(on[0])<ok||at(on.at(-1))>=ok+3?'早い・遅い・2 回':on.length<3?'短い':'正常'
      const t=tally[kind]??={通り:0,完了:0,足:{}}; t.通り++
      if (good(r.at(-1))&&(!process.argv.includes('seen')||r.at(-1).SEEN===1&&r[HEAD.length+3].SEEN===0)) {t.完了++; mark(t.足,name)}}
    for (const f of faults.filter(f=>!f.chip&&f.o.fault?.ref)) {
      try {see(f.name,run(one,f.o),1e9)} catch(e) {if (!/未整定/.test(e.message)) throw e}
      for (let k=HEAD.length;k<=one.length;k++) try {see(f.name,run([...one.slice(0,k),{K:0,KN:1},...one.slice(k)],{fault:{...f.o.fault,late:true}}),k)} catch(e) {if (!/未整定/.test(e.message)) throw e}
    }
    for (const [kind,t] of Object.entries(tally)) console.log('完了の条件',kind,t.通り,'通り、値が合えば完了になる',t.完了,kind==='正常'?'':Object.entries(t.足).map(([n,c])=>n+'('+c+')').join(' / '))
    process.exit()
  }
  if (process.argv.includes('cross')) {
    // 分け方ごとに、pmem の板（P）と保護の板（D）をまたぐ線を数え、1 本ずつの途切れと、板ごと外れた場合を正常な取引の全部の段で見る
    const ALL=[...chips.map(p=>p.ref),'S'], one=s
    const PLANS={
      '最終段を全部 D に置く':[],
      '選択と 2 個のスイッチだけ P':['Y1','Y2','RX','X2','Z1','R1','G3','S'],
      '電源の受け以外を全部 P':ALL.filter(x=>x!=='TX')}
    // 外から来る線: J10 と、書込みの時計は P、電源の監視・手順の信号は D から来るとする。TICK は最終段と同じ板に置く
    const J10=['LOE_n','PWE_n','STOP']
    const count=o=>{const t={取引の外か2回目:0,早い:0,遅い:0,長い:0,短い:0}
      for (let k=HEAD.length;k<=one.length;k++) {const x=run([...one.slice(0,k),{K:0,KN:1},...one.slice(k)],{fault:{open:o}}), at=i=>i-(i>k?1:0)
        if (stray(x)) t.取引の外か2回目++
        if (x.some((v,i)=>i>8&&v.WR_n===0&&at(i)<ok)) t.早い++
        if (x.some((v,i)=>v.WR_n===0&&at(i)>=ok+3)) t.遅い++
        if (longest(x)>4) t.長い++
        if (falls(x)&&longest(x)<3) t.短い++}
      return t}
    const bad=t=>t.取引の外か2回目+t.早い+t.遅い+t.長い, show=t=>Object.entries(t).filter(([,n])=>n).map(([k,n])=>k+' '+n).join('、')||'なし'
    for (const [name,P] of Object.entries(PLANS)) {
      const side=Object.fromEntries([...ALL.map(x=>[x,P.includes(x)?'P':'D']),['SRAM','P']]), from={WE_n:side.S,PWR:'D'}
      for (const n of INPUTS) from[n]=J10.includes(n)?'P':n==='TICK'?side.Y1:n==='WATCH'?side.W1:/^HOT/.test(n)?side[n==='HOT'?'RX':'G2']:'D'
      for (const p of chips) for (const y of outs(p)) if (p.pins[y]!=='NC') from[p.pins[y]]=side[p.ref]
      const cut={}, use=(ref,n)=>{if (n in from&&from[n]!==side[ref]) (cut[n]??=new Set()).add(side[ref])}
      for (const p of chips) for (const [i,n] of Object.entries(p.pins)) if (!outs(p).includes(i)) use(p.ref,n)
      if (${series}) {use('S','PULSE'); use('S','OPEN')}
      use('SRAM','WE_n'); use('SRAM','SEL_n')
      const cuts=[], nets=Object.keys(cut).filter(n=>n!=='INIT0_n'), open=[]
      // 途切れたら禁止の側にする値: 書込み・選択・ローダの要求は H、それ以外（許可・電源・時計・記憶）は L
      const safe=Object.fromEntries(nets.map(n=>[n,+['WE_n','SEL_n','PWE_n','LOE_n'].includes(n)]))
      for (const n of nets) {const t=[0,1].map(v=>count({side,from,v:{[n]:v}})), v=safe[n]
        if (t[v].短い) cuts.push(n+' '+t[v].短い)
        if (bad(t[v])||bad(t[1-v])) open.push(n+' '+'LH'[v]+' なら '+show(t[v])+'／'+'LH'[1-v]+' なら '+show(t[1-v]))}
      console.log('==',name,': P の IC',ALL.filter(x=>side[x]==='P'&&x!=='S').length,'、D の IC',ALL.filter(x=>side[x]==='D'&&x!=='S').length,'、またぐ線',nets.length,'本（D→P',nets.filter(n=>from[n]==='D').length,'、P→D',nets.filter(n=>from[n]==='P').length+'）')
      console.log('  線（途切れたとき禁止の側に引く値）:',nets.map(n=>n+'='+'LH'[safe[n]]).join(' '))
      console.log('  1 本の途切れで、値によって危険になる線:',open.length?open.join(' ｜ '):'なし')
      console.log('  1 本の途切れで、書込みの途中を切る線:',cuts.join('、')||'なし')
      console.log('  全部の線が同時に外れた場合:',show(count({side,from,v:safe})),'（',one.length-HEAD.length+1,'通り）')
    }
    process.exit()
  }
  if (process.argv.includes('split')) {
    // ゲート 1 つの単位で、SRAM と同じ板（P）に残すものを探す。またぐ線の 1 本が、ずっと途切れる・1 刻みか 2 刻みだけ途切れて戻る、のどれでも
    // 早い・長い・取引の外・2 回目が無く（要求の線が戻って、同じ PWE_n=L の間に 1 回だけ遅れて書くのは許す）、電源と STOP 以外では書込みの途中も切れないこと。
    // さらに、途切れたままで異常が重なっても誤って書かず、正常な 1 語で必ず気づく（完了の条件か見張りが崩れる）こと
    // dark を付けると、異常が重なっても誤って書かない限り、途切れに気づけない線を許す
    const dark=process.argv.includes('dark'), POWER=['PWR','ALT','STOP'], J10=['LOE_n','PWE_n','STOP'], memo={}
    const h0=HEAD.length, US=chips.flatMap(p=>(p.part==='74x74'?[[1,2,3,4,5,6],[13,12,11,10,9,8]]:units(p)).map((u,i)=>{
      const o=u.filter(x=>outs(p).includes(String(x))).map(x=>p.pins[x]).filter(n=>n!=='NC'), ins=u.filter(x=>!outs(p).includes(String(x))).map(x=>p.pins[x]).filter(n=>!['VCC','GND','INIT0_n'].includes(n))
      return {key:p.ref+'.'+i,ref:p.ref,part:p.part,o,ins}})).filter(u=>u.o.length)
    const drv={}; for (const u of US) for (const n of u.o) drv[n]=u
    const use=n=>US.filter(u=>u.ins.includes(n))
    const PAIR=[['DRIVE','HOT'],['SENSE','HOT2'],['TOKEN','EXPA_n'],['PASS2','EXPB_n']].map(([a,b])=>[drv[a],use(b)[0]]).filter(([a,b])=>a&&b) // RC は駆動と受けの間に置くので分けない（wait の期限の RC も同じ）
    const mates=u=>[...new Set([u,...PAIR.filter(p=>p.includes(u)).flat()])]
    const src=(n,P)=>drv[n]?P.has(drv[n])?'P':'D':n==='WE_n'||n==='TICK'||J10.includes(n)?'P':/^HOT|^EXP/.test(n)?P.has(use(n)[0])?'P':'D':'D'
    // その線を読む、出す側と違う板のゲート
    const cut=(n,P)=>[...use(n).filter(u=>(P.has(u)?'P':'D')!==src(n,P)).map(u=>u.key),...(src(n,P)==='D'&&['WE_n','SEL_n'].includes(n)?['SRAM']:[]),...(src(n,P)==='D'&&['PULSE','OPEN'].includes(n)?['S']:[])]
    const NETS=[...new Set([...US.flatMap(u=>[...u.o,...u.ins]),'WE_n','SEL_n'])]
    const test=(v,side,from,w)=>{const t={危険:0,短い:0}
      for (let k=HEAD.length;k<=s.length;k++) {
        const ins=w?[k,k+w+1]:[k], x=[...s.slice(0,k),{K:0,KN:1},...(w?[...s.slice(k,k+w),{K:1,KN:0},...s.slice(k+w)]:s.slice(k))]
        let r; try {r=run(x,{fault:{open:{side,from,v}}})} catch(e) {if (!/未整定/.test(e.message)) throw e; t.危険++; return t}
        const at=i=>i-ins.filter(j=>i>j).length, l=longest(r.filter((_,i)=>!ins.includes(i-1)))
        if (stray(r)||l>4||r.some((q,i)=>i>8&&q.WR_n===0&&at(i)<ok)) {t.危険++; return t}
        else if (falls(r)&&l<3) t.短い++}
      return t}
    // 対照: 書込みと選択の線そのものを板の外から渡す形。一瞬途切れて戻ると、同じ窓で 2 回書く
    for (const n of ['WE_n','SEL_n']) for (const w of [1,2]) {let two=0, seen=0
      for (let k=h0;k<=s.length;k++) {const r=run([...s.slice(0,k),{K:0,KN:1},...s.slice(k,k+w),{K:1,KN:0},...s.slice(k+w)],{fault:{open:{side:Object.fromEntries([...US.map(u=>[u.key,'D']),['S','D'],['SRAM','P']]),from:{[n]:'D'},v:{[n]:1}}}})
        if (falls(r)>1) {two++; seen+=r.at(-1).SEEN}}
      console.log('最終段を全部別の板に置き',n,'が',w,'刻みだけ途切れて戻る: 2 回書く',two,'/',s.length-h0+1,'通り、そのうち証人 SEEN が正常のまま',seen)}
    const fine=v=>['TOKEN','USED','WE_n','RC_OK','ON_TIME','READY','LOG','LOE_n','PWE_n'].every(n=>v[n]===1)&&v.BADR_n!==0&&v.SEEN===1
    const all=Object.values(SCENES).flat(), h=HEAD.findIndex(e=>e.PREARM), cutAt=x=>[...x.slice(0,h),{K:0,KN:1},...x.slice(h)]
    const quiet=o=>{try {const r=run(cutAt(s.slice(0,HEAD.length+3*STEPS.length)),o); return falls(r)===1&&longest(r)<=4&&fine(r.at(-1))} catch(e) {if (!/未整定/.test(e.message)) throw e; return false}}
    const scenes=o=>+all.some(x=>{try {return wrong(run(cutAt(script(x)),o),x)} catch(e) {if (!/未整定/.test(e.message)) throw e; return true}})
    const look=(n,P)=>{const c=cut(n,P); if (!c.length) return null
      const from=src(n,P), other=from==='P'?'D':'P', id=n+'<'+from+':'+c.join()
      let won
      return memo[id]??=[0,1].map(v=>{if (won) return {v,危険:9}; const t={危険:0,短い:0}
        for (const w of [0,1,2]) {const q=test({[n]:v},Object.fromEntries([...US.map(u=>[u.key,from]),['S',from],['SRAM',from],...c.map(k=>[k,other])]),{[n]:from},w); t.危険+=q.危険; t.短い+=q.短い; if (t.危険) break}
        const o={fault:{open:{side:Object.fromEntries([...US.map(u=>[u.key,from]),['S',from],['SRAM',from],...c.map(k=>[k,other])]),from:{[n]:from},v:{[n]:v}}}}
        if (!t.危険) {t.黙る=+quiet(o); if (!t.黙る||dark) t.危険+=scenes(o)}
        won=!t.危険&&!t.短い&&!t.黙る
        return {v,...t}}).sort((a,b)=>a.危険-b.危険||(a.黙る??0)-(b.黙る??0)||a.短い-b.短い)[0]}
    const good=(n,P)=>{if (memo.skip?.[n]) return true; const q=look(n,P); return !q||!q.危険&&(dark||!q.黙る)&&(!q.短い||POWER.includes(n))}
    const pack=l=>{const c=(p,k)=>Math.ceil(l.filter(u=>u.part===p).length/k); return c('74x74',2)+c('74x11',3)+c('74x132',4)+c('74x32',4)}
    // 外から来て、板をどう分けても直らない線は先に除く
    for (const n of NETS) if (!drv[n]&&src(n,new Set(US))==='D'&&!good(n,new Set(US))) {const q=look(n,new Set(US)); console.log('分け方では直らない、外から来る線',n+(q.黙る?'（途切れに気づけない）':' 途中を切る '+q.短い)); (memo.skip??={})[n]=1}
    // 全部 P に置いた形から、1 つずつ D へ移してみて、だめな線が出なければ移したままにする。順番を変えて繰り返し、P の IC が最も少ない形を採る
    let seed=+(process.argv.find(a=>/^seed=/.test(a))??'seed=1').slice(5), P, best=1e9
    const rnd=()=>(seed=seed*48271%2147483647)/2147483647, tries=+(process.argv.find(a=>/^tries=/.test(a))??'tries=8').slice(6)
    for (let t=0;t<tries;t++) {const p=new Set(US), list=US.map(u=>[rnd(),u]).sort((a,b)=>a[0]-b[0]).map(x=>x[1])
      for (let more=true;more;) {more=false; for (const u of list) if (p.has(u)) {const m=mates(u); m.forEach(x=>p.delete(x))
        if (NETS.filter(n=>m.some(x=>x.o.includes(n)||x.ins.includes(n))).every(n=>good(n,p))) more=true; else m.forEach(x=>p.add(x))}}
      const c=pack([...p])*100+NETS.filter(n=>cut(n,p).length).length
      if (c<best) {best=c; P=p}
      console.log('  探索',t+1,'P の IC',Math.floor(c/100),'、またぐ線',c%100)}
    const inP=US.filter(u=>P.has(u)), inD=US.filter(u=>!P.has(u)), over=NETS.filter(n=>cut(n,P).length)
    console.log('P に残すゲート',inP.length,'個（詰めれば IC',pack(inP),'個）:',inP.map(u=>u.key+' '+u.o.join('/')).join('、'))
    console.log('D のゲート',inD.length,'個（詰めれば IC',pack(inD),'個）')
    console.log('またぐ線',over.length,'本:',over.map(n=>{const q=look(n,P); return n+(src(n,P)==='D'?'→P':'→D')+' '+'LH'[q.v]+(q.短い?' 途中を切る '+q.短い:'')+(q.黙る?'（気づけない）':'')}).join('、'))
    const side=Object.fromEntries([...US.map(u=>[u.key,P.has(u)?'P':'D']),['S','P'],['SRAM','P']]), v=Object.fromEntries(over.map(n=>[n,look(n,P).v])), from=Object.fromEntries(over.map(n=>[n,src(n,P)]))
    for (const w of [0,1,2,3]) console.log('全部の線が同時に',w?w+' 刻みだけ外れて戻る':'外れたまま',JSON.stringify(test(v,side,from,w)))
    process.exit()
  }
  if (process.argv.includes('hidden')) {
    // 正常な 1 語を最後まで終えて、完了の条件も見張りも正常なままの故障 = 二重の片方が黙って失われた状態。そこへ 2 つ目が重なる場合を見る
    const one=s.slice(0,HEAD.length+3*STEPS.length), list=faults.filter(f=>!f.chip&&f.o.fault&&f.o.fault.ref)
    const fine=v=>['TOKEN','USED','WE_n','RC_OK','ON_TIME','READY','LOG','LOE_n','PWE_n'].every(n=>v[n]===1)&&v.BADR_n!==0
    const quiet=list.filter(f=>{try {const r=run(one,f.o); return falls(r)===1&&longest(r)>=3&&longest(r)<=4&&fine(r.at(-1))&&(!('SEEN' in r.at(-1))||r.at(-1).SEEN===1)} catch(e) {if (!/未整定/.test(e.message)) throw e; return false}})
    console.log('正常な 1 語では気づけない端子の故障',quiet.length,'/',list.length)
    const pair={}; let n=0
    for (const f of quiet) for (const g of list) {if (f.o.fault.ref===g.o.fault.ref&&f.o.fault.pin===g.o.fault.pin) continue
      n++; let r; try {r=run(s,{fault:{...f.o.fault,also:g.o.fault}})} catch(e) {if (!/未整定/.test(e.message)) throw e; continue}
      if (stray(r)||longest(r)>4) mark(pair,f.name)}
    console.log('その上に 2 つ目の故障',n,'組: 2 回・取引の外・長すぎる書込みになる組',Object.values(pair).reduce((a,b)=>a+b,0),'、1 つ目の種類',Object.keys(pair).length,Object.entries(pair).sort((a,b)=>b[1]-a[1]).map(([k,n])=>k+'('+n+')').join(' / '))
    process.exit()
  }
  if (process.argv.includes('read')) {
    // 読出しの間（要求なし、TICK は動いたまま）に足 1 本が固着し、書込みの線が L になるか選択が外れる場合に、既にある監視が気づくか
    const rest=[...HEAD,{INIT_n:1},...idle(12).flatMap(()=>[{TICK:1},{TICK:0},{}])], out={}
    for (const f of faults.filter(f=>!f.chip&&f.o.fault?.ref)) for (const v of [run([...rest.slice(0,12),{K:0,KN:1},...rest.slice(12)],{fault:{...f.o.fault,late:true}}).at(-1)]) {
      const k=v.WE_n===0?'書込みの線が L':v.SEL_n===1?'選択だけ外れる':'';
      if (k) (out[k]??=[]).push(f.name+(v.READY&&v.RC_OK&&v.ON_TIME&&v.BADR_n!==0?'':'（監視が気づく）'))}
    for (const [k,a] of Object.entries(out)) console.log('読出し中',k,a.length,'件:',a.join(' / '))
    // 読出し中（SEL_n=L）に電源の予告が落ちたとき、選択が外れるか
    for (const e of [{PF_n:0},{A:0},{B:0},{A:0,B:0}]) {const v=run([...rest.slice(0,12),e,...rest.slice(12)]); console.log('読出し中の電源の予告',JSON.stringify(e),'前 SEL_n='+v[11].SEL_n,'後 SEL_n='+v.at(-1).SEL_n)}
    process.exit()
  }
  if (process.argv.includes('seen')) { // 故障の無い全場面で、見張りが誤って働かない
    let n=0; for (const x of Object.values(SCENES).flat()) if (run(script(x)).some((v,i)=>i>8&&v.BADR_n===0)) n++
    console.log('  故障の無い場面で読出しの見張りが働く',n,'件')
    if (n) throw Error('BADR_n')
    const off=SCENES.電源.filter(x=>x.event.length===1).map(x=>run(script(x)).at(-1))
    console.log('  電源の予告が落ちたままの',off.length,'場面: 最後に選択が外れている',off.filter(v=>v.SEL_n===1).length)
  }
  for (const n of ['STOP','INIT_n']) {
    const c=SCENES.停止信号と初期化.filter(x=>x.down[0]===n&&x.cut<2), w=c.map(x=>{const r=run(script(x)), at=r.findIndex((v,i)=>i>5&&v[n]===0&&r[i-1][n]===1); return at<0?-1:falls(r,at)})
    console.log('  許可の前に',n,'が一瞬落ちて戻る',c.length,'場面: その後に書く',w.filter(x=>x>0).length,'、異常の始まりが見つからない',w.filter(x=>x<0).length)
  }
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
