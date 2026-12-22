# D36　同じ番号で併用する型番の比較（2026-12-22）

`python logic_options.py 未作成のCSVパス` で番号・位置・元案・候補・駆動元・入力の種類を出す。hw/cards、操作部、電源入口、ニキシー走査と絶縁、[入力選択後に保持する表示案](hex_mux.md)を各 1 式で計数。表示旧案、単体治具、未統合の D50 回路は重ねない。2 個以上使う 22 番号 73 位置。比較上の同一表記は 74x181 だけ。74F151、74F175、74HC541AP などは完全型番の確認が残り、同一ファミリの別型番や外部カードでの D36 の判断も残る。正式な回路・シルク・BOM は未変更。

## 157・138・244 の 15 位置

|番号|位置の順|候補の順|
|---|---|---|
|157|bsel U1 / U2、clk U6|SN74AS157N / MC74F157AN、SN74F157AN|
|157|pmem U1 / U2、nixie_scan U14|SN74HCT157N / CD74ACT157E、SN74ALS157AN|
|157|hex_mux U13 / U14|SN74AHCT157N / CD74HCT157E|
|138|io U1 / U2、hex_mux U8|SN74F138N / CD74ACT138E、SN74HCT138N|
|244|bsel U3、io U3、pmem U3 / U4|SN74AHCT244N、SN74ALS244AN、SN74LS244N / CD74ACT244E|

- [bsel](../../hw/cards/bsel/DESIGN.md) の表示を [AHCT244](https://www.ti.com/lit/ds/symlink/sn74ahct244.pdf#page=5) にすると 2.96 mA/灯に対し 8 mA の比較。入力を 1 µA としても下位の L 負荷は 8.1 − 0.1 + 0.001 = 8.001 mA。8 mA 品に任せず AS を残す。上位は [MC74F157AN の比較](substitution.md)に従う。CLK の最短経路は変えない。
- [io](../../hw/cards/io/DESIGN.md) の IN は U1 の F を残す。U3 を ALS244AN にすると IN 開始 9.2〜27.5 ns、終了 4.7〜21 ns。同時起点の保持比較は 3 + 2.7 + 2 − 5.8 = 1.9 ns。2 ns 不利で −0.1 ns。配線差、RSEL と非重複の保証は未了。
- OUT は [CD74ACT138E](https://www.ti.com/lit/ds/symlink/cd74act138.pdf#page=5) の G2 から Y が 2.7〜9.5 ns（±0.5 V、50 pF、−40〜85 ℃）。L 幅の目減り最大 6.8 ns から OSTB_n の L は 3.3 + 6.8 = 10.1 ns 以上に配線差を加える。CLK が早まるので A のセットアップ・保持と J3 の 5 ns/V を再検証。FN 先行 45 ns の目標は維持。
- 表示 U8 は RUN を TTL から受ける。4.7 kΩ のプルアップだけで HC の H を仮定しない。[SN74HCT138N](https://www.ti.com/lit/ds/symlink/sn74hct138.pdf#page=5) は 4.5 V・50 pF で選択最大 45 ns、許可最大 42 ns。HCT の入力電流規格はレール条件。消灯時間と NB の競合は未保証。[AHCT138](https://www.ti.com/lit/ds/symlink/sn74ahct138.pdf#page=6) は同資料 SCLS266O p.6 に II の単位が mA とあり、µA と読み替えない。
- [pmem](../../hw/cards/pmem/DESIGN.md) の上位を [ACT244](https://www.ti.com/lit/ds/symlink/cd74act244.pdf#page=8) にする場合、IR11 は U7 と io U2 を各 1 µA で試算して 24 − (16.4 − 0.1 + 0.001 + 0.553 + 0.6 + 0.001) = 6.545 mA 残る。PCK から上位までの最大値の比較は 95.4 + 55 + 8.7 = 159.1 ns。追加負荷、最短保持、D50 は未了。

## 74・240 と周辺

- [前案](mix74.md)の ctrl U4 を HCT に変えると、最小遅延を 0 とした ARC の途中比較が 0 + 2.5 − 4.8 = −2.3 ns。元の ALS は +2.7 ns。U4 は維持、U13 を CD74HCT74E にして ACK の両幅 23 ns、リセット解除 8 ns を確認する。
- [clk U5 を ACT74](https://www.ti.com/lit/ds/symlink/sn74act74.pdf#page=5) にすると、上記 U13 と合わせ RST_n は 3.803 − 3 × 0.4 + 3 × 0.001 = 2.606 mA の試算。位相帰還は 13 + 2 × 38 + 11 + 3.5 = 103.5 ns（U7 は室温試験点）。RUN↓ が Q2↓ より 11.5 − 3.6 = 7.9 ns 先行し得る。STOP と分岐、pc ⑦ は未合格。
- nixie_scan U9 を [ACT11](https://www.ti.com/lit/ds/symlink/sn74act11.pdf#page=6)、U15 を TC74HC74AP にする比較では OSC の L に 60 + 10.5 + 19 = 89.5 ns と配線差が必要。H 側は BLANK から桁消灯まで未確定。pmem U6/U7 の HCT/AHCT240 は最大 32/9.5 ns の表示分岐。直列に加えない。
- 絶縁 U20/U21 を [SN74ACT240N](https://www.ti.com/lit/ds/symlink/sn74act240.pdf#page=6) と [CD74ACT240E](https://www.ti.com/lit/ds/symlink/cd74act240.pdf#page=8) で比較。切断最大は各表で 11.5/12.2 ns。どちらも ACT。同時駆動の合計、光結合の遅れと[電流不足の条件](entry_load.md)が残る。高圧通電は保留。

## 調達と検査

- TTL 受けは HCT・AHCT・ACT を先に照合。CMOS レベルを保証できる場合は HC・AC も比較する。入手性は DIP の完全型番・メーカーごとの現廃と小口販売で判定する。[Mouser の ACT74](https://www.mouser.jp/en/ProductDetail/Texas-Instruments/SN74ACT74N?qs=6aLkNDRfRUbI6DFYpMiI4Q%3D%3D)・[DigiKey の ACT244](https://www.digikey.jp/ja/products/detail/texas-instruments/CD74ACT244E/375618) は掲載例。数量・納期の確約なし。
- `test_logic_options.py` 3 件、表示試験 3 件、sim/tests 182 件が成功。Wolfram Language で制御 1,024 組と入出力 256 組が一致。G1 固定で 2 件検出。157 選択の 16 組と負荷、時間差の式も照合。
- KiCad 10.0.9 の一時コピーで io / bsel / pmem / clk / nixie_scan / hex_mux の順に XML 295 / 121 / 493 / 224 / 447 / 617 端子で差分 0。ERC エラー 0。外部ライブラリ card 未登録の警告は各 41 / 17 / 76 / 46 / 51 / 96 件。WSL の代替フォントで外観は未判定。前段 8 図（元案と比較図を含む、重複加算不可）も 3,032 端子差分 0、同警告 517 件。基板変更なし、DRC 未実施。
