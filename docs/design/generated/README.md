# システム階層の生成物

> `scripts/gen_system.py` による生成物。手で編集せず `hw/system.json` を直して再生成する。

- 正本: `hw/system.json`（版 0.14-draft）。実型番は `hw/builds/default.json` から引く
- 解説: [`../SYSTEM.md`](../SYSTEM.md)
- 電源: DC ジャック + 5 V の AC アダプタ（D43）。アダプタの容量は全素子の消費電流を照合してから決める。見積もりは docs/design/SYSTEM.md の 6.3〜6.5 節

## 全体図

### データの流れ

太線は 2 本以上のバス。

SVG: [`fig_data.svg`](fig_data.svg)

```mermaid
flowchart LR
  PC["PC-L / PC-H + PC-B<br/>74x161 x2 + 74x573<br/>(pc)"]
  PMA["PM-A<br/>74x157 x2<br/>(pmem)"]
  PMM["PM-M<br/>6264 x2<br/>(pmem)"]
  PMB["PM-B<br/>74x244 x2<br/>(pmem)"]
  LBUF["LBUF-L / LBUF-H<br/>74x245 x2<br/>(loader)"]
  BSEL["BSEL-L / BSEL-H<br/>74x157 x2<br/>(bsel)"]
  RAM["RAM-L / RAM-H<br/>74x89/189 x2<br/>(ram)"]
  ACC["ACC<br/>74x374<br/>(acc)"]
  ALU["ALU-L / ALU-H + CLA<br/>74x181 x2 + 74x182<br/>(alu8)"]
  MUL["MUL-H + MUL-L<br/>74x284 + 74x285<br/>(mul)"]
  OUTPORT["OUTPORT<br/>74x574<br/>(io)"]
  RAMB["RAM-B<br/>74x240<br/>(ram)"]
  RSEL["RSEL-L / RSEL-H<br/>74x257 x2<br/>(rsel)"]
  ZDET["ZDET<br/>74x521<br/>(rsel)"]
  INPORT["INPORT<br/>74x244<br/>(io)"]

  PC == "PC0..7" ==> PMA
  PMA == "PA0..7" ==> PMM
  PMM == "PD0..15" ==> PMB
  LBUF == "PD0..15" ==> PMB
  LBUF == "PD0..15" ==> PMM
  PMB == "IR0..7" ==> BSEL
  PMB == "IR0..3 番地" ==> RAM
  PMB == "IR0..3 飛び先 / IR4..7 飛び先" ==> PC
  ACC == "A0..7" ==> ALU
  ACC == "A0..3" ==> MUL
  ACC == "A0..7 書き込みデータ" ==> RAM
  ACC == "A0..7" ==> OUTPORT
  RAM == "RQ0..7_n" ==> RAMB
  RAMB == "DO0..7" ==> BSEL
  BSEL == "B0..7" ==> ALU
  BSEL == "B0..3" ==> MUL
  ALU == "F0..7" ==> RSEL
  MUL == "P0..7" ==> RSEL
  RSEL == "R0..7" ==> ACC
  RSEL == "R0..7" ==> ZDET
  INPORT == "R0..7" ==> ACC
  INPORT == "R0..7" ==> ZDET
```

### 制御の流れ

IR8..11 と IR12..15 は命令語の FN と OP。ストローブの位相は docs/design/SYSTEM.md の 5 章。

SVG: [`fig_ctrl.svg`](fig_ctrl.svg)

```mermaid
flowchart LR
  PMB["PM-B<br/>74x244 x2<br/>(pmem)"]
  ALU["ALU-L / ALU-H + CLA<br/>74x181 x2 + 74x182<br/>(alu8)"]
  COND["COND<br/>74x151<br/>(ctrl)"]
  GLUE["GLUE<br/>74x00/11/30/32 x6<br/>(ctrl)"]
  PSEL["PSEL-O / PSEL-I<br/>74x138 x2<br/>(io)"]
  IDEC["IDEC<br/>74x154<br/>(ctrl)"]
  CSEL["CSEL<br/>74x151<br/>(ctrl)"]
  BSEL["BSEL-L / BSEL-H<br/>74x157 x2<br/>(bsel)"]
  PHDEC["PHDEC<br/>74x139<br/>(clk)"]
  PMGUARD["PM-GUARD<br/>74x132/32/74/11 x4<br/>(pmem)"]
  FLAGS["FLAGS<br/>74x74<br/>(ctrl)"]
  ZDET["ZDET<br/>74x521<br/>(rsel)"]
  RSEL["RSEL-L / RSEL-H<br/>74x257 x2<br/>(rsel)"]
  RAM["RAM-L / RAM-H<br/>74x89/189 x2<br/>(ram)"]
  ACC["ACC<br/>74x374<br/>(acc)"]
  AVALID["A-VALID<br/>74x74<br/>(ctrl)"]
  PC["PC-L / PC-H + PC-B<br/>74x161 x2 + 74x573<br/>(pc)"]
  EXTC["外部条件（予約。未接続時は偽）<br/>(io 基板)"]

  PMB == "IR8..11 = S0..S3" ==> ALU
  PMB == "IR8..10" ==> COND
  PMB == "IR11" ==> GLUE
  PMB == "IR8..11" ==> PSEL
  PMB == "IR12..15" ==> IDEC
  PMB == "IR13..15" ==> CSEL
  PMB == "IR12" ==> BSEL
  IDEC == "Y0_n..Y15_n" ==> GLUE
  PHDEC == "T0_n / T2_n / T3_n" ==> GLUE
  PHDEC == "T0_n" ==> PMGUARD
  GLUE -- "M" --> ALU
  CSEL -- "CN_n" --> ALU
  ALU -- "COUT_n" --> FLAGS
  ZDET -- "ZERO_n" --> FLAGS
  FLAGS -- "C / C_n / Z / Z_n" --> COND
  FLAGS -- "C_n" --> CSEL
  GLUE -- "SEL_MUL / IN" --> RSEL
  GLUE -- "INRD_n / OSTB_n" --> PSEL
  GLUE -- "WR_n" --> RAM
  GLUE -- "ACK" --> ACC
  GLUE -- "ACK" --> AVALID
  GLUE == "CCK / ZCK" ==> FLAGS
  GLUE -- "PCK / PC_EN" --> PC
  COND -- "PC_LD_n" --> PC
  EXTC == "EXTC5..7" ==> COND
  GLUE -- "G_n" --> COND
```

### クロック・位相・停止

clk カード。ローダの RUN_SW を RUNSYNC が取り込み、RUN を出す。

SVG: [`fig_clock.svg`](fig_clock.svg)

