# 2026-12-15　acc カードの清書図と LED 図の更新

伝言板 `_agent-messages/2026-12-15_7400SeriesProcessor_acc-led.md` の依頼に応じ、acc カードの設計（[DESIGN.md](../hw/cards/acc/DESIGN.md)、[card.json](../hw/cards/acc/card.json)）と LED-A の型番変更（[システム定義](../hw/system.json) 0.5-draft）を閲覧用の図に反映した。正本のデータ・回路・試験は変更していない。

## 図

- Claude Design のキャンバス「7400sCCP8 アーキテクチャ図」の Leds で、acc の駆動欄を 74x540 から 74x240 に直した。書き出した [arch_leds.png](../docs/design/images/arch_leds.png) と旧版の画素差は、その文字の範囲だけ。
- 同じキャンバスに頁「acc カード」を足し、AccContext（つながるカードと中の構成: R → U1 74ALS374A、ACK の立ち上がりで A を保持 → U2 74ALS240A → 黄 LED 8 個）と AccJ1（接続口 J1 の 22 極を番号順）を描いた。書き出しは [acc_context.png](../docs/design/images/acc_context.png) と [acc_j1.png](../docs/design/images/acc_j1.png)。J1 の極割り当ては card.json の暫定案どおり。
- 図の一覧は [images/README.md](../docs/design/images/README.md) に追記した。[README](../README.md) と [システム設計](../docs/design/SYSTEM.md) の「図の acc の駆動欄は更新待ち」の注記は削除した。
- acc カードの DESIGN.md の冒頭に清書図へのリンクを、[acc の handout 定義](../docs/handouts/acc.json) に表紙と図 1-1・図 3-1 を加えた。

## 組版

- `python scripts/build_handout.py acc --out .private\docs-PDF --archive` は [ok]、13 頁。表紙・3 頁（図 1-1）・8 頁（図 3-1）を目視した。
- `python scripts/build_handout.py 7400sCCP8_design --out .private\docs-PDF --archive` は [ok]、54 頁。31 頁の 7.3 LED が新しい図で、本文に「更新待ち」が残っていないことを確かめた。

## 未了

- J1 の極割り当てが確定したら AccJ1 を直して書き出し直す。
