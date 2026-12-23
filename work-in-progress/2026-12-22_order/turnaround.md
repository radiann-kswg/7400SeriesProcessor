# IN 終了の順番を上位命令ラッチで分ける試験　2026-12-22

D89・D126。製造版に未反映。[旧案](mixed_edges.md)では命令が変わると IN が先に落ちた。今回は IN と機器番号を含む IR8〜15 を保持し、外部の出力が切れるまで次の命令を見せない。下位はそのままなので pc ⑦ の保持には効かない。

1. clk U7 を [SN74AHCT139N](https://www.ti.com/lit/ds/symlink/sn74ahct139.pdf) と仮定。T3_n↑ で ACK と ZCK が上がる。T0_n↓ の到着差を 1〜10.5 ns の両端で見積もる。
2. ctrl U14 [SN74HCT14N](https://www.ti.com/lit/ds/symlink/sn74hct14.pdf) で T0_n を反転、1.5 kΩ と 150 pF を通して再反転。U6.10 だけを遅らせる。io U1 F138 と U3 ALS244AN が解放する。
3. pmem U15 [CD74HCT14E](https://www.ti.com/lit/ds/symlink/cd74hct14.pdf) で T0_n を二度反転、1.5 kΩ と 300 pF を通して反転。U16 [SN74HCT573N](https://www.ti.com/lit/ds/symlink/sn74hct573.pdf) を開き、PD8〜15 を U4 の 2・4・6・8・11・13・15・17 番へ出す。U12.2 は元の T0_n。T1 で U16 を閉じる。次の IN 開始時は RSEL 解放後に外部を駆動する。

## 遅延の試算

[turnaround.py](turnaround.py) の値は ns。1 位相 2500、PD 確定 180 以内、配線と到着差に各条件合計 20、R ±1%、C ±5%、寄生 0〜20 pF。一次遅れの端点は立上り初期 0〜0.36 V、到達 3.80〜5.26 V、立下り初期 3.80〜5.26 V、到達 0〜0.34 V と仮定。しきい値は正 1.2〜2.1 V、負 0.5〜1.4 V。50 pF の部品表の遅延を比較に使い、追加ゲートの最短は 0。配線差は目標値。

|条件|残り ns|
|---|---:|
|取り込み後の R 保持。ACK・ZCK の保持 0 を前提|12.19|
|外部解放から IR 更新開始まで|74.30|
|次の T1 までに上位確定、FN 先行 45|490.08|
|次の T1 までに RSEL 解放。154、AS00、257 に 44＋4.5＋15|471.58|
|LE の H 幅 25|562.78|

[test_turnaround.py](test_turnaround.py) は全ポートに同じ応答を仮定し、上位の新旧 65,536 組で駆動区間を検査。制御側の遅延を除くと保持不足、メモリ側を除くと競合の可能性。800 ns 位相、配線差 100 ns、PD 遅着も検出。Wolfram で制御 1,024、I/O 256 件一致、3 余裕と命令 16×16 の区間判定を再計算。論理と時間の模型で実測は未了。

## 検証記録と残課題

`python turnaround.py <新規一時フォルダ>/copy` で比較図を生成。KiCad Engineering の doctor と一時コピー ERC、KiCad XML 対 card.json の順で clk 224、ctrl 345、pmem 535 端子。差分・エラー・警告は各 0。既定の single_global_label、four_way_junction、simulation_model_issue、footprint_filter は除外。WSL の代替フォントで外観未判定。PCB 未作成のため DRC 未実施。TDD で反例を先に作成し、既存生成器と型番選定処理を共用した。

- 12 月 23 日再照合。比較案だけは ctrl.U6.10 を READ_PHASE に移し、T0_n は clk.U7.4 から ctrl.U14.1 と pmem.U12.2、U15.1 の CMOS 3 入力へ。静的 3 µA の仮定なら [AHCT139 p.4](https://www.ti.com/lit/ds/symlink/sn74ahct139.pdf#page=4) の 50 µA で VOL ≤ 0.1 V。負しきい値下限 0.5 V との差 400 mV。D157 の入力枠を全て使うと 410 µA なのでこの欄は適用不可。8 mA 条件の 0.44 V で再評価すると差は 60 mV。GND 差、リンギング、温度、同時変化、T3 負荷と位相全体を確認する。現行 U7 は LS139A のまま。
- 立上り時の初期値、停止・RESET・ローダ移行時のラッチ動作、A と Z のセットアップ、配線の反射、最短経路と 3 個の追加 DIP の面積が未確定。D50 と組み合わせた判定、所有者の再審査が必要。
