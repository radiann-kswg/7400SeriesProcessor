# 母板の配線試作の道具（2026-12-22）

母板 2 枚（左 189 × 210 mm、右 297 × 210 mm）が 2 層で配線できるか、VCC と GND の降下がどれだけになるかを調べた道具。**試作用で、発注データの生成には使わない。** 回路の正は [`hw/cards/main/card.json`](../../hw/cards/main/card.json) の 1 定義のまま（D91）、ここの `main_L`・`main_R` は配線だけを見る投影。

## 流れ

作業フォルダーは Git 外（`hw/.temp/pcb-proto/mech/`）。このフォルダーのファイルをそこへ写して使う。線幅の設定の雛形 `main_L_T0_routed.kicad_pro` は作業フォルダーにだけある。

1. `t5_a.ps1 -rev T5c`: `build_main.py` が部品を置き、`make_pro.py` が線幅の設定、`vcc_trunk.py` が VCC の幹線 2 mm を固定で引き、`export_dsn.py` が DSN を書く。以降は `t5w\` に T2 の名前で置く（道具が期待する名前）。
2. `dsn_drop_net.py` で DSN から GND を外し、Freerouting 1.9.0（`-de X.dsn -do X.ses -mp 20 -mt 0`）で信号を引く。`sescheck.py` に拡張子を除いたパスを渡すと、残った信号が分かる。
3. SES を `t5w\main_<L|R>_T2_vcc.ses` に置き、`t5_c.ps1 -side L -extra "sig:J4.8:J11.39"`。残った信号を `maze.py` で引き、GND 面、KiCad の標準規則で違反が無くなるまでの直し、VCC の面、降下の計算まで続けて行う。左を J21 から給電するときは先に `$env:CCP_L_SRC="J21"`。

結果は `t5w\main_<L|R>_T4.kicad_pcb` に出る。面のつなぎビアが 1 個だけ浮いたときは `drop_via.py` で外す。

## 分かったこと

- 電源を自動配線に任せると数珠つなぎになり、遠いスロットまで片道 300 mΩ を超えた。幹線を先に固定してから信号を引く。
- 線幅の設定は `.kicad_pro` にしか残らない。DSN を書く前に作る。
- `kicad-cli` は失敗しても前の JSON を消さない。DRC の前に JSON を消す。
- KiCad の標準規則は、面につなぐ端子に 2 本以上の足を求める。`t3.py` が足りない端子に線を足す。
- 母板のソケットは、カードと鏡にならないようピンヘッダの端子配置で置いている。実部品の穴径とは別に照合が要る。
