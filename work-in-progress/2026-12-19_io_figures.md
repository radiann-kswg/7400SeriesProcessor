# 7400sCCP8 io カードと拡張ポート 60 極の清書図（2026-12-19）

## 受領と対象版

- 作業開始時 main は origin/main `21b63cc`。作業ツリーに Codex の未コミット差分（伝言板 `2026-12-19_7400SeriesProcessor_decisions-csel-pmem-io-port.md` の 4 点への返事）があった。
- 所有者の指示（2026-12-19）で、この差分を内容ごとのコミットに分け、清書図を追従させて main へ取り込んだ。引き受けは同じ伝言に追記してから始めた。
- Codex の差分は中身を変えずに 6 件に分けた。`16e43b2`（74x138 の端子表と SN74F138・SN74ALS138A の電気特性）、`ca54859`（gen_card の複数接続口と共通端子列）、`58b9899`（拡張ポート 60 極と 8 番の io カード）、`dbfccc1`（ctrl: CSEL の負荷の照合）、`249b720`（pmem: 遅延の積み直し）、`fedba69`（SYSTEM v0.14・索引・手順）。検証の詳細は [Codex の作業ログ](2026-12-19_io.md)。

## 変更と根拠

- **io8_select.png（描き直し）**　[io の card.json](../hw/cards/io/card.json)・[DESIGN.md](../hw/cards/io/DESIGN.md)・[WIRING.md](../hw/cards/io/WIRING.md) から描いた。U1 SN74F138N（PSEL-I）と U2 SN74ALS138AN（PSEL-O）は A・B・C に IR8..10、G1 に IR11、G2A に INRD_n / OSTB_n、G2B は GND、Y0 が IEN8_n / OSTB8_n。U3 SN74ALS244CN は両 OE を IEN8_n で開く。出力の保持は J3 に挿す reg8_574。SW9 と R9、観測用の J4、次段への J2、J1 の端子番号を入れた。HC の例と「実型番・端子未決」の注記は外し、札を「カード定義 draft」にした。
- **io_j1.png（新規）**　J1・J2 の 60 極を番号順に並べた。奇数番が信号 25 本と +5 V 5 本（1・3・55・57・59）、偶数番は全部 GND。ほかのカードの `*_j1.png` と同じ役目で、J3（20 極）・J4（16 極）の要点も添えた。並びの正本は `hw/system.json` の `ports.expansion`。
- **arch_io.png・arch_boards.png（補足だけ）**　信号 25 本の表示はそのままにし、脚注と拡張ポートの箱・線のラベルに「60 極（2 × 30）。信号 25 本、+5 V 5 本、GND 30 本」を足した。配置は変えていない。
- **ccp_family.png**　io の草案化で 74x138 がカード草案へ移ったので、8 bit 欄を草案 32 種＋システム定義 9 種にした。合計 41 種は変わらない。
- **文書の追従**　図が追いついたので、[README](../README.md)・[images/README](../docs/design/images/README.md)・[IO8.md](../docs/design/IO8.md) の「図の更新待ち」の記述を外した。io の DESIGN.md の冒頭に清書図への案内を足し、`docs/handouts/io.json` に図 1-1・図 3-1 として新しい 2 枚を入れた（ctrl・pmem の冊と同じ形。表紙は横長の arch_io のまま。io8_select を表紙にすると注記が 2 頁目へ送られるため）。io の冊は 21 頁で、表紙・1 章の頭・3 章の頭を描画して確かめた。
- キャンバス「7400sCCP8 アーキテクチャ図」に頁「io カード」を足した。新しい図で使う字（仮・寸・差・抜・法・活・観）を書体の部分集合に足している。

## 検証

- `python -m unittest discover -s sim/tests -t .` 114 件、`python -m unittest sim.tests.test_structural` 3 件成功。
- `python scripts/gen_system.py` はブロック 58・信号 84・74 シリーズ 69 個／41 種・LED 86・警告 0。`gen_system.py` は余分な差分を出さない。
- `python scripts/gen_card.py alu8 mul ram acc pc bsel rsel clk ctrl pmem reg8_574 io --svg --erc`（`e2827a5`）は 12 枚とも警告 0・ERC 違反 0（io は IC 3・受動部品 34・ネット 54）。SVG は再書き出しで日時の行などが変わるため、コミットせず元に戻した（card.json と回路図は変えていない）。
- 清書図は PNG を目で見て、文字の重なり・はみ出し・書体の欠けが無いことを確かめた。io8_select の端子番号と信号は WIRING.md と 1 本ずつ照らした。

## 未了

- io の実機確認と目視 DR（Codex の作業ログの「未了」）。ストローブより 45 ns 以上先に番号を確定させる件は試験目標のまま。
- `arch_boards.png` のローダ接続口は「34 ピン案」の表示のまま（ローダの物理ピンは未決）。副題の「役割カード 10 枚」も core の枚数で、io は外部の基板として別に数えている。
- 外部基板への D36 の適用（U3）は所有者の判断待ち。
