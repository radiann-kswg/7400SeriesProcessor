# README の冒頭の組み直しと図「このリポジトリでできること」（2026-12-12）

## 目的

README を初めて開いた人が、冒頭の数十秒で「何のリポジトリか・何ができるか・どこから触るか」を読み取れるようにする。

## したこと

- 図 `docs/design/images/repo_overview.png` を足した。リポジトリの 4 つの入口（`docs/` 設計を読む、`sim/` エミュレータで動かす、`hw/` 回路図を生成する、`docs/handouts/` 資料を PDF に組む）と、デモ `sim/programs/mul_nixie.asm` の結果（`NIXIE: 00000143`）を 1 枚にまとめた。元はキャンバス「7400sCCP8 アーキテクチャ図」のアートボード Overview（1440×760、2 倍で書き出し）。ほかの図と同じ基板風のデザイン。ニキシー管の数字はヘッドアップデイジーの 48px。
- `README.md` の「詳しく」より上を、要点 → 図 → 「やりたいこと／入口」の表 → 現状（Phase 2。実機と基板は無く、エミュレータ上で動く）→ 開発の段階の図 → 早見表 → データの流れの図 → まず試す、の順に組み直した。「詳しく」以降の章は変えていない。`arch_boards.png` は「図面」の折りたたみへ移した。
- `docs/design/images/README.md` の一覧と書き出しの記録に `repo_overview.png` を足した。
- キャンバスに Overview を足した（版 1797044265-3c0b）。図に新しい字が入ったので、キャンバス用の書体のサブセット 3 つを全アートボードの文字から作り直し、17 枚すべての参照先を差し替えた。

## 確認

- `python -m sim.run sim/programs/mul_nixie.asm` の出力が README と図の記載（`words=35 cycles=67 A=01 C=0 Z=0`、`NIXIE: 00000143`）と一致。
- README に書いた数値（命令語 16bit、4 位相、RAM 16 語、乗算 4bit×4bit、Python 3.10 以降、D1〜D47）を `docs/ARCHITECTURE.md`・`docs/REQUIREMENTS.md`・`AGENTS.md` と照合。
- `repo_overview.png` を目視（はみ出し・重なりなし）。
- 設計資料 PDF（`7400sCCP8_design`）を組み直し（`[ok]`、53 頁）、README の章（3〜5 頁）を目視。図と表の崩れなし。

## 未了

- なし。
