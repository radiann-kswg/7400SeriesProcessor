# マザーボードの端子と結線　版 A

[割当と検査条件](J1.md)。`python -m scripts.j1_proposal` で生成。手編集しない。
NC は各端で独立した未接続。J11・J12 の偶数 28〜44 は GND 直結。

## 端子番号から探す

左端の始番に列の数を足す。例は J7 の始番 33、+5 が 38 番。

| 本体 | 相手 | 始番 | +0 | +1 | +2 | +3 | +4 | +5 | +6 | +7 |
|---|---|---:|---|---|---|---|---|---|---|---|
| J1 | alu8 | 1 | VCC | VCC | A0 | A1 | A2 | A3 | A4 | A5 |
| J1 | alu8 | 9 | A6 | A7 | GND | GND | B0 | B1 | B2 | B3 |
| J1 | alu8 | 17 | B4 | B5 | B6 | B7 | GND | GND | IR8 | IR9 |
| J1 | alu8 | 25 | IR10 | IR11 | M | CN_n | GND | GND | F0 | F1 |
| J1 | alu8 | 33 | F2 | F3 | F4 | F5 | F6 | F7 | COUT_n | VCC |
| J2 | mul | 1 | VCC | VCC | A0 | A1 | A2 | A3 | GND | GND |
| J2 | mul | 9 | B0 | B1 | B2 | B3 | GND | GND | P0 | P1 |
| J2 | mul | 17 | P2 | P3 | P4 | P5 | P6 | P7 | GND | GND |
| J3 | ram | 1 | VCC | VCC | IR0 | IR1 | IR2 | IR3 | WR_n | GND |
| J3 | ram | 9 | A0 | A1 | A2 | A3 | A4 | A5 | A6 | A7 |
| J3 | ram | 17 | GND | GND | DO0 | DO1 | DO2 | DO3 | DO4 | DO5 |
| J3 | ram | 25 | DO6 | DO7 | GND | GND | — | — | — | — |
| J4 | acc | 1 | VCC | GND | ACK | GND | R0 | R1 | R2 | R3 |
| J4 | acc | 9 | R4 | R5 | R6 | R7 | GND | A0 | A1 | A2 |
| J4 | acc | 17 | A3 | A4 | A5 | A6 | A7 | GND | — | — |
| J5 | bsel | 1 | VCC | GND | IR0 | IR1 | IR2 | IR3 | GND | IR4 |
| J5 | bsel | 9 | IR5 | IR6 | IR7 | GND | IR12 | GND | DO0 | DO1 |
| J5 | bsel | 17 | DO2 | DO3 | GND | DO4 | DO5 | DO6 | DO7 | GND |
| J5 | bsel | 25 | GND | B0 | B1 | B2 | B3 | GND | B4 | B5 |
| J5 | bsel | 33 | B6 | B7 | GND | VCC | — | — | — | — |
| J6 | rsel | 1 | VCC | GND | F0 | F1 | F2 | F3 | GND | F4 |
| J6 | rsel | 9 | F5 | F6 | F7 | GND | SEL_MUL | GND | P0 | P1 |
| J6 | rsel | 17 | P2 | P3 | GND | P4 | P5 | P6 | P7 | GND |
| J6 | rsel | 25 | IN | GND | R0 | R1 | R2 | R3 | GND | R4 |
| J6 | rsel | 33 | R5 | R6 | R7 | GND | ZERO_n | GND | GND | VCC |
| J7 | ctrl | 1 | VCC | GND | IR8 | IR9 | IR10 | IR11 | GND | IR12 |
| J7 | ctrl | 9 | IR13 | IR14 | IR15 | GND | T0_n | T2_n | T3_n | GND |
| J7 | ctrl | 17 | COUT_n | ZERO_n | RUN | RST_n | GND | EXTC5 | EXTC6 | EXTC7 |
| J7 | ctrl | 25 | GND | M | CN_n | SEL_MUL | IN | GND | INRD_n | WR_n |
| J7 | ctrl | 33 | OSTB_n | PC_EN | PC_LD_n | GND | ACK | PCK | GND | VCC |
| J8 | pc | 1 | VCC | GND | PCK | GND | RST_n | PC_EN | PC_LD_n | GND |
| J8 | pc | 9 | IR0 | IR1 | IR2 | IR3 | IR4 | IR5 | IR6 | IR7 |
| J8 | pc | 17 | GND | PC0 | PC1 | PC2 | PC3 | PC4 | PC5 | PC6 |
| J8 | pc | 25 | PC7 | GND | — | — | — | — | — | — |
| J9 | clk | 1 | VCC | GND | MAN | GND | STEP_SW | RESET_SW | GND | FREQ |
| J9 | clk | 9 | GND | RUN_SW | GND | RUN | GND | RST_n | GND | T0_n |
| J9 | clk | 17 | GND | T2_n | GND | T3_n | GND | VCC | — | — |
| J10 | pmem | 1 | VCC | GND | PC0 | PC1 | PC2 | PC3 | GND | PC4 |
| J10 | pmem | 9 | PC5 | PC6 | PC7 | GND | LA0 | LA1 | LA2 | LA3 |
| J10 | pmem | 17 | GND | LA4 | LA5 | LA6 | LA7 | GND | RUN | PWE_n |
| J10 | pmem | 25 | LOE_n | GND | PD0 | PD1 | PD2 | PD3 | GND | PD4 |
| J10 | pmem | 33 | PD5 | PD6 | PD7 | GND | PD8 | PD9 | PD10 | PD11 |
| J10 | pmem | 41 | GND | PD12 | PD13 | PD14 | PD15 | GND | IR0 | IR1 |
| J10 | pmem | 49 | IR2 | IR3 | GND | IR4 | IR5 | IR6 | IR7 | GND |
| J10 | pmem | 57 | IR8 | IR9 | IR10 | IR11 | GND | IR12 | IR13 | IR14 |
| J10 | pmem | 65 | IR15 | GND | T0_n | RST_n | GND | LBUF_n | GND | VCC |
| J10 | pmem | 73 | RESET_SW | GND | NC | GND | — | — | — | — |
| J11 | io | 1 | VCC | GND | VCC | GND | IR8 | GND | IR9 | GND |
| J11 | io | 9 | IR10 | GND | IR11 | GND | INRD_n | GND | OSTB_n | GND |
| J11 | io | 17 | A0 | GND | A1 | GND | A2 | GND | A3 | GND |
| J11 | io | 25 | A4 | GND | A5 | GND | A6 | GND | A7 | GND |
| J11 | io | 33 | R0 | GND | R1 | GND | R2 | GND | R3 | GND |
| J11 | io | 41 | R4 | GND | R5 | GND | R6 | GND | R7 | GND |
| J11 | io | 49 | EXTC5 | GND | EXTC6 | GND | EXTC7 | GND | VCC | GND |
| J11 | io | 57 | VCC | GND | VCC | GND | — | — | — | — |
| J12 | loader | 1 | VCC | GND | LA0 | GND | LA1 | GND | LA2 | GND |
| J12 | loader | 9 | LA3 | GND | LA4 | GND | LA5 | GND | LA6 | GND |
| J12 | loader | 17 | LA7 | GND | LOE_n | GND | PWE_n | GND | LBUF_n | GND |
| J12 | loader | 25 | PD0 | GND | PD1 | GND | PD2 | GND | PD3 | GND |
| J12 | loader | 33 | PD4 | GND | PD5 | GND | PD6 | GND | PD7 | GND |
| J12 | loader | 41 | PD8 | GND | PD9 | GND | PD10 | GND | PD11 | GND |
| J12 | loader | 49 | PD12 | GND | PD13 | GND | PD14 | GND | PD15 | GND |
| J12 | loader | 57 | RUN_SW | GND | RUN | GND | NC | GND | VCC | GND |
| J13 | panel | 1 | VCC | GND | MAN | GND | STEP_SW | GND | RESET_SW | GND |
| J13 | panel | 9 | FREQ | GND | — | — | — | — | — | — |

