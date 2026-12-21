# rsel 配線表

> `scripts/gen_card.py` による生成物。手で編集せず `card.json` を直して再生成する。

- 名称: 結果選択、R バスの解放とゼロ検出
- 実装する役割: RSEL, ZDET
- 状態: reviewed
- 回路図: [`rsel.kicad_sch`](rsel.kicad_sch) / [`svg/rsel.svg`](svg/rsel.svg)

- 補足: DIP ソケット。IN=H で両 257 が解放。黄 LED は 0 で点灯。
- 補足: RN1 は R バス用。RN2 は LED の電流制限、RN3 は消灯時の漏れ対策。

## U1 — 74x257（SN74ALS257AN）

- 役割: RSEL-L　下位 4 bit
- pinspec: `hw/pinspec/74x257.json`（SDAS124C / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | SEL | input | `SEL_MUL` |
| 2 | 1A | input | `F0` |
| 3 | 1B | input | `P0` |
| 4 | 1Y | tri_state | `R0` |
| 5 | 2A | input | `F1` |
| 6 | 2B | input | `P1` |
| 7 | 2Y | tri_state | `R1` |
| 8 | GND | ground | `GND` |
| 9 | 3Y | tri_state | `R2` |
| 10 | 3B | input | `P2` |
| 11 | 3A | input | `F2` |
| 12 | 4Y | tri_state | `R3` |
| 13 | 4B | input | `P3` |
| 14 | 4A | input | `F3` |
| 15 | OE（L アクティブ） | input | `IN` |
| 16 | VCC | power | `VCC` |

## U2 — 74x257（SN74F257N）

- 役割: RSEL-H　上位 4 bit
- pinspec: `hw/pinspec/74x257.json`（SDFS065A / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | SEL | input | `SEL_MUL` |
| 2 | 1A | input | `F4` |
| 3 | 1B | input | `P4` |
| 4 | 1Y | tri_state | `R4` |
| 5 | 2A | input | `F5` |
| 6 | 2B | input | `P5` |
| 7 | 2Y | tri_state | `R5` |
| 8 | GND | ground | `GND` |
| 9 | 3Y | tri_state | `R6` |
| 10 | 3B | input | `P6` |
| 11 | 3A | input | `F6` |
| 12 | 4Y | tri_state | `R7` |
| 13 | 4B | input | `P7` |
| 14 | 4A | input | `F7` |
| 15 | OE（L アクティブ） | input | `IN` |
| 16 | VCC | power | `VCC` |

## U3 — 74x521（SN74ALS521N）

- 役割: ZDET　R と 00h を比較
- pinspec: `hw/pinspec/74x521.json`（SDAS224B / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | G（L アクティブ） | input | `GND` |
| 2 | P0 | input | `R0` |
| 3 | Q0 | input | `GND` |
| 4 | P1 | input | `R1` |
| 5 | Q1 | input | `GND` |
| 6 | P2 | input | `R2` |
| 7 | Q2 | input | `GND` |
| 8 | P3 | input | `R3` |
| 9 | Q3 | input | `GND` |
| 10 | GND | ground | `GND` |
| 11 | P4 | input | `R4` |
| 12 | Q4 | input | `GND` |
| 13 | P5 | input | `R5` |
| 14 | Q5 | input | `GND` |
| 15 | P6 | input | `R6` |
| 16 | Q6 | input | `GND` |
| 17 | P7 | input | `R7` |
| 18 | Q7 | input | `GND` |
| 19 | EQ（L アクティブ） | output | `ZERO_n` |
| 20 | VCC | power | `VCC` |

## U4 — 74x760（SN74ALS760N）

- 役割: LED-R　非反転、L で吸込み
- pinspec: `hw/pinspec/74x760.json`（SDAS141A / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1OE（L アクティブ） | input | `GND` |
| 2 | 1A1 | input | `R0` |
| 3 | 2Y4 | open_collector | `RK7` |
| 4 | 1A2 | input | `R1` |
| 5 | 2Y3 | open_collector | `RK6` |
| 6 | 1A3 | input | `R2` |
| 7 | 2Y2 | open_collector | `RK5` |
| 8 | 1A4 | input | `R3` |
| 9 | 2Y1 | open_collector | `RK4` |
| 10 | GND | ground | `GND` |
| 11 | 2A1 | input | `R4` |
| 12 | 1Y4 | open_collector | `RK3` |
| 13 | 2A2 | input | `R5` |
| 14 | 1Y3 | open_collector | `RK2` |
| 15 | 2A3 | input | `R6` |
| 16 | 1Y2 | open_collector | `RK1` |
| 17 | 2A4 | input | `R7` |
| 18 | 1Y1 | open_collector | `RK0` |
| 19 | 2OE（L アクティブ） | input | `GND` |
| 20 | VCC | power | `VCC` |

