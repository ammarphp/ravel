# HiggsTools and SMEFiT come as conda packages. The recipe unpacks their data beside them: HiggsBounds 1.8 and HiggsSignals 1.2 (searches and
# measurements of Higgs bosons) and the SMEFiT database (measurements, theory tables, runcards), and says where they are.
mkdir -p "$T/data" "$T/etc/conda/activate.d"
for f in hbdataset-1.8 hsdataset-1.2 smefit_database-752a69905b2d; do tar xf "$D/data/$f.tar.gz" -C "$T/data"; mv "$T/data/${f%-*}"-* "$T/data/${f%-*}"; done
printf 'export HB_DATA=%s HS_DATA=%s SMEFIT_DATABASE=%s\n' "$T/data/hbdataset" "$T/data/hsdataset" "$T/data/smefit_database" > "$T/etc/conda/activate.d/higgs-eft.sh"
. "$SRC/recipes/theory/proof.sh"
