# pmem 配線表

> `scripts/gen_card.py` による生成物。手で編集せず `card.json` を直して再生成する。

- 名称: プログラムメモリ（SRAM 2個）と命令語の駆動・表示
- 実装する役割: PMA, PMM, PMB, PMGUARD, PMPWR
- 状態: draft
- 回路図: [`pmem.kicad_sch`](pmem.kicad_sch) / [`svg/pmem.svg`](svg/pmem.svg)

- 補足: 8 bit 機、256 語 × 16 bit。6264 専用。電源切替と書込保護は試作。
- 補足: J1 の LOE_n は要求。ローダの駆動許可は LBUF_n を戻す。外部で直結しない。
- 補足: 電池・コネクタ・抵抗値は実測前。過渡応答と目視 DR は未了。

## U1 — 74x157（SN74HCT157N）

- 役割: PM-A　番地の下位（RUNでPC/ローダ切替）
- pinspec: `hw/pinspec/74x157.json`（SCLS071D / 照合日 2026-12-19 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | SEL | input | `RUN` |
| 2 | 1A | input | `LA0` |
| 3 | 1B | input | `PC0` |
| 4 | 1Y | output | `PA0` |
| 5 | 2A | input | `LA1` |
| 6 | 2B | input | `PC1` |
| 7 | 2Y | output | `PA1` |
| 8 | GND | ground | `GND` |
| 9 | 3Y | output | `PA2` |
| 10 | 3B | input | `PC2` |
| 11 | 3A | input | `LA2` |
| 12 | 4Y | output | `PA3` |
| 13 | 4B | input | `PC3` |
| 14 | 4A | input | `LA3` |
| 15 | G（L アクティブ） | input | `GND` |
| 16 | VCC | power | `VCC` |

## U2 — 74x157（CD74ACT157E）

- 役割: PM-A　番地の上位
- pinspec: `hw/pinspec/74x157.json`（SCHS340D / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | SEL | input | `RUN` |
| 2 | 1A | input | `LA4` |
| 3 | 1B | input | `PC4` |
| 4 | 1Y | output | `PA4` |
| 5 | 2A | input | `LA5` |
| 6 | 2B | input | `PC5` |
| 7 | 2Y | output | `PA5` |
| 8 | GND | ground | `GND` |
| 9 | 3Y | output | `PA6` |
| 10 | 3B | input | `PC6` |
| 11 | 3A | input | `LA6` |
| 12 | 4Y | output | `PA7` |
| 13 | 4B | input | `PC7` |
| 14 | 4A | input | `LA7` |
| 15 | G（L アクティブ） | input | `GND` |
| 16 | VCC | power | `VCC` |

## U3 — 74x244（SN74LS244N）

- 役割: PM-B　命令語の下位バイトをIRへ
- pinspec: `hw/pinspec/74x244.json`（SDLS144D / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1OE（L アクティブ） | input | `GND` |
| 2 | 1A1 | input | `PD0` |
| 3 | 2Y4 | tri_state | `IR7` |
| 4 | 1A2 | input | `PD1` |
| 5 | 2Y3 | tri_state | `IR6` |
| 6 | 1A3 | input | `PD2` |
| 7 | 2Y2 | tri_state | `IR5` |
| 8 | 1A4 | input | `PD3` |
| 9 | 2Y1 | tri_state | `IR4` |
| 10 | GND | ground | `GND` |
| 11 | 2A1 | input | `PD4` |
| 12 | 1Y4 | tri_state | `IR3` |
| 13 | 2A2 | input | `PD5` |
| 14 | 1Y3 | tri_state | `IR2` |
| 15 | 2A3 | input | `PD6` |
| 16 | 1Y2 | tri_state | `IR1` |
| 17 | 2A4 | input | `PD7` |
| 18 | 1Y1 | tri_state | `IR0` |
| 19 | 2OE（L アクティブ） | input | `GND` |
| 20 | VCC | power | `VCC` |

## U4 — 74x244（SN74ALS244CN）

- 役割: PM-B　命令語の上位バイトをIRへ
- pinspec: `hw/pinspec/74x244.json`（SDAS142C / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1OE（L アクティブ） | input | `GND` |
| 2 | 1A1 | input | `PD8` |
| 3 | 2Y4 | tri_state | `IR15` |
| 4 | 1A2 | input | `PD9` |
| 5 | 2Y3 | tri_state | `IR14` |
| 6 | 1A3 | input | `PD10` |
| 7 | 2Y2 | tri_state | `IR13` |
| 8 | 1A4 | input | `PD11` |
| 9 | 2Y1 | tri_state | `IR12` |
| 10 | GND | ground | `GND` |
| 11 | 2A1 | input | `PD12` |
| 12 | 1Y4 | tri_state | `IR11` |
| 13 | 2A2 | input | `PD13` |
| 14 | 1Y3 | tri_state | `IR10` |
| 15 | 2A3 | input | `PD14` |
| 16 | 1Y2 | tri_state | `IR9` |
| 17 | 2A4 | input | `PD15` |
| 18 | 1Y1 | tri_state | `IR8` |
| 19 | 2OE（L アクティブ） | input | `GND` |
| 20 | VCC | power | `VCC` |

## U5 — 74x541（SN74HC541N）

- 役割: LED-PA　番地LEDの非反転バッファ
- pinspec: `hw/pinspec/74x541.json`（SCLS305E / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | OE1（L アクティブ） | input | `GND` |
| 2 | A1 | input | `PA0` |
| 3 | A2 | input | `PA1` |
| 4 | A3 | input | `PA2` |
| 5 | A4 | input | `PA3` |
| 6 | A5 | input | `PA4` |
| 7 | A6 | input | `PA5` |
| 8 | A7 | input | `PA6` |
| 9 | A8 | input | `PA7` |
| 10 | GND | ground | `GND` |
| 11 | Y8 | tri_state | `LPA7_A` |
| 12 | Y7 | tri_state | `LPA6_A` |
| 13 | Y6 | tri_state | `LPA5_A` |
| 14 | Y5 | tri_state | `LPA4_A` |
| 15 | Y4 | tri_state | `LPA3_A` |
| 16 | Y3 | tri_state | `LPA2_A` |
| 17 | Y2 | tri_state | `LPA1_A` |
| 18 | Y1 | tri_state | `LPA0_A` |
| 19 | OE2（L アクティブ） | input | `GND` |
| 20 | VCC | power | `VCC` |

