# 7400sCCP8 の進捗

2026-12-21　詳細設計中（Phase 2）。**12 月 23 日（水）は独立カードの試作可否を判断する目標日。発注承認は 0 枚。** [要件 D14・D20・D38・D44](../docs/REQUIREMENTS.md) と各 [card.json](../hw/cards/) を優先する。

## 図面から発注まで

[版 A の目視 DR](2026-12-21_quad_results.md) は全 15 図に本人回答あり。補足 4 項目を含む 98 項目を四者で照合し、確定 83、現物・測定待ち 14、設計未了 1、不一致 0。回路審査は **core 6/10 と io の計 7 枚が reviewed**。残る 8 定義は draft。

| 対象 | 済んだこと | 次の担当と確認 |
|---|---|---|
| [mul・alu8・ram・acc・rsel](2026-12-21_reviewed_five.md) | reviewed。旧版 P0 の [製造データ照合](2026-12-21_pcb_audit.md)で 540 端子、めっき穴 605・非めっき穴 20 を確認 | Claude が支柱座面・シルクを改版。Codex が [型番と試験印字](2026-12-21_silkscreen.md)、穴・端子・外形・DRC と出力を再照合。旧 ZIP は発注に使わない |
| [bsel・io](2026-12-21_reviewed_bsel_io.md) | 追加 2 枚が reviewed（9309bca）。io は後段なし、J3 は規定の 574、J4 は高インピーダンス観測 | Claude が基板化。Codex は bsel の J1、io の J1〜3 と型番表示を確認。実機 7 項目は組立時 |
| [pc](2026-12-21_pc_review.md)・[pmem](2026-12-21_d50_delay.md) | 本人が現行図を確認。pc ⑦ は設計未了 | Codex が分岐と停止の同時発生で PCK↑ 後 11.4 ns ＋配線差の保持を保証する回路と計算をそろえ、四者で再審査。D50 は下記 |
| [clk](2026-12-21_clk_review.md)・[ctrl](2026-12-21_ctrl_review.md) | 図面確認済み。制御式の 1,024 条件で不一致 0 | 非同期入力、停止・再開、各ストローブと書込み保護を接続先と再検証。JP1 は通電前に短絡片 1 個を確認 |
| [reg8_574](2026-12-21_reg8_review.md) | 補足 4 項目を確認 | 独立の DR 資料と実装条件をそろえ審査。io の判定とは別 |
| main・loader_port・panel_port | [版 A の接続](2026-12-21_pcb_plan.md)を確認 | 本体の電源・取付寸法とローダ制御器を確定。操作部の仮想 X1 は接点・つまみ・抵抗の実回路へ。境界図のまま基板化しない |

## 全体設計を止める事項

- [29 信号の書込み保護](2026-12-21_pmem_guard29.md)は、許可送出後に断線しても、異常が届く前に WE_n が下がり得る。D50 は断線時点を基準とし、検出時点へ緩和しない。版 A で PANEL_OK は未採用。本体 J10.75 と J12.61 は互いに独立の NC。
- D51〜D82 は決定した動作と実装を分ける。異常・番地・期待値の保持、再照合、再登録、手動解除、PC 初期化と READY の回路、保持電源と過渡条件が残る。変更した端子から目視・論理・電気条件を再審査する。
- core は 46 実型番 55 個、io・reg8_574 込みで 49 実型番 59 個の暫定集計。core と io の電源小計は約 2.44 A。ローダ等を加えた BOM、5 V 電源容量と給電経路は未確定。

## 次の判定と Issue

| 時期・Issue | 判定と作業 |
|---|---|
| 12 月 21 日 [#7](https://github.com/radiann-kswg/7400SeriesProcessor/issues/7)・[#8](https://github.com/radiann-kswg/7400SeriesProcessor/issues/8) | 両方完了。#7 の 3 枚は版 A の目視を終了。現物確認を残す。#8 の共通残件は #9 で追う |
| 12 月 22 日（火） [#9](https://github.com/radiann-kswg/7400SeriesProcessor/issues/9) | Claude と Codex が J1 の向き、非対称な M3 穴と座面、こて先の空間、シルクを確認。Muse は同じ版・外形・数量で分割案と価格を比較。全点手はんだ、IC 全数ソケット |
| 12 月 23 日（水） [#10](https://github.com/radiann-kswg/7400SeriesProcessor/issues/10) | 裸基板の製造費と送料を第 1 弾の全回で通算し 45,000 円以内。部品費は別。対象ごとに ORDER.md・製造 ZIP・見積版を一致させ、分割と発注は所有者が判断。不足があれば対象を保留し再判定日を記録 |
| 12 月 31 日 [#13](https://github.com/radiann-kswg/7400SeriesProcessor/issues/13)・#9 | 全体の回路、BOM、技術検証と未決事項を再判定。先行試作の成立だけで全体を完了にしない |
| 2027 年 | 1 月の基板受取を目標に、[#11](https://github.com/radiann-kswg/7400SeriesProcessor/issues/11) で 3 月の組立・単体確認、[#12](https://github.com/radiann-kswg/7400SeriesProcessor/issues/12) で 4 月 3 日までの結合・デモを追う |

## 未了

改版後の製造検査・実寸・見積もり・分割判断と全体設計の残件がある。更新時は対象版と証拠を各行に残し、対応した Issue の完了項目のみチェックする。実測を伴う項目は測定値が出るまで残す。