```mermaid
flowchart LR
  PHASE["PHASE<br/>74x74<br/>(clk)"]
  PHDEC["PHDEC<br/>74x139<br/>(clk)"]
  PHHOLD["PH-HOLD<br/>74x157<br/>(clk)"]
  LEDPH["LED-PH<br/>74x05<br/>(clk)"]
  CSW["AUTO/MANUAL・STEP・RESET と速度のボリューム<br/>(本体)"]
  DEB["DEB<br/>74x132<br/>(clk)"]
  OSC["OSC<br/>74x124<br/>(clk)"]
  PMPWR["PM-PWR<br/>MAX691A<br/>(pmem)"]
  DIV["DIV<br/>74x393<br/>(clk)"]
  RUNSYNC["RUNSYNC<br/>74x109<br/>(clk)"]
  LSW["スイッチ（RUN/STOP・WRITE/READ）<br/>(ローダ基板)"]
  PMA["PM-A<br/>74x157 x2<br/>(pmem)"]
  LGLUE["LGLUE<br/>74x00/10 x2<br/>(loader)"]
  KSOSC["KS-OSC<br/>74x14<br/>(loader)"]
  KSDEB["KS-DEB<br/>74x221<br/>(loader)"]
  LEDFLG["LED-FLG<br/>74x05<br/>(ctrl)"]
  PMGUARD["PM-GUARD<br/>74x132/32/74/11 x4<br/>(pmem)"]
  PC["PC-L / PC-H + PC-B<br/>74x161 x2 + 74x573<br/>(pc)"]
  FLAGS["FLAGS<br/>74x74<br/>(ctrl)"]
  AVALID["A-VALID<br/>74x74<br/>(ctrl)"]
  PHLED["clk 上の位相表示 LED（共通陽極）<br/>(本体)"]

  PHASE == "Q1 / Q2" ==> PHDEC
  PHASE == "Q1" ==> PHHOLD
  PHASE == "Q1 / Q2" ==> LEDPH
  PHASE -- "Q2_n" --> PHHOLD
  CSW == "MAN / STEP_SW" ==> DEB
  CSW == "FREQ" ==> OSC
  CSW == "MAN" ==> LEDPH
  CSW -- "RESET_SW" --> DEB
  PMPWR -- "RESET_SW" --> DEB
  OSC -- "OSC_OUT" --> DIV
  DIV -- "DIV_OUT" --> LEDPH
  LEDPH == "DIV_I / AUTO" ==> DEB
  DEB -- "CK4 / RST_n" --> PHASE
  DEB -- "CK4 / RST_n" --> RUNSYNC
  LSW -- "RUN_SW" --> PHHOLD
  RUNSYNC -- "RUN" --> PHDEC
  RUNSYNC -- "RUN" --> PMA
  RUNSYNC -- "RUN" --> LGLUE
  RUNSYNC -- "RUN" --> KSOSC
  RUNSYNC -- "RUN" --> KSDEB
  RUNSYNC -- "RUN" --> LEDFLG
  RUNSYNC -- "RUN" --> PMGUARD
  PHDEC -- "EN" --> PHHOLD
  PHHOLD == "D1 / D2" ==> PHASE
  PHHOLD == "J / K_n" ==> RUNSYNC
  DEB -- "RST_n" --> PC
  DEB -- "RST_n" --> FLAGS
  DEB -- "RST_n" --> AVALID
  DEB -- "RST_n" --> PMGUARD
  LEDPH == "PH_R_n / PH_G_n" ==> PHLED
```

### ローダ基板

キーの行列走査、入力レジスタ、番地カウンタ、書き込みの許可。

SVG: [`fig_loader.svg`](fig_loader.svg)

```mermaid
flowchart LR
  LBUF["LBUF-L / LBUF-H<br/>74x245 x2<br/>(loader)"]
  PMM["PM-M<br/>6264 x2<br/>(pmem)"]
  KSROW["KS-ROW<br/>74x156<br/>(loader)"]
  KEYPAD["16 進キー（4 × 4 行列）<br/>(ローダ基板)"]
  KSCOL["KS-COL<br/>74x153<br/>(loader)"]
  KSOSC["KS-OSC<br/>74x14<br/>(loader)"]
  KSCNT["KS-CNT<br/>74x93<br/>(loader)"]
  KSDEB["KS-DEB<br/>74x221<br/>(loader)"]
  LDATA["LDATA-L / LDATA-H<br/>74x273 x2<br/>(loader)"]
  FKEYS["機能キー（AS・WI・RI・RD）<br/>(ローダ基板)"]
  LADDR["LADDR-L / LADDR-H<br/>74x193 x2<br/>(loader)"]
  LGLUE["LGLUE<br/>74x00/10 x2<br/>(loader)"]
  PMA["PM-A<br/>74x157 x2<br/>(pmem)"]
  LSW["スイッチ（RUN/STOP・WRITE/READ）<br/>(ローダ基板)"]
  PMGUARD["PM-GUARD<br/>74x132/32/74/11 x4<br/>(pmem)"]
  PMPWR["PM-PWR<br/>MAX691A<br/>(pmem)"]

  LBUF == "PD0..15" ==> PMM
  KSROW == "KROW0..3_n" ==> KEYPAD
  KEYPAD == "KCOL0..3_n" ==> KSCOL
  KSOSC -- "KSCLK" --> KSCNT
  KSOSC -- "KSCLK" --> KSDEB
  KSCNT == "KD2..3 行" ==> KSROW
  KSCNT == "KD0..1 列" ==> KSCOL
  KSCNT == "KD0..3" ==> LDATA
  KSCOL -- "KHIT_n" --> KSCNT
  KSCOL -- "KHIT_n" --> KSDEB
  KSDEB -- "KSTB" --> LDATA
  FKEYS == "FKEY" ==> KSOSC
  KSOSC == "AS_n / UP / DN" ==> LADDR
  KSOSC -- "WI_n" --> LGLUE
  LDATA == "LD0..15" ==> LBUF
  LDATA == "LD0..7 番地設定の値" ==> LADDR
  LADDR == "LA0..7" ==> PMA
  LSW -- "WRITE" --> LGLUE
  LGLUE -- "PWE_n / LOE_n" --> PMGUARD
  PMGUARD -- "LBUF_n" --> LBUF
  PMPWR -- "CE2 / CE_n" --> PMM
  PMPWR -- "CE2 / PWR_OK" --> PMGUARD
  PMGUARD -- "WE_n / OE_n" --> PMM
```

### io 基板

拡張ポートの先。出力ポート 8 と入力ポート 8（D48）。

SVG: [`fig_io.svg`](fig_io.svg)