## U6 — 74x240（SN74LS240N）

- 役割: LED-IR　命令語LED下位の反転バッファ
- pinspec: `hw/pinspec/74x240.json`（SDAS214E (ALS) / SDLS144D (LS) / 照合日 2026-12-15 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | ~{1G}（L アクティブ） | input | `GND` |
| 2 | 1A1 | input | `IR0` |
| 3 | ~{2Y4} | tri_state | `LIR7_K` |
| 4 | 1A2 | input | `IR1` |
| 5 | ~{2Y3} | tri_state | `LIR6_K` |
| 6 | 1A3 | input | `IR2` |
| 7 | ~{2Y2} | tri_state | `LIR5_K` |
| 8 | 1A4 | input | `IR3` |
| 9 | ~{2Y1} | tri_state | `LIR4_K` |
| 10 | GND | ground | `GND` |
| 11 | 2A1 | input | `IR4` |
| 12 | ~{1Y4} | tri_state | `LIR3_K` |
| 13 | 2A2 | input | `IR5` |
| 14 | ~{1Y3} | tri_state | `LIR2_K` |
| 15 | 2A3 | input | `IR6` |
| 16 | ~{1Y2} | tri_state | `LIR1_K` |
| 17 | 2A4 | input | `IR7` |
| 18 | ~{1Y1} | tri_state | `LIR0_K` |
| 19 | ~{2G}（L アクティブ） | input | `GND` |
| 20 | VCC | power | `VCC` |

## U7 — 74x240（SN74ALS240AN）

- 役割: LED-IR　命令語LED上位の反転バッファ
- pinspec: `hw/pinspec/74x240.json`（SDAS214E (ALS) / SDLS144D (LS) / 照合日 2026-12-15 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | ~{1G}（L アクティブ） | input | `GND` |
| 2 | 1A1 | input | `IR8` |
| 3 | ~{2Y4} | tri_state | `LIR15_K` |
| 4 | 1A2 | input | `IR9` |
| 5 | ~{2Y3} | tri_state | `LIR14_K` |
| 6 | 1A3 | input | `IR10` |
| 7 | ~{2Y2} | tri_state | `LIR13_K` |
| 8 | 1A4 | input | `IR11` |
| 9 | ~{2Y1} | tri_state | `LIR12_K` |
| 10 | GND | ground | `GND` |
| 11 | 2A1 | input | `IR12` |
| 12 | ~{1Y4} | tri_state | `LIR11_K` |
| 13 | 2A2 | input | `IR13` |
| 14 | ~{1Y3} | tri_state | `LIR10_K` |
| 15 | 2A3 | input | `IR14` |
| 16 | ~{1Y2} | tri_state | `LIR9_K` |
| 17 | 2A4 | input | `IR15` |
| 18 | ~{1Y1} | tri_state | `LIR8_K` |
| 19 | ~{2G}（L アクティブ） | input | `GND` |
| 20 | VCC | power | `VCC` |

## U8 — 6264（AS6C6264-55PCN）

- 役割: PM-M　プログラム記憶の下位バイト
- pinspec: `hw/pinspec/6264.json`（AS6C6264 v2.0 / 照合日 2026-11-23 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | NC | nc | （未接続: 6264 の内部接続なし） |
| 2 | A12 | input | `GND` |
| 3 | A7 | input | `PA7` |
| 4 | A6 | input | `PA6` |
| 5 | A5 | input | `PA5` |
| 6 | A4 | input | `PA4` |
| 7 | A3 | input | `PA3` |
| 8 | A2 | input | `PA2` |
| 9 | A1 | input | `PA1` |
| 10 | A0 | input | `PA0` |
| 11 | DQ0 | bidirectional | `PD0` |
| 12 | DQ1 | bidirectional | `PD1` |
| 13 | DQ2 | bidirectional | `PD2` |
| 14 | VSS | ground | `GND` |
| 15 | DQ3 | bidirectional | `PD3` |
| 16 | DQ4 | bidirectional | `PD4` |
| 17 | DQ5 | bidirectional | `PD5` |
| 18 | DQ6 | bidirectional | `PD6` |
| 19 | DQ7 | bidirectional | `PD7` |
| 20 | CE（L アクティブ） | input | `CE_n` |
| 21 | A10 | input | `GND` |
| 22 | OE（L アクティブ） | input | `OE_n` |
| 23 | A11 | input | `GND` |
| 24 | A9 | input | `GND` |
| 25 | A8 | input | `GND` |
| 26 | CE2 | input | `CE2` |
| 27 | WE（L アクティブ） | input | `WE_n` |
| 28 | VCC | power | `VCC_SRAM` |

## U9 — 6264（AS6C6264-55PCN）