## 受動部品

| 参照名 | 種類 | 値 | 1 番 | 2 番 | 役割 |
|---|---|---|---|---|---|
| C1 | C | 0.1u | `VCC` | `GND` | U1 のパスコン |
| C2 | C | 0.1u | `VCC` | `GND` | U2 のパスコン |
| C3 | C | 0.1u | `VCC` | `GND` | U3 のパスコン |
| C4 | C | 0.1u | `VCC` | `GND` | U4 のパスコン |
| C5 | CP | 47u/16V | `VCC` | `GND` | 電源入口 |
| D1 | LED | Yellow | `RK0` | `RA0` | R0 が L で点灯 |
| D2 | LED | Yellow | `RK1` | `RA1` | R1 が L で点灯 |
| D3 | LED | Yellow | `RK2` | `RA2` | R2 が L で点灯 |
| D4 | LED | Yellow | `RK3` | `RA3` | R3 が L で点灯 |
| D5 | LED | Yellow | `RK4` | `RA4` | R4 が L で点灯 |
| D6 | LED | Yellow | `RK5` | `RA5` | R5 が L で点灯 |
| D7 | LED | Yellow | `RK6` | `RA6` | R6 が L で点灯 |
| D8 | LED | Yellow | `RK7` | `RA7` | R7 が L で点灯 |

## 集合抵抗（共通端子型）

| 参照名 | 値 | 1 番（共通） | 2 番〜（素子） | 役割 |
|---|---|---|---|---|
| RN1 | 2.2kx8 | `VCC` | 2: `R0`、3: `R1`、4: `R2`、5: `R3`、6: `R4`、7: `R5`、8: `R6`、9: `R7` | 無駆動時は FFh |
| RN2 | 1.3kx8 | `VCC` | 2: `RA0`、3: `RA1`、4: `RA2`、5: `RA3`、6: `RA4`、7: `RA5`、8: `RA6`、9: `RA7` | 黄 LED の電流制限 |
| RN3 | 10kx8 | `VCC` | 2: `RK0`、3: `RK1`、4: `RK2`、5: `RK3`、6: `RK4`、7: `RK5`、8: `RK6`、9: `RK7` | 消灯時の漏れ対策 |

## J1 — カードコネクタ（版 A、40 極。VCC 2 本、GND 11 本）

| 端子 | 信号 |
|---:|---|
| 1 | `VCC` |
| 2 | `GND` |
| 3 | `F0` |
| 4 | `F1` |
| 5 | `F2` |
| 6 | `F3` |
| 7 | `GND` |
| 8 | `F4` |
| 9 | `F5` |
| 10 | `F6` |
| 11 | `F7` |
| 12 | `GND` |
| 13 | `SEL_MUL` |
| 14 | `GND` |
| 15 | `P0` |
| 16 | `P1` |
| 17 | `P2` |
| 18 | `P3` |
| 19 | `GND` |
| 20 | `P4` |
| 21 | `P5` |
| 22 | `P6` |
| 23 | `P7` |
| 24 | `GND` |
| 25 | `IN` |
| 26 | `GND` |
| 27 | `R0` |
| 28 | `R1` |
| 29 | `R2` |
| 30 | `R3` |
| 31 | `GND` |
| 32 | `R4` |
| 33 | `R5` |
| 34 | `R6` |
| 35 | `R7` |
| 36 | `GND` |
| 37 | `ZERO_n` |
| 38 | `GND` |
| 39 | `GND` |
| 40 | `VCC` |

## ネット一覧

