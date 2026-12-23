# hw — スロット・カード・構成と回路図生成

[設計資料の索引](../docs/README.md) · [カード別の配線表と回路図](../docs/README.md#カード別の資料) · [検証手順](../sim/README.md)

ここで扱う配線と既定構成は **7400sCCP8 用**。[システムの IC 一覧](../docs/design/generated/README.md#ic-一覧)にある 74 系 40 種のうち、[カード草案 12 枚](../docs/README.md#カード別の資料)で扱うのは 32 種。カードを選定する際は汎用番号と実型番を区別する。

7400sCCP16 は[初版の設計案](../docs/design/7400sCCP16.md#1-ロジック番号をどう増やすか)で継承と追加の候補を管理する。16 用の配線と部品表は未確定。8 のクロック回路の `DIV` は 74x393 による分周器で、16 の拡張命令 `DIV` は符号なし除算を行う。

## データモデル

| ファイル | 内容 |
|---|---|
| `system.json` | システム階層の正本。ブロック（IC のまとまり）とブロック間の信号。`python scripts/gen_system.py [--svg]` で `docs/design/generated/` に全体図・IC 一覧・信号辞書を生成する（`--svg` は mermaid-cli の `mmdc` が要る） |
| `parts_non74.json` | 74 シリーズ以外の部品（プログラム記憶・発振子・電源・高圧）の要件と候補の実型番。購入先は書かない |
| `slots.json` | 役割（スロット）の定義。層（core / peripheral / panel）、必要数、機能上の候補型番 |
| `cards/<card>/card.json` | カード（実装）の定義。使う IC、実型番、全ピンの接続ネット、カードコネクタの信号 |
| [`wiring/`](wiring/README.md) | 別冊の配線図。通常版と同じ端子定義から `python scripts/gen_card.py --all --wired --svg` で生成する |
| `cards/<card>/DESIGN.md` | カードの解説（なぜそうつなぐか、電気計算、検証、目視チェックリスト）。章立ては `docs/DESIGN_DOCS.md` |
| `builds/<build>.json` | 構成。どのスロットにどのカードを挿すか |
| `pinspec/<型番>.json` | 一次資料を目視照合したピン情報（Collection の pinspec と同じ書式）。R8 に従い、公開側の配線試験に必要な型番も置く |
| `elec/<実型番>.json` | 一次資料を目視照合した電気特性（入力電流、出力電流、レベル、電源電流、遅延）。DR 資料の電気計算の出典。同じ資料の同じ表で値が共通の型番は 1 ファイルにまとめる（例 `SN74284_SN74285.json`） |

新しい型番が手に入ったときの流れ:

1. `slots.json` の候補に無ければ、担える役割の `candidates` に追加する。
2. データシートを収集して目視照合し、pinspec を作る（`collection/AGENTS.md` の「対話型ファクトチェック手順」）。
3. `cards/<新カード>/card.json` を書く。同じ役割の既存カードとコネクタ信号を揃える。
4. `python scripts/gen_card.py <新カード> --svg --erc` で配線表と回路図を生成し、目視確認する。
5. `sim/` にその IC の動作モデルを追加し、テストを通す。
6. `builds/` の構成でスロットの採用カードを差し替える。

## 全体図と回路図の更新

リポジトリ直下で、変更した正本に対応するコマンドを実行する。生成先の既存ファイルは更新される。

| 変更した内容 | コマンド | 確認する出力 |
|---|---|---|
| カード間の信号や構成 | `python scripts/gen_system.py --svg` | [全体図・信号辞書・検査結果](../docs/design/generated/README.md) |
| 例として PC カードの配線 | `python scripts/gen_card.py pc --svg --erc` | [ピン単位の配線表](cards/pc/WIRING.md)・[回路図](cards/pc/svg/pc.svg)・ERC |
| 全カードの再検査 | `python scripts/gen_card.py --all --svg --erc` | 各カードの警告、ERC、想定外の差分 |

全体図の SVG には mermaid-cli の `mmdc` を使う。PATH にない場合は `MMDC` で実行ファイルを指定できる。`--svg` を省くと既存の SVG が残るので、生成された Markdown と図の版を確認する。カード側の SVG と ERC には KiCad の `kicad-cli` を使う。

## 回路図生成（`scripts/gen_card.py`）

LED は `kind: "LED"`、1 番を陰極 K、2 番を陽極 A とする。電源から入力への直流駆動経路には数えない。配線表と回路図で極性を確認し、部品選定時に外形図と照合する。

KiCad プロジェクトと `sym-lib-table` を置き、ライブラリ `card` の URI を `${KIPRJMOD}/card.generated.kicad_sym` にしたカードは、回路図と同時にライブラリも生成する。ライブラリ表がある場合は登録漏れも ERC 違反として扱う。

`card.json` を唯一の正本として、次を生成する。生成物は手で編集しない。

- `WIRING.md` — IC ごとのピン配線表（ピン番号・名称・方向・接続ネット）、コネクタ表、ネット一覧、検査結果。
- `<card>.kicad_sch` — KiCad 回路図。IC は**実物の DIP と同じピン並び**の箱シンボル（左列が 1 番から下へ、右列が下から上へ）で描き、各ピンにネットラベルを付ける。同じラベル同士がつながる。
- `svg/<card>.svg` — `--svg` 指定時。GitHub 上でそのまま見られる。

検査（生成時に必ず実行される）:

- pinspec の全ピンに接続先（または `NC`）が書かれているか。`NC` には理由（`nc`）があるか。入力ピンを `NC` にしていないか。
- 電源ピンが `VCC` または `supply` で指定した専用電源（`power_out` 1 本から供給）、GND ピンが `GND` になっているか。出力ピンを電源に直結していないか。
- 接続先が 1 か所しかないネット、IC につながっていないコネクタ信号、用途（`nets`）の無いネット、駆動元の無いネット（入力だけ）、トーテムポール出力が 2 つ以上のネット、参照名の重複（警告。参照名の重複はエラー）。
- `--erc` 指定時は `kicad-cli sch erc` も実行する。`lib_symbol_issues` を集計から除くのは、`sym-lib-table` がない埋め込み専用のカードに限る。

`card.json` の書式は `cards/alu8/card.json` を見本にする。ネット名は ASCII、L アクティブ信号は `_n` を付ける。

複数の接続口は `connector` と `extra_connectors` に分ける。共通配列は `port` で `system.json` の `ports` を参照し、同じ接続口に `signals` を重ねない。検査・試験は `scripts.gen_card.load_card` で展開する。`pass_through` は部品に入らず 2 接続口間だけを渡る線に限る。例は [io](cards/io/card.json)。[試験](../sim/tests/test_io8.py)では J1/J2 の順番、J3 のカード同士の向き、J4 と出力の対応、両群の解放を照合する。

[版 A](../docs/design/J1.md) の本体 `main` は `interconnect: motherboard`。`system.json` の `motherboard` 順に core の J1 と共通ポートを展開する。`loader_port` と `panel_port` は `interconnect: boundary`。内部を表す X1 は実装しない。3 図とも役割スロット外であり、IC や部品を足して実際のカードにするときは境界図の扱いを外す。`nc` は NC の理由、`reserve` は GND 専用の改版時候補。`python -m scripts.j1_proposal` は採用後も同名で端子表を生成する。

- `components`: IC は `part`（汎用型番。pinspec を引く）・`device`（採用実型番）・`datasheet`（URL。回路図の Datasheet 属性になる）・`pins`・`nc`（未接続ピン → 理由）。受動部品は `kind`（`R` / `C` / `CP` / `LED`。CP は 1 番が +）・`value`・`pins`（1・2 番）。集合抵抗は `kind` が `RN`（共通端子型。1 番が共通端子、2 番以降が各素子で、ピン数は `pins` の数）。`SW` は 2 端子の接点、`TAP` は 2 列 4 組の分周タップ、`RGB` は共通陽極・赤・緑・青の機能順。実品の足順は選定後に照合する。`BT` は電池端子（1 番が正）、`DIODE` は 1 番が K、2 番が A。
- `nets`: ネット → 用途の一文。`"A0..7"` のように範囲で書ける。配線表と回路図に出る。

## 状態

- [カード一覧](../docs/README.md#カード別の資料)で core と io 基板を区別する。状態の正本は各 `card.json` の `status`。[設計審査の完了条件](../docs/DESIGN_DOCS.md#6-完了条件)に沿って確認する。
- 生成器は [hw/pinspec](pinspec/) を先に探し、無い型番は `collection/pcb-demo/_carrier/pinspec/` を参照する。出力カード `reg8_574` の [74x574](pinspec/74x574.json) と io の [74x138](pinspec/74x138.json) は本リポジトリにある。
- [pc](cards/pc/DESIGN.md) では共通の pinspec にある `device_sources` を使って実型番別の出典を配線表に載せる。74x573 の OE を GND に直結した場合は通常出力として駆動元と競合を検査する。
- 生成器は IC・受動部品・集合抵抗・LED・コネクタ・ネットの用途を扱う。[J1 試験](../sim/tests/test_j1.py) で本体を通る信号と辞書の送受信者を照合する。電気特性（`hw/elec/`）による電流・レベルの一括計算は未対応。
- `sim/netlist.py` は `card.json` の配線どおりに IC モデルをつないで評価する（74x181 / 74x182 / 74x284 / 74x285 / 74x157 / 74x240 / 74x244 / 74x257 / 74x521 / 74x760、透過時の 74x573、記憶を持つ 74x89 / 74x189 / 74x374 / 74x161、3 ステートの Hi-Z とプルアップに対応）。[clk の配線モデル](../sim/clock.py)は RC 整形後と原発振の値を入力し、分周と共通の縁での状態更新を扱う。`sim/tests/test_pc.py` は J1 の信号とシステム側の送受信元も照合する。
- [ctrl の配線モデル](../sim/ctrl.py)は正本のピンからゲートの順を決め、C・Z・A VALID を同時に更新する。[試験](../sim/tests/test_ctrl.py)では接続口と位相、表示、分岐を照合する。
- [pmem の配線モデル](../sim/pmem_card.py)は U8・9 の 2 バイトと待機確認を保持する。[試験](../sim/tests/test_pmem_card.py)で J1、電源、表示、書き込みとフェッチを照合する。U10 の WDI は開放で無効になるため、専用の属性と NC の理由を記す。
- [陰極選択](cards/nixie_141/DESIGN.md)は [TI SN74141N](pinspec/74x141.json) を使用する案。K155ID1 の換装審査は別途 R9 に残す。