- 役割: PM-M　プログラム記憶の上位バイト
- pinspec: `hw/pinspec/6264.json`（AS6C6264 v2.0 / 照合日 2026-11-23 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | NC | nc | （未接続: 6264 の内部接続なし） |
| 2 | A12 | input | `GND` |
| 3 | A7 | input | `PA7` |
| 4 | A6 | input | `PA6` |
| 5 | A5 | input | `PA5` |
| 6 | A4 | input | `PA4` |
| 7 | A3 | input | `PA3` |
| 8 | A2 | input | `PA2` |
| 9 | A1 | input | `PA1` |
| 10 | A0 | input | `PA0` |
| 11 | DQ0 | bidirectional | `PD8` |
| 12 | DQ1 | bidirectional | `PD9` |
| 13 | DQ2 | bidirectional | `PD10` |
| 14 | VSS | ground | `GND` |
| 15 | DQ3 | bidirectional | `PD11` |
| 16 | DQ4 | bidirectional | `PD12` |
| 17 | DQ5 | bidirectional | `PD13` |
| 18 | DQ6 | bidirectional | `PD14` |
| 19 | DQ7 | bidirectional | `PD15` |
| 20 | CE（L アクティブ） | input | `CE_n` |
| 21 | A10 | input | `GND` |
| 22 | OE（L アクティブ） | input | `OE_n` |
| 23 | A11 | input | `GND` |
| 24 | A9 | input | `GND` |
| 25 | A8 | input | `GND` |
| 26 | CE2 | input | `CE2` |
| 27 | WE（L アクティブ） | input | `WE_n` |
| 28 | VCC | power | `VCC_SRAM` |

## U10 — MAX691A（MAX691ACPE）

- 役割: 電源切替、監視、保持時の選択解除
- pinspec: `hw/pinspec/MAX691A.json`（Maxim 19-0094 / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | VBATT | passive | `VBAT` |
| 2 | VOUT | power_out | `VCC_SRAM` |
| 3 | VCC | power | `VCC` |
| 4 | GND | ground | `GND` |
| 5 | BATT_ON | output | （未接続: 未使用出力） |
| 6 | LOW_LINE（L アクティブ） | output | （未接続: 未使用出力） |
| 7 | OSC_IN | input | `GND` |
| 8 | OSC_SEL | input | `VCC_SRAM` |
| 9 | PFI | input | `PFI` |
| 10 | PFO（L アクティブ） | output | `PWR_OK` |
| 11 | WDI | input | （未接続: 監視タイマを使わないため指定どおり開放（Pin Description 11）） |
| 12 | CE_OUT（L アクティブ） | output | `CE_n` |
| 13 | CE_IN（L アクティブ） | input | `GND` |
| 14 | WDO（L アクティブ） | output | （未接続: 未使用出力） |
| 15 | RESET_n（L アクティブ） | output | `CE2` |
| 16 | RESET | open_collector | `POR` |

## U11 — 74x132（CD74HCT132E）

- 役割: シュミット入力で PD の駆動切替と書込禁止
- pinspec: `hw/pinspec/74x132.json`（SCHS399 / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `READ` |
| 2 | 1B | input | `READ` |
| 3 | 1Y | output | `WRITE` |
| 4 | 2A | input | `READ` |
| 5 | 2B | input | `L_REL` |
| 6 | 2Y | output | `OE_n` |
| 7 | GND | ground | `GND` |
| 8 | 3Y | output | `LBUF_n` |
| 9 | 3A | input | `WANT_WRITE` |
| 10 | 3B | input | `R_REL` |
| 11 | 4Y | output | `INHIBIT` |
| 12 | 4A | input | `READY` |
| 13 | 4B | input | `ARM` |
| 14 | VCC | power | `VCC` |

## U12 — 74x32（SN74HCT32N）

- 役割: 停止 T0 以外で読出しに固定し、ローダ許可と保護条件から WE_n を作る
- pinspec: `hw/pinspec/74x32.json`（SCLS064G / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `RUN` |
| 2 | 1B | input | `T0_n` |
| 3 | 1Y | output | `BUS_BLOCK` |
| 4 | 2A | input | `PWE_n` |
| 5 | 2B | input | `LBUF_n` |
| 6 | 2Y | output | `NO_PULSE` |
| 7 | GND | ground | `GND` |
| 8 | 3Y | output | `READ` |
| 9 | 3A | input | `BUS_BLOCK` |
| 10 | 3B | input | `LOE_n` |
| 11 | 4Y | output | `WE_n` |
| 12 | 4A | input | `NO_PULSE` |
| 13 | 4B | input | `INHIBIT` |
| 14 | VCC | power | `VCC` |

## U13 — 74x74（SN74HCT74N）

- 役割: 電源復帰後に書込要求の解除を記憶
- pinspec: `hw/pinspec/74x74.json`（D2684 / 照合日 2026-12-18 / 読み取り信頼度 90%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1CLR（L アクティブ） | input | `READY` |
| 2 | 1D | input | `VCC` |
| 3 | 1CLK | input | `ARM_CLK` |
| 4 | 1PRE（L アクティブ） | input | `VCC` |
| 5 | 1Q | output | `ARM` |
| 6 | 1QN（L アクティブ） | output | （未接続: 未使用出力） |
| 7 | GND | ground | `GND` |
| 8 | 2QN（L アクティブ） | output | （未接続: 未使用出力） |
| 9 | 2Q | output | （未接続: 未使用出力） |
| 10 | 2PRE（L アクティブ） | input | `VCC` |
| 11 | 2CLK | input | `GND` |
| 12 | 2D | input | `GND` |
| 13 | 2CLR（L アクティブ） | input | `GND` |
| 14 | VCC | power | `VCC` |

## U14 — 74x11（CD74HCT11E）

- 役割: 復帰、要求解除とローダの選択条件
- pinspec: `hw/pinspec/74x11.json`（SCHS405 / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `CE2` |
| 2 | 1B | input | `PWR_OK` |
| 3 | 2A | input | `READY` |
| 4 | 2B | input | `PWE_n` |
| 5 | 2C | input | `LOE_n` |
| 6 | 2Y | output | `ARM_CLK` |
| 7 | GND | ground | `GND` |
| 8 | 3Y | output | `WANT_WRITE` |
| 9 | 3A | input | `WRITE` |
| 10 | 3B | input | `CE2` |
| 11 | 3C | input | `RST_n` |
| 12 | 1Y | output | `READY` |
| 13 | 1C | input | `RST_n` |
| 14 | VCC | power | `VCC` |

## 受動部品

