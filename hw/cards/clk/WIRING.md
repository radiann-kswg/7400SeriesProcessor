# clk 配線表

> `scripts/gen_card.py` による生成物。手で編集せず `card.json` を直して再生成する。

- 名称: 手動・自動クロック、4 位相と停止保持
- 実装する役割: CLK, CLKDIV, STEP, RUNSYNC, PHASE, PHHOLD, PHDEC
- 状態: draft
- 回路図: [`clk.kicad_sch`](clk.kicad_sch) / [`svg/clk.svg`](svg/clk.svg)

- 補足: U1〜8 は DIP ソケット。動作中に SW1・JP1 を切り替えない。
- 補足: JP1 は 2×4。1–2、3–4、5–6、7–8 のいずれか 1 組だけ短絡。
- 補足: D1 は共通陽極型を想定した機能端子。実品の足順は選定後に照合。

## U1 — 74x124（SN74S124N）

- 役割: OSC　1 系統目だけ使用
- pinspec: `hw/pinspec/74x124.json`（SDLS201A / 照合日 2026-12-17 / 読み取り信頼度 90%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 2FC | input | `RANGE` |
| 2 | 1FC | input | `FREQ` |
| 3 | 1RNG | input | `RANGE` |
| 4 | 1CX1 | passive | `CX1` |
| 5 | 1CX2 | passive | `CX2` |
| 6 | 1EN（L アクティブ） | input | `GND` |
| 7 | 1Y | output | `OSC_OUT` |
| 8 | GND_OSC | ground | `GND` |
| 9 | GND | ground | `GND` |
| 10 | 2Y | output | （未接続: 2EN=H で出力を無効化） |
| 11 | 2EN（L アクティブ） | input | `VCC` |
| 12 | 2CX1 | passive | （未接続: 第 2 発振器は未使用。外付け容量なし） |
| 13 | 2CX2 | passive | （未接続: 同左。第 2 発振器は未使用） |
| 14 | 2RNG | input | `RANGE` |
| 15 | VCC_OSC | power | `VCC` |
| 16 | VCC | power | `VCC` |

## U2 — 74x393（SN74LS393N）

- 役割: DIV　下位 QD で後段を計数
- pinspec: `hw/pinspec/74x393.json`（SDLS107 / 照合日 2026-12-17 / 読み取り信頼度 90%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `OSC_OUT` |
| 2 | 1CLR | input | `GND` |
| 3 | 1QA | output | `DIV2` |
| 4 | 1QB | output | （未接続: 4 分周は使わない） |
| 5 | 1QC | output | （未接続: 8 分周は使わない） |
| 6 | 1QD | output | `DIV16` |
| 7 | GND | ground | `GND` |
| 8 | 2QD | output | `DIV256` |
| 9 | 2QC | output | （未接続: 128 分周は使わない） |
| 10 | 2QB | output | `DIV64` |
| 11 | 2QA | output | （未接続: 32 分周は使わない） |
| 12 | 2CLR | input | `GND` |
| 13 | 2A | input | `DIV16` |
| 14 | VCC | power | `VCC` |

## U3 — 74x132（SN74HC132N）

- 役割: DEB　リセットと 2 経路の NAND 選択
- pinspec: `hw/pinspec/74x132.json`（SCLS034H / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `RST_I` |
| 2 | 1B | input | `VCC` |
| 3 | 1Y | output | `RST_n` |
| 4 | 2A | input | `MAN` |
| 5 | 2B | input | `STEP_I` |
| 6 | 2Y | output | `M_n` |
| 7 | GND | ground | `GND` |
| 8 | 3Y | output | `A_n` |
| 9 | 3A | input | `AUTO` |
| 10 | 3B | input | `DIV_I` |
| 11 | 4Y | output | `CK4` |
| 12 | 4A | input | `M_n` |
| 13 | 4B | input | `A_n` |
| 14 | VCC | power | `VCC` |

## U4 — 74x109（SN74F109N）

