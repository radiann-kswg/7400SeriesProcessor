# ctrl 配線表

> `scripts/gen_card.py` による生成物。手で編集せず `card.json` を直して再生成する。

- 名称: 命令デコード・フラグ・制御信号と表示
- 実装する役割: IDEC, CSEL, COND, FLAGS, GLUE, AVALID
- 状態: draft
- 回路図: [`ctrl.kicad_sch`](ctrl.kicad_sch) / [`svg/ctrl.svg`](svg/ctrl.svg)

- 補足: 8 bit 機。J1 は版 A（D49）。実型番は負荷計算に用いた候補。目視 DR 前。
- 補足: U2 の Y が CN_n、W が表示専用の CN_POS。D5 は WR_n が L の間だけ消灯。
- 補足: D13 は PC_EN=L を表示。A VALID は初回の ACK↑ から次のリセットまで点灯。

## U1 — 74x154（CD74HCT154E）

- 役割: IDEC　OPを16本のLアクティブ信号に展開
- pinspec: `hw/pinspec/74x154.json`（SCHS152D / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | Y0（L アクティブ） | output | `Y0_n` |
| 2 | Y1（L アクティブ） | output | `Y1_n` |
| 3 | Y2（L アクティブ） | output | `Y2_n` |
| 4 | Y3（L アクティブ） | output | `Y3_n` |
| 5 | Y4（L アクティブ） | output | `Y4_n` |
| 6 | Y5（L アクティブ） | output | `Y5_n` |
| 7 | Y6（L アクティブ） | output | `Y6_n` |
| 8 | Y7（L アクティブ） | output | `Y7_n` |
| 9 | Y8（L アクティブ） | output | `Y8_n` |
| 10 | Y9（L アクティブ） | output | `Y9_n` |
| 11 | Y10（L アクティブ） | output | `Y10_n` |
| 12 | GND | ground | `GND` |
| 13 | Y11（L アクティブ） | output | `Y11_n` |
| 14 | Y12（L アクティブ） | output | `Y12_n` |
| 15 | Y13（L アクティブ） | output | `Y13_n` |
| 16 | Y14（L アクティブ） | output | `Y14_n` |
| 17 | Y15（L アクティブ） | output | `Y15_n` |
| 18 | G1（L アクティブ） | input | `GND` |
| 19 | G2（L アクティブ） | input | `GND` |
| 20 | D | input | `IR15` |
| 21 | C | input | `IR14` |
| 22 | B | input | `IR13` |
| 23 | A | input | `IR12` |
| 24 | VCC | power | `VCC` |

## U2 — 74x151（SN74F151BN）

- 役割: CSEL　桁上げ入力の選択（Y=CN_n、W=CN_POS）
- pinspec: `hw/pinspec/74x151.json`（SDFS023A / 照合日 2026-12-19 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | D3 | input | `C_n` |
| 2 | D2 | input | `GND` |
| 3 | D1 | input | `VCC` |
| 4 | D0 | input | `VCC` |
| 5 | Y | output | `CN_n` |
| 6 | W | output | `CN_POS` |
| 7 | G（L アクティブ） | input | `GND` |
| 8 | GND | ground | `GND` |
| 9 | C | input | `IR15` |
| 10 | B | input | `IR14` |
| 11 | A | input | `IR13` |
| 12 | D7 | input | `VCC` |
| 13 | D6 | input | `VCC` |
| 14 | D5 | input | `VCC` |
| 15 | D4 | input | `GND` |
| 16 | VCC | power | `VCC` |

## U3 — 74x151（SN74ALS151N）

- 役割: COND　分岐条件の選択（W=PC_LD_n）
- pinspec: `hw/pinspec/74x151.json`（D2661 / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | D3 | input | `C` |
| 2 | D2 | input | `Z_n` |
| 3 | D1 | input | `Z` |
| 4 | D0 | input | `VCC` |
| 5 | Y | output | （未接続: 未使用出力（DESIGN.md 4章）） |
| 6 | W | output | `PC_LD_n` |
| 7 | G（L アクティブ） | input | `G_n` |
| 8 | GND | ground | `GND` |
| 9 | C | input | `IR10` |
| 10 | B | input | `IR9` |
| 11 | A | input | `IR8` |
| 12 | D7 | input | `EXTC7` |
| 13 | D6 | input | `EXTC6` |
| 14 | D5 | input | `EXTC5` |
| 15 | D4 | input | `C_n` |
| 16 | VCC | power | `VCC` |

