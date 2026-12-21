# bsel 版 A の目視（2026-12-21）

12/20 統合本冊 7 頁と本体の J5 を拡大し、grilling で 3 項ずつ所有者が確認。8 章の 1〜5 を記録し、6 は端子番号と割付の図上確認だけを記録した。配線と図は cbe3c08 のまま。

- KiCad XML の bsel 121 端子と main 488 端子をカード定義に照合。J1 と J5 が 36 極すべて同順。ERC 違反 0。Wolfram Language で verify.wl の 6 判定がすべて真。test_bsel・test_wiring_sheets 計 8 件成功。
- pdf・emil-design-eng で bsel 6 頁の 5 個のチェックと空欄 1 個、再点検用チェックリスト 6 頁の全 6 行と「実測」表示を確認。

## 未了

実物の嵌合方向、両側の 1 番印、四者の突き合わせ、実負荷と PM-B の駆動条件。draft を維持。基板がないため DRC 未実施。
