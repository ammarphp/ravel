(* The first line of a program that uses FeynRules, SARAH, FeynArts or FeynCalc:  Get[Environment["TOOLS"] <> "/mathematica/init.m"]
   << FeynRules`, << SARAH`, << FeynArts` and << FeynCalc` then find them. The two loaders beside this file come first. *)
($Path = Join[{#}, Select[FileNames["*", #], DirectoryQ], $Path]) &[DirectoryName[$InputFileName]];