## U4 — 74x74（SN74ALS74AN）

- 役割: FLAGS　C・Zフラグ（Q=C_n/Z_n、Q#=C/Z）
- pinspec: `hw/pinspec/74x74.json`（SDAS143C / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1CLR（L アクティブ） | input | `VCC` |
| 2 | 1D | input | `COUT_n` |
| 3 | 1CLK | input | `CCK` |
| 4 | 1PRE（L アクティブ） | input | `RST_n` |
| 5 | 1Q | output | `C_n` |
| 6 | 1QN（L アクティブ） | output | `C` |
| 7 | GND | ground | `GND` |
| 8 | 2QN（L アクティブ） | output | `Z` |
| 9 | 2Q | output | `Z_n` |
| 10 | 2PRE（L アクティブ） | input | `RST_n` |
| 11 | 2CLK | input | `ZCK` |
| 12 | 2D | input | `ZERO_n` |
| 13 | 2CLR（L アクティブ） | input | `VCC` |
| 14 | VCC | power | `VCC` |

## U5 — 74x00（SN74AS00N）

- 役割: GLUE　M・SEL_MUL・IN・A_LD_n
- pinspec: `hw/pinspec/74x00.json`（SDAD001B / D2661 / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `Y0_n` |
| 2 | 1B | input | `Y1_n` |
| 3 | 1Y | output | `M` |
| 4 | 2A | input | `Y10_n` |
| 5 | 2B | input | `Y11_n` |
| 6 | 2Y | output | `SEL_MUL` |
| 7 | GND | ground | `GND` |
| 8 | 3Y | output | `IN` |
| 9 | 3A | input | `Y14_n` |
| 10 | 3B | input | `Y14_n` |
| 11 | 4Y | output | `A_LD_n` |
| 12 | 4A | input | `A_LD` |
| 13 | 4B | input | `A_LD` |
| 14 | VCC | power | `VCC` |

## U6 — 74x00（SN74ALS00AN）

- 役割: GLUE　C_LD_n・Z_LD_n・INRD_n・IR11_n
- pinspec: `hw/pinspec/74x00.json`（SDAD001B / D2661 / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `C_LD` |
| 2 | 1B | input | `C_LD` |
| 3 | 1Y | output | `C_LD_n` |
| 4 | 2A | input | `Z_LD` |
| 5 | 2B | input | `Z_LD` |
| 6 | 2Y | output | `Z_LD_n` |
| 7 | GND | ground | `GND` |
| 8 | 3Y | output | `INRD_n` |
| 9 | 3A | input | `IN` |
| 10 | 3B | input | `T0_n` |
| 11 | 4Y | output | `IR11_n` |
| 12 | 4A | input | `IR11` |
| 13 | 4B | input | `IR11` |
| 14 | VCC | power | `VCC` |

## U7 — 74x11（SN74ALS11AN）

- 役割: GLUE　Z_LD・A_LD
- pinspec: `hw/pinspec/74x11.json`（SDAD001B / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `Y12_n` |
| 2 | 1B | input | `Y13_n` |
| 3 | 2A | input | `Y8_n` |
| 4 | 2B | input | `Y9_n` |
| 5 | 2C | input | `Z_LD` |
| 6 | 2Y | output | `A_LD` |
| 7 | GND | ground | `GND` |
| 8 | 3Y | output | （未接続: 未使用出力（DESIGN.md 4章）） |
| 9 | 3A | input | `VCC` |
| 10 | 3B | input | `VCC` |
| 11 | 3C | input | `VCC` |
| 12 | 1Y | output | `Z_LD` |
| 13 | 1C | input | `Y15_n` |
| 14 | VCC | power | `VCC` |

## U8 — 74x30（SN74ALS30AN）