```mermaid
flowchart LR
  PMB["PM-B<br/>74x244 x2<br/>(pmem)"]
  PSEL["PSEL-O / PSEL-I<br/>74x138 x2<br/>(io)"]
  ACC["ACC<br/>74x374<br/>(acc)"]
  OUTPORT["OUTPORT<br/>74x574<br/>(io)"]
  RSEL["RSEL-L / RSEL-H<br/>74x257 x2<br/>(rsel)"]
  INPORT["INPORT<br/>74x244<br/>(io)"]
  GLUE["GLUE<br/>74x00/11/30/32 x6<br/>(ctrl)"]
  INSW["入力スイッチ 8 個<br/>(io 基板)"]
  OUTDEV["出力ポートの LED と端子<br/>(io 基板)"]

  PMB == "IR8..11" ==> PSEL
  ACC == "A0..7" ==> OUTPORT
  RSEL == "R0..7" ==> ACC
  INPORT == "R0..7" ==> ACC
  GLUE -- "INRD_n / OSTB_n" --> PSEL
  PSEL -- "OSTB8_n" --> OUTPORT
  PSEL -- "IEN8_n" --> INPORT
  INSW == "INSW0..7" ==> INPORT
  OUTPORT == "OUT0..7" ==> OUTDEV
```

## IC 一覧

