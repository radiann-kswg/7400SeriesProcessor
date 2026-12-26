# 設計資料 PDF と公開用の資料（handout）

[設計資料の索引](../README.md) · [カード別の資料](../README.md#カード別の資料) · [図面の一覧](../design/images/README.md)

DR や紹介のために、リポジトリの Markdown・清書図・回路図を 1 冊の PDF に組んだものを **handout** と呼ぶ。
ここに置くのは組み方（構成ファイル）と、その資料のための書き下ろしの章だけ。本文の正本は各 Markdown のままで、ここには写さない。
同じ構成ファイルで、設計の途中の写し（設計資料 PDF。`AGENTS.md`「設計資料の定期 PDF」）も組む。

入門向けの説明は [『TTM8実践解説』の公開見本](https://tatsu-zine.com/books/ttm8-custom-cpu/samplepage)と[『CPUの創りかた』の出版社解説](https://book.mynavi.jp/manatee/detail/id=115477)を読みやすさの目安にする。最初に表示を自分で読める例を置く。操作、期待する変化、そうなる理由を一つの値で追い、信号名を使うところで意味を説明する。表示が違ったときの確かめ方と、配線表の部品番号までたどる手掛かりを添える。

| 資料 | 構成ファイル | 内容 |
|---|---|---|
| 7400sCCP8 設計資料 | [`7400sCCP8_design.json`](7400sCCP8_design.json) | 要件・アーキテクチャ・システム設計。`README.md`・`REQUIREMENTS.md`・`ARCHITECTURE.md`・`SYSTEM.md`・`DESIGN_DOCS.md`、付録にシステム階層の生成物、閲覧用の図面の一覧、[審査中の条件](7400sCCP8_design/review_conditions.md) |
| 7400sCCP8 操作マニュアル | [`7400sCCP8_manual.json`](7400sCCP8_manual.json) | 使う人と組み立てる人向け。[できること](7400sCCP8_manual/start.md)、[各部の名前](7400sCCP8_manual/parts.md)、電源と準備、[はじめての 3 語](7400sCCP8_manual/first.md)、1 拍ずつの観察、命令の読み方と練習、[13 × 11 の表示](7400sCCP8_manual/mul.md)、カードの替え方、[困ったとき](7400sCCP8_manual/trouble.md)、[早見表](7400sCCP8_manual/quick.md)、組み立て編（[部品](7400sCCP8_manual/kit.md)・[はんだ付け](7400sCCP8_manual/solder.md)・[1 枚ずつの確認](7400sCCP8_manual/check.md)・[本体](7400sCCP8_manual/assemble.md)）。設計段階の下書きで、未決の所に「設計中」と記す。信号とピンは次の手動ローダ入門で扱う |
| 7400sCCP8 仕様書 | [`7400sCCP8_spec.json`](7400sCCP8_spec.json) | 値と決まりを引く本。[対象](7400sCCP8_spec/scope.md)、[命令](7400sCCP8_spec/isa.md)、[メモリと入出力](7400sCCP8_spec/memory.md)、[操作の条件と表示](7400sCCP8_spec/panel.md)、[拍と速さ](7400sCCP8_spec/timing.md)、[電源と信号](7400sCCP8_spec/power.md)、[接続口と基板](7400sCCP8_spec/connector.md)、[書込みの保護](7400sCCP8_spec/protect.md)、[未決事項](7400sCCP8_spec/open.md)。表の多くは組むたびに正本から取り込む |
| 7400sCCP8 手動ローダ入門 | [`7400sCCP8_loader.json`](7400sCCP8_loader.json) | [LED と 16 進数](7400sCCP8_loader/led.md)、[FF 番地への書込みと読戻し](7400sCCP8_loader/use.md)、信号の順序、J12 と pmem のピン、3 語の実行例、D50〜D82 の復旧条件、[試験語・再検査・再登録](7400sCCP8_loader/maintenance.md)、[入力訂正・SRAM 修正・READY・INIT ERR と再試行](7400sCCP8_loader/final_check.md)、[キーと信号の早見表](7400sCCP8_loader/quick.md)、[異常の印が出たときの手順](7400sCCP8_loader/mark.md)。設計レビュー用 |
| 7400sCCP8 配線図集（別冊） | [`7400sCCP8_wiring.json`](7400sCCP8_wiring.json) | [IC 間の配線と本体の接続](../../hw/wiring/README.md)を 1 図 1 頁で収録。HTML 版の信号例と解説も兼ねる |
| 7400sCCP8 配線チェックリスト（別冊） | [`7400sCCP8_checklist.json`](7400sCCP8_checklist.json) | 配線図集と同じ 3〜17 頁に、設計書の確認 94 項目と出力レジスタの補足 5 項目を掲載。[組み方](#配線チェックリストの記入欄) |
| 7400sCCP8 訂正表と差し替え用紙 | [`7400sCCP8_errata.json`](7400sCCP8_errata.json) | 2026-12-20 発行分の[訂正表](7400sCCP8_errata/index.md)・[回路図の対応表](7400sCCP8_errata/wiring.md)・用紙 16 枚。[組み方](#訂正表と差し替え用紙) |
| J1 割当（版 A） | [`j1_proposal.json`](j1_proposal.json) | 本体・カードの向き、端子順、予約用途と信号別の結線先。3 章に PANEL_OK 送受信の審査案（別案）、付録に版 A の回路図照合 |
| 所有者の判断チェックリスト | [`owner_checklist.json`](owner_checklist.json) | 所有者が決めること、図だけで見る目視 DR の確認順、実物と測定で見る項目、完了判定に残る項目。章は `owner_checklist/` の書き下ろし |
| alu8 カード設計資料 | [`alu8.json`](alu8.json) | alu8 カードの DR 用。アーキテクチャの中の位置づけ、`DESIGN.md`、回路図、配線表、形式検証、出典 |
| mul カード設計資料 | [`mul.json`](mul.json) | mul カードの `DESIGN.md`、回路図、配線表 |
| ram カード設計資料 | [`ram.json`](ram.json) | ram カードの `DESIGN.md`、回路図、配線表 |
| acc カード設計資料 | [`acc.json`](acc.json) | A レジスタと黄 LED の `DESIGN.md`、回路図、配線表。目視項目 6 の補足は [A0 の負荷](acc/load.md)、[ACK での取り込み](acc/capture.md)、[IN と ARC の実測](acc/paths.md) |
| rsel カード設計資料 | [`rsel.json`](rsel.json) | F・P 選択と外部入力、ゼロ検出、黄 LED、回路図、配線表、検証式 |
| clk カード設計資料 | [`clk.json`](clk.json) | 発振と分周、位相保持、命令境界の停止、回路図、配線表、検証式 |
| ctrl カード設計資料 | [`ctrl.json`](ctrl.json) | 命令デコード、更新と分岐、制御表示、回路図、配線表、検証式 |
| pmem カード設計資料 | [`pmem.json`](pmem.json) | 256 語の記憶、復電・書込保護、回路図、配線表、検証式 |
| main 本体の接続口 | [`main.json`](main.json) | J1〜J13 の目視確認、信号ごとの配線図、端子ごとの回路図、配線表 |
| io カード設計資料 | [`io.json`](io.json) | 8 番の入出力、拡張ポート、回路図、配線表、検証式 |
| bsel カード設計資料 | [`bsel.json`](bsel.json) | 即値と RAM の選択、黄 LED、回路図、配線表、選択の検証式 |
| pc カード設計資料 | [`pc.json`](pc.json) | 番地の計数・分岐・停止、回路図、配線表、桁上がりの検証式 |
| reg8_574 カード設計資料 | [`reg8_574.json`](reg8_574.json) | io の出力用。動作と電気計算、C1 を含む回路図、配線表 |

## どの版を読むか

- `7400sCCP8_design` は [README](../../README.md) と [要件](../REQUIREMENTS.md) を章ごと取り込む。両章には 16 bit 版の説明も含まれるが、D46 の承認対象は 8 bit 版に限る。16 bit 版にはまだ単独の冊子がない。[初版の詳細設計案](../design/7400sCCP16.md) と [比較モデル v0.1](../design/7400sCCP16_PROPOSAL.md) はそれぞれ独立した資料。
- 2026-12-16 に清書図へ PC-B を反映し、`7400sCCP8_design`・`alu8`・`pc` を `--archive` 付きで組み直した。
- 2026-12-17 に清書図へ v0.9 の GLUE・LGLUE・位相保持（PH-HOLD）を反映し、`bsel` に表紙と章の頭の清書図を足して、`7400sCCP8_design`・`bsel` を `--archive` 付きで組み直した。同日、`reg8_574` に清書図 2 枚を作って載せ、組み直した。
- 各冊の PDF はローカルで作る。カードごとの確認状況は [DR 資料の規格](../DESIGN_DOCS.md#6-完了条件)と各カードの `status` に従う。

## 組み方

```
python scripts/build_handout.py pc              # .temp/handouts/pc_<日付>.pdf を作る
python scripts/build_handout.py pc --keep-html  # 組版前の HTML も残す
python scripts/build_handout.py pc --out .private/docs-PDF --archive  # pc.pdf を更新し、前の版を .archive/ へ移す
```

- 要るもの: [pandoc](https://pandoc.org/)、Chrome か Edge（ヘッドレスで PDF を書き出す）。Python は標準ライブラリだけ。
- 出力は `.temp/handouts/`（Git 管理外）。PDF はコミットしない。
- DR が済んだ版（カードの `status` が `reviewed` になったとき）だけ、ユーザーの指示で GitHub Releases に添付する。

### 配線チェックリストの記入欄

版 A の `wiring_checklist` は、配線図集の順に各カードの `DESIGN.md` 8 章を取り込む。確認の区分は[図面照合記録](../../work-in-progress/2026-12-20_rev_a_dr.md)、出力レジスタの確認範囲は[補足](7400sCCP8_checklist/reg8_574.md)による。項目の順・数を変えたときは図面照合も更新する。

```powershell
python scripts/build_handout.py 7400sCCP8_checklist --out .private/docs-PDF --archive
python -m scripts.wiring_checklist
```

1 行目で印刷版を組む。2 行目は PyMuPDF を使い、新たに組んだ PDF のチェック欄と確認日を入力可能にする。記入時は別名で保存する。下部の罫線は手書き・PDF 注釈用。

### 訂正表と差し替え用紙

![訂正と差し替えの見取り図（冊子ごとの扱い、本文・表紙の 4 枚、回路図の 12 枚、統合版の本冊 15 冊）](../design/images/errata_rev_a.png)

2026-12-20 の本冊（基準 `3d3dd3f` の J1 割当とカード 12 冊）と別冊の配線図集（基準 `44bcbf0`）を対象とする。元の版を保存したまま、リポジトリのルートで `python -m scripts.build_panel_errata` を実行する。通常の組版環境に加えて PyMuPDF が必要。出力は `.temp/panel-errata-20261220/` に置く。

- `7400sCCP8_errata.pdf` の 1〜2 頁は索引。各行から用紙へ、用紙の下端から索引へ移動できる。3〜6 頁は A4 縦、7〜18 頁は A3 横で片面印刷する。
- `7400sCCP8_revised.zip` には 16 頁を差し替えた本冊 13 冊を収める。版を変えたときは、掲載頁・図番号と訂正対象の文言を照合し直す。

### 2026-12-20 発行分の本冊への統合

日付付きの `7400sCCP8_revised_2026-12-20.zip` は本冊全 15 冊の統合版。上記の 13 冊版が入力になる。第 1 引数には、発行時の `本冊/` と `別冊/` が入ったフォルダを指定する。各 PDF は `7400sCCP8_<資料名>_2026-12-20.pdf` の名前で用意する。

```powershell
python -m scripts.integrate_handouts <発行フォルダ> <訂正済み13冊のZIP> <新規出力ZIP>
```

Windows のメイリオと PyMuPDF を使用する。カード 12 冊は回路図の次に確認票を挿入し、J1 割当は第 2 章の末尾に図 11・14・15 とその確認票を収める。設計資料と所有者の判断チェックリストは元の版を収録する。配線図の番号は別冊と同じで、頁番号は各 PDF の先頭から数え直す。訂正表で印刷済み本冊を直すときは発行時の頁番号を使う。

## 構成ファイル `<名前>.json`

| キー | 中身 |
|---|---|
| `title` / `subtitle` | 表紙の題と副題。頁の上の見出しは `title`（日付） |
| `cover_image` | 表紙の図（リポジトリからの相対パス） |
| `status` | 表紙の「状態」の欄 |
| `contents` | 表紙の「収録」の欄 |
| `note` | 表紙の下の注記 |
| `chapters` | 章の並び（下の表） |

章（`chapters` の要素）は、次のどれか 1 つで中身を指す。パスはリポジトリのルートからの相対パス。

| キー | 中身 |
|---|---|
| `md` | Markdown を 1 本。先頭が `# 見出し` ならそれを章の題にする（`title` を書けばそちらが優先）。下の `include` を展開する |
| `schematic` | 回路図の SVG（`scripts/gen_card.py` の生成物）。描いてある範囲に詰めて、A3 横の頁に置く |
| `code` | ソースコードを 1 本、そのまま載せる |

共通のキー: `num`（章番号。「付録 A」なども可）、`title`、`source_label`（章の題の下に出す出典。既定はパス）、`figure_before`（`{"src", "caption"}`。章の頭に置く図）、`note`（`schematic` の説明文）、`mermaid`（`md` の章の Mermaid の図を差し替える図。下の節）。

## 書き下ろしの章から正本を取り込む `include`

書き下ろしの章（`docs/handouts/<名前>/*.md`）で他の文書の表や節を使うときは、写さずに次の 1 行で取り込む。
HTML コメントなので GitHub 上では見えない。組むたびに正本から取り込むので、正本を直せば資料も追従する。

```
<!-- include: docs/design/SYSTEM.md section="## 4. 制御表" table=1 rows="0 / 1;2 / 3" cols=9 -->
```

| 引数 | 意味 |
|---|---|
| 先頭のパス | 取り込む Markdown |
| `section` | 見出しの行（前方一致）。その見出しから、同じか上の階層の次の見出しの手前まで。省略すると文書全体 |
| `table` | 範囲の中の何番目の表か（1 から）。`rows`（先頭の列の値を `;` で区切る。見出し行は常に入る）と `cols`（左から何列）で絞れる |
| `lines` | 範囲の中で、これで始まる行だけを取り込む（`;` で区切って複数） |

`table` も `lines` も無ければ、見出しの行を除いた範囲全体を取り込む。指定に合うものが無いときは組版を止める（正本の見出しや表が変わったことに気づけるように）。

## Mermaid の図を差し替える `mermaid`

`md` の章（`include` で取り込んだ分を含む）に Mermaid のコードがあると、そのままではコードの文字で載る。図は閲覧用の図面を優先するので（`AGENTS.md` 設計ルール 12）、その章に `mermaid` を書き、上から順に差し替える図を並べる。

```
"mermaid": [{"src": "docs/design/images/arch_datapath.png", "caption": "図 3-1　データの流れ"}]
```

- 図は `docs/design/images/` の閲覧用の図面から選ぶ。同じ内容の図面がまだ無いときだけ `docs/design/generated/` の SVG を使う。
- 章の中の Mermaid の数と `mermaid` の数が合わないと止まる（正本に Mermaid の図が増えたことに気づけるように）。

## 体裁

体裁は `scripts/build_handout.py` の `CSS` に書いてあり、どの冊も同じ体裁で組む。2026-12-06 に、資料の見た目を整える方針（ユーザー指示）で改めた。

- 色は清書図（`docs/design/images/`）と同じものを使う。墨 `#17212B`、データの青 `#1D5FC4`、バスの LED の黄 `#F2C200`（D39）。本文と見出しは Noto Sans JP、型番やパスは等幅。
- 章の頭には、章の番号を 8 個の LED の二進で添える（左が上位ビット。付録 A・B は `0Ah`・`0Bh`）。実機が A レジスタやバスを 8 個の LED で見せるのにならったもの。表紙の LED は `74h`。
- 表は上下の罫を墨、行の罫を薄い灰にする。節の見出し（`##`）は上に墨の罫を引く。
- 章の頭の清書図は高さを 185 mm までにし、縦長の図（接続口 J1 など）でも章の見出しと同じ頁に収める（2026-12-18）。
- 共通の体裁を変えたら、一覧の全冊を組み直して頁を目で見る（表が頁からはみ出していないか、図が読めるか）。図面の更新待ちは `AGENTS.md` の「設計資料の定期 PDF」に従う。7400SeriesDecimalistProcessor（X5Y2DP）の同名スクリプトは写して独立させたもので、体裁はそろえない。

## 載せてよいもの

- リポジトリにある Markdown・清書図（`docs/design/images/`。Claude Design で作図したもの）・生成物の回路図だけ。
- データシートの本文・図表、購入先・入手メモ、`.private/` と `collection/getstarting/` の内容は載せない。スクリプトもそれらのパスを拒む。