- 役割: GLUE　C_LD（8入力NAND）
- pinspec: `hw/pinspec/74x30.json`（SDAD001B / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | A | input | `Y2_n` |
| 2 | B | input | `Y3_n` |
| 3 | C | input | `Y4_n` |
| 4 | D | input | `Y5_n` |
| 5 | E | input | `Y6_n` |
| 6 | F | input | `Y7_n` |
| 7 | GND | ground | `GND` |
| 8 | Y | output | `C_LD` |
| 9 | NC | nc | （未接続: 内部接続なし） |
| 10 | NC | nc | （未接続: 内部接続なし） |
| 11 | G | input | `Y8_n` |
| 12 | H | input | `Y9_n` |
| 13 | NC | nc | （未接続: 内部接続なし） |
| 14 | VCC | power | `VCC` |

## U9 — 74x32（SN74AS32N）

- 役割: GLUE　更新ストローブACK・CCK・ZCK・PCK（同一パッケージ）
- pinspec: `hw/pinspec/74x32.json`（SDAD001B / D2661 / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `T3_n` |
| 2 | 1B | input | `A_LD_n` |
| 3 | 1Y | output | `ACK` |
| 4 | 2A | input | `T3_n` |
| 5 | 2B | input | `C_LD_n` |
| 6 | 2Y | output | `CCK` |
| 7 | GND | ground | `GND` |
| 8 | 3Y | output | `ZCK` |
| 9 | 3A | input | `T3_n` |
| 10 | 3B | input | `Z_LD_n` |
| 11 | 4Y | output | `PCK` |
| 12 | 4A | input | `T3_n` |
| 13 | 4B | input | `GND` |
| 14 | VCC | power | `VCC` |

## U10 — 74x32（SN74ALS32N）

- 役割: GLUE　WR_n・OSTB_n・PC_EN・CONDストローブG_n
- pinspec: `hw/pinspec/74x32.json`（SDAD001B / D2661 / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `T2_n` |
| 2 | 1B | input | `Y12_n` |
| 3 | 1Y | output | `WR_n` |
| 4 | 2A | input | `T2_n` |
| 5 | 2B | input | `Y13_n` |
| 6 | 2Y | output | `OSTB_n` |
| 7 | GND | ground | `GND` |
| 8 | 3Y | output | `PC_EN` |
| 9 | 3A | input | `Y15_n` |
| 10 | 3B | input | `IR11_n` |
| 11 | 4Y | output | `G_n` |
| 12 | 4A | input | `Y15_n` |
| 13 | 4B | input | `IR11` |
| 14 | VCC | power | `VCC` |

## U11 — 74x241（SN74LS241N）

- 役割: LED-CTL　赤LED 8灯の非反転バッファ
- pinspec: `hw/pinspec/74x241.json`（SDLS144D / 照合日 2026-12-18 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1OE（L アクティブ） | input | `GND` |
| 2 | 1A1 | input | `M` |
| 3 | 2Y4 | tri_state | `LCTL7` |
| 4 | 1A2 | input | `CN_POS` |
| 5 | 2Y3 | tri_state | `LCTL6` |
| 6 | 1A3 | input | `SEL_MUL` |
| 7 | 2Y2 | tri_state | `LCTL5` |
| 8 | 1A4 | input | `IN` |
| 9 | 2Y1 | tri_state | `LCTL4` |
| 10 | GND | ground | `GND` |
| 11 | 2A1 | input | `WR_n` |
| 12 | 1Y4 | tri_state | `LCTL3` |
| 13 | 2A2 | input | `A_LD` |
| 14 | 1Y3 | tri_state | `LCTL2` |
| 15 | 2A3 | input | `C_LD` |
| 16 | 1Y2 | tri_state | `LCTL1` |
| 17 | 2A4 | input | `Z_LD` |
| 18 | 1Y1 | tri_state | `LCTL0` |
| 19 | 2OE | input | `VCC` |
| 20 | VCC | power | `VCC` |

## U12 — 74x05（SN74ALS05AN）

