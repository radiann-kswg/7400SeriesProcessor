# 7400sCCP8 ローダの D34 初回取込みと RUN_SW 出力段（2026-12-19）

## 受領と対象版

- 作業開始時 main は origin/main `efd348a` の上に、同日の 74x193 端子表、ローダの書込終了時の競合処理、`loader_states.png` の更新の 3 コミット。[同日のローダ作業ログ](2026-12-19_loader.md)の未了「初回 CK4 と READ の順序」「RUN_SW の負荷」を引き継いだ。
- 作業ツリーにある ctrl・pmem の `card.json`、`docs/REQUIREMENTS.md`、`hw/pinspec/74x574.json` の未コミット変更は別の作業分。本作業では触らず、コミットにも含めない。

## 変更と根拠

- D34 の「解除後の最初のクロック」を「パネルが READ を確かめた後の最初の CK4↑」と読む案 A を、所有者が 2026-12-19 に選んだ。部品の追加はない。RST_n の解除を延ばす案 B と clk 側で初回の縁を保留する案 C は、clk の RST_RC と位相回路の検査をやり直すため採らない。[LOADER.md](../docs/design/LOADER.md) 4 章に案の表と非同期の注記を残した。
- 試験 `test_edges_before_panel_ready_keep_stop` を追加。リセット後、READ を確かめる前の CK4↑ を 8 回入れても RUN=0・T0_n=0 を保ち、パネルの正縁 2 回の後の最初の縁で RUN を取り込み、次の縁で T1 に進む。
- LOADER.md 4.3 節に RUN_SW の出力段を補った。clk の R14（270 Ω ±5%）は未接続時に停止を保つ既定なので変えない。下限 256.5 Ω と U6 の 2 入力で、必要電流は `VOH / 256.5 Ω + 0.04 mA`。HC・ALS・AS・HC541 の保証値は不足、LS244・ALS244C は VIH 2.0 V に余裕がない。ACT 級（IOH −24 mA で VOH 3.8 V）の 1 出力を最終段とし、`want_run ∧ (RUN ∨ 6Q)` は前段で作る。型番は所持と D36 で決める（未決）。

## 検証

- 別の作業分の未コミット変更を除いた写し（ctrl・pmem の `card.json` を HEAD に戻したもの）で、`python -m unittest discover -s sim/tests -t .` 107 件、`python -m unittest sim.tests.test_structural` 3 件成功。`python scripts/gen_system.py` はブロック 58・信号 84・74 シリーズ 69 個／41 種・LED 86・警告 0。`python -m sim.run sim/programs/mul_nixie.asm` は 00000143。
- 4.3 節の必要電流は 3.84 / 256.5 + 0.04 = 15.0 mA、3.8 / 256.5 + 0.04 = 14.9 mA、2.5 / 256.5 + 0.04 = 9.79 mA、2.0 / 256.5 + 0.04 = 7.84 mA。保証値は `hw/elec/` の既存の電気特性（各データシートと照合済みの値）と LOADER.md 5.1 節の 174 の照合値から採り、データシートのページは今回開き直していない。Wolfram の `sim/verify_loader.wl` は機能モデルを変えていないので再評価していない。

## 未了

- ~~D34 の読み替えを `docs/REQUIREMENTS.md` に反映する~~　同日、要件定義 v0.7 の D34 に補足として入れた。
- ACT 級の型番、1 出力あたりの電流と ICC、R14 の電力定格を実型番で確かめる。
- 6Q・RUNSYNC と CK4 は非同期のまま。RUNSYNC の取込みの準安定と、clk 6 章の「CK4↑ の 10 ns 前までに確定」の扱いは基板化前に決める。
