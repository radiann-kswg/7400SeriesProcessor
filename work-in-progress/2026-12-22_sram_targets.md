# 2026-12-22　SRAM の機種指定と部品照合

所有者指定に従い、hw/parts_non74.json の Processor で 7400sCCP8 用の 6264 と 7400sCCP16 用の 62256 を分離した。処理系ごとの使用数を合算しない。部品の実型番は資料照合済みの候補とし、回路審査の合格を表さない。

- VariousDIPSeriesCollection の d918d50 と各 pinspec で型番・出典を照合。Alliance Memory の AS6C6264-55PCN（v2.0）と AS6C62256-55PCN（Rev 1.2）の PDF 3 頁（印刷 2 頁）で両品の PDIP 各 28 端子と選択条件を確認した。
- 8 bit 機は D24 の 2 個で 256 語。既定構成の PMM と pmem の U8・U9 は 1 番 NC、26 番 CE2 のまま。D109 の復旧記録は別枠。16 bit 機の 62256 は 1 番 A14、26 番 A13。差し替え不可。
- 追加した test_sram_by_processor は変更前の機種指定欠落を検出した。更新後の `python -m unittest discover -s sim/tests` は 182 件成功。回路・制御式の変更なし。

## 未了

16 bit 機の 2 個は現行の命令・データ共用案。上位番地の復号、実際の構成と電気条件は別途審査する。8 bit 機の保持電源、D50、D109 の部品選定は未了。
