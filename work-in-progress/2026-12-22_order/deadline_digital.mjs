// 7400SeriesEmulator 直下で実行。74173 を非同期クリア付き FF の代役に使う。
import {pathToFileURL} from 'node:url'
const {digital} = await import(pathToFileURL("emulator/fixture.mjs"))
const inputs = "RESET VALID LOCK SAFE GRANT TICK WATCH".split(" ")
const outputs = ["WE_n","LATE"]
function board(fault) {
  const parts = []
  function ff(ref,clk,clear,d,q) {
    const pins = ["GND","GND",...q,clk,"GND","GND","GND",...d.reverse(),clear,"VCC"]
    parts.push({ref,part:"74x173",pins:Object.fromEntries(pins.map((n,i)=>[i+1,n]))})
  }
  const gate = (gate,a,b,y) => parts.push({gate,a,b,y})
  gate("Not",fault==="ignore"?"VCC":"SEATED",null,"OPEN")
  gate("And","VALID",fault==="unlock"?"VCC":"LOCK","SEATED")
  gate("Or",fault==="retry"?"RESET":"STOP","OPEN","DISARM")
  ff("ARM","GRANT","DISARM",["VCC","GND","GND","GND"],["OK","NC","NC","NC"])
  gate("Not","SAFE",null,"CUT")
  gate("Or","RESET","CUT","STOP")
  gate("Or","STOP",fault==="stuck"?"GND":"LATE","LIMIT")
  gate("Or","LIMIT",fault==="truncate"?"OPEN":"GND","CLR")
  gate("Or","PULSE","USED","NEXT")
  gate("Not","NEXT",null,"FREE")
  gate("And","FREE","OK","GO")
  ff("WRITE","TICK","CLR",["GO","NEXT","GND","GND"],["PULSE","USED","NC","NC"])
  gate("Not","PULSE",null,"WE_n")
  ff("PIPE","WATCH","RESET",["PULSE","S1","S2","S3"],["S1","S2","S3","S4"])
  gate("And","S2","S3","PAIR")
  gate("And","PAIR","S4","LONG")
  gate("Or","LONG",fault==="forget"?"GND":"LATE","FAIL")
  ff("FAULT","WATCH","RESET",["FAIL","GND","GND","GND"],["LATE","NC","NC","NC"])
  return parts
}

const rows = []
// 入力は許可済みの 1 取引。期待値は接点と捕捉回数で指定し、実装の中間値は使わない。
for (const broken of ["none","before","during","tie"]) for (let n=0;n<=6;n++) {
  let valid=1, safe=1, reset=1, active=0, expired=0
  const row = (clock="") => rows.push({RESET:reset, VALID:valid, SAFE:safe,
    GRANT:+(clock==="g"), TICK:+clock.includes("t"), WATCH:+clock.includes("w"), WE_n:1-active, LATE:expired})
  function drop() {valid=0; row(); valid=1; row()}
  row(); reset=0; row(); row("g"); row()
  if (broken==="before") drop()
  active=+(broken!=="before"); row("t"); row()
  if (broken==="during") drop()
  for(let i=1;i<=n+6;i++) {
    if(i===n+1 && !(broken==="tie" && i===5)) {active=0; row("t"); row()}
    if (i>=5 && n>=3 && broken!=="before") {expired=1; active=0}
    row(broken==="tie" && i===5 && n===4 ? "tw" : "w"); row()
  }
  row("t"); row()
}
// 本接点離脱時に WE_n が到着する最終の TICK に対し、禁止が先着したかを入力に反映。
for(const withLock of [false,true]) for(let lead=0;lead<=8;lead++) for(let lag=0;lag<=4;lag++) for(let flight=0;flight<=3;flight++) {
  const valid=+(lag>=lead-flight)
  const edge=(RESET,GRANT,TICK,VALID,WE_n,LOCK=1)=>rows.push({RESET,GRANT,TICK,VALID,LOCK,WE_n,WATCH:0,SAFE:1,LATE:0})
  const lock=+( !withLock || lag>=8-flight ) // 固定具解除で 8 刻み先行する独立接点
  edge(1,0,0,1,1); edge(0,0,0,1,1); edge(0,1,0,1,1); edge(0,0,0,valid,1,lock)
  edge(0,0,1,valid,+(withLock || lead>lag+flight),lock)
}
// 停止条件を喪失すれば WATCH を待たず解除
for(const x of [0,1]) {
  const sample=(RESET,GRANT,TICK,SAFE,WE_n)=>rows.push({RESET,GRANT,TICK,SAFE,WE_n,WATCH:0,VALID:1,LATE:0})
  sample(1,0,0,1,1); sample(0,0,0,1,1); sample(0,1,0,1,1); sample(0,0,0,1,1)
  sample(0,0,1,1,0); sample(0,0,x,0,1); sample(0,0,0,1,1); sample(0,0,1,1,1)
}
for(const r of rows) r.LOCK ??= 1
const run=digital(), suite={id:"pmem_deadline",inputs,outputs,rows}
run(suite,board())
for (const fault of ["ignore","truncate","stuck","forget","retry","unlock"]) run(suite,board(fault),true)
console.log(rows.length,"rows PASS, six faults detected")