- 役割: RUNSYNC　命令境界の取り込み
- pinspec: `hw/pinspec/74x109.json`（SDFS047A / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1CLR（L アクティブ） | input | `RST_n` |
| 2 | 1J | input | `J` |
| 3 | 1K（L アクティブ） | input | `K_n` |
| 4 | 1CLK | input | `CK4` |
| 5 | 1PRE（L アクティブ） | input | `VCC` |
| 6 | 1Q | output | `RUN` |
| 7 | 1QN（L アクティブ） | output | （未接続: 反転出力は使わない） |
| 8 | GND | ground | `GND` |
| 9 | 2QN（L アクティブ） | output | （未接続: 第 2 FF は保持に固定） |
| 10 | 2Q | output | （未接続: 第 2 FF は保持に固定） |
| 11 | 2PRE（L アクティブ） | input | `VCC` |
| 12 | 2CLK | input | `GND` |
| 13 | 2K（L アクティブ） | input | `VCC` |
| 14 | 2J | input | `GND` |
| 15 | 2CLR（L アクティブ） | input | `VCC` |
| 16 | VCC | power | `VCC` |

## U5 — 74x74（SN74ALS74AN）

- 役割: PHASE　2 bit ジョンソンカウンタ
- pinspec: `hw/pinspec/74x74.json`（SDAS143C / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1CLR（L アクティブ） | input | `RST_n` |
| 2 | 1D | input | `D1` |
| 3 | 1CLK | input | `CK4` |
| 4 | 1PRE（L アクティブ） | input | `VCC` |
| 5 | 1Q | output | `Q1` |
| 6 | 1QN（L アクティブ） | output | （未接続: 帰還で使う反転は Q2 のみ） |
| 7 | GND | ground | `GND` |
| 8 | 2QN（L アクティブ） | output | `Q2_n` |
| 9 | 2Q | output | `Q2` |
| 10 | 2PRE（L アクティブ） | input | `VCC` |
| 11 | 2CLK | input | `CK4` |
| 12 | 2D | input | `D2` |
| 13 | 2CLR（L アクティブ） | input | `RST_n` |
| 14 | VCC | power | `VCC` |

## U6 — 74x157（SN74F157AN）

- 役割: PH-HOLD　D 2 本と J・K_n を同時選択
- pinspec: `hw/pinspec/74x157.json`（D2932 / SDFS053A / 照合日 2026-12-17 / 読み取り信頼度 90%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | SEL | input | `EN` |
| 2 | 1A | input | `Q2_n` |
| 3 | 1B | input | `GND` |
| 4 | 1Y | output | `D1` |
| 5 | 2A | input | `Q1` |
| 6 | 2B | input | `GND` |
| 7 | 2Y | output | `D2` |
| 8 | GND | ground | `GND` |
| 9 | 3Y | output | `J` |
| 10 | 3B | input | `RUN_SW` |
| 11 | 3A | input | `GND` |
| 12 | 4Y | output | `K_n` |
| 13 | 4B | input | `RUN_SW` |
| 14 | 4A | input | `VCC` |
| 15 | G（L アクティブ） | input | `GND` |
| 16 | VCC | power | `VCC` |

## U7 — 74x139（SN74LS139AN）

- 役割: PHDEC　位相と EN の生成
- pinspec: `hw/pinspec/74x139.json`（SDLS013A / 照合日 2026-12-17 / 読み取り信頼度 90%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1G（L アクティブ） | input | `GND` |
| 2 | 1A | input | `Q1` |
| 3 | 1B | input | `Q2` |
| 4 | 1Y0（L アクティブ） | output | `T0_n` |
| 5 | 1Y1（L アクティブ） | output | （未接続: T1 を使う制御なし） |
| 6 | 1Y2（L アクティブ） | output | `T3_n` |
| 7 | 1Y3（L アクティブ） | output | `T2_n` |
| 8 | GND | ground | `GND` |
| 9 | 2Y3（L アクティブ） | output | `EN` |
| 10 | 2Y2（L アクティブ） | output | （未接続: EN は 2Y3 のみ使用） |
| 11 | 2Y1（L アクティブ） | output | （未接続: EN は 2Y3 のみ使用） |
| 12 | 2Y0（L アクティブ） | output | （未接続: EN は 2Y3 のみ使用） |
| 13 | 2B | input | `RUN` |
| 14 | 2A | input | `T3_n` |
| 15 | 2G（L アクティブ） | input | `GND` |
| 16 | VCC | power | `VCC` |

