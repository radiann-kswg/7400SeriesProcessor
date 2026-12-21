<!-- 公開用資料 alu8 の付録 B（docs/handouts/alu8.json）。表は include で正本から取り込む。 -->

このカードの数値を引いた一次資料（`SYSTEM.md` 6.6 節から）。データシートの本文・図表は転載していません。

<!-- include: docs/design/SYSTEM.md section="### 6.6 出典" table=1 rows="SN74S181;SN74S182" -->

電気特性の値と頁の詳細は `hw/elec/SN74S181.json`・`hw/elec/SN74S182.json`、ピン配置は `hw/pinspec/74x181.json`・`74x182.json` にあります。

桁上げを受ける ctrl U4（SN74ALS74AN）の 1D の電流・入力しきい値は [TI SDAS143C 3 頁](https://www.ti.com/lit/ds/symlink/sn74als74a.pdf#page=3) と `hw/elec/SN74ALS74A.json` を参照。
