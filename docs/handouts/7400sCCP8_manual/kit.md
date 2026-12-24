# 部品をそろえて、カードごとに数える

ここからは**組み立て編**です。はんだ付けをして、カードを 1 枚ずつ仕上げます。

> **実機で未確認です。** 13〜15 章は、先行する 8 枚（acc・alu8・bsel・rsel・ram・mul・io・reg8_574）の設計データから書きました。基板も部品の実物も、まだ合わせていません。カードと本体の板の間隔は 10.85〜11.15 mm と決まりました（D148）。**これに合うヘッダとソケットの型番が決まるまで、J1 のピンヘッダは買わず、付けません。**

## 分け方

1. 袋か小皿をカードの数だけ用意し、名前を書きます。
2. 下の表の順に、1 枚分ずつ入れます。数が合ったら印を付けます。
3. IC は袋に入れず、静電気を防ぐ入れ物のまま取っておきます。挿すのは最後です。

## まちがえやすいもの

| 部品 | 見分け方 |
|---|---|
| 集合抵抗 | 形は同じで値が違う。端の印がある足が 1 番（共通端子）。印字の値をテスターでも確かめる |
| 抵抗 | 色の帯だけに頼らず、1 本ずつ測る |
| LED | 長い足が ＋、短い足が −。基板では **− が 1 番** |
| 電解コンデンサ | 長い足が ＋、帯のある側が −。基板では **＋ が 1 番** |
| 24 ピンのソケット | alu8 だけは、列の幅が広い 600 mil |

## カード別の部品表

表の「記号」は、基板に印刷された番号です。IC の型番は [15 章](check.md)にまとめます。

### acc　A レジスタ

<!-- include: hw/cards/acc/pcb/ORDER.md section="## C. 部品" table=1 -->

### alu8　計算

<!-- include: hw/cards/alu8/pcb/ORDER.md section="## C. 部品" table=1 -->

### bsel　B の選択

<!-- include: hw/cards/bsel/pcb/ORDER.md section="## C. 部品" table=1 -->

### rsel　R の選択

<!-- include: hw/cards/rsel/pcb/ORDER.md section="## C. 部品" table=1 -->

### ram　データ RAM

<!-- include: hw/cards/ram/pcb/ORDER.md section="## C. 部品" table=1 -->

### mul　掛け算

<!-- include: hw/cards/mul/pcb/ORDER.md section="## C. 部品" table=1 -->

### io　入出力の基板

<!-- include: hw/cards/io/pcb/ORDER.md section="## C. 部品" table=1 -->

### reg8_574　io に重ねる出力レジスタ

<!-- include: hw/cards/reg8_574/pcb/ORDER.md section="## C. 部品" table=1 -->

足の間隔が表と違う部品は、曲げて押し込まず、合うものに替えます。

次は [14 章　はんだ付けの順](solder.md)
