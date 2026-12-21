# 2026-12-21　版 A の 15 図でシンボルと端子を照合

基準 cbe3c08。[基板化前の確認](https://github.com/radiann-kswg/7400SeriesProcessor/issues/10)で回路図を検査した。回路・配線は不変。

- Windows 版 kicad-engineering の probe は KiCad 10.0.9。カードごとの一時コピーで erc を実行。HKCU 設定保存警告あり。プロジェクト外の新規出力先で JSON と終了値を確認した。
- 11 図は終了 0。他の 4 図は終了 5、エラー 0、lib_symbol_issues が alu8 9 件、mul 7 件、ram 9 件、reg8_574 2 件。4 図に同カードの配線図用プロジェクトと同じ最小設定・ライブラリ表を置き、[生成器](../scripts/gen_card.py)で正本から専用ライブラリを生成。配線表・回路図は差分なし。4 図を再検査して全て終了 0。全 15 図で生成警告・ERC エラー・警告・集計除外 0。報告先識別子 ccp8-20261221-d38-318795a1 と末尾 -libs。
- 別の一時コピー（末尾 -xml）で各図を sch export netlist --format kicadxml で出力。load_card・check_card と全接続口、境界図 X1 を展開し部品集合、参照記号・端子番号・ネット名、NC の単独性を比較。全 15 図、図中の 316 要素・2,723 端子（NC 63）で不一致 0。mul は 7 要素・71 端子。境界を含む集計は実装数量には使わない。
- J1 の 9 試験と Python 全 176 試験が成功。Wolfram Language 評価器で verify_control.wl の OP・FN・C・Z 全 1,024 条件と T0〜次の T0 が一致。旧 INRD_n に戻すと 64 条件不一致（先頭 OP=14、FN=C=Z=0、実際 01110、期待 10001）。

## 未了

- 所有者の目視 DR、実部品との照合、カード間のタイミング、電源と実測。PCB は未作成のため基板 DRC・回路図との照合・製造検査は未実施。
