# 2026-12-21　カード基板 P0〜P2（Claude）

**いまの版は末尾の「P1・P2 への改版」。** その手前は P0 の記録。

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

## P1・P2 への改版（2026-12-21 夕方）

上の表と「作り方」は P0 の記録。いま発注に使う版は P2 で、mul と bsel も Claude が作っている（分担の更新。mul の P0 は `8547c49`）。P0・P1 の製造 ZIP は使わない。

| カード | 外形 mm（P0 → P1・P2） | ビア | DRC・未配線 | 端子照合 | 穴の中心から最寄りの配線の銅端 | 発注チェックリスト |
|---|---|---:|---|---|---|---|
| alu8 | 81 × 57 → 81 × 63 | 16 | 0・0 | 差分 0（114） | 4.45 mm（H2、COUT_n） | [ORDER.md](../hw/cards/alu8/pcb/ORDER.md) |
| ram | 94 × 36 → 94 × 42 | 9 | 0・0 | 差分 0（97） | 4.35 mm（H4、DO0） | [ORDER.md](../hw/cards/ram/pcb/ORDER.md) |
| mul | 61 × 36 → 61 × 46 | 5 | 0・0 | 差分 0（71） | 4.90 mm（H3、VCC） | [ORDER.md](../hw/cards/mul/pcb/ORDER.md) |
| acc | 71 × 46 → 72 × 49 | 14 | 0・0 | 差分 0（93） | 4.20 mm（H2、A5） | [ORDER.md](../hw/cards/acc/pcb/ORDER.md) |
| rsel | 94 × 59 → 94 × 67 | 24 | 0・0 | 差分 0（165） | 4.20 mm（H3、F2） | [ORDER.md](../hw/cards/rsel/pcb/ORDER.md) |
| bsel | 94 × 51（P1 が最初） | 26 | 0・0 | 差分 0（121） | 4.36 mm（H4、B3） | [ORDER.md](../hw/cards/bsel/pcb/ORDER.md) |

### P1（`de4d35a`〜`d9b0f1f`）

- 支柱の座面の下に信号線があるという Codex の指摘（[独立検査](2026-12-21_pcb_audit.md)）を受けて、支柱の穴 4 個のまわり直径 8.0 mm を配線・ビア・GND 面の禁止範囲（KiCad のルールエリア）にし、6 枚を配線し直した。GND 面は穴の中心から 3.98 mm（32 角形の辺）。座面の実寸は未確定で、8.0 mm を超えるなら広げてやり直す。
- 所有者決定で、各ソケットのすぐ下に IC の型番（`card.json` の `device` の全文）を入れた。型番の帯 3.2 mm のぶん IC の行が下へ伸びた。
- J1 の 1 番印を J1 の 1 番の左へ移し、表と裏の両方に置いた（P0 の ram は 1 番印が下辺まで 0.225 mm だった）。
- ram・bsel・rsel は J1 の手前で自動配線が詰まったので、J1 の上の通り道を 2.0 mm 広げた（`J1_GAP_EXTRA`）。Freerouting は `-mp 400`。最適化が 1〜2 秒で終わり改善率が出ないのは未配線が残っている印で、周回を増やしても直らない。

### P2（`9c6fe31`、シルクだけ。外形・穴・配線は P1 のまま）

- 書体の使い分け（所有者決定 2026-12-21）: でんきチップ（x8y12pxDenkiChip v1.100）は大きい英数字だけ（カード名・IC の型番、1 px = 0.20 mm）。和文・LED の信号名・版の行は DotGothic16（v1.101。LED の信号名と和文注記は 1 px = 0.20 mm、版の行は 0.15 mm）。部品番号と 1 番印は KiCad 標準の 1.0 mm 以上。
- mul の表の J1 の上に試験パターン。でんきチップの英数字「74S08」と DotGothic16 の「点灯A8」を 1 px = 0.15・0.20・0.25 mm で並べ、札 DC15〜DG25 を付けた。
- メーカーロゴ（[採用された輪郭](../hw/cards/main/silk/LustrousTechnica-Instrument.svg)、`3cabea0`）を形を変えずに縮め、各カードの表の空きに高さ 10.0 mm で置いた。原寸 20.25 mm の約半分なので、細い隙間はつぶれる見込み。
- 本体（マザーボード）への `CCP8_Identity`（ロゴ・CPU 名・QR、D85）は本体の基板化のときに置く。

