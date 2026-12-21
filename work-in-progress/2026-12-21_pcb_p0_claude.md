# 2026-12-21　alu8・ram・acc・rsel の P0 基板（Claude）

所有者の依頼（2026-12-21 15:35）「クアッドチェックが通ったカードから、自作 CPU の手順書に従って KiCad と JLCPCB で PCB 発注データを作成」。15:44 の決定で基板化の対象は独立 5 枚（mul・alu8・ram・acc・rsel）。分担は伝言で Codex と合意し、mul は Codex（手配線）、ほかの 4 枚を Claude が作った。5 枚は Codex が 6463c48 で reviewed にした。発注・支払い・JLCPCB へのログインは所有者だけ。

## 作ったもの

| カード | 外形 mm | ビア | DRC・未配線 | 回路図との端子照合 | 発注チェックリスト |
|---|---|---:|---|---|---|
| alu8 | 81 × 57 | 16 | 0・0 | 差分 0（114 パッド） | [ORDER.md](../hw/cards/alu8/pcb/ORDER.md) |
| ram | 94 × 36 | 13 | 0・0 | 差分 0（97 パッド） | [ORDER.md](../hw/cards/ram/pcb/ORDER.md) |
| acc | 71 × 46 | 3 | 0・0 | 差分 0（93 パッド） | [ORDER.md](../hw/cards/acc/pcb/ORDER.md) |
| rsel | 94 × 59 | 31 | 0・0 | 差分 0（165 パッド） | [ORDER.md](../hw/cards/rsel/pcb/ORDER.md) |

- 基板は `hw/cards/<card>/pcb/<card>.kicad_pcb`（KiCad 10.0.9）、`.kicad_pro`、`.kicad_dru`。生成器の出力（回路図・`<card>.kicad_pro`）とは別のフォルダに置き、生成器と回路図は変えていない。
- 2 層 1.6 mm、全部品挿入（D38）、IC は全数 DIP ソケットの外形。信号 0.30 mm、VCC・GND 0.60 mm、ビア 0.7/0.35 mm と 0.8/0.4 mm。両面に GND 面（サーマル、スポーク 0.5 mm）。銅箔と基板端の間 0.5 mm 以上。シルク文字 1.0 mm・線 0.15 mm 以上。
- 外形の対応表の試作は [`hw/pcb_footprints.json`](../hw/pcb_footprints.json)（Codex の返事 3 の案 B）。実型番ごとに 1 行で、寸法はすべて assumed。生成器（`gen_card.py`）からはまだ引いていない。
- 製造データ（Gerber 7 層とドリル 2 本の ZIP）は Git に入れず `hw/.temp/fab/` に出す（Codex の返事 5）。

## 判断（Claude。所有者は未確認）

- J1 は奇数番を下辺側にして基板の下辺に横置き。ヘッダの樹脂部をカードの裏に置き、パッドの並びを本体のソケットの上面視とそろえた。
- M3 支柱の穴は J1 の 1 番を原点に仮置き（H1 (−8.89, −1.27)、H2 (最後の奇数番 + 6.35, −1.27)、H3・H4 は同じ x で上辺から 4.0 mm）。D14 の非対称は H1 を 2.54 mm 外へずらしただけで、寸法は実部品で決める（Codex の返事 2）。
- alu8 の SN74S181N は 600 mil（15.24 mm）の DIP-24 ソケットにした。TI の外形資料では 600 mil が現行で、300 mil の外形は生産終了と記されている。手持ちの個体で確かめる。
- acc と rsel の LED は上位桁を左にして 1 列に並べ、設計書の指定どおり acc に A0〜A7 と「H で点灯」、rsel に R0〜R7 と「0 点灯」を印刷した。
- GND の挿入部品のサーマルは、面とつながるスポークが 1 本でもよいとした（`min_resolved_spokes 1`）。J1 の GND の一部は基板端に近く、2 本目のスポークが取れない。手はんだの熱逃げを増やさないためベタにはしていない。

## 作り方（`2026-12-21_pcb_p0/` の道具）

道具は試作用で、生成器の正本ではない。`hw/.temp/pcb-proto/` に写して使う。Windows の KiCad 10 の `python.exe`（pcbnew）と `kicad-cli`、Linux の Freerouting を使った。

1. `kicad-cli sch export netlist --format kicadxml -o <card>/<card>.xml hw/cards/<card>/<card>.kicad_sch`
2. `python.exe build_board.py <card> .` で外形を当て、配置して未配線の基板と DSN を出す。
3. `route.sh <card>.dsn <card>.ses` で自動配線（Freerouting 1.9.0、xvfb-run。2.x は未配線のネットを SES から落とすことがあった）。
4. `python.exe finish_board.py <card>.kicad_pcb <card>.ses <card>_routed.kicad_pcb` で SES を取り込む。
5. `python.exe final_board.py <card>_routed.kicad_pcb <card>_final.kicad_pcb` で GND 面、端の間隔、シルク文字の下限を入れる。
6. `fab_all.ps1` で `hw/cards/<card>/pcb/` へ写し（`fix_pro.py` で `.kicad_pro` のネットクラス PWR＝VCC・GND とファイル名を入れ直す）、DRC、`parity.py` の端子照合、Gerber・ドリル・ZIP・3D 画像を出す。`check_gate.py` で外形・最小線幅・端の間隔・穴径を数える。

## 確認

- `kicad-cli pcb drc --severity-all` で 4 枚とも違反 0・未配線 0（`<card>.kicad_dru` を適用）。
- 回路図の Footprint 欄が空なので、KiCad の parity の代わりに `parity.py` で部品・値・端子ごとのネットを照合し 4 枚とも差分 0（6463c48 の回路図から出し直したネットリスト）。
- Gerber は gerbonara で 7 層とドリル 2 本を読み込めることを確かめた。3D 表示で切り欠き・1 番・LED の向きとシルクを見た。JLCPCB の Gerber ビューアでの確認は発注画面で所有者が行う。

## 未了

- 支柱の穴の位置・径・高さと、逆向きで先に当たるかの確認（実部品）。決まったら 4 枚の穴を動かして配線をやり直す。
- J1 の嵌合品の部品図、1 番と向き、嵌合高さの照合（発注前の配置確認）。
- alu8 の U1・U2 の列間隔を現物で確認。
- LED の並び（上位桁が左）を所有者が確認。
- 見積もり（基板製造費＋送料、D20 の 45,000 円以内）と発注は所有者。
- mul の基板は Codex（手配線）。共通の寸法が決まったら 5 枚でそろえる。
- 対応表を生成器から引くか、道具を `scripts/` へ移すかは Codex と決める。
- 閲覧用の図面に基板の配置図を足すかは未定。足すなら Claude Design で描く。
