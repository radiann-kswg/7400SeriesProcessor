Module[{pin,fn,actual,expect},
pin={16,15,8,9,13,14,11,10,1,2};
fn={8,9,"A","D","VCC","B","C",2,3,7,6,"GND",4,5,1,0};
actual=Table[With[{sel=Select[Range[16],fn[[#]]===b&]},If[sel==={},0,First[sel]]],{b,0,15}];
expect=Join[pin,ConstantArray[0,6]];
<|"All16"->(actual===expect),"Pins"->actual,"BCD"->(fn[[{3,6,7,4}]]==={"A","B","C","D"}),"Loads_mA"->Total[{1.6,3.2,3.2,3.2}]|>]
