(* PD の直列抵抗（D159）の別解。check_lbuf.py series と同じ条件を、節の電流の式を解いて出す（机上の計算）。
   Wolfram Language の評価器に全文を 1 回で入れる。値は資料の最大・最小で、出典は README の表。 *)
pull = 4465/100; vcc = 525/100; vil = 6/10;   (* kΩ（47 kΩ −5 %）、V、SRAM の L の入力の上限 V *)
side = <|"下位" -> <|"vol" -> 33/100, "pin" -> 70, "leak" -> 13/1000, "io" -> 6|>, "上位" -> <|"vol" -> 44/100, "pin" -> 75, "leak" -> 9/1000, "io" -> 8|>|>;   (* V、mA、mA、VOL・VOH を保証する欄の mA *)
rx = <|"いまの受け" -> <|"下位" -> 2/10, "上位" -> 1/10|>, "CMOS の受け" -> <|"下位" -> 1/1000, "上位" -> 1/1000|>|>;                      (* mA *)
low[vol_, r_, i_] := v /. First@Solve[(v - vol)/r == i + (vcc - v)/pull, v];      (* 抵抗 r kΩ の先の L の電圧 *)
top[vol_, i_] := rr /. First@Solve[low[vol, rr, i] == vil, rr];                   (* L が上限に届く抵抗 kΩ *)
limits = Flatten[Table[{s, x, Round[1000 top[side[s, "vol"], rx[x, s] + side[s, "leak"]]], Round[8 vcc/side[s, "pin"] 1000]}, {s, Keys[side]}, {x, Keys[rx]}], 1];
levels = Flatten[Table[{ohm, tol, s, x, Round[N[low[side[s, "vol"], ohm (1 + tol/100)/1000, rx[x, s] + side[s, "leak"]]], 1/1000],
     Round[N[vcc/(ohm (1 - tol/100)/1000)], 1/100]}, {ohm, {680, 820, 1000}}, {tol, {5, 2, 1}}, {s, Keys[side]}, {x, Keys[rx]}], 3];
(* 下限のもう 1 通り（設計側の条件）: ぶつかった 1 本が保証の欄の電流以下。公称で選べる範囲 {下限, 上限}（Ω）。下限 > 上限 なら値が無い *)
rated = Flatten[Table[{s, x, tol, Round[1000 N[vcc/side[s, "io"]/(1 - tol/100)]], Round[1000 N[top[side[s, "vol"], rx[x, s] + side[s, "leak"]]/(1 + tol/100)]]}, {s, Keys[side]}, {x, Keys[rx]}, {tol, {5, 1}}], 2];
pick = Select[levels, #[[1]] == 680 && #[[2]] == 1 && #[[4]] == "いまの受け" &];
<|"limits" -> limits, "rated" -> rated, "ratedNowLowNone" -> AllTrue[Select[rated, #[[1]] == "下位" && #[[2]] == "いまの受け" &], #[[4]] > #[[5]] &], "pick" -> N[pick], "pickOK" -> AllTrue[pick, #[[5]] <= vil &] && 8 pick[[1, 6]] <= 70,
  "1k_now" -> N[Select[levels, #[[1]] == 1000 && #[[2]] == 1 && #[[4]] == "いまの受け" &][[All, 5]]]|>
