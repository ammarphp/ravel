# The PDF sets of the list, each in a folder of its own inside $T, which is the folder LHAPDF_DATA_PATH points to (in-env sets it).
for f in "$D"/pdf/*.tar.gz; do tar xzf "$f" -C "$T"; done
cp "$D/pdf/pdfsets.index" "$SRC/recipes/pdf-check.py" "$T/"
