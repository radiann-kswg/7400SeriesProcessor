# 再査定後の IC 資料を参照する

2026-12-16。上流への反映を確認し、`collection` を `9dbd8be4` から `3c64dec1` に進めた。74 系 21 件と、内包する `series4000`（`46c198c`）の 7 件でレア度が変わった。上流の `pcb-demo/` に差分はなく、CPU 設計や端子情報の変更はない。

## 検証

- `git submodule update --remote -- collection` と `git -C collection submodule update -- series4000` の後、各参照先と取得版を照合した。
- `python collection/series4000/scripts/check_overview.py --crossref collection/overview/7400_series_ic_overview.json` で 140 系列と対応 27 組の一致を確認した。
- `python -m unittest discover -s sim/tests -t .` は 43 件成功。命令・制御・回路を変更していないため、Wolfram での再設計検証は対象外。

## 未了

今回の参照更新についてはなし。
