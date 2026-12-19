# pc 配線表

> `scripts/gen_card.py` による生成物。手で編集せず `card.json` を直して再生成する。

- 名称: 8 bit プログラムカウンタ
- 実装する役割: PC
- 状態: draft
- 回路図: [`pc.kicad_sch`](pc.kicad_sch) / [`svg/pc.svg`](svg/pc.svg)

- 補足: U1・U2 は 16 ピン、U3 は 20 ピンの DIP ソケットに挿す。U3 は常時透過。

## U1 — 74x161（SN74HC161N）

- 役割: 下位 4 bit。RCO を上位へ渡す
- pinspec: `hw/pinspec/74x161.json`（SCLS297D / 照合日 2026-12-16 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | CLR（L アクティブ） | input | `CLR_I_n` |
| 2 | CLK | input | `CK_I` |
| 3 | A | input | `D0` |
| 4 | B | input | `D1` |
| 5 | C | input | `D2` |
| 6 | D | input | `D3` |
| 7 | ENP | input | `EN_I` |
| 8 | GND | ground | `GND` |
| 9 | LOAD（L アクティブ） | input | `LD_I_n` |
| 10 | ENT | input | `VCC` |
| 11 | QD | output | `PC3` |
| 12 | QC | output | `PC2` |
| 13 | QB | output | `PC1` |
| 14 | QA | output | `PC0` |
| 15 | RCO | output | `CARRY` |
| 16 | VCC | power | `VCC` |

## U2 — 74x161（SN74F161AN）

- 役割: 上位 4 bit。ENT で下位の桁上がりを受ける
- pinspec: `hw/pinspec/74x161.json`（SDFS056B / 照合日 2026-12-16 / 読み取り信頼度 95%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | CLR（L アクティブ） | input | `CLR_I_n` |
| 2 | CLK | input | `CK_I` |
| 3 | A | input | `IR4` |
| 4 | B | input | `IR5` |
| 5 | C | input | `IR6` |
| 6 | D | input | `IR7` |
| 7 | ENP | input | `EN_I` |
| 8 | GND | ground | `GND` |
| 9 | LOAD（L アクティブ） | input | `LD_I_n` |
| 10 | ENT | input | `CARRY` |
| 11 | QD | output | `PC7` |
| 12 | QC | output | `PC6` |
| 13 | QB | output | `PC5` |
| 14 | QA | output | `PC4` |
| 15 | RCO | output | （未接続: 上位 RCO。8 bit で折り返すため次段が無く、出力を開放する） |
| 16 | VCC | power | `VCC` |

## U3 — 74x573（CD74ACT573E）

- 役割: TTL 入力を HC へ中継。制御とクロックは両段へ分配
- pinspec: `hw/pinspec/74x573.json`（SCHS291 / 照合日 2026-12-16 / 読み取り信頼度 90%）

| ピン | 名称 | 方向 | 接続ネット |
|---:|---|---|---|
| 1 | OE（L アクティブ） | input | `GND` |
| 2 | D0 | input | `IR0` |
| 3 | D1 | input | `IR1` |
| 4 | D2 | input | `IR2` |
| 5 | D3 | input | `IR3` |
| 6 | D4 | input | `PC_EN` |
| 7 | D5 | input | `PC_LD_n` |
| 8 | D6 | input | `RST_n` |
| 9 | D7 | input | `PCK` |
| 10 | GND | ground | `GND` |
| 11 | LE | input | `VCC` |
| 12 | Q7 | tri_state | `CK_I` |
| 13 | Q6 | tri_state | `CLR_I_n` |
| 14 | Q5 | tri_state | `LD_I_n` |
| 15 | Q4 | tri_state | `EN_I` |
| 16 | Q3 | tri_state | `D3` |
| 17 | Q2 | tri_state | `D2` |
| 18 | Q1 | tri_state | `D1` |
| 19 | Q0 | tri_state | `D0` |
| 20 | VCC | power | `VCC` |

## 受動部品

| 参照名 | 種類 | 値 | 1 番 | 2 番 | 役割 |
|---|---|---|---|---|---|
| C1 | C | 0.1u | `VCC` | `GND` | U1 の電源端子近くのパスコン |
| C2 | C | 0.1u | `VCC` | `GND` | U2 の電源端子近くのパスコン |
| C3 | C | 0.1u | `VCC` | `GND` | U3 の電源端子近くのパスコン |
| C4 | CP | 47u/16V | `VCC` | `GND` | J1 近くの電源平滑 |

