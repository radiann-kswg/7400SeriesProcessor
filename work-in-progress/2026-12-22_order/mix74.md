# 74x74・74x240 の 1 実型番 1 個案

2026-12-22　D36 の別役割の例外に頼らない場合の検算。**型番は比較候補。調達指示・回路変更・製造承認なし。** 現行の回路と正式 BOM は元の型番で扱う。

[mix74.py](mix74.py) は hw/cards と、比較用の nixie_scan・hex_view2・nixie_iso の card.json を読む。引数に未作成の CSV パスを渡すと現行値と比較案を出力する。旧 hex_view・nixie_anode は重複させず、D50 の独立試験や未統合の制御回路は含めない。外部基板での D36 の必須化は別の判断。組合せが変われば再計数する。

|位置|候補（左から順）|選別の根拠・再審査|
|---|---|---|
|clk U5、pmem U13|SN74ALS74AN、SN74HCT74N|位相生成と書込み保護を維持。D50 の合格は別|
|ctrl U4、U13|[CD74HCT74E](https://www.ti.com/lit/ds/symlink/cd74hct74.pdf#page=5)、[SN74LS74AN](https://www.ti.com/lit/ds/symlink/sn74ls74a.pdf#page=5)|C・Z と A VALID をセットで再審査。後者は D が VCC 固定|
|nixie_scan U15|[TC74HC74AP](https://toshiba.semicon-storage.com/info/TC74HC74AP_datasheet_en_20140301.pdf?did=16727&prodName=TC74HC74AP#page=4)|LAST は HC11、OSC・POR_n は HC14。受け側 F151 の BLANK と消灯幅を再確認|
|hex_view2 U15|[SN74AHCT74N](https://www.ti.com/lit/ds/symlink/sn74ahct74.pdf#page=4)|WR・INIT_n は TTL 入力を維持。SHOW_B と 574 の出力許可の重なりを検証|
|acc U2、ram U3|SN74ALS240AN、SN74LS240N|各 1 個を維持。先行分に変更なし|
|pmem U6、U7|[SN74HCT240N](https://www.ti.com/lit/ds/symlink/sn74hct240.pdf#page=5)、[SN74AHCT240N](https://www.ti.com/lit/ds/symlink/sn74ahct240.pdf#page=5)|IR は TTL 出力。LED の吸込みと消灯、IR の負荷容量・タイミングを再確認|
|nixie_scan U11|MC74F240N|デジタル入力の駆動に限定。旧案の直接点灯は保留|
|hex_view2 U1、U2、U3|MC74HCT240AN、[TC74HC240AP](https://toshiba.semicon-storage.com/info/TC74HC240AP_datasheet_en_20140301.pdf?did=13648&prodName=TC74HC240AP#page=4)、[SN74AC240N](https://www.ti.com/lit/ds/symlink/sn74ac240.pdf#page=4)|HD は HCT574、DS は HC138。出力が開放される区間の入力電位、桁間で共用する NB 線の競合・消灯時間を再審査|
|nixie_iso U20、U21|[SN74ACT240N](https://www.ti.com/lit/ds/symlink/sn74act240.pdf#page=6)、[SN74ABT240AN](https://www.ti.com/lit/ds/symlink/sn74abt240a.pdf#page=3)|桁と小数点・BCD。下記の未検証項目あり|

## 数値の照合

- [ctrl の負荷表](../../hw/cards/ctrl/DESIGN.md)と[ALS の特性](../../hw/elec/SN74ALS74A.json)を使用。RST_n の L 負荷 3.803 mA から U13 の CLR だけ LS にすると 3.803 − 0.4 ＋ 0.8 ＝ **4.203 mA** で 4 mA 超。U4 の PRE 2 本も HCT に替える案は、入力電流を各 1 µA と置くと **3.405 mA**。HCT の漏れ規定は入力を電源または GND に置いた条件。実電圧・他の変更分を含む保証は未了。ACK は 0.4 − 0.2 ＋ 0.4 ＝ 0.6 mA。U4 の最大負荷 C_n は 0.7 mA で HCT の 4 mA 条件内。
- U4 は TI の 4.5 V、−40～85 ℃ 欄でセットアップ 15 ns、ホールド 3 ns、解除 8 ns、クロック幅 23 ns。U13 の LS74A は ACK の H と CLR の L が各 25 ns 以上。ACK の L 幅と CLR の解除余裕は同表に記載がない。特に ARC の C 更新から R の取り込みまでの最短経路、RESET と ACK の近接は要検証。HC の H 入力は東芝品の 4.5 V 条件で 3.15 V 以上。TTL からの直接入力には割り当てない。
- [pmem の LED 条件](../../hw/cards/pmem/DESIGN.md)では 2.955 mA/出力、全点灯 23.64 mA/個。HCT 6 mA、AHCT 8 mA の L 出力の試験条件と比較。全出力の同時切替と過渡・放熱は別途。
- [絶縁案](../2026-12-22_nixie_iso/DESIGN.md)の仮の VF 下限 1 V では U20 が 22.37 mA/桁、U21 が小数点と BCD 4 本で計 64.52 mA。1 出力の条件（24 / 64 mA）とパッケージ合計は別。U21 は VOL が 0.55 V のため元の 0.5 V 計算を流用しない。VF 上限 1.4 V 仮定で小数点 11.11 mA、BCD 各 6.84 mA の下限試算。H・開放時の消灯、SEC_OK_n の立上り、複数桁選択時、総電流、温度、CTR の保証未了。走査側 R3 が現状の 1 kΩ なら小数点 H は 1.60 V で不足。120 Ω は 2.26 V の比較案のみ。

Python と Wolfram で RST_n・LED の計算を照合。実型番の重複を 1 か所ずつ入れた 16 件を検出した。端子番号、速度、負荷の再審査と目視 DR 前に正式回路へ移さない。回路図と PCB は変更しておらず ERC・DRC は未実施。高圧の通電は保留。