| 参照名 | 種類 | 値 | 1 番 | 2 番 | 役割 |
|---|---|---|---|---|---|
| R1 | R | 29.2k 0.1% | `VCC` | `PFI` | PFI 上側。実測した警報点に合わせて選別 |
| R2 | R | 10k 0.1% | `PFI` | `GND` | 早期警報の下側 |
| R3 | R | 47k 5% | `VCC` | `PWR_OK` | 電源正常信号の補助 |
| R4 | R | 10k 5% | `VCC` | `PWE_n` | 書込要求を未接続時に解除 |
| R5 | R | 10k 5% | `VCC` | `LOE_n` | 未接続時は読出し |
| R6 | R | 4.7k 5% | `OE_n` | `R_REL` | SRAM からローダへの待ち |
| R7 | R | 4.7k 5% | `LBUF_n` | `L_REL` | ローダから SRAM への待ち |
| R8 | R | 47k 5% | `CE2` | `GND` | 保持時の非選択 |
| R9 | R | 47k 5% | `VCC_SRAM` | `CE_n` | 保持時の選択解除を補助 |
| R10 | R | 220 5% | `BAT_POS` | `BAT_R` | 電池側の突入制限 |
| R11 | R | 2k 5% | `VCC` | `POR` | U10.16 のオープンドレイン出力を主電源へ引く |
| C1 | C | 0.1u | `VCC` | `GND` | U1のパスコン |
| C2 | C | 0.1u | `VCC` | `GND` | U2のパスコン |
| C3 | C | 0.1u | `VCC` | `GND` | U3のパスコン |
| C4 | C | 0.1u | `VCC` | `GND` | U4のパスコン |
| C5 | C | 0.1u | `VCC` | `GND` | U5のパスコン |
| C6 | C | 0.1u | `VCC` | `GND` | U6のパスコン |
| C7 | C | 0.1u | `VCC` | `GND` | U7のパスコン |
| C8 | C | 0.1u | `VCC_SRAM` | `GND` | U8のパスコン |
| C9 | C | 0.1u | `VCC_SRAM` | `GND` | U9のパスコン |
| C10 | CP | 47u/16V | `VCC` | `GND` | J1近くの電源平滑 |
| C11 | C | 0.1u | `VCC` | `GND` | U10 の主電源 |
| C12 | C | 0.1u | `VCC` | `GND` | U11 の主電源 |
| C13 | C | 0.1u | `VCC` | `GND` | U12 の主電源 |
| C14 | C | 0.1u | `VCC` | `GND` | U13 の主電源 |
| C15 | C | 0.1u | `VCC` | `GND` | U14 の主電源 |
| C16 | C | 0.1u | `VCC_SRAM` | `GND` | U10 の出力側 |
| C17 | C | 1n 10% | `R_REL` | `GND` | R6 と組で解放を待つ |
| C18 | C | 1n 10% | `L_REL` | `GND` | R7 と組で解放を待つ |
| BT1 | BT | 3x NiMH | `BAT_POS` | `GND` | 外付け 3 直列パック用極性付き接続、1 番が正 |
| D25 | DIODE | 1N4148 | `VBAT` | `BAT_R` | 電池への逆流を抑制、1 番 K を VBAT へ |
| D1 | LED | Yellow PA0 | `PAK0` | `LPA0_A` | PA0がHで点灯 |
| D2 | LED | Yellow PA1 | `PAK1` | `LPA1_A` | PA1がHで点灯 |
| D3 | LED | Yellow PA2 | `PAK2` | `LPA2_A` | PA2がHで点灯 |
| D4 | LED | Yellow PA3 | `PAK3` | `LPA3_A` | PA3がHで点灯 |
| D5 | LED | Yellow PA4 | `PAK4` | `LPA4_A` | PA4がHで点灯 |
| D6 | LED | Yellow PA5 | `PAK5` | `LPA5_A` | PA5がHで点灯 |
| D7 | LED | Yellow PA6 | `PAK6` | `LPA6_A` | PA6がHで点灯 |
| D8 | LED | Yellow PA7 | `PAK7` | `LPA7_A` | PA7がHで点灯 |
| D9 | LED | Yellow IR0 | `LIR0_K` | `IRA0` | IR0がHで点灯（反転バッファの吸込み） |
| D10 | LED | Yellow IR1 | `LIR1_K` | `IRA1` | IR1がHで点灯（反転バッファの吸込み） |
| D11 | LED | Yellow IR2 | `LIR2_K` | `IRA2` | IR2がHで点灯（反転バッファの吸込み） |
| D12 | LED | Yellow IR3 | `LIR3_K` | `IRA3` | IR3がHで点灯（反転バッファの吸込み） |
| D13 | LED | Yellow IR4 | `LIR4_K` | `IRA4` | IR4がHで点灯（反転バッファの吸込み） |
| D14 | LED | Yellow IR5 | `LIR5_K` | `IRA5` | IR5がHで点灯（反転バッファの吸込み） |
| D15 | LED | Yellow IR6 | `LIR6_K` | `IRA6` | IR6がHで点灯（反転バッファの吸込み） |
| D16 | LED | Yellow IR7 | `LIR7_K` | `IRA7` | IR7がHで点灯（反転バッファの吸込み） |
| D17 | LED | Yellow IR8 | `LIR8_K` | `IRA8` | IR8がHで点灯（反転バッファの吸込み） |
| D18 | LED | Yellow IR9 | `LIR9_K` | `IRA9` | IR9がHで点灯（反転バッファの吸込み） |
| D19 | LED | Yellow IR10 | `LIR10_K` | `IRA10` | IR10がHで点灯（反転バッファの吸込み） |
| D20 | LED | Yellow IR11 | `LIR11_K` | `IRA11` | IR11がHで点灯（反転バッファの吸込み） |
| D21 | LED | Yellow IR12 | `LIR12_K` | `IRA12` | IR12がHで点灯（反転バッファの吸込み） |
| D22 | LED | Yellow IR13 | `LIR13_K` | `IRA13` | IR13がHで点灯（反転バッファの吸込み） |
| D23 | LED | Yellow IR14 | `LIR14_K` | `IRA14` | IR14がHで点灯（反転バッファの吸込み） |
| D24 | LED | Yellow IR15 | `LIR15_K` | `IRA15` | IR15がHで点灯（反転バッファの吸込み） |
| D26 | DIODE | 1N4148 | `RESET_SW` | `POR` | 復帰待ち中に RESET_SW を H にし、手動操作から U10 を分離 |

