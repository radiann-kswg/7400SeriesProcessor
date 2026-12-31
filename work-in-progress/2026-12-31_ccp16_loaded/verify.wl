(* Independent charge windows and local inductor step limits *)
Module[{fixtures, test, v, lag, left, mul, shift},
 fixtures={{37,25,55,31,43,25,100},{92.5,72.5,122.5,82.5,102.5,72.5,330},
           {238,206,286,222,254,206,680},{300,300,300,300,300,300,680}};
 test[row_] := Module[{q,k,b,g,a,s},
  {q,k,b,g,a,s}=Ceiling[Most[row] Last[row] Log[19/3]/1000];
  {3800-10-100-{3620+s+q+b,2800+s+q+b,2600+s+k+b,1200+s+q,1600+s+b},
   {2500-315-a,2500-185-g,1250-175-g,2500-165-g,2500-254-s}}];
 v=4.95-.03-2 (.015+.030+25/800);
 lag[n_,mm_]:=Ceiling[(20+mm/5+8 n) 68/100 Log[19/3]];
 left[p_,r_]:=890-lag[2,p]-lag[6,p]-lag[12,r];
 (* At 80h store upper product, 81h normally writes the latched low half.
    LE open into the next Q owner substitutes the old R0. *)
 mul[x_,y_]:=With[{h=Quotient[x y,65536]},{{Mod[x y,65536],h},{x,h}}];
 (* 17-bit rotate including carry at bit 16. *)
 shift[w_,dir_]:=With[{bits=RotateLeft[IntegerDigits[w,2,17],dir]},
   {FromDigits[Rest[bits],2],First[bits]}];
 {test /@ fixtures,v,Table[2 le/20,{le,{.5,1}}],
  {left[811,811],left[812,812],left[850,738],left[850,739]},
  {shift[32768,1],shift[1,-1]},
  mul@@@{{65535,65535},{256,256},{3,7},{32769,2}}}
]
