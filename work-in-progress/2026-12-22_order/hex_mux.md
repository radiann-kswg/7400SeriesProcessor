# 16 進表示の入力選択と保持（D115 比較回路、2026-12-22）

[hex_view2](../2026-12-22_hex_view2/DESIGN.md) の J1・J2、字形・桁順を保ち、IC を 15 個から 17 個にする案。正式 BOM・製造データは未変更。

元案で 2 組の出力を切り替える際、[AHCT74](https://www.ti.com/lit/ds/symlink/sn74ahct74.pdf#page=5) の Q の伝搬を 1〜10 ns、[HCT574](https://www.ti.com/lit/ds/symlink/sn74hct574.pdf#page=6) の切断を最大 38 ns、導通最小を未規定のため 0 とすると、10 + 38 − 1 = 47 ns 分の競合を排除できない。実測値ではなく、各表の試験点を組み合わせた例。

比較案では WR=L で PD、H で LD を選ぶ。HD の各線は 574 の出力 1 本に限る。U15 は初回表示までの消灯だけを担当。257 の出力許可は両方とも常時有効。個別の桁選択用バス NB は別に審査する。

|ビット|選択部|最大 ns|保持部|セットアップ / ホールド ns|
|---|---|---:|---|---:|
|0〜3|[SN74AHCT157N](https://www.ti.com/lit/ds/symlink/sn74ahct157.pdf#page=5)|12|[SN74HC574N](https://www.ti.com/lit/ds/symlink/sn74hc574.pdf#page=5)|25 / 5|
|4〜7|[CD74HCT157E](https://www.ti.com/lit/ds/symlink/cd74hct157.pdf#page=5)|36|同上|25 / 5|
|8〜11|[SN74HCT257N](https://www.ti.com/lit/ds/symlink/sn74hct257.pdf#page=5)|38|[SN74AHCT574N](https://www.ti.com/lit/ds/symlink/sn74ahct574.pdf#page=5)|3.5 / 1.5|
|12〜15|[CD74HCT257E](https://www.ti.com/lit/ds/symlink/cd74hct257.pdf#page=5)|48|同上|3.5 / 1.5|

- 4.5 V 系・50 pF 条件の試算。U9 の 2 段を最大 62 ns、最小 0 ns と置いた。SHOW 前は max(25, 12+25, 36+25, 38+3.5, 48+3.5) = 61 ns、後は 62+5 = 67 ns。[U10](https://www.ti.com/lit/ds/symlink/sn74hct273.pdf#page=5) の H/L 幅 25 ns に対し入力の各幅は 62+25 = 87 ns。配線差と追加負荷は別。前 50 ns 案は不足。前後と H/L 各 100 ns を比較条件とする。
- PD に HC を直結しない。SHOW と RUN は HC14 と HC138 のそれぞれの H 条件が必要。INIT_n の解除、桁選択時の 240 の同時駆動、電流・負荷、未駆動時の NB、外形と D36（257 はともに HCT）は未了。
- `python test_hex_mux.py` 3 件。Wolfram Language で WR・PD・LD 1 ビットの 8 組が選択式と一致し、61 / 67 / 87 ns も一致。元の check_hex.py の一時コピーに 157・257 の選択を追加し、安定後の表示 484 組、保持中の変化 1,936 回、RUN・J2 開放時の消灯を確認。伝搬中のグリッチと実機は対象外。
- `python hex_mux.py 出力先` で新しい hex_mux に比較図と card.json を作る。KiCad 10.0.9 の一時コピーで ERC エラー 0、外部ライブラリ card 未登録の警告 96、XML 617 端子の差分 0。生成器の MX/HD の駆動元判定は別途ピン表と試験で補った。基板は未作成で DRC 未実施。