### 作り方の追加（道具は `2026-12-21_pcb_p0/` に今の版を置いた）

- `gen_glyphs.py <third_party/fonts> silk_glyphs.json 点灯電源で`: 2 つの書体の TTF から文字ごとのドットの並びを出す（fontTools）。出力は書体から作り直せるので Git に入れない。
- `silk_text.py`: ドットを塗りつぶしポリゴンにして置く。KiCad は gr_poly の輪郭を 1 つしか保存しないので、離れた輪郭ごとに図形を分ける（分けないと最初の 1 画しか残らない）。DRC の文字の検査は効かないので、線と隙間は Gerber と現物で見る。
- `logo.py`: SVG の path を折れ線にし、0.25 mm の升目で部品の外形・部品番号・表のシルク・ビア・支柱の禁止範囲・基板端 1.5 mm を避けて、ロゴの枠が入る場所を探す。`python.exe logo.py probe <routed.kicad_pcb>` で入る最大の高さが出る。`final_board.py` の `LOGO_H` が 6 枚共通の高さ。
- `run_v2.ps1 <card>...`: `build_board.py` → SES の取り込み → ロゴ → GND 面 → DRC → `parity.py` → `edge_gap.py`（基板端までの距離）→ `seat_check.py`（穴の中心から配線と GND 面まで）→ 3D 画像。部品の位置を変えないシルクだけの改版は、前の SES をそのまま使える。
- `fab_p2.ps1 <card>...`: 完成版を `hw/cards/<card>/pcb/` へ写し、`fix_pro.py`、DRC、照合、Gerber・ドリル・ZIP・画像を出す。`dump_parts.py` の `parts.json` と、検査の値を写した `measure.json` から `gen_order_p2.py` が ORDER.md を作る。

### 未了（上の「未了」のうち、変わったもの）

- alu8 の列間隔は所有者の実測で 600 mil と確定（`4bd44a9`）。型番の印字 SN74S181NC と現物の刻印の照合が残る。
- 支柱とねじの実寸、J1 の嵌合品の部品図と向き、JLCPCB の Gerber ビューア、見積もり、発注は所有者（変わらず）。
- 届いた基板で、試験パターンとロゴの刷り上がりを見る。
- io の基板、reg8_574、pc・pmem・ctrl・clk、本体、ローダ基板は未着手。panel_port は部品が決まるまで保留。

## mul の P3（2026-12-21 18:10）

所有者の指示「点検用の文字は発注用のデータに入れない」で、mul の J1 の上の帯から書体の試験パターンを外した。

- 変更はシルクだけ。`build_board.py` の `TEST_PATTERN = False` で刷らず、配線（SES）を使い回すために帯の高さ `TEST_LANE` 6 mm は空きのまま残した。外形 61 × 46 mm・穴・配線は P1 と同じ。帯を詰めるなら J1 と下の穴が 6 mm 上がるので、配線をやり直す。
- 版は `PCB_REV = {"mul": "P3"}`（書いていないカードは P2）。製造データは `fab_p3.ps1 mul`、ORDER.md は `gen_order_p3.py`（`gen_order_p2.py` を置き換え）。
- ロゴは空きの探し直しで基板の左上から (3.6, 22.8) mm。DRC 0・未配線 0、端子照合の差分 0（71 端子）。
- 書体の刷り上がりを先に見たいときは、発注用の基板に刷らずに、別の小さい試験基板か捨て基板に置く（未着手。要るかどうかは所有者が決める）。

## io と reg8_574 の P1（2026-12-21 19:00）

io 基板と、その J3 に重ねて挿す reg8_574 カードの最初の作業版。発注チェックリストは [io](../hw/cards/io/pcb/ORDER.md)・[reg8_574](../hw/cards/reg8_574/pcb/ORDER.md)。