## J1 — カードコネクタ（版 A、26 極）

| 端子 | 信号 |
|---:|---|
| 1 | `VCC` |
| 2 | `GND` |
| 3 | `PCK` |
| 4 | `GND` |
| 5 | `RST_n` |
| 6 | `PC_EN` |
| 7 | `PC_LD_n` |
| 8 | `GND` |
| 9 | `IR0` |
| 10 | `IR1` |
| 11 | `IR2` |
| 12 | `IR3` |
| 13 | `IR4` |
| 14 | `IR5` |
| 15 | `IR6` |
| 16 | `IR7` |
| 17 | `GND` |
| 18 | `PC0` |
| 19 | `PC1` |
| 20 | `PC2` |
| 21 | `PC3` |
| 22 | `PC4` |
| 23 | `PC5` |
| 24 | `PC6` |
| 25 | `PC7` |
| 26 | `GND` |

## ネット一覧

| ネット | 用途 | 接続先 |
|---|---|---|
| `CARRY` | 下位が F で H。上位の ENT へ | U1.15（RCO）、U2.10（ENT） |
| `CK_I` | 共通の CLK | U1.2（CLK）、U2.2（CLK）、U3.12（Q7） |
| `CLR_I_n` | 共通の CLR | U1.1（CLR）、U2.1（CLR）、U3.13（Q6） |
| `D0` | U1 用の分岐先下位 | U1.3（A）、U3.19（Q0） |
| `D1` | U1 用の分岐先下位 | U1.4（B）、U3.18（Q1） |
| `D2` | U1 用の分岐先下位 | U1.5（C）、U3.17（Q2） |
| `D3` | U1 用の分岐先下位 | U1.6（D）、U3.16（Q3） |
| `EN_I` | 共通の ENP | U1.7（ENP）、U2.7（ENP）、U3.15（Q4） |
| `GND` | グラウンド | U1.8（GND）、U2.8（GND）、U3.1（OE）、U3.10（GND）、C1.2（2）、C2.2（2）、C3.2（2）、C4.2（-）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ）、J1（コネクタ） |
| `IR0` | 分岐先。下位のみ U3 経由 | U3.2（D0）、J1（コネクタ） |
| `IR1` | 分岐先。下位のみ U3 経由 | U3.3（D1）、J1（コネクタ） |
| `IR2` | 分岐先。下位のみ U3 経由 | U3.4（D2）、J1（コネクタ） |
| `IR3` | 分岐先。下位のみ U3 経由 | U3.5（D3）、J1（コネクタ） |
| `IR4` | 分岐先。下位のみ U3 経由 | U2.3（A）、J1（コネクタ） |
| `IR5` | 分岐先。下位のみ U3 経由 | U2.4（B）、J1（コネクタ） |
| `IR6` | 分岐先。下位のみ U3 経由 | U2.5（C）、J1（コネクタ） |
| `IR7` | 分岐先。下位のみ U3 経由 | U2.6（D）、J1（コネクタ） |
| `LD_I_n` | 共通の LOAD | U1.9（LOAD）、U2.9（LOAD）、U3.14（Q5） |
| `PC0` | PMA への命令番地 | U1.14（QA）、J1（コネクタ） |
| `PC1` | PMA への命令番地 | U1.13（QB）、J1（コネクタ） |
| `PC2` | PMA への命令番地 | U1.12（QC）、J1（コネクタ） |
| `PC3` | PMA への命令番地 | U1.11（QD）、J1（コネクタ） |
| `PC4` | PMA への命令番地 | U2.14（QA）、J1（コネクタ） |
| `PC5` | PMA への命令番地 | U2.13（QB）、J1（コネクタ） |
| `PC6` | PMA への命令番地 | U2.12（QC）、J1（コネクタ） |
| `PC7` | PMA への命令番地 | U2.11（QD）、J1（コネクタ） |
| `PCK` | T3 終端で立ち上がる | U3.9（D7）、J1（コネクタ） |
| `PC_EN` | H で計数許可 | U3.6（D4）、J1（コネクタ） |
| `PC_LD_n` | L で同期ロード | U3.7（D5）、J1（コネクタ） |
| `RST_n` | L で非同期クリア | U3.8（D6）、J1（コネクタ） |
| `VCC` | 5 V 電源 | U1.10（ENT）、U1.16（VCC）、U2.16（VCC）、U3.11（LE）、U3.20（VCC）、C1.1（1）、C2.1（1）、C3.1（1）、C4.1（+）、J1（コネクタ） |

## 検査結果

- 警告なし
