# 7400SeriesProcessor

**7400 シリーズの汎用ロジック IC で組む自作 CPU、7400sCCP（7400-series Complete Collection Processor）の設計リポジトリ。**

[7400sCCP8](docs/ARCHITECTURE.md) のカード設計と、[7400sCCP16](docs/design/7400sCCP16_PROPOSAL.md) の仕様検討を並行して進めている。74x181 で演算し、74x284 と 74x285 で乗算した結果をニキシー管用の表示ポートに送る。両機を同じ命令語で動かして、演算幅の違いを試せる。

![7400sCCP8 このリポジトリでできること](docs/design/images/repo_overview.png)

| やりたいこと | 入口 |
| --- | --- |
| **資料全体を見渡す** | **[設計資料の索引](docs/README.md)** から仕様・カード・検証・未決事項をたどる |
| デモを動かす | [まず試す](#まず試す)・[同じプログラムで分岐を比べる](sim/README.md#同じプログラムで分岐を比べる) |
| 両機の仕様を比べる | [早見表](#早見表)・[8 bit の命令表](docs/ARCHITECTURE.md#3-命令セット-v01)・[16 bit の仕様案](docs/design/7400sCCP16_PROPOSAL.md) |
| 回路を調べる | [カード別の解説・配線表・回路図](docs/README.md#カード別の資料)・[全体図と信号辞書](docs/design/generated/README.md) |
| 検証を再現する | [試験の選び方](sim/README.md#検証する範囲を選ぶ)・[Digital と Wolfram の記録](work-in-progress/2026-12-16_parallel.md) |
| 図や冊子を探す | [清書図の一覧](docs/design/images/README.md)・[設計資料 PDF の構成](docs/handouts/README.md) |

## 開発状況

- **7400sCCP8 は詳細設計中（Phase 2）。** core 10 枚のうち alu8・mul・ram・acc・pc の 5 枚が draft。[PC カード](hw/cards/pc/DESIGN.md)の計数・分岐に続き、[プログラムメモリの論理モデル](sim/pmem.py)で分岐直後の停止、ローダ書き込み、再開を検証した。
- **7400sCCP16 は仕様案。** A・ALU・データ RAM を 16 bit に広げた。[両機の試験](sim/tests/test_pc.py)では、各命令の番地と命令語を PC カードの配線モデルとプログラムメモリで照合した。両機とも基板製作・実機試験は未実施。
- 7400sCCP8 は挿入部品を使い、論理を 74 シリーズだけで組む。マイコンは使わない。役割（スロット）と実装（カード）を分け、新しい型番が手に入ったらカード単位で差し替えられる。

![7400sCCP8 開発の段階](docs/design/images/dev_phases.png)

## 早見表

| 項目 | 7400sCCP8 | 7400sCCP16（案） |
| --- | --- | --- |
| アキュムレータ A | 8 bit | 16 bit |
| ALU | 74x181 × 2 ＋ 74x182 | 74x181 × 4 ＋ 74x182 |
| データ RAM | 16 語 × 8 bit | 16 語 × 16 bit |
| PC とプログラムメモリ | 8 bit、256 語 × 16 bit | 同左 |
| 命令 | 1 語、4 位相、即値 8 bit | 同左。即値はゼロ拡張 |
| 乗算器 | 74x284 ＋ 74x285（4 bit × 4 bit） | 同左。部分積 4 個で 8 bit × 8 bit を計算 |
| 入出力 | 8 bit、ニキシー管 8 桁 | IN はゼロ拡張、OUT は下位 8 bit |

![7400sCCP8 データの流れ](docs/design/images/arch_datapath.png)

上図は 7400sCCP8 の清書図。PC 入力バッファ PC-B は反映待ち。最新の経路は[生成図](docs/design/generated/fig_data.svg)と[PC の配線表](hw/cards/pc/WIRING.md)を参照。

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

### 7400sCCP16 案で 255 × 255 を表示する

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

[検証記録](work-in-progress/2026-12-16_parallel.md)では、16 bit 案で 0〜255 の全 65,536 組を実行し、積と表示を照合した。Digital v0.31 では、両機で 13 × 11、16 bit 案で 255 × 255 も確認した。

命令の符号化は共通でも、`FF` に 1 を足すと 8 bit 版では `00`、16 bit 案では `0100` になる。桁上げやゼロ判定に続く分岐は機種ごとに確認する。

## 詳しく

見出しを開くと、その項目の説明が出る。

<details>
<summary><b>構成</b>　ディレクトリごとの内容とサブモジュール</summary>

| パス | 内容 |
|---|---|
| [docs/](docs/README.md) | [要件と決定事項](docs/REQUIREMENTS.md)、[設計審査の規格](docs/DESIGN_DOCS.md)、[システム設計](docs/design/SYSTEM.md)、16 bit 案 |
| [hw/](hw/README.md) | [カード間の信号](hw/system.json)、[役割](hw/slots.json)、[既定構成](hw/builds/default.json)、[カード別の設計](hw/cards/) |
| [sim/](sim/README.md) | 命令と IC の動作モデル、アセンブラ、デモ、試験 |
| [scripts/](scripts/) | 全体図・回路図の生成、資料の組版、役割の集計 |
| [work-in-progress/](work-in-progress/) | 日付ごとの判断、検証結果、未了事項 |
| `collection/` | サブモジュール: [7400SeriesCollection](https://github.com/radiann-kswg/7400SeriesCollection)（チートシート・pinspec・データシート出典。入手と購入の記録 `getstarting/` は Git 管理外で、含まれない） |
| `structures/` | サブモジュール: [7400SeriesStructures](https://github.com/radiann-kswg/7400SeriesStructures)（回路構造資料） |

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

**創作ロールプレイプロンプトは、このリポジトリの MIT ライセンスの対象に含みません。** 外部またはプロジェクト設定から参照するキャラクター設定とプロンプトは、出典で示された権利者の利用条件に従います。百花繚乱研究所のキャラクターについては、[百花繚乱研究所ガイドライン](https://github.com/radiann-kswg/100BeautiesLab_CreationsDB/blob/develop/guideline.md)を参照してください。このリポジトリに置く [`SOUL.md`](SOUL.md)（「六花雙葉」のロールプレイプロンプトの写し）は CC BY-NC 4.0 で、条件は [ROLEPLAY-LICENSE.md](ROLEPLAY-LICENSE.md) にあります。
