(* pmem. Pin levels after RC settling. Power and time are separate. *)
Module[{rows, check, failures, missed, seq, states, a, b, c, d, e, inhibit,
        eq, proof, stuck, packs},
  rows = Tuples[{0,1},8];
  check[{ok_,pf_,rst_,run_,tn_,loe_,pw_,armed_}] := Module[
    {valid, rd, wr, ld, oe, next, no, we, wanted, ram, loader},
    valid = ok pf rst;
    rd = Max[run,tn,loe];
    wr = (1-rd) ok rst;
    {oe,ld} = Nest[{1-rd Last[#],1-wr First[#]}&, {1,1}, 3];
    next = valid Max[armed,pw loe];
    no = Max[pw,ld];
    we = Max[no,1-valid next];
    ram = ok (1-oe) we;
    loader = 1-ld;
    wanted = Boole[ok==1 && pf==1 && rst==1 && run==0 && tn==0 &&
      loe==0 && pw==0 && armed==1];
    {1-we,ram,loader,ram loader} === {wanted,ok (1-(1-run)(1-tn)(1-loe)),ok rst (1-run)(1-tn)(1-loe),0}];
  failures = Select[rows,!check[#]&];
  (* Remove inhibit with all other inputs held. *)
  missed = Select[rows, Function[r,With[
    {ok=r[[1]],pf=r[[2]],rst=r[[3]],run=r[[4]],tn=r[[5]],loe=r[[6]],pw=r[[7]],arm=r[[8]]},
    Max[run,tn,loe,pw,1-ok,1-rst]==0 && (pf==0 || arm==0)]]];
  (* valid, PWE_n, LOE_n *)
  seq = {{0,0,0},{1,0,0},{1,1,0},{1,0,0},{1,1,1},{1,0,0}};
  states = Rest[FoldList[(First[#2] Max[#1,#2[[2]] #2[[3]]])&,0,seq]];
  stuck = MapThread[(1-#1[[2]]) (1-#1[[3]]) #2&,{seq,states}];
  inhibit = !(a && b);
  proof = TautologyQ /@ {Equivalent[!((c||d)||e||inhibit),a && b && !c && !d && !e],
     Equivalent[!(a && b) || !(a && !b),True]};
  packs = Tuples[Range[0,255],2];
  eq = AllTrue[packs,Function[r,With[{x=256 Last[r]+First[r]}, {Mod[x,256],Quotient[x,256]}===r]]];
  <|"pass"->(failures==={} && Length[missed]>0 && stuck==={0,0,0,0,0,1} && And@@proof && eq),
    "cases"->Length[rows],"first"->Take[failures,UpTo[1]],"unsafeWithoutInhibit"->Length[missed],
    "armed"->states,"write"->stuck,"proof"->proof,"words"->Length[packs],"roundTrip"->eq|>
]
