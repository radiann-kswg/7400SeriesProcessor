(* 7400sCCP8 ctrl. Settled pin levels, L=0 and H=1. Check disjoint
   truth tables against instruction classes. No propagation model. *)
Module[{decode, jump, ops, branches, csel, badOp, badJP, mutated,
        mode, m, n, a, b, t, q, r, e, d, simplified, proofs, ff, tests},
  csel[op_, cy_, swap_] :=
    If[swap, {1,1,0,1-cy,1,0,1,1}, {1,1,0,1-cy,0,1,1,1}][[1+Quotient[op,2]]];
  decode[{op_,cy_,phase_}] := Module[
    {y, tn, al, cl, zl, inp, sel, cn, actual, expected, pulse},
    y[i_] := Boole[op != i];
    tn[i_] := Boole[phase != i];
    zl = y[12] y[13] y[15];
    al = y[8] y[9] zl;
    cl = 1 - Times @@ (y /@ Range[2,9]);
    inp = 1 - y[14]^2;
    sel = 1 - y[10] y[11];
    cn = csel[op,cy,False];
    actual = {1-y[0] y[1],cn,sel,inp,1-inp tn[0],Max[tn[2],y[12]],
      Max[tn[2],y[13]],al,cl,zl,(Max[tn[3],1-#] &) /@ {al,cl,zl,1}};
    pulse[cond_] := Boole[!(phase == 3 && cond)];
    expected = {Boole[op < 2],
      Which[MemberQ[{4,5,8,9},op],0,6<=op<=7,1-cy,True,1],
      Boole[10<=op<=11],Boole[op==14],Boole[op!=14 || phase==0],
      Boole[op!=12 || phase!=2],Boole[op!=13 || phase!=2],
      Boole[op<8 || MemberQ[{10,11,14},op]],Boole[2<=op<=9],
      Boole[op<=11 || op==14],
      pulse /@ {op<8 || MemberQ[{10,11,14},op],2<=op<=9,op<=11 || op==14,True}};
    actual === expected];
  jump[{yf_,fn_,cy_,z_,ext_}] := Module[{hi,g,pcEn,ldn,cond},
    hi = Quotient[fn,8];
    g = Max[yf,hi];
    pcEn = Max[yf,1-hi];
    ldn = 1-(1-g) Join[{1,z,1-z,cy,1-cy},ext][[1+Mod[fn,8]]];
    cond = Switch[fn,0,1,1,z,2,1-z,3,cy,4,1-cy,5|6|7,ext[[fn-4]],_,0];
    {pcEn,ldn} === {Boole[yf!=0 || fn<8],Boole[yf!=0 || cond!=1]}];
  ops = Tuples[{Range[0,15],{0,1},Range[0,3]}];
  branches = Tuples[{{0,1},Range[0,15],{0,1},{0,1},Tuples[{0,1},3]}];
  badOp = Select[ops,!decode[#]&];
  badJP = Select[branches,!jump[#]&];
  mutated = Select[Range[0,15],csel[#,0,True]!=csel[#,0,False]&];
  (* m,n = active-low decoder pins. t = active-low phase.
     FF inputs r=RST_n, e=clock edge, d=active-low ALU result. *)
  mode = Not[m && n];
  simplified = BooleanMinimize[Not[t || Not[a && b]]];
  ff = r && ((e && !d) || (!e && q));
  proofs = TautologyQ /@ {
    Equivalent[mode,!m || !n], Equivalent[Not[m && m],!m],
    Equivalent[simplified,!t && a && b],
    Equivalent[!(m || !a),!m && a], Equivalent[!(m || a),!m && !a],
    Equivalent[!(a && t),!a || !t],
    Equivalent[ff,r && (e || q) && (!e || !d)],
    Equivalent[ff /. d -> False,r && (e || q)]};
  tests = {badOp==={},badJP==={},And@@proofs,mutated==={8,9,10,11}};
  <|"pass" -> And@@tests,"decode" -> Length[ops],"branch" -> Length[branches],
    "failures" -> Take[Join[badOp,badJP],UpTo[3]],"proofs" -> proofs,
    "pulse" -> simplified,"swapD4D5" -> mutated|>
]