| 基板 | 外形 mm | ビア | DRC・未配線 | 端子照合 | 穴から最寄りの配線 | GND 面まで |
|---|---|---:|---|---|---|---|
| io | 100 × 96 | 4 | 0・0 | 差分 0（41 部品・295 端子） | 4.24 mm（H6、OUT4） | 4.01 mm |
| reg8_574 | 52 × 32 | 0 | 0・0 | 差分 0（3 部品・42 端子） | 5.67 mm（H1、VCC） | 4.01 mm |

- io は並べるだけのカードと違い、接続口・スイッチ・表示の場所を決め打ちにした（`build_io.py`。座標は基板の左上が原点）。奥から J1・J2（60 極、KiCad 標準のラッチ付き箱形ヘッダで仮置き）、IC 3 個、左に reg8_574 を重ねる場所（J3 と支持穴 H5〜H8）、右に DIP スイッチ、手前に LED と J4。
- SW1〜SW8 は回路図の部品が 1 極ずつなので、1 極ぶんのパッドを 2.54 mm 間隔で 8 個並べ、8 極の本体の枠とつまみの溝はシルクで描いた。標準の外形からシルクと外周の線を別の層（Eco1.User）へ移して使う。pcbnew の Python で外形の中の図形を続けて消すと、あとの呼び出しが `SwigPyObject` の例外で落ちるので、消さずに層を移す。ライブラリ名を外しておくと DRC のライブラリ照合の対象から外れる。
- reg8_574 は 6 枚と同じ `build_board.py` で作る。io の J3 と支持穴は、できあがった reg8_574 の J1 と穴の座標から決める（`build_io.py` の `MEZZ_P1`・`MEZZ_HOLES`）。`mezz_check.py <io.kicad_pcb> <reg8_574.kicad_pcb>` が 20 極と 4 穴のずれ（どちらも 0.000 mm）と、180° 回したときの最寄りのピンまでの距離（20.45 mm）を出す。上の穴は下の穴の 22.99 mm 奥で、ピンの間隔の整数倍ではない。
- 支柱の穴のまわりの銅の禁止範囲は、32 角形の頂点の半径を 4.0 → 4.03 mm にした（`KEEPOUT_R`）。頂点を 4.0 mm に置くと辺の中点が 3.98 mm になり、GND 面が半径 4.0 mm の内側へ入る（[Codex の検査](2026-12-21_pcb_p23_audit.md)の指摘）。6 枚には次の作業版で入れる。
- **配線の結果（SES）を取り込むと、部品と穴は配線したときの場所へ戻る。** 穴を動かしたあとに前の SES を使うと、穴だけが元の場所へ戻り、禁止範囲とずれる（io の H7・H8 で GND 面まで 3.88 mm になった）。部品か穴を動かしたら配線をやり直す。`finish_board.py` は取り込みで部品が動いたら止まるようにした。
- reg8_574 は幅が狭いので、版の行に日付を入れない（`build_board.py` が幅を見て落とす）。ロゴは 10 mm が入らず、入る最大の 7.75 mm（`final_board.py` が `logo.find` の結果で縮める。5 mm 未満なら置かない）。`logo.py` は Cmts.User 層の図形（io の reg8_574 の影）も避ける。
- J1 の部品番号「J1」を J1 の右端の外へ移した（`build_board.py`）。標準の位置は J1 の左端で、P1 から置いた 1 番印と重なっていた。**6 枚の P2・mul の P3 は重なったまま**で、次の作業版で直る。
- 製造データは `fab_rev.ps1 <版> <card>...`（`fab_p3.ps1` の版を引数にしたもの）。io の ORDER.md は手書き、reg8_574 も今回は手書き。
- 版の決まり（[D86](../docs/REQUIREMENTS.md)）: P は作業版。発注前の確認が済んだ版を `v1.00` として出し直す。

### 未了

- io: J1・J2 の候補品と J3 のソケットの部品図、DIP スイッチの実物、支柱の高さ、C4 と reg8_574 の裏の足の間隔、io 基板の固定のしかた。
- 6 枚（alu8・ram・acc・rsel・bsel・mul）の次の作業版（禁止範囲 4.03 mm、J1 の部品番号）。
- pc・pmem・ctrl・clk、本体、ローダ基板は回路の審査（reviewed）の前。審査が済んだものから基板にする。

## io の P2（2026-12-21 19:10）

