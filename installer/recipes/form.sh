# FORM, for traces and symbolic algebra, and its version for many cores.
use build
tar xf "$D/src/form-4.3.1.tar.gz"; cd form-4.3.1
./configure --prefix="$T" --disable-dependency-tracking CPPFLAGS="-I$CONDA_PREFIX/include" LDFLAGS="-L$CONDA_PREFIX/lib -Wl,-rpath,$CONDA_PREFIX/lib"
make -j"$J"; make install
