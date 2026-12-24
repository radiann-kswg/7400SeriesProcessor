(* carry16.py と gpu16.py の合否に関わる式の別解。Wolfram Language で全体を 1 回で評価する。外部のファイルは読まない。
   誤りを入れた式（区切りの取り違え・幅の取り違え）が外れることも確かめる。結果は最後の連想で返る *)
Module[{grp, ph, nand = Not[And[##]] &, wn, old, new, bad, vars, cnt, up, ic, b5 = 182*257/100., a4 = 210*297/100., land, x},
 (* 1. WE_n。命令語の群 g3..g0、位相 c2..c0、1 位相の 4 分の 1 の番号 (p, q)、番地の上 2 bit。残りの命令語 12 bit と数え役 5 bit は式に入らないので 2^17 倍する *)
 grp[n_] := And @@ MapThread[If[#2 == 1, #1, ! #1] &, {{g3, g2, g1, g0}, IntegerDigits[n, 2, 4]}];
 ph[n_] := And @@ MapThread[If[#2 == 1, #1, ! #1] &, {{c2, c1, c0}, IntegerDigits[n, 2, 3]}];
 vars = {g3, g2, g1, g0, c2, c1, c0, p, q, a15, a14};
 wn = With[{q0 = ! p && ! q, q12 = Xor[p, q]}, Function[data, nand[(((grp[6] || grp[7] || grp[10]) && ph[4]) || (grp[15] && ph[5])) && ! q0, q12, data]]];
 old = wn[True]; new = wn[! a15 && a14]; bad = wn[! a15 && ! a14];                                  (* bad = 区切りをプログラムの側と取り違えた式 *)
 cnt[f_] := 2^17 SatisfiabilityCount[! f && ! (! a15 && a14), vars];
 (* 2. 書込みの保護の IC の数。a = 番地、w = 語の bit *)
 up[x_, y_] := Ceiling[x/y];
 ic[a_, w_, echo_] := With[{h = up[a + w, 8], t = 2 up[a + w, 4], s = 1 + (2 (up[a, 8] + up[w, 8]) + 2 - 1) + 1 + 1},
   With[{all = If[echo, h + up[a, 8] + s, 2 h + 2 t + s], one = If[echo, h + up[a, 8] + s, 2 h + t + s]}, {{22 + all, 24 + all + 1}, {10 + one, 11 + one + 1}}]];      (* {全体, SRAM と同じ板} の少・多。22〜24／10〜11 = 最終段、+1 = パルスの見張り *)
 <|"区切りの外へ書く状態の数 前の式・いまの式" -> {cnt[old], cnt[new]}, "取り違えた式（0 でなければよい）" -> cnt[bad],
   "いまの式 = 前の式 かつ 区切りの中" -> TautologyQ[Equivalent[! new, ! old && ! a15 && a14], vars], "取り違えた式でも同じか（False でよい）" -> TautologyQ[Equivalent[! bad, ! old && ! a15 && a14], vars],
   "保護の IC 8" -> ic[8, 16, False], "16 同じ形" -> ic[16, 16, False], "16 送り返す" -> ic[16, 16, True], "14 bit でも同じ" -> (ic[14, 16, False] == ic[16, 16, False]),
   "主記憶の板 B5 に占める割合（制御のカード 13.2 × 8.9 cm に IC 13 個の詰め方）" -> Round[100. (8 + {46 + 1, 48 + 2, 28 + 1, 30 + 2}) (13.2*8.9/13)/b5],
   "板の平均（A4 が 1・2 枚、保護を 6 枚目の B5）" -> Round[{(4 b5 + a4)/(5 b5), (3 b5 + 2 a4)/(5 b5), (5 b5 + a4)/(6 b5)}, 0.01],
   "容量だけで持つ mV（0.50 A 20 us／0.80 A 15 us。220・440・470 uF）" -> Round[Table[{UnitConvert[Quantity[0.5, "Amperes"] Quantity[20, "Microseconds"]/Quantity[c, "Microfarads"], "Millivolts"], UnitConvert[Quantity[0.8, "Amperes"] Quantity[15, "Microseconds"]/Quantity[c, "Microfarads"], "Millivolts"]}, {c, {220, 440, 470}}] // QuantityMagnitude],
   "足の間に通せる線 mm（ランド 1.80・2.05）" -> Table[Round[x /. First@Solve[land + 2*0.20 + x == 2.54, x], 0.001], {land, {1.80, 2.05}}], "通せる最大のランド mm" -> (x /. First@Solve[x + 2*0.20 + 0.127 == 2.54, x]),
   "1 周 ms・受付 ms" -> 1000. {256/32768, 3*256/32768}, "16384 語 人手 h・機械 分・1 周ずつ 秒" -> N[{16384*4/2/3600, 16384*4*2*3*256/32768/60, 16384*256/32768}],
   "12 V 側 A（8 の 4.02 A、16 の 5.846 A を 5 個で。12 V・9.38 V）" -> Round[{(4.02*5 + 3.75 + 2.4)/{12, 9.38}, (5.846*5 + 3.75 + 5*1.45)/{12, 9.38}}, 0.1]|>]