[Codex の独立検査](2026-12-21_pcb_p23_audit.md)の指摘で io を直した。reg8_574 は P1 のまま。

- 和文の注記 5 か所（「本体へ」「次の基板へ」「ON で 0」「ON で出力」「OUT H で点灯」）が 1 px = 0.15 mm で、ORDER.md と D83 の 0.20 mm と食い違っていた。`build_io.py` の `NOTE_MMPX = 0.20` にまとめた。字枠が 2.4 → 3.2 mm になるので、RN1・R9 を 1.0 mm 奥へ移して注記の行をあけ、RN1 の部品番号を本体の左へ、J4 の部品番号を J4 の左上へ移した。
- D8 の外形が reg8_574 の右手前の角と平面で重なっていた。D1〜D8 を 0.6 mm 手前へ（`led_y = 88.6`）、D1 の外形が右手前の穴 H4 の外形に掛からないように 1.0 mm 左へ（`LED_X0 = 52.77`）移した。手前へ 1.0 mm だけ動かすと D1 と H4 の外形が重なる（DRC の courtyards_overlap）。
- 部品を動かしたので配線をやり直した。ビア 5 個、DRC 0・未配線 0、端子照合の差分 0（295 端子）、穴 8 個とも GND 面まで 4.01 mm、最寄りの配線まで 4.24 mm（H6、OUT6）。reg8_574 との位置のずれ 0.000 mm。
- 大きさを決め打ちで書いた文字は、ORDER.md に書いた値と道具の値を別々に持たない（今回は道具が 0.15、ORDER.md が 0.20 だった）。

## 先行 6 枚の P3（mul は P4）（2026-12-21 19:15）

[独立検査](2026-12-21_pcb_p23_audit.md)と[取付の検査](2026-12-21_pcb_pair.md)の指摘を 6 枚に入れた。alu8・ram・acc・rsel・bsel は P3、mul は P4。

- **支柱の銅禁止**: `build_board.py` の `KEEPOUT_R = 4.03`（32 角形の頂点の半径）。内接円の半径 4.03 cos(π/32) = 4.0106 mm で、GND 面の端は 6 枚 24 穴とも穴の中心から 4.01 mm（`seat_check.py`）。配線の端は最短 4.20 mm のままなので配線は変えていない
- **J1 の部品番号**: 標準の位置（左端）は 1 番印と重なっていた。右端（最終番と H2 の間、J1 の 1 番から最終番 + 2.7 mm）へ移した
- 部品も穴も動かしていないので SES（`ses/v3/`）を使い回した。`finish_board.py` は部品が動くと止まる。6 枚とも tracks removed 0・unrouted 0、DRC 0・未配線 0、端子照合の差分 0
- `PCB_REV = {"mul": "P4", "reg8_574": "P1"}`、書いていないカードは P3。製造データは `fab_rev.ps1 P3 alu8 ram acc rsel bsel` と `fab_rev.ps1 P4 mul`
- ORDER.md は `gen_order_p4.py`（`gen_order_p3.py` を置き換え）。版の履歴、GND 面まで 4.01 mm、J1 の部品番号、逆向き＋1 列ずれを実物で確かめる項目（A）を入れた

| 版 | ZIP の SHA-256 |
|---|---|
| alu8 P3 | 23fc00f77bb09544b78b4201b1bffb664576310b9951d1916ee07b5661bcb6be |
| ram P3 | c652e8284b8aad260d20a6a0c440351113ed6be0ed25442bcaa1b48bdeafdc24 |
| acc P3 | 46bdc09b7c99cefc21d00c93f02c395f7a82a4d53fa9dc6cc834df25ad426515 |
| rsel P3 | a5602c131c4612b88b5cb43bb397e00253435a4ef771b3c50fe50e5d9634e679 |
| bsel P3 | bb50dc21041d53264c6c22083ac3c6471420a766245429980dd9f4543b826c30 |
| mul P4 | e855c311158270c02c91d7338e8ff3c91bf193be4ad495e1defcd367b5196cc0 |

発注の候補は、この 6 つと io P2・reg8_574 P1。それより前の ZIP は使わない。v1.00 への出し直し（D86）は発注前の確認が済んでから。
