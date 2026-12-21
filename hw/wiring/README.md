# 7400sCCP8 配線図集　版 A

[設計資料の索引](../../docs/README.md) · [カードごとの設計解説](../../docs/README.md#カード別の資料) · [コネクタの向きと割当](../../docs/design/J1.md)

**まず [01 プログラムカウンタ](pc/svg/pc.svg) の右側を見る。** 上の U1（SN74HC161N）の 15 番 RCO から、外側の線 `CARRY` を下へたどると、下の U2（SN74F161AN）の 10 番 ENT に着く。下位 4 ビットから上位 4 ビットへ桁上がりを伝える線である。次に U3 から両方の 2 番へ分かれる `CK_I` を追うと、分岐の読み方が分かる。

## 読み方

![配線図集の読み方（記号、最初の 1 本、カードをまたぐ例、15 図の並び）](../../docs/design/images/wiring_guide.png)

- 各 IC は DIP を上から見た並び。左上が 1 番。部品番号は図ごとに振り直す。`U1.15` はその図の U1 の 15 番ピンを表す。
- **● は接続、点のない交差は通過、× は未接続。** カード内の IC 間は信号線を端から端までたどれる。電源・GND は同名のラベルでつながる。
- 08・09・10 の J1 と、12 の J1・J2 から内部回路へは同じ図の同名ラベルで照合する。別のカードへはコネクタの番号で移る。14・15 の X1 は内部回路を示す仮想端子。
- 11 の本体は左右別々の表。横線が信号、● と番号が接続先。J11・J12 の偶数 28〜44 番は予約の `GND*` で、版 A では GND に接続する。J10.75 と J12.61 はそれぞれ独立した NC。[PANEL_OK](../../docs/design/PANEL_OK.md) は別案。
- **HTML 版**では線をクリックするか、信号名・端子番号・型番で絞り込む。「選択線に寄る」で経路全体、端子一覧のボタンでそのピンの周辺を拡大する。「接続先を開く」で別の図へ移る。ホイールで拡大縮小、ドラッグまたは矢印キーで移動できる。HTML は単体で開ける。
- **出力レジスタの照合**　HTML 版と一緒に生成される `reg8_574_DR.html` で 12 と 13 の図を並べて読む。青線は選んだ信号、黄色の帯は同じ番号の接続先。初めは 12 の U2.15 → J3.3（OSTB8_n）と 13 の J1.3 → U1.11（CLK）。右上で 4 番の OE_n、5〜12 番の入力、13〜20 番の出力に切り替える。出力を選ぶと図の順も反対になる。
- **PDF 版**では目次から各図へ移る。密な箇所は拡大する。実際の基板上の部品位置や配線長は示していない。
- **[配線チェックリスト](../../docs/handouts/README.md#配線チェックリストの記入欄)** は配線図集と同じページを開く。資料で確認する項目と、実測・実装方向の確認が要る項目を区別し、保留理由は下欄に記録する。

## カードをまたぐ例

| 信号 | 出発点 | 経由する端子 | 到着点 |
|---|---|---|---|
| `ACK` | 08 ctrl の U9.3。同じ図で U13.3 にも分岐 | ctrl J1.37 → 11 main の J7.37 と J4.3 → 03 acc の J1.3 | acc U1.11（CLK） |
| `OSTB8_n` | 12 io の U2.15 | io J3.3 → 13 reg8_574 の J1.3。受け側の信号名は `CLK` | reg8_574 U1.11（CLK） |

## 各図と端子別の配線表

| 図 | 内容 | 例 | 回路図 | 端子ごとの照合 |
|---|---|---|---|---|
| 01 | プログラムカウンタ（pc） | `CARRY` | [SVG](pc/svg/pc.svg) · [KiCad](pc/pc.kicad_sch) | [配線表](../cards/pc/WIRING.md) |
| 02 | 演算器と桁上げ（alu8） | `CNH_n` | [SVG](alu8/svg/alu8.svg) · [KiCad](alu8/alu8.kicad_sch) | [配線表](../cards/alu8/WIRING.md) |
| 03 | A レジスタと表示（acc） | `A0` | [SVG](acc/svg/acc.svg) · [KiCad](acc/acc.kicad_sch) | [配線表](../cards/acc/WIRING.md) |
| 04 | 即値と RAM の選択（bsel） | `B0` | [SVG](bsel/svg/bsel.svg) · [KiCad](bsel/bsel.kicad_sch) | [配線表](../cards/bsel/WIRING.md) |
| 05 | 乗算器（mul） | `A0` | [SVG](mul/svg/mul.svg) · [KiCad](mul/mul.kicad_sch) | [配線表](../cards/mul/WIRING.md) |
| 06 | データ RAM（ram） | `RQ0_n` | [SVG](ram/svg/ram.svg) · [KiCad](ram/ram.kicad_sch) | [配線表](../cards/ram/WIRING.md) |
| 07 | 結果の選択とゼロ検出（rsel） | `R0` | [SVG](rsel/svg/rsel.svg) · [KiCad](rsel/rsel.kicad_sch) | [配線表](../cards/rsel/WIRING.md) |
| 08 | 命令デコードと制御（ctrl） | `ACK` | [SVG](ctrl/svg/ctrl.svg) · [KiCad](ctrl/ctrl.kicad_sch) | [配線表](../cards/ctrl/WIRING.md) |
| 09 | クロックと停止保持（clk） | `CK4` | [SVG](clk/svg/clk.svg) · [KiCad](clk/clk.kicad_sch) | [配線表](../cards/clk/WIRING.md) |
| 10 | プログラムメモリと書込保護（pmem） | `WE_n` | [SVG](pmem/svg/pmem.svg) · [KiCad](pmem/pmem.kicad_sch) | [配線表](../cards/pmem/WIRING.md) |
| 11 | 本体のカード間配線（main） | `ACK` | [SVG](main/svg/main.svg) · [KiCad](main/main.kicad_sch) | [配線表](../cards/main/WIRING.md) |
| 12 | 入出力ポート 8（io） | `OSTB8_n` | [SVG](io/svg/io.svg) · [KiCad](io/io.kicad_sch) | [配線表](../cards/io/WIRING.md) |
| 13 | 出力レジスタ（reg8_574） | `CLK` | [SVG](reg8_574/svg/reg8_574.svg) · [KiCad](reg8_574/reg8_574.kicad_sch) | [配線表](../cards/reg8_574/WIRING.md) |
| 14 | ローダの接続口（loader_port） | `PWE_n` | [SVG](loader_port/svg/loader_port.svg) · [KiCad](loader_port/loader_port.kicad_sch) | [配線表](../cards/loader_port/WIRING.md) |
| 15 | 操作部の接続口（panel_port） | `STEP_SW` | [SVG](panel_port/svg/panel_port.svg) · [KiCad](panel_port/panel_port.kicad_sch) | [配線表](../cards/panel_port/WIRING.md) |

## 再生成

[カード定義](../cards/)と[システム定義](../system.json)は通常版と共通。リポジトリのルートで実行する。KiCad 10 と、PDF には [Pandoc と Chrome または Edge](../../docs/handouts/README.md) が必要。

```powershell
python scripts/gen_card.py --all --wired --svg
python -m scripts.build_wiring_viewer
python scripts/build_handout.py 7400sCCP8_wiring --out .private/docs-PDF --archive
python -m unittest sim.tests.test_wiring_sheets
```

`--wired` 付きの生成先はこのフォルダ。KiCad で開くときは各図のフォルダ内でプロジェクト、ライブラリ、`sym-lib-table` を一緒に保つ。HTML と PDF はローカルの `.private/docs-PDF/` に `7400sCCP8_wiring` の名前で作る。配置は [wire_sheet.py](../../scripts/wire_sheet.py)、例と解説は[別冊の構成ファイル](../../docs/handouts/7400sCCP8_wiring.json)を直して再生成する。
