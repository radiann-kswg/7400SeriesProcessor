# 7400SeriesProcessor

**7400 シリーズ汎用ロジック IC のコレクションを「動作するコレクション」として組み上げる、自作 8bit CPU 7400sCCP8（7400-series Complete Collection Processor）の設計リポジトリ。**

74x181（ALU）・74x182（桁上げ先見）・74x89（RAM）・74x284/74x285（乗算器）・74x141（ニキシー管ドライバ）などの希少な DIP IC に、CPU の中で実際の役割を与えて動かす。設計の文書、エミュレータ、回路図の生成器、資料の組版までが、この 1 つのリポジトリに入っている。

![7400sCCP8 このリポジトリでできること](docs/design/images/repo_overview.png)

| やりたいこと | 入口 |
| --- | --- |
| CPU をエミュレータで動かす | 下の「[まず試す](#まず試す)」。プログラムは [`sim/programs/`](sim/programs/) |
| どんな CPU かを知る | 下の「[早見表](#早見表)」、命令セットは [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| 設計の決定と理由を読む | [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md)（決定事項 D1〜D47）→ [`docs/design/SYSTEM.md`](docs/design/SYSTEM.md) |
| カードの回路を見る | [`alu8`](hw/cards/alu8/DESIGN.md)・[`mul`](hw/cards/mul/DESIGN.md)・[`ram`](hw/cards/ram/DESIGN.md)・[`acc`](hw/cards/acc/DESIGN.md)（解説・配線表・回路図） |
| 図だけをまとめて見る | [`docs/design/images/`](docs/design/images/README.md) |

- **いまの段階は Phase 2（詳細設計）。** 命令セットとシステム設計（IC の構成・制御信号・クロック位相・電気規格・基板構成）は決定済み。core の 10 枚中、alu8・mul・ram・acc の 4 枚が draft。各カードの検証範囲と目視確認項目は上の解説にある。**実機と基板はまだ無く、動くのはエミュレータの上。**
- 役割（スロット）と実装（カード）を分けてあり、手持ちの IC を多種類使い、新しい型番が手に入ったらカード単位で構成を差し替えられる。

![7400sCCP8 開発の段階](docs/design/images/dev_phases.png)

## 早見表

| 項目 | 内容 |
| --- | --- |
| 方式 | 8bit のアキュムレータ機。命令語は 16bit で、1 命令を 4 位相で実行する |
| ALU | 74x181 × 2 + 74x182（桁上げ先見） |
| データ RAM | 74x89 + 74x189（16 語） |
| 乗算 | 74x284 + 74x285（4bit × 4bit） |
| 表示 | ニキシー管（ドライバは 74x141）と、内部の信号を見せる LED |
| 部品 | すべて挿入部品。論理は 74 シリーズだけで組み、マイコンは使わない |
| 構成の考え方 | 役割（スロット）と実装（カード）を分け、カード単位で差し替える |

![7400sCCP8 データの流れ](docs/design/images/arch_datapath.png)

TTM8 キットにならって、内部の信号を LED で見せる。設計の詳細は [`docs/design/SYSTEM.md`](docs/design/SYSTEM.md)。

## まず試す

Python（3.10 以降）の標準ライブラリだけで、テストとデモプログラムが動く。

```sh
python -m unittest discover -s sim/tests -t .
python -m sim.run sim/programs/mul_nixie.asm
```

デモは 13 × 11 を乗算器で計算し、BCD に直してニキシー表示ポートへ出力する。最後の行が、ニキシー管 8 桁に出る数字。

```text
words=35 cycles=67 A=01 C=0 Z=0
OUT: 43 01 00 00 ...
NIXIE: 00000143
```

## 詳しく

見出しを開くと、その項目の説明が出る。

<details>
<summary><b>構成</b>　ディレクトリごとの内容とサブモジュール</summary>

| パス | 内容 |
|---|---|
| `docs/REQUIREMENTS.md` | 目的・決定事項（D 番号）・未決事項・リスク・段階計画 |
| `docs/ARCHITECTURE.md` | データパス、スロット構成、命令セット |
| `docs/DESIGN_DOCS.md` | 回路図と解説（DR 資料）の規格 |
| `docs/design/` | システム設計（`SYSTEM.md`）、生成された全体図と一覧（`generated/`）、清書図（`images/`） |
| `docs/handouts/` | 公開用の資料（PDF）の構成と書き下ろしの章。PDF は `scripts/build_handout.py` で組み、DR が済んだ版を Releases に置く |
| `hw/` | システムの正本（`system.json`）、スロット定義（`slots.json`）、カード定義（`cards/*/card.json`）、構成（`builds/*.json`）、74 シリーズ以外の部品（`parts_non74.json`）、生成された配線表・回路図 |
| `sim/` | IC 単位の動作モデル、命令レベルエミュレータ、アセンブラ、テスト（Python 標準ライブラリのみ） |
| `scripts/` | 全体図と一覧の生成（`gen_system.py`）、回路図生成（`gen_card.py`）、公開用の資料の組版（`build_handout.py`）、役割カバレッジ確認（`role_coverage.py`） |
| `collection/` | サブモジュール: [7400SeriesCollection](https://github.com/radiann-kswg/7400SeriesCollection)（チートシート・pinspec・データシート出典。入手と購入の記録 `getstarting/` は Git 管理外で、含まれない） |
| `structures/` | サブモジュール: [7400SeriesStructures](https://github.com/radiann-kswg/7400SeriesStructures)（回路構造資料） |

サブモジュールを取得していない環境でも、`sim/` と `docs/` は単独で読める・動く。
`collection/` 内の入れ子サブモジュール（`collection/structures`）は初期化しない（直下の `structures/` を使う）。

</details>

<details>
<summary><b>使い方</b>　テスト、デモ、図と回路図の生成、資料の組版</summary>

```sh
# テスト（リポジトリ直下で）
python -m unittest discover -s sim/tests -t .

# デモプログラム（13 × 11 を乗算器で計算し、BCD に直してニキシー表示ポートへ出力）
python -m sim.run sim/programs/mul_nixie.asm

# hw/system.json から全体図・IC 一覧・信号辞書を生成（--svg は mermaid-cli の mmdc が必要）
python scripts/gen_system.py

# カード定義から配線表と KiCad 回路図を生成（--svg / --erc は kicad-cli が必要）
python scripts/gen_card.py --all --svg --erc

# 公開用の資料を PDF に組む（pandoc と Chrome か Edge が必要。出力は .temp/handouts/）
python scripts/build_handout.py alu8
```

Windows では `python3` ではなく `python` を使う。

</details>

<details>
<summary><b>図面</b>　基板の構成、制御の流れ、クロック位相、LED 表示</summary>

清書図の一覧と、対応する正本は [`docs/design/images/README.md`](docs/design/images/README.md) にある。

![7400sCCP8 基板の構成](docs/design/images/arch_boards.png)

![7400sCCP8 制御の流れ](docs/design/images/arch_control.png)

![7400sCCP8 クロック位相と位相表示 LED](docs/design/images/arch_phase.png)

> 図の acc の駆動欄は更新待ち。現行の [LED 一覧](docs/design/generated/README.md) では 74x240 を使う。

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

MIT License（`LICENSE`）。サブモジュールはそれぞれのライセンスに従う。データシートの本文・図表は含まない。

**創作ロールプレイプロンプトは、このリポジトリの MIT ライセンスの対象に含みません。** 外部またはプロジェクト設定から参照するキャラクター設定とプロンプトは、出典で示された権利者の利用条件に従います。百花繚乱研究所のキャラクターについては、[百花繚乱研究所ガイドライン](https://github.com/radiann-kswg/100BeautiesLab_CreationsDB/blob/develop/guideline.md)を参照してください。このリポジトリに置く [`SOUL.md`](SOUL.md)（「六花雙葉」のロールプレイプロンプトの写し）は CC BY-NC 4.0 で、条件は [ROLEPLAY-LICENSE.md](ROLEPLAY-LICENSE.md) にあります。
