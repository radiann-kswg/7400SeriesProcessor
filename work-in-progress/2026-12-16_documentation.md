# 7400sCCP8 と 7400sCCP16 の資料整理

2026-12-16。main fec673b に [PC カードの草案](2026-12-16_pc_card.md)と[両機の比較](2026-12-16_parallel.md)を加えた作業コピーが対象。collection 3c64dec、structures d4e5809 は固定値と一致。要件の決定事項、命令符号、カードの配線・状態、シミュレータは変更していない。

## 読み方と修正点

- [README](../README.md) に比較表と実行例を置き、[設計資料の索引](../docs/README.md)から正本・カード別の回路図・検証記録をたどれるようにした。emil-design-eng の情報の優先順位と ponytail の重複削減を適用し、手順は [シミュレーション](../sim/README.md)・[回路図の生成](../hw/README.md)・[冊子](../docs/handouts/README.md)に分けた。
- 要件 v0.5、アーキテクチャ v0.5、システム設計 v0.7、DR 規格、16 bit 案 v0.1 の参照先を整理した。旧概念図の IN → BSEL と D31 の食い違いを解消し、IN が直接 R バスを駆動する条件を記載。OP B のアセンブラ表記は MUL、内部名は MULM。HLT と STOP、pmem のモデル化範囲を区別した。
- 手書きの概念図に代えて正本からの生成図を参照し、全体資料の図 3-1 は同じ清書図を章頭で参照する構成にした。清書図の PNG や書き出し日は変更していない。

## 検証

- gen_system.py の生成先を一時ディレクトリにして `--svg` を実行。mermaid-cli 11.4.2 と Chrome を使用し、54 ブロック・69 信号、警告 0。Markdown と全 5 個の mmd が現行の正本からの出力と一致。旧版が残っていた data・ctrl・clock の SVG だけを更新し、XML の読込みと PC-B・74x573 の表記を確認した。
- 7 冊の構成ファイルに対し build_handout.py の参照先、計 29 章、21 件の include、図の差し替え、Pandoc による Markdown 変換と画像参照を検査した。PDF の組版と印刷面の確認は含まない。
- 接続済み Wolfram Language 評価器で verify_control.wl は 1,024 条件一致、INRD_n は HLLLH。explore16.wl は先見桁上げ 128 条件、部分積の式 65,536 組が一致。C8 を H に固定すると 44 件で不一致を検出した。
- ローカルの資料 ZIP はルートの文書とライセンス、docs・hw・sim・scripts・work-in-progress を相対パスのまま収録。サブモジュール、非公開資料、試験生成物、PDF は除外。展開先で相対リンクと見出し、Python 55 件、乗算 3 例、分岐例を確認した。INC 後の JZ で 8 bit は 05h、16 bit 案は 03h に進む。

## 未了

- 設計資料 PDF の組み直し（図面の更新待ち）。Claude Design で arch_datapath.png の PC-B 反映と arch_control.png の確認後に 7400sCCP8_design と alu8 を再生成する。両機の比較、PC と pmem、16 bit の桁上げと乗算の追加図も依頼済み。
- 物理的な保持時間と負荷、目視 DR、実機試験、16 bit 案の採否は引き続き未了。Digital の 16 bit 試作回路はローカル実験に限定している。
