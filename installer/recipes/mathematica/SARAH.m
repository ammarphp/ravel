(* << SARAH` arrives here. Its own folder cannot be written in a sandbox, so its output goes to SARAH-Output in the folder of the program. *)
Get[FileNameJoin[{First[FileNames["SARAH-*", DirectoryName[$InputFileName]]], "SARAH.m"}]];
SARAH[OutputDirectory] = FileNameJoin[{Directory[], "SARAH-Output"}];
