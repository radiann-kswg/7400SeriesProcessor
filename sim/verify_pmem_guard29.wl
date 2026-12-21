(* D49 comparison only. Settled samples. Columns:
   CE2, PWR_OK, RST_n, RUN, T0_n, LOE_n, PWE_n, previous ARM, qualified. *)
Module[{rows, pins, spec, bad, old, held, tWE, tRx, words, pairs, flight,
        lbufN, inhibitHigh, pweN, wasQualified,
        disarm, valid, gate, simpler, identical, tOpen, normal, broken,
        late, release, accepted, mask, idle, active, warned, delay, blind},
 rows = Select[Tuples[{0,1},9], Last[#] <= #[[8]] &];
 pins[{ce_,pf_,rst_,run_,tn_,loe_,pw_,arm_,seen_}] := Module[
   {ready, qa, inhibit, read, buf, we, next},
   ready = ce pf rst;
   qa = ready Max[arm,loe pw];
   inhibit = 1-ready qa;
   read = Max[run,tn,loe];
   buf = 1-ce rst (1-read);
   we = Max[buf,pw,inhibit];
   next = (1-inhibit) (1-buf) Max[seen,pw];
   {we,Max[we,1-next],next,buf,qa}];
 spec[{ce_,pf_,rst_,run_,tn_,loe_,pw_,arm_,seen_}] := Module[{allowed},
   allowed = {ce,pf,rst,run,tn,loe,arm} === {1,1,1,0,0,0,1};
   Boole /@ {!(allowed && pw == 0), !(allowed && pw == 0 && seen == 1),
             allowed && (pw == 1 || seen == 1)}];
 bad = Select[rows, Take[pins[#],3] =!= spec[#] &];
 old = Count[pins /@ rows, {0,_,_,_,_}];
 held = Count[pins /@ rows, {0,1,_,_,_}];
 accepted = Count[pins /@ rows, {_,0,_,_,_}];
 (* A prequalified gate is equivalent to the more verbose next-state test. *)
 valid = !inhibitHigh && !lbufN;
 gate = valid && (pweN || wasQualified) && !pweN;
 simpler = TautologyQ[Equivalent[gate,valid && wasQualified && !pweN]];
 (* Bit i stuck at its open-circuit bias versus a valid transmitted word.
    Hold the same address and the same request history in both experiments. *)
 words = Range[0,65535];
 pairs = Table[Module[{bits, sent, received, clean},
   bits = Mod[Quotient[words,2^i],2];
   sent = Pick[words,bits,0];
   received = BitSet[#,i]& /@ sent;
   clean = Pick[words,bits,1];
   If[received === clean,Length[sent],0]], {i,0,15}];
 identical = pairs === ConstantArray[32768,16];
 idle = {1,1,1,0,0,0,1,1,0};
 active = {1,1,1,0,0,0,0,1,1};
 warned = ReplacePart[idle,2->0];
 disarm = pins[warned];
 release = pins[ReplacePart[active,{8->disarm[[5]],9->disarm[[3]]}]];
 (* Input history at the panel does not include ARM. *)
 mask[r_] := {r[[4]],pins[r][[4]]};
 normal = {mask[idle],mask[active]};
 broken = {mask[warned],mask[ReplacePart[active,{8->0,9->0}]]};
 (* After launch, only the remote end of LBUF_n changes. The first pair is
    remote grant_n and candidate WE_n just before arrival; the second is
    local grant_n and candidate WE_n at the resulting write. *)
 flight[cut_] := {{Max[cut,pins[idle][[4]]],pins[idle][[2]]},
                  pins[active][[{4,2}]]};
 late = Resolve[ForAll[{tRx,tWE},
   Implies[0 < tRx < tWE, Exists[tOpen,0 < tOpen < tRx]]],Reals] &&
   flight[1] === {{1,1},{0,0}} && flight[0] === {{0,1},{0,0}};
 (* D50 failure witness even with a final gate and priority for notice at equality.
    The scheduled write is useful; no other input changes before the notice. *)
 blind = Resolve[ForAll[{tWE,delay}, Implies[tWE > 0 && delay > 0,
   Exists[tOpen,0 < tOpen < tWE < tOpen + delay]]], Reals];
 <|"pass"->(bad === {} && {old,held,accepted} === {2,1,1} && blind &&
     simpler && identical && normal === broken && pins[active][[2]] == 0 &&
     release[[2]] == 1 && disarm[[5]] == 0 && late && Total[pairs] == 524288),
   "cases"->Length[rows],"errors"->Length[bad],"oldStartsOrHolds"->old,
   "blockedUnqualified"->held,"qualified"->accepted,"equivalent"->simpler,
   "allPdAliases"->identical,"pdChangedPairs"->Total[pairs],
   "sameFeedback"->(normal===broken),
   "normalAndRefusedWE"->{pins[active][[2]],release[[2]]},"lateOrder"->late,
   "d50CounterexampleForEveryPositiveDelay"->blind|>
]