| ネット | 用途 | 接続先 |
|---|---|---|
| `F0` | ALU の出力 | U1.2（1A）、J1（コネクタ） |
| `F1` | ALU の出力 | U1.5（2A）、J1（コネクタ） |
| `F2` | ALU の出力 | U1.11（3A）、J1（コネクタ） |
| `F3` | ALU の出力 | U1.14（4A）、J1（コネクタ） |
| `F4` | ALU の出力 | U2.2（1A）、J1（コネクタ） |
| `F5` | ALU の出力 | U2.5（2A）、J1（コネクタ） |
| `F6` | ALU の出力 | U2.11（3A）、J1（コネクタ） |
| `F7` | ALU の出力 | U2.14（4A）、J1（コネクタ） |
| `GND` | グラウンド | U1.8（GND）、U2.8（GND）、U3.1（G）、U3.3（Q0）、U3.5（Q1）、U3.7（Q2）、U3.9（Q3）、U3.10（GND）、U3.12（Q4）、U3.14（Q5）、U3.16（Q6）、U3.18（Q7）、U4.1（1OE）、U4.10（GND）、U4.19（2OE）、C1.2（2）、C2.2（2）、C3.2（2）、C4.2（2）、C5.2（-）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ） |
| `IN` | H で上下を解放 | U1.15（OE）、U2.15（OE）、J1（コネクタ） |
| `P0` | 乗算器の積 | U1.3（1B）、J1（コネクタ） |
| `P1` | 乗算器の積 | U1.6（2B）、J1（コネクタ） |
| `P2` | 乗算器の積 | U1.10（3B）、J1（コネクタ） |
| `P3` | 乗算器の積 | U1.13（4B）、J1（コネクタ） |
| `P4` | 乗算器の積 | U2.3（1B）、J1（コネクタ） |
| `P5` | 乗算器の積 | U2.6（2B）、J1（コネクタ） |
| `P6` | 乗算器の積 | U2.10（3B）、J1（コネクタ） |
| `P7` | 乗算器の積 | U2.13（4B）、J1（コネクタ） |
| `R0` | ACC と比較器へ。IN では外部が駆動 | U1.4（1Y）、U3.2（P0）、U4.2（1A1）、RN1.2（2）、J1（コネクタ） |
| `R1` | ACC と比較器へ。IN では外部が駆動 | U1.7（2Y）、U3.4（P1）、U4.4（1A2）、RN1.3（3）、J1（コネクタ） |
| `R2` | ACC と比較器へ。IN では外部が駆動 | U1.9（3Y）、U3.6（P2）、U4.6（1A3）、RN1.4（4）、J1（コネクタ） |
| `R3` | ACC と比較器へ。IN では外部が駆動 | U1.12（4Y）、U3.8（P3）、U4.8（1A4）、RN1.5（5）、J1（コネクタ） |
| `R4` | ACC と比較器へ。IN では外部が駆動 | U2.4（1Y）、U3.11（P4）、U4.11（2A1）、RN1.6（6）、J1（コネクタ） |
| `R5` | ACC と比較器へ。IN では外部が駆動 | U2.7（2Y）、U3.13（P5）、U4.13（2A2）、RN1.7（7）、J1（コネクタ） |
| `R6` | ACC と比較器へ。IN では外部が駆動 | U2.9（3Y）、U3.15（P6）、U4.15（2A3）、RN1.8（8）、J1（コネクタ） |
| `R7` | ACC と比較器へ。IN では外部が駆動 | U2.12（4Y）、U3.17（P7）、U4.17（2A4）、RN1.9（9）、J1（コネクタ） |
| `RA0` | 黄 LED の陽極 | RN2.2（2）、D1.2（A） |
| `RA1` | 黄 LED の陽極 | RN2.3（3）、D2.2（A） |
| `RA2` | 黄 LED の陽極 | RN2.4（4）、D3.2（A） |
| `RA3` | 黄 LED の陽極 | RN2.5（5）、D4.2（A） |
| `RA4` | 黄 LED の陽極 | RN2.6（6）、D5.2（A） |
| `RA5` | 黄 LED の陽極 | RN2.7（7）、D6.2（A） |
| `RA6` | 黄 LED の陽極 | RN2.8（8）、D7.2（A） |
| `RA7` | 黄 LED の陽極 | RN2.9（9）、D8.2（A） |
| `RK0` | 黄 LED の陰極。L 点灯 | U4.18（1Y1）、RN3.2（2）、D1.1（K） |
| `RK1` | 黄 LED の陰極。L 点灯 | U4.16（1Y2）、RN3.3（3）、D2.1（K） |
| `RK2` | 黄 LED の陰極。L 点灯 | U4.14（1Y3）、RN3.4（4）、D3.1（K） |
| `RK3` | 黄 LED の陰極。L 点灯 | U4.12（1Y4）、RN3.5（5）、D4.1（K） |
| `RK4` | 黄 LED の陰極。L 点灯 | U4.9（2Y1）、RN3.6（6）、D5.1（K） |
| `RK5` | 黄 LED の陰極。L 点灯 | U4.7（2Y2）、RN3.7（7）、D6.1（K） |
| `RK6` | 黄 LED の陰極。L 点灯 | U4.5（2Y3）、RN3.8（8）、D7.1（K） |
| `RK7` | 黄 LED の陰極。L 点灯 | U4.3（2Y4）、RN3.9（9）、D8.1（K） |
| `SEL_MUL` | H で P、L で F | U1.1（SEL）、U2.1（SEL）、J1（コネクタ） |
| `VCC` | 5 V 電源 | U1.16（VCC）、U2.16（VCC）、U3.20（VCC）、U4.20（VCC）、C1.1（1）、C2.1（1）、C3.1（1）、C4.1（1）、C5.1（+）、RN1.1（COM）、RN2.1（COM）、RN3.1（COM）、J1（コネクタ）、J1（コネクタ） |
| `ZERO_n` | 全 8 bit が 0 なら L | U3.19（EQ）、J1（コネクタ） |

## 検査結果

- 警告なし
