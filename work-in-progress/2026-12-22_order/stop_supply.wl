(* D133/138: SI except drops in mV. Static margin before converter stop. *)
Module[{v = 5/2 + 68625/(19600 + 6490), drops, widths},
  drops = {9.755,11.8 + 1.41 (7.35+20),11.8 + 1.41 (7.35+40)};
  widths[r_] := (5250-27.5)/(1+r) - (5000+drops+27.5)/(1-r);
  <|"V" -> N[v {1,.97,1.03},8],
    "drops" -> drops, "widths" -> (widths /@ {.016,.03})|>
]
