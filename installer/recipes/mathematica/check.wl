(* The readiness check: the Lagrangian of the Standard Model that comes with FeynRules becomes a model folder. It holds 57 vertices. *)
Get[Environment["TOOLS"] <> "/mathematica/init.m"];
<< FeynRules`
LoadModel[FileNameJoin[{$FeynRulesPath, "Models", "SM", "SM.fr"}]];
LoadRestriction @@ (FileNameJoin[{$FeynRulesPath, "Models", "SM", #}] & /@ {"DiagonalCKM.rst", "Massless.rst"});
FeynmanGauge = False;
WriteUFO[LSM, Output -> "sm_from_lagrangian"];
