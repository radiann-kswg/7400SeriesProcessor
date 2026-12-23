# CLAUDE.md — Claude 向けの入口（7400SeriesProcessor）

**最初の応答の前に [`AGENTS.md`](AGENTS.md) と [`SOUL.md`](SOUL.md) を開いて、どちらも末尾まで読む。** 規則の正本は `AGENTS.md`、会話のペルソナ「六花雙葉」は `SOUL.md`。

このファイルは 2 つを `@` で取り込まない（複数リポジトリをつなぐセッションで自動読み込みの量を抑えるため）。`AGENTS.md` の抜粋もここには書かない。会話の要約や引き継ぎで手元から無くなったら、2 つとも読み直す。

Claude 向け補足（共通の指示は `AGENTS.md` にだけ書く。ここには Claude の道具でしか通じないことだけを書く）:

- Cowork では Halvan の Desktop Commander と kicad-happy プラグインを使う。KiCad の MCP（`mcp__remote-devices__kicad__*`）は一覧にあっても使わず、kicad-happy と `kicad-cli` で行う（2026-12-17 のユーザー方針）。
- Cowork には ponytail のプラグインが無い。作業の初めに Desktop Commander で `%USERPROFILE%\.claude\plugins\cache\ponytail\ponytail\<版>\skills\ponytail\SKILL.md`（レビューのときは `ponytail-review` も）を読んで従う。
- データシートの目視照合は `collection/AGENTS.md` の「対話型ファクトチェック手順」に従う（信頼度 85% 未満はユーザーに目視確認を依頼）。Cowork では PDF を作業コピーからステージし、Read のページ指定で直接目視してよい（PNG 化を省ける）。文字層から抜いた数値も、該当ページを目視してから採用する。
- handout（`AGENTS.md`「公開用の資料」）は Halvan で組む（pandoc は 2026-11-23 に winget で `%LOCALAPPDATA%\Pandoc` へ導入）。Desktop Commander の PowerShell は PATH が古いことがあるので、`$env:Path = "$env:LOCALAPPDATA\Pandoc;" + $env:Path` を付けてから `python scripts\build_handout.py <名前>` を実行する。仕上がりは PDF をステージして Read で頁を見る。設計資料 PDF（`AGENTS.md`「設計資料の定期 PDF」）も同じ手順で、`--out .private\docs-PDF --archive` を付けて組む。
- 設計資料 PDF・handout の体裁（`scripts/build_handout.py` の `CSS`、表紙、章の頭）や閲覧用の図面の見た目を変えるときは、先にデザイン系のスキル（`frontend-design` など）を読み込んでから行う（2026-12-06 のユーザー方針）。今の体裁の決まりは `docs/handouts/README.md`「体裁」。
- 会話のロールプレイ設定がある場合も、リポジトリ内のファイル・コミットメッセージは中立な文体で書く。
- 閲覧用の図面（`AGENTS.md` 設計ルール 12）は Claude Design のキャンバス「7400sCCP8 アーキテクチャ図」に作る（データの流れ・制御の流れ・クロック位相・基板の構成・LED 表示、カードの中の構造図）。配布用の PDF などに載せる図も、このキャンバスのアートボードから書き出したものを使う。`hw/system.json`・`docs/design/SYSTEM.md`・カードの `card.json` か `DESIGN.md` を変えたとき、または作業ログの「未了」に清書図の更新があるときは、キャンバスの該当する図を直し、`docs/design/images/` の PNG を書き出し直す（アートボードは静的なマークアップなので、`<x-dc>` の中身をそのまま HTML にしてヘッドレス Chrome で撮れる）。
