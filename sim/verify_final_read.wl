(* D59-D61. The source is independent of the operator's LD and of SRAM.
   A failed pass cannot exit. Repair and the PC reset circuit are not modeled. *)
Module[{src, final, one, events, key, keyErrors, rows, permitted, actual,
        alias, missed, changed, b, ok, last, invalid, bits, first},
  src = PadRight[{16^^0A42,16^^D800,16^^FF00},256,16^^FF00];
  (* 256 = immediately verified, n = final matches so far, -1 = fault. *)
  one[n_,{a_,valid_,w_}] := Which[
    n < 0 || n == 256 || a != n || valid == 0, n,
    BitXor[src[[n+1]],w] != 0, -1, True, n+1];
  final[data_] := Fold[one,0,MapIndexed[{First[#2]-1,1,#1}&,data]];
  last = FoldList[one,255,{{255,0,16^^FF00},{0,1,16^^FF00},
                           {255,1,16^^FF01},{255,1,16^^FF00}}];
  bits = 2^Range[0,15];
  invalid = Sum[Count[Table[one[a,{a,1,BitXor[src[[a+1]],bit]}],
      {bit,bits}],Except[-1]],{a,0,255}];
  (* Repeated reads of the last word in each aliased pair after all writes. *)
  alias[b_] := src[[1+BitOr[Range[0,255],2^b]]];
  missed = Count[Table[final[alias[b]],{b,0,7}],-1];
  changed = ReplacePart[src,256 -> 16^^FF01];
  (* Key history starts pressed, requiring a release before the first write.
     Each row is {pressed, allowed}. Only the rising edges may write. *)
  events = Tuples[Tuples[{0,1},2],4];
  key[{up_,prev_},{down_,allowed_}] := {1-down, up down allowed};
  keyErrors = Count[Table[
    Rest[FoldList[key,{0,0},e][[All,2]]] ===
    Prepend[Table[Boole[e[[i-1,1]]==0 && e[[i]]=={1,1}],{i,2,4}],0],
    {e,events}],False];
  (* Conditions at the first RUN capture only, never a continuous PC gate. *)
  rows = Tuples[{ {0,1},{0,1},{0,1},{0,1},{0,1},Range[0,255]}];
  first[{released_,stopSeen_,run_,read_,initialized_,pc_}] :=
    released stopSeen run read initialized (1-Max[IntegerDigits[pc,2,8]]) == 1;
  actual = Select[rows,first];
  permitted = {{1,1,1,1,1,0}};
  ok = final[src] == 256 && final[changed] == -1 && invalid == 0 &&
    last === {255,255,255,-1,-1} && missed == 8 &&
    keyErrors == 0 && actual === permitted;
  <|"pass" -> ok, "matched" -> final[src], "last" -> last,
    "bitErrorsAccepted" -> invalid, "aliasesBlocked" -> missed,
    "keyCases" -> Length[events], "keyErrors" -> keyErrors,
    "startCases" -> Length[rows], "allowed" -> Length[actual]|>
]
