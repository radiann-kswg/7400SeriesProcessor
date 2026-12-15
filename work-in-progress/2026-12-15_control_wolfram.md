# 2026-12-15　7400sCCP8 の制御シミュレーション

8917919 の制御構造を対象に、Wolfram Language 評価器で設計式と命令仕様を照合した。信号辞書の誤り 1 件を e2dd523 で修正し、e82e092 の [検査式](../sim/verify_control.wl) と [比較試験](../sim/tests/test_structural.py) で再検査した。命令の符号化、既存カードの配線、Python の CPU 実装は変更していない。

## INRD_n の反例

[システム設計](../docs/design/SYSTEM.md) 4・5・7.4 章では IN の T1〜T3 に選択した入力ポートが R を駆動する。PHDEC の T0_n は T0 で L。旧 [信号辞書の正本](../hw/system.json) の説明中の式だけが T0_n をもう一度反転していた。IN 以外のときはどちらも全位相 H。

| IN 命令の端子レベル | T0 | T1 | T2 | T3 | 次の T0 |
|---|---|---|---|---|---|
| T0_n | L | H | H | H | L |
| 旧式 NAND(IN, NOT T0_n) | L | H | H | H | L |
| 修正式 NAND(IN, T0_n) | H | L | L | L | H |

旧式のまま配線すると T3 の取り込み前に入力ポートが解放される。IN で RSEL も解放されるため、入力が FF 以外でもプルアップの値を読むおそれがある。既存の Structural は命令単位で IN の値を選ぶので、この位相の誤りは検出できなかった。

## 検査と結果

- [命令仕様](../docs/ARCHITECTURE.md) 3 章と D30〜32、D34、D40 を基準とし、Wolfram に上記検査式の全文を一括入力した。`pass=True`、`cases=1024`、`mismatches=0`。OP 16 × FN 16 × C 2 × Z 2 の全条件で、各 4 位相と次の T0 を観測した。PC は FF、飛び先は 35h、EXTC は未接続で L。データ全組の総当たりはしていない。
- 検査項目は位相順、命令制御、RUN/STOP、ローダの LOE_n・PWE_n、リセット、旧式との区別の順。モードと桁上げ選択、R バス駆動、T2 の書き込み、T3 終端の更新、条件分岐・予約・停止を含む。停止 T0 と実行 4 位相から RUN_SW の 10 遷移、WRITE・WI の 20 条件、リセットと解除の 80 条件に不一致なし。
- 反例の再現はメモリ上で `readPin[in_] := 1 - in t0n` の右辺を `1 - in (1 - t0n)` に変更する。`pass=False`、不一致は IN の 64 条件。最初は OP=E、FN=0、C=Z=0。
- [alu8 の検証式](../hw/cards/alu8/verify.wl) も全文を再評価した。F の 8 ビットと桁上げの証明 9 件が True、X と Y の入れ替えで反例あり。
- `python -m unittest discover -s sim/tests -t .` は 43 件成功。上記と同じ 1,024 条件で Machine と Structural の PC・A・C・Z・RAM・出力を比較した。HLT は信号モデルで再度実行して保持を確認。`python scripts/gen_system.py` は 53 ブロック・64 信号・警告 0。再生成で追加差分なし。
- `python -m sim.run sim/programs/mul_nixie.asm` は 35 語・67 サイクル・表示 00000143。下記の独立した算術による Wolfram 再生で 67 命令後まで毎回一致した。停止時 PC=34、A=1、C=Z=0、RAM 先頭 3 語は 3, 1, 4、OUT 先頭 4 ポートは 43h, 01h, 00h, 00h。

## 乗算デモの照合手順

ルートで次の Python を実行し、出力した整数配列の角括弧を波括弧に変換する。外側の 2 要素を下の Wolfram 式の `ROMDATA` と `TRACEDATA` にそれぞれ入れて評価する。未書き込み RAM は比較用の −1。デモが使う命令だけを演算し、最後の要素が True なら全状態が一致した。

```python
from pathlib import Path
import json
from sim.asm import assemble
from sim.machine import Machine
from sim.structural import Structural
rom=assemble(Path('sim/programs/mul_nixie.asm').read_text(encoding='utf8'))
m,s=Machine(rom),Structural(rom)
snap=[]
def state(cpu):
 return [cpu.pc,cpu.a,cpu.c,cpu.z,*[(lo+16*hi if lo is not None else -1) for lo,hi in zip(cpu.ram_lo.mem,cpu.ram_hi.mem)],*cpu.out]
while not m.halted and m.cycles<100:
 m.step();s.cycle()
 assert state(m)==state(s)
 snap.append(state(m))
assert m.halted
print(json.dumps([rom,snap],separators=(',',':')))
```

```wolfram
Module[{rom=ROMDATA,reference=TRACEDATA,pc=0,a=0,c=0,z=0,mem=ConstantArray[-1,16],ports=ConstantArray[0,16],halt=False,trace={},w,op,fn,d,b,f,pc2,err},
While[!halt && Length[trace]<100,
 w=rom[[pc+1]];op=Quotient[w,4096];fn=Mod[Quotient[w,256],16];d=Mod[w,256];pc2=Mod[pc+1,256];
 b=If[OddQ[op]&&op<12,mem[[Mod[d,16]+1]],d];
 If[b<0,Return[{"read before store",pc}]];
 Switch[{op,fn},
 {0,10}|{1,10},f=b,{0,3},f=0,{1,14},f=BitOr[a,b],
 {10,0},f=Mod[a,16]Mod[b,16],{4,0},f=a+1,{2,12},f=2a,
 {8,6}|{4,6},f=a+256-b,
 {12,0},mem[[1+Mod[d,16]]]=a,
 {13,_},ports[[fn+1]]=a,
 {15,0},pc2=d,{15,4},If[c==0,pc2=d],{15,15},halt=True;pc2=pc,
 _,Return[{"unexpected",pc,w}]];
 If[2<=op<=9,c=Boole[f>=256]];
 If[op<12,z=Boole[Mod[f,256]==0];If[op!=8,a=Mod[f,256]]];
 pc=pc2;AppendTo[trace,Join[{pc,a,c,z},mem,ports]]];
 err=If[Length[trace]===Length[reference],Select[Range[Length[trace]],trace[[#]]=!=reference[[#]]&],"length mismatch"];
 {halt,Length[trace],err,pc,a,c,z,Take[mem,3],Take[ports,4],trace===reference}]
```

## 未了

- ctrl・clk・pc など未配線部分は仕様モデル。ローダのキー走査、外部条件を駆動した場合、電源投入時の A、リセット途中の書き込み内容は判定していない。実配線では R バスの解放・再駆動、ACK と CCK の到着差、セットアップ・ホールド、クロックのひげを確認する。
- 設計資料 PDF の組み直し（図面の更新待ち）。arch_leds.png の更新後、全体冊に信号辞書の修正も反映する。
