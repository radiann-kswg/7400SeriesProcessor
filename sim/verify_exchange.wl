(* Functional contracts for the exchange cards, not timing or DIL pin models. *)
Module[{split, cmp, shift, mul, cmpCases, shiftCases, mulCases, results,
        wrong, addr, expected, excl, routes, routesOK},
  (* Two operand writes and a combinational read use 9, A. B is optional. *)
  routes[fn_, rd_, wr_] := Module[{en = Quotient[fn, 8], k = Mod[fn, 8]},
    Outer[Times, {rd, wr}, Table[en Boole[k == i], {i, 0, 3}]]];
  addr = Tuples[{Range[0,15], {{0,0}, {0,1}, {1,0}}}];
  expected[fn_, op_] := Outer[Times, op, Boole[fn == #] & /@ Range[8,11]];
  routesOK = AllTrue[addr, (routes[First[#], Sequence @@ Last[#]] === expected @@ #) &];
  excl = Max[Total[Flatten[routes[First[#], Sequence @@ Last[#]]]] & /@ addr] == 1;
  cmp[x_,y_] := With[{d = x + BitXor[y,255] + 1},
    {1-Quotient[d,256], Boole[Mod[d,256] == 0], Quotient[d,256] Boole[Mod[d,256] != 0]}];
  cmpCases = Tuples[{0,1,2,14,15,16,127,128,254,255},2];
  split[v_] := QuotientRemainder[v,256];
  shift[v_,c_,r_] := With[{h = First[split[v]], l = Last[split[v]]},
    If[r == 1, {256 (Quotient[h,2]+128 c) + Quotient[l,2]+128 Mod[h,2], Mod[l,2]},
       {256 Mod[2 h+Quotient[l,128],256] + Mod[2 l+c,256], Quotient[h,128]}]];
  shiftCases = Tuples[{Join[2^Range[0,15],{0,65535,16^^8080,16^^0101,16^^8001,16^^5555,16^^aaaa}],{0,1},{0,1}}];
  mul[x_,y_,flip_] := Module[{ram, digit},
    digit[a_,i_] := Mod[Quotient[a,16^i],16];
    Do[ram[4 i+j] = digit[x,i] digit[y,j],{i,0,3},{j,0,3}];
    If[flip, ram[0] = BitXor[ram[0],1]];
    Sum[ram[k] 16^(Quotient[k,4]+Mod[k,4]),{k,0,15}]];
  mulCases = Tuples[{0,1,128,255,256,16^^1234,16^^5678,32768,65535},2];
  wrong = mul[16^^1234,16^^5678,True];
  results = {routesOK, excl,
    AllTrue[cmpCases, Function[p, With[{x=First[p],y=Last[p]}, cmp[x,y] === {Boole[x<y],Boole[x==y],Boole[x>y]}]]],
    AllTrue[shiftCases, Function[p, With[{v=p[[1]],c=p[[2]],r=p[[3]]},
      shift[v,c,r] === If[r==1, QuotientRemainder[65536 c+v,2], Reverse[QuotientRemainder[2 v+c,65536]]]]]],
    AllTrue[mulCases, mul[First[#],Last[#],False] == Times @@ # &], wrong == 16^^06260061};
  <|"pass"->And @@ results, "checks"->results, "cases"->(Length /@ {addr,cmpCases,shiftCases,mulCases}),
    "badReadback"->IntegerString[wrong,16,8]|>
]
