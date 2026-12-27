# 7400sCCP 設計資料の索引

[リポジトリの概要](../README.md) · [デモを動かす](../README.md#まず試す) · [回路図の生成](../hw/README.md) · [試験の再現](../sim/README.md) · [PDF の構成](handouts/README.md)

**2026-12-27 時点。** 7400sCCP8 はカードの詳細設計中。7400sCCP16 は 8 のロジック番号を受け継いで種類を増やす。16-D24 まで決まり、[要件定義](design/REQUIREMENTS16.md)の残りの提案は三者の審査待ち。初版の要件と、現在動く比較モデル v0.1 を分けて読む。両機とも基板製作と実機試験は未実施。

[換装計画と試験順序](design/EXCHANGE.md)から、[8 の手動ローダ](design/LOADER.md)、[8 番の入出力基板](design/IO8.md)、[16 の継承先と追加カード](design/INHERIT16.md)をたどれる。8 番は下記のカード定義まで進んだ。ローダと 16 は設計案。ローダへ許可線を 1 本足す案は [PANEL_OK の審査案](design/PANEL_OK.md)（未採用）。

IC のピンから線をたどるには、[別冊 7400sCCP8 配線図集](../hw/wiring/README.md)を開く。全 15 図の確認結果は、同じページ番号の[配線チェックリスト](handouts/README.md#配線チェックリストの記入欄)に記録できる。

[29 信号のまま pmem で書込みを判定する案](design/PMEM_GUARD29.md)は、駆動許可線 LBUF_n の断線後に新規書込みを禁止する条件（D50）に合格していない。D50 は、断線の前に本体が最終許可した 1 語だけを例外とする形に改めた。次の保護機能は仕様モデルで検証中で、実回路には未実装。第 1 弾から必須とし、本体・pmem・ローダなど関係する基板は、合格するまで発注しない（D94）。

- 書込み中に断線した場合の異常保持、16 bit の照合と手動解除、不一致時の手動再書込み、リセット・主電源断後の保持と再照合（D51〜D54）
- 保持情報が不確かな場合の保守モードと全 256 語の逐語照合（D55〜D57）、異常・保守解除後の STOP → RUN 再操作（D58）
- 全語の最終照合・FF00 の保持と手動反復書込み・保守後の PC 初期化（D59〜D61）、再登録前の番地検査・照合値の再入力案・手動修正後の全語再照合（D62〜D64）
- 入力だけの訂正・試験語の回路生成・不合格後の全番地再検査（D65〜D67）、専用照合キー・試験語と期待値の別経路・保守後の早い RUN 要求の破棄（D68〜D70）
- 保守解除と連動する PC 初期化・専用 READY LED・初回実行までの通常書込み禁止（D71〜D73）、初回 T1 の判定・本体の緑色 READY LED・初期化の時間切れ保持と手動再試行（D74〜D76）
- 時間切れの優先・INIT ERR 表示・専用再試行ボタン（D77〜D79）、赤い INIT ERR の消灯時点と点検完了の申告を兼ねる操作（D80〜D82）
- 書込みの前に番地・期待値・処理中を電池側へ記録し、通常の書込みも自動で読み戻して 16 bit 一致のときだけ番地を送る（D107・D108）。[順序の模型](../work-in-progress/2026-12-22_main/D50.md)で比べ、回路と実時間の保証はこれから確かめる。記録・比較・進行管理は本体側に集約し（D105・D106）、記録だけに使う 3 個目の SRAM を認める（D109）。本体側の補助基板を第一候補とする（D111・D139）
- 補助基板は通常固定し、外れる前に新しい書込みを止める（D139〜D143・D147）。書込み中に時計が止まっても `WE_n` を H に戻し、時間切れは異常にする（D144〜D146）。早すぎる・長すぎる書込みは 1 回でも不合格、読出し中の故障は全 256 語を照合するまで復旧しない、成立を確かめられない書込みは完了にしない（D152〜D154）
- 書く瞬間に番地を比べ、合わなければ書かずに止める。「書込み中」の灯は 0.5 秒以上点け、実物で全部見えることを合格の条件にする。使う人は、灯が消えてから次の語を書き、待っている間も 30 分以内ごとに異常の印を見て、出ていたら 5 分以内に電源を切る（12 月 26〜27 日の決定。[手順](handouts/7400sCCP8_loader/mark.md)）。SRAM と電池の案では、電源を入れるたびの点検に IC 18〜24 個の見積もりを受け入れた。プログラムメモリを SRAM と EEPROM のどちらにするかは、[12 月 28 日の集計](../work-in-progress/2026-12-23_pmem_sdp/compare_1228.md)を見て、二者 DR で決める（答え待ち）。番地を比べる IC が 1 bit の違いだけを見落とす故障は、受入の試験で見て、その後に壊れた分は書き終わりの全 256 語の照合が受ける（SRAM と電池の案。[決めたこと](handouts/owner_checklist/decisions.md)）
- シルクの書体・IC 型番、各基板の CPU 名とロゴ、本体の QR コード（D83〜D85）。[試験用の印字](../work-in-progress/2026-12-21_silkscreen.md)は発注品から除く。作業版 P と初回発注版 v1.00 を区別する（D86）。

母板とカードの形は、次の決定に沿って試作図で比べている。発注の承認はまだ無い。発注は 2 回に分け、第 1 回は母板以外を 2027 年 1 月 20 日までに、第 2 回は届いたカードで嵌合を確かめたあとに母板とする（D155）。

- 母板 1 枚の大きさは B5 相当、最大で A4 相当。左に演算、右に制御とプログラムメモリを載せる 2 枚案を主案にする（D87・D91）。[配置の図](design/images/main_split.png)
- 2 枚は共通の台に固定し、60 極のブリッジ基板でつなぐ。ブリッジを外すのは電源を切った保守のときだけで、カードはブリッジを付けたまま替えられる（D92・D93）。[信号のたどり方](../hw/cards/main/DESIGN.md)
- カードの逆挿しと列ずれは、端子が触れる前にキーや案内で止める（D88）。
- 手動停止では最後の STEP を離してからローダを操作する（D89）。位相表示の LED は無加工で挿せるフルカラー品を優先する（D90）。

第 1 弾で作る範囲と使い方は、次のように決まった。発注の回と可否は、検証と見積もりのあとに決める。

- 入出力の io・reg8_574 とニキシー表示を製作対象に含める（D95）。番地 2 桁とデータ 4 桁の 16 進表示カードは製作候補で、2 進 LED は残す（D101）。READ では読み出した語、WRITE では入力した語を表示し、RUN 中は消灯する（D115）。
- 先行 8 枚は、本体に挿す前に 5 V の試験治具で確かめる。io と reg8_574 は 1 組で、計 7 構成（D122、[回路は検討中](../work-in-progress/2026-12-22_order/fixture.md)）。
- ニキシーは 8 桁分の記憶・走査・出力を設計する。**高圧の通電は、試験の設備と手順を確認するまで保留**で、既存の ND712Mk00 の 7 桁での点灯試験（D114）も含む。先に 5 V の走査と模擬負荷を確かめる（D124）。陰極カードと陽極・管の基板は同じカバーに入れ、低圧側とは信号・電源とも絶縁する案を優先する（D123）。昇圧は市販のモジュール 1 台を全桁で共用する（D125、[NCH6300HV](../work-in-progress/2026-12-22_order/nch6300.md) を第一候補として照合中、D131）。絶縁した側の 5 V は [TSR 0.5-2450](../work-in-progress/2026-12-22_order/secondary_5v.md) を第一候補とし、試料を測ってから採否を決める（D133）。電源が不安定な間は全桁を消し、安定後に表示だけを自動で戻す案を優先する（D135）。OUT 4 は小数点、OUT 5 は桁ごとの点灯許可で、電源投入時は全消灯（D113）。数字を選ぶ IC は TI の SN74141N を優先し、[独立カード](../hw/cards/nixie_141/DESIGN.md)のソケットに 1 個載せて全桁で共用する（D117）。新しい 8 桁の管は小数点ありの IN-12B で、一体型ソケットを優先する。既存の 7 桁からは部品を外さない（D121）。
- ローダと操作部は別々の基板とし、左にローダ、右に操作部を仮に置く（D96）。ローダをつながないと実行できず、手動と自動は RESET を押したまま切り替える（D99）。
- 電源は、右の母板で 12 V・中心プラスを受けて 5 V に下げ、専用線で左へ送る案を第一候補として検証している（D116・D118）。[条件の試算](../work-in-progress/2026-12-22_order/power.md)はあるが、部品と回路は未決定。降圧器は [PTN78020WAH](../work-in-progress/2026-12-22_order/buck.md) を第一候補とし、試料 1 個を測ってから採否を決める（D133）。降圧器だけが急に止まっても、書込みが終わるまで J10 を 5.00 V 以上に保つ（D134、回路は比較中。保つ形は設計側の見直しの結果が出るまで決めない）。スイッチ・通電 LED・過電流と逆接続の対策を付け（D98）、左右どちらかの 5 V が欠けたら実行と書込みを禁止する（D119）。カードは 5 V のままで、**現行図面の入口に 12 V はつながない**。プログラムは主電源を切っても 3 か月以上残ることを条件にする（D100）。電池は、外して充電するニッケル水素 3 本を優先して検証する（D110）。
- カードごとの遅れ・信号の電流・大きさの[枠](design/SLOT.md)は母板が決め、枠の中でカードの回路と IC を替えられる（D156・D157）。第 1 弾は 100 kHz の 1 段だけで、電源電流の枠は未確定。
- 差し違えと片側の先入りも、端子が触れる前に止める（D102）。[囲いの案](design/images/main_key.png)は、acc 用の 1 組を通電せずに試してから採否を決める（D112）。設置の目標は幅 600 × 奥行 450 mm（仮、D103、[配置の案](design/images/main_stand.png)）、実機の合格条件は D104。

## 両機の現在地

| 調べたいこと | 7400sCCP8 | 7400sCCP16 |
|---|---|---|
| 仕様と根拠 | [決定事項 D1〜D157](REQUIREMENTS.md#2-決定事項)・[命令セット](ARCHITECTURE.md#3-命令セット-v01) | [決定事項 16-D01〜24](REQUIREMENTS.md#7400sccp16)（16-D18 は条件つき、16-D19 は仮）・[8 から受け継ぐ要件](design/REQUIREMENTS16.md)（審査待ち）・[命令表の案](design/ISA16.md)（審査待ち）・[初版の設計と受入例](design/7400sCCP16.md) |
| 命令を追う | [13 × 11 のプログラム](../sim/programs/mul_nixie.asm)・[命令モデル](../sim/machine.py) | [255 × 255 のプログラム](../sim/programs/ccp16_mul.asm)・[比較モデル v0.1](../sim/explore16.py) |
| 次に確かめること | [PC の保持時間](../hw/cards/pc/DESIGN.md)と[プログラムメモリ](../hw/cards/pmem/DESIGN.md)の切り替え | [演算の入出力](design/7400sCCP16.md#3-演算の入出力)と[拡張命令の実行順](design/7400sCCP16.md#拡張命令の実行順) |
| 決定の境界 | [未決事項](REQUIREMENTS.md#4-未決事項)・[リスク](REQUIREMENTS.md#5-リスク)・[段階計画](REQUIREMENTS.md#6-段階計画) | [ロジック番号の継承と追加](design/7400sCCP16.md#1-ロジック番号をどう増やすか)・[比較用 v0.1 の仕様](design/7400sCCP16_PROPOSAL.md) |
| IC の役割 | [システムの IC 一覧](design/generated/README.md#ic-一覧)・[既定構成](../hw/builds/default.json) | [初版の追加候補](design/7400sCCP16.md#初版で増やす候補)・[第 2 版以降のカードごとの概算](design/7400sCCP16.md#5-第-2-版以降の拡張カードと希少-ic-の概算) |

8 と比較モデル v0.1 の差を確かめるには、[同じプログラムで分岐を比べる](../sim/README.md#同じプログラムで分岐を比べる)を試す。命令語が同じでも、演算幅で C と Z が変わり、異なる番地へ進む。

## 8 bit 版の設計を追う

命令の符号、電気の条件、端子番号などの値を引くときは、[仕様書](handouts/7400sCCP8_spec/scope.md)を開く。決まっていないことは[9 章](handouts/7400sCCP8_spec/open.md)にまとめてある。

使い方から入るなら、[操作マニュアル](handouts/7400sCCP8_manual/start.md)を開く。3 語のプログラムを入れて走らせる手順から、命令の読み方、13 × 11 の表示までを、回路の知識なしで追える。

[ローダの使い方と信号の流れ](handouts/7400sCCP8_loader/led.md)では、LED 4 個で 16 進数を 1 桁読む練習から始め、[FF 番地への書込みと読戻し](handouts/7400sCCP8_loader/use.md)、IC のピン、CPU の実行、断線時の復旧までを追える。

1. [アーキテクチャ](ARCHITECTURE.md)で命令が読み書きするレジスタとメモリを確認する。符号化は [isa.py](../sim/isa.py)、受け付ける書式は [asm.py](../sim/asm.py) にある。
2. [システム設計](design/SYSTEM.md)の 4〜5 章で制御と位相、6 章で電気条件、7 章で基板境界、8〜10 章で検証結果と残る設計項目を確認する。
3. [全体図](design/generated/README.md#全体図)で送受信元を探し、[信号辞書](design/generated/README.md#信号辞書)で極性と確定期限を確認する。カード間の正本は [system.json](../hw/system.json)。[スロット](../hw/slots.json)は役割、[既定構成](../hw/builds/default.json)は採用カードと実型番を示す。
4. 下表からカードの解説、コネクタ J1 の配線表、回路図の順に読む。IC ごとの根拠は [端子定義](../hw/pinspec/)・[電気特性](../hw/elec/)・[74 系以外の部品](../hw/parts_non74.json)にある。
5. [版 A の割当](design/J1.md) から [端子順・予約用途・結線先](design/J1_PINS.md) と [本体 J1〜J13 の回路図](../hw/cards/main/DESIGN.md) を確認する。J11・J12 の予約帰路は GND。未接続は本体 J10.75 と J12.61。

### カード別の資料

[要件 D28](REQUIREMENTS.md#2-決定事項) の core 10 枚中、mul・alu8・ram・acc・rsel・bsel の 6 枚は `reviewed`、残る 4 枚は `draft`（[全体進捗](../work-in-progress/7400sCCP8_progress.md)）。各行のカード名は配線の正本を開く。回路図はブラウザで拡大できる SVG と KiCad ファイルの両方を掲載した。

| カード | 役割と設計理由 | ピンと回路図 | 検証記録 |
|---|---|---|---|
| [alu8](../hw/cards/alu8/card.json) | [演算と桁上げ先見](../hw/cards/alu8/DESIGN.md) | [配線表](../hw/cards/alu8/WIRING.md)・[SVG](../hw/cards/alu8/svg/alu8.svg)・[KiCad](../hw/cards/alu8/alu8.kicad_sch) | [先見回路の検証式](../hw/cards/alu8/verify.wl) |
| [mul](../hw/cards/mul/card.json) | [4 bit × 4 bit の乗算](../hw/cards/mul/DESIGN.md) | [配線表](../hw/cards/mul/WIRING.md)・[SVG](../hw/cards/mul/svg/mul.svg)・[KiCad](../hw/cards/mul/mul.kicad_sch) | [乗算の照合](../work-in-progress/2026-11-25_mul_card.md) |
| [ram](../hw/cards/ram/card.json) | [16 語の記憶と反転出力](../hw/cards/ram/DESIGN.md) | [配線表](../hw/cards/ram/WIRING.md)・[SVG](../hw/cards/ram/svg/ram.svg)・[KiCad](../hw/cards/ram/ram.kicad_sch) | [書込みと読出し](../work-in-progress/2026-12-04_ram_card.md) |
| [acc](../hw/cards/acc/card.json) | [A の取り込みと LED](../hw/cards/acc/DESIGN.md) | [配線表](../hw/cards/acc/WIRING.md)・[SVG](../hw/cards/acc/svg/acc.svg)・[KiCad](../hw/cards/acc/acc.kicad_sch) | [端子と回路の照合](../work-in-progress/2026-12-15_acc_review.md) |
| [bsel](../hw/cards/bsel/card.json) | [B 入力の選択と黄 LED](../hw/cards/bsel/DESIGN.md) | [配線表](../hw/cards/bsel/WIRING.md)・[SVG](../hw/cards/bsel/svg/bsel.svg)・[KiCad](../hw/cards/bsel/bsel.kicad_sch) | [全入力と演算器への接続](../work-in-progress/2026-12-17_bsel_card.md) |
| [pc](../hw/cards/pc/card.json) | [計数・分岐・保持](../hw/cards/pc/DESIGN.md) | [配線表](../hw/cards/pc/WIRING.md)・[SVG](../hw/cards/pc/svg/pc.svg)・[KiCad](../hw/cards/pc/pc.kicad_sch) | [PC 単体と CPU 接続](../work-in-progress/2026-12-16_pc_card.md) |
| [rsel](../hw/cards/rsel/card.json) | [結果選択・ゼロ検出・黄 LED](../hw/cards/rsel/DESIGN.md) | [配線表](../hw/cards/rsel/WIRING.md)・[SVG](../hw/cards/rsel/svg/rsel.svg)・[KiCad](../hw/cards/rsel/rsel.kicad_sch) | [外部入力と書き戻し](../work-in-progress/2026-12-17_rsel_clk.md) |
| [clk](../hw/cards/clk/card.json) | [速度・位相・停止と再開](../hw/cards/clk/DESIGN.md) | [配線表](../hw/cards/clk/WIRING.md)・[SVG](../hw/cards/clk/svg/clk.svg)・[KiCad](../hw/cards/clk/clk.kicad_sch) | [分周と命令境界](../work-in-progress/2026-12-17_rsel_clk.md) |
| [ctrl](../hw/cards/ctrl/card.json) | [命令デコード・フラグ・制御表示](../hw/cards/ctrl/DESIGN.md) | [配線表](../hw/cards/ctrl/WIRING.md)・[SVG](../hw/cards/ctrl/svg/ctrl.svg)・[KiCad](../hw/cards/ctrl/ctrl.kicad_sch) | [制御と A VALID](../work-in-progress/2026-12-18_ctrl.md) |
| [pmem](../hw/cards/pmem/card.json) | [プログラムメモリ・電源監視・書込保護](../hw/cards/pmem/DESIGN.md) | [配線表](../hw/cards/pmem/WIRING.md)・[SVG](../hw/cards/pmem/svg/pmem.svg)・[KiCad](../hw/cards/pmem/pmem.kicad_sch) | [復帰手順と照合](../work-in-progress/2026-12-18_pmem.md) |

[ローダと電源の検証](../sim/tests/test_pmem_card.py)は整定後の論理を扱う。各ブロックの所属は[基板とカード](design/generated/README.md#基板とカード)を参照。

[io](../hw/cards/io/card.json) は拡張ポートの 8 番（[単体試作条件で reviewed](../work-in-progress/2026-12-21_reviewed_bsel_io.md)）。[設計](../hw/cards/io/DESIGN.md)・[配線表](../hw/cards/io/WIRING.md)・[SVG](../hw/cards/io/svg/io.svg)・[KiCad](../hw/cards/io/io.kicad_sch)・[検証](../work-in-progress/2026-12-19_io.md)。

[reg8_574](../hw/cards/reg8_574/DESIGN.md) は io の出力ポート 8 用（D30、`reviewed`）。core とは別に数える。J3 に直挿しし、U1 側の C1 と io 側の C4 を併用する。[配線表](../hw/cards/reg8_574/WIRING.md)・[実線図](../hw/wiring/reg8_574/svg/reg8_574.svg)・[KiCad](../hw/cards/reg8_574/reg8_574.kicad_sch)。

### 検証と設計審査

- **論理**　[試験手順](../sim/README.md)から [8 の制御と位相](../work-in-progress/2026-12-15_control_wolfram.md) と [Digital による 8 と比較モデル v0.1 の照合](../work-in-progress/2026-12-16_parallel.md) をたどれる。全 65,536 組の乗算は比較モデル v0.1 の Python 試験。Digital では代表プログラムを照合した。
- **16 初版**　[算術条件の検算](../work-in-progress/2026-12-16_ccp16_requirements.md)と[今後の命令試験](design/7400sCCP16.md#命令モデルと-digital-の照合例)を分ける。電卓の[表示形式](design/7400sCCP16.md#初版から備える指数表示)と[受入例](design/7400sCCP16.md#受入例)は実装後の判定基準。
- **配線と電気条件**　[生成器の検査](../hw/README.md)と KiCad の電気ルール検査（ERC）を行う。電流・電圧・タイミングは各カードの解説 5〜6 章と接続相手の両方を確認する。
- **目視**　[DR 資料の規格](DESIGN_DOCS.md#6-完了条件)に沿い、全条件を満たすと `checked`、所有者が解説 8 章のチェックリストを確認すると `reviewed`。基板化済みは `frozen`。試験に通った段階でも目視前のカードは基板化しない。

## 図面、資料の版、関連設計

- [生成図](design/generated/README.md)は正本から作る。[清書図の一覧](design/images/README.md)には対応する章と書き出し日がある。PC-B の経路は更新済みの [データ](design/generated/fig_data.svg)・[制御](design/generated/fig_ctrl.svg)・[クロック](design/generated/fig_clock.svg) を参照。ctrl の制御・表示、pmem の番地選択・ローダ許可・リセットの清書図は 2026-12-18 に更新した。
- [PDF の構成と組み方](handouts/README.md)では 8 bit 版の全体資料とカード別の冊子を分けている。16 bit 版は現時点では[初版の要件と詳細設計案](design/7400sCCP16.md)を参照する。
- [ND712Mk00](../hw/reference/nd712mk00/README.md) は既存の 7 桁ニキシー駆動基板の実績。8 桁の CPU 接続は未検証。[X5Y2DP との連携案](design/BIQUINARY_CPU_PROPOSAL.md)は、8 bit 版の拡張ポートを接点とする独立設計（D47）。
- [作業記録](../work-in-progress/)は日付ごとの判断と当時の未了項目を残す。現在の仕様は各正本を優先する。[ライセンスと適用範囲](../README.md#ライセンス)も参照。
