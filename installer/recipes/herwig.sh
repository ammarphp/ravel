# Herwig's templates for event files keep a comment on the line of the file name, and Herwig takes the comment as part of the name:
# "No such file or directory: e.lhe #(the file can be compressed ...)". Put every such comment on a line of its own.
sed -i 's/^\(set [^#]*[^ #]\) *#\(.*\)$/\1\n#\2/' "$T"/share/Herwig/LHE*.in
if grep -n '^set [^#]*#' "$T"/share/Herwig/LHE*.in; then echo "a comment is still on a line that sets a value"; exit 1; fi
# Herwig 7.3.0 joins tree-level events rightly only if those with the most partons come last. The start file then names a file of lhe-order, which puts them there.
install -m 755 "$SRC/lhe-order" "$TOOLS/bin/"
f=$T/share/Herwig/LHE-MGMerging.in
sed -i 's|^set \(.*:FileName\) NAME_OF_FILE.*|# Not MadGraph'"'"'s own file: its order makes the joined rate up to 1.4 times too high. "lhe-order EVENTS.lhe.gz" writes this one.\nset \1 ordered.1.lhe|' "$f"
[[ $(grep -c '^set .*:FileName ordered.1.lhe$' "$f") == 1 ]]
