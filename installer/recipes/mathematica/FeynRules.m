(* << FeynRules` arrives here. FeynRules defines Commutator and MatrixSymbol, two names that Mathematica has had for itself since versions 14.3 and
   14.1. The built-in ones are protected, so the definitions were refused and the W vertices came out wrong. It gets its own symbols of these names.
   Its parallel parts are off: a sandbox starts no helper kernels, and the model files came out empty. The authors' files are as they published them. *)
$FeynRulesPath = First[FileNames["FeynRules-*", DirectoryName[$InputFileName]]];
Quiet[Symbol["FeynRules`" <> #] & /@ {"Commutator", "MatrixSymbol"}];
FR$Parallel = False;
Get[FileNameJoin[{$FeynRulesPath, "FeynRules.m"}]];