## U8 — 74x05（SN74ALS05AN）

- 役割: LED-PH　赤・緑と分周出力、モードの反転
- pinspec: `hw/pinspec/74x05.json`（SDAS190A / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `Q1` |
| 2 | 1Y | open_collector | `PH_R_n` |
| 3 | 2A | input | `Q2` |
| 4 | 2Y | open_collector | `PH_G_n` |
| 5 | 3A | input | `DIV_OUT` |
| 6 | 3Y | open_collector | `DIV_I` |
| 7 | GND | ground | `GND` |
| 8 | 4Y | open_collector | `AUTO` |
| 9 | 4A | input | `MAN` |
| 10 | 5Y | open_collector | （未接続: 第 5 ゲートは未使用、入力 L） |
| 11 | 5A | input | `GND` |
| 12 | 6Y | open_collector | （未接続: 第 6 ゲートは未使用、入力 L） |
| 13 | 6A | input | `GND` |
| 14 | VCC | power | `VCC` |

## 受動部品

| 参照名 | 種類 | 値 | 1 番 | 2 番 | 役割 |
|---|---|---|---|---|---|
| C1 | C | 0.1u | `VCC` | `GND` | U1 のパスコン |
| C2 | C | 0.1u | `VCC` | `GND` | U2 のパスコン |
| C3 | C | 0.1u | `VCC` | `GND` | U3 のパスコン |
| C4 | C | 0.1u | `VCC` | `GND` | U4 のパスコン |
| C5 | C | 0.1u | `VCC` | `GND` | U5 のパスコン |
| C6 | C | 0.1u | `VCC` | `GND` | U6 のパスコン |
| C7 | C | 0.1u | `VCC` | `GND` | U7 のパスコン |
| C8 | C | 0.1u | `VCC` | `GND` | U8 のパスコン |
| C9 | CP | 47u/16V | `VCC` | `GND` | 電源入口 |
| C10 | C | 0.1u | `VCC` | `GND` | U1 発振部の電源 |
| C11 | C | 1.8n | `CX1` | `CX2` | 高速域の容量 |
| C12 | C | 100n | `CX_L` | `CX2` | 低速域の追加容量 |
| C13 | C | 1u | `STEP_RC` | `GND` | STEP 用 |
| C14 | C | 1u | `RST_RC` | `VCC` | RESET 用、無極性 |
| C15 | C | 100n | `RANGE` | `GND` | 範囲基準の平滑 |
| SW1 | SW | SLOW | `CX1` | `CX_L` | 閉じると C12 を並列にする |
| R1 | R | 1k | `VCC` | `RANGE` | 範囲基準 上 |
| R2 | R | 680 | `RANGE` | `GND` | 範囲基準 下 |
| R3 | R | 10k | `VCC` | `FREQ` | つまみ開放時の上側 |
| R4 | R | 10k | `FREQ` | `GND` | つまみ開放時の下側 |
| R5 | R | 10k | `VCC` | `DIV_OUT` | JP1 開放時に入力を固定 |
| R6 | R | 1.5k | `VCC` | `DIV_I` | 分周出力をレベル変換 |
| R7 | R | 10k | `VCC` | `MAN` | 手動を既定とする |
| R8 | R | 2.2k | `VCC` | `AUTO` | モード反転の負荷 |
| R9 | R | 1k | `STEP_SW` | `STEP_RC` | STEP 接点の電流制限 |
| R10 | R | 47k | `STEP_RC` | `GND` | STEP 放電 |
| R11 | R | 1k | `RESET_SW` | `RST_RC` | RESET 接点の電流制限 |
| R12 | R | 47k | `RST_RC` | `GND` | RESET 復帰 |
| R13 | R | 2.2k | `RST_RC` | `RST_I` | RESET 入力保護 |
| R14 | R | 270 | `RUN_SW` | `GND` | 未接続で STOP、1/4 W |
| R15 | R | 1.5k | `KR` | `PH_R_n` | 赤電流の制限 |
| R16 | R | 1.5k | `KG` | `PH_G_n` | 緑電流の制限 |
| R17 | R | 10k | `VCC` | `PH_R_n` | 赤の消灯時の漏れ対策 |
| R18 | R | 10k | `VCC` | `PH_G_n` | 緑の消灯時の漏れ対策 |
| R19 | R | 2.2k | `STEP_RC` | `STEP_I` | STEP 入力保護 |