- 役割: LED-FLG　緑LEDのOC反転バッファ
- pinspec: `hw/pinspec/74x05.json`（SDAS190A / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1A | input | `C` |
| 2 | 1Y | open_collector | `LC_K` |
| 3 | 2A | input | `Z` |
| 4 | 2Y | open_collector | `LZ_K` |
| 5 | 3A | input | `RUN` |
| 6 | 3Y | open_collector | `LRUN_K` |
| 7 | GND | ground | `GND` |
| 8 | 4Y | open_collector | `HLT` |
| 9 | 4A | input | `PC_EN` |
| 10 | 5Y | open_collector | `LAV_K` |
| 11 | 5A | input | `A_VALID` |
| 12 | 6Y | open_collector | `LHLT_K` |
| 13 | 6A | input | `HLT` |
| 14 | VCC | power | `VCC` |

## U13 — 74x74（SN74ALS74AN）

- 役割: AVALID　リセット後の最初の ACK↑ を記憶
- pinspec: `hw/pinspec/74x74.json`（SDAS143C / 照合日 2026-12-17 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | 1CLR（L アクティブ） | input | `RST_n` |
| 2 | 1D | input | `VCC` |
| 3 | 1CLK | input | `ACK` |
| 4 | 1PRE（L アクティブ） | input | `VCC` |
| 5 | 1Q | output | `A_VALID` |
| 6 | 1QN（L アクティブ） | output | （未接続: 未使用出力（DESIGN.md 4章）） |
| 7 | GND | ground | `GND` |
| 8 | 2QN（L アクティブ） | output | （未接続: 未使用出力（DESIGN.md 4章）） |
| 9 | 2Q | output | （未接続: 未使用出力（DESIGN.md 4章）） |
| 10 | 2PRE（L アクティブ） | input | `VCC` |
| 11 | 2CLK | input | `GND` |
| 12 | 2D | input | `GND` |
| 13 | 2CLR（L アクティブ） | input | `GND` |
| 14 | VCC | power | `VCC` |

## 受動部品

| 参照名 | 種類 | 値 | 1 番 | 2 番 | 役割 |
|---|---|---|---|---|---|
| R1 | R | 3.3k 5% | `EXTC5` | `GND` | EXTC5のプルダウン（未接続時L） |
| R2 | R | 3.3k 5% | `EXTC6` | `GND` | EXTC6のプルダウン（未接続時L） |
| R3 | R | 3.3k 5% | `EXTC7` | `GND` | EXTC7のプルダウン（未接続時L） |
| R4 | R | 2.2k 5% | `VCC` | `HLT` | HLT のプルアップ |
| C1 | C | 0.1u | `VCC` | `GND` | U1のパスコン |
| C2 | C | 0.1u | `VCC` | `GND` | U2のパスコン |
| C3 | C | 0.1u | `VCC` | `GND` | U3のパスコン |
| C4 | C | 0.1u | `VCC` | `GND` | U4のパスコン |
| C5 | C | 0.1u | `VCC` | `GND` | U5のパスコン |
| C6 | C | 0.1u | `VCC` | `GND` | U6のパスコン |
| C7 | C | 0.1u | `VCC` | `GND` | U7のパスコン |
| C8 | C | 0.1u | `VCC` | `GND` | U8のパスコン |
| C9 | C | 0.1u | `VCC` | `GND` | U9のパスコン |
| C10 | C | 0.1u | `VCC` | `GND` | U10のパスコン |
| C11 | C | 0.1u | `VCC` | `GND` | U11のパスコン |
| C12 | C | 0.1u | `VCC` | `GND` | U12のパスコン |
| C13 | C | 0.1u | `VCC` | `GND` | U13のパスコン |
| C14 | CP | 47u/16V | `VCC` | `GND` | J1近くの電源平滑 |
| D1 | LED | Red LCTL0 | `RK0` | `LCTL0` | 赤LED（Hで点灯。CN・WR_nの意味はDESIGN.md 3章） |
| D2 | LED | Red LCTL1 | `RK1` | `LCTL1` | 赤LED（Hで点灯。CN・WR_nの意味はDESIGN.md 3章） |
| D3 | LED | Red LCTL2 | `RK2` | `LCTL2` | 赤LED（Hで点灯。CN・WR_nの意味はDESIGN.md 3章） |
| D4 | LED | Red LCTL3 | `RK3` | `LCTL3` | 赤LED（Hで点灯。CN・WR_nの意味はDESIGN.md 3章） |
| D5 | LED | Red LCTL4 | `RK4` | `LCTL4` | 赤LED（Hで点灯。CN・WR_nの意味はDESIGN.md 3章） |
| D6 | LED | Red LCTL5 | `RK5` | `LCTL5` | 赤LED（Hで点灯。CN・WR_nの意味はDESIGN.md 3章） |
| D7 | LED | Red LCTL6 | `RK6` | `LCTL6` | 赤LED（Hで点灯。CN・WR_nの意味はDESIGN.md 3章） |
| D8 | LED | Red LCTL7 | `RK7` | `LCTL7` | 赤LED（Hで点灯。CN・WR_nの意味はDESIGN.md 3章） |
| D9 | LED | Green C | `LC_K` | `GA0` | CがHで点灯（OC吸込み） |
| D10 | LED | Green Z | `LZ_K` | `GA1` | ZがHで点灯（OC吸込み） |
| D11 | LED | Green RUN | `LRUN_K` | `GA2` | RUNがHで点灯（OC吸込み） |
| D12 | LED | Green A_VALID | `LAV_K` | `GA3` | A_VALIDがHで点灯（OC吸込み） |
| D13 | LED | Green HLT | `LHLT_K` | `GA4` | PC_EN が L で点灯（OC 吸込み） |