| 参照 | 汎用型番 | 個数 | 採用実型番 | 役割 | カード | 基板 | 外すと欠ける機能 | pinspec |
|---|---|---:|---|---|---|---|---|---|
| ALU-L / ALU-H | 74x181 | 2 | SN74S181NC | 8bit ALU の下位・上位スライス | `alu8` | 本体 | すべての演算とロード | 有 |
| CLA | 74x182 | 1 | SN74S182N | 下位スライスの P・G から上位スライスへの桁上げを作る | `alu8` | 本体 | 8bit の加減算 | 有 |
| MUL-H | 74x284 | 1 | SN74284N / SN74285N | 積の上位 4bit | `mul` | 本体 | MUL 命令 | 有 |
| MUL-L | 74x285 | 1 | SN74284N / SN74285N | 積の下位 4bit | `mul` | 本体 | MUL 命令 | 有 |
| RAM-L / RAM-H | 74x89 / 74x189 | 2 | SN7489N / SN74LS189AN | データ RAM 16 語 × 8bit | `ram` | 本体 | 変数の保持 | 有 |
| RAM-B | 74x240 | 1 | SN74LS240N | RAM の反転出力を正論理に戻し、DO バスを駆動する（D33） | `ram` | 本体 | RAM の読み出し | 有 |
| ACC | 74x374 | 1 | SN74ALS374AN | A レジスタ。A バスを駆動する（D30） | `acc` | 本体 | 演算の左辺と結果の保持 | 有 |
| BSEL-L / BSEL-H | 74x157 | 2 | SN74AS157N / SN74F157AN | B 入力を即値（IR0..7）と RAM（DO）から選ぶ | `bsel` | 本体 | 即値とメモリの使い分け | 有 |
| RSEL-L / RSEL-H | 74x257 | 2 | SN74ALS257AN / SN74F257N | 結果を ALU（F）と乗算器（P）から選んで R バスへ出す。IN のときは出力を切る（D31） | `rsel` | 本体 | MUL の結果、IN | 有 |
| ZDET | 74x521 | 1 | SN74ALS521N | R バスが 0 かを検出する | `rsel` | 本体 | Z フラグ、JZ / JNZ | 有 |
| IDEC | 74x154 | 1 | CD74HCT154E | OP を 16 本の L アクティブ信号に展開する | `ctrl` | 本体 | 全命令の制御 | 有 |
| CSEL | 74x151 | 1 | SN74F151BN | 命令群ごとに ALU の桁上げ入力（なし／あり／C フラグ）を選ぶ | `ctrl` | 本体 | SUB・INC・ADC・SBC・CMP | 有 |
| FLAGS | 74x74 | 1 | SN74ALS74AN | C フラグと Z フラグ | `ctrl` | 本体 | 条件分岐、多倍長演算 | 有 |
| COND | 74x151 | 1 | SN74ALS151N | FN で指定した分岐条件を選び、PC のロードを決める（D32） | `ctrl` | 本体 | JMP と条件分岐 | 有 |
| GLUE | 74x00 / 74x11 / 74x30 / 74x32 | 6 | SN74AS00N / SN74ALS00AN / SN74ALS11AN / SN74ALS30AN / SN74AS32N / SN74ALS32N | 制御信号の合成と、書き込み・更新ストローブ（内訳は74x00×2、74x11×1、74x30×1、74x32×2。更新ストローブ4本（ACK・CCK・ZCK・PCK）は同じ74x32に入れて遅延を揃える（2026-12-17承認）） | `ctrl` | 本体 | 各制御信号 | 有 |
| A-VALID | 74x74 | 1 | SN74ALS74AN | リセット後に A への書き込みがあったことを記憶する | `ctrl` | 本体 | 不定の A と有効な 00 の区別 | 有 |
| PC-L / PC-H | 74x161 | 2 | SN74HC161N / SN74F161AN | プログラムカウンタ 8bit（計数・ロード・クリア） | `pc` | 本体 | 命令の順次実行と分岐 | 有 |
| PC-B | 74x573 | 1 | CD74ACT573E | 常時透過。下位データの TTL → HC 変換と制御・クロックの分配 | `pc` | 本体 | 下位の HC 入力の H レベル保証と両段の共通クロック | 有 |
| OSC | 74x124 | 1 | SN74S124N | 原発振。制御電圧と SW1 の容量で周波数を変える（D42） | `clk` | 本体 | 自動実行 | 有 |
| DIV | 74x393 | 1 | SN74LS393N | 分周。タップをジャンパで選ぶ（D42） | `clk` | 本体 | 速度の選択 | 有 |
| DEB | 74x132 | 1 | SN74HC132N | STEP・RESET のチャタリング除去（RC + シュミット入力）と、AUTO / MANUAL のクロック切り替え | `clk` | 本体 | 手動ステップ、リセット | 有 |
| RUNSYNC | 74x109 | 1 | SN74F109N | RUN / STOP を命令の切れ目（T3 の終わり）でだけ切り替える（D40） | `clk` | 本体 | 命令の途中で止めない停止 | 有 |
| PHASE | 74x74 | 1 | SN74ALS74AN | 2bit ジョンソンカウンタで 1 命令を 4 位相に分ける（D30） | `clk` | 本体 | 書き込みと更新のタイミング | 有 |
| PH-HOLD | 74x157 | 1 | SN74F157AN | EN で位相 D1・D2 と RUN の J・K_n を選択。停止中は T0 に固定 | `clk` | 本体 | 停止中の位相保持 | 有 |
| PHDEC | 74x139 | 1 | SN74LS139AN | Q1・Q2 を位相に展開し、もう片側で EN = NAND(T3_n, RUN) を作る | `clk` | 本体 | 書き込み・更新ストローブ | 有 |
| PM-A | 74x157 | 2 | SN74HCT157N / CD74ACT157E | プログラムメモリの番地を PC（実行中）とローダ（停止中）で切り替える | `pmem` | 本体 | プログラムの書き込み | 有 |
| PM-M | 6264 | 2 | AS6C6264-55PCN | 16bit × 256 語のプログラム記憶。電池バックアップ（D24・D37）（AS6C6264 の上位番地を L に固定。U10 から保持電源を供給） | `pmem` | 本体 | プログラムの保持 | — |
| PM-B | 74x244 | 2 | SN74LS244N / SN74ALS244CN | 命令語を IR バスへ駆動する（FN 線は 74S181 2 個分の負荷） | `pmem` | 本体 | 命令の供給 | 有 |
| PM-PWR | MAX691A | 1 | MAX691ACPE | 電池への切替、主電源監視、復電待ち | `pmem` | 本体 | 電源断時の保持と誤書込防止 | — |
| PM-GUARD | 74x132 / 74x32 / 74x74 / 74x11 | 4 | CD74HCT132E / SN74HCT32N / SN74HCT74N / CD74HCT11E | PD 駆動の切替、書込許可と復帰後の待機検出 | `pmem` | 本体 | ローダと SRAM の駆動の分離、書込保護 | 有 |
| LED-PA | 74x541 | 1 | SN74HC541N | LED の駆動。信号の負荷を増やさないよう、LED はバッファを介して点ける（PM-A の CMOS 出力で受ける。PA=H で点灯） | `pmem` | 本体 | そのカードの LED 表示 | 有 |
| LED-IR | 74x240 | 2 | SN74LS240N / SN74ALS240AN | LED の駆動。信号の負荷を増やさないよう、LED はバッファを介して点ける（下位は LS、上位は ALS。IR=H で吸い込む） | `pmem` | 本体 | そのカードの LED 表示 | 有 |
| LED-A | 74x240 | 1 | SN74ALS240AN | LED の駆動。信号の負荷を増やさないよう、LED はバッファを介して点ける | `acc` | 本体 | そのカードの LED 表示 | 有 |
| LED-B | 74x244 | 1 | SN74ALS244CN | LED の駆動。信号の負荷を増やさないよう、LED はバッファを介して点ける | `bsel` | 本体 | そのカードの LED 表示 | 有 |
| LED-R | 74x760 | 1 | SN74ALS760N | 黄 LED 8 灯を非反転 OC で駆動。R の各ビットが L で点灯 | `rsel` | 本体 | そのカードの LED 表示 | 有 |
| LED-CTL | 74x241 | 1 | SN74LS241N | LED の駆動。信号の負荷を増やさないよう、LED はバッファを介して点ける（両組を常時許可し H で赤 8 灯を駆動） | `ctrl` | 本体 | そのカードの LED 表示 | 有 |
| LED-FLG | 74x05 | 1 | SN74ALS05AN | LED の駆動。信号の負荷を増やさないよう、LED はバッファを介して点ける（OC で緑 5 灯を吸い込む。停止表示だけ 2 段反転） | `ctrl` | 本体 | そのカードの LED 表示 | 有 |
| LED-PH | 74x05 | 1 | SN74ALS05AN | 赤と緑を反転 OC で駆動。分周信号とモードも反転し HC 入力へ渡す | `clk` | 本体 | 位相表示と自動クロック | 有 |
| KS-OSC | 74x14 | 1 |  | キー走査の発振と、機能キー 4 個のチャタリング除去（RC + シュミット入力） | `loader` | ローダ基板 | キー入力 | 有 |
| KS-CNT | 74x93 | 1 |  | キー走査の計数器。キーが見つかると止まり、値がキーの番号になる | `loader` | ローダ基板 | キー入力 | 有 |
| KS-ROW | 74x156 | 1 |  | 走査する行を選ぶ（オープンコレクタ出力なので、2 つ同時に押しても出力どうしがぶつからない） | `loader` | ローダ基板 | キー入力 | 有 |
| KS-COL | 74x153 | 1 |  | 走査中の列を読み、押されているかを返す | `loader` | ローダ基板 | キー入力 | 有 |
| KS-DEB | 74x221 | 1 |  | キーが押され続けたことを確かめてから 1 回だけ取り込みパルスを出す | `loader` | ローダ基板 | キーの確実な 1 回入力 | 無 |
| LDATA-L / LDATA-H | 74x273 | 2 |  | キーを押すたびに 4bit ずつ桁送りする 16bit の入力レジスタ。LED も直接点ける | `loader` | ローダ基板 | 書き込むデータと番地の入力 | 有 |
| LBUF-L / LBUF-H | 74x245 | 2 |  | LBUF_n=L のときに入力レジスタを PD へ出す | `loader` | ローダ基板 | プログラムの書き込み | 無 |
| LADDR-L / LADDR-H | 74x193 | 2 |  | ローダの番地カウンタ（設定・加算・減算） | `loader` | ローダ基板 | 書き込み・読み出し番地の指定 | 有 |
| LGLUE | 74x00 / 74x10 | 2 |  | ローダの許可条件（停止中かつ書き込みモード）の合成。LOE_nとPWE_nの生成に反転2つ＋NAND 2種が要る（2026-12-17承認） | `loader` | ローダ基板 | 実行中の誤書き込み防止 | 有 |
| PSEL-O / PSEL-I | 74x138 | 2 | SN74ALS138AN / SN74F138N | ポート番号（IR8..11）とストローブから、ポート 8 の書き込み・読み出し信号を作る（IR11 = H、IR8..10 = 0。D48）（入力は F、出力は ALS（D36）） | `io` | io 基板 | ポートの選択 | 有 |
| OUTPORT | 74x574 | 1 | SN74ABT574AN | 出力ポート 8。OUT 命令の A を保持し、LED を直接点ける（io 基板の出力ポートの位置。実装は hw/cards/reg8_574（D30）） | `io` | io 基板 | OUT 命令 | 有 |
| INPORT | 74x244 | 1 | SN74ALS244CN | 入力ポート 8。スイッチ 8 個の状態を IN 命令のとき R バスへ出す（D31） | `io` | io 基板 | IN 命令 | 有 |

74 シリーズは 69 個（本体 52 個、ローダ基板 13 個、io 基板 4 個）、汎用型番で 41 種。pinspec の無い型番: 74x221、74x245。

## 基板とカード

| 基板 | 中身とつなぎ方 |
|---|---|
| 本体 | マザーボードに core の役割カード 10 枚を平置きで挿す（D6・D14・D28）。拡張ポートとローダ接続口を持つ |
| ローダ基板 | TTM8 のプログラムボードにならう別基板。本体とボックスヘッダ + リボンケーブルでつなぐ（D40） |
| io 基板 | 本体の拡張ポートにつなぐ外付け基板。出力ポート 1 個と入力ポート 1 個（D41）。次の基板を数珠つなぎにできる |