## J11・J12 の予約用途

版 A では全て GND。番号が 1 小さい奇数信号を観測するときの帰路とする。候補を駆動しない。

| 偶数 | J11 帰路 | J11 改版時の候補と条件 | J12 帰路 | J12 改版時の候補と条件 |
|---:|---|---|---|---|
| 28 | A5 | 局種 ID0・先頭局の固定値 | PD1 | 機種 ID0・固定ストラップ |
| 30 | A6 | 局種 ID1・識別表の確定後 | PD2 | 機種 ID1・識別表の確定後 |
| 32 | A7 | 局種 ID2・未装着の符号を除く | PD3 | 機種 ID2・未装着の符号を除く |
| 34 | R0 | 装着通知・末端局だけで検出 | PD4 | 装着通知・断線時は未装着 |
| 36 | R1 | 異常通知・保護回路の試験後 | PD5 | 書込保護表示・保護回路は別系統 |
| 38 | R2 | 保守要求・停止時の読取り専用 | PD6 | 操作中表示・WI 完了まで保持 |
| 40 | R3 | 使用中・局選択との整合確認後 | PD7 | 読戻し一致・READ 整定後 |
| 42 | R4 | 電源正常・逆給電防止後 | PD8 | 異常表示・解除条件の確定後 |
| 44 | R5 | 自己試験結果・出力を禁止して試験 | PD9 | 保守要求・停止確認後だけ読む |

