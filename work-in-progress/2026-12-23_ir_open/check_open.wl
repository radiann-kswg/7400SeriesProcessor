(* 開く時刻の回路の境界を、check_open.py と別に式から確かめる。全文を Wolfram の評価器に渡す *)
tau[ohm_, c_, high_] := ohm If[high, 1.01 (c 1.05 + 20), .99 c .95]/1000;
(* IN の終わり: ctrl の R5 1.5 kΩ・C15 150 pF が READ_PHASE を遅らせ、INRD_n・外部の 244・RSEL が空くまで *)
rd = tau[1500, 150, True] Log[3.80/(3.80 - 2.1)] + 2 40;
low = rd + 11 + 8 + 13 + 20;
high = 1000 - 13 - 9.5 - 20 - 63 - 44;
w[k_, r_, c_, s_] := k r c/1000 + s r/20;
box = .602 <= k <= .798 && 1980 <= r <= 2020 && 313.5 <= c <= 346.5 && 0 <= s <= 2;
range = {First@NMinimize[{w[k, r, c, s], box}, {k, r, c, s}], First@NMaximize[{w[k, r, c, s], box}, {k, r, c, s}]};
(* 許される範囲から出る組が 1 つも無いか *)
out = Resolve[Exists[{k, r, c, s}, Rationalize[box && (w[k, r, c, s] <= low || w[k, r, c, s] >= high), 0]], Reals];
(* どれだけ係数がずれるまで収まるか（部品の公差と足される時間はいちばん悪い側） *)
kmin = k /. First@Solve[k 1980 313.5/1000 == low, k]; kmax = k /. First@Solve[k 2020 346.5/1000 + 202 == high, k];
<|"窓" -> {low, high}, "幅" -> range, "外れる組がある" -> out, "許される K" -> {kmin, kmax}|>
