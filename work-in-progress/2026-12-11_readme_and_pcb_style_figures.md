# README の組み直しと、清書図の基板風デザイン（2026-12-11）

## 目的

- `README.md` を、多値論理パッケージと同じ構成（要点 → 図と早見表 → まず試す → 折りたたみの「詳しく」）にする。
- 清書図 15 枚を、基板（PCBA）の外観に合う見た目にそろえる（7400Series 系の 3 リポジトリ共通。ユーザーの選択で、設計資料 PDF に載る図も対象）。

## 変更点

- `README.md` を組み直した。`scripts/build_handout.py` は、README の折りたたみを開いた状態で PDF に載せる。
- `docs/design/images/*.png`（15 枚）を基板の見た目で書き出し直した。内容は変えていない。図の中の色の説明（「青はデータ、橙は制御」など）は新しい色名（金・水色）に直した。
- `docs/design/images/README.md` に「図の約束」（配色・書体・フォントの取得先とライセンス・2 倍での書き出し）を足した。
- 変換は 7400SeriesCollection の `scripts/pcb_style.py` で行った。

## 検証結果

- 変換後のアートボード 15 枚で、文字のはみ出しが無いことをヘッドレスブラウザで確認した。
- `python -m unittest discover -s sim/tests -t .` は 34 件成功（README と `build_handout.py` の変更後）。

## 未了

- 設計資料 PDF を組み直しての確認（濃い色の図と、開いた折りたたみの見え方）。
- キャンバス「7400sCCP8 アーキテクチャ図」のアートボードへの反映。

## 追記: 開発の段階の図と設計資料 PDF

- `docs/design/images/dev_phases.png` を新しく作り、README の「基板の構成」の図の次に入れた。内容は `docs/REQUIREMENTS.md` 6 章の段階計画。
- 設計資料 PDF を `python scripts/build_handout.py 7400sCCP8_design --out .private/docs-PDF --archive` で組み直し、README の頁（折りたたみが開いた状態）と基板の見た目の図の頁を目視で確認した。PDF はコミットしていない。