## 信号名から探す

計 125 信号。J番号.端子番号は本体側。同じ端子の再掲は送受両用を表す。
複数の送り元は同時駆動を意味しない。駆動条件は割当の本文を参照。

| 信号 | 駆動元・接点 | 受け側 |
|---|---|---|
| `A0` | J4.14 | J1.3、J2.3、J3.9、J11.17 |
| `A1` | J4.15 | J1.4、J2.4、J3.10、J11.19 |
| `A2` | J4.16 | J1.5、J2.5、J3.11、J11.21 |
| `A3` | J4.17 | J1.6、J2.6、J3.12、J11.23 |
| `A4` | J4.18 | J1.7、J3.13、J11.25 |
| `A5` | J4.19 | J1.8、J3.14、J11.27 |
| `A6` | J4.20 | J1.9、J3.15、J11.29 |
| `A7` | J4.21 | J1.10、J3.16、J11.31 |
| `B0` | J5.26 | J1.13、J2.9 |
| `B1` | J5.27 | J1.14、J2.10 |
| `B2` | J5.28 | J1.15、J2.11 |
| `B3` | J5.29 | J1.16、J2.12 |
| `B4` | J5.31 | J1.17 |
| `B5` | J5.32 | J1.18 |
| `B6` | J5.33 | J1.19 |
| `B7` | J5.34 | J1.20 |
| `IR8` | J10.57 | J1.23、J7.3、J11.5 |
| `IR9` | J10.58 | J1.24、J7.4、J11.7 |
| `IR10` | J10.59 | J1.25、J7.5、J11.9 |
| `IR11` | J10.60 | J1.26、J7.6、J11.11 |
| `M` | J7.26 | J1.27 |
| `CN_n` | J7.27 | J1.28 |
| `F0` | J1.31 | J6.3 |
| `F1` | J1.32 | J6.4 |
| `F2` | J1.33 | J6.5 |
| `F3` | J1.34 | J6.6 |
| `F4` | J1.35 | J6.8 |
| `F5` | J1.36 | J6.9 |
| `F6` | J1.37 | J6.10 |
| `F7` | J1.38 | J6.11 |
| `COUT_n` | J1.39 | J7.17 |
| `P0` | J2.15 | J6.15 |
| `P1` | J2.16 | J6.16 |
| `P2` | J2.17 | J6.17 |
| `P3` | J2.18 | J6.18 |
| `P4` | J2.19 | J6.20 |
| `P5` | J2.20 | J6.21 |
| `P6` | J2.21 | J6.22 |
| `P7` | J2.22 | J6.23 |
| `IR0` | J10.47 | J3.3、J5.3、J8.9 |
| `IR1` | J10.48 | J3.4、J5.4、J8.10 |
| `IR2` | J10.49 | J3.5、J5.5、J8.11 |
| `IR3` | J10.50 | J3.6、J5.6、J8.12 |
| `WR_n` | J7.32 | J3.7 |
| `DO0` | J3.19 | J5.15 |
| `DO1` | J3.20 | J5.16 |
| `DO2` | J3.21 | J5.17 |
| `DO3` | J3.22 | J5.18 |
| `DO4` | J3.23 | J5.20 |
| `DO5` | J3.24 | J5.21 |
| `DO6` | J3.25 | J5.22 |
| `DO7` | J3.26 | J5.23 |
| `ACK` | J7.37 | J4.3 |
| `R0` | J6.27、J11.33 | J4.5、J6.27 |
| `R1` | J6.28、J11.35 | J4.6、J6.28 |
| `R2` | J6.29、J11.37 | J4.7、J6.29 |
| `R3` | J6.30、J11.39 | J4.8、J6.30 |
| `R4` | J6.32、J11.41 | J4.9、J6.32 |
| `R5` | J6.33、J11.43 | J4.10、J6.33 |
| `R6` | J6.34、J11.45 | J4.11、J6.34 |
| `R7` | J6.35、J11.47 | J4.12、J6.35 |
| `IR4` | J10.52 | J5.8、J8.13 |
| `IR5` | J10.53 | J5.9、J8.14 |
| `IR6` | J10.54 | J5.10、J8.15 |
| `IR7` | J10.55 | J5.11、J8.16 |
| `IR12` | J10.62 | J5.13、J7.8 |
| `SEL_MUL` | J7.28 | J6.13 |
| `IN` | J7.29 | J6.25 |
| `ZERO_n` | J6.37 | J7.18 |
| `IR13` | J10.63 | J7.9 |
| `IR14` | J10.64 | J7.10 |
| `IR15` | J10.65 | J7.11 |
| `T0_n` | J9.16 | J7.13、J10.67 |
| `T2_n` | J9.18 | J7.14 |
| `T3_n` | J9.20 | J7.15 |
| `RUN` | J9.12 | J7.19、J10.23、J12.59 |
| `RST_n` | J9.14 | J7.20、J8.5、J10.68 |
| `EXTC5` | J11.49 | J7.22 |
| `EXTC6` | J11.51 | J7.23 |
| `EXTC7` | J11.53 | J7.24 |
| `INRD_n` | J7.31 | J11.13 |
| `OSTB_n` | J7.33 | J11.15 |
| `PC_EN` | J7.34 | J8.6 |
| `PC_LD_n` | J7.35 | J8.7 |
| `PCK` | J7.38 | J8.3 |
| `PC0` | J8.18 | J10.3 |
| `PC1` | J8.19 | J10.4 |
| `PC2` | J8.20 | J10.5 |
| `PC3` | J8.21 | J10.6 |
| `PC4` | J8.22 | J10.8 |
| `PC5` | J8.23 | J10.9 |
| `PC6` | J8.24 | J10.10 |
| `PC7` | J8.25 | J10.11 |
| `MAN` | J13.3 | J9.3 |
| `STEP_SW` | J13.5 | J9.5 |
| `RESET_SW` | J10.73、J13.7 | J9.6 |
| `FREQ` | J13.9 | J9.8 |
| `RUN_SW` | J12.57 | J9.10 |
| `LA0` | J12.3 | J10.13 |
| `LA1` | J12.5 | J10.14 |
| `LA2` | J12.7 | J10.15 |
| `LA3` | J12.9 | J10.16 |
| `LA4` | J12.11 | J10.18 |
| `LA5` | J12.13 | J10.19 |
| `LA6` | J12.15 | J10.20 |
| `LA7` | J12.17 | J10.21 |
| `PWE_n` | J12.21 | J10.24 |
| `LOE_n` | J12.19 | J10.25 |
| `PD0` | J10.27、J12.25 | J10.27 |
| `PD1` | J10.28、J12.27 | J10.28 |
| `PD2` | J10.29、J12.29 | J10.29 |
| `PD3` | J10.30、J12.31 | J10.30 |
| `PD4` | J10.32、J12.33 | J10.32 |
| `PD5` | J10.33、J12.35 | J10.33 |
| `PD6` | J10.34、J12.37 | J10.34 |
| `PD7` | J10.35、J12.39 | J10.35 |
| `PD8` | J10.37、J12.41 | J10.37 |
| `PD9` | J10.38、J12.43 | J10.38 |
| `PD10` | J10.39、J12.45 | J10.39 |
| `PD11` | J10.40、J12.47 | J10.40 |
| `PD12` | J10.42、J12.49 | J10.42 |
| `PD13` | J10.43、J12.51 | J10.43 |
| `PD14` | J10.44、J12.53 | J10.44 |
| `PD15` | J10.45、J12.55 | J10.45 |
| `LBUF_n` | J10.70 | J12.23 |
