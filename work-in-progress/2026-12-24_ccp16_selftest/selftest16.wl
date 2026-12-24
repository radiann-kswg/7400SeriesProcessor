(* 見張りの点検と、選択の回路 16-A59（selftest16.py）の別解。時刻は入れず、起きる順番だけで書く。Python の表も式も読み込まない *)
nand[x__] := 1 - Times[x];
lines = {"WEQ","WEQ_n","WE_n","PERMIT_n","PERMIT","MONO_i","BAD","INH","MONO","T2_n","ARM","FAULT","FAULT_n","PWROK"};
settle[s_, f_] := FixedPoint[Function[v0, Module[{v = Join[v0, f], put},
   put[k_, x_] := If[! KeyExistsQ[f, k], v[k] = x];
   put["WEQ_n", nand[v["WEQ"]]]; put["WE_n", nand[v["WEQ"], v["MONO"]]];
   put["PERMIT_n", nand[v["PWROK"], v["FAULT_n"]]]; put["PERMIT", nand[v["PERMIT_n"]]];
   put["MONO_i", nand[v["MONO"]]]; put["BAD", nand[v["WEQ_n"], v["MONO_i"], v["WE_n"]]];
   put["ARM", Which[v["WEQ"] == 0, 1, v["PERMIT"] == 0, 0, True, v["ARM"]]];
   put["INH", nand[v["ARM"], v["PERMIT"]]]; v]], Join[s, f], 12];
(* 入力を 1 つ変え、始まる条件がそろえばタイマーを動かし、order の順に終わらせる。"drop" は要求 WEQ が L に戻ること *)
run[s_, f_, k_, x_, order_] := Module[{a = s, b, wrote = 0, t2, bad},
   b = settle[Join[a, <|k -> x|>], f];
   If[b["CLR"] == 0, b = settle[Join[b, <|"FAULT" -> 0, "FAULT_n" -> 1|>], f]];
   If[b["WE_n"] == 0 && a["WE_n"] == 1, wrote = 1];
   If[(b["WEQ"] == 1 && a["WEQ"] == 0 && b["INH"] == 0) || (a["INH"] == 1 && b["INH"] == 0 && b["WEQ"] == 1),
     b = settle[Join[b, <|"MONO" -> 1, "T2_n" -> 0|>], f]; If[b["WE_n"] == 0, wrote = 1];
     Do[If[e === "drop", b = settle[Join[b, <|"WEQ" -> 0|>], f],
       If[e === "MONO", b = settle[Join[b, <|"MONO" -> 0|>], f],
        t2 = b["T2_n"]; bad = b["BAD"]; b = settle[Join[b, <|"T2_n" -> 1|>], f];
        If[t2 == 0 && b["T2_n"] == 1 && bad == 1 && b["CLR"] == 1, b = settle[Join[b, <|"FAULT" -> 1, "FAULT_n" -> 0|>], f]]]], {e, order}],
     If[MemberQ[order, "drop"], b = settle[Join[b, <|"WEQ" -> 0|>], f]]];
   {b, wrote}];
lamp[v_] := {v["FAULT"], 1 - v["PERMIT_n"]};                                          (* 灯: 異常、許可 *)
init[f_] := settle[<|"WEQ"->0,"WEQ_n"->1,"WE_n"->1,"PERMIT_n"->0,"PERMIT"->1,"MONO_i"->1,"BAD"->0,"INH"->0,"MONO"->0,"T2_n"->1,"ARM"->1,"FAULT"->0,"FAULT_n"->1,"PWROK"->1,"CLR"->1|>, f];
proc[f_] := Module[{s = init[f], n, a, b, c, d, c1, c2, c3, w = {"MONO","drop","T2"}, l = {"MONO","T2"}},
   n = run[s, f, "WEQ", 1, w];                                                         (* 普段の運転 *)
   a = run[First@run[s, f, "PWROK", 0, w], f, "WEQ", 1, w];                             (* A 許可を落として書く *)
   b = First@run[s, f, "WEQ", 1, l];                                                   (* B 要求を長くする *)
   c = First@run[b, f, "CLR", 0, l]; c1 = First@run[c, f, "CLR", 1, l];                 (* C 解除し、許可を落として戻す *)
   c2 = First@run[c1, f, "PWROK", 0, l]; c3 = First@run[c2, f, "PWROK", 1, l];
   d = First@run[s, f, "WEQ", 1, {"drop","T2","MONO"}];                                 (* D MONO を延ばす *)
   <|"0" -> {n[[2]], lamp[n[[1]]]}, "A" -> {a[[2]], lamp[a[[1]]]}, "B" -> lamp[b], "C" -> lamp /@ {c1, c2, c3}, "D" -> lamp[d]|>];
good = proc[<||>];
all = Flatten[Table[{l, x}, {l, lines}, {x, 0, 1}], 1];
res = Association[Table[f -> Select[Keys[good], proc[<|f[[1]] -> f[[2]]|>][#] =!= good[#] &], {f, all}]];
silent = Select[all, ! MemberQ[res[#], "0"] &];
(* 選択の回路。返り値は、SRAM に書かれるか（CE_n と WE_n がどちらも L） *)
sel[md_, wq_, mo_, a14_, pg_, f_] := Module[{g}, g[k_, x_] := Lookup[f, k, x];
   Module[{we, mrd, rd, an, ar, wr, ce, cn, a = g["A14", a14], p = g["PROG_n", pg], q = g["WEQ", wq]},
    we = g["WE_n", nand[q, mo]]; mrd = g["MRD", nand[md]]; rd = g["RD_n", nand[mrd, we]]; an = g["A14_n", nand[a]];
    ar = g["AREA", nand[an, p]]; wr = g["WR_n", nand[q, mo, ar]]; ce = g["CE", nand[rd, wr]]; cn = g["CE_n", nand[ce]];
    Boole[cn == 0 && we == 0]]];
want[md_, wq_, mo_, a_, p_] := Boole[wq == 1 && mo == 1 && (a == 1 || p == 0)];
tup = Tuples[{0, 1}, 5];
{"正しい回路の答え" -> good, "普段の運転では分からない" -> Length[silent],
 "手順ごとに見つかるもの" -> Table[k -> Select[silent, MemberQ[res[#], k] &], {k, {"A","B","C","D"}}],
 "28 通りのうち見つかる" -> Length[Select[all, res[#] =!= {} &]],
 "入力 32 通りで、書かれるのは、窓の間でデータの番地（またはローダの許可）のときだけ" -> And @@ (sel[Sequence @@ #, <||>] == want @@ # & /@ tup),
 "WE_n が L に固まっても同じ" -> And @@ (sel[Sequence @@ #, <|"WE_n" -> 0|>] == want @@ # & /@ tup),
 "窓の外で書かれる単独の固着" -> Select[Flatten[Table[{l, x}, {l, {"WE_n","MRD","RD_n","A14_n","AREA","WR_n","CE","CE_n","A14","PROG_n"}}, {x, 0, 1}], 1], Function[f, Or @@ (sel[Sequence @@ #, <|f[[1]] -> f[[2]]|>] == 1 && ! (#[[2]] == 1 && #[[3]] == 1) & /@ tup)]],
 "16,384 語を 4 位相ずつ通る秒数" -> 16384*4*10.*^-6}
