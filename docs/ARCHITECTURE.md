# 7400sCCP8 アーキテクチャ（v0.6 / 2026-12-24）

[設計資料の索引](README.md) · [8 bit の要件](REQUIREMENTS.md) · [システム設計](design/SYSTEM.md) · [16 bit の初版要件](design/7400sCCP16.md)

> 7400sCCP8 の命令セットと全体の考え方は承認済み（D46）。端子は [pinspec](../hw/pinspec/)、電気特性は [elec](../hw/elec/)、接続は[各カードの配線表](README.md#カード別の資料)を参照。
> 希少 5 型番（74x89 / 181 / 182 / 284 / 285）の機能は一次資料と照合済み。ほかの型番の記述は一般的な機能表の知識に基づき、照合はカード設計の段階で行う。
> v0.4（2026-12-04）: データ RAM を 74x89 + 74x189 にした（ram カード）。命令セットは変えていない。
> v0.5（2026-12-06）: 8 章に参考事例（TMS9900 と SN74S481。2026-12-05）を足した版。2 章に、拡張ポートに別の設計の基板もつなげること（D47）を書いた。命令セットは変えていない。
> v0.6（2026-12-24）: 5 章のニキシー管・陰極 IC・昇圧と、6 章の 16 進表示を、D101・D115・D117・D121・D125・D131 に合わせた。命令セットは変えていない。

## 1. 全体像

単一サイクル・ハーバード構成のアキュムレータ機。1 クロック周期（4 位相）で 1 命令を実行する（D30・D46）。
[データの流れ](design/generated/fig_data.svg)と[制御の流れ](design/generated/fig_ctrl.svg)は [system.json](../hw/system.json) から生成する。命令ごとの信号は[制御表](design/SYSTEM.md#4-制御表)を参照。

| 操作 | データの経路 | 更新するタイミング |
|---|---|---|
| 演算・ロード・乗算 | BSEL が即値か RAM を選び、RSEL が演算結果または積を R バスへ送る | T3 終端に A へ取り込む。比較命令ではフラグだけを更新 |
| IN | RSEL が出力を解放し、選択された入力ポートが R バスを直接駆動する（D31） | T1〜T3 に駆動し、T3 終端に A と Z を更新 |
| ST・OUT | A バスから RAM または出力ポートへ送る | T2 に書き込む |
| 分岐・停止 | 条件と命令語から PC の計数、ロード、保持を選ぶ | T3 終端に PC を更新 |

リセットで PC・C・Z を 0 に戻し、位相を T0、RUN を停止にする。A は不定なので、最初に LDI などで値を確定する（D34）。ゼロ検出は R バスの全 8 bit が対象となる。

### 希少 IC の役割

| IC | 役割 | 外すと欠けるもの |
|---|---|---|
| 74x181 × 2 | 8bit ALU（下位・上位スライス） | すべての演算・ロード |
| 74x182 | 下位スライスの P・G から上位スライスへの桁上げを作る | 8bit の加減算 |
| 74x89 + 74x189 | データ RAM（下位・上位ニブル。上位は D36 でファミリ違い） | 変数の保持 |
| 74x284 + 74x285 | 4bit × 4bit の乗算（積 8bit を 1 命令で得る） | MUL 命令 |
| 74x141 | 走査中の桁の BCD をニキシー管の陰極選択に変換（ダイナミック点灯で全桁共通） | 10 進表示 |

## 2. スロットとカード

役割は `hw/slots.json` に 54 個定義している（core 26 / peripheral 19 / panel 9）。
各役割は機能上の候補型番を持ち、実装は役割カードとして差し替える（`hw/README.md`）。

- core: ALU / CLA / MUL / RAM / ACC / PC / FLAGS / BSEL / RSEL / IDEC / COND / ZDET / GLUE / CLK / CLKDIV / STEP / RUNSYNC / PHASE / PHDEC / PHHOLD / CSEL / PMA / PMM / PMB / PMPWR / PMGUARD
- peripheral（I/O ポートに接続）: NIXIE / DISPBUF / SCANOSC / SCANCNT / DIGSEL / SEG7 / OUTPORT / INPORT / SEROUT / SERIN / SHIFTER / FIFO / MUX4 / PARITY / COMPARE / TIMER / SERARITH / IOBUS / IOSEL
- panel: AVALID / KEYENC / KEYSCAN / LOADADDR / LOADDATA / LOADBUS / BUSMON / LEDDRV / PANLATCH

周辺装置を I/O ポート（入力 16・出力 16）にぶら下げる形にしておくと、新しい型番は「ポートを 1 つ使う装置カード」として追加でき、core を作り直さずに済む。
同じ拡張ポートには、別の設計の基板（Bi-Quinary の CPU「X5Y2DP」の側で作る周辺基板など）もつなげる。本機は接点を出すだけで、命令セットやクロックの規約は相手と共通にしない（D47。条件は `docs/design/SYSTEM.md` 7.4 節）。

## 3. 命令セット v0.1

命令語 16bit: `[15:12] OP` / `[11:8] FN` / `[7:0] OPERAND`。符号化の正本は [sim/isa.py](../sim/isa.py)。アセンブラへの入力例は[実行ガイド](../sim/README.md)にある。

| OP | 形式 | 動作 | フラグ |
|---|---|---|---|
| 0 / 1 | `LOGI fn, imm` / `LOGM fn, adr` | A ← 論理演算(fn; A, src) | Z |
| 2 / 3 | `ARNI` / `ARNM` | A ← 算術演算(fn; A, src)、桁上げ入力なし | C Z |
| 4 / 5 | `ARPI` / `ARPM` | 同上、桁上げ入力あり（+1） | C Z |
| 6 / 7 | `ARCI` / `ARCM` | 同上、桁上げ入力 = C フラグ | C Z |
| 8 / 9 | `TSTI` / `TSTM` | 算術演算(fn; A, src) + 1 のフラグだけ更新（A は不変） | C Z |
| A / B | `MULI imm` / `MUL adr` | A ← A[3:0] × src[3:0] | Z |
| C | `ST adr` | RAM[adr] ← A | — |
| D | `OUT port` | OUT[port] ← A（port は FN） | — |
| E | `IN port` | A ← IN[port]（入力ポートが R バスを直接駆動する。D31） | Z |
| F | `JMP` / `JZ` / `JNZ` / `JC` / `JNC` / `HLT` | FN が条件（0 常時 / 1 Z / 2 NZ / 3 C / 4 NC / 5〜7 予約で分岐しない / 8〜F 停止。HLT は F）、OPERAND が飛び先（D32） | — |

- src は、偶数 OP では OPERAND（即値）、奇数 OP では RAM[OPERAND[3:0]]。
- FN は 74x181 の S3..S0 にそのまま渡す。74x181 の 16 論理機能・16 算術機能がすべて命令として使える。
- C は桁上げ出力（減算では「借りなし」で 1）。Z は結果が 0 のとき 1。

別名（アセンブラが展開する）:

| 別名 | 展開 | 別名 | 展開 |
|---|---|---|---|
| `LD` / `LDI` | LOG fn=1010（F = B） | `ADD` / `ADDI` | ARN fn=1001 |
| `AND` / `ANDI` | LOG fn=1011 | `SUB` / `SUBI` | ARP fn=0110 |
| `OR` / `ORI` | LOG fn=1110 | `ADC` / `ADCI` | ARC fn=1001 |
| `XOR` / `XORI` | LOG fn=0110 | `SBC` / `SBCI` | ARC fn=0110 |
| `NOT` | LOGI fn=0000 | `CMP` / `CMPI` | TST fn=0110 |
| `CLR` | LOGI fn=0011 | `INC` | ARPI fn=0000 |
| `NOP` | LOGI fn=1111 | `DEC` | ARNI fn=1111 |
| `SHL` | ARNI fn=1100（A + A） | `MUL` / `MULI` | OP B / OP A |

即値と RAM の両形式を持つ別名では、末尾 `I` が即値、無印が RAM 番地（0〜15）。即値は通常 0〜255、`MULI` は 0〜15。OP B は内部名が `MULM`、アセンブラでの表記は `MUL`。

## 4. ハードウェア上の論点

- **単一サイクルの成立条件**: プログラムメモリ・RAM の読み出し・ALU・選択回路がすべて組み合わせ回路で、1 命令を 4 位相に分け、T2 で RAM と出力ポートに書き込み、T3 の終わりで A・PC・フラグを更新する（D30。詳細は `docs/design/SYSTEM.md` 5 章）。
- **ゼロ検出**: 74x181 の A=B 出力は F が全ビット H のときに出るもので、結果 0 の検出には使えない。R バスを 8bit 比較器（ZDET スロット、74x521）で 0 と比較する。
- **RAM の反転出力**: 74x89・74x189 は記憶内容の反転を出力する。RAM カードの中で反転して戻す（A4・D33）。
- **オープンコレクタ出力**: 74x89・74x284・74x285 の出力はプルアップが必要。値は速度とシンク電流から決める。上位の RAM（74x189）は 3 ステートで、書き込み中は Hi-Z になるので、同じプルアップでそろえる。
- **乗算結果の経路**: 乗算器の入力は A の下位 4bit と B 入力の下位 4bit。出力を B 入力側へ戻すと組み合わせループになるため、結果選択（RSEL）で A へ直接書き戻す。
- **右シフト**: 74x181 は右シフトを持たない。シフト装置（SHIFTER スロット）を周辺装置として追加する。
- **74x182 の使い方**: 2 スライス構成では 1 段分（下位の P・G と桁上げ入力から上位への桁上げ）だけを使う。未使用段の入力処理はデータシートに従う。

## 5. ニキシー表示（D4・D17〜D19）

既存の自作ドライバ基板 ND712Mk00 の構造を流用するダイナミック点灯。

```mermaid
flowchart LR
  OUT[OUT 0〜3<br/>書き込み] --> BUF[表示バッファ<br/>レジスタファイル × 2<br/>8 桁分の BCD]
  OSC[走査発振器] --> CNT[走査カウンタ 3bit]
  CNT -- 読み出し番地 --> BUF
  BUF -- 走査中の桁の BCD --> DRV[74x141]
  CNT --> SEL[桁選択デコーダ]
  DRV -- 陰極 0〜9 全桁共通 --> TUBES[IN-12B × 8]
  SEL -- フォトカプラで陽極を切り替え --> TUBES
  HV[高圧モジュール] --> SEL
```

- 走査は CPU クロックと独立している。CPU を手動ステップで止めていても表示は保たれる。
- 表示バッファの書き込み側は CPU の `OUT 0`〜`OUT 3`（下位ニブルと上位ニブルで 2 桁）、読み出し側は走査カウンタが番地を与える。
- 既存基板は 7 桁 + 小数点。走査は 8 桁分で設計し、既存基板につなぐ間は 8 桁目を使わない。既存基板につなぐ試験は、高圧試験の設備と手順を確認するまで保留（D124）。
- 小数点は 4bit 幅の表示バッファに入らないので、位置を io の出力ポートの OUT 4 に持つ。OUT 5 は点灯の許可に使う（D113）。
- 桁の切り替え時の消灯期間、陽極抵抗、走査周波数は管のデータシートと実測で決める（Phase 2）。
- 管は小数点のある IN-12B を 8 本使う（D121）。
- 陰極ドライバは独立した役割カード（NIXIE）にして DIP ソケットで実装し、K155ID1 と 74x141 を換装できるようにする（D26）。第 1 弾は TI の SN74141N を優先し、K155ID1 への換装は審査と測定が済むまで未承認（D117）。カードのコネクタは BCD 4 本・陰極 10 本・電源で、どちらの IC のカードでも同じ並びにする。
- 陽極はフォトカプラで切り替える。ロジック側と高圧側は、信号と電源の両方を絶縁する案を優先し、陰極カードと陽極・管の基板を同じカバーに入れる（D123、設計中）。フォトカプラを使うだけでは絶縁済みとしない。74x141 の出力耐圧の範囲に収まることを一次資料で確認する。
- 高圧は市販の昇圧モジュール 1 台を全桁で共用する（D4・D125）。型番は未決で、NCH6300HV を第一候補として照合中（D131）。高圧の通電は、試験の設備と手順を確認するまで保留する（D124）。

## 6. プログラムメモリとローダ（D21・D23〜D25）

- プログラムメモリはバイト幅の SRAM 2 個で 16bit 語 × 256 語。[pmem](../hw/cards/pmem/DESIGN.md)では U8 が下位、U9 が上位。U10 が電池に切り替え、復電時には RESET_SW を保持する。
- [PC カード](../hw/cards/pc/DESIGN.md) は T3 終端で順次計数、分岐先のロード、HLT による保持のいずれかを行う。リセットはクロックを待たずに番地を 0 にする。
- 実行中は PC が番地を与える。HLT は PC を保持し、クロックは動き続ける。STOP は命令の切れ目で効き、停止中はローダの番地カウンタに切り替わる（[システム設計 5.2 節](design/SYSTEM.md#52-停止とローダd40)）。
- ローダは 74 シリーズだけで組む。16 進キーパッド → キーエンコーダ（KEYENC）→ 桁送りレジスタ（LOADDATA、4bit × 4 段で 16bit）→ 書き込み。番地カウンタ（LOADADDR）は設定と自動加算ができる。キーのチャタリング除去は STEP と同じ役割の IC を使う。
- 番地 8bit とデータ 16bit は 2 進 LED 列で表示する（BUSMON・LEDDRV）。番地 2 桁とデータ 4 桁の 16 進 7 セグメント表示は、2 進 LED を残したまま別のカードにし、第 1 弾の製作候補とする（D101）。READ では読み出した語、WRITE では入力した語を出し、RUN の間は消す（D115）。
- 操作の流れは TTM8 のプログラムボード（実行／停止、書き込み／読み出し、番地設定、書き込みと番地の自動加算）にならう。

## 7. エミュレータ

`sim/machine.py` は `sim/ic74/` の IC モデルを実回路と同じつなぎ方で呼び出す（ALU は 74x181 × 2 と 74x182、RAM は 74x89 + 74x189、乗算は 74x284 + 74x285、表示は 74x141）。
構成を変えたら、対応する IC モデルを追加して組み立て部分を差し替える。
[プログラムメモリの論理モデル](../sim/pmem.py)と [PC の接続試験](../sim/tests/test_pc.py)は、停止中の番地切替・書込み・再開を扱う。[配線試験](../sim/tests/test_pmem_card.py)は、停止 T0 での LOE_n・PWE_n 要求、LBUF_n による駆動許可、復帰後の待機確認までを扱う。ローダのキー走査と実際の切替遅延は対象外。表示は `nixie_text()` が OUT 0〜3 を読み、8 桁を再現する。

テストは、74x181 の機能表（論理 16・算術 16、桁上げ入力あり／なし）を全入力で突き合わせ、74x182 を通した桁上げが 74x181 自身の桁上げ出力と一致すること、8bit の加減算が全入力で正しいこと、デモプログラムが全 256 通りの乗算で正しい 10 進表示になることを確認する。

## 8. 参考事例 — TMS9900 と SN74S481

**レジスタ一式の切り替え。** TI の 16bit CPU TMS9900 は、汎用レジスタ R0〜R15 を CPU 外部のメモリに置く。CPU 内のワークスペースポインタ `WP` が先頭を指し、Rn のバイト番地は `WP + 2 × n`。たとえば `WP = 0x8300` なら R0 は `0x8300`、R1 は `0x8302`、R15 は `0x831E` にある。`BLWP` や割り込みではベクタから新しい `WP` と `PC` を読み、旧 `WP`・`PC`・`ST`（状態レジスタ）を新しいワークスペースの R13・R14・R15 に保存する。ワークスペースを別々の領域に割り当てれば、旧 R0〜R15 は元の領域に残る。`RTWP` が保存した 3 語を復元すると、旧 `WP` が指す R0〜R15 を再び参照できる。 [TI『TMS 9900 Microprocessor Data Manual』1976 年 12 月版、§2.1–2.2、pp.5–7](https://datasheets.chipdb.org/TI/9900/TMS9900_DataManual.pdf#page=7)・[§3.5.4、p.24](https://datasheets.chipdb.org/TI/9900/TMS9900_DataManual.pdf#page=26)・[§3.5.12、p.27](https://datasheets.chipdb.org/TI/9900/TMS9900_DataManual.pdf#page=29)

**普段の演算とメモリ。** ワークスペースを RAM に置くため、レジスタ直接指定でも RAM のアクセス時間が命令の所要時間に効く。TI の待ちなしの値では、レジスタ間の `MOV` が 14 クロック周期・4 回のメモリアクセス（3 MHz で約 4.7 µs）。符号なし 16 × 16bit の `MPY` は積の上位・下位を連続する 2 ワードに置き、同条件で 52 周期・5 回。TI-99/4A では 256 バイトの作業用 RAM を CPU の 16bit バスに直結し、8bit 側の周辺機器にはバス幅変換回路を介してアクセスし、`READY` で待ちを入れる。 [TI『TMS 9900 Microprocessor Data Manual』§3.5.2、p.23](https://datasheets.chipdb.org/TI/9900/TMS9900_DataManual.pdf#page=25)・[§3.6 Table 3、p.28](https://datasheets.chipdb.org/TI/9900/TMS9900_DataManual.pdf#page=30)・[TI『99/4A Home Computer Servicing Manual』第3改訂、1983 年 10 月、pp.37–40](https://www.whtech.com/ftp/datasheets%20and%20manuals/Hardware/Texas%20Instruments/TI994A_HC_Servicing_Manual_Oct_1983.pdf#page=46)

**7400 シリーズで組む先例。** TI は 4bit のプロセッサスライス SN74S481 を 4 個並べ、マイクロコードで TMS9900 の動作を再現する 16bit 構成を比較例に挙げている。TI の製品 TM990/1481 では、別の制御基板がマイクロ命令に従い、SN74S481J 4 個を載せた処理基板を駆動する。処理基板の SN74S189N 4 個は、マイクロコードが使う内部レジスタファイルを構成する。 [TI『9900 Family Systems Design』初版、1978 年、Fig. 2-11、pp.2-12–2-13](https://ftp.whtech.com/datasheets%20and%20manuals/Datasheets%20-%20TI/9900-FamilySystemsDesign-1stEdition/9900-FamilySystemsDesign-02-Product%20Selection%20Guide.pdf#page=12)・[TI TM990/1481 製品マニュアル Vol. I、1980 年 10 月、p.7-1](https://www.blunham.com/Misc/Texas/TMcards/TM990-1481Vol1.pdf#page=142)・[同 p.7-8](https://www.blunham.com/Misc/Texas/TMcards/TM990-1481Vol1.pdf#page=149)

TI-99/4A では SN74LS362（TIM9904）が TMS9900 本体に 4 相クロックを供給する。7400sCCP8 の `T0`〜`T3` は、1 命令内の読み出し・演算・書き戻しを進める位相（D30・D46）。 [TI サービス資料、Fig. 51、p.131](https://www.whtech.com/ftp/datasheets%20and%20manuals/Hardware/Texas%20Instruments/TI994A_HC_Servicing_Manual_Oct_1983.pdf#page=141)・[TI『TMS 9900 Family System Development Manual』1977 年、§7.1.1](https://bitsavers.trailing-edge.com/components/ti/TMS9900/MP702_TMS9900_Family_System_Development_Manual_1977.pdf#page=73)

**7400sCCP8 との比較。** 7400sCCP8 も 4bit スライスを並べ、74x181 × 2 と 74x182 で 8bit の ALU を作る。A は専用の 74x374 に置き、データ RAM（74x89 + 74x189、16 語 × 8bit）は変数を保持する。乗算は 74x284 + 74x285 が 4 × 4bit の積を 8bit で A に返す。レジスタを増やす設計を考えるときは、切り替え時に保存する語数と、普段の命令が必要とするメモリアクセス回数・バス幅・待ち時間を一緒に比較する。
