(* Pre-registration address test, manual references and targeted repair.
   The loader supplies intended addresses, even when the SRAM sees an alias. *)
Module[{addr, pattern, mismatches, stuck, swap, source, bad, same, independent,
        repair, repairCases, accepted, result, checked, ok},
  addr = Range[0,255];
  pattern = 256 (255-addr) + addr;
  mismatches[physical_] := Module[{ram = ConstantArray[0,256]},
    Do[ram[[1+physical[[i]]]] = pattern[[i]],{i,256}];
    Count[ram[[1+physical]]-pattern, Except[0]]];
  stuck = Flatten[Table[mismatches[BitOr[BitAnd[addr,255-2^b],v]],
                        {b,0,7},{v,{0,2^b}}]];
  swap = mismatches[BitXor[addr,1]];
  source = 16^^0A42;
  bad = BitXor[source,2^Range[0,15]];
  same = Count[MapThread[Equal,{bad,bad}],True];
  independent = Count[bad,source];
  (* repair permitted, fresh press, confirmed, correct address, write done,
     valid same-address readback, all 16 bits equal. Earlier progress expires. *)
  repair[prior_,flags_] := If[Times @@ flags == 1, {0,0},{prior,1}];
  repairCases = Tuples[{0,1},7];
  accepted = Select[repairCases,Last[repair[255,#]] == 0 &];
  result = Table[repair[a,ConstantArray[1,7]],{a,0,255}];
  checked = FoldList[If[#1 == #2,#1+1,#1]&,First[Last[result]],addr];
  ok = mismatches[addr] == 0 && stuck === ConstantArray[128,16] &&
    swap == 0 && same == 16 && independent == 0 &&
    accepted === {ConstantArray[1,7]} && result === ConstantArray[{0,0},256] &&
    checked === Range[0,256];
  <|"pass"->ok,"distinct"->Length[DeleteDuplicates[pattern]],
    "stuck"->stuck,"aliasFreePermutationMisses"->swap,
    "sameErrorAccepted"->same,"correctReferenceAccepted"->independent,
    "repairCases"->Length[repairCases],"permitted"->Length[accepted],
    "restartsAtZero"->Count[result,{0,0}],"lastCounts"->Take[checked,-3]|>
]
