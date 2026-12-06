# 2026-12-06 設計資料の更新（v0.5）

`mul-card`・`ram-card` を `main` に統合したあとの状態に、2026-12-04 の目視レビュー（[2026-12-04_codex_visual_dr.md](2026-12-04_codex_visual_dr.md)）の指摘 7 件と、X5Y2DP との接点（[2026-12-06_biquinary_collab_review.md](2026-12-06_biquinary_collab_review.md)）を反映した。あわせて、清書図を直し、設計資料 PDF の体裁を改めた（ユーザー方針: 資料は Claude Design の図と PDF 変換付きのマークダウンで作り、見た目を整えるスキルも使う）。

配線・ブロック・信号は変えていない（`hw/system.json` は 0.4-draft のまま、`card.json` は注記の文だけ）。

## 行ったこと

### 目視レビューの指摘

| 指摘 | 対応 |
|---|---|
| 1. `ram_context.png` が `RQ0..3_n` と `RQ4..7_n` を 1 本の線でつないでいる | 図を直した。別の束にし、RN1 の素子（2〜5 番、6〜9 番）と U3 の入力へそれぞれつないだ |
| 2. `arch_datapath.png`・`arch_io.png` が共有の R バスを表していない。4bit の束の凡例が無い | 図を直した。RSEL と入力ポートが同じ `R0..7` へ出し、ACC と ZDET が同じ線を受ける。4bit 以下は細い線 |
| 3. 74S182 の式の引用が原文と違う | `hw/cards/alu8/DESIGN.md` 2・3 章、`card.json` の注記、`WIRING.md`（再生成）、`hw/elec/SN74S182.json`。SDLS206 1 頁の式を拡大して目視し直した（読み取り信頼度 95%）。ピンのレベルの式は 2 頁の機能表から |
| 4. SN7489 の非選択の行が原文と違う | `hw/cards/ram/DESIGN.md` 2 章。D1416 5-3 頁の機能表を目視し直した |
| 5. RN1 の最大損失と最大電流が VOL = 0.4 V の値 | ram・mul の `DESIGN.md` 5.1・5.4 節。0 V まで引いたときの 13.2 mW・20.1 mA にし、合計を約 229 mA・約 280 mA にした |
| 6. alu8 の R1 の上限、合計、R1・C4 の説明 | `hw/cards/alu8/DESIGN.md` 3〜5 章。R1 の上限 5.53 mA、合計約 555 mA |
| 7. SYSTEM の整定時間の書き分けと、希少 IC の個数 | `docs/design/SYSTEM.md` 5.3 節（素子単体とカードの出力までを表に分けた）、6.3・6.5 節（7 個） |

### 拡張ポートの接点

- `docs/REQUIREMENTS.md` v0.5: D47（拡張ポートには別の設計の基板もつなげる。X5Y2DP との連携は既にある拡張ポートで請け、2 つの CPU の設計は共通化しない）、未決事項 U2（ポート番号の割り当て表）・U3（D36 を外部の基板にも求めるか。保留）。
- `docs/design/SYSTEM.md` v0.5: 7.4 節「拡張ポートにつなぐ外部の基板」を足した。本機が出すもの、つなぐ基板の側の条件、数値にしていない条件を書いた。8 章に 2 行、10 章に 17 項（ポート番号）を足し、4 項・9 項を改めた。
- `docs/ARCHITECTURE.md` v0.5: 冒頭の注記と 2 章の 1 文。
- `docs/design/BIQUINARY_CPU_PROPOSAL.md` 6 章: 接点の正本を SYSTEM 7.4 節にし、提案書には 2×5 進の基板に固有のことだけを残した。

D47・U2・U3 は、2026-12-06 のユーザーの決定（連携ログの決定 1〜5）を番号にしたもの。文言はこの作業で起こした。

### 清書図（Claude Design）

キャンバス「7400sCCP8 アーキテクチャ図」の Main・Io・RamContext・MulJ1・Alu8J1・RamJ1 を直し、`docs/design/images/` の 6 枚を書き出し直した。一覧と書き出しの記録は [`docs/design/images/README.md`](../docs/design/images/README.md)。

- 書き出しは Web フォントを読み込ませずに撮った。読み込ませると等幅の字が IBM Plex Mono になり、2026-11-23 からの書き出し（端末の等幅フォント）と字の幅が変わるため。
- 直していない 9 枚は書き出し直していない。

### 設計資料 PDF の体裁

`scripts/build_handout.py` の `CSS`・表紙・章の頭を改めた（決まりは [`docs/handouts/README.md`](../docs/handouts/README.md)「体裁」）。

- 色を清書図とそろえた（墨・データの青・LED の黄）。以前の橙の差し色と、節の見出しの左の帯をやめた。
- 章の番号を 8 個の LED の二進で添えた。表紙の LED は `74h`。
- 表は上下を墨の罫、行を薄い罫にした。図と回路図の枠が右端で切れていたのを直した（`box-sizing`）。
- `CLAUDE.md` に、体裁や図の見た目を変えるときはデザイン系のスキルを先に読み込むことを書いた。

## 確認

- `py -3.14 -m unittest discover -s sim/tests -t .`: 34 件 OK。
- `py -3.14 scripts/gen_system.py`: ブロック 53・信号 64・74 シリーズ 60 個 41 種・LED 85・警告 0。生成物に差分なし。
- `py -3.14 scripts/gen_card.py --all --svg --erc`: 4 枚とも警告 0・ERC 違反 0。`alu8/WIRING.md` は注記の 1 行だけ変わった。SVG は日付だけの差分だったので戻した。
- `scripts/build_handout.py` で 5 冊（7400sCCP8_design・alu8・mul・ram・reg8_574）を組み、表紙・目次・章の頭・表・回路図の頁を PNG にして目で見た。文字が頁の右の余白を越える頁は無い（PyMuPDF で各頁の文字の範囲を調べた）。
- 清書図 6 枚は書き出した PNG を目で見た。
- 実機・配線・電気特性は未検証。R バスの負荷は計算していない。

## 未了

- alu8・mul・ram の `status` は `draft` のまま（DR 待ち）。
- D36 を外部の基板にも求めるか（U3。ユーザー保留）。
- ポート番号の割り当て表（U2）。決めるときは D 番号にする。
- 拡張ポートのピン配置（SYSTEM 10 章 9 項）。
- R バスの負荷を `rsel` カードの設計で数値にし、SYSTEM 7.4 節の条件に書く（10 章 4 項）。
- キャンバスを Web フォントつきで見ると、等幅の字が広くなり、Control の GLUE と Boards の clk・pmem の箱で型番が折り返す。PNG には出ていない。字を詰めるか箱を広げるかは、次にその図を直すときに決める。