## 集合抵抗（共通端子型）

| 参照名 | 値 | 1 番（共通） | 2 番〜（素子） | 役割 |
|---|---|---|---|---|
| RN1 | 8x1.3k 5% | `GND` | 2: `PAK0`、3: `PAK1`、4: `PAK2`、5: `PAK3`、6: `PAK4`、7: `PAK5`、8: `PAK6`、9: `PAK7` | 番地LEDの電流制限（共通GND） |
| RN2 | 8x1.3k 5% | `VCC` | 2: `IRA0`、3: `IRA1`、4: `IRA2`、5: `IRA3`、6: `IRA4`、7: `IRA5`、8: `IRA6`、9: `IRA7` | 命令語LED下位の電流制限（共通VCC） |
| RN3 | 8x1.3k 5% | `VCC` | 2: `IRA8`、3: `IRA9`、4: `IRA10`、5: `IRA11`、6: `IRA12`、7: `IRA13`、8: `IRA14`、9: `IRA15` | 命令語LED上位の電流制限（共通VCC） |
| RN4 | 8x47k 5% | `VCC` | 2: `PD0`、3: `PD1`、4: `PD2`、5: `PD3`、6: `PD4`、7: `PD5`、8: `PD6`、9: `PD7` | PD 両端解放時のバイアス |
| RN5 | 8x47k 5% | `VCC` | 2: `PD8`、3: `PD9`、4: `PD10`、5: `PD11`、6: `PD12`、7: `PD13`、8: `PD14`、9: `PD15` | PD 両端解放時のバイアス |

## J1 — カードコネクタ（版 A、本体 J10 と同番の 76 極。旧 74 極と混用禁止）

| 端子 | 信号 |
|---:|---|
| 1 | `VCC` |
| 2 | `GND` |
| 3 | `PC0` |
| 4 | `PC1` |
| 5 | `PC2` |
| 6 | `PC3` |
| 7 | `GND` |
| 8 | `PC4` |
| 9 | `PC5` |
| 10 | `PC6` |
| 11 | `PC7` |
| 12 | `GND` |
| 13 | `LA0` |
| 14 | `LA1` |
| 15 | `LA2` |
| 16 | `LA3` |
| 17 | `GND` |
| 18 | `LA4` |
| 19 | `LA5` |
| 20 | `LA6` |
| 21 | `LA7` |
| 22 | `GND` |
| 23 | `RUN` |
| 24 | `PWE_n` |
| 25 | `LOE_n` |
| 26 | `GND` |
| 27 | `PD0` |
| 28 | `PD1` |
| 29 | `PD2` |
| 30 | `PD3` |
| 31 | `GND` |
| 32 | `PD4` |
| 33 | `PD5` |
| 34 | `PD6` |
| 35 | `PD7` |
| 36 | `GND` |
| 37 | `PD8` |
| 38 | `PD9` |
| 39 | `PD10` |
| 40 | `PD11` |
| 41 | `GND` |
| 42 | `PD12` |
| 43 | `PD13` |
| 44 | `PD14` |
| 45 | `PD15` |
| 46 | `GND` |
| 47 | `IR0` |
| 48 | `IR1` |
| 49 | `IR2` |
| 50 | `IR3` |
| 51 | `GND` |
| 52 | `IR4` |
| 53 | `IR5` |
| 54 | `IR6` |
| 55 | `IR7` |
| 56 | `GND` |
| 57 | `IR8` |
| 58 | `IR9` |
| 59 | `IR10` |
| 60 | `IR11` |
| 61 | `GND` |
| 62 | `IR12` |
| 63 | `IR13` |
| 64 | `IR14` |
| 65 | `IR15` |
| 66 | `GND` |
| 67 | `T0_n` |
| 68 | `RST_n` |
| 69 | `GND` |
| 70 | `LBUF_n` |
| 71 | `GND` |
| 72 | `VCC` |
| 73 | `RESET_SW` |
| 74 | `GND` |
| 75 | `NC` PANEL_OK 生成回路の追加まで開放。J12.61 とは接続しない |
| 76 | `GND` |

## ネット一覧

