# 停止と命令境界の位相保持

12 月 17 日の PH-HOLD 追加案は PHASE の選択を RUN、RUNSYNC の選択を EN と書き分けていた。[74x157 の定義](../hw/pinspec/74x157.json)で SEL が共通のため、[システム設計 5.2 節](../docs/design/SYSTEM.md#52-停止とローダd40)に EN を共用する案を記載した。T3 の次も停止中も T0 に戻る。命令の途中で STOP を要求しても T3 終端まで RUN を保持する。

- システム定義 0.8-draft に入力と出力の接続を追加。生成結果は 55 ブロック・73 信号・74 系 64 個 41 種、警告なし。変更された clock の SVG を再生成し、XML と PH-HOLD の表記を確認した。
- Wolfram Language 評価器で [verify_control.wl](../sim/verify_control.wl) の制御 1,024 条件と PH-HOLD の 5 状態 × 2 入力を照合。全項目が一致し、検査用コピーの EN を反転すると phaseHold が False になった。
- Python の sim/tests 59 件、うち test_structural の単独実行 3 件が成功。mul_nixie.asm は 67 命令で 00000143。

## 残課題

PHDEC の未使用側を使う案は論理モデルまで。型番とピン配置、実配線の遅延、実機の停止・再開は未検証。閲覧用清書図と設計資料 PDF はこの制御構成の追加を含まない。