## JP1 — DIV 2x4

分周タップ選択

| 端子 | 機能 | 接続 |
|---:|---|---|
| 1 | 2 | DIV2 |
| 2 | OUT | DIV_OUT |
| 3 | 16 | DIV16 |
| 4 | OUT | DIV_OUT |
| 5 | 64 | DIV64 |
| 6 | OUT | DIV_OUT |
| 7 | 256 | DIV256 |
| 8 | OUT | DIV_OUT |

## D1 — RGB CA

共通陽極。青は不使用

| 端子 | 機能 | 接続 |
|---:|---|---|
| 1 | A | VCC |
| 2 | R | KR |
| 3 | G | KG |
| 4 | B | D29。青の陰極は使わない |

## J1 — カードコネクタ（版 A、22 極。VCC 2 本、GND 10 本）

| 端子 | 信号 |
|---:|---|
| 1 | `VCC` |
| 2 | `GND` |
| 3 | `MAN` |
| 4 | `GND` |
| 5 | `STEP_SW` |
| 6 | `RESET_SW` |
| 7 | `GND` |
| 8 | `FREQ` |
| 9 | `GND` |
| 10 | `RUN_SW` |
| 11 | `GND` |
| 12 | `RUN` |
| 13 | `GND` |
| 14 | `RST_n` |
| 15 | `GND` |
| 16 | `T0_n` |
| 17 | `GND` |
| 18 | `T2_n` |
| 19 | `GND` |
| 20 | `T3_n` |
| 21 | `GND` |
| 22 | `VCC` |

## ネット一覧

