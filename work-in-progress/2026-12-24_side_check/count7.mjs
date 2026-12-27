// count.mjs（起動の点検の「順と失敗の記憶」）に、番地の番を見る 6 つ目の試験と SEL_n の読みを足した形（机上。審査待ち・未採用）。README 7 章。
//   cd <7400SeriesEmulator>; node <このファイル>        SHOW=1 も count.mjs と同じ
// 段は 7 つ（S0〜S6）＋終わり（S7）。S0 = 試験 6（番を見る）、S1 = 試験 1、S2・S3 = 試験 2 の H と L、S4〜S6 = 試験 3〜5。正しい値は PULSE・DRIVE = S0 OR S2、SEL_n = S2 でない。count.mjs は書き換えず、読み込んで置き換えて走らせる。
import {readFileSync, writeFileSync, mkdtempSync, rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'
let t=readFileSync(new URL('./count.mjs',import.meta.url),'utf8')
const put=(a,b)=>{ if (t.split(a).length!==2) throw Error('置き換え先が 1 つでない: '+a); t=t.replace(a,()=>b) }
put("'pulse','drive','zero'","'pulse','drive','sel','zero'")
put("g('XOR','x1','pulse','s1'); g('XOR','x2','drive','s1'); g('OR','bad','x1','x2')","g('OR','want','s0','s2'); g('XOR','x1','pulse','want'); g('XOR','x2','drive','want'); g('XOR','x3','sel','s2'); g('NOT','x3L','x3'); or('bad','x1','x2','x3L')")
put("g('OR','busy','read','s2')","g('OR','busy','read','s3')"); put("g('NOT','s1L','s1'); g('OR','usedD','used','s1L')","g('NOT','s2L','s2'); g('OR','usedD','used','s2L')")
put('for (let i=1;i<7;i++) ff','for (let i=1;i<8;i++) ff')
put("'s5','s6'); g('NOT','s0','some')","'s5','s6','s7'); g('NOT','s0','some')")
put("g('AND','done','s6','failL')","g('AND','done','s7','failL')")
put("rd=(p,d,x={})=>[{pulse:p,drive:d,...x}","rd=(p,d,x={})=>[{pulse:p,drive:d,sel:+!(p&&d),...x}")                                    // ふつうは PULSE・DRIVE が H の間だけ SEL_n が L
put("const DO={L:rd(0,0),H:rd(1,1),","const DO={L:rd(0,0),H:rd(1,1),M:rd(1,1,{sel:1}),open:rd(0,0,{sel:0}),")                     // M: 番が選択を閉じた書込み。open: 書かないのに選択が開いている
put("cut:[{pulse:0,drive:0}","cut:[{pulse:0,drive:0,sel:1}"); put("cutH:[{pulse:1,drive:1}","cutM:[{pulse:1,drive:1,sel:1},{read:1},{init:0},{read:0},{init:1}],cutH:[{pulse:1,drive:1,sel:0}")
put("dropFire:[{pulse:0,drive:0}","dropFire:[{pulse:0,drive:0,sel:1}"); put("dropTick:[{pulse:0,drive:0}","dropTick:[{pulse:0,drive:0,sel:1}")
put("v={L:0,H:1,half:2","v={L:0,H:1,M:3,open:4,cutM:3,half:2")
put("'inReset','cut','cutH','dropFire'","'inReset','cut','cutH','cutM','dropFire'"); put("['reset','inReset','cut','cutH']","['reset','inReset','cut','cutH','cutM']")
put("const want=n===1?1:0","const want=n===2?1:n===0?3:0"); put("if (n!==1) used=1","if (n!==2) used=1"); put("DOOR.includes(e)||n===2&&","DOOR.includes(e)||n===3&&")
put("if (pass&&n<7) n=Math.min(n+1,7)","if (pass&&n<8) n=Math.min(n+1,8)")
put("pulse:0,drive:0,...idle},{por:0}","pulse:0,drive:0,sel:1,...idle},{por:0}")
put("if (s.n===7) continue","if (s.n===8) continue"); put("[0,1,2,3,4,5,6].find","[0,1,2,3,4,5,6,7].find")
put("if (want.n<7) {","if (want.n<8) {"); put("+(want.n===6&&!want.fail)","+(want.n===7&&!want.fail)")
put("(s.n===5&&want.n===6||s.n===6)","(s.n===6&&want.n===7||s.n===7)")
put("const good=['L','reset','H','L','reset','L','reset','L','reset','L']","const good=['M','reset','L','reset','H','L','reset','L','reset','L','reset','L']")
put("const twice=['L','reset','H','L','L','L','L']","const twice=['M','reset','L','reset','H','L','L','L','L']")
put("good.with(9,'cut')","good.with(11,'cut')"); put("good.toSpliced(3,0,'reset')","good.toSpliced(5,0,'reset')"); put("good.toSpliced(3,0,'tickRuns')","good.toSpliced(5,0,'tickRuns')"); put("i===2?'H':''","i===4?'H':''")
put("good.with(i,e==='H'?'L':'H')","good.with(i,e==='H'?'L':'H'),good.with(i,e==='M'?'L':'M'),good.with(i,'open')")
t+=`
for (const e of ['H','L','open','half']) assert.equal(last(parts,good.with(0,e)),0)
console.log('番が効かない書込み（PULSE・DRIVE は H、SEL_n は L）を試験 6 で読む: 許可',last(parts,good.with(0,'H')))
`
const d=mkdtempSync(join(tmpdir(),'count7-'))
try { const f=join(d,'count7_run.mjs'); writeFileSync(f,t); await import(pathToFileURL(f)) } finally { rmSync(d,{recursive:true}) }
