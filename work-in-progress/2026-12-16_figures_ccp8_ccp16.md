# 2026-12-16 清書図の更新（7400sCCP8 の PC-B・pc カード、7400sCCP16）

[図の一覧](../docs/design/images/README.md) · [伝言](../../_agent-messages/2026-12-16_7400SeriesProcessor_current-figures.md)

## したこと

- 7400sCCP8: `arch_datapath.png`・`arch_control.png`・`arch_boards.png` を PC-B（74x573）に合わせて書き出し直し、`pc_context.png`・`pc_j1.png`・`pc_pmem_stop.png` を新しく作った（コミット 9948dbb）。`repo_overview.png`・`dev_phases.png` には「7400sCCP8 用の図」の札を足した。
- 7400sCCP16: キャンバス「7400sCCP16 図解」を新しく作り、`ccp_family.png`・`ccp16_extensions.png`・`ccp16_calculator.png`（初版）と `ccp16_datapath.png`・`ccp16_mul.png`（比較モデル v0.1 専用、図中に札）を書き出した。
- 書き出した PNG は 64 色に減色した（大きさは約 4 分の 1）。
- 本文への掲載: `README.md`（`ccp_family.png` を冒頭、`ccp16_mul.png` を「まず試す」、PC-B 反映待ちの注記を更新）、`docs/design/7400sCCP16.md`（1 章・3 章・4 章）、`docs/design/7400sCCP16_PROPOSAL.md`（4 章）、`docs/handouts/README.md`（再組版の記録）。これらのファイルは編集中の本文を含むので、図の行だけ足して未コミットのまま残した。
- `7400sCCP8_design`・`alu8`・`pc` を `--archive` 付きで組み直した。

## 確かめたこと

- 縮小表示で、対象の版の札、信号の向き（矢印）、ニキシー管の桁と符号が読める。
- PDF の図の頁（7400sCCP8_design 3〜6 頁、pc 1・3・9 頁、alu8 5 頁）を目視。はみ出し・欠けなし。
- キャンバスのフォントは使う文字だけに絞った版で、絞る前と撮った PNG が一致する。

## 未了

- 16 初版の記号の素子・走査方法、√4 の空いた桁の表示が決まったら `ccp16_calculator.png` を直す。