## 集合抵抗（共通端子型）

| 参照名 | 値 | 1 番（共通） | 2 番〜（素子） | 役割 |
|---|---|---|---|---|
| RN1 | 8x1.3k 5% | `GND` | 2: `RK0`、3: `RK1`、4: `RK2`、5: `RK3`、6: `RK4`、7: `RK5`、8: `RK6`、9: `RK7` | 赤LED各灯の電流制限（共通GND） |
| RN2 | 5x1.3k 5% | `VCC` | 2: `GA0`、3: `GA1`、4: `GA2`、5: `GA3`、6: `GA4` | 緑 LED の電流制限（共通 VCC） |
| RN3 | 5x10k 5% | `VCC` | 2: `LC_K`、3: `LZ_K`、4: `LRUN_K`、5: `LAV_K`、6: `LHLT_K` | OC 開放時の暗点灯防止（共通 VCC） |

## J1 — カードコネクタ（版 A、40極。入力・出力の境と信号2〜5本ごとにGND）

| 端子 | 信号 |
|---:|---|
| 1 | `VCC` |
| 2 | `GND` |
| 3 | `IR8` |
| 4 | `IR9` |
| 5 | `IR10` |
| 6 | `IR11` |
| 7 | `GND` |
| 8 | `IR12` |
| 9 | `IR13` |
| 10 | `IR14` |
| 11 | `IR15` |
| 12 | `GND` |
| 13 | `T0_n` |
| 14 | `T2_n` |
| 15 | `T3_n` |
| 16 | `GND` |
| 17 | `COUT_n` |
| 18 | `ZERO_n` |
| 19 | `RUN` |
| 20 | `RST_n` |
| 21 | `GND` |
| 22 | `EXTC5` |
| 23 | `EXTC6` |
| 24 | `EXTC7` |
| 25 | `GND` |
| 26 | `M` |
| 27 | `CN_n` |
| 28 | `SEL_MUL` |
| 29 | `IN` |
| 30 | `GND` |
| 31 | `INRD_n` |
| 32 | `WR_n` |
| 33 | `OSTB_n` |
| 34 | `PC_EN` |
| 35 | `PC_LD_n` |
| 36 | `GND` |
| 37 | `ACK` |
| 38 | `PCK` |
| 39 | `GND` |
| 40 | `VCC` |

## ネット一覧

