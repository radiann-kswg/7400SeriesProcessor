# bsel・io・ctrl・clk の代替品検討（2026-12-22）

元の [bsel](../../hw/cards/bsel/DESIGN.md) と [io](../../hw/cards/io/DESIGN.md) の型番で見積もる。組合せを変える案は以下。正本、シルク、製造データは未変更。個人の入手状況や購入数は含めない。

|場所|指定型番|比較結果|
|---|---|---|
|bsel U1|SN74AS157N|維持。B0〜3 の L 側に 8.1 mA 必要。[SN74ALS157AN](https://www.ti.com/lit/ds/symlink/sn74als157a.pdf#page=4) の 8 mA を超える。上位に回しても選択最大 24 ns で現行の 11 ns を見直す必要がある|
|bsel U2|SN74F157AN|[MC74F157AN](https://www.bitsavers.org/components/motorola/_dataBooks/1992_Motorola_FAST_and_LS_TTL_Data.pdf#page=106) は比較条件内。正極性、L/H 20/1 mA に対し 6.1/0.17 mA。データ上昇・下降 2〜6.5／2〜7 ns、選択 3.5〜11／3〜8 ns。現行の各範囲に入る。ICC 最大 23 mA。clk U6 は別に審査する|
|bsel U3|SN74ALS244CN|[SN74ALS244AN](https://tvsat.com.pl/PDF/S/SN74ALS244A_TI.pdf#page=2) を優先比較。B 入力 L/H 0.1 mA／20 µA は同じ。LED ごと最大試算 2.956 mA に対し 3 mA で H が 2.4 V 以上。常時有効・表示だけ、伝搬 3〜10 ns、ICC 最大 24 mA。SN74AS244N は L 出力時の ICC 最大が 90 mA で電源再計算が必要|
|io U1・U2|SN74F138N・SN74ALS138AN|維持。PM-B の H 保証 2.4 V は [TI SN74HC138N](https://www.ti.com/lit/ds/symlink/sn74hc138.pdf#page=4) の 4.5 V 時の VIH 3.15 V に届かない。他社 HC 品の直接置換も承認していない|
|io U3|SN74ALS244CN|維持。[SN74ALS244AN](https://tvsat.com.pl/PDF/S/SN74ALS244A_TI.pdf#page=3) の有効化 7〜20 ns、解放 2〜13 ns。IN 終了の差は 3＋2.7＋2−5.8＝1.9 ns の試算。ケーブル・配線差と RSEL 競合が未確認|

## 検証と未了

Motorola 1992 pp.4-67〜68、TI D2661 pp.2-277〜281、SDAS081C pp.4〜5、SCLS107G p.4 を目視照合。bsel U2・U3 と io U3 は両方の card.json で全 56 端子を比較。bsel U2 の選択・許可とデータ順、244 の両 OE、入出力の桁、電源端子に差なし。Wolfram でも 157 の選択論理と U2 の遅延 4 範囲の包含を確認。50 pF の規格値は実負荷時の保証に使わない。

候補は bsel U2 と U3 から試す。承認時は型番別の電気特性、負荷、電源、最短・最長経路、BOM とシルク、実装方向を再審査する。今回は部品比較だけで ERC・DRC は対象外。

## ctrl と clk の 74x05

TI の [SN74ALS05、N 外形（D2661、1983 年版 pp.2-13〜14）](https://bitsavers.computerhistory.org/components/ti/_dataBooks/1983_TI_ALS_AL_Logic_Circuits_Data_Book.pdf#page=35)と [SN74ALS05A、N 外形（SDAS190A pp.1〜2）](https://www.ti.com/lit/ds/symlink/sn74als05a.pdf)を原本画像で照合した。両者とも 14 ピン、反転 6 回路、オープンコレクタ。SN74 の 4.5〜5.5 V、0〜70 ℃で、出力 L は 8 mA 時 0.5 V 以下、開放時の漏れは最大 100 µA。入力 L/H の負荷は 0.1 mA / 20 µA。ICC の規格最大値の大きい側は旧品 3.8 mA、A 品 4.2 mA。

- **ctrl U12 は SN74ALS05N を代替候補にする。** 8 番から 13 番へ戻る HLT を含め出力先は表示だけ。card.json の D9〜13 をたどり、C・Z・RUN・A_VALID・PC_EN の 32 通りで点灯条件が順に C、Z、RUN、A_VALID、反転 PC_EN と一致。Wolfram でも確認した。設計書の VF 下限 1.6 V、抵抗 ±5% で LED 側は (5.25−1.6)/1.235＋5.25/9.5 ≈ 3.51 mA。HLT は L 最大 5.25/2.09＋0.1 ≈ 2.62 mA 以下、H 下限の試算は 4.75−0.12×2.31 ≈ 4.47 V。実装時に消灯と明るさを確認する。
- **clk U8 は SN74ALS05AN を維持する。** 6 番 DIV_I と 8 番 AUTO は U3 に届く。50 pF、2 kΩ で tPLH はどちらも 23〜54 ns、tPHL は旧品 7〜23 ns、A 品 4〜14 ns。旧品の最大値が 9 ns 大きく、現行の範囲を外れる。実負荷は R6 が 1.5 kΩ、R8 が 2.2 kΩ で、実波形の差を 9 ns と断定できない。

両カード各 14 端子の割当を照合。メーカーと刻印、電気特性を確認した TI 品に限る比較で、HC 品は対象外。正式採用・回路変更・製造データ更新は行っていない。
