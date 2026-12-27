# SModelS from conda-forge, with its database of published results (version 3.2.1, one file). SModelS would fetch the database at its first
# start; a recorded run has no network, so the file is put here and named in $SMODELS_DATABASE.
mkdir -p "$T/database" "$T/etc/conda/activate.d"
cp "$D/data/smodels-official321.pcl" "$T/database/official321.pcl"
echo "export SMODELS_DATABASE=$T/database/official321.pcl" > "$T/etc/conda/activate.d/smodels-database.sh"
