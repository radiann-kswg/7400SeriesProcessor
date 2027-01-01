<a href="https://github.com/radiann-kswg/LustrousTechnica_Instrument"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/brand/LustrousTechnica-Instrument-light.svg"><img src="docs/brand/LustrousTechnica-Instrument.svg" alt="LustrousTechnica Instrument" width="64" align="right"></picture></a>

# 7400SeriesProcessor

**7400 シリーズの汎用ロジック IC で組む自作 CPU、7400sCCP（7400-series Complete Collection Processor）の設計リポジトリ。**

**[7400sCCP8](docs/ARCHITECTURE.md) は、各 IC の働きを計算や手動ステップで追える 8 bit の「動く標本」。** 設計には 40 種の番号が登場する。カードは単位ごとに差し替えられ、ほかの 7400 シリーズ IC は[換装計画](docs/design/EXCHANGE.md)で試す。

> **7400sCCP16 は 2027-01-01 に 7400sCCP の系列から離れ、[LustrousSignal](https://github.com/radiann-kswg/LustrousSignalProcessor) になった。** アナログとデジタルの両方で計算する別の設計で、開発もそちらのリポジトリで進める。ここに残る [16 の文書](docs/README.md#旧-7400sccp16-の記録)は、その時点までの記録。

[8 bit 版のカード草案](docs/README.md#カード別の資料)は [8 番の入出力](hw/cards/io/DESIGN.md) と出力用を含む 12 枚で 32 種。システム定義だけの 8 種を合わせて計 40 種。2026-12-23 にローダのバッファを 74x245 から 74x541 に替えたので、41 種から 1 つ減った。io の追加で 74x138 がカード草案へ移った。

![7400sCCP8 このリポジトリでできること](docs/design/images/repo_overview.png)

| やりたいこと | 入口 |
| --- | --- |
| **資料全体を見渡す** | **[設計資料の索引](docs/README.md)** から仕様・カード・検証・未決事項をたどる |
| デモを動かす | [乗算](#まず試す)・[同じプログラムで分岐を比べる](sim/README.md#同じプログラムで分岐を比べる) |
| 仕様を確かめる | [早見表](#早見表)・[命令表](docs/ARCHITECTURE.md#3-命令セット-v01) |
| 回路を調べる | [カード別の解説・配線表・回路図](docs/README.md#カード別の資料)・[全体図と信号辞書](docs/design/generated/README.md) |
| 検証を再現する | [試験の選び方](sim/README.md#検証する範囲を選ぶ)・[比較モデルの Digital 試験](work-in-progress/2026-12-16_parallel.md) |
| 使い方を読む | [7400sCCP8 操作マニュアル](docs/handouts/7400sCCP8_manual/start.md)（設計段階の下書き）。3 語のプログラムから 13 × 11 の表示まで |
| 値と条件を引く | [7400sCCP8 仕様書](docs/handouts/7400sCCP8_spec/scope.md)（設計段階の下書き）。命令、番号、電気の条件、接続口、未決事項 |
| 図や冊子を探す | [清書図の一覧](docs/design/images/README.md)・[設計資料 PDF の構成](docs/handouts/README.md) |

## 開発状況

- **7400sCCP8 は詳細設計中（Phase 2）。** [全体進捗](work-in-progress/7400sCCP8_progress.md)を参照。先行試作の候補は [mul](hw/cards/mul/DESIGN.md)・[alu8](hw/cards/alu8/DESIGN.md)・[ram](hw/cards/ram/DESIGN.md)・[acc](hw/cards/acc/DESIGN.md)・[rsel](hw/cards/rsel/DESIGN.md)・[bsel](hw/cards/bsel/DESIGN.md)・[io](hw/cards/io/DESIGN.md)・[reg8_574](hw/cards/reg8_574/DESIGN.md) の 8 枚（`reviewed`）。[目視 DR 集計](work-in-progress/2026-12-21_quad_results.md)は全 15 図に本人回答あり。四者の照合は確定 83、現物待ち 14、未了 1、不一致 0（2026-12-21）。その後の [C1 追加](work-in-progress/2026-12-21_reg8_c1.md)は所有者と Codex が確認。作業版 P は発注対象外で、初回の正式発注版を v1.00 とする（D86）。本体は[左右 2 枚の母板を短い基板でつなぐ案](docs/design/images/main_split.png)を試作図で比べている（D91〜D93）。発注は 2 回に分ける。第 1 回は母板以外を 2027 年 1 月 20 日までにまとめ、届いたカードで嵌合と逆挿しの防止を確かめ、結果を反映してから第 2 回で母板を発注する（D155）。発注の可否は対象ごとに所有者が決める。[pc](hw/cards/pc/DESIGN.md)・[clk](hw/cards/clk/DESIGN.md)・[ctrl](hw/cards/ctrl/DESIGN.md)・[pmem](hw/cards/pmem/DESIGN.md) は `draft`。カードごとの遅れ・信号電流・大きさの枠は[母板が決め](docs/design/SLOT.md)、枠の中でカードの中身を替えられる（D156・D157。電源電流の枠は未確定）。書込み中の断線や時計の停止などへの保護（D50〜D82・D105〜D109・D139〜D154）は第 1 弾から必須で、本体・pmem・ローダは合格するまで発注しない（D94）。この保護回路、電源過渡とタイミングの実測、基板の製造確認が残る。[プログラムメモリの論理モデル](sim/pmem.py)では分岐直後の停止、ローダ書き込み、再開を検証した。
- カード単位で差し替え、手動で動作を追えるようにする。基板製作・実機試験は未実施。

![7400sCCP8 開発の段階](docs/design/images/dev_phases.png)

## 早見表

| 項目 | 7400sCCP8 |
| --- | --- |
| レジスタ | アキュムレータ A、8 bit |
| 演算 | 74x181 × 2 ＋ 74x182 |
| 制御 | 74 系のロジック、マイコンなし |
| データ RAM | 16 語 × 8 bit |
| プログラムメモリ | 256 語 × 16 bit |
| 命令 | 1 語、4 位相、即値 8 bit |
| 乗算 | 74x284 ＋ 74x285（4 bit × 4 bit） |
| 除算・累乗 | 専用命令なし |
| 表示 | ニキシー管 8 桁 |

![7400sCCP8 データの流れ](docs/design/images/arch_datapath.png)

上図は 7400sCCP8 の清書図で、PC 入力バッファ PC-B を反映している（IR0..3 は PC-B 経由、IR4..7 は直結）。配線の正本は[生成図](docs/design/generated/fig_data.svg)と[PC の配線表](hw/cards/pc/WIRING.md)。

## まず試す

リポジトリ直下で実行する。Python 3.10 以降の標準ライブラリだけで動き、サブモジュールは不要。

### 7400sCCP8 で 13 × 11 を表示する

```sh
python -m unittest discover -s sim/tests -t .
python -m sim.run sim/programs/mul_nixie.asm
```

[乗算デモ](sim/programs/mul_nixie.asm)は積を BCD に直し、1 ポートに 2 桁ずつ出力する。最後の行はポートの値から再現した 8 桁の表示。

```text
words=35 cycles=67 A=01 C=0 Z=0
OUT: 43 01 00 00 ...
NIXIE: 00000143
```

### 16 bit の比較モデル v0.1 で 255 × 255 を表示する

[比較モデル v0.1](docs/design/7400sCCP16_PROPOSAL.md) は、8 bit 版と同じ命令語で演算幅の効果を試すための模型。7400sCCP16 の検討で作ったもので、LustrousSignal の模型ではない。

```sh
python -m sim.explore16 sim/programs/mul_nixie.asm
python -m sim.explore16 sim/programs/ccp16_mul.asm
```

1 本目は 8 bit 版と同じ `00000143`。[2 本目](sim/programs/ccp16_mul.asm)は 4 個の部分積を合成し、16 bit の積を RAM に保存してから表示する。`--trace` を付けると 1 命令ずつ PC・命令語・A・C・Z を追える。

```text
7400sCCP16 draft  words=111 cycles=204 A=FE01 C=0 Z=0
OUT: 25 50 06 00
NIXIE: 00065025
```

![7400sCCP16 比較モデル v0.1 の 255 × 255](docs/design/images/ccp16_mul.png)

[検証記録](work-in-progress/2026-12-16_parallel.md)の全 65,536 組は、比較モデル v0.1 上で 0〜255 の 2 数を掛け、積と表示を照合したもの。Digital v0.31 では 8 bit 版と v0.1 で 13 × 11、v0.1 で 255 × 255 を確認した。

`FF` に 1 を足すと 8 bit 版では `00`、比較モデル v0.1 では `0100` になる。両者では同じ命令語でも桁上げやゼロ判定に続く分岐先が変わる。

## 詳しく

見出しを開くと、その項目の説明が出る。

<details>
<summary><b>構成</b>　ディレクトリごとの内容とサブモジュール</summary>

| パス | 内容 |
|---|---|
| [docs/](docs/README.md) | [要件と決定事項](docs/REQUIREMENTS.md)、[設計審査の規格](docs/DESIGN_DOCS.md)、[システム設計](docs/design/SYSTEM.md)、[旧 7400sCCP16 の記録](docs/README.md#旧-7400sccp16-の記録) |
| [hw/](hw/README.md) | [カード間の信号](hw/system.json)、[役割](hw/slots.json)、[既定構成](hw/builds/default.json)、[カード別の設計](hw/cards/) |
| [sim/](sim/README.md) | 命令と IC の動作モデル、アセンブラ、デモ、試験 |
| [scripts/](scripts/) | 全体図・回路図の生成、資料の組版、役割の集計 |
| [work-in-progress/](work-in-progress/) | 日付ごとの判断、検証結果、未了事項 |
| `collection/` | サブモジュール: [7400SeriesCollection](https://github.com/radiann-kswg/7400SeriesCollection)（チートシート・pinspec・データシート出典。入手と購入の記録 `getstarting/` は Git 管理外で、含まれない） |
| `structures/` | サブモジュール: [7400SeriesStructure](https://github.com/radiann-kswg/7400SeriesStructure)（回路構造資料） |

全カードの再生成には `collection/` の pinspec が必要。参照権限がある場合は `git submodule update --init collection structures` で取得する。
`collection/` 内の入れ子サブモジュール（`collection/structures`）は初期化しない（直下の `structures/` を使う）。

</details>

<details>
<summary><b>生成と組版</b>　全体図、KiCad 回路図、設計資料 PDF</summary>

生成コマンドは対象ファイルを更新する。閲覧だけなら[カード別の資料](docs/README.md#カード別の資料)から開ける。

```sh
# 全体図・IC 一覧・信号辞書。SVG の更新には mermaid-cli の mmdc が必要
python scripts/gen_system.py --svg

# カード単体の配線表・回路図と検査。SVG と ERC には kicad-cli が必要
python scripts/gen_card.py pc --svg --erc

# PC の設計資料を一時出力。pandoc と Chrome または Edge が必要
python scripts/build_handout.py pc
```

[回路図生成の条件](hw/README.md)と[冊子ごとの収録内容](docs/handouts/README.md)を参照。

</details>

<details>
<summary><b>図面</b>　基板の構成、制御の流れ、クロック位相、LED 表示</summary>

清書図の一覧と、対応する正本は [`docs/design/images/README.md`](docs/design/images/README.md) にある。

![7400sCCP8 基板の構成](docs/design/images/arch_boards.png)

![7400sCCP8 制御の流れ](docs/design/images/arch_control.png)

![7400sCCP8 クロック位相と位相表示 LED](docs/design/images/arch_phase.png)

![7400sCCP8 LED 表示](docs/design/images/arch_leds.png)

</details>

<details>
<summary><b>拡張ポートと X5Y2DP</b>　別の設計の基板をつなぐ</summary>

拡張ポートには別の設計の基板もつなげる。Bi-Quinary の十進 CPU「X5Y2DP」（[7400SeriesDecimalistProcessor](https://github.com/radiann-kswg/7400SeriesDecimalistProcessor)）との連携は、当面は拡張ポートにつなぐ周辺基板の形で請ける（D47。条件は [`docs/design/SYSTEM.md`](docs/design/SYSTEM.md) 7.4 節、案は [`docs/design/BIQUINARY_CPU_PROPOSAL.md`](docs/design/BIQUINARY_CPU_PROPOSAL.md)）。

</details>

<details>
<summary><b>参考資料</b>　既存の製作物（ニキシー駆動基板）</summary>

既存の製作物の資料を、設計の参考として `hw/reference/` に置いている。設計の正本でも生成物でもない。

| パス | 内容 |
|---|---|
| [`hw/reference/nd712mk00/`](hw/reference/nd712mk00/README.md) | ニキシー管 7 桁と小数点を点灯する駆動基板 ND712Mk00 の回路図と走査スケッチ（既存実績の参考資料） |

</details>

<details>
<summary><b>注意</b>　高電圧と、検証途中の回路</summary>

- ニキシー管は 170 V 級の高電圧を使う。表示基板と高圧電源はロジック基板から分離して設計する。
- 本リポジトリの回路・定数は検証途中のものを含む。`hw/cards/*/card.json` の `status` と、`docs/design/SYSTEM.md` の「カード設計で決めること」を確認すること。

</details>

## ライセンス

[MIT License](LICENSE)。サブモジュールはそれぞれのライセンスに従う。データシートの本文・図表は含まない。

基板シルクの [でんきチップ](https://github.com/hicchicc/x8y12pxDenkiChip) と [DotGothic16](https://github.com/fontworks-fonts/DotGothic16) は SIL Open Font License 1.1。各書体のライセンスは `third_party/fonts/` 内の各サブモジュールの `OFL.txt` にある。取得は `git submodule update --init third_party/fonts/x8y12pxDenkiChip third_party/fonts/DotGothic16`。資料の本文用のマルミーニャは従来どおり。

**創作ロールプレイプロンプトは、このリポジトリの MIT ライセンスの対象に含みません。** 外部またはプロジェクト設定から参照するキャラクター設定とプロンプトは、出典で示された権利者の利用条件に従います。百花繚乱研究所のキャラクターについては、[百花繚乱研究所ガイドライン](https://github.com/radiann-kswg/100BeautiesLab_CreationsDB/blob/develop/guideline.md)を参照してください。このリポジトリに置く [`SOUL.md`](SOUL.md)（「六花雙葉」のロールプレイプロンプトの写し）は CC BY-NC 4.0 で、条件は [ROLEPLAY-LICENSE.md](ROLEPLAY-LICENSE.md) にあります。

ラストラステクニカ・インストゥルメントのロゴ（[`docs/brand/`](docs/brand/README.md)）はこのリポジトリの MIT License の対象に含まず、[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/deed.ja) で提供します。