| ネット | 用途 | 接続先 |
|---|---|---|
| `ARM` | 復電後の待機確認 | U11.13（4B）、U13.5（1Q） |
| `ARM_CLK` | 復帰後の読出し待機を検出 | U13.3（1CLK）、U14.6（2Y） |
| `BAT_POS` | 電池正端子 | R10.1（1）、BT1.1（+） |
| `BAT_R` | 突入制限の後 | R10.2（2）、D25.2（A） |
| `BUS_BLOCK` | 実行中または T0 外 | U12.3（1Y）、U12.9（3A） |
| `CE2` | 監視 IC のリセット解除で H | U8.26（CE2）、U9.26（CE2）、U10.15（RESET_n）、U14.1（1A）、U14.10（3B）、R8.1（1） |
| `CE_n` | 監視 IC が保持時に H に固定 | U8.20（CE）、U9.20（CE）、U10.12（CE_OUT）、R9.2（2） |
| `GND` | グラウンド | U1.8（GND）、U1.15（G）、U2.8（GND）、U2.15（G）、U3.1（1OE）、U3.10（GND）、U3.19（2OE）、U4.1（1OE）、U4.10（GND）、U4.19（2OE）、U5.1（OE1）、U5.10（GND）、U5.19（OE2）、U6.1（~{1G}）、U6.10（GND）、U6.19（~{2G}）、U7.1（~{1G}）、U7.10（GND）、U7.19（~{2G}）、U8.2（A12）、U8.14（VSS）、U8.21（A10）、U8.23（A11）、U8.24（A9）、U8.25（A8）、U9.2（A12）、U9.14（VSS）、U9.21（A10）、U9.23（A11）、U9.24（A9）、U9.25（A8）、U10.4（GND）、U10.7（OSC_IN）、U10.13（CE_IN）、U11.7（GND）、U12.7（GND）、U13.7（GND）、U13.11（2CLK）、U13.12（2D）、U13.13（2CLR）、U14.7（GND）、RN1.1（COM）、R2.2（2）、R8.2（2）、C1.2（2）、C2.2（2）、C3.2（2）、C4.2（2）、C5.2（2）、C6.2（2）、C7.2（2）、C8.2（2）、C9.2（2）、C10.2（-）、C11.2（2）、C12.2（2）、C13.2（2）、C14.2（2）、C15.2（2）、C16.2（2）、C17.2（2）、C18.2（2）、BT1.2（-）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ） |
| `INHIBIT` | H で書込み禁止 | U11.11（4Y）、U12.13（4B） |
| `IR0` | 命令語（PM-Bが駆動） | U3.18（1Y1）、U6.2（1A1）、J1（コネクタ） |
| `IR1` | 命令語（PM-Bが駆動） | U3.16（1Y2）、U6.4（1A2）、J1（コネクタ） |
| `IR10` | 命令語（PM-Bが駆動） | U4.14（1Y3）、U7.6（1A3）、J1（コネクタ） |
| `IR11` | 命令語（PM-Bが駆動） | U4.12（1Y4）、U7.8（1A4）、J1（コネクタ） |
| `IR12` | 命令語（PM-Bが駆動） | U4.9（2Y1）、U7.11（2A1）、J1（コネクタ） |
| `IR13` | 命令語（PM-Bが駆動） | U4.7（2Y2）、U7.13（2A2）、J1（コネクタ） |
| `IR14` | 命令語（PM-Bが駆動） | U4.5（2Y3）、U7.15（2A3）、J1（コネクタ） |
| `IR15` | 命令語（PM-Bが駆動） | U4.3（2Y4）、U7.17（2A4）、J1（コネクタ） |
| `IR2` | 命令語（PM-Bが駆動） | U3.14（1Y3）、U6.6（1A3）、J1（コネクタ） |
| `IR3` | 命令語（PM-Bが駆動） | U3.12（1Y4）、U6.8（1A4）、J1（コネクタ） |
| `IR4` | 命令語（PM-Bが駆動） | U3.9（2Y1）、U6.11（2A1）、J1（コネクタ） |
| `IR5` | 命令語（PM-Bが駆動） | U3.7（2Y2）、U6.13（2A2）、J1（コネクタ） |
| `IR6` | 命令語（PM-Bが駆動） | U3.5（2Y3）、U6.15（2A3）、J1（コネクタ） |
| `IR7` | 命令語（PM-Bが駆動） | U3.3（2Y4）、U6.17（2A4）、J1（コネクタ） |
| `IR8` | 命令語（PM-Bが駆動） | U4.18（1Y1）、U7.2（1A1）、J1（コネクタ） |
| `IR9` | 命令語（PM-Bが駆動） | U4.16（1Y2）、U7.4（1A2）、J1（コネクタ） |
| `IRA0` | 命令語LEDの陽極からRN2・RN3へ | RN2.2（2）、D9.2（A） |
| `IRA1` | 命令語LEDの陽極からRN2・RN3へ | RN2.3（3）、D10.2（A） |
| `IRA10` | 命令語LEDの陽極からRN2・RN3へ | RN3.4（4）、D19.2（A） |
| `IRA11` | 命令語LEDの陽極からRN2・RN3へ | RN3.5（5）、D20.2（A） |
| `IRA12` | 命令語LEDの陽極からRN2・RN3へ | RN3.6（6）、D21.2（A） |
| `IRA13` | 命令語LEDの陽極からRN2・RN3へ | RN3.7（7）、D22.2（A） |
| `IRA14` | 命令語LEDの陽極からRN2・RN3へ | RN3.8（8）、D23.2（A） |
| `IRA15` | 命令語LEDの陽極からRN2・RN3へ | RN3.9（9）、D24.2（A） |
| `IRA2` | 命令語LEDの陽極からRN2・RN3へ | RN2.4（4）、D11.2（A） |
| `IRA3` | 命令語LEDの陽極からRN2・RN3へ | RN2.5（5）、D12.2（A） |
| `IRA4` | 命令語LEDの陽極からRN2・RN3へ | RN2.6（6）、D13.2（A） |
| `IRA5` | 命令語LEDの陽極からRN2・RN3へ | RN2.7（7）、D14.2（A） |
| `IRA6` | 命令語LEDの陽極からRN2・RN3へ | RN2.8（8）、D15.2（A） |
| `IRA7` | 命令語LEDの陽極からRN2・RN3へ | RN2.9（9）、D16.2（A） |
| `IRA8` | 命令語LEDの陽極からRN2・RN3へ | RN3.2（2）、D17.2（A） |
| `IRA9` | 命令語LEDの陽極からRN2・RN3へ | RN3.3（3）、D18.2（A） |
| `LA0` | ローダの番地 | U1.2（1A）、J1（コネクタ） |
| `LA1` | ローダの番地 | U1.5（2A）、J1（コネクタ） |
| `LA2` | ローダの番地 | U1.11（3A）、J1（コネクタ） |
| `LA3` | ローダの番地 | U1.14（4A）、J1（コネクタ） |
| `LA4` | ローダの番地 | U2.2（1A）、J1（コネクタ） |
| `LA5` | ローダの番地 | U2.5（2A）、J1（コネクタ） |
| `LA6` | ローダの番地 | U2.11（3A）、J1（コネクタ） |
| `LA7` | ローダの番地 | U2.14（4A）、J1（コネクタ） |
| `LBUF_n` | ローダの PD 駆動許可 | U11.8（3Y）、U12.5（2B）、R7.1（1）、J1（コネクタ） |
| `LIR0_K` | 命令語LEDの陰極（反転バッファの吸込み） | U6.18（~{1Y1}）、D9.1（K） |
| `LIR10_K` | 命令語LEDの陰極（反転バッファの吸込み） | U7.14（~{1Y3}）、D19.1（K） |
| `LIR11_K` | 命令語LEDの陰極（反転バッファの吸込み） | U7.12（~{1Y4}）、D20.1（K） |
| `LIR12_K` | 命令語LEDの陰極（反転バッファの吸込み） | U7.9（~{2Y1}）、D21.1（K） |
| `LIR13_K` | 命令語LEDの陰極（反転バッファの吸込み） | U7.7（~{2Y2}）、D22.1（K） |
| `LIR14_K` | 命令語LEDの陰極（反転バッファの吸込み） | U7.5（~{2Y3}）、D23.1（K） |
| `LIR15_K` | 命令語LEDの陰極（反転バッファの吸込み） | U7.3（~{2Y4}）、D24.1（K） |
| `LIR1_K` | 命令語LEDの陰極（反転バッファの吸込み） | U6.16（~{1Y2}）、D10.1（K） |
| `LIR2_K` | 命令語LEDの陰極（反転バッファの吸込み） | U6.14（~{1Y3}）、D11.1（K） |
| `LIR3_K` | 命令語LEDの陰極（反転バッファの吸込み） | U6.12（~{1Y4}）、D12.1（K） |
| `LIR4_K` | 命令語LEDの陰極（反転バッファの吸込み） | U6.9（~{2Y1}）、D13.1（K） |
| `LIR5_K` | 命令語LEDの陰極（反転バッファの吸込み） | U6.7（~{2Y2}）、D14.1（K） |
| `LIR6_K` | 命令語LEDの陰極（反転バッファの吸込み） | U6.5（~{2Y3}）、D15.1（K） |
| `LIR7_K` | 命令語LEDの陰極（反転バッファの吸込み） | U6.3（~{2Y4}）、D16.1（K） |
| `LIR8_K` | 命令語LEDの陰極（反転バッファの吸込み） | U7.18（~{1Y1}）、D17.1（K） |
| `LIR9_K` | 命令語LEDの陰極（反転バッファの吸込み） | U7.16（~{1Y2}）、D18.1（K） |
| `LOE_n` | L でローダから PD への駆動を要求 | U12.10（3B）、U14.5（2C）、R5.2（2）、J1（コネクタ） |
| `LPA0_A` | 番地LEDの陽極 | U5.18（Y1）、D1.2（A） |
| `LPA1_A` | 番地LEDの陽極 | U5.17（Y2）、D2.2（A） |
| `LPA2_A` | 番地LEDの陽極 | U5.16（Y3）、D3.2（A） |
| `LPA3_A` | 番地LEDの陽極 | U5.15（Y4）、D4.2（A） |
| `LPA4_A` | 番地LEDの陽極 | U5.14（Y5）、D5.2（A） |
| `LPA5_A` | 番地LEDの陽極 | U5.13（Y6）、D6.2（A） |
| `LPA6_A` | 番地LEDの陽極 | U5.12（Y7）、D7.2（A） |
| `LPA7_A` | 番地LEDの陽極 | U5.11（Y8）、D8.2（A） |
| `L_REL` | ローダ出力の解放待ち | U11.5（2B）、R7.2（2）、C18.1（1） |
| `NO_PULSE` | 書込要求または駆動許可なし | U12.6（2Y）、U12.12（4A） |
| `OE_n` | SRAM 出力許可 | U8.22（OE）、U9.22（OE）、U11.6（2Y）、R6.1（1） |
| `PA0` | SRAMの番地（PM-Aの出力） | U1.4（1Y）、U5.2（A1）、U8.10（A0）、U9.10（A0） |
| `PA1` | SRAMの番地（PM-Aの出力） | U1.7（2Y）、U5.3（A2）、U8.9（A1）、U9.9（A1） |
| `PA2` | SRAMの番地（PM-Aの出力） | U1.9（3Y）、U5.4（A3）、U8.8（A2）、U9.8（A2） |
| `PA3` | SRAMの番地（PM-Aの出力） | U1.12（4Y）、U5.5（A4）、U8.7（A3）、U9.7（A3） |
| `PA4` | SRAMの番地（PM-Aの出力） | U2.4（1Y）、U5.6（A5）、U8.6（A4）、U9.6（A4） |
| `PA5` | SRAMの番地（PM-Aの出力） | U2.7（2Y）、U5.7（A6）、U8.5（A5）、U9.5（A5） |
| `PA6` | SRAMの番地（PM-Aの出力） | U2.9（3Y）、U5.8（A7）、U8.4（A6）、U9.4（A6） |
| `PA7` | SRAMの番地（PM-Aの出力） | U2.12（4Y）、U5.9（A8）、U8.3（A7）、U9.3（A7） |
| `PAK0` | 番地LEDの陰極からRN1へ | RN1.2（2）、D1.1（K） |
| `PAK1` | 番地LEDの陰極からRN1へ | RN1.3（3）、D2.1（K） |
| `PAK2` | 番地LEDの陰極からRN1へ | RN1.4（4）、D3.1（K） |
| `PAK3` | 番地LEDの陰極からRN1へ | RN1.5（5）、D4.1（K） |
| `PAK4` | 番地LEDの陰極からRN1へ | RN1.6（6）、D5.1（K） |
| `PAK5` | 番地LEDの陰極からRN1へ | RN1.7（7）、D6.1（K） |
| `PAK6` | 番地LEDの陰極からRN1へ | RN1.8（8）、D7.1（K） |
| `PAK7` | 番地LEDの陰極からRN1へ | RN1.9（9）、D8.1（K） |
| `PC0` | 実行中の番地（pcから） | U1.3（1B）、J1（コネクタ） |
| `PC1` | 実行中の番地（pcから） | U1.6（2B）、J1（コネクタ） |
| `PC2` | 実行中の番地（pcから） | U1.10（3B）、J1（コネクタ） |
| `PC3` | 実行中の番地（pcから） | U1.13（4B）、J1（コネクタ） |
| `PC4` | 実行中の番地（pcから） | U2.3（1B）、J1（コネクタ） |
| `PC5` | 実行中の番地（pcから） | U2.6（2B）、J1（コネクタ） |
| `PC6` | 実行中の番地（pcから） | U2.10（3B）、J1（コネクタ） |
| `PC7` | 実行中の番地（pcから） | U2.13（4B）、J1（コネクタ） |
| `PD0` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U3.2（1A1）、U8.11（DQ0）、RN4.2（2）、J1（コネクタ） |
| `PD1` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U3.4（1A2）、U8.12（DQ1）、RN4.3（3）、J1（コネクタ） |
| `PD10` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U4.6（1A3）、U9.13（DQ2）、RN5.4（4）、J1（コネクタ） |
| `PD11` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U4.8（1A4）、U9.15（DQ3）、RN5.5（5）、J1（コネクタ） |
| `PD12` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U4.11（2A1）、U9.16（DQ4）、RN5.6（6）、J1（コネクタ） |
| `PD13` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U4.13（2A2）、U9.17（DQ5）、RN5.7（7）、J1（コネクタ） |
| `PD14` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U4.15（2A3）、U9.18（DQ6）、RN5.8（8）、J1（コネクタ） |
| `PD15` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U4.17（2A4）、U9.19（DQ7）、RN5.9（9）、J1（コネクタ） |
| `PD2` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U3.6（1A3）、U8.13（DQ2）、RN4.4（4）、J1（コネクタ） |
| `PD3` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U3.8（1A4）、U8.15（DQ3）、RN4.5（5）、J1（コネクタ） |
| `PD4` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U3.11（2A1）、U8.16（DQ4）、RN4.6（6）、J1（コネクタ） |
| `PD5` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U3.13（2A2）、U8.17（DQ5）、RN4.7（7）、J1（コネクタ） |
| `PD6` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U3.15（2A3）、U8.18（DQ6）、RN4.8（8）、J1（コネクタ） |
| `PD7` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U3.17（2A4）、U8.19（DQ7）、RN4.9（9）、J1（コネクタ） |
| `PD8` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U4.2（1A1）、U9.11（DQ0）、RN5.2（2）、J1（コネクタ） |
| `PD9` | SRAMのデータ線（読出しはSRAM、書込みはローダのLBUFが駆動） | U4.4（1A2）、U9.12（DQ1）、RN5.3（3）、J1（コネクタ） |
| `PFI` | 主電源の分圧 | U10.9（PFI）、R1.2（2）、R2.1（1） |
| `POR` | 監視 IC の正論理リセット。R11 で引上げ | U10.16（RESET）、R11.2（2）、D26.2（A） |
| `PWE_n` | ローダの書込要求 | U12.4（2A）、U14.4（2B）、R4.2（2）、J1（コネクタ） |
| `PWR_OK` | 早期低下警報の解除 | U10.10（PFO）、U14.2（1B）、R3.2（2） |
| `READ` | 実行中、T0 外またはローダの要求がないと H | U11.1（1A）、U11.2（1B）、U11.4（2A）、U12.8（3Y） |
| `READY` | 電源正常かつリセット解除 | U11.12（4A）、U13.1（1CLR）、U14.3（2A）、U14.12（1Y） |
| `RESET_SW` | D26 を介して clk のリセット接点と合流 | D26.1（K）、J1（コネクタ） |
| `RST_n` | CPU リセット | U14.11（3C）、U14.13（1C）、J1（コネクタ） |
| `RUN` | HでPC、Lでローダの番地を選ぶ | U1.1（SEL）、U2.1（SEL）、U12.1（1A）、J1（コネクタ） |
| `R_REL` | SRAM 出力の解放待ち | U11.10（3B）、R6.2（2）、C17.1（1） |
| `T0_n` | T0 の間だけ L | U12.2（1B）、J1（コネクタ） |
| `VBAT` | 逆流防止後の予備電源 | U10.1（VBATT）、D25.1（K） |
| `VCC` | 5 V 電源 | U1.16（VCC）、U2.16（VCC）、U3.20（VCC）、U4.20（VCC）、U5.20（VCC）、U6.20（VCC）、U7.20（VCC）、U10.3（VCC）、U11.14（VCC）、U12.14（VCC）、U13.2（1D）、U13.4（1PRE）、U13.10（2PRE）、U13.14（VCC）、U14.14（VCC）、RN2.1（COM）、RN3.1（COM）、RN4.1（COM）、RN5.1（COM）、R1.1（1）、R3.1（1）、R4.1（1）、R5.1（1）、R11.1（1）、C1.1（1）、C2.1（1）、C3.1（1）、C4.1（1）、C5.1（1）、C6.1（1）、C7.1（1）、C10.1（+）、C11.1（1）、C12.1（1）、C13.1（1）、C14.1（1）、C15.1（1）、J1（コネクタ）、J1（コネクタ） |
| `VCC_SRAM` | 電池切替後。SRAM 専用 | U8.28（VCC）、U9.28（VCC）、U10.2（VOUT）、U10.8（OSC_SEL）、R9.1（1）、C8.1（1）、C9.1（1）、C16.1（1） |
| `WANT_WRITE` | 復帰後のローダ側選択 | U11.9（3A）、U14.8（3Y） |
| `WE_n` | 両 SRAM の書込許可 | U8.27（WE）、U9.27（WE）、U12.11（4Y） |
| `WRITE` | ローダ側への切替要求 | U11.3（1Y）、U14.9（3A） |

## 検査結果

- 警告なし