| ネット | 用途 | 接続先 |
|---|---|---|
| `AUTO` | MAN反転 | U3.9（3A）、U8.8（4Y）、R8.2（2） |
| `A_n` | 自動側 | U3.8（3Y）、U3.13（4B） |
| `CK4` | 位相CLK | U3.11（4Y）、U4.4（1CLK）、U5.3（1CLK）、U5.11（2CLK） |
| `CX1` | 発振 C 端1 | U1.4（1CX1）、C11.1（1）、SW1.1（1） |
| `CX2` | 発振 C 端2 | U1.5（1CX2）、C11.2（2）、C12.2（2） |
| `CX_L` | 追加容量 | C12.1（1）、SW1.2（2） |
| `D1` | 次の Q1 | U5.2（1D）、U6.4（1Y） |
| `D2` | 次の Q2 | U5.12（2D）、U6.7（2Y） |
| `DIV16` | 16 分周・後段へ | U2.6（1QD）、U2.13（2A）、JP1.3（16） |
| `DIV2` | 2 分周 | U2.3（1QA）、JP1.1（2） |
| `DIV256` | 256 分周 | U2.8（2QD）、JP1.7（256） |
| `DIV64` | 64 分周 | U2.10（2QB）、JP1.5（64） |
| `DIV_I` | 反転分周 | U3.10（3B）、U8.6（3Y）、R6.2（2） |
| `DIV_OUT` | 選択出力 | U8.5（3A）、JP1.2（OUT）、JP1.4（OUT）、JP1.6（OUT）、JP1.8（OUT）、R5.2（2） |
| `EN` | 停止中または T3 で H | U6.1（SEL）、U7.9（2Y3） |
| `FREQ` | 速度電圧 | U1.2（1FC）、R3.2（2）、R4.1（1）、J1（コネクタ） |
| `GND` | グラウンド | U1.6（1EN）、U1.8（GND_OSC）、U1.9（GND）、U2.2（1CLR）、U2.7（GND）、U2.12（2CLR）、U3.7（GND）、U4.8（GND）、U4.12（2CLK）、U4.14（2J）、U5.7（GND）、U6.3（1B）、U6.6（2B）、U6.8（GND）、U6.11（3A）、U6.15（G）、U7.1（1G）、U7.8（GND）、U7.15（2G）、U8.7（GND）、U8.11（5A）、U8.13（6A）、C1.2（2）、C2.2（2）、C3.2（2）、C4.2（2）、C5.2（2）、C6.2（2）、C7.2（2）、C8.2（2）、C9.2（-）、C10.2（2）、C13.2（2）、C15.2（2）、R2.2（2）、R4.2（2）、R10.2（2）、R12.2（2）、R14.2（2）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ） |
| `J` | RUNのJ | U4.2（1J）、U6.9（3Y） |
| `KG` | 緑の陰極 | R16.1（1）、D1.3（G） |
| `KR` | 赤の陰極 | R15.1（1）、D1.2（R） |
| `K_n` | RUNの反転K | U4.3（1K）、U6.12（4Y） |
| `MAN` | 開放で手動、GND で自動 | U3.4（2A）、U8.9（4A）、R7.2（2）、J1（コネクタ） |
| `M_n` | 手動側 | U3.6（2Y）、U3.12（4A） |
| `OSC_OUT` | 原発振 | U1.7（1Y）、U2.1（1A） |
| `PH_G_n` | 緑の吸込み | U8.4（2Y）、R16.2（2）、R18.2（2） |
| `PH_R_n` | 赤の吸込み | U8.2（1Y）、R15.2（2）、R17.2（2） |
| `Q1` | 赤の位相 | U5.5（1Q）、U6.5（2A）、U7.2（1A）、U8.1（1A） |
| `Q2` | 緑の位相 | U5.9（2Q）、U7.3（1B）、U8.3（2A） |
| `Q2_n` | Q2反転 | U5.8（2QN）、U6.2（1A） |
| `RANGE` | 範囲基準 | U1.1（2FC）、U1.3（1RNG）、U1.14（2RNG）、C15.1（1）、R1.2（2）、R2.1（1） |
| `RESET_SW` | 押すと VCC | R11.1（1）、J1（コネクタ） |
| `RST_I` | 保護後 | U3.1（1A）、R13.2（2） |
| `RST_RC` | RESET 平滑後 | C14.1（1）、R11.2（2）、R12.1（1）、R13.1（1） |
| `RST_n` | 非同期クリア | U3.3（1Y）、U4.1（1CLR）、U5.1（1CLR）、U5.13（2CLR）、J1（コネクタ） |
| `RUN` | 実行中 H | U4.6（1Q）、U7.13（2B）、J1（コネクタ） |
| `RUN_SW` | ローダの実行要求 | U6.10（3B）、U6.13（4B）、R14.1（1）、J1（コネクタ） |
| `STEP_I` | 保護後 | U3.5（2B）、R19.2（2） |
| `STEP_RC` | STEP 平滑後 | C13.1（1）、R9.2（2）、R10.1（1）、R19.1（1） |
| `STEP_SW` | 押すと VCC | R9.1（1）、J1（コネクタ） |
| `T0_n` | T0 で L | U7.4（1Y0）、J1（コネクタ） |
| `T2_n` | T2 で L | U7.7（1Y3）、J1（コネクタ） |
| `T3_n` | T3 で L | U7.6（1Y2）、U7.14（2A）、J1（コネクタ） |
| `VCC` | 5 V 電源 | U1.11（2EN）、U1.15（VCC_OSC）、U1.16（VCC）、U2.14（VCC）、U3.2（1B）、U3.14（VCC）、U4.5（1PRE）、U4.11（2PRE）、U4.13（2K）、U4.15（2CLR）、U4.16（VCC）、U5.4（1PRE）、U5.10（2PRE）、U5.14（VCC）、U6.14（4A）、U6.16（VCC）、U7.16（VCC）、U8.14（VCC）、C1.1（1）、C2.1（1）、C3.1（1）、C4.1（1）、C5.1（1）、C6.1（1）、C7.1（1）、C8.1（1）、C9.1（+）、C10.1（1）、C14.2（2）、R1.1（1）、R3.1（1）、R5.1（1）、R6.1（1）、R7.1（1）、R8.1（1）、R17.1（1）、R18.1（1）、D1.1（A）、J1（コネクタ）、J1（コネクタ） |

## 検査結果

- 警告なし
