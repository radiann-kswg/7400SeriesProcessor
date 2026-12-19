# 命令を実行して回路と照合する

[設計資料の索引](../docs/README.md) · [8 bit 命令表](../docs/ARCHITECTURE.md#3-命令セット-v01) · [16 bit 比較モデル v0.1](../docs/design/7400sCCP16_PROPOSAL.md)

以下の `sim.explore16` は 8 bit 版と比較する v0.1 用。[16 bit 初版の要件](../docs/design/7400sCCP16.md)の新しい命令は未実装。Wolfram Language では `Get["sim/requirements16.wl"]` で [算術条件だけを独立に検算](../work-in-progress/2026-12-16_ccp16_requirements.md)できる。

Python 3.10 以降の標準ライブラリで動く。以下はすべてリポジトリのルートで実行する。命令モデルと Python 試験はサブモジュールを取得していない環境でも使える。

## 乗算と表示

```sh
python -m sim.run sim/programs/mul_nixie.asm
python -m sim.explore16 sim/programs/mul_nixie.asm
python -m sim.explore16 sim/programs/ccp16_mul.asm
```

| プログラム | 対象 | 語数 | 実行命令数 | OUT 0〜3（16 進） | NIXIE |
|---|---|---:|---:|---|---|
| [13 × 11](programs/mul_nixie.asm) | 8 bit 版・比較モデル v0.1 | 35 | 67 | `43 01 00 00` | `00000143` |
| [255 × 255](programs/ccp16_mul.asm) | 比較モデル v0.1 | 111 | 204 | `25 50 06 00` | `00065025` |

`words` は格納する命令語数、`cycles` はループと最後の HLT を含む実行命令数。OUT 0 の下位 4 bit が一の位、上位 4 bit が十の位になる。表示はポートに残った BCD を読んだ結果で、ニキシー管の走査・点灯は模擬しない。

比較モデル v0.1 の入力はプログラム先頭の `XH`・`XL`・`YH`・`YL` で指定する。別のファイルに複製して、順に `7`・`11`・`14`・`10` とすると、X = 7 × 16 ＋ 11 = 123、Y = 14 × 16 ＋ 10 = 234 で、表示は `00028782` になる。

## 同じプログラムで分岐を比べる

次の例を UTF-8 で `width.asm` に保存する。FFh に 1 を加え、ゼロになったときだけ表示を 8 にする。

```asm
        LDI 0xFF
        INC
        JZ eight
        LDI 0x16
        JMP show
eight:  LDI 0x08
show:   OUT 0
        HLT
```

```sh
python -m sim.run width.asm --trace
python -m sim.explore16 width.asm --trace
```

| 観測点 | 7400sCCP8 | 7400sCCP16 比較モデル v0.1 |
|---|---|---|
| INC の直後 | A=00、C=1、Z=1 | A=0100、C=0、Z=0 |
| JZ の次に読む PC | 05（eight） | 03 |
| 表示 | `00000008` | `00000016` |

トレースの `pc` と `ir` は実行した番地と命令語、`A`・`C`・`Z` はその命令の実行後の値。分岐先は次の行の `pc` で確認する。HLT で命令モデルは終了する。実回路の設計では HLT が PC を保持し、STOP は命令の切れ目で実行を止めてローダへ番地を渡す。

## 自分のプログラムを書くとき

- [アセンブラ](asm.py)は 1 命令 1 語、最大 256 語。数値は `15`、`0x0F`、`0b1111` のように書く。定数は `.equ VALUE 15`、分岐先は `名前:` とする。
- `LDI 5` は即値、`LD 5` は RAM の 5 番地。RAM 番地とポート番号は 0〜15、分岐先は 0〜255。即値は通常 0〜255、`MULI` は 0〜15。RAM を掛ける命令は `MUL adr`。
- リセット後の A は不定（D34）。命令モデルの初期値 0 に依存せず、先頭で LDI などを実行する。RAM は読み出す前に ST で書く。
- 8 bit 版の [sim.run](run.py) は `--in 2=0xFE` で入力ポート 2 の値を指定できる。未接続の入力は FFh。実行回数の上限は `--max-cycles` で変えられる。比較モデル v0.1 の [sim.explore16](explore16.py) のオプションは `--trace` のみ。

## 検証する範囲を選ぶ

```sh
python -m unittest discover -s sim/tests -t .
python -m unittest sim.tests.test_pc sim.tests.test_structural sim.tests.test_explore16
```

1 行目が全件、2 行目が PC・制御・比較モデル v0.1 に絞った試験。後者は前者に含まれる。

| 確認すること | 実装と試験 | 限界 |
|---|---|---|
| IC と命令の動作 | [IC モデル](ic74/)・[機能表](tests/test_ic74.py)・[命令と表示](tests/test_machine.py) | 電源、波形、伝搬遅延は対象外 |
| 8 bit の制御 | [信号モデル](structural.py)・[命令ごとの照合](tests/test_structural.py)・[A VALID](tests/test_a_valid.py) | 書込みと更新の順序を比較。ctrl の U13 は実機確認前 |
| 8 番の入出力 | [配線モデル](io8.py)・[端子と全値の照合](tests/test_io8.py)・[選択式](verify_io8.wl)・[保持と電流](../hw/cards/io/verify.wl) | J3 に reg8_574 を挿す。SW9 開で出力を解放。ケーブルの遅延やバウンスは未検証 |
| カード配線 | [配線モデル](netlist.py)・[4 枚のカード](tests/test_cards.py)・[B 選択と表示](tests/test_bsel.py)・[結果選択と外部入力](tests/test_rsel.py)・[分周と停止](tests/test_clk.py)・[制御と表示](tests/test_ctrl.py)・[PC と pmem](tests/test_pc.py)・[SRAM と書込許可](tests/test_pmem_card.py)・[生成時の検査](tests/test_gen_card.py) | [クロック](clock.py)は原発振と接点の整形後を入力する。[仕様](pmem.py)と[実配線](pmem_card.py)は整定後の値を扱う。CE2 と PWR_OK は外から与える。切替時の保持時間と電池電圧は未検証 |
| 比較モデル v0.1 | [演算、RAM、入出力](tests/test_explore16.py)・[PC 接続](tests/test_pc.py) | 16 bit の C・Z を 8 bit の制御モデルに渡す。16 bit の全カード配線は未設計 |

Wolfram Language の評価器では [制御と位相](verify_control.wl)と[先見桁上げ・部分積](explore16.wl)を個別に評価する。ローカルカーネルではリポジトリ直下から `Get["sim/verify_control.wl"]` と `Get["sim/explore16.wl"]` を実行し、両方の `pass` が `True` になることを確認する。

[Digital v0.31 の接続試験と再実行条件](../work-in-progress/2026-12-16_parallel.md)は別リポジトリ [7400SeriesEmulator](https://github.com/radiann-kswg/7400SeriesEmulator) でのローカル実験。比較モデル v0.1 の試験回路は生成した環境だけにある。v0.1 で 0〜255 の全 65,536 組を掛けた Python 試験も、上の通常試験には含まれない。

### 7400sCCP16 初版の検算

[requirements16.wl](requirements16.wl) は除算の境界、部分積の合成、POW の入力条件を検算する。評価結果の `pass` が `True`、`mismatches` が `0` であることを確認する。命令モデルの実装後は、[同じ入力で Digital と照合](../docs/design/7400sCCP16.md#命令モデルと-digital-の照合例)し、出力値に加えてフラグと書き換えてはいけない領域も確認する。