| ネット | 用途 | 接続先 |
|---|---|---|
| `ACK` | Aの更新ストローブ（T3終端↑） | U9.3（1Y）、U13.3（1CLK）、J1（コネクタ） |
| `A_LD` | Aを更新する命令 | U5.12（4A）、U5.13（4B）、U7.6（2Y）、U11.13（2A2） |
| `A_LD_n` | A_LDの反転 | U5.11（4Y）、U9.2（1B） |
| `A_VALID` | リセット後にAへ書いたらH | U12.11（5A）、U13.5（1Q） |
| `C` | Cフラグ | U3.1（D3）、U4.6（1QN）、U12.1（1A） |
| `CCK` | Cの更新ストローブ | U4.3（1CLK）、U9.6（2Y） |
| `CN_POS` | CN_nの反転（U2.W、表示用） | U2.6（W）、U11.4（1A2） |
| `CN_n` | ALU・CLAの桁上げ入力（Lであり） | U2.5（Y）、J1（コネクタ） |
| `COUT_n` | ALUの桁上げ出力（FLAGSのD） | U4.2（1D）、J1（コネクタ） |
| `C_LD` | Cを更新する命令 | U6.1（1A）、U6.2（1B）、U8.8（Y）、U11.15（2A3） |
| `C_LD_n` | C_LDの反転 | U6.3（1Y）、U9.5（2B） |
| `C_n` | Cフラグの反転（FFのQ） | U2.1（D3）、U3.15（D4）、U4.5（1Q） |
| `EXTC5` | JPの外部条件（未接続時はプルダウンでL） | U3.14（D5）、R1.1（1）、J1（コネクタ） |
| `EXTC6` | JPの外部条件（未接続時はプルダウンでL） | U3.13（D6）、R2.1（1）、J1（コネクタ） |
| `EXTC7` | JPの外部条件（未接続時はプルダウンでL） | U3.12（D7）、R3.1（1）、J1（コネクタ） |
| `GA0` | 緑LEDの陽極からRN2へ | RN2.2（2）、D9.2（A） |
| `GA1` | 緑LEDの陽極からRN2へ | RN2.3（3）、D10.2（A） |
| `GA2` | 緑LEDの陽極からRN2へ | RN2.4（4）、D11.2（A） |
| `GA3` | 緑LEDの陽極からRN2へ | RN2.5（5）、D12.2（A） |
| `GA4` | 緑LEDの陽極からRN2へ | RN2.6（6）、D13.2（A） |
| `GND` | グラウンド | U1.12（GND）、U1.18（G1）、U1.19（G2）、U2.2（D2）、U2.7（G）、U2.8（GND）、U2.15（D4）、U3.8（GND）、U4.7（GND）、U5.7（GND）、U6.7（GND）、U7.7（GND）、U8.7（GND）、U9.7（GND）、U9.13（4B）、U10.7（GND）、U11.1（1OE）、U11.10（GND）、U12.7（GND）、U13.7（GND）、U13.11（2CLK）、U13.12（2D）、U13.13（2CLR）、RN1.1（COM）、R1.2（2）、R2.2（2）、R3.2（2）、C1.2（2）、C2.2（2）、C3.2（2）、C4.2（2）、C5.2（2）、C6.2（2）、C7.2（2）、C8.2（2）、C9.2（2）、C10.2（2）、C11.2（2）、C12.2（2）、C13.2（2）、C14.2（-）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ） |
| `G_n` | CONDのストローブ（JPかつIR11=LでL） | U3.7（G）、U10.11（4Y） |
| `HLT` | PC_ENの反転（R4でプルアップ） | U12.8（4Y）、U12.13（6A）、R4.2（2） |
| `IN` | IN命令（RSELの出力を切る） | U5.8（3Y）、U6.9（3A）、U11.8（1A4）、J1（コネクタ） |
| `INRD_n` | IN命令のT1〜T3だけL（入力ポート許可） | U6.8（3Y）、J1（コネクタ） |
| `IR10` | 命令語のFN。CONDの選択とIR11（停止・条件） | U3.9（C）、J1（コネクタ） |
| `IR11` | 命令語のFN。CONDの選択とIR11（停止・条件） | U6.12（4A）、U6.13（4B）、U10.13（4B）、J1（コネクタ） |
| `IR11_n` | IR11の反転 | U6.11（4Y）、U10.10（3B） |
| `IR12` | 命令語のOP。IDECとCSELの選択 | U1.23（A）、J1（コネクタ） |
| `IR13` | 命令語のOP。IDECとCSELの選択 | U1.22（B）、U2.11（A）、J1（コネクタ） |
| `IR14` | 命令語のOP。IDECとCSELの選択 | U1.21（C）、U2.10（B）、J1（コネクタ） |
| `IR15` | 命令語のOP。IDECとCSELの選択 | U1.20（D）、U2.9（C）、J1（コネクタ） |
| `IR8` | 命令語のFN。CONDの選択とIR11（停止・条件） | U3.11（A）、J1（コネクタ） |
| `IR9` | 命令語のFN。CONDの選択とIR11（停止・条件） | U3.10（B）、J1（コネクタ） |
| `LAV_K` | A VALIDの緑LED陰極 | U12.10（5Y）、RN3.5（5）、D12.1（K） |
| `LCTL0` | 赤LEDの陽極 | U11.18（1Y1）、D1.2（A） |
| `LCTL1` | 赤LEDの陽極 | U11.16（1Y2）、D2.2（A） |
| `LCTL2` | 赤LEDの陽極 | U11.14（1Y3）、D3.2（A） |
| `LCTL3` | 赤LEDの陽極 | U11.12（1Y4）、D4.2（A） |
| `LCTL4` | 赤LEDの陽極 | U11.9（2Y1）、D5.2（A） |
| `LCTL5` | 赤LEDの陽極 | U11.7（2Y2）、D6.2（A） |
| `LCTL6` | 赤LEDの陽極 | U11.5（2Y3）、D7.2（A） |
| `LCTL7` | 赤LEDの陽極 | U11.3（2Y4）、D8.2（A） |
| `LC_K` | Cの緑LED陰極（OC吸込み） | U12.2（1Y）、RN3.2（2）、D9.1（K） |
| `LHLT_K` | HLTの緑LED陰極 | U12.12（6Y）、RN3.6（6）、D13.1（K） |
| `LRUN_K` | RUNの緑LED陰極 | U12.6（3Y）、RN3.4（4）、D11.1（K） |
| `LZ_K` | Zの緑LED陰極 | U12.4（2Y）、RN3.3（3）、D10.1（K） |
| `M` | 74x181のモード（Hで論理演算） | U5.3（1Y）、U11.2（1A1）、J1（コネクタ） |
| `OSTB_n` | OUTのT2だけL（出力ストローブ） | U10.6（2Y）、J1（コネクタ） |
| `PCK` | PCの更新ストローブ | U9.11（4Y）、J1（コネクタ） |
| `PC_EN` | Lで計数停止（HLT） | U10.8（3Y）、U12.9（4A）、J1（コネクタ） |
| `PC_LD_n` | Lで飛び先をロード | U3.6（W）、J1（コネクタ） |
| `RK0` | 赤LEDの陰極からRN1へ | RN1.2（2）、D1.1（K） |
| `RK1` | 赤LEDの陰極からRN1へ | RN1.3（3）、D2.1（K） |
| `RK2` | 赤LEDの陰極からRN1へ | RN1.4（4）、D3.1（K） |
| `RK3` | 赤LEDの陰極からRN1へ | RN1.5（5）、D4.1（K） |
| `RK4` | 赤LEDの陰極からRN1へ | RN1.6（6）、D5.1（K） |
| `RK5` | 赤LEDの陰極からRN1へ | RN1.7（7）、D6.1（K） |
| `RK6` | 赤LEDの陰極からRN1へ | RN1.8（8）、D7.1（K） |
| `RK7` | 赤LEDの陰極からRN1へ | RN1.9（9）、D8.1（K） |
| `RST_n` | リセット（LでC=Z=0、A VALID消灯） | U4.4（1PRE）、U4.10（2PRE）、U13.1（1CLR）、J1（コネクタ） |
| `RUN` | Hで実行中（LED表示用） | U12.5（3A）、J1（コネクタ） |
| `SEL_MUL` | Hで乗算器のP、LでALUのFを選ぶ | U5.6（2Y）、U11.6（1A3）、J1（コネクタ） |
| `T0_n` | 位相T0でL。INRD_nの生成 | U6.10（3B）、J1（コネクタ） |
| `T2_n` | 位相T2でL。書込みストローブ | U10.1（1A）、U10.4（2A）、J1（コネクタ） |
| `T3_n` | 位相T3でL。更新ストローブ | U9.1（1A）、U9.4（2A）、U9.9（3A）、U9.12（4A）、J1（コネクタ） |
| `VCC` | 5 V 電源 | U1.24（VCC）、U2.3（D1）、U2.4（D0）、U2.12（D7）、U2.13（D6）、U2.14（D5）、U2.16（VCC）、U3.4（D0）、U3.16（VCC）、U4.1（1CLR）、U4.13（2CLR）、U4.14（VCC）、U5.14（VCC）、U6.14（VCC）、U7.9（3A）、U7.10（3B）、U7.11（3C）、U7.14（VCC）、U8.14（VCC）、U9.14（VCC）、U10.14（VCC）、U11.19（2OE）、U11.20（VCC）、U12.14（VCC）、U13.2（1D）、U13.4（1PRE）、U13.10（2PRE）、U13.14（VCC）、RN2.1（COM）、RN3.1（COM）、R4.1（1）、C1.1（1）、C2.1（1）、C3.1（1）、C4.1（1）、C5.1（1）、C6.1（1）、C7.1（1）、C8.1（1）、C9.1（1）、C10.1（1）、C11.1（1）、C12.1（1）、C13.1（1）、C14.1（+）、J1（コネクタ）、J1（コネクタ） |
| `WR_n` | STのT2だけL（RAM書込み） | U10.3（1Y）、U11.11（2A1）、J1（コネクタ） |
| `Y0_n` | IDECのLアクティブ展開（カード内） | U1.1（Y0）、U5.1（1A） |
| `Y10_n` | IDECのLアクティブ展開（カード内） | U1.11（Y10）、U5.4（2A） |
| `Y11_n` | IDECのLアクティブ展開（カード内） | U1.13（Y11）、U5.5（2B） |
| `Y12_n` | IDECのLアクティブ展開（カード内） | U1.14（Y12）、U7.1（1A）、U10.2（1B） |
| `Y13_n` | IDECのLアクティブ展開（カード内） | U1.15（Y13）、U7.2（1B）、U10.5（2B） |
| `Y14_n` | IDECのLアクティブ展開（カード内） | U1.16（Y14）、U5.9（3A）、U5.10（3B） |
| `Y15_n` | IDECのLアクティブ展開（カード内） | U1.17（Y15）、U7.13（1C）、U10.9（3A）、U10.12（4A） |
| `Y1_n` | IDECのLアクティブ展開（カード内） | U1.2（Y1）、U5.2（1B） |
| `Y2_n` | IDECのLアクティブ展開（カード内） | U1.3（Y2）、U8.1（A） |
| `Y3_n` | IDECのLアクティブ展開（カード内） | U1.4（Y3）、U8.2（B） |
| `Y4_n` | IDECのLアクティブ展開（カード内） | U1.5（Y4）、U8.3（C） |
| `Y5_n` | IDECのLアクティブ展開（カード内） | U1.6（Y5）、U8.4（D） |
| `Y6_n` | IDECのLアクティブ展開（カード内） | U1.7（Y6）、U8.5（E） |
| `Y7_n` | IDECのLアクティブ展開（カード内） | U1.8（Y7）、U8.6（F） |
| `Y8_n` | IDECのLアクティブ展開（カード内） | U1.9（Y8）、U7.3（2A）、U8.11（G） |
| `Y9_n` | IDECのLアクティブ展開（カード内） | U1.10（Y9）、U7.4（2B）、U8.12（H） |
| `Z` | Zフラグ | U3.3（D1）、U4.8（2QN）、U12.3（2A） |
| `ZCK` | Zの更新ストローブ | U4.11（2CLK）、U9.8（3Y） |
| `ZERO_n` | R=0でL（FLAGSのD） | U4.12（2D）、J1（コネクタ） |
| `Z_LD` | Zを更新する命令 | U6.4（2A）、U6.5（2B）、U7.5（2C）、U7.12（1Y）、U11.17（2A4） |
| `Z_LD_n` | Z_LDの反転 | U6.6（2Y）、U9.10（3B） |
| `Z_n` | Zフラグの反転（FFのQ） | U3.2（D2）、U4.9（2Q） |

## 検査結果

- 警告なし
