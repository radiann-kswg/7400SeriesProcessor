// 7400SeriesEmulator 直下で実行。標準入力は比較案 pmem の U3。Digital の DIL に接続する。
import {readFileSync} from "node:fs"
import {pathToFileURL} from "node:url"
const {digital} = await import(pathToFileURL("emulator/fixture.mjs"))
const pc = JSON.parse(readFileSync("../7400SeriesProcessor/hw/cards/pc/card.json", "utf8"))
const latch = {...JSON.parse(readFileSync(0,"utf8")), ref:"PM3"}
const parts = [...pc.components.filter(p=>p.part), latch]
const bus = name => Array.from({length:8},(_,i)=>name+i)
const inputs = ["PCK","PC_EN","PC_LD_n","RST_n","IR_OPEN",...bus("PD")]
const outputs = bus("PC"), rows = []
function sample(PCK,IR_OPEN,data,answer,RST_n=1) {
  const row = {PCK,PC_EN:1,PC_LD_n:0,RST_n,IR_OPEN}
  outputs.forEach((pin,i)=>{row[pin]=answer>>i&1; row["PD"+i]=data>>i&1})
  rows.push(row)
}
sample(0,1,165,0,0)
for(let lo=0;lo<256;lo++) {
  sample(0,1,165,lo?165:0)
  sample(0,0,165,lo?165:0)
  sample(0,0,lo,lo?165:0)
  sample(1,0,lo,165)
  sample(1,1,lo,165)
}
const run = digital(), suite = {id:"pmem_pc_stop",inputs,outputs,rows}
run(suite,parts)
latch.pins["11"]="VCC"
run(suite,parts,true)
console.log(rows.length,"rows PASS, transparent LE detected")
