# 清書図

見やすさを優先して配置を人が決めた図。7400sCCP8 の図と共通の図は Claude Design のキャンバス「7400sCCP8 アーキテクチャ図」、7400sCCP16 の図（`ccp_family.png`・`ccp16_*.png`）はキャンバス「7400sCCP16 図解」で作図し、PNG に書き出したもの。

- 7400sCCP16 は 2027-01-01 に [LustrousSignal](https://github.com/radiann-kswg/LustrousSignalProcessor) へ変わった。`ccp_family.png` と `ccp16_*.png` はその時点までの記録で、描き直さない。
- 正本ではない。内容の正本は `hw/system.json`（ブロック・信号・LED）と `docs/design/SYSTEM.md`（制御・位相・電気規格）。食い違ったら正本を正とし、図を直す。
- 自動生成の全体図（網羅的だが配置は自動）は [`../generated/README.md`](../generated/README.md)。
- 図を直すときは、キャンバスのアートボードを直してから書き出し直す。この PNG を画像編集で直さない。

| ファイル | 内容 | 主に対応する箇所 |
|---|---|---|
| `arch_datapath.png` | データの流れ（バスと IC） | `SYSTEM.md` 1 章、`hw/system.json` の data の信号 |
| `arch_control.png` | 制御の流れ（命令語のビット、制御信号、ストローブ） | `SYSTEM.md` 4 章 |
| `arch_phase.png` | クロック位相と位相表示 LED、74x89 の書き込みタイミング、CK4 の作り方（clk カードの発振・分周・手動と自動の選択）、停止中の位相保持（PH-HOLD） | `SYSTEM.md` 5 章 |
| `arch_boards.png` | 基板の構成（本体・ローダ基板・io 基板と接続口） | `SYSTEM.md` 7.1 節 |
| `main_split.png` | 比較中の案。左右 2 枚の母板のカード配置と外形、60 極のブリッジ基板、案内棒に通して水平に降ろす手順 | `docs/REQUIREMENTS.md` の D87・D88・D91〜D93、`hw/cards/main/DESIGN.md` |
| `main_key.png` | 採用前の案。違うカード・逆向き・列ずれを、ピンが届く前に止める囲い（母板の輪とカードの筒）の平面、降ろす途中の断面、11 種類の突起の位置 | `docs/REQUIREMENTS.md` の D88・D102・D112 |
| `main_stand.png` | 仮の配置案。幅 600 × 奥行 450 mm に、母板 2 枚・ローダ・操作部・保護基板・表示を並べた形とケーブルの長さ | `docs/REQUIREMENTS.md` の D96・D98・D101・D103 |
| `slot_frame.png` | 一部採用（電源電流は未確定）。母板がスロットごとに持つ枠。遅れ（今 660.2 ns、枠 3,800 ns、使える時間 5,000 ns）、信号の電流（駆動する側の保証・入力の枠の合計・今の値）、大きさと電源電流、カードを替えるときの決まり | `work-in-progress/2026-12-22_slot_budget/README.md` 3〜6 章・8 章、`slot_budget.py` |
| `arch_leds.png` | LED 表示の一覧 | `SYSTEM.md` 7.3 節、D39 |
| `arch_nixie.png` | ニキシー表示の概念図（表示バッファ・走査・陰極ドライバ・陽極の切り替え・高圧部） | `docs/ARCHITECTURE.md` 5 章、D17〜D19・D26・D35・D113・D114・D117 |
| `arch_loader.png` | ローダ基板の中の流れ（キー走査・入力レジスタ・番地カウンタ・書き込みの許可と、本体の PM-M・PM-A・RUNSYNC・PH-HOLD） | `hw/system.json` のローダ基板の信号、`SYSTEM.md` のキーの行列走査、D40 |
| `arch_io.png` | io 基板の中の流れ（ポート選択・出力ポート 8・入力ポート 8 と、本体の PM-B・GLUE・RSEL・ZDET・ACC・COND） | `hw/system.json` の io 基板の信号、`SYSTEM.md` 7.4 節、D31・D41 |
| `repo_overview.png` | このリポジトリでできること（設計を読む・エミュレータで動かす・回路図を生成する・資料を組む、の入口と、デモプログラムの結果） | `README.md`、`sim/programs/mul_nixie.asm`、`python -m sim.run` の出力 |
| `dev_phases.png` | 開発の段階（Phase 0〜4 の内容と完了の条件、いまの段階） | `docs/REQUIREMENTS.md` 6 章 |
| `alu8_context.png` | alu8 カードとつながるカード（信号と確定期限） | `hw/cards/alu8/DESIGN.md` 1 章・6 章、`hw/system.json` の signals |
| `alu8_carry.png` | alu8 の中の桁上げの流れ（U1 → U3 → U2、ピン番号つき） | `hw/cards/alu8/card.json`、`DESIGN.md` 2〜4 章 |
| `alu8_j1.png` | alu8 の接続口 J1（版 A）の並び | `hw/cards/alu8/card.json` の connector、`DESIGN.md` 3 章 |
| `mul_context.png` | mul カードとつながるカード、中の構成（U1・U2 に同じ 2 語、RN1 のプルアップ） | `hw/cards/mul/card.json`、`DESIGN.md` 1〜3 章・6 章 |
| `mul_j1.png` | mul の接続口 J1（版 A）の並び | `hw/cards/mul/card.json` の connector、`DESIGN.md` 3 章 |
| `ram_context.png` | ram カードとつながるカード、中の構成（U1・U2 に同じ番地、RN1 の素子を 4 個ずつ使うプルアップ、U3 の戻し） | `hw/cards/ram/card.json`、`DESIGN.md` 1〜3 章・6 章 |
| `ram_j1.png` | ram の接続口 J1（版 A）の並び | `hw/cards/ram/card.json` の connector、`DESIGN.md` 3 章 |
| `acc_context.png` | acc カードとつながるカード、中の構成（R → U1（ACK の立ち上がり）→ A、U2 → 黄 LED 8 灯と RN1） | `hw/cards/acc/card.json`、`DESIGN.md` 1〜3 章・5 章 |
| `acc_j1.png` | acc の接続口 J1（版 A、22 極）の並び | `hw/cards/acc/card.json` の connector、`DESIGN.md` 3 章・5.4 節 |
| `pc_context.png` | pc カードとつながるカード、中の構成（U3 PC-B が IR0..3 と制御 4 本を受けて両段へ配る、U1 の RCO → U2 の ENT、IR4..7 は U2 へ直結） | `hw/cards/pc/card.json`、`DESIGN.md` 1〜3 章 |
| `pc_j1.png` | pc の接続口 J1（版 A、26 極）の並び | `hw/cards/pc/card.json` の connector、`WIRING.md` |
| `pc_pmem_stop.png` | 飛んだ先で止めて再開するときの PC・PM の動き（JP A5 → 停止中のローダ書き込み → 再開 → HLT） | `sim/tests/test_pc.py` の `test_branch_then_stop_and_resume`、`sim/pmem.py` |
| `bsel_context.png` | bsel カード（ALU・乗算器の B 入力選択）とつながるカード。IR0..7 と RAM の DO0..7 を IR12 で選ぶ 74x157 の 2 段（下位 SN74AS157N・上位 SN74F157AN）、ALU・乗算器への B0..7、B を表示する LED-B（SN74ALS244CN、非反転）と RN1 | `hw/cards/bsel/card.json`、`hw/cards/bsel/DESIGN.md` |
| `bsel_j1.png` | bsel カードの接続口 J1（版 A、36 極。信号 25・GND 9・VCC 2）の番号順の並び | `hw/cards/bsel/card.json`、`hw/cards/bsel/DESIGN.md` |
| `rsel_context.png` | rsel カード（演算結果の選択とゼロ検出）とつながるカード。ALU の F0..7 と乗算器の P0..7 を SEL_MUL で選ぶ 74x257 の 2 段（下位 SN74ALS257AN・上位 SN74F257N）、IN で両方を解放して入力ポートが R を駆動する流れ、RN1 の FFh、ZDET（SN74ALS521N）の ZERO_n、R を 0 で点灯する黄 LED の LED-R（SN74ALS760N）と RN2・RN3 | `hw/cards/rsel/card.json`、`hw/cards/rsel/DESIGN.md` |
| `rsel_j1.png` | rsel カードの接続口 J1（版 A、40 極。信号 27・GND 11・VCC 2）の番号順の並び | `hw/cards/rsel/card.json`、`hw/cards/rsel/DESIGN.md` |
| `clk_context.png` | clk カード（手動・自動クロック、4 位相と停止保持）とつながる操作と中の構成。発振 SN74S124N → 分周 SN74LS393N → JP1、U8（SN74ALS05AN）の反転、DEB（SN74HC132N）の NAND 選択で CK4・RST_n、PHASE（SN74ALS74AN）・PH-HOLD（SN74F157AN）・RUNSYNC（SN74F109N）・PHDEC（SN74LS139AN）と EN、赤・緑の位相 LED | `hw/cards/clk/card.json`、`hw/cards/clk/DESIGN.md` |
| `clk_j1.png` | clk カードの接続口 J1（版 A、22 極。信号 10・GND 10・VCC 2）の番号順の並び | `hw/cards/clk/card.json`、`hw/cards/clk/DESIGN.md` |
| `ctrl_context.png` | ctrl カード（命令デコード・フラグ・制御信号と表示）とつながるカードと中の構成。IR8..15、T0_n・T2_n・T3_n、COUT_n・ZERO_n・EXTC5..7 を受け、74x154（CD74HCT154E）・74x151 ×2（SN74F151BN・SN74ALS151N）・グルー 6 個で M・CN_n・SEL_MUL・IN・書き込みと PC の制御を作る。C・Z は 74x74（U4）、A VALID は 74x74（U13）で保持し、赤 8 灯・緑 5 灯を 74x241・74x05 で点ける | `hw/cards/ctrl/card.json`、`hw/cards/ctrl/DESIGN.md` |
| `ctrl_j1.png` | ctrl カードの接続口 J1（版 A、40 極。入力 18・出力 11）の番号順の並び。CCK・ZCK と A_VALID はカードの外へ出さない | `hw/cards/ctrl/card.json`、`hw/cards/ctrl/WIRING.md` |
| `pmem_context.png` | pmem カード（命令語の記憶、ローダと電源の切替）とつながるカードと中の構成。PC とローダ番地を 74x157 ×2 で選び、SRAM（AS6C6264）×2 の 16 bit を 74x244 ×2 で IR へ出す。PM-GUARD（74x132・74x32・74x74・74x11）が LOE_n・PWE_n の要求を停止 T0 だけ LBUF_n・WE_n として許可し、MAX691A と電池で電源断の保持と復電後の書き込み拒否を行う。番地 8 灯（74x541）と命令語 16 灯（74x240 ×2） | `hw/cards/pmem/card.json`、`hw/cards/pmem/DESIGN.md` |
| `pmem_j1.png` | pmem カードの接続口 J1（版 A、76 極。75 番 NC・76 番 GND）の番号順の並び | `hw/cards/pmem/card.json`、`hw/cards/pmem/WIRING.md` |
| `reg8_574_context.png` | reg8_574 カード（74x574 の 8bit レジスタ）とつながるカード。版 A では io の J3 に直挿しする出力ポート 8 で、A0..7 を OSTB8_n の H に戻る縁で取り込み、OUT0..7 で LED と J4 へ出す。U1 脇の C1、OE_n を駆動する io の SW9・R9、io 側の C4 も描く（2026-12-21 reviewed） | `hw/cards/reg8_574/card.json`・`DESIGN.md`、`hw/cards/io/DESIGN.md`・`WIRING.md`、`hw/system.json` の OUTPORT・OSTB8_n・OUT0..7 |
| `reg8_574_j1.png` | reg8_574 カードの接続口 J1（版 A、io J3 直挿し専用の 20 極。GND 1 本と C1・C4）の番号順の並び。機械寸法と実測は別判定 | `hw/cards/reg8_574/card.json` の connector、`DESIGN.md`、`WIRING.md` |
| `exchange_plan.png` | 設計案（未採用。io の 8 番だけ D48 で確定）。換装計画の組む順（core 10 枚 → ローダ → I/O 基板 → 交換カード、並行して 16 の受入試験）、I/O 番号 0〜F の割り当て、最初の交換試験（8 bit 比較 CMP。15 と 14 で `IN 9` が 04h） | `docs/design/EXCHANGE.md` 1〜3 章 |
| `loader_states.png` | 設計案（未採用）。ローダの 7 状態（LOCK・READ・SELECT・WRITE・PULSE・HOLD・RETURN）と 74x174 の状態符号、LOE_n・PWE_n の要求、状態ごとにできる操作、書込終了時の競合の分岐（番地を送らず RETURN）、PANEL_OK の合成（pmem 側の送信ゲート。型は審査中）、174 の 6 ビット割付案、FF 番地へ A55A を書く正常の記録例と競合の記録例 | `docs/design/LOADER.md` 2・4 章（4.1 節） |
| `loader_led_read.png` | 手動ローダ入門の 1 章。pmem の番地 LED 8 個（D8〜D1）と命令語 LED 16 個（D24〜D9）を 4 個ずつ区切り、8・4・2・1 を足して FF と A55A を読む。D9 も点けば A55B になる例 | `docs/handouts/7400sCCP8_loader/led.md`、`hw/cards/pmem/DESIGN.md` 3 章 |
| `loader_write_steps.png` | 手動ローダ入門の 2 章。FF 番地に A55A を書いて読み戻す 7 つの手順（STOP・READ → F F AS → A55A → WRITE → WI → READ → RD）と、各手順でのローダの入力 LD・本体の番地・本体の命令語の表示 | `docs/handouts/7400sCCP8_loader/use.md`、`docs/design/LOADER.md` 3・4 章 |
| `loader_bus_owner.png` | 手動ローダ入門の 3 章。1 回の書込みで LOE_n・OE_n・LBUF_n・PWE_n・WE_n の H と L が 8 つの区間でどう変わり、データ線 PD の送り手が SRAM → なし → ローダ → なし → SRAM と替わるか | `docs/handouts/7400sCCP8_loader/bus.md`、`hw/cards/pmem/DESIGN.md` 3.2・6.2 節 |
| `manual_parts.png` | 操作マニュアルの 2 章。さわる所（ローダ・操作部・io 基板）11 か所と見る所 12 か所の名前とはたらき。並びは略図 | `docs/design/SYSTEM.md` 5.2・7.3 節、`docs/design/LOADER.md` 3 章、`hw/cards/io/DESIGN.md` |
| `manual_step.png` | 操作マニュアルの 6 章。STEP を 5 回押すあいだの RUN・位相・番地・命令語・A の変化。A に 42 が入るのは 5 回目 | `docs/design/SYSTEM.md` 5 章、`hw/cards/clk/DESIGN.md` 3.2 節 |
| `manual_word.png` | 操作マニュアルの 7 章。命令 4 桁（0A42・2905・3900・F201）を左から順に読む | `docs/ARCHITECTURE.md` 3 章、`sim/isa.py` |
| `manual_loop.png` | 操作マニュアルの 8 章。3・2・1・0 と数える 6 語のプログラムと、8 番の LED・Z の変化 | `sim/run.py` の実行結果 |
| `panel_ok_review.png` | 審査案（未採用）。PANEL_OK を 30 本目の線にする場合の境界（pmem J1.75、本体 J10.75 と J12.61 を同一ネット、loader_port J1.61、J12 は 30 信号）、仮記号 T・S・G・F と 74x174 による許可の経路、許可を失ってから書込み要求が止まるまでの時間（292・489・85・106 ns の試算）、断線直後の書込みの危険、確かめたことと採用前の条件 | `docs/design/PANEL_OK.md` |
| `rev_a_dr.png` | 版 A の図面照合（所有者の目視 DR の下準備）。94 項目（整合 80・不一致 0・実測と現物待ち 13・図だけでは未確認 1）のカードごとの内訳、所有者の確認順 ①〜④、生成器と ERC の結果 | `work-in-progress/2026-12-20_rev_a_dr.md`、`docs/design/J1.md` |
| `wiring_guide.png` | 別冊の配線図集（版 A、全 15 図）の読み方。DIP の上面の並び・● は接続・点のない交差は通過・× は未接続・同じ名前はつながる、`U1.15` の読み方、最初の 1 本（01 pc の `CARRY` と分かれる `CK_I`）、カードをまたぐ `ACK`（ctrl → 本体 → acc）と`OSTB8_n`（io → reg8_574。受け側の名前は `CLK`）、15 図の並びとまずたどる信号 | `hw/wiring/README.md`、各カードの `WIRING.md` |
| `errata_rev_a.png` | 2026-12-20 発行分の訂正と差し替え。PANEL_OK は版 A では未採用（J12 は 29 信号、J10.75 と J12.61 はそれぞれ NC）、冊子ごとの扱い（本冊は訂正表と用紙、配線図集は原版のまま、配線チェックリストは表紙を直接修正）、本文・表紙の訂正 4 枚、回路図の差し替え 12 枚（外す頁と入れる図）、統合版の本冊 15 冊（カードは回路図の次に確認票、J1 割当は 14〜19 頁に図 11・14・15 と確認票） | `docs/handouts/7400sCCP8_errata/`、`scripts/integrate_handouts.py` |
| `io8_select.png` | 8 番の入出力基板 io（カード定義 reviewed）。本体側の PM-B・ctrl・ACC と J1（拡張ポート 60 極）、U1 SN74F138N（PSEL-I）・U2 SN74ALS138AN（PSEL-O）による読出し・書込みの選択、U3 SN74ALS244CN のスイッチ入力（SW1〜8）、J3 に挿す reg8_574 の出力保持と黄 LED・観測用の J4、SW9 による出力の許可、IEN8_n・OSTB8_n の時刻 | `hw/cards/io/card.json`、`hw/cards/io/DESIGN.md` 2〜6 章、`docs/design/IO8.md` 1〜3 章 |
| `io_j1.png` | io カードの接続口 J1・J2（拡張ポート 60 極、2 × 30）の番号順の並び。奇数番に信号 25 本と +5 V 5 本、偶数番は全部 GND（28〜44 の 9 本は測定帰路の `GND*`）。J3（reg8_574 用 20 極）・J4（観測用 16 極）の要点 | `hw/system.json` の `ports.expansion`、`hw/cards/io/card.json`、`hw/cards/io/WIRING.md` |
| `mb_j1_map.png` | 本体の接続口 J1〜J13（版 A、D49 で採用・目視 DR 前）。相手のカード、極数と内訳（信号・5 V・GND・NC）、電流の試算、同じ極数で取り違えやすい組、番号の向き、採用の前に見る点 | `docs/design/J1.md`、`docs/design/J1_PINS.md` |
| `mb_j12_loader.png` | ローダの接続口 J12（64 極、2 × 32）の番号順の並びと信号の向き。NC（J10 の 75 番と J12 の 61 番は別々）と `GND*`（28〜44 の偶数）の扱い、64 極にした理由、操作部 J13（10 極）、RUN_SW と RUN の約束 | `docs/design/J1.md`「ローダの予約と結線」、`docs/design/J1_PINS.md` |
| `ccp_family.png` | 両機の入口。8 の設計に登場する 40 種（カード草案 32 種＋システム定義のみ 8 種）と、別枠の換装候補 141、8 から外れた 245（16 に残すかは審査待ち）を 16 が受け継ぎ、追加候補 169・299・670 に役割を与える（45 種は全候補採用時の目標値） | `docs/design/7400sCCP16.md` 1 章、`docs/REQUIREMENTS.md` 16-D01 |
| `ccp16_extensions.png` | 16 初版の演算。標準 MUL（R0 × R2 → R1:R0）と、拡張 DIV・POW の実行順（呼出し先の表 → 本体のルーチン → 復帰、DIV は値・POW は番地を渡す、算術エラーは C＝1、実行手段なしは書込み前に停止）。専用カードは第 2 版以降の任意経路 | `docs/design/7400sCCP16.md` 3 章・5 章 |
| `ccp16_calculator.png` | 16 初版の電卓の表示。`−1.2345678e−03`（ニキシー管 8＋2 桁、仮数符号・小数点・e・指数符号は別枠）と、√2（近似、Z＝0）と √4（正確、Z＝1）の比較 | `docs/design/7400sCCP16.md` 4 章 |
| `ccp16_inherit.png` | 設計案（数量は未確定）。16 初版で 8 の役割を受け継ぐカード案。45 種（継承 41・別枠の 141・追加の 169・299・670）を 5 群の IC の札で示し、最初に試す 3 例（下位 8 bit の入出力、左右シフト、部分積の読戻し）を添える | `docs/design/INHERIT16.md` |
| `ccp16_boards.png` | 条件つきの決定（16-D25、審査待ち）。16 の母板 5 枚（計算板 2・番地とクロック・主記憶は B5、制御は A4）の分け方、8 の先行 6 枚のカードの置き場所（カードと母板は同じ縮尺）、板の間を通る 143 本の内わけ、書込みの保護を移すローダの板（縮尺は合わせていない）、SRAM と電池に戻る場合との比較、CPU のほかの分け方 3 通りとの比較 | `docs/design/REQUIREMENTS16.md` 3・4 章、`work-in-progress/2026-12-23_ccp16_requirements/ctl16.py`、`work-in-progress/2026-12-24_ccp16_carry/carry16.py` |
| `ccp16_write.png` | 提案（審査待ち）。16 の実行中の書込みを守る案。番地の区切り（0000〜3FFF プログラム・4000〜7FFF データとスタック・8000 以上は記憶なし）、ST とローダの位相ごとに値を出す IC と空きの位相、電源の許可が落ちてから 20 µs の電圧と書込み 1 回の終わり | `docs/design/REQUIREMENTS16.md` 5.1・5.2 節、`work-in-progress/2026-12-23_ccp16_requirements/run_write.py` |
| `ccp16_port.png` | 付けるのは決定（16-D17）、中身は審査待ち。16 へ機械から語を送る受け口。キーと並べて入口だけを切り替える道、1 打ごとに返事を待つ受け渡し（走査 3 周）、間違いの種類と最初に見つける所、語の数と入れる時間 | `docs/design/REQUIREMENTS16.md` 5.2 節、`work-in-progress/2026-12-24_ccp16_port/` |
| `ccp16_isa.png` | 提案（審査待ち）。16 の命令語の 4 桁の意味（例 `1935`＝`ADD R3,R5`）、命令ごとの位相（計算・LD は 4、ST・CALL は 7、拡張命令は 8）と主記憶のデータ線に値を出すもの、汎用レジスタ 4・8・16 本の時間と IC の数の比較（8 本は 16-D15 で決定） | `docs/design/ISA16.md`、`work-in-progress/2026-12-23_ccp16_requirements/isa16.py` |
| `ccp16_mulstep.png` | 提案（審査待ち）。16 の MUL の中の動き。1234 × 5678 の 1 行目を 2 回に分けて足す例、69 位相の内わけ、R2 の 1 桁にかかる 16 位相、ほかの足し方（1 bit ずつ、基本命令だけ）との位相・時間・IC の数の比較。比較モデル v0.1 の `ccp16_mul.png` とは別の図 | `docs/design/ISA16.md` 6 章、`work-in-progress/2026-12-23_ccp16_requirements/mul16.py` |
| `ccp16_quarter.png` | 提案（審査待ち）。16 の値の通り道（読出し線と結果の線に値を出すもの 4 つずつと、取り込むもの）、1 位相を q0〜q3 に 4 等分した動き、取り込みを q3 の真ん中と終わりの 2 回に分ける所、経路ごとに要る時間と 10 µs で使える時間 | `docs/design/ISA16.md` 7 章、`work-in-progress/2026-12-23_ccp16_requirements/ctl16.py` |
| `ccp16_clock.png` | 動きは決定（16-D20〜D23）、回路は提案（審査待ち）。16 のクロックの回路。区切りの時計は止めずに位相の進みだけを止める形、5 つの使い方（続けて走る・手動 STEP・停止・止まる条件・RESET）の区切りの並び、取り込む縁と線を放す縁の余りの前後の比較、総当たりと固着の結果 | `docs/design/ISA16.md` 7 章、`work-in-progress/2026-12-24_ccp16_clock/` |
| `ccp16_watch.png` | 止まり方は決定（16-D24）、回路は提案（審査待ち）。16 の書込みの窓を、クロックの外から見張る回路（主記憶の板の IC 4 個）、正しい書込みと、要求が消えない・時計が速すぎる場合の線の動き、窓が閉じない固着の数（13 → 0）と見張り自身の故障 28 通り、RESET の配り先と板ごとの 5 V の監視の下限、制御の線 216 本の負荷 | `docs/design/REQUIREMENTS16.md` 5.1・5.3 節、`work-in-progress/2026-12-24_ccp16_drive/` |
| `ccp16_select.png` | 提案（審査待ち）。16 の書込みの見張りの試し方（灯 2 つと表示で確かめる 4 つの手順と、黙って壊れる 12 通りをどの手順で見つけるか）、SRAM の選択に付ける条件、書込みの線が L に固まる 3,008 通りと要求が H に固まる 742 通りでプログラムが壊れる数の比較 | `docs/design/REQUIREMENTS16.md` 5.1 節、`work-in-progress/2026-12-24_ccp16_selftest/` |
| `ccp16_datapath.png` | 比較モデル v0.1 専用。SN74S181 × 4 と SN74S182 × 1 の 16 bit 演算部（C4・C8・C12 の並列生成、C16 から C） | `docs/design/7400sCCP16_PROPOSAL.md` 4 章 |
| `ccp16_mul.png` | 比較モデル v0.1 専用。FFh × FFh を 4 bit の部分積 4 個で合成し、`00065025` を表示する（初版の MUL でも実測でもない） | `docs/design/7400sCCP16_PROPOSAL.md` 4 章、`sim/programs/ccp16_mul.asm` |

書き出し: 2026-11-23。`hw/system.json` v0.3（ブロック 53・信号 64・LED 85）に対応。`arch_phase.png`・`arch_leds.png`・`arch_boards.png` は D29 の改訂（位相 LED を Q1 = 赤・Q2 = 緑で点け、T2 黄・T3 緑。駆動は LED-PH）に合わせて同日に書き出し直した。`alu8_*.png` の 3 枚は同日、`hw/cards/alu8/card.json`（a6a88ae 時点）から作図した。

`mul_*.png` の 2 枚は 2026-11-25 に `hw/cards/mul/card.json` から作図し、書き出した（キャンバスの MulContext・MulJ1）。

`ram_*.png` の 2 枚は 2026-12-04 に `hw/cards/ram/card.json` から作図し、書き出した（キャンバスの RamContext・RamJ1）。

`arch_datapath.png`・`arch_control.png`・`arch_boards.png` は 2026-12-04 に、RAM の上位を 74x189 にした変更（`hw/system.json` 0.4-draft）に合わせて書き出し直した。

`arch_nixie.png` は 2026-11-25 に `docs/ARCHITECTURE.md` 5 章の概念図（Mermaid）と D17〜D19・D26・D35 から作図し、書き出した（キャンバスの Nixie）。設計資料 PDF では、この Mermaid の図をこの図に差し替えて載せる。 2026-12-22 に、第 1 弾の製作対象になったこと（D95）、陰極ドライバの SN74141N を独立カードのソケットに載せること（D117・D26）、7 桁から試すこと（D114）、表示制御（D113）を反映して描き直した。同日、絶縁の境界の案（D123）と高圧の通電の保留（D124）に合わせて注記を直した。

`arch_loader.png`・`arch_io.png` は 2026-11-25 に `hw/system.json`（v0.3）の信号から作図し、書き出した（キャンバスの Loader・Io）。生成物の全体図（`../generated/fig_loader.svg`・`fig_io.svg`）と同じ内容を、配置を人が決めて描き直したもの。

2026-12-06 に、2026-12-04 の目視レビューの指摘を受けて次の 6 枚を直し、書き出し直した。

- `arch_datapath.png`・`arch_io.png`: R バス（R0..7）を 1 本の共有バスとして描いた。RSEL と入力ポートが同じ線へ出し、ACC と ZDET が同じ線を受ける。4bit 以下の束は細い線にした。
- `ram_context.png`: `RQ0..3_n` と `RQ4..7_n` を別の束にし、それぞれ RN1 の素子（2〜5 番、6〜9 番）と U3 の入力へつないだ。RN1 は 1 個の部品で、図では素子 4 個ずつに分けて描いている。
- `alu8_j1.png`・`mul_j1.png`・`ram_j1.png`: 電源電流の最大値を各カードの `DESIGN.md` 5.4 節に合わせた（約 555 mA・約 280 mA・約 229 mA）。

2026-12-11 に、15 枚すべてを基板の見た目に変えて書き出し直した（内容は変えていない。図の中の色の説明は新しい色名に直した）。

`dev_phases.png` は 2026-12-11 に `docs/REQUIREMENTS.md` 6 章の段階計画から作図し、書き出した（キャンバスの Phases）。段階が進んだら「済み」「いま」の印を直す。

`repo_overview.png` は 2026-12-12 に、README の冒頭に置く図として作図し、書き出した（キャンバスの Overview）。入口のコマンドやデモの出力が変わったら直す。ニキシー管の数字は、値の書体（ヘッドアップデイジー）を 48 px で使っている。

`arch_leds.png` は 2026-12-15 に、acc カードの設計で LED-A を 74x240（SN74ALS240AN）にした変更（`hw/system.json` 0.5-draft）に合わせ、acc の駆動欄だけを直して書き出し直した（キャンバスの Leds）。

`acc_*.png` の 2 枚は 2026-12-15 に `hw/cards/acc/card.json` と `DESIGN.md` から作図し、書き出した（キャンバスの頁「acc カード」の AccContext・AccJ1）。J1 は回路図の記号（22 極の 1 列）に合わせて番号順に並べた。

`arch_datapath.png`・`arch_control.png`・`arch_boards.png` は 2026-12-16 に、pc に PC-B（74x573、常時透過）を足した変更（`hw/system.json` 0.6-draft、`SYSTEM.md` v0.7）に合わせて書き出し直した。データの流れでは IR0..3 が PC-B を通って PC-L へ、IR4..7 が PC-H へ直結する。制御の流れでは PCK・PC_EN・PC_LD_n・RST_n が PC-B を通って両段へ配られる。

`pc_*.png` の 3 枚は 2026-12-16 に作図し、書き出した（キャンバスの頁「pc カード」の PcContext・PcJ1・PcPmemStop）。`pc_context.png`・`pc_j1.png` は `hw/cards/pc/card.json` と `DESIGN.md` から、`pc_pmem_stop.png` は `sim/tests/test_pc.py` の分岐・停止・再開の試験と `sim/pmem.py` から描いた。J1 は回路図の記号（26 極の 1 列）に合わせて番号順に並べた。

`repo_overview.png`・`dev_phases.png` は 2026-12-16 に、右上へ「7400sCCP8 用の図」の札を足して書き出し直した（中身は変えていない）。

`ccp_family.png`・`ccp16_extensions.png`・`ccp16_calculator.png`・`ccp16_datapath.png`・`ccp16_mul.png` は 2026-12-16 に、`docs/REQUIREMENTS.md` v0.6（16-D01〜10）と `docs/design/7400sCCP16.md`・`7400sCCP16_PROPOSAL.md` から作図し、書き出した（キャンバス「7400sCCP16 図解」の頁「両機の入口」の Main、頁「16 初版」の Extensions・Calculator、頁「比較モデル v0.1」の Datapath16・Mul16）。比較モデルの 2 枚は図の中に「比較モデル v0.1 専用」の札を付けている。初版の記号の素子・走査方法、√4 の空いた桁の表示は未決なので、決まったら `ccp16_calculator.png` を直す。

`bsel_*.png` の 2 枚は 2026-12-17 に `hw/cards/bsel/card.json` と `DESIGN.md`（draft）から作図し、書き出した（キャンバスの頁「bsel カード」の BselContext・BselJ1）。J1 は回路図の記号（36 極）に合わせて番号順に並べた。`ccp_family.png` は同日、bsel の追加で 157・244 がカード草案に移ったのに合わせ、8 bit 欄の内訳を草案 13 種＋システム定義 28 種に直して書き出し直した（41 種は変わらない）。

`arch_control.png`・`arch_io.png`・`arch_loader.png`・`arch_boards.png`・`arch_phase.png` は 2026-12-17 に、`SYSTEM.md` v0.9（`hw/system.json` 0.8-draft）の変更に合わせて書き出し直した。本体の GLUE は 74x00 ×2・74x11・74x30・74x32 ×2 の 6 個、ローダ板の LGLUE は 74x00・74x10 の 2 個にした。RUN/STOP は PH-HOLD（74x157）を通して命令の切れ目で取り込み、停止中は位相を T0 に留める（`arch_phase.png` の下段、`arch_loader.png` の RUNSYNC・PH-HOLD）。`arch_boards.png` には、金茶の箱が希少 IC の載るカードを表す旨の凡例を足した。

`reg8_574_*.png` の 2 枚は 2026-12-17 に `hw/cards/reg8_574/card.json` と `hw/system.json` から作図し、書き出した（キャンバスの頁「reg8_574 カード」の Reg8Context・Reg8J1）。`DESIGN.md` はまだ無いので、`card.json` の notes と `SYSTEM.md` 10 章の決めることを図に添えた。

`rsel_*.png`・`clk_*.png` の 4 枚は 2026-12-17 に `hw/cards/rsel`・`hw/cards/clk` の `card.json` と `DESIGN.md`（draft）から作図し、書き出した（キャンバスの頁「rsel カード」の RselContext・RselJ1、頁「clk カード」の ClkContext・ClkJ1）。J1 は回路図の記号に合わせて番号順に並べた。同日、`SYSTEM.md` v0.10（`hw/system.json` 0.9-draft）に合わせて次の 3 枚を書き出し直した。`arch_phase.png` は CK4 の作り方（分周出力と MAN の反転、手動と自動の NAND 選択、速さの目安）の節を足し、PH-HOLD を SN74F157AN、EN を PHDEC（SN74LS139AN）の第 2 群とし、停止解除後の最初の CK4↑ は RUN の取り込みだけで T0 に留まることを書いた。`arch_leds.png` は R の表示を 0 で点灯（SN74ALS760N、00h で全点灯）とし、草案のあるカード（rsel・clk）の駆動 IC を実型番にした。`ccp_family.png` は rsel・clk の草案化に合わせ、8 bit 欄の内訳を草案 23 種＋システム定義 18 種に直した（41 種は変わらない）。

2026-12-16 から 12-23 までは、書き出した PNG を 64 色に減色して保存していた（見た目の差は出ない範囲で、大きさは約 4 分の 1）。


`ctrl_*.png`・`pmem_*.png` の 4 枚は 2026-12-18 に `hw/cards/ctrl`・`hw/cards/pmem` の `card.json` と `DESIGN.md`（draft）から作図し、書き出した（キャンバスの頁「ctrl カード」の CtrlContext・CtrlJ1、頁「pmem カード」の PmemContext・PmemJ1）。J1 は回路図の記号に合わせて番号順に並べた。同日、`SYSTEM.md` v0.12（`hw/system.json` 0.11-draft）に合わせて次の 7 枚を書き出し直した。`arch_control.png` は IR11 を GLUE へ、分岐条件を IR8..10 とし、COND への G_n と、ACK・RST_n で動く A VALID を足した。`arch_leds.png` は 86 灯とし、草案のあるカードの駆動 IC を実型番にして、ctrl の緑に A VALID と停止（HLT）を足した。`arch_loader.png` は LGLUE からの LOE_n の矢印を PM-GUARD からの LBUF_n（停止 T0 だけ）に替え、ローダ線を 29 本とした。`arch_boards.png` は ctrl・pmem の部品と 29 本のリボンケーブルを直した。`arch_phase.png` は RESET の復帰経路と、復電後は READ と WI の解除まで書き込みを拒むことを書いた。`pc_pmem_stop.png` は LOE_n・PWE_n の要求、LBUF_n・WE_n の許可と再開の保留を足した。`ccp_family.png` は ctrl・pmem の草案化に合わせ、8 bit 欄の内訳を草案 31 種＋システム定義 10 種に直した（41 種は変わらない）。`arch_datapath.png` は v0.12 と食い違いが無いので書き出し直していない。

`exchange_plan.png`・`loader_states.png`・`io8_select.png`・`ccp16_inherit.png` の 4 枚は 2026-12-18 に、同日の機能設計案（`docs/design/EXCHANGE.md`・`LOADER.md`・`IO8.md`・`INHERIT16.md`、基準 `c5c50ce`）から作図し、書き出した（キャンバス「7400sCCP8 アーキテクチャ図」の頁「換装計画・ローダの状態・8 番 I/O（設計案）」の ExchangePlan・LoaderStates・Io8Select、キャンバス「7400sCCP16 図解」の頁「8 から受け継ぐカード案」の Inherit16）。どれも `hw/system.json` に入っていない案なので、図の右上に「設計案」の札を付けた。現行の構成を描いた `arch_loader.png`・`arch_io.png`・`reg8_574_context.png` は変えていない。案を採用して正本を変えるときに、この 4 枚と合わせて直す。個数の内訳（8 の 41 種＋別枠 1 種）は変わらないので `ccp_family.png` は書き出し直していない。

`loader_states.png` は 2026-12-19 に、`docs/design/LOADER.md` の 4 章と 4.1 節（基準 `a8294c3`）に合わせて書き出し直した。PULSE から HOLD へ進む条件を「全キー解放または競合の検出」にし、競合なら HOLD で番地を送らずに必ず RETURN へ進む分岐、各状態の 74x174 の符号（LOCK＝000・READ＝001・RETURN＝010・SELECT＝100・WRITE＝101・PULSE＝110・HOLD＝111）、6 ビットの割付案（1Q がバス要求を兼ねる、4Q＝PULSE、5Q＝全キー解放、6Q＝再開許可）と、FF で WI から別のキーへ移る競合の記録例を足した。高さは 1216 から 1600 に変わった。まだ `hw/system.json` に入っていない案なので「設計案」の札は残し、`arch_loader.png` は変えていない。

次の 11 枚は 2026-12-19 に、`hw/system.json` 0.12-draft・`SYSTEM.md` v0.13 に合わせて文字だけを直し、書き出し直した（配置は変えていない）。ポート番号の帯分け（D48）で io 基板が 8 番になったので、`arch_io.png`・`arch_boards.png`・`arch_leds.png`・`reg8_574_context.png`・`reg8_574_j1.png` の出力ポート・入力ポートを 8 番に、`OSTB0_n`・`IEN0_n` を `OSTB8_n`・`IEN8_n` にした。`io8_select.png` は札を「番号は D48 で確定・回路は設計案」に替え、`exchange_plan.png` は冒頭の説明だけを直した（札は設計案のまま）。`ctrl_context.png` は U2 を SN74F151BN に、`pmem_context.png` は U1 を SN74HCT157N にし、`ctrl_j1.png`・`pmem_j1.png` は電源の試算を約 202 mA・約 364 mA にした（キャンバスの Io・Boards・Leds・Reg8Context・Reg8J1・Io8Select・ExchangePlan・CtrlContext・CtrlJ1・PmemContext・PmemJ1）。

次の 5 枚は 2026-12-19 に、`hw/system.json` 0.13-draft・`SYSTEM.md` v0.14（拡張ポート 60 極と 8 番の io カード、基準 `fedba69`）に合わせて書き出した。`io8_select.png` は `hw/cards/io/card.json` と `DESIGN.md`（draft）から描き直し、HC の例と「実型番・端子未決」の注記を外して、実型番（SN74F138N・SN74ALS138AN・SN74ALS244CN、J3 に reg8_574）、J1 の端子番号、SW9、J4、J2 を入れた。札は「カード定義 draft」。高さは 1204 から 1224 に変わった。`io_j1.png` は新規で、J1・J2 の 60 極を番号順に並べ、J3・J4 の要点を添えた。`arch_io.png` は脚注に、`arch_boards.png` は拡張ポートの箱と線のラベルに「60 極（2 × 30）。信号 25 本、+5 V 5 本、GND 30 本」を補った（配置は変えていない）。`ccp_family.png` は io の草案化で 74x138 がカード草案へ移ったのに合わせ、8 bit 欄の内訳を草案 32 種＋システム定義 9 種に直した（41 種は変わらない）。キャンバス「7400sCCP8 アーキテクチャ図」に頁「io カード」を足して Io8Select を移し、IoJ1 を置いた（頁「換装計画・ローダの状態（設計案）」は ExchangePlan・LoaderStates の 2 枚になった）。Io・Boards は頁「基板の構成と io・ローダ」、`ccp_family.png` はキャンバス「7400sCCP16 図解」の Main。

次の 3 枚は 2026-12-19 に、J1 割当案（版 A。`docs/design/J1.md`・`J1_PINS.md`、基準 `064a047`）に合わせて書き出した。`mb_j1_map.png` は新規で、本体の接続口 J1〜J13 を極数の帯（信号・5 V・GND・予約の内訳）で並べ、同じ極数で取り違えやすい組（40 極の J1・J6・J7、22 極の J4・J9）、番号の向き、採用の前に見る点を添えた。`mb_j12_loader.png` は新規で、ローダの接続口 J12 の 64 極を番号順に並べ、予約端子（J10 の 75 番と J12 の 61 番は別々の未接続）、64 極にした理由、操作部 J13 の 10 極を添えた。どちらも所有者の確認前の案なので、図の右上に「固定候補　確認前」の札を付けた。`arch_boards.png` はローダ接続口の箱の「34 ピン案」を「初期案 34 ピン／割当案 64 極」に直した（配置は変えていない。`SYSTEM.md` 7.1 節の記述に合わせた）。キャンバス「7400sCCP8 アーキテクチャ図」の頁「基板の構成と io・ローダ」に MbJ1Map・MbJ12 を置いた。`arch_loader.png` と各カードの `*_j1.png` は変えていない。版 A を採用して正本を変えるときに、この 2 枚と合わせて直す。

次の 15 枚は 2026-12-19 に、版 A の採用（D49。`hw/system.json` 0.14-draft・`SYSTEM.md` v0.15・`docs/design/J1_PINS.md`、基準 `55c2a5b`）に合わせて書き出し直した。`mb_j1_map.png` は札を「版 A 採用　目視 DR 前」にし、本体の接続口 13 口・488 極（信号 309・VCC 27・GND 150・NC 2）を NC 込みの帯で示した。J10 は 76 極、J11・J12 には「GND* 9 本」の札を付け、試作の前に確かめる点（取り違え・NC・`GND*`・旧 74 極と混用しない・電流）を添えた。高さは 1526 から 1636 に変わった。`mb_j12_loader.png` は 64 極の並びで 28〜44 の偶数を `GND*`、61 番を NC にし、NC の約束、64 極にした理由（34 極の初期案は撤回）、操作部 J13、運転の約束（RUN_SW は READ の確認まで L、RUN は clk の RUNSYNC が返す状態、RUN=L だけでは許可にならない）を添えた。高さは 1190 から 1282 に変わった。`arch_boards.png` はローダ接続口を「J12　64 極（2 × 32）」、拡張ポートを J11 にし、ケーブルの添え字を信号と電源・GND・NC の内訳に直した。`arch_loader.png` は脚注を 64 極・61 番 NC・`GND*`・RUN_SW と RUN の約束に直した。`pmem_j1.png` は 76 極（75 番 NC、76 番 GND）にし、高さは 1294 から 1322 に変わった。`io_j1.png` は 28〜44 の偶数を `GND*` で示し、高さは 1134 から 1200 に変わった。core 9 枚の `*_j1.png`（alu8・mul・ram・acc・bsel・rsel・ctrl・pc・clk）は題を「版 A」にし、「決めること（DR）」の書き出しを「端子の並びは版 A（D49）で固定」にした。端子の並びは変えていない。キャンバス「7400sCCP8 アーキテクチャ図」の版 1797656871-5ed1。

2026-12-21 に、目視 DR の 4 者の突き合わせ（REQUIREMENTS v0.25 の D14）に合わせて 2 枚を直した。`mb_j1_map.png` は札を「版 A 採用　本体は目視 DR 済み」にし、「取り違え」の注記を、逆向きは非対称な M3 支柱（1 本を 1 番側へずらす）でピンが触れる前に止め、片列ずれと異なるカードはスロット別の位置決めで防ぐ、に直した（`docs/design/J1.md`「向きと取り違えの防止」）。`mb_j12_loader.png` は札を「版 A 採用　目視 DR 中」にし、目視 DR は所有者の確認待ち（loader_port の 3 項目）と書いた。端子の並びと高さは変えていない。キャンバス「7400sCCP8 アーキテクチャ図」の版 1797835294-4ba2。

次の 3 枚は 2026-12-20 に、同日の夜間作業の記録（`docs/design/PANEL_OK.md`・`work-in-progress/2026-12-20_rev_a_dr.md`、基準 `4d35911`）から書き出した。`panel_ok_review.png` は新規で、札は「審査案（未採用）」。版 A（J10.75 と J12.61 は独立 NC）は変えていない。`rev_a_dr.png` は新規で、札は「所有者の確認前」。所有者の確認欄の代わりにはならない。`loader_states.png` は PANEL_OK の合成の箱を「2 入力 NOR」から「送信ゲート（審査中）」に、脚注を「版 A は 29 本＋電源」に直した（配置と高さは変えていない）。キャンバス「7400sCCP8 アーキテクチャ図」の頁「換装計画・ローダの状態（設計案）」に PanelOk、頁「基板の構成と io・ローダ」に RevADr を置いた（版 1797719735-4d71）。

`wiring_guide.png` は 2026-12-20 に、同日の別冊の配線図集（`hw/wiring/README.md`、基準 `eac79c4`）から書き出した。端子と信号名は各カードの `WIRING.md` と照合した。配線図集の PDF とチェックリストは図番号と頁番号をそろえているので、この図は別冊には綴じず、`hw/wiring/README.md` から開く。キャンバス「7400sCCP8 アーキテクチャ図」の頁「基板の構成と io・ローダ」に WiringGuide を置いた（版 1797725908-faaf）。

`errata_rev_a.png` は 2026-12-20 に、同日の訂正表と差し替え表（`docs/handouts/7400sCCP8_errata/`、基準 `4aa7d0e`）から書き出した。訂正表の PDF は頁番号と差し込み先を印刷頁で照合するので、この図は綴じない。同時に `pmem_j1.png` の 75 番の説明を「PANEL_OK の生成回路を足すまで開放」から「版 A では NC。PANEL_OK は未採用」に直した（訂正表の pmem p. 12 と同じ扱い。配置と高さは変えていない）。キャンバスの頁「基板の構成と io・ローダ」に Errata を置き、頁「pmem カード」の PmemJ1 を直した（版 1797728093-211b）。同日、日付付きの revised ZIP が訂正と別冊を取り込んだ本冊 15 冊の統合版になった（`scripts/integrate_handouts.py`）ので、4 章「統合版の本冊 15 冊」を足し、本冊の箱の説明を統合版に合わせた（高さ 1200 → 1420、版 1797729410-7c9f）。

`main_split.png` は 2026-12-22 に、`docs/REQUIREMENTS.md` の D87・D88・D91〜D93 と `hw/cards/main/DESIGN.md`（基準 `94b709c`）、母板の試作 T2 の外形から描いた。札は「比較中の案」。母板の採否、配線、部品は決まっていない。同時に `arch_boards.png` の副題へ「母板 2 枚の案も比較中。」を足した（配置と高さは変えていない）。キャンバス「7400sCCP8 アーキテクチャ図」の頁「基板の構成と io・ローダ」に MainSplit を置いた（版 1797896073-be01）。

`main_key.png`・`main_stand.png` は 2026-12-22 に、囲いと台の検討図（基準 `612f15c`、突起の割当は同日 09:07 の計算）から描いた。札は「採用前の案」「仮の配置案」。囲いの傾きに対する限界は計算し直しているので、数字を載せていない。保護基板・ローダ・操作部・16 進表示・ニキシー表示・電池の大きさは仮。キャンバス「7400sCCP8 アーキテクチャ図」の頁「基板の構成と io・ローダ」に MainKey・MainStand を置いた（版 1797898272-32d0）。

## 図の約束（2026-12-24 から）

見た目は、7400SeriesEmulator のサンドボックスの画面（ライトモードのターミナル風）にそろえる。色・線・部品の正本は、Claude Design の Design System「7400 Series ターミナル」。書体は 2026-12-11 の約束のまま、ドット文字の 3 つを使う。2026-12-11 から 12-24 までの基板の見た目（緑の地に白い字と金の線）は、この約束に置き換えた。

- 紙の色の地に、1 px の罫線の枠。角丸・影・ぼかし・階調は使わない。枠の見出しは上の罫線に載せる。題の左に `>` を置き、下端の緑の行にファイル名を書く。
- 線の色は、茶がデータ、青緑が制御。色だけに頼らないよう、データの矢は塗り、制御の矢は中抜きにする。端子の表の左端の印は、塗りの帯がデータ、破線が制御、二重線が VCC、細かい縞が外部条件。白黒で印刷しても区別できる。
- 点いた LED は実物の色に太い輪郭、消えた LED は輪郭だけで描く。桁の表示は濃い地にする。
- 赤は、未確定・不足・禁止のように、読み手に止まってほしい所だけに使う。
- 書体はドット文字の 3 つで、どれも患者長ひっく（hicc）さんの作。本文がマルミーニャ（x12y12pxMaruMinya、SIL OFL 1.1）、型番・信号名・ファイル名がでんきチップ（x8y12pxDenkiChip、SIL OFL 1.1）、18 px 以上の行にある電気特性の値（電圧・抵抗・時間など）とニキシー管の数字がヘッドアップデイジー（x14y24pxHeadUpDaisy、作者サイトの独自ライセンス）。でんきチップに無い Ω は、線の太さがそろうようにヘッドアップデイジーを倍の大きさで補う。太字は使わず、見出しは色で分ける。
- マルミーニャとでんきチップは、作者の GitHub のリポジトリ（`hicchicc/x12y12pxMaruMinya`・`hicchicc/x8y12pxDenkiChip`）をサブモジュールとして `third_party/fonts/` に置いている。取得は `git submodule update --init third_party/fonts/x12y12pxMaruMinya third_party/fonts/x8y12pxDenkiChip`。ライセンスは各サブモジュールの `OFL.txt` にある。
- ヘッドアップデイジーは単独のリポジトリが無いので、作者サイト（`hicchicc.github.io/00ff/`）の `x14y24pxHeadUpDaisy.ttf` を `third_party/fonts/` に手で置く（Git 管理外）。
- ドットをくずさないよう、文字の大きさは元の図のまま（12・18・24 px など、2 倍にすると 12 の倍数になる値。ヘッドアップデイジーは 24 px か 48 px）にする。
- 書き出しは、アートボードの `<x-dc>` の中身を HTML にして、ヘッドレス Chrome で 2 倍の解像度で撮り、使用数の多い 220 色の固定パレットに減色する。
- ファイル名と縦横の大きさは、資料の頁の割り付けに関わるので変えない。

2026-12-24 に、66 枚すべてをこの見た目に描き直した。数字・信号名・結線・札（「未採用」「審査待ち」など）は変えていない。図の中の色の呼び名だけを、新しい色に合わせて直した（金 → 茶、水色 → 青緑。24 枚）。`manual_step.png`・`loader_write_steps.png` の「変わった所」の枠は、濃い地でも見えるように太くした。

同じ日に、いったん BIZ UDGothic に替えていた書体を、元のドット文字の 3 つに戻し、66 枚を書き出し直した（`ccp16_boards.png`・`ccp16_write.png` は、要件 16 の第 0.2 版と一緒に入れた）。あわせて、次の 11 枚の古くなった文字を直した（基準は要件 v0.64）。`repo_overview.png`（決定は D1〜D157）、`arch_boards.png`（母板は 2 枚が主案、D91）、`arch_nixie.png`（IN-12B が 8 本）、`arch_phase.png`（要件の版番号を外した）、`io8_select.png`（札を「カード定義 reviewed」に）、`mb_j12_loader.png`（札を「版 A 採用　目視 DR 済み」に。所有者の確認は 2026-12-21）、`main_split.png`（5 V は橋を通さず、第一候補は右の母板で 12 V を受ける形、D118）、`main_stand.png`（電源入口の図は比較用の案、D98）、`main_key.png`（傾きは水平に降ろす手順と合わせて防ぐ、板の間隔は D148）、`slot_frame.png`（Muse の独立審査で直す数字なし）、`ccp_family.png`（ニキシーのドライバは D117、670 は 16-D15 で決定）。配置と縦横の大きさは変えていない。

`manual_parts.png`・`manual_step.png`・`manual_word.png`・`manual_loop.png` は 2026-12-22 に、操作マニュアル（`docs/handouts/7400sCCP8_manual/`、基準 `e1aa1a0`）のために描いた。プログラムの値は `sim/asm.py`・`sim/run.py`、STEP の順は `sim/clock.py` で確かめた。準備の合図（READY・INIT ERR）と再試行は本体、照合のキーはローダに置く（D75・D78・D79・D105）。解除の場所と細かな並びは決まっていない。`manual_parts.png` は同日にこの区別を入れて描き直した（版 1797898272-32d0）。キャンバス「7400sCCP8 アーキテクチャ図」の頁「操作マニュアル」に ManualParts・ManualStep・ManualWord・ManualLoop を置いた（版 1797896073-be01）。

`slot_frame.png` は 2026-12-23 に、スロットの枠の案（`work-in-progress/2026-12-22_slot_budget/README.md`、枠の数字は `235f8eb` の版、電源電流の数え直しは `f9ff9d6`・`a1487f4`）から描いた。札は「一部採用　電源電流は未確定」。遅れ・信号の電流・大きさの枠は所有者が採用し（2026-12-23）、要件 D156・D157 に記入済み（12-23 に main へ取り込み済み）。Muse の独立審査では、遅れ・信号の電流・大きさに直す数字は無かった（2026-12-24）。電源電流は対象外。今の値は各カードの設計資料の表の値と見積もりで、実測ではない。換装のしやすさは見込みで、型番の採用ではない。同じ日の 14:37 に、所有者が「仮の枠の範囲で設計を進めてよい」と決めたので、赤い点線の箱の見出しを直した（枠は未確定のまま）。電源電流の枠が決まったら、3 の表と赤い点線の箱を直す。キャンバス「7400sCCP8 アーキテクチャ図」の頁「全体像とデータ・制御の流れ」に SlotFrame を置いた。採用された分は、同じ日に main へ入った `docs/design/SLOT.md`（D156・D157、`ec07881`）の表と同じ版（`235f8eb`）を基準にしている。

`arch_loader.png`・`arch_boards.png` は 2026-12-23 に、ローダの LBUF を 74x541 にした変更（`hw/system.json`、基準 `e000c60`）に合わせて型番の字だけを直し、書き出し直した（配置は変えていない。キャンバスの Loader・Boards、版 1798013493-7772）。16 の案の図（`ccp16_inherit.png`）は 74x245 のまま。`ccp_family.png` は同じ日に、8 の番号を 41 種から 40 種に直し、245 を「16 に残すかは審査待ち（16-A23）」の点線の札に移した（キャンバス「7400sCCP16 図解」の Main、版 1798013796-07ac）。16 の 42 種・45 種は変えていない。

`ccp16_boards.png` は 2026-12-23 に、`docs/design/REQUIREMENTS16.md` 第 0.1 版と 16-D11〜D14 から作図し、書き出した（キャンバス「7400sCCP16 図解」の頁「母板の分け方（要件 v0.1）」の Boards16）。面積の割合と電流は `req16.py` の出力。母板の分け方か先行 6 枚の外形が変わったら直す。 2026-12-24 に、古い待ち時間（約 1.3 秒）を 0.64 秒に直し、MUL の案（16-A33・A35）で制御の板が B5 に入らなくなることと 3,800 ns の経路を書き足して、書き出し直した。 同じ日の昼に、制御の IC を式から数え直して 4 枚の案を取り下げたので（16-A41）、5 枚の案に描き直した。1 位相の長さの比較は外し、`ccp16_quarter.png` に移した。 同じ日の午後に、書込みの保護の IC を数え直したので（16-A45）、補助の板と置き方 3 通りを足し、主記憶の板を 27 個、ゲートを 118 回路に直した。縦は 3580 px から 4480 px に伸びた（キャンバスの頁の名前は「母板の分け方（要件 v0.2）」、版 1798090143-3a17）。 夕方に、補助の板 1 枚を足す形が仮の決定（16-D19）になったので、札と見出しの字を直した（頁の名前は「母板の分け方（仮の決定 16-D19）」、版 1798097733-096c）。12-28 のあとの本決めで直す。 夜に、クロックの IC を式から数えた 15 個にして、番地とクロックの板を 78%、板の間の線を 141 本に直した（版 1798102948-2462）。 同じ日の夜に、制御の線を足の番号まで落とした数（16-A56・A57）に合わせて、ゲートを 122 回路、板の間の線を 143 本に直し、見張りの 4 個（16-A58）が面積に入っていないことを書き足した（版 1798107765-630d）。 2026-12-28 に、プログラムの領域だけを EEPROM にする条件つきの決定（16-D25）に合わせて、主記憶の板を 16〜19 個・44〜52% に、保護の補助の板をローダの板に、置き方の比較を「決め直しになったとき」の形に描き直した（要件 第 0.10 版。頁の名前は「母板の分け方（条件つきの決定 16-D25）」、版 1798420670-4174）。面積と個数は `carry16.py dr1228` の 7.2 の出力。16-A62 の審査で決め直しになったら、もう一度直す。

`ccp16_write.png` は 2026-12-23 に、`docs/design/REQUIREMENTS16.md` の 16-A23〜A27 から作図し、書き出した（キャンバス「7400sCCP16 図解」の頁「動かしながら書くときの守り方」の Write16）。電圧の線は 8 の計算の悪い側（`work-in-progress/2026-12-23_power_entry3/`）で、16 の負荷の値ではない。16-A24〜A27 の採否が決まるか、16 の負荷で計算し直したら直す。 同じ日の夜に、ST の並びを 7 位相（続く語の位相を足した）に直して書き出し直した。 2026-12-24 の午後に、電圧の線の元の値を 8 で見直していることを注記に足した（版 1798090029-8ad3）。 夕方に、起動時の照合を 2 通りの合計（約 1.0 秒）に直した（版 1798097733-096c）。

`ccp16_port.png` は 2026-12-24 に、`docs/design/REQUIREMENTS16.md` 5.2 節（16-D17・A26・A49〜A51）から作図し、書き出した（キャンバス「7400sCCP16 図解」の頁「機械から語を送る受け口」の Port16、版 1798097733-096c）。時間と固着の数は `port.py` の出力。中身の採否、電圧と絶縁、IC の型番が決まったら直す。

`ccp16_isa.png` は 2026-12-23 に、`docs/design/ISA16.md` の 16-A28〜A32 から作図し、書き出した（キャンバス「7400sCCP16 図解」の頁「命令表と位相」の Isa16）。位相の並びと時間は `isa16.py` の出力。2026-12-24 に、汎用レジスタが 8 本に決まった（16-D15）ので 3 番の見出しを直して書き出し直した。同じ日に、MUL を 69 位相にした数字（1.78 倍、0.64 秒）にも直した。命令表の採否が決まったら直す。 昼に、CALL と拡張命令の「PC を読む」を「SP を下げる」に直した（16-A38）。

`ccp16_mulstep.png` は 2026-12-24 に、`docs/design/ISA16.md` 6 章の 16-A33〜A35 から作図し、書き出した（キャンバス「7400sCCP16 図解」の頁「MUL の中の動き」の Mulstep16）。位相の並びと比較の数字は `mul16.py` の出力。16-A33〜A35 の採否か、制御の板の分け方が決まったら直す。 昼に、制御の板の個数（53 個、A4 に置く案）を直した。 夜に、足す IC の数を式から数え直して、桁ごとの方法を 10 個（制御の板は 6 個）、1 bit ずつの方法を 3 個に直した（版 1798107765-630d）。

`ccp16_quarter.png` は 2026-12-24 に、`docs/design/ISA16.md` 7 章の 16-A36〜A39 から作図し、書き出した（キャンバス「7400sCCP16 図解」の頁「1 位相の中の動き」の Quarter16）。時間は `ctl16.py` の出力（8 の枠の合計）。670・299 の資料が手に入って値を放す時間が分かるか、16-A36〜A39 の採否が決まったら直す。 夜に、取り込みを q3 の真ん中と終わりの 2 回に分け（16-A53）、使える時間を直した。縦は 2784 px から 2872 px に伸びた（版 1798102948-2462）。

`ccp16_clock.png` は 2026-12-24 に、`docs/design/ISA16.md` 7 章の 16-A52〜A55 から作図し、書き出した（キャンバス「7400sCCP16 図解」の頁「クロックと手動 STEP・停止・RESET」の Clock16、版 1798102948-2462）。使い方の区切りの並びは、手で描かずに `clock16.py` の模型を動かして出した。数は `clock16.py` と `race16.py` の出力。式か、16-A52〜A55 の採否が変わったら直す。 同じ日の夜に、窓が閉じない固着を主記憶の板の見張り（`ccp16_watch.png`）で閉じることに書き替えた（版 1798107765-630d）。2026-12-27 に、動きが 16-D20〜D23 で決まったことに合わせ、右上の札だけを直した（版 1798345770-4462）。

`ccp16_watch.png` は 2026-12-24 に、`docs/design/REQUIREMENTS16.md` の 16-A56〜A58・R11 から作図し、書き出した（キャンバス「7400sCCP16 図解」の頁「書込みの見張りと RESET・制御の線」の Watch16、版 1798107765-630d）。線の動きは、手で描かずに `watch16.py` の模型を動かして出した。負荷の数は `drive16.py` の出力。見張りの時間は、抵抗とコンデンサの仮の値から出したもので、実測ではない。16-A56〜A58 の採否か、8 の書込み保護の形（2026-12-28 の集計）が決まったら直す。 夜遅くに、下の説明の行を、残る弱点を主記憶の選び方（`ccp16_select.png`）で受けることに書き替えた（版 1798112596-b9c6）。2026-12-27 に、止まり方が 16-D24 で決まったことに合わせ、右上の札だけを直した（版 1798345770-4462）。

`ccp16_select.png` は 2026-12-24 に、`docs/design/REQUIREMENTS16.md` の 16-A44・A59・R11・R12 から作図し、書き出した（キャンバス「7400sCCP16 図解」の頁「書込みの見張りと RESET・制御の線」の Select16、版 1798112596-b9c6）。升目と数は `selftest16.py` の出力。16-A44・A58・A59 の採否か、8 の書込み保護の形（2026-12-28 の集計）が決まったら直す。

次の 9 枚は 2026-12-30 に、同日までの二者 DR の答えに合わせて文字と注記だけを直し、書き出し直した（基準 `4a808cf`、キャンバス「7400sCCP8 アーキテクチャ図」の版 1798624299-3fe9、「7400sCCP16 図解」の版 1798624293-30f0）。どれも採用・合格の確定ではなく、未決のものは図の中に「審査待ち」「条件」「候補」と書いた。`slot_frame.png` は、赤い枠の中を、ローダの本線（IC 82 個・481 mA、実測が条件）、仮の枠 500 mA の据え置き、J10 を保つ時間の改訂、J10 側のコンデンサの設計の条件に替えた（3.36〜4.02 A の数え直しの途中の数は外した）。`arch_boards.png`・`pmem_context.png`・`loader_bus_owner.png`・`arch_loader.png` は SRAM の形のまま、EEPROM の案に替えることと、回路が審査待ちであることを足した。`loader_states.png` は、部品の数が書込み保護を入れる前のものと分かるようにした。`main_stand.png` は 12 V 入口と電池の扱い、`arch_nixie.png` は昇圧の短絡を監視で切る方針を足した。`ccp16_inherit.png` は、74x414・74x416 を入力の口に足す交換カードの候補として足した（45 種には数えない）。EEPROM の案の回路、12 V 入口の形、16-D25 が決まったら、図そのものを描き直す。 同日の夜に 2 枚を直した。`slot_frame.png` は、J10 側のコンデンサの条件が 2 個を合わせた悪い側の値であることを書いた（版 1798624678-5a83）。`ccp16_boards.png` は、書き終わりの照合に、電源を入れるたびにも行うこと（議題 16-18 の決定）を足した（版 1798624679-ec04。16-D25 は条件つきのまま）。

`repo_overview.png`・`dev_phases.png` は 2027-01-01 に、右上の「7400sCCP16 の図は別」「7400sCCP16 の段階は別」を外し、書き出し直した（ほかの部分は変えていない）。