| 基板 | カード | 層 | 載る IC | LED |
|---|---|---|---|---:|
| 本体 | `alu8` ALU | core | ALU-L / ALU-H（74x181 ×2）、CLA（74x182） | 0 |
| 本体 | `mul` 乗算器 | core | MUL-H（74x284）、MUL-L（74x285） | 0 |
| 本体 | `ram` データ RAM | core | RAM-L / RAM-H（74x89/74x189 ×2）、RAM-B（74x240） | 0 |
| 本体 | `acc` A レジスタ | core | ACC（74x374）、LED-A（74x240） | 8 |
| 本体 | `bsel` B 入力選択 | core | BSEL-L / BSEL-H（74x157 ×2）、LED-B（74x244） | 8 |
| 本体 | `rsel` 結果選択と 0 検出 | core | RSEL-L / RSEL-H（74x257 ×2）、ZDET（74x521）、LED-R（74x760） | 8 |
| 本体 | `ctrl` 制御 | core | IDEC（74x154）、CSEL（74x151）、FLAGS（74x74）、COND（74x151）、GLUE（74x00/74x11/74x30/74x32 ×6）、A-VALID（74x74）、LED-CTL（74x241）、LED-FLG（74x05） | 13 |
| 本体 | `pc` プログラムカウンタ | core | PC-L / PC-H（74x161 ×2）、PC-B（74x573） | 0 |
| 本体 | `clk` クロックと位相 | core | OSC（74x124）、DIV（74x393）、DEB（74x132）、RUNSYNC（74x109）、PHASE（74x74）、PH-HOLD（74x157）、PHDEC（74x139）、LED-PH（74x05） | 1 |
| 本体 | `pmem` プログラムメモリ | core | PM-A（74x157 ×2）、PM-M（6264 ×2）、PM-B（74x244 ×2）、PM-PWR（MAX691A）、PM-GUARD（74x132/74x32/74x74/74x11 ×4）、LED-PA（74x541）、LED-IR（74x240 ×2） | 24 |
| ローダ基板 | `loader` ローダ | panel | KS-OSC（74x14）、KS-CNT（74x93）、KS-ROW（74x156）、KS-COL（74x153）、KS-DEB（74x221）、LDATA-L / LDATA-H（74x273 ×2）、LBUF-L / LBUF-H（74x245 ×2）、LADDR-L / LADDR-H（74x193 ×2）、LGLUE（74x00/74x10 ×2） | 16 |
| io 基板 | `io` 入出力 | peripheral | PSEL-O / PSEL-I（74x138 ×2）、OUTPORT（74x574）、INPORT（74x244） | 8 |

## LED 一覧

| カード | 表示する信号 | 個数 | 色 | 駆動 | 補足 |
|---|---|---:|---|---|---|
| `acc` | `A0..7` | 8 | 黄 | LED-A（74x240） |  |
| `bsel` | `B0..7` | 8 | 黄 | LED-B（74x244） |  |
| `rsel` | `R0..7` | 8 | 黄 | LED-R（74x760） | 各ビットが L で点灯（非反転 OC） |
| `ctrl` | `M`、`CN_POS`、`SEL_MUL`、`IN`、`WR_n`、`A_LD / C_LD / Z_LD` | 8 | 赤 | LED-CTL（74x241） | CN_POS は CN_n が L で点灯。WR_n は書き込み中に消灯 |
| `ctrl` | `C`、`Z`、`RUN`、`A_VALID`、`PC_EN` | 5 | 緑 | LED-FLG（74x05） | C・Z・実行中・初回の A 更新済み（試作）・停止（PC_EN が L で点灯） |
| `clk` | `Q1 / Q2` | 1 | フルカラー | LED-PH（74x05） | 赤 = Q1、緑 = Q2、青は使わない。T0 消灯・T1 赤・T2 黄（赤 + 緑）・T3 緑（D29） |
| `pmem` | `PA0..7` | 8 | 黄 | LED-PA（74x541） |  |
| `pmem` | `IR0..7`、`IR8..11`、`IR12..15` | 16 | 黄 | LED-IR（74x240） | 実行中は実行中の命令語、停止中は WRITE モードで入力レジスタ、READ モードでメモリの内容 |
| `loader` | `LD0..15` | 16 | 黄 | LDATA-L / LDATA-H（74x273） | 入力レジスタ専用。どのモードでも入力中の値が見える |
| `io` | `OUT0..7` | 8 | 黄 | OUTPORT（74x574） |  |

LED は合計 86 個（フルカラーは 1 個と数える）。

## 基板をまたぐ信号

本体と各基板を結ぶ極数は信号と電源、GND、独立 NC の合計。版 A のローダは 29 + 2 + 32 + 1 = 64 極。

### 本体 ↔ ローダ基板（信号 29 本 + 電源）

| 信号 | 幅 | 向き |
|---|---:|---|
| `PD0..15` | 16 | 双方向 |
| `RUN_SW` | 1 | ローダ基板 から |
| `RUN` | 1 | 本体 から |
| `LA0..7` | 8 | ローダ基板 から |
| `PWE_n` | 1 | ローダ基板 から |
| `LOE_n` | 1 | ローダ基板 から |
| `LBUF_n` | 1 | 本体 から |

### 本体 ↔ io 基板（信号 25 本 + 電源）

| 信号 | 幅 | 向き |
|---|---:|---|
| `IR8..11` | 4 | 本体 から |
| `A0..7` | 8 | 本体 から |
| `R0..7` | 8 | 双方向 |
| `INRD_n` | 1 | 本体 から |
| `OSTB_n` | 1 | 本体 から |
| `EXTC5..7` | 3 | io 基板 から |

### 拡張ポートの端子

D41・D47・D48。2×30、ピン番号順。本体と io J1・J2 に共通。

