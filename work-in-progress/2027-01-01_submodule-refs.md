# サブモジュール参照の更新（2027-01-01）

## 目的

上流の台帳と構造資料が進んだので、`collection` と `structures` の参照を追従させる。このリポジトリの正本（`card.json`・`hw/system.json`・`hw/builds/`）と部品の選定は変えていない。

## 対象版

| サブモジュール | 前 | 後 | 上流で入った主な変更 |
|---|---|---|---|
| `collection` | fe2fb07 | a1e37a4 | レアリティの区分に Archived (XU) を追加し、全番号を再照合した初回の結果（多くは保留で旧値のまま）。К1802 系・アナログ信号用・記憶器の台帳の参照。README の概要の図 |
| `structures` | 5ddc65d | 9896a97 | アナログ信号用と記憶器の構造資料の参照（概要の図を足した版） |

## 検査

- `python -m unittest discover -s sim/tests -t .` … 182 件 OK。
- `python scripts/gen_system.py` … 警告 0。`docs/design/generated/` の差分は改行コードだけで、内容の差分は無い（生成物は変更に含めていない）。
- `collection/structures` は初期化していない。

## 残課題

- 上流のレアリティは初回観測による暫定の値で、2 回目の照合（1 月 8 日以降）で変わり得る。部品の方針（16-D28）との照合は、値が固まってから行う。
