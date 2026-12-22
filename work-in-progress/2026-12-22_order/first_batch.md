# D128・132　先行基板の変更範囲（2026-12-22）

[型番候補](../2026-12-22_ic_mix.md)のうち、先行 8 枚は入手性と電気条件を満たすものから決める。acc・alu8・ram・rsel・mul はこの検討で型番を変えない。reg8_574 の U1 は SN74ABT574AN のまま実型番を明記した（c746c2d）。42 端子に接続差なし。

## bsel P4 の再審査用差分

P3 の [回路解説](../../hw/cards/bsel/DESIGN.md) と reviewed は P3 に限定。D128 の比較版は draft。U1 は SN74AS157N を維持、U2・U3 の配線を維持して型番と資料を変更した。回路図の比較版 SHA-256 先頭は c5169440e59b。現行の card.json や製造 ZIP はこの変更の対象外。

- U2 は [Motorola MC74F157AN](https://www.bitsavers.org/components/motorola/_dataBooks/1992_Motorola_FAST_and_LS_TTL_Data.pdf#page=106) の 4-67・68。1 番 S は IR12、15 番の負論理 E は GND。I0 が即値、I1 が RAM。S から出力まで最大 11 ns、入力から最大 7 ns（0〜70 ℃、5 V ±10%、50 pF）。実装容量を別に確認する。
- U3 は [TI SN74AHCT244N](https://www.ti.com/lit/ds/symlink/sn74ahct244.pdf#page=3) の 1・3・8 頁。1 番と 19 番の OE はどちらも GND。B0〜7 を順に BA0〜7 へ非反転で出力。SCLS228O の 7.2 節の図にある DIR は 1 頁の簡略図、図 4-1、表 4-1、表 7-1 と一致せず、配線根拠に使わない。LED 電流の比較上限は (5.25−1.6) / (1300 × 0.95) ≈ 2.96 mA。実 LED の VF、温度と電源負荷は未確定。

旧比較図で型番別の出典が欠けていたため、生成器が汎用番号の出典を表示していた。74x157・74x244 の device_sources に 2 件追加し、16＋20 端子と資料番号を照合した。一時コピーで再生成した P4 配線表は U1 の出典を維持し U2・U3 を訂正。bsel P3・clk・io・pmem の配線表は差分なし。回路図は変更なし。比較時の標準図・配線図は kicad-engineering の ERC ともエラー・警告 0。両図と 121 端子が一致。PCB 担当の比較版報告は 17 部品・121 端子一致、DRC 違反・未配線 0。今回の出典追加では DRC を再実行していない。

## 未了

- P4 は部品の入手性、駆動余裕、配線負荷、上位ビットの時間、表示電流、シルクの再確認と所有者 DR を経て判定。旧版の DESIGN.md を P4 の承認には使わない。
- io は U2 CD74ACT138E・U3 SN74ALS244AN を比較に限る。[IN 終端の保持案](turnaround.md)は仮の到着差 20 ns で、取込み後の R 保持 12.19 ns、外部解放から命令更新開始まで 74.30 ns。起動・停止・実配線、OUT 8 の CLK とデータ、OE の勾配が未確認。発注は保留。
