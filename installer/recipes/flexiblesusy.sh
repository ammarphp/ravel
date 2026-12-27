# FlexibleSUSY: one spectrum generator for each model that its authors publish ready made. A model that they do not publish needs
# Mathematica with SARAH to be written, and is not made here. Only the finished programs and one example input of each stay.
use build; use flexiblesusy
tar xf "$D/src/FlexibleSUSY-2.9.0.tar.gz"; cd FlexibleSUSY-*/
models="HSSUSY CMSSM MSSM MSSMEFTHiggs SplitMSSM NMSSM lowNMSSM THDMII MRSSM2"
for m in $models; do tar xf "$D/src/flexiblesusy/$m.tar.gz"; done
# The top mass at two loops in HSSUSY, on which its Higgs mass rests, needs TSIL
tar xf "$D"/src/tsil-*.tar.gz; tsil=$(echo "$PWD"/TSIL-*)
make -C "$tsil" CC="$CC" TSIL_OPT="-O3 -funroll-loops -fPIC" libtsil.a
./configure --with-models="${models// /,}" --with-cxx="$CXX" --with-fc="$FC" --with-cxxflags="-std=c++17 -O2" --with-flibs="-lgfortran -lm" --with-shared-ldflags="-L$T/lib -Wl,-rpath,$T/lib" --disable-meta --disable-librarylink \
  --with-boost-incdir="$T/include" --with-boost-libdir="$T/lib" --with-eigen-incdir="$T/include/eigen3" \
  --with-loop-libraries=collier --with-collier-incdir="$TOOLS/loops/include" --with-collier-libdir="$TOOLS/loops/lib" \
  --enable-tsil --with-tsil-incdir="$tsil" --with-tsil-libdir="$tsil"
# Python is only for its link to Lilith, which is not here; with it every program would need the Python library
make -j"$J" PYTHONFLAGS= PYTHONLIBS= src/libflexisusy.a
mkdir -p "$T/bin" "$T/etc/conda/activate.d"
install -m 755 "$SRC/recipes/flexiblesusy/flexiblesusy" "$T/bin/"
echo 'export FLEXIBLESUSY_LOOP_LIBRARY=1' > "$T/etc/conda/activate.d/flexiblesusy.sh"  # for an input that has no entry 31
for m in $models; do
  make -j"$J" PYTHONFLAGS= PYTHONLIBS= "models/$m/run_$m.x"
  mkdir -p "$T/models/$m"; strip -o "$T/models/$m/run" "models/$m/run_$m.x"
  # The decays need Collier (31 = 1). The published examples leave it at 0, and the decays are then missing without an error
  sed '/^Block FlexibleSUSY *$/,/^Block FlexibleSUSYInput/s/^\( *31  *\)0  *#.*/\11                    # loop library (1 = Collier; 0 = no decays)/' \
    "model_files/$m/LesHouches.in.$m" > "$T/models/$m/LesHouches.in"
  # The three-loop term of HSSUSY needs Himalaya, which is not here: its published example stops at once
  [[ $m != HSSUSY ]] || sed -i 's/^\( *100  *\)3 /\12 /; s/^\( *205  *\)1 /\10 /' "$T/models/HSSUSY/LesHouches.in"
  FLEXIBLESUSY_LOOP_LIBRARY=1 "$T/bin/flexiblesusy" "$m" "$T/models/$m/LesHouches.in" "$m.spc"
done
cp "$SRC/recipes/flexiblesusy/models.txt" "$T/models/"; cp COPYING "$T/models/"
rm -rf "$T/include"  # headers of Boost and Eigen, 200 MB