偶数 28〜44 は GND 直結。[改版時の候補](../J1_PINS.md#j11j12-の予約用途)を駆動しない。

| 奇数 | 信号 | 偶数 | 信号 |
|---:|---|---:|---|
| 1 | `VCC` | 2 | `GND` |
| 3 | `VCC` | 4 | `GND` |
| 5 | `IR8` | 6 | `GND` |
| 7 | `IR9` | 8 | `GND` |
| 9 | `IR10` | 10 | `GND` |
| 11 | `IR11` | 12 | `GND` |
| 13 | `INRD_n` | 14 | `GND` |
| 15 | `OSTB_n` | 16 | `GND` |
| 17 | `A0` | 18 | `GND` |
| 19 | `A1` | 20 | `GND` |
| 21 | `A2` | 22 | `GND` |
| 23 | `A3` | 24 | `GND` |
| 25 | `A4` | 26 | `GND` |
| 27 | `A5` | 28 | `GND` |
| 29 | `A6` | 30 | `GND` |
| 31 | `A7` | 32 | `GND` |
| 33 | `R0` | 34 | `GND` |
| 35 | `R1` | 36 | `GND` |
| 37 | `R2` | 38 | `GND` |
| 39 | `R3` | 40 | `GND` |
| 41 | `R4` | 42 | `GND` |
| 43 | `R5` | 44 | `GND` |
| 45 | `R6` | 46 | `GND` |
| 47 | `R7` | 48 | `GND` |
| 49 | `EXTC5` | 50 | `GND` |
| 51 | `EXTC6` | 52 | `GND` |
| 53 | `EXTC7` | 54 | `GND` |
| 55 | `VCC` | 56 | `GND` |
| 57 | `VCC` | 58 | `GND` |
| 59 | `VCC` | 60 | `GND` |

### ローダ接続口の端子

D40・D49。本体 J12 とローダ J1 は同番。61 は両基板とも未接続。

偶数 28〜44 は GND 直結。[改版時の候補](../J1_PINS.md#j11j12-の予約用途)を駆動しない。

| 奇数 | 信号 | 偶数 | 信号 |
|---:|---|---:|---|
| 1 | `VCC` | 2 | `GND` |
| 3 | `LA0` | 4 | `GND` |
| 5 | `LA1` | 6 | `GND` |
| 7 | `LA2` | 8 | `GND` |
| 9 | `LA3` | 10 | `GND` |
| 11 | `LA4` | 12 | `GND` |
| 13 | `LA5` | 14 | `GND` |
| 15 | `LA6` | 16 | `GND` |
| 17 | `LA7` | 18 | `GND` |
| 19 | `LOE_n` | 20 | `GND` |
| 21 | `PWE_n` | 22 | `GND` |
| 23 | `LBUF_n` | 24 | `GND` |
| 25 | `PD0` | 26 | `GND` |
| 27 | `PD1` | 28 | `GND` |
| 29 | `PD2` | 30 | `GND` |
| 31 | `PD3` | 32 | `GND` |
| 33 | `PD4` | 34 | `GND` |
| 35 | `PD5` | 36 | `GND` |
| 37 | `PD6` | 38 | `GND` |
| 39 | `PD7` | 40 | `GND` |
| 41 | `PD8` | 42 | `GND` |
| 43 | `PD9` | 44 | `GND` |
| 45 | `PD10` | 46 | `GND` |
| 47 | `PD11` | 48 | `GND` |
| 49 | `PD12` | 50 | `GND` |
| 51 | `PD13` | 52 | `GND` |
| 53 | `PD14` | 54 | `GND` |
| 55 | `PD15` | 56 | `GND` |
| 57 | `RUN_SW` | 58 | `GND` |
| 59 | `RUN` | 60 | `GND` |
| 61 | `NC` | 62 | `GND` |
| 63 | `VCC` | 64 | `GND` |

### 本体操作部の端子

D49。本体 J13 と操作部 J1 は同番。本体内の低圧操作部専用。

| 奇数 | 信号 | 偶数 | 信号 |
|---:|---|---:|---|
| 1 | `VCC` | 2 | `GND` |
| 3 | `MAN` | 4 | `GND` |
| 5 | `STEP_SW` | 6 | `GND` |
| 7 | `RESET_SW` | 8 | `GND` |
| 9 | `FREQ` | 10 | `GND` |

## 信号辞書

| 信号 | 幅 | 極性 | 駆動元 | 受け先 | 区分 | 確定期限 | 内容 |
|---|---:|---|---|---|---|---|---|
| `PC0..7` | 8 | 正 | PC-L / PC-H | PM-A | カード間 | T3 の終わりに変わる | 実行中の番地 |
| `PA0..7` | 8 | 正 | PM-A | PM-M | カード内 | 実行時は T1 前に PD の読出し時間を確保 | プログラムメモリの番地（実行中は PC、停止中はローダの番地） |
| `PD0..15` | 16 | 正・3 ステート | PM-M、LBUF-L / LBUF-H | PM-B、PM-M | カード間 | 実行時は T1 前に OP と FN の伝搬時間を確保 | プログラムメモリのデータ線。読み出しは PM-M、書き込みは LBUF が駆動 |
| `IR0..7` | 8 | 正 | PM-B | BSEL-L / BSEL-H、RAM-L / RAM-H（IR0..3 番地）、PC-B（IR0..3 飛び先）、PC-L / PC-H（IR4..7 飛び先） | カード間 | T2 の初め | 命令語の OPERAND |
| `IR8..11` | 4 | 正 | PM-B | ALU-L / ALU-H（IR8..11 = S0..S3）、COND（IR8..10）、GLUE（IR11）、PSEL-O / PSEL-I | カード間 | IN は T1 前、その他は T2 の初めまで | 命令語の FN。ALU の機能選択、分岐条件、ポート番号 |
| `IR12..15` | 4 | 正 | PM-B | IDEC、CSEL（IR13..15）、BSEL-L / BSEL-H（IR12） | カード間 | T1 前に IN 判定と RSEL 切替を完了できる時点 | 命令語の OP |
| `A0..7` | 8 | 正 | ACC | ALU-L / ALU-H、MUL-H（A0..3）、MUL-L（A0..3）、RAM-L / RAM-H（A0..7 書き込みデータ）、OUTPORT | カード間 | T3 の終わりに変わる | A レジスタ |
| `RQ0..7_n` | 8 | 負（下位はオープンコレクタ、上位は 3 ステート） | RAM-L / RAM-H | RAM-B | カード内 | T3 の終わり | RAM の出力（記憶内容の反転）。プルアップつき |
| `DO0..7` | 8 | 正 | RAM-B | BSEL-L / BSEL-H | カード間 | T3 の終わり | RAM[IR0..3] の内容 |
| `B0..7` | 8 | 正 | BSEL-L / BSEL-H | ALU-L / ALU-H、MUL-H（B0..3）、MUL-L（B0..3） | カード間 | T3 の終わり | 演算の右辺 |
| `F0..7` | 8 | 正 | ALU-L / ALU-H | RSEL-L / RSEL-H | カード間 | T3 の終わり | ALU の結果 |
| `P0..7` | 8 | 正・プルアップつき | MUL-H、MUL-L | RSEL-L / RSEL-H | カード間 | T3 の終わり | A0..3 × B0..3（上位 4bit は MUL-H、下位 4bit は MUL-L） |
| `R0..7` | 8 | 正・3 ステート | RSEL-L / RSEL-H、INPORT | ACC、ZDET | カード間 | T3 終端。ACC 書込時は U1 の ACK↑ 10 ns 前までに確定、ACK↑ まで保持 | A へ書き戻す値。IN のときは入力ポートが駆動。どこも駆動しないときはrsel の 2.2 kΩ プルアップで FF。ACC の条件は acc 設計資料 6 章。ZDET 経由の期限は別途評価 |
| `P_n / G_n` | 2 | 負 | ALU-L / ALU-H | CLA | カード内 | T3 の終わり | 下位スライスの桁上げ伝搬・生成 |
| `CNH_n` | 1 | 負 | CLA | ALU-L / ALU-H | カード内 | T3 の終わり | 上位スライスへの桁上げ（CLA の Cn+x） |
| `Y0_n..Y15_n` | 16 | 負 | IDEC | GLUE | カード内 | Y14_n は T1 前に IN 判定と RSEL 切替、他は T2 の初めまで | OP = k のとき Yk_n だけ L |
| `Q1 / Q2` | 2 | 正 | PHASE | PHDEC、PH-HOLD（Q1）、LED-PH | カード内 | — | 位相カウンタ。T0 = 00、T1 = 10、T2 = 11、T3 = 01。PH-HOLD は反転出力 Q2_n と Q1 から次の位相を作る。LED-PH が位相 LED の赤（Q1）と緑（Q2）を点ける |
| `Q2_n` | 1 | 負 | PHASE | PH-HOLD | カード内 | CK4 の立ち上がり前 | Q2 の反転出力。次の Q1 の候補 |
| `T0_n / T2_n / T3_n` | 3 | 負 | PHDEC | GLUE、PM-GUARD（T0_n） | カード間 | — | 位相の展開（PHDEC の制御用の片側）。T0_n は入力ポートの読み出し許可、T2_n は書き込み、T3_n は更新に使う。T3_n は PHDEC の 2A にも戻す |
| `M` | 1 | 正（H で論理演算） | GLUE | ALU-L / ALU-H | カード間 | T3 の終わり | 74x181 のモード |
| `CN_n` | 1 | 負（L で桁上げあり） | CSEL | ALU-L / ALU-H、CLA | カード間 | T3 の終わり | ALU の桁上げ入力 |
| `COUT_n` | 1 | 負 | ALU-L / ALU-H | FLAGS | カード間 | T3 の終わり | 桁上げ出力（上位スライスの Cn+4） |
| `ZERO_n` | 1 | 負（L で R = 0） | ZDET | FLAGS | カード間 | T3 の終わり | 結果が 0 |
| `C` | 1 | 正 | FLAGS | COND | カード内 | T3 の終わりに変わる | C フラグ |
| `C_n` | 1 | 負 | FLAGS | COND、CSEL | カード内 | T3 の終わりに変わる | C フラグの反転（フリップフロップの Q） |
| `Z` | 1 | 正 | FLAGS | COND | カード内 | T3 の終わりに変わる | Z フラグ |
| `Z_n` | 1 | 負 | FLAGS | COND | カード内 | T3 の終わりに変わる | Z フラグの反転（フリップフロップの Q） |
| `A_LD / C_LD / Z_LD` | 3 | 正 | GLUE | GLUE | カード内 | T3 の終わり | A・C・Z を更新する命令か（4 章の論理式）。LED にも出す |
| `SEL_MUL` | 1 | 正 | GLUE | RSEL-L / RSEL-H | カード間 | T3 の終わり | H で P、L で F を選ぶ |
| `IN` | 1 | 正 | GLUE | RSEL-L / RSEL-H | カード間 | T1 前に RSEL 切替を完了し T3 終端まで保持 | IN 命令。RSEL の出力を切る（組み合わせ回路で、命令が変わるとすぐ追従する） |
| `INRD_n` | 1 | 負 | GLUE | PSEL-O / PSEL-I | カード間 | IN の T1〜T3 だけ L | NAND(IN, T0_n)。T0_n は T0 で L。選択された入力ポートだけが INRD_n = L の間 R バスを駆動する。T3 終端の解放と ACK の到着差はシステム設計 10 章 13 項で扱う |
| `WR_n` | 1 | 負 | GLUE | RAM-L / RAM-H | カード間 | T2 だけ L | RAM 書き込みストローブ |
| `OSTB_n` | 1 | 負 | GLUE | PSEL-O / PSEL-I | カード間 | T2 だけ L | 出力ストローブ |
| `ACK` | 1 | 立ち上がりで取り込み | GLUE | ACC、A-VALID | カード間 | T3 の終わり | A の更新ストローブ |
| `CCK / ZCK` | 2 | 立ち上がりで取り込み | GLUE | FLAGS | カード内 | T3 の終わり | C・Z の更新ストローブ |
| `PCK` | 1 | 立ち上がりで取り込み | GLUE | PC-B | カード間 | T3 の終わり | PC の更新ストローブ |
| `PC_EN` | 1 | 正 | GLUE | PC-B | カード間 | T3 の終わり | L で計数を止める（HLT）。LED は L で点灯 |
| `PC_LD_n` | 1 | 負 | COND | PC-B | カード間 | T3 の終わり | L で飛び先をロード |
| `D0..3` | 4 | 正 | PC-B | PC-L / PC-H | カード内 | T3 の終わり | IR0..3 を下位へ |
| `CK_I` | 1 | 立ち上がりで取り込み | PC-B | PC-L / PC-H | カード内 | T3 の終わり | PCK を両段へ |
| `CLR_I_n` | 1 | 負 | PC-B | PC-L / PC-H | カード内 | 非同期。解除は CK_I↑ より前 | 非同期クリア |
| `LD_I_n` | 1 | 負 | PC-B | PC-L / PC-H | カード内 | T3 の終わり | 同期ロード |
| `EN_I` | 1 | 正 | PC-B | PC-L / PC-H | カード内 | T3 の終わり | 両段の ENP。上位 ENT は下位の RCO |
| `EXTC5..7` | 3 | 正 | 外部条件（予約。未接続時は偽） | COND | カード間 | T3 の終わり | JP の FN = 5〜7 用の外部条件（予約。D32）。プルダウンは本体（ctrl カードの COND の入力）に置き、io 基板が無いときも L で分岐しない |
| `CSWIN` | 3 | — | AUTO/MANUAL・STEP・RESET と速度のボリューム | DEB（MAN / STEP_SW）、OSC（FREQ）、LED-PH（MAN） | カード間 | — | MAN は開放で手動、GND で自動。STEP_SW は押下で VCC。FREQ は速度電圧 |
| `RESET_SW` | 1 | 正 | AUTO/MANUAL・STEP・RESET と速度のボリューム、PM-PWR | DEB | カード間 | — | 手動接点で VCC、または電源監視中は D26 から H。clk で整形 |
| `OSC_OUT` | 1 | — | OSC | DIV | カード内 | — | 原発振 |
| `DIV_OUT` | 1 | — | DIV | LED-PH | カード内 | — | ジャンパで選んだ分周出力 |
| `DIV_I / AUTO` | 2 | 反転 | LED-PH | DEB | カード内 | — | DIV_OUT と MAN を反転。OC のプルアップで HC 入力の H を確保 |
| `CK4` | 1 | 立ち上がりで位相が進む | DEB | PHASE、RUNSYNC | カード内 | — | AUTO は DIV_OUT の下降、MANUAL は STEP 押下で 1 位相。停止中の最初の縁は RUN の取込のみ |
| `RUN_SW` | 1 | 正 | スイッチ（RUN/STOP・WRITE/READ） | PH-HOLD | カード間 | — | ローダからの実行要求。装着時は READ 整定まで L を保つ |
| `RUN` | 1 | 正 | RUNSYNC | PHDEC、PM-A、LGLUE、KS-OSC、KS-DEB、LED-FLG、PM-GUARD | カード間 | — | H で実行、L でローダ番地を選択。L 単独は操作許可にならない。停止 T0 と電源・保護条件も必要 |
| `EN` | 1 | 正 | PHDEC | PH-HOLD | カード内 | CK4 の立ち上がり前 | 停止中または T3 で H。PHDEC の 2Y3 が T3_n と RUN の NAND |
| `D1 / D2` | 2 | 各線は説明参照 | PH-HOLD | PHASE | カード内 | CK4 の立ち上がり前 | EN=L で Q2_n と Q1、H で 00。T3 の次も停止中も T0 |
| `J / K_n` | 2 | 各線は説明参照 | PH-HOLD | RUNSYNC | カード内 | CK4 の立ち上がり前 | EN=L で 0 と 1（保持）、H で両方に RUN_SW を渡す |
| `RST_n` | 1 | 負 | DEB | PC-B、FLAGS、PHASE、RUNSYNC、A-VALID、PM-GUARD | カード間 | — | リセット。PC = C = Z = 0、A VALID 消灯、T0、停止。ローダ装着時は解除・READ 確認後の最初の CK4↑ で RUN_SW を取り込む（D34） |
| `PH_R_n / PH_G_n` | 2 | 負 | LED-PH | clk 上の位相表示 LED（共通陽極） | カード内 | — | 位相 LED の抵抗を介した吸込み。PH_R_n = NOT Q1、PH_G_n = NOT Q2。T0 消灯、T1 赤、T2 黄（赤 + 緑）、T3 緑 |
| `KROW0..3_n` | 4 | 負・オープンコレクタ | KS-ROW | 16 進キー（4 × 4 行列） | カード間 | — | 走査中の行だけ L |
| `KCOL0..3_n` | 4 | 負・プルアップつき | 16 進キー（4 × 4 行列） | KS-COL | カード間 | — | 押されたキーの列が L |
| `KSCLK` | 1 | — | KS-OSC | KS-CNT、KS-DEB | カード内 | — | 走査のクロック |
| `KD0..3` | 4 | 正 | KS-CNT | KS-ROW（KD2..3 行）、KS-COL（KD0..1 列）、LDATA-L / LDATA-H | カード内 | — | 走査位置。キーが見つかって止まるとキーの値になる |
| `KHIT_n` | 1 | 負 | KS-COL | KS-CNT、KS-DEB | カード内 | — | 走査中のキーが押されている |
| `KSTB` | 1 | 立ち上がりで取り込み | KS-DEB | LDATA-L / LDATA-H | カード内 | — | キー 1 回につき 1 パルス。入力レジスタを 4bit 桁送りする |
| `FKEY` | 4 | 負 | 機能キー（AS・WI・RI・RD） | KS-OSC | カード間 | — | 機能キーの接点（AS・WI・RI・RD） |
| `AS_n / UP / DN` | 3 | — | KS-OSC | LADDR-L / LADDR-H | カード内 | — | 番地設定（入力レジスタの下位 8bit をロード）、送り、戻し |
| `WI_n` | 1 | 負 | KS-OSC | LGLUE | カード内 | — | 書き込みキーを押している間 L |
| `LD0..15` | 16 | 正 | LDATA-L / LDATA-H | LBUF-L / LBUF-H、LADDR-L / LADDR-H（LD0..7 番地設定の値） | カード内 | — | 入力レジスタの内容 |
| `LA0..7` | 8 | 正 | LADDR-L / LADDR-H | PM-A | カード間 | — | ローダの番地 |
| `WRITE` | 1 | 正 | スイッチ（RUN/STOP・WRITE/READ） | LGLUE | カード内 | — | H で書き込みモード |
| `PWE_n` | 1 | 負 | LGLUE | PM-GUARD | カード間 | — | ローダからの書込要求。SRAM の WE_n は PM-GUARD が生成 |
| `LOE_n` | 1 | 負 | LGLUE | PM-GUARD | カード間 | — | ローダからの PD 駆動要求。LBUF は PM-GUARD が解放を待って許可する |
| `OSTB8_n` | 1 | 負 | PSEL-O / PSEL-I | OUTPORT | カード内 | T2 だけ L | ポート 8 の書き込み（OSTB_n と IR8..11 = 8）。H に戻る縁で A を取り込む |
| `IEN8_n` | 1 | 負 | PSEL-O / PSEL-I | INPORT | カード内 | IN 8 の T1〜T3 だけ L | ポート 8 の読み出し（INRD_n と IR8..11 = 8）。L の間 R バスを駆動する |
| `INSW0..7` | 8 | 正・プルアップつき | 入力スイッチ 8 個 | INPORT | カード間 | — | 入力スイッチ |
| `OUT0..7` | 8 | 正 | OUTPORT | 出力ポートの LED と端子 | カード間 | — | 出力ポート 8 の値 |
| `G_n` | 1 | 負 | GLUE | COND | カード内 | T3 終端の PC 取り込み前 | OP=F かつ IR11=L のときだけ分岐条件を許可 |
| `CN_POS` | 1 | 正 | CSEL | LED-CTL | カード内 | — | CN_n の反転。表示専用 |
| `A_VALID` | 1 | 正 | A-VALID | LED-FLG | カード内 | — | RST_n=L で消灯し、最初の ACK↑ で点灯。A の出力は遮断しない |
| `LBUF_n` | 1 | 負 | PM-GUARD | LBUF-L / LBUF-H | カード間 | — | 停止 T0 に限り SRAM の PD 解放を待ってローダの駆動を許可する |
| `CE2` | 1 | 正 | PM-PWR | PM-M、PM-GUARD | カード内 | — | 復帰待ち完了。L で保持 |
| `CE_n` | 1 | 負 | PM-PWR | PM-M | カード内 | — | 保持中は H に固定 |
| `PWR_OK` | 1 | 正 | PM-PWR | PM-GUARD | カード内 | — | 主電源の早期低下時に L |
| `WE_n` | 1 | 負 | PM-GUARD | PM-M | カード内 | — | 停止中 T0、ローダ許可、保護解除、書込要求が揃うと L |
| `OE_n` | 1 | 負 | PM-GUARD | PM-M | カード内 | — | ローダの解放を待って SRAM を許可する |

## 検査結果

- 警告なし
